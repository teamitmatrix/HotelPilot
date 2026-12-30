"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportDateRange, ReportExportButtons, ReportPageShell, monthStartIso, todayIso,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getStaffProductivity } from "@/lib/p3-api";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function StaffProductivityPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canToggleRoomStatus || perms.canManageHotel;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["staff-productivity", fromDate, toDate],
    queryFn: () => getStaffProductivity(fromDate, toDate),
    enabled: canView,
  });

  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const byDate = useMemo(
    () => (Array.isArray(q.data?.by_date) ? (q.data.by_date as Record<string, unknown>[]) : []),
    [q.data],
  );
  const byStaff = useMemo(
    () => (Array.isArray(q.data?.by_staff) ? (q.data.by_staff as Record<string, unknown>[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Staff productivity / labor vs occupancy",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Cleans", value: summary.total_cleans ?? 0 },
        { label: "Avg occ %", value: summary.avg_occupancy_pct ?? 0 },
        { label: "Cleans / occ room", value: summary.cleans_per_occupied_room ?? 0 },
      ],
      sheets: [
        {
          name: "By date",
          headers: ["Date", "Sold", "Available", "Occ %", "Cleans"],
          rows: byDate.map((r) => [
            r.date, r.sold, r.available, r.occupancy_pct, r.cleans,
          ] as ReportCell[]),
        },
        {
          name: "By staff",
          headers: ["Staff", "Cleans", "Unique rooms"],
          rows: byStaff.map((r) => [
            r.staff_name, r.cleans, r.unique_rooms,
          ] as ReportCell[]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Staff productivity / labor vs occupancy"
      subtitle="Housekeeping cleans attributed to staff compared with daily occupancy"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`staff-productivity-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report or housekeeping access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load productivity report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Total cleans", value: String(summary.total_cleans ?? 0) },
              { label: "Staff with activity", value: String(summary.staff_count ?? 0) },
              { label: "Avg occupancy", value: `${String(summary.avg_occupancy_pct ?? 0)}%` },
              { label: "Cleans / occ room", value: String(summary.cleans_per_occupied_room ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">By attendant</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Staff</TableHead>
                    <TableHead className="text-right">Cleans</TableHead>
                    <TableHead className="text-right">Unique rooms</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byStaff.length === 0 ? (
                    <TableRow><TableCell colSpan={3} className="text-muted-foreground">No HK clean events in range.</TableCell></TableRow>
                  ) : byStaff.map((r) => (
                    <TableRow key={String(r.staff_id)}>
                      <TableCell className="font-medium">{String(r.staff_name)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.cleans)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.unique_rooms)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Daily occupancy vs cleans</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Sold</TableHead>
                    <TableHead className="text-right">Occ %</TableHead>
                    <TableHead className="text-right">Cleans</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byDate.map((r) => (
                    <TableRow key={String(r.date)}>
                      <TableCell>{String(r.date)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.sold)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.occupancy_pct)}%</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.cleans)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
