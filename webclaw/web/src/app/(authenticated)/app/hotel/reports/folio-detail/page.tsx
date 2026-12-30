"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell, todayIso, monthStartIso,
} from "@/components/hotel/report-page-shell";
import { ReportDatePresets } from "@/components/hotel/report-date-presets";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getFolioDetail } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/folio-detail";

export default function FolioDetailReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canSeeFolios;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);
  const [status, setStatus] = useState("all");

  const q = useQuery({
    queryKey: ["folio-detail", fromDate, toDate, status],
    queryFn: () =>
      getFolioDetail({
        fromDate,
        toDate,
        status: status === "all" ? undefined : status,
      }),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const folios = useMemo(() => (Array.isArray(q.data?.folios) ? q.data.folios : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    const chargeRows: unknown[][] = [];
    for (const f of folios) {
      for (const c of f.charges || []) {
        chargeRows.push([
          f.folio_id, f.guest_name, f.room_number, c.posting_date, c.charge_type, c.description, c.amount,
        ]);
      }
    }
    return {
      title: "Guest folio detail",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Folios", value: summary.folios ?? 0 },
        { label: "Open balance", value: formatMoney(summary.open_balance, currency) },
        { label: "Charges", value: summary.total_charges ?? 0 },
      ],
      sheets: [
        {
          name: "Folios",
          headers: ["Folio", "Guest", "Room", "Status", "Balance", "Check-in", "Check-out", "Charges", "Payments"],
          rows: folios.map((f: Record<string, unknown>) => [
            f.folio_id, f.guest_name, f.room_number, f.folio_status, f.balance,
            f.check_in, f.check_out, f.charge_count, f.payment_count,
          ]),
        },
        {
          name: "Charges",
          headers: ["Folio", "Guest", "Room", "Date", "Type", "Description", "Amount"],
          rows: chargeRows,
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Guest folio detail"
      subtitle="Folio statements with charges and payments for export"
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
            <div>
              <Label className="text-xs text-muted-foreground">Status</Label>
              <Select value={status} onValueChange={setStatus}>
                <SelectTrigger className="w-[120px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All</SelectItem>
                  <SelectItem value="open">Open</SelectItem>
                  <SelectItem value="closed">Closed</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <ReportExportButtons disabled={!ready} filename={`folio-detail-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load folio detail.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Folios", value: String(summary.folios ?? 0) },
              { label: "Open balance", value: formatMoney(summary.open_balance, currency) },
              { label: "Charge lines", value: String(summary.total_charges ?? 0) },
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
            <CardHeader><CardTitle className="text-base">Folios</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Guest</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Balance</TableHead>
                    <TableHead className="text-right">Charges</TableHead>
                    <TableHead className="text-right">Payments</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {folios.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-muted-foreground">No folios in range.</TableCell>
                    </TableRow>
                  ) : (
                    folios.map((f: Record<string, unknown>) => (
                      <TableRow key={String(f.folio_id)}>
                        <TableCell className="font-medium">{String(f.guest_name)}</TableCell>
                        <TableCell>{String(f.room_number || "—")}</TableCell>
                        <TableCell>{String(f.folio_status)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(f.balance, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.charge_count)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(f.payment_count)}</TableCell>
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
