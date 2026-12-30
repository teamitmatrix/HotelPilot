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
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { todayIso } from "@/components/hotel/report-page-shell";
import {
  createVenueBooking, listVenueBookings, listVenues, saveVenue, saveVenueOffering,
} from "@/lib/p3-api";
import { Loader2 } from "lucide-react";

export default function VenuesPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canSeeFolios || perms.canSeeFrontDesk || perms.canManageHotel;
  const canWrite = perms.canWriteFolios || perms.canManageHotel;

  const [venueName, setVenueName] = useState("");
  const [venueKind, setVenueKind] = useState("spa");
  const [selectedVenue, setSelectedVenue] = useState("");
  const [offerTitle, setOfferTitle] = useState("");
  const [offerPrice, setOfferPrice] = useState("");
  const [guestName, setGuestName] = useState("");
  const [scheduledAt, setScheduledAt] = useState(`${todayIso()}T10:00`);
  const [busy, setBusy] = useState(false);

  const venuesQ = useQuery({
    queryKey: ["venues"],
    queryFn: () => listVenues(),
    enabled: canView,
  });
  const venues = useMemo(
    () => (Array.isArray(venuesQ.data?.venues) ? venuesQ.data.venues : []),
    [venuesQ.data],
  );
  const bookingsQ = useQuery({
    queryKey: ["venue-bookings"],
    queryFn: () => listVenueBookings(),
    enabled: canView,
  });
  const bookings = useMemo(
    () => (Array.isArray(bookingsQ.data?.bookings) ? bookingsQ.data.bookings : []),
    [bookingsQ.data],
  );
  const selected = venues.find((v: { id: string }) => v.id === selectedVenue);

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Spa / venues</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Spa, activities & venues"
          subtitle="Catalog offerings and book appointments against guest stays"
          perms={perms}
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Venues</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                {venuesQ.isLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : (
                  <div className="space-y-2">
                    {venues.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No venues yet.</p>
                    ) : venues.map((v: Record<string, unknown>) => (
                      <button
                        key={String(v.id)}
                        type="button"
                        className={`w-full rounded-md border px-3 py-2 text-left text-sm ${selectedVenue === v.id ? "border-gold-600 bg-gold-100 dark:border-gold-400 dark:bg-gold-400/15" : ""}`}
                        onClick={() => setSelectedVenue(String(v.id))}
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{String(v.name)}</span>
                          <Badge variant="outline" className="capitalize border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">{String(v.kind)}</Badge>
                        </div>
                        <div className="text-xs text-muted-foreground">
                          {(Array.isArray(v.offerings) ? v.offerings.length : 0)} offerings
                        </div>
                      </button>
                    ))}
                  </div>
                )}
                {canWrite ? (
                  <div className="flex flex-wrap gap-2">
                    <Input className="min-w-[140px] flex-1" value={venueName} onChange={(e) => setVenueName(e.target.value)} placeholder="Venue name" />
                    <Select value={venueKind} onValueChange={setVenueKind}>
                      <SelectTrigger className="w-[130px]"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="spa">Spa</SelectItem>
                        <SelectItem value="activity">Activity</SelectItem>
                        <SelectItem value="venue">Venue</SelectItem>
                        <SelectItem value="other">Other</SelectItem>
                      </SelectContent>
                    </Select>
                    <Button disabled={busy || !venueName.trim()} onClick={async () => {
                      setBusy(true);
                      try {
                        await saveVenue({ name: venueName.trim(), kind: venueKind });
                        setVenueName("");
                        await qc.invalidateQueries({ queryKey: ["venues"] });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      } finally {
                        setBusy(false);
                      }
                    }}>Add venue</Button>
                  </div>
                ) : null}
                {selected && canWrite ? (
                  <div className="space-y-2 rounded-md border p-3">
                    <div className="text-sm font-medium">Add offering to {String(selected.name)}</div>
                    <div className="flex flex-wrap gap-2">
                      <Input className="flex-1" value={offerTitle} onChange={(e) => setOfferTitle(e.target.value)} placeholder="Service title" />
                      <Input className="w-[100px]" type="number" step="0.01" value={offerPrice} onChange={(e) => setOfferPrice(e.target.value)} placeholder="Price" />
                      <Button disabled={busy || !offerTitle.trim()} onClick={async () => {
                        setBusy(true);
                        try {
                          await saveVenueOffering({
                            venue_id: selectedVenue,
                            title: offerTitle.trim(),
                            price: offerPrice || "0",
                          });
                          setOfferTitle("");
                          setOfferPrice("");
                          await qc.invalidateQueries({ queryKey: ["venues"] });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        } finally {
                          setBusy(false);
                        }
                      }}>Add</Button>
                    </div>
                    <ul className="text-sm text-muted-foreground">
                      {(Array.isArray(selected.offerings) ? selected.offerings : []).map((o: Record<string, unknown>) => (
                        <li key={String(o.id)}>{String(o.title)} · {formatMoney(o.price, hotelCurrency(undefined))}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Bookings</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                {canWrite ? (
                  <div className="space-y-2 rounded-md border p-3">
                    <div className="grid gap-2 sm:grid-cols-2">
                      <div>
                        <Label className="text-xs">Venue</Label>
                        <Select value={selectedVenue || "__none"} onValueChange={(v) => setSelectedVenue(v === "__none" ? "" : v)}>
                          <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="__none">Select…</SelectItem>
                            {venues.map((v: { id: string; name: string }) => (
                              <SelectItem key={v.id} value={v.id}>{v.name}</SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-xs">When</Label>
                        <Input type="datetime-local" value={scheduledAt} onChange={(e) => setScheduledAt(e.target.value)} />
                      </div>
                    </div>
                    <Input value={guestName} onChange={(e) => setGuestName(e.target.value)} placeholder="Guest name" />
                    <Button disabled={busy || !selectedVenue || !scheduledAt} onClick={async () => {
                      setBusy(true);
                      try {
                        await createVenueBooking({
                          venue_id: selectedVenue,
                          scheduled_at: scheduledAt,
                          guest_name: guestName || undefined,
                          offering_id: Array.isArray(selected?.offerings) && selected.offerings[0]
                            ? selected.offerings[0].id
                            : undefined,
                        });
                        setGuestName("");
                        await qc.invalidateQueries({ queryKey: ["venue-bookings"] });
                        showToast({ type: "success", message: "Booking created" });
                      } catch (err) {
                        showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                      } finally {
                        setBusy(false);
                      }
                    }}>Book</Button>
                  </div>
                ) : null}
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>When</TableHead>
                      <TableHead>Venue</TableHead>
                      <TableHead>Guest</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {bookings.length === 0 ? (
                      <TableRow><TableCell colSpan={4} className="text-muted-foreground">No bookings.</TableCell></TableRow>
                    ) : bookings.map((b: Record<string, unknown>) => (
                      <TableRow key={String(b.id)}>
                        <TableCell className="text-xs whitespace-nowrap">{String(b.scheduled_at)}</TableCell>
                        <TableCell>
                          <div className="font-medium">{String(b.venue_name)}</div>
                          <div className="text-xs text-muted-foreground">{String(b.offering_title || "")}</div>
                        </TableCell>
                        <TableCell>{String(b.guest_name || "—")}</TableCell>
                        <TableCell>
                          <Badge
                            variant="outline"
                            className={
                              String(b.status).toLowerCase() === "confirmed" || String(b.status).toLowerCase() === "completed"
                                ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                                : String(b.status).toLowerCase() === "cancelled"
                                  ? "border-destructive/40 text-destructive"
                                  : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                            }
                          >
                            {String(b.status)}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
