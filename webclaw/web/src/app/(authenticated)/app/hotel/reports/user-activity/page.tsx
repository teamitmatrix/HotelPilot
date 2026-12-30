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
import { getUserActivityLog } from "@/lib/p1-reports-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/user-activity";

export default function UserActivityReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports || perms.canManageHotel;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso);
  const [toDate, setToDate] = useState(saved?.to || todayIso);

  const q = useQuery({
    queryKey: ["user-activity", fromDate, toDate],
    queryFn: () => getUserActivityLog(fromDate, toDate),
    enabled: canView,
  });

  const currency = hotelCurrency(q.data?.hotel?.currency);
  const activity = useMemo(
    () => (Array.isArray(q.data?.activity) ? q.data.activity : []),
    [q.data],
  );
  const voids = useMemo(() => (Array.isArray(q.data?.voids) ? q.data.voids : []), [q.data]);
  const hkActions = useMemo(
    () => (Array.isArray(q.data?.hk_actions) ? q.data.hk_actions : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "User activity / void audit",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Activity", value: summary.activity ?? 0 },
        { label: "Voids", value: summary.voids ?? 0 },
        { label: "HK actions", value: summary.hk_actions ?? 0 },
      ],
      sheets: [
        {
          name: "Activity",
          headers: ["When", "User", "Skill", "Action", "Description"],
          rows: activity.map((a: Record<string, unknown>) => [
            a.created_at, a.user_name, a.skill, a.action, a.description,
          ]),
        },
        {
          name: "Voids",
          headers: ["When", "Guest", "Room", "Amount", "Method", "Reference"],
          rows: voids.map((v: Record<string, unknown>) => [
            v.posted_at, v.guest_name, v.room_number, v.amount, v.payment_method, v.reference,
          ]),
        },
        {
          name: "HK actions",
          headers: ["When", "Actor", "Room", "From", "To", "Notes"],
          rows: hkActions.map((h: Record<string, unknown>) => [
            h.created_at, h.actor_name, h.room_number, h.from_status, h.to_status, h.notes,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="User activity / void audit"
      subtitle="Skill mutations by hotel staff, voided payments, and attributed HK status changes"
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
            <ReportExportButtons disabled={!ready} filename={`user-activity-${fromDate}`} buildDoc={buildExportDoc} />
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
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load user activity.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Activity events", value: String(summary.activity ?? 0) },
              { label: "Voids", value: String(summary.voids ?? 0) },
              { label: "HK actions", value: String(summary.hk_actions ?? 0) },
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
            <CardHeader><CardTitle className="text-base">Skill activity</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>When</TableHead>
                    <TableHead>User</TableHead>
                    <TableHead>Action</TableHead>
                    <TableHead>Description</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {activity.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={4} className="text-muted-foreground">No mutating skill activity in range.</TableCell>
                    </TableRow>
                  ) : (
                    activity.map((a: Record<string, unknown>) => (
                      <TableRow key={String(a.id)}>
                        <TableCell className="text-xs">{String(a.created_at || "").slice(0, 19)}</TableCell>
                        <TableCell className="font-medium">{String(a.user_name)}</TableCell>
                        <TableCell className="text-sm">{String(a.action)}</TableCell>
                        <TableCell className="max-w-[280px] truncate text-xs text-muted-foreground">
                          {String(a.description || "")}
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">Voided payments</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>When</TableHead>
                    <TableHead>Guest</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    <TableHead>Reference</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {voids.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="text-muted-foreground">
                        No voided transactions (status=void) in range.
                      </TableCell>
                    </TableRow>
                  ) : (
                    voids.map((v: Record<string, unknown>) => (
                      <TableRow key={String(v.id)}>
                        <TableCell className="text-xs">{String(v.posted_at || "").slice(0, 19)}</TableCell>
                        <TableCell className="font-medium">{String(v.guest_name)}</TableCell>
                        <TableCell>{String(v.room_number || "—")}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatMoney(v.amount, currency)}</TableCell>
                        <TableCell className="text-xs text-muted-foreground">{String(v.reference || "")}</TableCell>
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
