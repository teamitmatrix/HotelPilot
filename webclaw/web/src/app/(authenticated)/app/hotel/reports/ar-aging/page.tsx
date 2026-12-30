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
  ReportExportButtons, ReportPageShell, todayIso,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getArAging } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function ArAgingReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeFolios;
  const [asOf, setAsOf] = useState(todayIso);

  const q = useQuery({
    queryKey: ["ar-aging", asOf],
    queryFn: () => getArAging(asOf),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const buckets = useMemo(() => (Array.isArray(q.data?.buckets) ? q.data.buckets : []), [q.data]);
  const folios = useMemo(() => (Array.isArray(q.data?.folios) ? q.data.folios : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "City ledger / AR aging",
      subtitle: `As of ${asOf}`,
      kpis: [
        { label: "Open folios", value: summary.folios ?? 0 },
        { label: "Total balance", value: formatMoney(summary.total_balance, currency) },
      ],
      sheets: [
        {
          name: "Buckets",
          headers: ["Bucket", "Folios", "Balance"],
          rows: buckets.map((b: Record<string, unknown>) => [b.label, b.folios, b.balance]),
        },
        {
          name: "Folios",
          headers: ["Guest", "Room", "Check-out", "Days past", "Bucket", "Balance"],
          rows: folios.map((f: Record<string, unknown>) => [
            f.guest_name, f.room_number, f.check_out, f.days_past, f.bucket, f.balance,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="City ledger / AR aging"
      subtitle="Open guest folio balances aged from checkout date"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <Label className="text-xs text-muted-foreground">As of</Label>
            <Input type="date" className="w-[150px]" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          </div>
          <ReportExportButtons disabled={!ready} filename={`ar-aging-${asOf}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load AR aging.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {buckets.map((b: Record<string, unknown>) => (
              <Card key={String(b.label)}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">{String(b.label)}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{formatMoney(b.balance, currency)}</div>
                  <p className="text-xs text-muted-foreground">{String(b.folios)} folios</p>
                </CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">Open balances</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Guest</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead>Check-out</TableHead>
                    <TableHead className="text-right">Days</TableHead>
                    <TableHead>Bucket</TableHead>
                    <TableHead className="text-right">Balance</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {folios.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-muted-foreground">No open balances.</TableCell>
                    </TableRow>
                  ) : (
                    folios.map((f: Record<string, unknown>) => (
                      <TableRow key={String(f.folio_id)}>
                        <TableCell className="font-medium">{String(f.guest_name)}</TableCell>
                        <TableCell>{String(f.room_number || "—")}</TableCell>
                        <TableCell>{String(f.check_out || "")}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.days_past)}</TableCell>
                        <TableCell>{String(f.bucket)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(f.balance, currency)}</TableCell>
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
