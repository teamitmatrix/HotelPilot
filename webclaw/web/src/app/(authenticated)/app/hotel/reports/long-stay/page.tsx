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
import { getLongStayPerformance } from "@/lib/p3-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function LongStayPerformancePage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canManageHotel;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["long-stay-performance", fromDate, toDate],
    queryFn: () => getLongStayPerformance(fromDate, toDate),
    enabled: canView,
  });

  const hotel = (q.data?.hotel || {}) as { currency?: string };
  const currency = hotelCurrency(hotel.currency);
  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const segments = useMemo(
    () => (Array.isArray(q.data?.by_segment) ? (q.data.by_segment as Record<string, unknown>[]) : []),
    [q.data],
  );
  const byBasis = useMemo(
    () => (Array.isArray(q.data?.by_charge_basis) ? (q.data.by_charge_basis as Record<string, unknown>[]) : []),
    [q.data],
  );
  const stays = useMemo(
    () => (Array.isArray(q.data?.long_stay_stays) ? (q.data.long_stay_stays as Record<string, unknown>[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Long-stay / weekly-monthly performance",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Room nights", value: summary.room_nights ?? 0 },
        { label: "Long-stay nights", value: summary.long_stay_room_nights ?? 0 },
        { label: "Long-stay share %", value: summary.long_stay_share_pct ?? 0 },
        { label: "Long-stay revenue", value: formatMoney(summary.long_stay_revenue, currency) },
      ],
      sheets: [
        {
          name: "Segments",
          headers: ["Segment", "Bookings", "Room nights", "Revenue", "ADR", "Share %"],
          rows: segments.map((r) => [
            r.label, r.bookings, r.room_nights, r.revenue, r.adr, r.share_pct,
          ] as ReportCell[]),
        },
        {
          name: "Charge basis",
          headers: ["Basis", "Bookings", "Room nights", "Revenue", "ADR"],
          rows: byBasis.map((r) => [
            r.charge_basis, r.bookings, r.room_nights, r.revenue, r.adr,
          ] as ReportCell[]),
        },
        {
          name: "Long stays",
          headers: ["Check-in", "Check-out", "LOS", "Segment", "Basis", "Revenue"],
          rows: stays.map((r) => [
            r.check_in, r.check_out, r.los, r.segment, r.charge_basis, r.revenue,
          ] as ReportCell[]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Long-stay / weekly-monthly performance"
      subtitle="Short vs weekly vs monthly stay production for overlapping reservations"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`long-stay-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load long-stay report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Long-stay bookings", value: String(summary.long_stay_bookings ?? 0) },
              { label: "Long-stay nights", value: String(summary.long_stay_room_nights ?? 0) },
              { label: "Long-stay share", value: `${String(summary.long_stay_share_pct ?? 0)}%` },
              { label: "Long-stay revenue", value: formatMoney(summary.long_stay_revenue, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>

          <Card>
            <CardHeader><CardTitle className="text-base">By stay segment</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Segment</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Nights</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">ADR</TableHead>
                    <TableHead className="text-right">Share</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {segments.map((r) => (
                    <TableRow key={String(r.key)}>
                      <TableCell className="font-medium">{String(r.label)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.bookings)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.room_nights)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.revenue, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.adr, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.share_pct)}%</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">By rate charge basis</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Basis</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Nights</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">ADR</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {byBasis.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No charge-basis data (LOS buckets still apply).</TableCell></TableRow>
                  ) : byBasis.map((r) => (
                    <TableRow key={String(r.charge_basis)}>
                      <TableCell className="font-medium capitalize">{String(r.charge_basis)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.bookings)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(r.room_nights)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.revenue, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.adr, currency)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Long-stay detail</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Stay</TableHead>
                    <TableHead>LOS</TableHead>
                    <TableHead>Segment</TableHead>
                    <TableHead>Basis</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {stays.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No weekly/monthly stays in range.</TableCell></TableRow>
                  ) : stays.map((r) => (
                    <TableRow key={String(r.reservation_id)}>
                      <TableCell>{String(r.check_in)} → {String(r.check_out)}</TableCell>
                      <TableCell className="tabular-nums">{String(r.los)}</TableCell>
                      <TableCell className="capitalize">{String(r.segment).replace("_", " ")}</TableCell>
                      <TableCell className="capitalize">{String(r.charge_basis)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.revenue, currency)}</TableCell>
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
