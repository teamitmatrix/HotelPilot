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
import { getAncillaryUpsell } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/ancillary-upsell";

export default function AncillaryUpsellReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["ancillary-upsell", fromDate, toDate],
    queryFn: () => getAncillaryUpsell(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const byKind = useMemo(() => (Array.isArray(q.data?.upsells_by_kind) ? q.data.upsells_by_kind : []), [q.data]);
  const byType = useMemo(() => (Array.isArray(q.data?.charges_by_type) ? q.data.charges_by_type : []), [q.data]);
  const lines = useMemo(() => (Array.isArray(q.data?.upsell_lines) ? q.data.upsell_lines : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Ancillary / upsell revenue",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Upsell revenue", value: formatMoney(summary.upsell_revenue, currency) },
        { label: "Ancillary revenue", value: formatMoney(summary.ancillary_revenue, currency) },
        { label: "Total extra", value: formatMoney(summary.total_extra_revenue, currency) },
      ],
      sheets: [
        {
          name: "Upsells by kind",
          headers: ["Kind", "Count", "Revenue"],
          rows: byKind.map((r: Record<string, unknown>) => [r.kind, r.count, r.revenue]),
        },
        {
          name: "Charges by type",
          headers: ["Type", "Lines", "Revenue"],
          rows: byType.map((r: Record<string, unknown>) => [r.charge_type, r.lines, r.revenue]),
        },
        {
          name: "Upsell lines",
          headers: ["When", "Kind", "Title", "Amount", "Reservation"],
          rows: lines.map((r: Record<string, unknown>) => [
            r.created_at, r.kind, r.title, r.amount, r.reservation_id,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Ancillary / upsell revenue"
      subtitle="Accepted upsells plus F&B/other folio charges (upsell postings excluded from ancillary)"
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
            <ReportExportButtons disabled={!ready} filename={`ancillary-upsell-${fromDate}`} buildDoc={buildExportDoc} />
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
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Upsell revenue", value: formatMoney(summary.upsell_revenue, currency) },
              { label: "Ancillary revenue", value: formatMoney(summary.ancillary_revenue, currency) },
              { label: "Total extra", value: formatMoney(summary.total_extra_revenue, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Upsells by kind</CardTitle></CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Kind</TableHead>
                      <TableHead className="text-right">Count</TableHead>
                      <TableHead className="text-right">Revenue</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {byKind.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No upsells.</TableCell></TableRow>
                    ) : byKind.map((r: Record<string, unknown>) => (
                      <TableRow key={String(r.kind)}>
                        <TableCell className="capitalize">{String(r.kind).replace(/_/g, " ")}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(r.count)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(r.revenue, currency)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Folio charges (F&B / other)</CardTitle></CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Type</TableHead>
                      <TableHead className="text-right">Lines</TableHead>
                      <TableHead className="text-right">Revenue</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {byType.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No ancillary charges.</TableCell></TableRow>
                    ) : byType.map((r: Record<string, unknown>) => (
                      <TableRow key={String(r.charge_type)}>
                        <TableCell className="uppercase">{String(r.charge_type)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(r.lines)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(r.revenue, currency)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </ReportPageShell>
  );
}
