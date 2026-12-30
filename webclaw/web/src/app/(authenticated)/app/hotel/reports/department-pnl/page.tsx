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
import { getDepartmentPnl } from "@/lib/p3-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

export default function DepartmentPnlPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["department-pnl", fromDate, toDate],
    queryFn: () => getDepartmentPnl(fromDate, toDate),
    enabled: canView,
  });

  const hotel = (q.data?.hotel || {}) as { currency?: string };
  const currency = hotelCurrency(hotel.currency);
  const summary = (q.data?.summary || {}) as Record<string, ReportCell>;
  const departments = useMemo(
    () => (Array.isArray(q.data?.departments) ? (q.data.departments as Record<string, unknown>[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Department / cost-center P&L",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Debit", value: formatMoney(summary.debit_total, currency) },
        { label: "Credit", value: formatMoney(summary.credit_total, currency) },
        { label: "Net", value: formatMoney(summary.net_total, currency) },
      ],
      sheets: [{
        name: "Departments",
        headers: ["Code", "Department", "Debit", "Credit", "Net"],
        rows: departments.map((d) => [
          d.code, d.name, d.debit, d.credit, d.net,
        ] as ReportCell[]),
      }],
    };
  }

  return (
    <ReportPageShell
      title="Department / cost-center P&L"
      subtitle="GL actuals rolled up by cost center for the selected period"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`department-pnl-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Ledger or report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load department P&amp;L.</CardContent></Card>
      ) : q.data?.available === false ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground">{String(q.data?.message || "Not available.")}</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Debit total", value: formatMoney(summary.debit_total, currency) },
              { label: "Credit total", value: formatMoney(summary.credit_total, currency) },
              { label: "Net", value: formatMoney(summary.net_total, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle className="text-base">By department</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Code</TableHead>
                    <TableHead>Department</TableHead>
                    <TableHead className="text-right">Debit</TableHead>
                    <TableHead className="text-right">Credit</TableHead>
                    <TableHead className="text-right">Net</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {departments.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No GL activity in range.</TableCell></TableRow>
                  ) : departments.map((d) => (
                    <TableRow key={String(d.cost_center_id || d.name)}>
                      <TableCell>{String(d.code || "—")}</TableCell>
                      <TableCell className="font-medium">{String(d.name)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(d.debit, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(d.credit, currency)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(d.net, currency)}</TableCell>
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
