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
import { getLosMix } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

function monthStart() {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10);
}

export default function LosMixReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const [fromDate, setFromDate] = useState(monthStart);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["los-mix", fromDate, toDate],
    queryFn: () => getLosMix(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const buckets = useMemo(
    () => (Array.isArray(q.data?.buckets) ? q.data.buckets : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Length-of-stay mix",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Bookings", value: summary.bookings ?? 0 },
        { label: "Room nights", value: summary.room_nights ?? 0 },
        { label: "ALOS", value: summary.alos ?? 0 },
      ],
      sheets: [
        {
          name: "LOS mix",
          headers: ["Bucket", "Bookings", "Share %", "Room nights", "Revenue"],
          rows: buckets.map((b: Record<string, unknown>) => [
            b.label, b.bookings, b.share_pct, b.room_nights, b.revenue,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Length-of-stay mix"
      subtitle="Stay-length distribution for overlapping reservations"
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
          <ReportExportButtons disabled={!ready} filename={`los-mix-${fromDate}`} buildDoc={buildExportDoc} />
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
          <CardContent className="p-6 text-sm text-destructive">Could not load LOS mix.</CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Bookings", value: String(summary.bookings ?? 0) },
              { label: "Room nights", value: String(summary.room_nights ?? 0) },
              { label: "ALOS", value: String(summary.alos ?? 0) },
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
              <CardTitle className="text-base">By length of stay</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Bucket</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Share %</TableHead>
                    <TableHead className="text-right">Room nights</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {buckets.map((b: Record<string, unknown>) => (
                    <TableRow key={String(b.label)}>
                      <TableCell className="font-medium">{String(b.label)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(b.bookings)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(b.share_pct)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(b.room_nights)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(b.revenue, currency)}</TableCell>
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
