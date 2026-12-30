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
import { getPackagePromotionPerformance } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/promo-performance";

export default function PromoPerformanceReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["promo-performance", fromDate, toDate],
    queryFn: () => getPackagePromotionPerformance(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const promotions = useMemo(() => (Array.isArray(q.data?.promotions) ? q.data.promotions : []), [q.data]);
  const packages = useMemo(() => (Array.isArray(q.data?.packages) ? q.data.packages : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Package / promotion performance",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Promo bookings", value: summary.promo_bookings ?? 0 },
        { label: "Promo revenue", value: formatMoney(summary.promo_revenue, currency) },
        { label: "Package bookings", value: summary.package_bookings ?? 0 },
      ],
      sheets: [
        {
          name: "Promotions",
          headers: ["Code", "Bookings", "Nights", "Revenue", "ADR"],
          rows: promotions.map((p: Record<string, unknown>) => [
            p.code, p.bookings, p.room_nights, p.revenue, p.adr,
          ]),
        },
        {
          name: "Packages",
          headers: ["Code", "Name", "Bookings", "Nights", "Revenue", "ADR"],
          rows: packages.map((p: Record<string, unknown>) => [
            p.code, p.name, p.bookings, p.room_nights, p.revenue, p.adr,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Package / promotion performance"
      subtitle="Bookings and revenue tagged with promo codes or packages"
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
            <ReportExportButtons disabled={!ready} filename={`promo-performance-${fromDate}`} buildDoc={buildExportDoc} />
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
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Promo bookings", value: String(summary.promo_bookings ?? 0) },
              { label: "Promo revenue", value: formatMoney(summary.promo_revenue, currency) },
              { label: "Package bookings", value: String(summary.package_bookings ?? 0) },
              { label: "Package revenue", value: formatMoney(summary.package_revenue, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Promotions</CardTitle></CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Code</TableHead>
                      <TableHead className="text-right">Bookings</TableHead>
                      <TableHead className="text-right">Revenue</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {promotions.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No promo usage in range.</TableCell></TableRow>
                    ) : promotions.map((p: Record<string, unknown>) => (
                      <TableRow key={String(p.code)}>
                        <TableCell className="font-mono text-xs">{String(p.code)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(p.bookings)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(p.revenue, currency)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Packages</CardTitle></CardHeader>
              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Package</TableHead>
                      <TableHead className="text-right">Bookings</TableHead>
                      <TableHead className="text-right">Revenue</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {packages.length === 0 ? (
                      <TableRow><TableCell colSpan={3} className="text-muted-foreground">No package bookings in range.</TableCell></TableRow>
                    ) : packages.map((p: Record<string, unknown>) => (
                      <TableRow key={String(p.package_id || p.code)}>
                        <TableCell>
                          <div className="font-medium">{String(p.name)}</div>
                          <div className="font-mono text-xs text-muted-foreground">{String(p.code)}</div>
                        </TableCell>
                        <TableCell className="text-right tabular-nums">{String(p.bookings)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(p.revenue, currency)}</TableCell>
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
