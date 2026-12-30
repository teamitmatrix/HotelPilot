"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { todayIso } from "@/components/hotel/report-page-shell";
import {
  addCompetitorObservation, listCompetitors, saveCompetitor,
} from "@/lib/p3-api";
import { Loader2 } from "lucide-react";

export default function CompetitorsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canManageRooms || perms.canGenerateReports || perms.canManageHotel;
  const canWrite = perms.canManageRooms || perms.canManageHotel;

  const [name, setName] = useState("");
  const [compId, setCompId] = useState("");
  const [stayDate, setStayDate] = useState(todayIso());
  const [rate, setRate] = useState("");
  const [roomLabel, setRoomLabel] = useState("");
  const [busy, setBusy] = useState(false);

  const q = useQuery({
    queryKey: ["competitors"],
    queryFn: listCompetitors,
    enabled: canView,
  });
  const competitors = useMemo(
    () => (Array.isArray(q.data?.competitors) ? q.data.competitors : []),
    [q.data],
  );

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Competitor rates</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Rate shopping"
          subtitle="Track competitor properties and nightly rate observations"
          perms={perms}
          actions={
            <Button asChild variant="outline">
              <Link href="/app/hotel/reports/competitor-shopping">Shopping report</Link>
            </Button>
          }
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Competitors</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                {q.isLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Name</TableHead>
                        <TableHead>Segment</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {competitors.length === 0 ? (
                        <TableRow><TableCell colSpan={2} className="text-muted-foreground">No competitors yet.</TableCell></TableRow>
                      ) : competitors.map((c: Record<string, unknown>) => (
                        <TableRow key={String(c.id)}>
                          <TableCell className="font-medium">{String(c.name)}</TableCell>
                          <TableCell>{String(c.market_segment || "—")}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
                {canWrite ? (
                  <div className="flex gap-2">
                    <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Competitor hotel name" />
                    <Button disabled={busy || !name.trim()} onClick={async () => {
                      setBusy(true);
                      try {
                        await saveCompetitor({ name: name.trim() });
                        setName("");
                        await qc.invalidateQueries({ queryKey: ["competitors"] });
                        showToast({ type: "success", message: "Competitor saved" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      } finally {
                        setBusy(false);
                      }
                    }}>Add</Button>
                  </div>
                ) : null}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Log rate observation</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <Label className="text-xs">Competitor</Label>
                  <Select value={compId || "__none"} onValueChange={(v) => setCompId(v === "__none" ? "" : v)}>
                    <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none">Select…</SelectItem>
                      {competitors.map((c: { id: string; name: string }) => (
                        <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs">Stay date</Label>
                    <Input type="date" value={stayDate} onChange={(e) => setStayDate(e.target.value)} />
                  </div>
                  <div>
                    <Label className="text-xs">Nightly rate</Label>
                    <Input type="number" step="0.01" value={rate} onChange={(e) => setRate(e.target.value)} />
                  </div>
                </div>
                <div>
                  <Label className="text-xs">Room type label</Label>
                  <Input value={roomLabel} onChange={(e) => setRoomLabel(e.target.value)} placeholder="Deluxe / Standard" />
                </div>
                <Button
                  disabled={!canWrite || busy || !compId || !rate}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await addCompetitorObservation({
                        competitor_id: compId,
                        stay_date: stayDate,
                        nightly_rate: rate,
                        room_type_label: roomLabel || undefined,
                      });
                      setRate("");
                      showToast({ type: "success", message: "Observation saved" });
                    } catch (err) {
                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Save observation
                </Button>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
