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
import { getRepeatGuests } from "@/lib/p2-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/repeat-guests";

export default function RepeatGuestsReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["repeat-guests", fromDate, toDate],
    queryFn: () => getRepeatGuests(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const guests = useMemo(() => (Array.isArray(q.data?.guests) ? q.data.guests : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Repeat-guest report",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Repeat guests", value: summary.repeat_guests ?? 0 },
        { label: "Period stays", value: summary.period_stays ?? 0 },
        { label: "Period revenue", value: formatMoney(summary.period_revenue, currency) },
      ],
      sheets: [
        {
          name: "Repeat guests",
          headers: [
            "Guest", "Email", "Phone", "Nationality",
            "Lifetime stays", "Lifetime nights", "Lifetime revenue",
            "Period stays", "Period nights", "Period revenue", "Last check-in",
          ],
          rows: guests.map((g: Record<string, unknown>) => [
            g.guest_name, g.email, g.phone, g.nationality,
            g.lifetime_stays, g.lifetime_nights, g.lifetime_revenue,
            g.period_stays, g.period_nights, g.period_revenue, g.last_check_in,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Repeat-guest report"
      subtitle="Returning guests (2+ lifetime stays) with activity in the selected period"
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
            <ReportExportButtons disabled={!ready} filename={`repeat-guests-${fromDate}`} buildDoc={buildExportDoc} />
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
              { label: "Repeat guests", value: String(summary.repeat_guests ?? 0) },
              { label: "Period stays", value: String(summary.period_stays ?? 0) },
              { label: "Period revenue", value: formatMoney(summary.period_revenue, currency) },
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
            <CardHeader><CardTitle className="text-base">Repeat guests</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Guest</TableHead>
                    <TableHead>Contact</TableHead>
                    <TableHead className="text-right">Lifetime stays</TableHead>
                    <TableHead className="text-right">Lifetime rev</TableHead>
                    <TableHead className="text-right">Period stays</TableHead>
                    <TableHead className="text-right">Period rev</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {guests.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-muted-foreground">
                        No repeat guests with stays in this period.
                      </TableCell>
                    </TableRow>
                  ) : (
                    guests.map((g: Record<string, unknown>) => (
                      <TableRow key={`${g.email || g.phone || g.guest_name}-${g.last_check_in}`}>
                        <TableCell>
                          <div className="font-medium">{String(g.guest_name)}</div>
                          <div className="text-xs text-muted-foreground">{String(g.nationality || "")}</div>
                        </TableCell>
                        <TableCell className="text-sm">
                          <div>{String(g.email || "—")}</div>
                          <div className="text-muted-foreground">{String(g.phone || "")}</div>
                        </TableCell>
                        <TableCell className="text-right tabular-nums">{String(g.lifetime_stays)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(g.lifetime_revenue, currency)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(g.period_stays)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(g.period_revenue, currency)}</TableCell>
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
