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
import { getNationalitySegment } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/nationality-segment";

function MixTable({
  title,
  rows,
  currency,
}: {
  title: string;
  rows: Record<string, unknown>[];
  currency: string;
}) {
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Label</TableHead>
              <TableHead className="text-right">Bookings</TableHead>
              <TableHead className="text-right">Nights</TableHead>
              <TableHead className="text-right">Revenue</TableHead>
              <TableHead className="text-right">ADR</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={5} className="text-muted-foreground">No data.</TableCell>
              </TableRow>
            ) : (
              rows.map((l) => (
                <TableRow key={String(l.label)}>
                  <TableCell className="font-medium">{String(l.label)}</TableCell>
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
  );
}

export default function NationalitySegmentReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["nationality-segment", fromDate, toDate],
    queryFn: () => getNationalitySegment(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const nationalities = useMemo(
    () => (Array.isArray(q.data?.nationalities) ? q.data.nationalities : []),
    [q.data],
  );
  const segments = useMemo(
    () => (Array.isArray(q.data?.segments) ? q.data.segments : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Nationality / market segment",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Bookings", value: summary.bookings ?? 0 },
        { label: "Nationalities", value: summary.nationalities ?? 0 },
        { label: "Segments", value: summary.segments ?? 0 },
      ],
      sheets: [
        {
          name: "Nationality",
          headers: ["Nationality", "Bookings", "Room nights", "Revenue", "ADR"],
          rows: nationalities.map((l: Record<string, unknown>) => [
            l.label, l.bookings, l.room_nights, l.revenue, l.adr,
          ]),
        },
        {
          name: "Segment",
          headers: ["Segment", "Bookings", "Room nights", "Revenue", "ADR"],
          rows: segments.map((l: Record<string, unknown>) => [
            l.label, l.bookings, l.room_nights, l.revenue, l.adr,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Nationality / market segment"
      subtitle="Stay mix by guest nationality and booking market segment"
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
            <ReportExportButtons disabled={!ready} filename={`nationality-segment-${fromDate}`} buildDoc={buildExportDoc} />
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
              { label: "Nationalities", value: String(summary.nationalities ?? 0) },
              { label: "Segments", value: String(summary.segments ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle>
                </CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <MixTable title="By nationality" rows={nationalities} currency={currency} />
            <MixTable title="By market segment" rows={segments} currency={currency} />
          </div>
        </div>
      )}
    </ReportPageShell>
  );
}
