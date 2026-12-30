"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell,
} from "@/components/hotel/report-page-shell";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getBudgetVsActual } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function BudgetVsActualReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const [fyId, setFyId] = useState<string>("");

  const q = useQuery({
    queryKey: ["budget-vs-actual", fyId],
    queryFn: () => getBudgetVsActual(fyId || undefined),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const lines = useMemo(() => (Array.isArray(q.data?.lines) ? q.data.lines : []), [q.data]);
  const fys = useMemo(
    () => (Array.isArray(q.data?.fiscal_years) ? q.data.fiscal_years : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const available = !!q.data?.available;
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  // Sync default FY once loaded
  const activeFy = fyId || String(q.data?.fiscal_year?.id || "");

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Budget vs actual",
      subtitle: String(q.data?.fiscal_year?.name || "Fiscal year"),
      kpis: [
        { label: "Budget", value: formatMoney(summary.budget_total, currency) },
        { label: "Actual", value: formatMoney(summary.actual_total, currency) },
        { label: "Variance", value: formatMoney(summary.variance_total, currency) },
      ],
      sheets: [
        {
          name: "Lines",
          headers: ["Account", "Code", "Cost center", "Budget", "Actual", "Variance"],
          rows: lines.map((r: Record<string, unknown>) => [
            r.account_name, r.account_code, r.cost_center, r.budget, r.actual, r.variance,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Budget vs actual"
      subtitle="ERP account budgets compared to GL actuals for the selected fiscal year"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <Label className="text-xs text-muted-foreground">Fiscal year</Label>
            <Select
              value={activeFy || "__none"}
              onValueChange={(v) => setFyId(v === "__none" ? "" : v)}
            >
              <SelectTrigger className="w-[220px]"><SelectValue placeholder="Select FY" /></SelectTrigger>
              <SelectContent>
                {fys.length === 0 ? (
                  <SelectItem value="__none">No fiscal years</SelectItem>
                ) : fys.map((fy: { id: string; name: string }) => (
                  <SelectItem key={fy.id} value={fy.id}>{fy.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <ReportExportButtons disabled={!ready || !available} filename="budget-vs-actual" buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load report.</CardContent></Card>
      ) : !available ? (
        <Card>
          <CardContent className="p-6 text-sm text-muted-foreground">
            {String(q.data?.message || "No budgets configured for this property yet.")}
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Budget total", value: formatMoney(summary.budget_total, currency) },
              { label: "Actual total", value: formatMoney(summary.actual_total, currency) },
              { label: "Variance", value: formatMoney(summary.variance_total, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">Account lines</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Account</TableHead>
                    <TableHead>Cost center</TableHead>
                    <TableHead className="text-right">Budget</TableHead>
                    <TableHead className="text-right">Actual</TableHead>
                    <TableHead className="text-right">Variance</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {lines.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No lines.</TableCell></TableRow>
                  ) : lines.map((r: Record<string, unknown>, i: number) => (
                    <TableRow key={`${r.account_code}-${i}`}>
                      <TableCell>
                        <div className="font-medium">{String(r.account_name)}</div>
                        <div className="text-xs text-muted-foreground">{String(r.account_code || "")}</div>
                      </TableCell>
                      <TableCell>{String(r.cost_center || "—")}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.budget, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.actual, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.variance, currency)}</TableCell>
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
