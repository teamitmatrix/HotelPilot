"use client";

import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useEntityList } from "@/lib/hooks";
import { useToast } from "@/components/toast-provider";
import { SKILL, type Hotel, type HotelRoom, itemsFrom } from "@/lib/hospitality";
import {
  createWorkOrder,
  listWorkOrders,
  updateWorkOrder,
  type WorkOrder,
} from "@/lib/work-orders-api";
import {
  generatePmWorkOrders, listMaintenanceAssets, listPmSchedules,
  saveMaintenanceAsset, savePmSchedule,
} from "@/lib/p3-api";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Wrench } from "lucide-react";

export default function HotelMaintenancePage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canAccess = perms.canToggleRoomStatus || perms.canSeeRooms || perms.canManageHotel;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: canAccess });
  const roomsQ = useEntityList(SKILL, "list-rooms", { limit: "500" }, { enabled: canAccess });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const rooms = itemsFrom<HotelRoom>(roomsQ.data, "rooms");
  const hotelId = hotels[0]?.id || "";

  const [statusFilter, setStatusFilter] = useState("open");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("maintenance");
  const [priority, setPriority] = useState("normal");
  const [roomId, setRoomId] = useState<string>("");
  const [setOoo, setSetOoo] = useState(true);
  const [dueDate, setDueDate] = useState("");
  const [saving, setSaving] = useState(false);
  const [assetName, setAssetName] = useState("");
  const [assetCode, setAssetCode] = useState("");
  const [pmTitle, setPmTitle] = useState("");
  const [pmDue, setPmDue] = useState("");
  const [pmInterval, setPmInterval] = useState("90");
  const [pmAssetId, setPmAssetId] = useState("");

  const assetsQ = useQuery({
    queryKey: ["maint-assets"],
    queryFn: listMaintenanceAssets,
    enabled: canAccess,
  });
  const assets = useMemo(
    () => (Array.isArray(assetsQ.data?.assets) ? assetsQ.data.assets : []),
    [assetsQ.data],
  );
  const pmQ = useQuery({
    queryKey: ["maint-pm"],
    queryFn: listPmSchedules,
    enabled: canAccess,
  });
  const pmRows = useMemo(
    () => (Array.isArray(pmQ.data?.schedules) ? pmQ.data.schedules : []),
    [pmQ.data],
  );

  const ordersQ = useQuery({
    queryKey: ["work-orders", hotelId, statusFilter],
    queryFn: () =>
      listWorkOrders({
        hotelId: hotelId || undefined,
        status: statusFilter === "all" ? undefined : statusFilter,
      }),
    enabled: canAccess && Boolean(hotelId),
    refetchInterval: 15_000,
  });

  const orders = ordersQ.data || [];
  const roomOptions = useMemo(
    () =>
      [...rooms].sort((a, b) =>
        String(a.room_number).localeCompare(String(b.room_number), undefined, { numeric: true }),
      ),
    [rooms],
  );

  async function onCreate() {
    if (!hotelId || !title.trim()) return;
    setSaving(true);
    try {
      await createWorkOrder({
        hotel_id: hotelId,
        title: title.trim(),
        description,
        category,
        priority,
        room_id: roomId || null,
        set_room_ooo: Boolean(roomId) && setOoo,
        due_date: dueDate || null,
      });
      setTitle("");
      setDescription("");
      setRoomId("");
      await queryClient.invalidateQueries({ queryKey: ["work-orders"] });
      await roomsQ.refetch();
      showToast({ type: "success", message: "Work order created" });
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Could not create work order",
      });
    } finally {
      setSaving(false);
    }
  }

  async function setStatus(order: WorkOrder, next: string) {
    try {
      await updateWorkOrder(order.id, {
        status: next,
        restore_room: next === "completed" && order.set_room_ooo,
      });
      await queryClient.invalidateQueries({ queryKey: ["work-orders"] });
      await roomsQ.refetch();
      showToast({ type: "success", message: `Work order → ${next.replace(/_/g, " ")}` });
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Update failed",
      });
    }
  }

  if (!canAccess) {
    return (
      <div className="flex flex-1 items-center justify-center p-6 text-sm text-muted-foreground">
        Maintenance access is not enabled for your role.
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b border-gold-100 bg-background px-3 dark:border-border sm:h-14 sm:px-4">
        <SidebarTrigger className="-ml-1" />
        <Separator orientation="vertical" className="mr-2 h-4" />
        <span className="text-sm font-medium">Maintenance</span>
        <div className="ml-auto flex items-center gap-1">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>

      <div className="min-h-0 flex-1 space-y-4 overflow-auto p-4 sm:p-6">
        <HotelOpsHeader
          title="Maintenance CMMS"
          subtitle="Work orders, assets, and preventive maintenance schedules."
          perms={perms}
        />

        <Tabs defaultValue="orders">
          <TabsList>
            <TabsTrigger value="orders">Work orders</TabsTrigger>
            <TabsTrigger value="assets">Assets</TabsTrigger>
            <TabsTrigger value="pm">Preventive</TabsTrigger>
          </TabsList>
          <TabsContent value="orders" className="mt-4">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Wrench className="h-4 w-4" />
                New work order
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="space-y-1.5">
                <Label>Title</Label>
                <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="AC not cooling" />
              </div>
              <div className="space-y-1.5">
                <Label>Description</Label>
                <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Category</Label>
                  <Select value={category} onValueChange={setCategory}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="maintenance">Maintenance</SelectItem>
                      <SelectItem value="ooo">OOO</SelectItem>
                      <SelectItem value="housekeeping">Housekeeping</SelectItem>
                      <SelectItem value="other">Other</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Priority</Label>
                  <Select value={priority} onValueChange={setPriority}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="low">Low</SelectItem>
                      <SelectItem value="normal">Normal</SelectItem>
                      <SelectItem value="high">High</SelectItem>
                      <SelectItem value="urgent">Urgent</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label>Room (optional)</Label>
                <Select value={roomId || "__none"} onValueChange={(v) => setRoomId(v === "__none" ? "" : v)}>
                  <SelectTrigger><SelectValue placeholder="No room" /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__none">No room</SelectItem>
                    {roomOptions.map((r) => (
                      <SelectItem key={r.id} value={r.id}>
                        {r.room_number}{r.floor ? ` · Fl ${r.floor}` : ""} · {r.status}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              {roomId ? (
                <label className="flex items-center gap-2 text-sm">
                  <Switch checked={setOoo} onCheckedChange={setSetOoo} />
                  Set room out of order now
                </label>
              ) : null}
              <div className="space-y-1.5">
                <Label>Due date</Label>
                <Input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
              </div>
              <Button onClick={onCreate} disabled={saving || !title.trim() || !hotelId}>
                {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                Create work order
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <CardTitle className="text-base">Work orders</CardTitle>
              <Select value={statusFilter} onValueChange={setStatusFilter}>
                <SelectTrigger className="w-[140px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="open">Open</SelectItem>
                  <SelectItem value="in_progress">In progress</SelectItem>
                  <SelectItem value="completed">Completed</SelectItem>
                  <SelectItem value="cancelled">Cancelled</SelectItem>
                  <SelectItem value="all">All</SelectItem>
                </SelectContent>
              </Select>
            </CardHeader>
            <CardContent className="space-y-3">
              {ordersQ.isLoading ? (
                <div className="flex justify-center py-8">
                  <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                </div>
              ) : orders.length === 0 ? (
                <p className="text-sm text-muted-foreground">No work orders in this filter.</p>
              ) : (
                orders.map((o) => (
                  <div key={o.id} className="rounded-lg border p-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-medium">{o.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {o.room_number ? `Room ${o.room_number}` : "No room"}
                          {o.due_date ? ` · due ${o.due_date}` : ""}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        <Badge
                          variant={o.priority === "urgent" ? "destructive" : "outline"}
                          className={
                            o.priority === "urgent"
                              ? ""
                              : o.priority === "high"
                                ? "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                                : "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                          }
                        >
                          {o.priority}
                        </Badge>
                        <Badge
                          variant="outline"
                          className={
                            o.status === "completed"
                              ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                              : o.status === "cancelled"
                                ? "border-destructive/40 text-destructive"
                                : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                          }
                        >
                          {o.status.replace(/_/g, " ")}
                        </Badge>
                      </div>
                    </div>
                    {o.description ? (
                      <p className="mt-1 text-sm text-muted-foreground">{o.description}</p>
                    ) : null}
                    <div className="mt-2 flex flex-wrap gap-2">
                      {o.status === "open" ? (
                        <Button size="sm" variant="outline" onClick={() => setStatus(o, "in_progress")}>
                          Start
                        </Button>
                      ) : null}
                      {o.status === "open" || o.status === "in_progress" ? (
                        <Button size="sm" onClick={() => setStatus(o, "completed")}>
                          Complete{o.set_room_ooo ? " → dirty" : ""}
                        </Button>
                      ) : null}
                      {o.status !== "cancelled" && o.status !== "completed" ? (
                        <Button size="sm" variant="ghost" onClick={() => setStatus(o, "cancelled")}>
                          Cancel
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
          </TabsContent>
          <TabsContent value="assets" className="mt-4 space-y-4">
            <Card>
              <CardHeader><CardTitle className="text-base">Assets</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div className="grid gap-2 sm:grid-cols-3">
                  <Input placeholder="Name" value={assetName} onChange={(e) => setAssetName(e.target.value)} />
                  <Input placeholder="Code" value={assetCode} onChange={(e) => setAssetCode(e.target.value)} />
                  <Button
                    disabled={!assetName.trim() || !hotelId}
                    onClick={async () => {
                      try {
                        await saveMaintenanceAsset({
                          hotel_id: hotelId,
                          name: assetName.trim(),
                          code: assetCode || undefined,
                        });
                        setAssetName("");
                        setAssetCode("");
                        await queryClient.invalidateQueries({ queryKey: ["maint-assets"] });
                        showToast({ type: "success", message: "Asset saved" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      }
                    }}
                  >
                    Add asset
                  </Button>
                </div>
                <div className="space-y-2">
                  {assets.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No assets yet.</p>
                  ) : assets.map((a: Record<string, unknown>) => (
                    <div key={String(a.id)} className="flex items-center justify-between rounded-md border px-3 py-2 text-sm">
                      <span className="font-medium">{String(a.name)}{a.code ? ` · ${String(a.code)}` : ""}</span>
                      <Badge
                        variant="outline"
                        className={
                          String(a.status) === "operational" || String(a.status) === "active"
                            ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                            : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                        }
                      >
                        {String(a.status)}
                      </Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
          <TabsContent value="pm" className="mt-4 space-y-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="text-base">PM schedules</CardTitle>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    try {
                      const res = await generatePmWorkOrders(hotelId || undefined);
                      await queryClient.invalidateQueries({ queryKey: ["work-orders"] });
                      await queryClient.invalidateQueries({ queryKey: ["maint-pm"] });
                      showToast({ type: "success", message: `Generated ${String(res.count ?? 0)} WO(s)` });
                    } catch (err) {
                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                    }
                  }}
                >
                  Generate due WOs
                </Button>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid gap-2 sm:grid-cols-2">
                  <Input placeholder="Title" value={pmTitle} onChange={(e) => setPmTitle(e.target.value)} />
                  <Input type="date" value={pmDue} onChange={(e) => setPmDue(e.target.value)} />
                  <Input placeholder="Interval days" value={pmInterval} onChange={(e) => setPmInterval(e.target.value)} />
                  <Select value={pmAssetId || "__none"} onValueChange={(v) => setPmAssetId(v === "__none" ? "" : v)}>
                    <SelectTrigger><SelectValue placeholder="Asset (optional)" /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none">No asset</SelectItem>
                      {assets.map((a: Record<string, unknown>) => (
                        <SelectItem key={String(a.id)} value={String(a.id)}>{String(a.name)}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <Button
                  disabled={!pmTitle.trim() || !pmDue || !hotelId}
                  onClick={async () => {
                    try {
                      await savePmSchedule({
                        hotel_id: hotelId,
                        title: pmTitle.trim(),
                        next_due_date: pmDue,
                        interval_days: Number(pmInterval) || 90,
                        asset_id: pmAssetId || undefined,
                      });
                      setPmTitle("");
                      setPmDue("");
                      await queryClient.invalidateQueries({ queryKey: ["maint-pm"] });
                      showToast({ type: "success", message: "PM schedule saved" });
                    } catch (err) {
                      showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                    }
                  }}
                >
                  Add PM schedule
                </Button>
                <div className="space-y-2">
                  {pmRows.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No PM schedules.</p>
                  ) : pmRows.map((p: Record<string, unknown>) => (
                    <div key={String(p.id)} className="rounded-md border px-3 py-2 text-sm">
                      <div className="font-medium">{String(p.title)}</div>
                      <div className="text-xs text-muted-foreground">
                        Due {String(p.next_due_date)} · every {String(p.interval_days)}d
                        {p.asset_name ? ` · ${String(p.asset_name)}` : ""}
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
