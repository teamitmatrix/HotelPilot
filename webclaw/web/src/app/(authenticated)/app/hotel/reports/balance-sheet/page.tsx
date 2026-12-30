"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell, todayIso,
} from "@/components/hotel/report-page-shell";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { fetchApi } from "@/lib/api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import type { ReportCell, ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

type BsLine = { account?: string; account_id?: string; amount?: string; balance?: string };

export default function BalanceSheetReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel;
  const [asOf, setAsOf] = useState(todayIso);

  const q = useQuery({
    queryKey: ["report-balance-sheet", asOf],
    queryFn: () => fetchApi(`/erpclaw/balance-sheet?as_of_date=${asOf}`),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.currency);
  const assets = useMemo(
    () => (Array.isArray(q.data?.assets) ? (q.data.assets as BsLine[]) : []),
    [q.data],
  );
  const liabilities = useMemo(
    () => (Array.isArray(q.data?.liabilities) ? (q.data.liabilities as BsLine[]) : []),
    [q.data],
  );
  const equity = useMemo(
    () => (Array.isArray(q.data?.equity) ? (q.data.equity as BsLine[]) : []),
    [q.data],
  );
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function lineAmt(row: BsLine) {
    return row.amount ?? row.balance ?? "0";
  }

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Balance sheet",
      subtitle: `As of ${asOf}`,
      kpis: [
        { label: "Assets", value: formatMoney(q.data?.assets_total ?? q.data?.total_assets, currency) },
        { label: "Liabilities", value: formatMoney(q.data?.liabilities_total ?? q.data?.total_liabilities, currency) },
        { label: "Equity", value: formatMoney(q.data?.equity_total ?? q.data?.total_equity, currency) },
      ],
      sheets: [
        {
          name: "Assets",
          headers: ["Account", "Amount"],
          rows: assets.map((r) => [r.account || "", formatMoney(lineAmt(r), currency)] as ReportCell[]),
        },
        {
          name: "Liabilities",
          headers: ["Account", "Amount"],
          rows: liabilities.map((r) => [r.account || "", formatMoney(lineAmt(r), currency)] as ReportCell[]),
        },
        {
          name: "Equity",
          headers: ["Account", "Amount"],
          rows: equity.map((r) => [r.account || "", formatMoney(lineAmt(r), currency)] as ReportCell[]),
        },
      ],
    };
  }

  function Section({ title, rows }: { title: string; rows: BsLine[] }) {
    return (
      <Card>
        <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Account</TableHead>
                <TableHead className="text-right">Amount</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.length === 0 ? (
                <TableRow><TableCell colSpan={2} className="text-muted-foreground">No lines.</TableCell></TableRow>
              ) : rows.map((r, i) => (
                <TableRow key={`${title}-${i}`}>
                  <TableCell>{r.account || "—"}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatMoney(lineAmt(r), currency)}</TableCell>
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
      title="Balance sheet"
      subtitle="Assets, liabilities, and equity as of a date (ERP read-only)"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <Label className="text-xs text-muted-foreground">As of</Label>
            <Input type="date" className="w-[150px]" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          </div>
          <ReportExportButtons disabled={!ready} filename={`balance-sheet-${asOf}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Ledger or report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load balance sheet. Ensure chart of accounts is set up.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Assets", value: formatMoney(q.data?.assets_total ?? q.data?.total_assets, currency) },
              { label: "Liabilities", value: formatMoney(q.data?.liabilities_total ?? q.data?.total_liabilities, currency) },
              { label: "Equity", value: formatMoney(q.data?.equity_total ?? q.data?.total_equity, currency) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <Section title="Assets" rows={assets} />
          <Section title="Liabilities" rows={liabilities} />
          <Section title="Equity" rows={equity} />
        </div>
      )}
    </ReportPageShell>
  );
}
