"use client";

import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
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
import { useToast } from "@/components/toast-provider";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { getCrmGuest, listCrmGuests, refreshCrmLoyalty, updateCrmGuest } from "@/lib/guest-crm-api";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { Loader2, Search, Star } from "lucide-react";

export default function GuestCrmPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canView = perms.canSeeFrontDesk || perms.canSeeFolios || perms.canManageHotel;
  const canEdit = perms.canWriteBookings || perms.canManageHotel;

  const [search, setSearch] = useState("");
  const [vipOnly, setVipOnly] = useState(false);
  const [repeatOnly, setRepeatOnly] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const listQ = useQuery({
    queryKey: ["crm-guests", search, vipOnly, repeatOnly],
    queryFn: () => listCrmGuests({
      search: search || undefined,
      vip_only: vipOnly,
      repeat_only: repeatOnly,
      limit: 100,
    }),
    enabled: canView,
  });
  const guests = useMemo(
    () => (Array.isArray(listQ.data?.guests) ? listQ.data.guests : []),
    [listQ.data],
  );

  const profileQ = useQuery({
    queryKey: ["crm-guest", selectedId],
    queryFn: () => getCrmGuest(selectedId!),
    enabled: !!selectedId,
  });
  const profile = profileQ.data;
  const currency = hotelCurrency(undefined);

  const [prefs, setPrefs] = useState("");
  const [company, setCompany] = useState("");
  const [agent, setAgent] = useState("");
  const [vip, setVip] = useState(false);
  const [tags, setTags] = useState("");
  const [loyaltyTier, setLoyaltyTier] = useState("none");

  function loadEdit(p: Record<string, unknown>) {
    const g = (p.guest || {}) as Record<string, unknown>;
    setCompany(String(g.company_name || ""));
    setAgent(String(g.travel_agent || ""));
    setVip(!!g.vip);
    setTags(String(g.tags || ""));
    setLoyaltyTier(String(g.loyalty_tier || "none"));
    const pr = g.preferences && typeof g.preferences === "object" ? g.preferences : {};
    setPrefs(JSON.stringify(pr, null, 2));
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Guest CRM</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Guest CRM directory"
          subtitle="Stay history, preferences, companies, and travel agents"
          perms={perms}
        />

        {!canView ? (
          <p className="text-sm text-muted-foreground">Guest access required.</p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[1fr_1.1fr]">
            <Card>
              <CardHeader className="space-y-3">
                <CardTitle className="text-base">Directory</CardTitle>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative flex-1 min-w-[180px]">
                    <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                      className="pl-8"
                      placeholder="Search name, email, company…"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                    />
                  </div>
                  <label className="flex items-center gap-2 text-sm">
                    <Switch checked={vipOnly} onCheckedChange={setVipOnly} />
                    VIP only
                  </label>
                  <label className="flex items-center gap-2 text-sm">
                    <Switch checked={repeatOnly} onCheckedChange={setRepeatOnly} />
                    Repeat only
                  </label>
                  {canEdit ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={async () => {
                        try {
                          await refreshCrmLoyalty();
                          await queryClient.invalidateQueries({ queryKey: ["crm-guests"] });
                          showToast({ type: "success", message: "Loyalty flags refreshed" });
                        } catch (err) {
                          showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                        }
                      }}
                    >
                      Refresh loyalty
                    </Button>
                  ) : null}
                </div>
              </CardHeader>
              <CardContent>
                {listQ.isLoading ? (
                  <div className="flex justify-center py-10"><Loader2 className="h-5 w-5 animate-spin" /></div>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Guest</TableHead>
                        <TableHead>Company</TableHead>
                        <TableHead className="text-right">Stays</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {guests.length === 0 ? (
                        <TableRow><TableCell colSpan={3} className="text-muted-foreground">No guests found.</TableCell></TableRow>
                      ) : (
                        guests.map((g: Record<string, unknown>) => (
                          <TableRow
                            key={String(g.id)}
                            className="cursor-pointer"
                            onClick={() => {
                              setSelectedId(String(g.id));
                              void getCrmGuest(String(g.id)).then((p) => loadEdit(p));
                            }}
                          >
                            <TableCell>
                              <div className="flex items-center gap-1.5 font-medium">
                                {g.vip ? <Star className="h-3.5 w-3.5 fill-gold-400 text-gold-600" /> : null}
                                {String(g.first_name)} {String(g.last_name)}
                              </div>
                              <div className="flex flex-wrap gap-1 text-xs text-muted-foreground">
                                <span>{String(g.email || g.phone || "")}</span>
                                {g.is_repeat ? (
                                  <Badge
                                    variant="outline"
                                    className="border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                                  >
                                    Repeat
                                  </Badge>
                                ) : null}
                                {g.loyalty_tier ? (
                                  <Badge
                                    variant="outline"
                                    className="capitalize border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                                  >
                                    {String(g.loyalty_tier)}
                                  </Badge>
                                ) : null}
                              </div>
                            </TableCell>
                            <TableCell className="text-sm">{String(g.company_name || g.travel_agent || "—")}</TableCell>
                            <TableCell className="text-right tabular-nums">{String(g.lifetime_stays ?? 0)}</TableCell>
                          </TableRow>
                        ))
                      )}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  {profile?.guest
                    ? `${profile.guest.first_name} ${profile.guest.last_name}`
                    : "Profile"}
                </CardTitle>
              </CardHeader>
              <CardContent>
                {!selectedId ? (
                  <p className="text-sm text-muted-foreground">Select a guest.</p>
                ) : profileQ.isLoading ? (
                  <Loader2 className="h-5 w-5 animate-spin" />
                ) : profile ? (
                  <div className="space-y-4">
                    <div className="grid gap-2 sm:grid-cols-2 text-sm">
                      <div><span className="text-muted-foreground">Email</span><div>{profile.guest.email || "—"}</div></div>
                      <div><span className="text-muted-foreground">Phone</span><div>{profile.guest.phone || "—"}</div></div>
                      <div><span className="text-muted-foreground">Nationality</span><div>{profile.guest.nationality || "—"}</div></div>
                      <div>
                        <span className="text-muted-foreground">Lifetime</span>
                        <div>
                          {profile.summary?.lifetime_stays ?? 0} stays ·{" "}
                          {formatMoney(profile.summary?.lifetime_revenue, currency)}
                        </div>
                      </div>
                    </div>
                    {canEdit ? (
                      <div className="space-y-2 rounded-lg border p-3">
                        <div className="grid gap-2 sm:grid-cols-2">
                          <div>
                            <Label className="text-xs">Company</Label>
                            <Input className="mt-1" value={company} onChange={(e) => setCompany(e.target.value)} />
                          </div>
                          <div>
                            <Label className="text-xs">Travel agent</Label>
                            <Input className="mt-1" value={agent} onChange={(e) => setAgent(e.target.value)} />
                          </div>
                          <div>
                            <Label className="text-xs">Tags</Label>
                            <Input className="mt-1" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="allergy, high floor" />
                          </div>
                          <div className="flex items-end gap-2 pb-1">
                            <Switch checked={vip} onCheckedChange={setVip} />
                            <span className="text-sm">VIP</span>
                          </div>
                          <div>
                            <Label className="text-xs">Loyalty tier</Label>
                            <Select value={loyaltyTier} onValueChange={setLoyaltyTier}>
                              <SelectTrigger className="mt-1"><SelectValue /></SelectTrigger>
                              <SelectContent>
                                <SelectItem value="none">None</SelectItem>
                                <SelectItem value="silver">Silver</SelectItem>
                                <SelectItem value="gold">Gold</SelectItem>
                                <SelectItem value="platinum">Platinum</SelectItem>
                              </SelectContent>
                            </Select>
                          </div>
                        </div>
                        <div>
                          <Label className="text-xs">Preferences (JSON)</Label>
                          <Textarea className="mt-1 font-mono text-xs" rows={3} value={prefs} onChange={(e) => setPrefs(e.target.value)} />
                        </div>
                        <Button
                          size="sm"
                          onClick={async () => {
                            try {
                              let preferences: Record<string, unknown> = {};
                              try {
                                preferences = prefs.trim() ? JSON.parse(prefs) : {};
                              } catch {
                                showToast({ type: "error", message: "Preferences must be valid JSON" });
                                return;
                              }
                              await updateCrmGuest(selectedId!, {
                                company_name: company || null,
                                travel_agent: agent || null,
                                tags: tags || null,
                                vip,
                                loyalty_tier: loyaltyTier === "none" ? null : loyaltyTier,
                                preferences,
                              });
                              await queryClient.invalidateQueries({ queryKey: ["crm-guest", selectedId] });
                              await queryClient.invalidateQueries({ queryKey: ["crm-guests"] });
                              showToast({ type: "success", message: "Guest updated" });
                            } catch (err) {
                              showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                            }
                          }}
                        >
                          Save profile
                        </Button>
                      </div>
                    ) : null}
                    <div>
                      <h3 className="mb-2 text-sm font-medium">Stay history</h3>
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Dates</TableHead>
                            <TableHead>Status</TableHead>
                            <TableHead className="text-right">Revenue</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {(profile.stays || []).length === 0 ? (
                            <TableRow><TableCell colSpan={3} className="text-muted-foreground">No stays.</TableCell></TableRow>
                          ) : (
                            (profile.stays || []).slice(0, 20).map((s: Record<string, unknown>) => (
                              <TableRow key={String(s.reservation_id)}>
                                <TableCell className="text-xs">
                                  {String(s.check_in)} → {String(s.check_out)}
                                  <div className="text-muted-foreground">{String(s.room_type || "")}</div>
                                </TableCell>
                                <TableCell>
                                  <Badge
                                    variant="outline"
                                    className={
                                      ["checked_in", "checked_out"].includes(String(s.status))
                                        ? "border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory"
                                        : "border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400"
                                    }
                                  >
                                    {String(s.status)}
                                  </Badge>
                                </TableCell>
                                <TableCell className="text-right tabular-nums">{formatMoney(s.revenue, currency)}</TableCell>
                              </TableRow>
                            ))
                          )}
                        </TableBody>
                      </Table>
                    </div>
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
