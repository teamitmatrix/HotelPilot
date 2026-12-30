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
import { getPaymentMix } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/payment-mix";

export default function PaymentMixReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeFolios;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);

  const q = useQuery({
    queryKey: ["payment-mix", fromDate, toDate],
    queryFn: () => getPaymentMix(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const methods = useMemo(() => (Array.isArray(q.data?.methods) ? q.data.methods : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Payment method mix",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Payments", value: summary.payments ?? 0 },
        { label: "Amount", value: formatMoney(summary.amount, currency) },
      ],
      sheets: [
        {
          name: "Methods",
          headers: ["Method", "Count", "Amount", "Share %"],
          rows: methods.map((m: Record<string, unknown>) => [m.method, m.count, m.amount, m.share_pct]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Payment method mix"
      subtitle="Posted payments by cash / card / bank / other"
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
            <ReportExportButtons disabled={!ready} filename={`payment-mix-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load payment mix.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {[
              { label: "Payments", value: String(summary.payments ?? 0) },
              { label: "Amount", value: formatMoney(summary.amount, currency) },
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
            <CardHeader><CardTitle className="text-base">By method</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Method</TableHead>
                    <TableHead className="text-right">Count</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    <TableHead className="text-right">Share %</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {methods.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={4} className="text-muted-foreground">No payments in range.</TableCell>
                    </TableRow>
                  ) : (
                    methods.map((m: Record<string, unknown>) => (
                      <TableRow key={String(m.method)}>
                        <TableCell className="font-medium capitalize">{String(m.method)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(m.count)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(m.amount, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(m.share_pct)}</TableCell>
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
