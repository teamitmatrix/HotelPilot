"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell, todayIso, monthStartIso,
} from "@/components/hotel/report-page-shell";
import { ReportDatePresets } from "@/components/hotel/report-date-presets";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getCompetitorShopping } from "@/lib/p3-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/competitor-shopping";

export default function CompetitorShoppingReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["competitor-shopping", fromDate, toDate],
    queryFn: () => getCompetitorShopping(fromDate, toDate),
    enabled: canView,
  });

  const hotel = (q.data?.hotel || {}) as { currency?: string };
  const currency = hotelCurrency(hotel.currency);
  const byDate = useMemo(
    () => (Array.isArray(q.data?.by_date) ? (q.data.by_date as Record<string, unknown>[]) : []),
    [q.data],
  );
  const byComp = useMemo(
    () => (Array.isArray(q.data?.by_competitor) ? (q.data.by_competitor as Record<string, unknown>[]) : []),
    [q.data],
  );
  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Competitor rate shopping",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Observations", value: summary.observation_count ?? 0 },
        { label: "Competitors", value: summary.competitor_count ?? 0 },
        { label: "Days", value: summary.days_covered ?? 0 },
      ],
      sheets: [
        {
          name: "By date",
          headers: ["Date", "Comp avg", "Comp min", "Comp max", "Own avg", "Gap", "Count"],
          rows: byDate.map((r) => [
            r.stay_date, r.competitor_avg, r.competitor_min, r.competitor_max,
            r.own_avg, r.parity_gap, r.observation_count,
          ] as ReportCell[]),
        },
        {
          name: "By competitor",
          headers: ["Competitor", "Observations", "Avg rate"],
          rows: byComp.map((r) => [r.name, r.observations, r.avg_rate] as ReportCell[]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Competitor rate shopping"
      subtitle="Own rates vs competitor observations by stay date"
      actions={
        <div className="flex flex-col items-end gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href="/app/hotel/inventory/competitors">Manage competitors</Link>
          </Button>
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
            <ReportExportButtons disabled={!ready} filename={`competitor-shopping-${fromDate}`} buildDoc={buildExportDoc} />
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
              { label: "Observations", value: String(summary.observation_count ?? 0) },
              { label: "Competitors", value: String(summary.competitor_count ?? 0) },
              { label: "Days covered", value: String(summary.days_covered ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">Parity by date</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead className="text-right">Comp avg</TableHead>
                    <TableHead className="text-right">Own avg</TableHead>
                    <TableHead className="text-right">Gap</TableHead>
                    <TableHead className="text-right">Obs</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byDate.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No observations in range. Log rates under Inventory → Competitor rates.</TableCell></TableRow>
                  ) : byDate.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.stay_date)}>
                      <TableCell>{String(r.stay_date)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.competitor_avg, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.own_avg, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.parity_gap != null ? formatMoney(r.parity_gap, currency) : "—"}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.observation_count)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-base">By competitor</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Competitor</TableHead>
                    <TableHead className="text-right">Observations</TableHead>
                    <TableHead className="text-right">Avg rate</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byComp.length === 0 ? (
                    <TableRow><TableCell colSpan={3} className="text-muted-foreground">No competitors.</TableCell></TableRow>
                  ) : byComp.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.competitor_id)}>
                      <TableCell className="font-medium">{String(r.name)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.observations)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.avg_rate, currency)}</TableCell>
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
