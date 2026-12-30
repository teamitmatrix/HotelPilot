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
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { useEntityList } from "@/lib/hooks";
import { SKILL, formatMoney, hotelCurrency, itemsFrom, type Hotel } from "@/lib/hospitality";
import { listOutlets, lookupPosFolio, postPosCharge, saveOutlet } from "@/lib/pos-api";
import { Loader2 } from "lucide-react";

export default function PosOutletPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canSeeFolios || perms.canManageHotel;
  const canWrite = perms.canWriteFolios || perms.canManageHotel;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: canView });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const hotelId = hotels[0]?.id || "";

  const outletsQ = useQuery({
    queryKey: ["pos-outlets", hotelId],
    queryFn: () => listOutlets(hotelId || undefined),
    enabled: canView,
  });
  const outlets = useMemo(
    () => (Array.isArray(outletsQ.data?.outlets) ? outletsQ.data.outlets : []),
    [outletsQ.data],
  );

  const [outletId, setOutletId] = useState("");
  const [roomNumber, setRoomNumber] = useState("");
  const [folio, setFolio] = useState<Record<string, unknown> | null>(null);
  const [desc, setDesc] = useState("");
  const [amount, setAmount] = useState("");
  const [ticket, setTicket] = useState("");
  const [newOutletName, setNewOutletName] = useState("");
  const [busy, setBusy] = useState(false);

  async function lookup() {
    setBusy(true);
    try {
      const res = await lookupPosFolio({ room_number: roomNumber });
      setFolio(res.folio || null);
    } catch (err) {
      setFolio(null);
      showToast({ type: "error", message: err instanceof Error ? err.message : "Room not found" });
    } finally {
      setBusy(false);
    }
  }

  async function post() {
    if (!folio?.folio_id || !desc.trim() || !amount) return;
    setBusy(true);
    try {
      const res = await postPosCharge({
        folio_id: folio.folio_id,
        outlet_id: outletId || undefined,
        ticket_ref: ticket || undefined,
        lines: [{ description: desc.trim(), amount }],
      });
      showToast({ type: "success", message: `Posted ${res.total}` });
      setDesc("");
      setAmount("");
      setTicket("");
      setFolio(res.folio || folio);
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Post failed" });
    } finally {
      setBusy(false);
    }
  }

  async function addOutlet() {
    if (!newOutletName.trim()) return;
    setBusy(true);
    try {
      await saveOutlet({ hotel_id: hotelId, name: newOutletName.trim(), default_charge_type: "fnb" });
      setNewOutletName("");
      await qc.invalidateQueries({ queryKey: ["pos-outlets"] });
      showToast({ type: "success", message: "Outlet saved" });
    } catch (err) {
      showToast({ type: "error", message: err instanceof Error ? err.message : "Save failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">POS / outlets</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-4 sm:p-6">
        <HotelOpsHeader
          title="Post to room"
          subtitle="Charge F&B and outlet sales to an in-house folio"
          perms={perms}
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Folio access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Charge guest room</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <Label className="text-xs">Outlet</Label>
                  <Select value={outletId || "__none"} onValueChange={(v) => setOutletId(v === "__none" ? "" : v)}>
                    <SelectTrigger><SelectValue placeholder="Select outlet" /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none">General POS</SelectItem>
                      {outlets.filter((o: { is_active?: boolean }) => o.is_active !== false).map((o: { id: string; name: string }) => (
                        <SelectItem key={o.id} value={o.id}>{o.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="flex flex-wrap gap-2">
                  <div className="flex-1 min-w-[120px]">
                    <Label className="text-xs">Room number</Label>
                    <Input value={roomNumber} onChange={(e) => setRoomNumber(e.target.value)} placeholder="e.g. 204" />
                  </div>
                  <div className="flex items-end">
                    <Button type="button" variant="outline" disabled={busy || !roomNumber} onClick={lookup}>
                      Lookup
                    </Button>
                  </div>
                </div>
                {folio ? (
                  <div className="rounded-md border p-3 text-sm">
                    <div className="font-medium">{String(folio.guest_name || "Guest")} · Room {String(folio.room_number)}</div>
                    <div className="text-muted-foreground">
                      Folio {String(folio.folio_id)} · Balance {formatMoney(folio.balance, hotelCurrency())}
                    </div>
                    <Badge
                      className="mt-1 border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                      variant="outline"
                    >
                      {String(folio.reservation_status)}
                    </Badge>
                  </div>
                ) : null}
                <div>
                  <Label className="text-xs">Description</Label>
                  <Input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Club sandwich" />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs">Amount</Label>
                    <Input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} />
                  </div>
                  <div>
                    <Label className="text-xs">Ticket #</Label>
                    <Input value={ticket} onChange={(e) => setTicket(e.target.value)} />
                  </div>
                </div>
                <Button
                  className="min-h-12 w-full"
                  disabled={!canWrite || busy || !folio || !desc.trim() || !amount}
                  onClick={post}
                >
                  {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  Post to folio
                </Button>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Outlets</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                <ul className="space-y-2 text-sm">
                  {outlets.length === 0 ? (
                    <li className="text-muted-foreground">No outlets yet — add Restaurant, Bar, etc.</li>
                  ) : outlets.map((o: Record<string, unknown>) => (
                    <li key={String(o.id)} className="flex items-center justify-between rounded-md border px-3 py-2">
                      <span className="font-medium">{String(o.name)}</span>
                      <Badge
                        variant="outline"
                        className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                      >
                        {String(o.default_charge_type || "fnb").toUpperCase()}
                      </Badge>
                    </li>
                  ))}
                </ul>
                {canWrite ? (
                  <div className="flex gap-2">
                    <Input
                      value={newOutletName}
                      onChange={(e) => setNewOutletName(e.target.value)}
                      placeholder="New outlet name"
                    />
                    <Button disabled={busy || !newOutletName.trim() || !hotelId} onClick={addOutlet}>
                      Add
                    </Button>
                  </div>
                ) : null}
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
