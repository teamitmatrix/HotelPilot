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
import { getDirectVsOta } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/direct-vs-ota";

export default function DirectVsOtaReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["direct-vs-ota", fromDate, toDate],
    queryFn: () => getDirectVsOta(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const channels = useMemo(() => (Array.isArray(q.data?.channels) ? q.data.channels : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Direct vs OTA mix & profitability",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Direct revenue", value: formatMoney(summary.direct_revenue, currency) },
        { label: "OTA net", value: formatMoney(summary.ota_net, currency) },
        { label: "Total net", value: formatMoney(summary.total_net, currency) },
        { label: "Direct share %", value: summary.direct_share_pct ?? 0 },
      ],
      sheets: [
        {
          name: "Channels",
          headers: ["Channel", "Bucket", "Bookings", "Nights", "Revenue", "Commission", "Net"],
          rows: channels.map((c: Record<string, unknown>) => [
            c.label, c.bucket, c.bookings, c.room_nights, c.revenue, c.commission_estimate, c.net_revenue,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Direct vs OTA mix & profitability"
      subtitle="Channel mix with OTA commission estimates and net revenue"
      actions={
        <div className="flex flex-col items-end gap-2">
          <ReportDatePresets href={HREF} userId={user?.user_id} tenantId={tenantId} onApply={(f, t) => { setFromDate(f); setToDate(t); }} />
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <Label className="text-xs text-muted-foreground">From</Label>
              <Input type="date" className="w-[150px]" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">To</Label>
              <Input type="date" className="w-[150px]" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
            <ReportExportButtons disabled={!ready} filename={`direct-vs-ota-${fromDate}`} buildDoc={buildExportDoc} />
          </div>
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Direct revenue", value: formatMoney(summary.direct_revenue, currency) },
              { label: "OTA revenue", value: formatMoney(summary.ota_revenue, currency) },
              { label: "OTA commission", value: formatMoney(summary.ota_commission, currency) },
              { label: "Total net", value: formatMoney(summary.total_net, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                By channel · direct share {String(summary.direct_share_pct ?? 0)}%
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Channel</TableHead>
                    <TableHead>Bucket</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">Commission</TableHead>
                    <TableHead className="text-right">Net</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {channels.length === 0 ? (
                    <TableRow><TableCell colSpan={6} className="text-muted-foreground">No production in range.</TableCell></TableRow>
                  ) : channels.map((c: Record<string, unknown>) => (
                    <TableRow key={`${c.bucket}-${c.label}`}>
                      <TableCell className="font-medium">{String(c.label)}</TableCell>
                      <TableCell className="text-xs capitalize">{String(c.bucket).replace(/_/g, " ")}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(c.bookings)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(c.revenue, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(c.commission_estimate, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(c.net_revenue, currency)}</TableCell>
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
