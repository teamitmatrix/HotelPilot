"use client";

import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useEntityList } from "@/lib/hooks";
import { useToast } from "@/components/toast-provider";
import { SKILL, type Hotel, type RoomType, itemsFrom } from "@/lib/hospitality";
import {
  addRooming, createGroup, getGroup, listGroups, updateGroup, updateRooming,
} from "@/lib/groups-api";
import { Loader2, Plus, Users } from "lucide-react";

export default function GroupsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canEdit = perms.canManageHotel || perms.canWriteBookings || perms.canSeeFolios;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: !!user });
  const typesQ = useEntityList(SKILL, "list-room-types", { limit: "200" }, { enabled: !!user });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const types = itemsFrom<RoomType>(typesQ.data, "room_types");
  const hotelId = hotels[0]?.id ?? "";

  const listQ = useQuery({
    queryKey: ["group-blocks", hotelId],
    queryFn: () => listGroups(hotelId || undefined),
    enabled: !!hotelId,
  });
  const groups = useMemo(
    () => (Array.isArray(listQ.data?.groups) ? listQ.data.groups : []),
    [listQ.data],
  );

  const [createOpen, setCreateOpen] = useState(false);
  const [detailId, setDetailId] = useState<string | null>(null);
  const detailQ = useQuery({
    queryKey: ["group-block", detailId],
    queryFn: () => getGroup(detailId!),
    enabled: !!detailId,
  });
  const detail = detailQ.data?.group;

  const [form, setForm] = useState({
    name: "",
    company_name: "",
    travel_agent: "",
    check_in: new Date().toISOString().slice(0, 10),
    check_out: new Date().toISOString().slice(0, 10),
    status: "tentative",
    room_type_id: "",
    allotment: "5",
  });
  const [roomingName, setRoomingName] = useState("");

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["group-blocks"] });
    if (detailId) await queryClient.invalidateQueries({ queryKey: ["group-block", detailId] });
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Groups</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Group blocks"
          subtitle="Allotments and rooming lists for group stays"
          perms={perms}
          actions={
            canEdit ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="mr-2 h-4 w-4" />
                New group
              </Button>
            ) : null
          }
        />

        {listQ.isLoading ? (
          <div className="flex h-40 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : groups.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center gap-2 p-10 text-muted-foreground">
              <Users className="h-8 w-8" />
              <p className="text-sm">No group blocks yet.</p>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader><CardTitle className="text-base">Blocks</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Company</TableHead>
                    <TableHead>Dates</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Allotment</TableHead>
                    <TableHead className="text-right">Rooming</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {groups.map((g: Record<string, unknown>) => (
                    <TableRow
                      key={String(g.id)}
                      className="cursor-pointer"
                      onClick={() => setDetailId(String(g.id))}
                    >
                      <TableCell className="font-medium">{String(g.name)}</TableCell>
                      <TableCell>{String(g.company_name || g.travel_agent || "—")}</TableCell>
                      <TableCell className="text-sm">
                        {String(g.check_in)} → {String(g.check_out)}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant="outline"
                          className={
                            String(g.status) === "cancelled"
                              ? "border-destructive/40 text-destructive"
                              : ["confirmed", "definite", "active"].includes(String(g.status))
                                ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                                : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                          }
                        >
                          {String(g.status)}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{String(g.allotment_total ?? 0)}</TableCell>
                      <TableCell className="text-right tabular-nums">{String(g.rooming_count ?? 0)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        )}
      </div>

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>New group block</DialogTitle></DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Label>Name</Label>
              <Input className="mt-1" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Company</Label>
              <Input className="mt-1" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
            </div>
            <div>
              <Label>Travel agent</Label>
              <Input className="mt-1" value={form.travel_agent} onChange={(e) => setForm({ ...form, travel_agent: e.target.value })} />
            </div>
            <div>
              <Label>Check-in</Label>
              <Input type="date" className="mt-1" value={form.check_in} onChange={(e) => setForm({ ...form, check_in: e.target.value })} />
            </div>
            <div>
              <Label>Check-out</Label>
              <Input type="date" className="mt-1" value={form.check_out} onChange={(e) => setForm({ ...form, check_out: e.target.value })} />
            </div>
            <div>
              <Label>Room type allotment</Label>
              <Select value={form.room_type_id || "__none__"} onValueChange={(v) => setForm({ ...form, room_type_id: v === "__none__" ? "" : v })}>
                <SelectTrigger className="mt-1"><SelectValue placeholder="Select type" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="__none__">Select type</SelectItem>
                  {types.map((t) => (
                    <SelectItem key={t.id} value={t.id}>{t.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label>Allotment rooms</Label>
              <Input className="mt-1" value={form.allotment} onChange={(e) => setForm({ ...form, allotment: e.target.value })} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button
              onClick={async () => {
                try {
                  const allotments = form.room_type_id
                    ? [{ room_type_id: form.room_type_id, allotment: Number(form.allotment) || 0 }]
                    : [];
                  await createGroup({
                    hotel_id: hotelId,
                    name: form.name,
                    company_name: form.company_name || undefined,
                    travel_agent: form.travel_agent || undefined,
                    check_in: form.check_in,
                    check_out: form.check_out,
                    status: form.status,
                    allotments,
                  });
                  setCreateOpen(false);
                  await refresh();
                  showToast({ type: "success", message: "Group created" });
                } catch (err) {
                  showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                }
              }}
              disabled={!form.name || !form.check_in || !form.check_out}
            >
              Create
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={!!detailId} onOpenChange={(o) => !o && setDetailId(null)}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{detail?.name || "Group"}</DialogTitle>
          </DialogHeader>
          {detailQ.isLoading || !detail ? (
            <div className="flex justify-center py-8"><Loader2 className="h-5 w-5 animate-spin" /></div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2 text-sm text-muted-foreground">
                <span>{detail.check_in} → {detail.check_out}</span>
                <Badge
                  variant="outline"
                  className={
                    String(detail.status) === "cancelled"
                      ? "border-destructive/40 text-destructive"
                      : ["confirmed", "definite", "active"].includes(String(detail.status))
                        ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                        : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                  }
                >
                  {detail.status}
                </Badge>
                {detail.company_name ? <span>{detail.company_name}</span> : null}
              </div>
              <div className="flex gap-2">
                <Select
                  value={detail.status}
                  onValueChange={async (v) => {
                    await updateGroup(String(detail.id), { status: v });
                    await refresh();
                  }}
                >
                  <SelectTrigger className="w-[160px]"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {["tentative", "definite", "cancelled", "checked_out"].map((s) => (
                      <SelectItem key={s} value={s}>{s}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div>
                <h3 className="mb-2 text-sm font-medium">Allotments</h3>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Type</TableHead>
                      <TableHead className="text-right">Rooms</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(detail.allotments || []).map((a: Record<string, unknown>) => (
                      <TableRow key={String(a.id)}>
                        <TableCell>{String(a.room_type_name || a.room_type_id)}</TableCell>
                        <TableCell className="text-right tabular-nums">{String(a.allotment)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              <div>
                <h3 className="mb-2 text-sm font-medium">Rooming list</h3>
                <div className="mb-2 flex gap-2">
                  <Input
                    placeholder="Guest name"
                    value={roomingName}
                    onChange={(e) => setRoomingName(e.target.value)}
                  />
                  <Button
                    onClick={async () => {
                      if (!roomingName.trim()) return;
                      await addRooming(String(detail.id), {
                        guest_name: roomingName.trim(),
                        room_type_id: detail.allotments?.[0]?.room_type_id,
                      });
                      setRoomingName("");
                      await refresh();
                    }}
                  >
                    Add
                  </Button>
                </div>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Guest</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(detail.rooming || []).length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={3} className="text-muted-foreground">No names yet.</TableCell>
                      </TableRow>
                    ) : (
                      (detail.rooming || []).map((r: Record<string, unknown>) => (
                        <TableRow key={String(r.id)}>
                          <TableCell>{String(r.guest_name)}</TableCell>
                          <TableCell>{String(r.room_type_name || "—")}</TableCell>
                          <TableCell>
                            <Select
                              value={String(r.status)}
                              onValueChange={async (v) => {
                                await updateRooming(String(r.id), { status: v });
                                await refresh();
                              }}
                            >
                              <SelectTrigger className="h-8 w-[130px]"><SelectValue /></SelectTrigger>
                              <SelectContent>
                                {["expected", "assigned", "checked_in", "cancelled", "no_show"].map((s) => (
                                  <SelectItem key={s} value={s}>{s}</SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
