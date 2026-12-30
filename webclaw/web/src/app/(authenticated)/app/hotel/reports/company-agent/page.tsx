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
import { getCompanyAgentProduction } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/company-agent";

export default function CompanyAgentReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["company-agent-production", fromDate, toDate],
    queryFn: () => getCompanyAgentProduction(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const lines = useMemo(() => (Array.isArray(q.data?.lines) ? q.data.lines : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Company / travel-agent production",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Bookings", value: summary.bookings ?? 0 },
        { label: "Room nights", value: summary.room_nights ?? 0 },
        { label: "Revenue", value: formatMoney(summary.revenue, currency) },
      ],
      sheets: [
        {
          name: "Production",
          headers: ["Kind", "Name", "Bookings", "Room nights", "Revenue", "ADR"],
          rows: lines.map((l: Record<string, unknown>) => [
            l.kind, l.name, l.bookings, l.room_nights, l.revenue, l.adr,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Company / travel-agent production"
      subtitle="Room nights and revenue by corporate account or travel agent"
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
            <ReportExportButtons disabled={!ready} filename={`company-agent-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Bookings", value: String(summary.bookings ?? 0) },
              { label: "Room nights", value: String(summary.room_nights ?? 0) },
              { label: "Revenue", value: formatMoney(summary.revenue, currency) },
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
            <CardHeader><CardTitle className="text-base">By company / agent</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Kind</TableHead>
                    <TableHead>Name</TableHead>
                    <TableHead className="text-right">Bookings</TableHead>
                    <TableHead className="text-right">Nights</TableHead>
                    <TableHead className="text-right">Revenue</TableHead>
                    <TableHead className="text-right">ADR</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {lines.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-muted-foreground">
                        No company or agent production in range. Set company on direct bookings or notes like company: Acme.
                      </TableCell>
                    </TableRow>
                  ) : (
                    lines.map((l: Record<string, unknown>) => (
                      <TableRow key={`${l.kind}-${l.name}`}>
                        <TableCell className="capitalize">{String(l.kind).replace(/_/g, " ")}</TableCell>
                        <TableCell className="font-medium">{String(l.name)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(l.bookings)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(l.room_nights)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(l.revenue, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(l.adr, currency)}</TableCell>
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
