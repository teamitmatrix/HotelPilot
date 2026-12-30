"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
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
import { Switch } from "@/components/ui/switch";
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
import { SKILL, type Hotel, itemsFrom } from "@/lib/hospitality";
import {
  deletePackage,
  deletePromotion,
  listPromotions,
  savePackage,
  savePromotion,
  type HotelPackage,
  type Promotion,
} from "@/lib/promotions-api";
import { ArrowLeft, Loader2, Trash2 } from "lucide-react";

export default function PromotionsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canEdit = perms.canManageRooms || perms.canManageHotel;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: canEdit });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const hotelId = hotels[0]?.id ?? "";

  const q = useQuery({
    queryKey: ["promotions", hotelId],
    queryFn: () => listPromotions(hotelId || undefined),
    enabled: canEdit && !!hotelId,
  });

  const promotions: Promotion[] = Array.isArray(q.data?.promotions) ? q.data.promotions : [];
  const packages: HotelPackage[] = Array.isArray(q.data?.packages) ? q.data.packages : [];

  const [promoForm, setPromoForm] = useState({
    code: "",
    name: "",
    discount_type: "percent",
    discount_value: "10",
    min_nights: "1",
    start_date: "",
    end_date: "",
    is_active: true,
  });
  const [pkgForm, setPkgForm] = useState({
    code: "",
    name: "",
    inclusions: "",
    nightly_addon: "0",
    start_date: "",
    end_date: "",
    is_active: true,
  });

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["promotions"] });
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Promotions & packages</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Promotions & packages"
          subtitle="Promo codes and bundled stay packages for direct bookings"
          perms={perms}
          actions={
            <Button asChild variant="outline">
              <Link href="/app/hotel/inventory">
                <ArrowLeft className="mr-2 h-4 w-4" />
                Inventory
              </Link>
            </Button>
          }
        />

        {!canEdit ? (
          <p className="text-sm text-muted-foreground">Room setup access required.</p>
        ) : q.isLoading ? (
          <div className="flex h-40 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Promo codes</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-2 sm:grid-cols-2">
                  <div>
                    <Label>Code</Label>
                    <Input
                      value={promoForm.code}
                      onChange={(e) =>
                        setPromoForm({ ...promoForm, code: e.target.value.toUpperCase() })
                      }
                      className="mt-1 uppercase"
                    />
                  </div>
                  <div>
                    <Label>Name</Label>
                    <Input
                      value={promoForm.name}
                      onChange={(e) => setPromoForm({ ...promoForm, name: e.target.value })}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label>Type</Label>
                    <Select
                      value={promoForm.discount_type}
                      onValueChange={(v) => setPromoForm({ ...promoForm, discount_type: v })}
                    >
                      <SelectTrigger className="mt-1">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="percent">Percent off</SelectItem>
                        <SelectItem value="fixed">Fixed amount off</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label>Value</Label>
                    <Input
                      value={promoForm.discount_value}
                      onChange={(e) =>
                        setPromoForm({ ...promoForm, discount_value: e.target.value })
                      }
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label>Min nights</Label>
                    <Input
                      value={promoForm.min_nights}
                      onChange={(e) => setPromoForm({ ...promoForm, min_nights: e.target.value })}
                      className="mt-1"
                    />
                  </div>
                  <div className="flex items-end gap-2 pb-1">
                    <Switch
                      checked={promoForm.is_active}
                      onCheckedChange={(v) => setPromoForm({ ...promoForm, is_active: v })}
                    />
                    <span className="text-sm">Active</span>
                  </div>
                </div>
                <Button
                  onClick={async () => {
                    try {
                      await savePromotion({ hotel_id: hotelId, ...promoForm });
                      setPromoForm({
                        code: "",
                        name: "",
                        discount_type: "percent",
                        discount_value: "10",
                        min_nights: "1",
                        start_date: "",
                        end_date: "",
                        is_active: true,
                      });
                      await refresh();
                      showToast({ type: "success", message: "Promo saved" });
                    } catch (err) {
                      showToast({
                        type: "error",
                        message: err instanceof Error ? err.message : "Save failed",
                      });
                    }
                  }}
                >
                  Add promo
                </Button>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Code</TableHead>
                      <TableHead>Discount</TableHead>
                      <TableHead>Uses</TableHead>
                      <TableHead />
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {promotions.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={4} className="text-muted-foreground">
                          No promos yet.
                        </TableCell>
                      </TableRow>
                    ) : (
                      promotions.map((p) => (
                        <TableRow key={p.id}>
                          <TableCell className="font-mono text-xs">{p.code}</TableCell>
                          <TableCell>
                            {p.discount_type === "percent"
                              ? `${p.discount_value}%`
                              : p.discount_value}
                          </TableCell>
                          <TableCell className="tabular-nums">
                            {p.used_count}
                            {p.max_uses != null ? ` / ${p.max_uses}` : ""}
                          </TableCell>
                          <TableCell>
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={async () => {
                                await deletePromotion(p.id);
                                await refresh();
                              }}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))
                    )}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Packages</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-2 sm:grid-cols-2">
                  <div>
                    <Label>Code</Label>
                    <Input
                      value={pkgForm.code}
                      onChange={(e) =>
                        setPkgForm({ ...pkgForm, code: e.target.value.toUpperCase() })
                      }
                      className="mt-1 uppercase"
                    />
                  </div>
                  <div>
                    <Label>Name</Label>
                    <Input
                      value={pkgForm.name}
                      onChange={(e) => setPkgForm({ ...pkgForm, name: e.target.value })}
                      className="mt-1"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <Label>Inclusions (comma-separated)</Label>
                    <Input
                      value={pkgForm.inclusions}
                      onChange={(e) => setPkgForm({ ...pkgForm, inclusions: e.target.value })}
                      placeholder="Breakfast, Airport transfer"
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label>Nightly addon</Label>
                    <Input
                      value={pkgForm.nightly_addon}
                      onChange={(e) => setPkgForm({ ...pkgForm, nightly_addon: e.target.value })}
                      className="mt-1"
                    />
                  </div>
                  <div className="flex items-end gap-2 pb-1">
                    <Switch
                      checked={pkgForm.is_active}
                      onCheckedChange={(v) => setPkgForm({ ...pkgForm, is_active: v })}
                    />
                    <span className="text-sm">Active</span>
                  </div>
                </div>
                <Button
                  onClick={async () => {
                    try {
                      await savePackage({
                        hotel_id: hotelId,
                        ...pkgForm,
                        inclusions: pkgForm.inclusions,
                      });
                      setPkgForm({
                        code: "",
                        name: "",
                        inclusions: "",
                        nightly_addon: "0",
                        start_date: "",
                        end_date: "",
                        is_active: true,
                      });
                      await refresh();
                      showToast({ type: "success", message: "Package saved" });
                    } catch (err) {
                      showToast({
                        type: "error",
                        message: err instanceof Error ? err.message : "Save failed",
                      });
                    }
                  }}
                >
                  Add package
                </Button>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Code</TableHead>
                      <TableHead>Name</TableHead>
                      <TableHead>Addon</TableHead>
                      <TableHead />
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {packages.length === 0 ? (
                      <TableRow>
                        <TableCell colSpan={4} className="text-muted-foreground">
                          No packages yet.
                        </TableCell>
                      </TableRow>
                    ) : (
                      packages.map((p) => (
                        <TableRow key={p.id}>
                          <TableCell className="font-mono text-xs">{p.code}</TableCell>
                          <TableCell>{p.name}</TableCell>
                          <TableCell className="tabular-nums">{p.nightly_addon}</TableCell>
                          <TableCell>
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={async () => {
                                await deletePackage(p.id);
                                await refresh();
                              }}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))
                    )}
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
