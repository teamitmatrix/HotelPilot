"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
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
  getBookingEngineSettings,
  saveBookingEngineSettings,
} from "@/lib/booking-engine-api";
import { ArrowLeft, Copy, Loader2 } from "lucide-react";

export default function BookingEngineSettingsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const canEdit = perms.canManageRooms || perms.canManageHotel;

  const hotelsQ = useEntityList(SKILL, "list-hotels", { limit: "20" }, { enabled: canEdit });
  const hotels = itemsFrom<Hotel>(hotelsQ.data, "hotels");
  const hotelId = hotels[0]?.id ?? "";

  const settingsQ = useQuery({
    queryKey: ["booking-engine-settings", hotelId],
    queryFn: () => getBookingEngineSettings(hotelId || undefined),
    enabled: canEdit && !!hotelId,
  });

  const [enabled, setEnabled] = useState(true);
  const [slug, setSlug] = useState("");
  const [headline, setHeadline] = useState("");
  const [intro, setIntro] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const d = settingsQ.data;
    if (!d) return;
    setEnabled(!!d.enabled);
    setSlug(String(d.slug || ""));
    setHeadline(String(d.headline || ""));
    setIntro(String(d.intro || ""));
  }, [settingsQ.data]);

  const publicPath = slug ? `/book/${slug}` : null;
  const publicUrl =
    typeof window !== "undefined" && publicPath
      ? `${window.location.origin}${publicPath}`
      : publicPath;

  async function onSave() {
    setSaving(true);
    try {
      await saveBookingEngineSettings({
        hotel_id: hotelId,
        enabled,
        slug,
        headline,
        intro,
      });
      await queryClient.invalidateQueries({ queryKey: ["booking-engine-settings"] });
      showToast({ type: "success", message: "Booking engine saved" });
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Save failed",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Direct booking engine</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Direct booking engine"
          subtitle="Commission-free website booking page for your hotel"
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
        ) : settingsQ.isLoading ? (
          <div className="flex h-40 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Public booking page</CardTitle>
              <CardDescription>
                Guests book at <code className="text-xs">/book/your-slug</code> with no OTA fees.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between rounded-lg border p-3">
                <div>
                  <div className="text-sm font-medium">Enabled</div>
                  <div className="text-xs text-muted-foreground">Publish the public booking page</div>
                </div>
                <Switch checked={enabled} onCheckedChange={setEnabled} />
              </div>
              <div>
                <Label>URL slug</Label>
                <Input
                  value={slug}
                  onChange={(e) =>
                    setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))
                  }
                  placeholder="grand-hotel"
                  className="mt-1 max-w-md"
                />
              </div>
              <div>
                <Label>Headline</Label>
                <Input
                  value={headline}
                  onChange={(e) => setHeadline(e.target.value)}
                  placeholder="Book direct and save"
                  className="mt-1"
                />
              </div>
              <div>
                <Label>Intro</Label>
                <Textarea
                  value={intro}
                  onChange={(e) => setIntro(e.target.value)}
                  placeholder="Reserve on our site — no OTA commission."
                  className="mt-1"
                />
              </div>
              {publicUrl ? (
                <div className="flex flex-wrap items-center gap-2 rounded-lg border border-gold-100 bg-gold-100/50 p-3 text-sm dark:border-border dark:bg-gold-400/15">
                  <span className="truncate font-mono text-xs">{publicUrl}</span>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      void navigator.clipboard.writeText(publicUrl);
                      showToast({ type: "success", message: "Link copied" });
                    }}
                  >
                    <Copy className="mr-1 h-3.5 w-3.5" />
                    Copy
                  </Button>
                  <Button asChild size="sm" variant="secondary">
                    <a href={publicPath!} target="_blank" rel="noreferrer">
                      Open
                    </a>
                  </Button>
                </div>
              ) : null}
              <Button onClick={onSave} disabled={saving || !slug}>
                {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                Save
              </Button>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
