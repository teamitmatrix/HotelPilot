"use client";

import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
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
import { useToast } from "@/components/toast-provider";
import { createLostFound, getLostFound, patchLostFound } from "@/lib/p2-reports-api";
import { loadReportPrefs } from "@/lib/report-prefs";
import type { ReportExportDoc } from "@/lib/report-export";
import { Loader2 } from "lucide-react";

const HREF = "/app/hotel/reports/lost-found";

export default function LostFoundReportPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canGenerateReports || perms.canSeeRooms || perms.canManageHotel;
  const canWrite = perms.canManageHotel || perms.canWriteBookings || perms.canToggleRoomStatus;
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const saved = loadReportPrefs(user?.user_id, tenantId).presets[HREF];
  const [fromDate, setFromDate] = useState(saved?.from || monthStartIso());
  const [toDate, setToDate] = useState(saved?.to || todayIso());
  const [statusFilter, setStatusFilter] = useState("all");
  const [desc, setDesc] = useState("");
  const [location, setLocation] = useState("");
  const [category, setCategory] = useState("");
  const [busy, setBusy] = useState(false);

  const q = useQuery({
    queryKey: ["lost-found", fromDate, toDate, statusFilter],
    queryFn: () => getLostFound(
      fromDate,
      toDate,
      statusFilter === "all" ? undefined : statusFilter,
    ),
    enabled: canView,
  });

  const items = useMemo(() => (Array.isArray(q.data?.items) ? q.data.items : []), [q.data]);
  const summary = q.data?.summary || {};
  const ready = canView && !!q.data && !q.isLoading && !q.isError;

  function buildExportDoc(): ReportExportDoc | null {
    if (!ready) return null;
    return {
      title: "Lost & found",
      subtitle: `${fromDate} → ${toDate}`,
      kpis: [
        { label: "Total", value: summary.total ?? 0 },
        { label: "Stored", value: summary.stored ?? 0 },
        { label: "Claimed", value: summary.claimed ?? 0 },
      ],
      sheets: [
        {
          name: "Items",
          headers: ["Found", "Status", "Description", "Location", "Category", "Room", "Claimed by"],
          rows: items.map((r: Record<string, unknown>) => [
            r.found_at, r.status, r.description, r.location, r.category, r.room_number, r.claimed_by,
          ]),
        },
      ],
    };
  }

  async function addItem() {
    if (!desc.trim()) return;
    setBusy(true);
    try {
      await createLostFound({
        description: desc.trim(),
        location: location || undefined,
        category: category || undefined,
        found_at: toDate,
        hotel_id: q.data?.hotel?.hotel_id || q.data?.hotel?.id,
      });
      setDesc("");
      setLocation("");
      setCategory("");
      showToast({ type: "success", message: "Item logged" });
      await qc.invalidateQueries({ queryKey: ["lost-found"] });
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <ReportPageShell
      title="Lost & found"
      subtitle="Items found on property — stored, claimed, or disposed"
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
            <div>
              <Label className="text-xs text-muted-foreground">Status</Label>
              <Select value={statusFilter} onValueChange={setStatusFilter}>
                <SelectTrigger className="w-[130px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All</SelectItem>
                  <SelectItem value="stored">Stored</SelectItem>
                  <SelectItem value="claimed">Claimed</SelectItem>
                  <SelectItem value="disposed">Disposed</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <ReportExportButtons disabled={!ready} filename={`lost-found-${fromDate}`} buildDoc={buildExportDoc} />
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
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Total", value: String(summary.total ?? 0) },
              { label: "Stored", value: String(summary.stored ?? 0) },
              { label: "Claimed", value: String(summary.claimed ?? 0) },
              { label: "Disposed", value: String(summary.disposed ?? 0) },
            ].map((c) => (
              <Card key={c.label}>
                <CardHeader className="pb-2"><CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle></CardHeader>
                <CardContent><div className="text-2xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{c.value}</div></CardContent>
              </Card>
            ))}
          </div>

          {canWrite ? (
            <Card>
              <CardHeader><CardTitle className="text-base">Log found item</CardTitle></CardHeader>
              <CardContent className="flex flex-wrap gap-3">
                <Input className="min-w-[200px] flex-1" placeholder="Description" value={desc} onChange={(e) => setDesc(e.target.value)} />
                <Input className="w-[160px]" placeholder="Location" value={location} onChange={(e) => setLocation(e.target.value)} />
                <Input className="w-[140px]" placeholder="Category" value={category} onChange={(e) => setCategory(e.target.value)} />
                <Button disabled={busy || !desc.trim()} onClick={addItem}>
                  {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  Add
                </Button>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader><CardTitle className="text-base">Register</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Found</TableHead>
                    <TableHead>Item</TableHead>
                    <TableHead>Location</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.length === 0 ? (
                    <TableRow><TableCell colSpan={5} className="text-muted-foreground">No items in this period.</TableCell></TableRow>
                  ) : items.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.id)}>
                      <TableCell className="text-sm whitespace-nowrap">{String(r.found_at)}</TableCell>
                      <TableCell>
                        <div className="font-medium">{String(r.description)}</div>
                        <div className="text-xs text-muted-foreground">
                          {[r.category, r.room_number ? `Room ${r.room_number}` : null].filter(Boolean).join(" · ")}
                        </div>
                      </TableCell>
                      <TableCell>{String(r.location || "—")}</TableCell>
                      <TableCell>
                        <Badge
                          variant="outline"
                          className={
                            String(r.status) === "returned" || String(r.status) === "claimed"
                              ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                              : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                          }
                        >
                          {String(r.status)}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {canWrite && r.status === "stored" ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={async () => {
                              try {
                                await patchLostFound(String(r.id), { status: "claimed", claimed_by: "Guest" });
                                await qc.invalidateQueries({ queryKey: ["lost-found"] });
                              } catch (err) {
                                showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                              }
                            }}
                          >
                            Mark claimed
                          </Button>
                        ) : null}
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
