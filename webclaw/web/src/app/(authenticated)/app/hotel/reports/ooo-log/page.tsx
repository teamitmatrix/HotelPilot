"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell, todayIso, monthStartIso,
} from "@/components/hotel/report-page-shell";
import { ReportDatePresets } from "@/components/hotel/report-date-presets";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getOooLog } from "@/lib/p1-reports-api";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/ooo-log";

export default function OooLogReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canToggleRoomStatus;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);

  const q = useQuery({
    queryKey: ["ooo-log", fromDate, toDate],
    queryFn: () => getOooLog(fromDate, toDate),
    enabled: canView,
  });
  const events = useMemo(() => (Array.isArray(q.data?.events) ? q.data.events : []), [q.data]);
  const currently = useMemo(
    () => (Array.isArray(q.data?.currently_ooo) ? q.data.currently_ooo : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Out-of-order / maintenance log",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Currently OOO", value: summary.currently_ooo ?? 0 },
        { label: "Entered", value: summary.entered_ooo ?? 0 },
        { label: "Cleared", value: summary.cleared_ooo ?? 0 },
      ],
      sheets: [
        {
          name: "Events",
          headers: ["When", "Room", "Floor", "From", "To", "Notes"],
          rows: events.map((e: Record<string, unknown>) => [
            e.created_at, e.room_number, e.floor, e.from_status, e.to_status, e.notes,
          ]),
        },
        {
          name: "Currently OOO",
          headers: ["Room", "Floor", "Updated"],
          rows: currently.map((r: Record<string, unknown>) => [r.room_number, r.floor, r.updated_at]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Out-of-order / maintenance log"
      subtitle="OOO status events and rooms currently out of order"
      actions={
        <div className="flex flex-col items-end gap-2">
          <ReportDatePresets
            href={HREF}
            userId={user?.user_id}
            tenantId={tenantId}
            onApply={(f, t) => { setFromDate(f); setToDate(t); }}
          />
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <Label className="text-xs text-muted-foreground">From</Label>
              <Input type="date" className="w-[150px]" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">To</Label>
              <Input type="date" className="w-[150px]" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
            <ReportExportButtons disabled={!ready} filename={`ooo-log-${fromDate}`} buildDoc={buildExportDoc} />
          </div>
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load OOO log.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Currently OOO", value: String(summary.currently_ooo ?? 0) },
              { label: "Entered OOO", value: String(summary.entered_ooo ?? 0) },
              { label: "Cleared OOO", value: String(summary.cleared_ooo ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle>
                </CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">Status events</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>When</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead>From</TableHead>
                    <TableHead>To</TableHead>
                    <TableHead>Notes</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {events.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-muted-foreground">No OOO events in range.</TableCell>
                    </TableRow>
                  ) : (
                    events.map((e: Record<string, unknown>) => (
                      <TableRow key={String(e.id)}>
                        <TableCell className="text-xs">{String(e.created_at || "").slice(0, 19)}</TableCell>
                        <TableCell className="font-medium">{String(e.room_number || "")}</TableCell>
                        <TableCell>{String(e.from_status || "")}</TableCell>
                        <TableCell>{String(e.to_status || "")}</TableCell>
                        <TableCell className="max-w-[220px] truncate text-sm text-muted-foreground">
                          {String(e.notes || "")}
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      )}
    </ReportPageShell>
  );
}
