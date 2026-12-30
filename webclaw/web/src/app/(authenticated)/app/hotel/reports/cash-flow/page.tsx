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
import { fetchApi } from "@/lib/api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

type CfLine = { account?: string; label?: string; amount?: string; category?: string };

export default function CashFlowReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["report-cash-flow", fromDate, toDate],
    queryFn: () => fetchApi(`/erpclaw/cash-flow?from_date=${fromDate}&to_date=${toDate}`),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.currency);
  const operating = useMemo(
    () => (Array.isArray(q.data?.operating) ? (q.data.operating as CfLine[]) : Array.isArray(q.data?.lines) ? (q.data.lines as CfLine[]) : []),
    [q.data],
  );
  const investing = useMemo(
    () => (Array.isArray(q.data?.investing) ? (q.data.investing as CfLine[]) : []),
    [q.data],
  );
  const financing = useMemo(
    () => (Array.isArray(q.data?.financing) ? (q.data.financing as CfLine[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    const all = [
      ...operating.map((r) => ["Operating", r.account || r.label || "", r.amount] as ReportCell[]),
      ...investing.map((r) => ["Investing", r.account || r.label || "", r.amount] as ReportCell[]),
      ...financing.map((r) => ["Financing", r.account || r.label || "", r.amount] as ReportCell[]),
    ];
    return {
      title: "Cash flow",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Net cash", value: formatMoney(q.data?.net_cash ?? q.data?.net_change, currency) },
        { label: "Operating", value: formatMoney(q.data?.operating_total, currency) },
      ],
      sheets: [{ name: "Cash flow", headers: ["Section", "Line", "Amount"], rows: all }],
    };
  }

  function Section({ title, rows }: { title: string; rows: CfLine[] }) {
    if (!rows.length && title !== "Operating") return null;
    return (
      <Card>
        <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Line</TableHead>
                <TableHead className="text-right">Amount</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.length === 0 ? (
                <TableRow><TableCell colSpan={2} className="text-muted-foreground">No lines.</TableCell></TableRow>
              ) : rows.map((r, i) => (
                <TableRow key={`${title}-${i}`}>
                  <TableCell>{r.account || r.label || r.category || "—"}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatMoney(r.amount, currency)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    );
  }

  return (
    <ReportPageShell
      title="Cash flow"
      subtitle="Operating, investing, and financing cash movements (ERP read-only)"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`cash-flow-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Ledger or report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load cash flow. Ensure the company ledger is set up.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">Net cash</CardTitle></CardHeader>
              <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{formatMoney(q.data?.net_cash ?? q.data?.net_change, currency)}</div></CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">Operating total</CardTitle></CardHeader>
              <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{formatMoney(q.data?.operating_total, currency)}</div></CardContent>
            </Card>
          </div>
          <Section title="Operating" rows={operating} />
          <Section title="Investing" rows={investing} />
          <Section title="Financing" rows={financing} />
        </div>
      )}
    </ReportPageShell>
  );
}
