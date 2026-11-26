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

export default function JournalsReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel;
  const [fromDate, setFromDate] = useState(monthStartIso);
  const [toDate, setToDate] = useState(todayIso);

  const q = useQuery({
    queryKey: ["report-journals", fromDate, toDate],
    queryFn: () =>
      fetchApi(`/erpclaw/list-journal-entries?from_date=${fromDate}&to_date=${toDate}&limit=200`),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.currency);
  const entries = useMemo(() => {
    const raw = q.data?.journal_entries || q.data?.entries || q.data?.items || q.data?.journals || [];
    return Array.isArray(raw) ? (raw as Record<string, unknown>[]) : [];
  }, [q.data]);
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Journal entries",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [{ label: "Entries", value: entries.length }],
      sheets: [{
        name: "Journals",
        headers: ["Date", "Number", "Status", "Narration", "Debit", "Credit"],
        rows: entries.map((e) => [
          String(e.posting_date || e.date || e.entry_date || ""),
          String(e.entry_number || e.number || e.id || ""),
          String(e.status || ""),
          String(e.narration || e.remarks || e.description || ""),
          e.total_debit ?? e.debit,
          e.total_credit ?? e.credit,
        ] as ReportCell[]),
      }],
    };
  }

  return (
    <ReportPageShell
      title="Journal entries"
      subtitle="Read-only journal list from the property ERP company"
      actions={
        <div className="flex flex-wrap items-end gap-3">
          <ReportDateRange fromDate={fromDate} toDate={toDate} onFromChange={setFromDate} onToChange={setToDate} />
          <ReportExportButtons disabled={!ready} filename={`journals-${fromDate}`} buildDoc={buildExportDoc} />
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Ledger or report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load journals.</CardContent></Card>
      ) : (
        <Card>
          <CardHeader><CardTitle className="text-base">Entries ({entries.length})</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Date</TableHead>
                  <TableHead>Number</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Narration</TableHead>
                  <TableHead className="text-right">Debit</TableHead>
                  <TableHead className="text-right">Credit</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {entries.length === 0 ? (
                  <TableRow><TableCell colSpan={6} className="text-muted-foreground">No journal entries in range.</TableCell></TableRow>
                ) : entries.map((e, i) => (
                  <TableRow key={String(e.id || i)}>
                    <TableCell>{String(e.posting_date || e.date || e.entry_date || "—")}</TableCell>
                    <TableCell className="font-medium">{String(e.entry_number || e.number || e.id || "—")}</TableCell>
                    <TableCell>{String(e.status || "—")}</TableCell>
                    <TableCell className="max-w-[280px] truncate text-sm">{String(e.narration || e.remarks || e.description || "—")}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatMoney(e.total_debit ?? e.debit, currency)}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatMoney(e.total_credit ?? e.credit, currency)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </ReportPageShell>
  );
}
