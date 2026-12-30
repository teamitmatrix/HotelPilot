"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons,
  ReportPageShell,
  todayIso,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getHkTurnaround } from "@/lib/p1-reports-api";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

function monthStart() {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10);
}

export default function HkTurnaroundReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canToggleRoomStatus;
  const [fromDate, setFromDate] = useState(monthStart);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["hk-turnaround", fromDate, toDate],
    queryFn: () => getHkTurnaround(fromDate, toDate),
    enabled: canView,
  });

  const byFloor = useMemo(
    () => (Array.isArray(q.data?.by_floor) ? q.data.by_floor : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Rooms cleaned vs pending / turnaround",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Currently dirty", value: summary.currently_dirty ?? 0 },
        { label: "Cleaned in period", value: summary.cleaned_in_period ?? 0 },
        { label: "Avg turnaround (h)", value: summary.avg_turnaround_hours ?? 0 },
      ],
      sheets: [
        {
          name: "By floor",
          headers: ["Floor", "Dirty", "Clean", "OOO"],
          rows: byFloor.map((f: Record<string, unknown>) => [
            f.floor, f.dirty, f.vacant, f.out_of_order,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Rooms cleaned vs pending"
      subtitle="Pending dirty rooms and dirty→clean turnaround from status events"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <Label className="text-xs text-muted-foreground">From</Label>
            <Input type="date" className="w-[150px]" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
          </div>
          <div>
            <Label className="text-xs text-muted-foreground">To</Label>
            <Input type="date" className="w-[150px]" value={toDate} onChange={(e) => setToDate(e.target.value)} />
          </div>
          <ReportExportButtons disabled={!ready} filename={`hk-turnaround-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : q.isError ? (
        <Card>
          <CardContent className="p-6 text-sm text-destructive">Could not load turnaround report.</CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Currently dirty", value: String(summary.currently_dirty ?? 0) },
              { label: "Currently clean", value: String(summary.currently_clean ?? 0) },
              { label: "Cleaned in period", value: String(summary.cleaned_in_period ?? 0) },
              { label: "Avg turnaround (h)", value: String(summary.avg_turnaround_hours ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div>
                </CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Current pending by floor</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Floor</TableHead>
                    <TableHead className="text-right">Dirty</TableHead>
                    <TableHead className="text-right">Clean</TableHead>
                    <TableHead className="text-right">OOO</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byFloor.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={4} className="text-muted-foreground">No rooms.</TableCell>
                    </TableRow>
                  ) : (
                    byFloor.map((f: Record<string, unknown>) => (
                      <TableRow key={String(f.floor)}>
                        <TableCell className="font-medium">{String(f.floor)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.dirty)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.vacant)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.out_of_order)}</TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
              {(summary.turnaround_samples ?? 0) === 0 ? (
                <p className="mt-3 text-xs text-muted-foreground">
                  Avg turnaround uses dirty→clean status events. It will populate as housekeeping
                  updates room status.
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
