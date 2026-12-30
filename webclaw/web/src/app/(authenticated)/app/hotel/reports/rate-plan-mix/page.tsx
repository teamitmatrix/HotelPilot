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
import { getRatePlanMix } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

function monthStart() {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10);
}

export default function RatePlanMixReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const [fromDate, setFromDate] = useState(monthStart);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["rate-plan-mix", fromDate, toDate],
    queryFn: () => getRatePlanMix(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const plans = useMemo(
    () => (Array.isArray(q.data?.plans) ? q.data.plans : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Rate-plan mix",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Room nights", value: summary.room_nights ?? 0 },
        { label: "Revenue", value: formatMoney(summary.revenue, currency) },
        { label: "ADR", value: formatMoney(summary.adr, currency) },
        { label: "Plans", value: summary.plans ?? 0 },
      ],
      sheets: [
        {
          name: "Rate plans",
          headers: ["Plan", "Code", "Bookings", "Room nights", "Revenue", "ADR"],
          rows: plans.map((p: Record<string, unknown>) => [
            p.label, p.code, p.bookings, p.room_nights, p.revenue, p.adr,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Rate-plan mix"
      subtitle="Room nights and revenue by active rate plan (resolved per night)"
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
          <ReportExportButtons disabled={!ready} filename={`rate-plan-mix-${fromDate}`} buildDoc={buildExportDoc} />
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
          <CardContent className="p-6 text-sm text-destructive">Could not load rate-plan mix.</CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Room nights", value: String(summary.room_nights ?? 0) },
              { label: "Revenue", value: formatMoney(summary.revenue, currency) },
              { label: "ADR", value: formatMoney(summary.adr, currency) },
              { label: "Plans", value: String(summary.plans ?? 0) },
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
              <CardTitle className="text-base">By rate plan</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Plan</TableHead>
                    <TableHead>Code</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Room nights</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">ADR</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {plans.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-muted-foreground">No stays in range.</TableCell>
                    </TableRow>
                  ) : (
                    plans.map((p: Record<string, unknown>) => (
                      <TableRow key={String(p.rate_plan_id || p.code || p.label)}>
                        <TableCell className="font-medium">{String(p.label)}</TableCell>
                        <TableCell>{String(p.code || "")}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(p.bookings)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(p.room_nights)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(p.revenue, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(p.adr, currency)}</TableCell>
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
