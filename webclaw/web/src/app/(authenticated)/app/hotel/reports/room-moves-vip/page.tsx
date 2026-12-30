"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  ReportExportButtons, ReportPageShell, todayIso, monthStartIso,
} from "@/components/hotel/report-page-shell";
import { ReportDatePresets } from "@/components/hotel/report-date-presets";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getRoomMovesVip } from "@/lib/p2-reports-api";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2, Star } from "lucide-react";

const HREF = "/app/hotel/reports/room-moves-vip";

export default function RoomMovesVipReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView = perms.canGenerateReports;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());

  const q = useQuery({
    queryKey: ["room-moves-vip", fromDate, toDate],
    queryFn: () => getRoomMovesVip(fromDate, toDate),
    enabled: canView,
  });

  const moves = useMemo(() => (Array.isArray(q.data?.room_moves) ? q.data.room_moves : []), [q.data]);
  const vipList = useMemo(
    () => (Array.isArray(q.data?.vip_special_requests) ? q.data.vip_special_requests : []),
    [q.data],
  );
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Room moves & VIP / special requests",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Room moves", value: summary.room_moves ?? 0 },
        { label: "VIP / special", value: summary.vip_special_count ?? 0 },
        { label: "VIP guests", value: summary.vip_count ?? 0 },
      ],
      sheets: [
        {
          name: "Room moves",
          headers: ["When", "Guest", "From", "To", "Reason", "Status"],
          rows: moves.map((r: Record<string, unknown>) => [
            r.created_at, r.guest_name, r.from_room, r.to_room, r.reason, r.status,
          ]),
        },
        {
          name: "VIP special",
          headers: ["Check-in", "Guest", "Room", "VIP", "Tags", "Notes", "Preferences"],
          rows: vipList.map((r: Record<string, unknown>) => [
            r.check_in, r.guest_name, r.room_number, r.vip ? "Y" : "",
            r.tags, r.reservation_notes || r.guest_notes, r.preferences,
          ]),
        },
      ],
    };
  }

  return (
    <ReportPageShell
      title="Room moves & VIP / special requests"
      subtitle="Room reassignments plus VIP, repeat, and preference arrivals"
      actions={
        <div className="flex flex-col items-end gap-2">
          <ReportDatePresets href={HREF} userId={user?.user_id} tenantId={tenantId} onApply={(f, t) => { setFromDate(f); setToDate(t); }} />
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <Label className="text-xs text-muted-foreground">From</Label>
              <Input type="date" className="w-[150px]" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">To</Label>
              <Input type="date" className="w-[150px]" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
            <ReportExportButtons disabled={!ready} filename={`room-moves-vip-${fromDate}`} buildDoc={buildExportDoc} />
          </div>
        </div>
      }
    >
      {!canView ? (
        <p className="text-sm text-muted-foreground">Report access required.</p>
      ) : q.isLoading ? (
        <div className="flex h-48 items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : q.isError ? (
        <Card><CardContent className="p-6 text-sm text-destructive">Could not load report.</CardContent></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { label: "Room moves", value: String(summary.room_moves ?? 0) },
              { label: "VIP / special list", value: String(summary.vip_special_count ?? 0) },
              { label: "VIP flagged", value: String(summary.vip_count ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>

          <Card>
            <CardHeader><CardTitle className="text-base">Room move log</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>When</TableHead>
                    <TableHead>Guest</TableHead>
                    <TableHead>From → To</TableHead>
                    <TableHead>Reason</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {moves.length === 0 ? (
                    <TableRow><TableCell colSpan={4} className="text-muted-foreground">No room moves in this period.</TableCell></TableRow>
                  ) : moves.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.id)}>
                      <TableCell className="text-xs whitespace-nowrap">{String(r.created_at || "")}</TableCell>
                      <TableCell className="font-medium">{String(r.guest_name || "—")}</TableCell>
                      <TableCell className="tabular-nums">
                        {String(r.from_room || "—")} → {String(r.to_room || "—")}
                      </TableCell>
                      <TableCell><Badge variant="outline">{String(r.reason || "move")}</Badge></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">VIP & special requests (arrivals)</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Check-in</TableHead>
                    <TableHead>Guest</TableHead>
                    <TableHead>Room</TableHead>
                    <TableHead>Flags</TableHead>
                    <TableHead>Notes / prefs</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {vipList.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No VIP or special-request arrivals.</TableCell></TableRow>
                  ) : vipList.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.reservation_id)}>
                      <TableCell className="text-sm whitespace-nowrap">{String(r.check_in)}</TableCell>
                      <TableCell>
                        <div className="flex items-center gap-1.5 font-medium">
                          {r.vip ? <Star className="h-3.5 w-3.5 fill-gold-400 text-gold-600" /> : null}
                          {String(r.guest_name)}
                        </div>
                      </TableCell>
                      <TableCell>{String(r.room_number || "—")}</TableCell>
                      <TableCell className="space-x-1">
                        {r.vip ? (
                          <Badge variant="outline" className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                            VIP
                          </Badge>
                        ) : null}
                        {r.is_repeat ? (
                          <Badge variant="outline" className="border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory">
                            Repeat
                          </Badge>
                        ) : null}
                        {r.loyalty_tier ? (
                          <Badge variant="outline" className="capitalize border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                            {String(r.loyalty_tier)}
                          </Badge>
                        ) : null}
                        {r.tags ? <Badge variant="outline">{String(r.tags)}</Badge> : null}
                      </TableCell>
                      <TableCell className="max-w-[280px] truncate text-xs text-muted-foreground">
                        {String(r.reservation_notes || r.guest_notes || r.preferences || "—")}
                      </TableCell>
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
