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
import { getRateOverrideLog } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/rate-override";

export default function RateOverrideReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeFolios;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);

  const q = useQuery({
    queryKey: ["rate-override", fromDate, toDate],
    queryFn: () => getRateOverrideLog(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const lines = useMemo(() => (Array.isArray(q.data?.lines) ? q.data.lines : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Rate override / complimentary / house-use",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [{ label: "Lines", value: summary.lines ?? 0 }],
      sheets: [
        {
          name: "Overrides",
          headers: [
            "Kind", "Guest", "Room", "Check-in", "Booked", "Expected", "Variance", "Plan", "Notes",
          ],
          rows: lines.map((l: Record<string, unknown>) => [
            l.kind, l.guest_name, l.room_number, l.check_in, l.booked_rate, l.expected_rate,
            l.variance, l.rate_plan, l.notes,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Rate override / complimentary / house-use"
      subtitle="Booked rate vs plan, zero-rate / house-use stays, and discount folio lines"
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
            <ReportExportButtons disabled={!ready} filename={`rate-override-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load rate override log.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Lines</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{String(summary.lines ?? 0)}</div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Log</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Kind</TableHead>
                    <TableHead>Guest</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead className="text-right">Booked</TableHead>
                    <TableHead className="text-right">Expected</TableHead>
                    <TableHead className="text-right">Variance</TableHead>
                    <TableHead>Notes</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {lines.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={7} className="text-muted-foreground">
                        No overrides or complimentary / house-use signals in range.
                      </TableCell>
                    </TableRow>
                  ) : (
                    lines.map((l: Record<string, unknown>) => (
                      <TableRow key={String(l.id)}>
                        <TableCell className="capitalize text-sm">
                          {String(l.kind).replace(/_/g, " ")}
                        </TableCell>
                        <TableCell className="font-medium">{String(l.guest_name)}</TableCell>
                        <TableCell>{String(l.room_number || "—")}</TableCell>
                        <TableCell className="text-right tabular-nums">
                          {l.booked_rate != null ? formatMoney(l.booked_rate, currency) : "—"}
                        </TableCell>
                        <TableCell className="text-right tabular-nums">
                          {l.expected_rate != null ? formatMoney(l.expected_rate, currency) : "—"}
                        </TableCell>
                        <TableCell className="text-right tabular-nums">
                          {formatMoney(l.variance, currency)}
                        </TableCell>
                        <TableCell className="max-w-[200px] truncate text-xs text-muted-foreground">
                          {String(l.notes || "")}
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
