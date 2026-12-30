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
import { getNightAuditExceptionsReport } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/night-audit-exceptions";

export default function NightAuditExceptionsReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canRunNightAudit;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);

  const q = useQuery({
    queryKey: ["night-audit-exceptions-report", fromDate, toDate],
    queryFn: () => getNightAuditExceptionsReport(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const exceptions = useMemo(
    () => (Array.isArray(q.data?.exceptions) ? q.data.exceptions : []),
    [q.data],
  );
  const drawers = useMemo(
    () => (Array.isArray(q.data?.cash_drawers) ? q.data.cash_drawers : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Night-audit variance / exceptions",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Runs", value: summary.runs ?? 0 },
        { label: "Exceptions", value: summary.exceptions ?? 0 },
        { label: "Variance total", value: formatMoney(summary.variance_total, currency) },
      ],
      sheets: [
        {
          name: "Exceptions",
          headers: ["Business date", "Code", "Severity", "Message", "Entity"],
          rows: exceptions.map((e: Record<string, unknown>) => [
            e.business_date, e.code, e.severity, e.message, e.entity_label || e.entity_id,
          ]),
        },
        {
          name: "Cash drawers",
          headers: ["Date", "Expected", "Closing", "Variance", "Status", "Closed by"],
          rows: drawers.map((d: Record<string, unknown>) => [
            d.business_date, d.expected_cash, d.closing_balance, d.variance, d.status, d.closed_by,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Night-audit variance / exceptions"
      subtitle="Exceptions stored on past night-audit runs and cash drawer variance"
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
            <ReportExportButtons disabled={!ready} filename={`night-audit-exceptions-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load night-audit exceptions.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Runs", value: String(summary.runs ?? 0) },
              { label: "Exceptions", value: String(summary.exceptions ?? 0) },
              { label: "Variance total", value: formatMoney(summary.variance_total, currency) },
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
            <CardHeader><CardTitle className="text-base">Exceptions</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Code</TableHead>
                    <TableHead>Severity</TableHead>
                    <TableHead>Message</TableHead>
                    <TableHead>Entity</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {exceptions.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-muted-foreground">No exceptions in range.</TableCell>
                    </TableRow>
                  ) : (
                    exceptions.map((e: Record<string, unknown>, idx: number) => (
                      <TableRow key={`${e.run_id}-${idx}`}>
                        <TableCell>{String(e.business_date)}</TableCell>
                        <TableCell className="font-medium">{String(e.code)}</TableCell>
                        <TableCell className="capitalize">{String(e.severity)}</TableCell>
                        <TableCell className="max-w-[280px] truncate text-sm">{String(e.message)}</TableCell>
                        <TableCell className="text-sm">{String(e.entity_label || e.entity_id || "—")}</TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">Cash drawer</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Expected</TableHead>
                    <TableHead className="text-right">Closing</TableHead>
                    <TableHead className="text-right">Variance</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {drawers.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-muted-foreground">No cash drawer closes in range.</TableCell>
                    </TableRow>
                  ) : (
                    drawers.map((d: Record<string, unknown>) => (
                      <TableRow key={`${d.business_date}-${d.hotel_id}`}>
                        <TableCell>{String(d.business_date)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(d.expected_cash, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(d.closing_balance, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(d.variance, currency)}</TableCell>
                        <TableCell>{String(d.status)}</TableCell>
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
