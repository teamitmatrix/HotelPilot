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
import { getMultiPropertyConsolidation } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/multi-property";

export default function MultiPropertyReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["multi-property", fromDate, toDate],
    queryFn: () => getMultiPropertyConsolidation(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const branches = useMemo(() => (Array.isArray(q.data?.branches) ? q.data.branches : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Multi-property consolidation",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Properties", value: summary.properties ?? 0 },
        { label: "Room revenue", value: formatMoney(summary.room_revenue, currency) },
        { label: "Occupancy", value: `${summary.occupancy_pct ?? 0}%` },
        { label: "ADR", value: formatMoney(summary.adr, currency) },
        { label: "RevPAR", value: formatMoney(summary.revpar, currency) },
      ],
      sheets: [
        {
          name: "Branches",
          headers: ["Property", "Revenue", "Occ %", "ADR", "RevPAR", "Sold", "Available"],
          rows: branches.map((b: Record<string, unknown>) => [
            b.hotel_name, b.room_revenue, b.occupancy_pct, b.adr, b.revpar,
            b.rooms_sold, b.rooms_available,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Multi-property consolidation"
      subtitle="Owner rollup of occupancy, ADR, RevPAR, and room revenue by branch"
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
            <ReportExportButtons disabled={!ready} filename={`multi-property-${fromDate}`} buildDoc={buildExportDoc} />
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
          <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {[
              { label: "Properties", value: String(summary.properties ?? 0) },
              { label: "Room revenue", value: formatMoney(summary.room_revenue, currency) },
              { label: "Occupancy", value: `${summary.occupancy_pct ?? 0}%` },
              { label: "ADR", value: formatMoney(summary.adr, currency) },
              { label: "RevPAR", value: formatMoney(summary.revpar, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">By property</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Property</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">Occ %</TableHead>
                    <TableHead className="text-right">ADR</TableHead>
                    <TableHead className="text-right">RevPAR</TableHead>
                    <TableHead className="text-right">Sold</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {branches.length === 0 ? (
                    <TableRow><TableCell colSpan={6} className="text-muted-foreground">No branch data.</TableCell></TableRow>
                  ) : branches.map((b: Record<string, unknown>) => (
                    <TableRow key={String(b.property_id)}>
                      <TableCell className="font-medium">{String(b.hotel_name || b.property_id)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(b.room_revenue, hotelCurrency(b.currency))}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(b.occupancy_pct ?? 0)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(b.adr, hotelCurrency(b.currency))}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(b.revpar, hotelCurrency(b.currency))}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(b.rooms_sold ?? 0)}</TableCell>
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
