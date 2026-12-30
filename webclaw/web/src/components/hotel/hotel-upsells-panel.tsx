"use client";

import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useToast } from "@/components/toast-provider";
import {
  deleteUpsellOffer,
  listUpsellOffers,
  saveUpsellOffer,
  type UpsellOffer,
} from "@/lib/upsells-api";
import { Loader2, Trash2 } from "lucide-react";

const KINDS = [
  { value: "room_upgrade", label: "Room upgrade" },
  { value: "late_checkout", label: "Late checkout" },
] as const;

export function HotelUpsellsPanel({ hotelId }: { hotelId: string }) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const offersQ = useQuery({
    queryKey: ["hotel-upsells", hotelId],
    queryFn: () => listUpsellOffers(hotelId),
    enabled: Boolean(hotelId),
  });

  const [kind, setKind] = useState<string>("room_upgrade");
  const [title, setTitle] = useState("Room upgrade");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("50");
  const [enabled, setEnabled] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const label = KINDS.find((k) => k.value === kind)?.label || "Offer";
    setTitle((t) => (t === "Room upgrade" || t === "Late checkout" ? label : t));
  }, [kind]);

  async function createOffer() {
    if (!hotelId || !title.trim()) return;
    setSaving(true);
    try {
      await saveUpsellOffer({
        hotel_id: hotelId,
        kind,
        title: title.trim(),
        description,
        amount,
        enabled,
      });
      await queryClient.invalidateQueries({ queryKey: ["hotel-upsells", hotelId] });
      showToast({ type: "success", message: "Upsell offer saved" });
      setDescription("");
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Save failed",
      });
    } finally {
      setSaving(false);
    }
  }

  async function toggleOffer(offer: UpsellOffer, next: boolean) {
    try {
      await saveUpsellOffer({
        id: offer.id,
        hotel_id: offer.hotel_id,
        kind: offer.kind,
        title: offer.title,
        description: offer.description || "",
        amount: offer.amount,
        enabled: next,
      });
      await queryClient.invalidateQueries({ queryKey: ["hotel-upsells", hotelId] });
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Update failed",
      });
    }
  }

  async function removeOffer(offer: UpsellOffer) {
    try {
      await deleteUpsellOffer(offer.id);
      await queryClient.invalidateQueries({ queryKey: ["hotel-upsells", hotelId] });
      showToast({ type: "success", message: "Offer removed" });
    } catch (err) {
      showToast({
        type: "error",
        message: err instanceof Error ? err.message : "Delete failed",
      });
    }
  }

  const offers = offersQ.data || [];

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Guest upsell offers</CardTitle>
          <CardDescription>
            Guests can accept upgrade or late checkout offers in the booking portal. Accepted
            offers post to the folio automatically.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label>Kind</Label>
            <Select value={kind} onValueChange={setKind}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {KINDS.map((k) => (
                  <SelectItem key={k.value} value={k.value}>
                    {k.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Amount</Label>
            <Input value={amount} onChange={(e) => setAmount(e.target.value)} />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label>Title</Label>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label>Description</Label>
            <Textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Shown to the guest in the portal"
            />
          </div>
          <div className="flex items-center gap-2 sm:col-span-2">
            <Switch checked={enabled} onCheckedChange={setEnabled} />
            <span className="text-sm">Enabled for guest portal</span>
          </div>
          <div className="sm:col-span-2">
            <Button onClick={createOffer} disabled={saving || !hotelId}>
              {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              Add offer
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Configured offers</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {offersQ.isLoading ? (
            <div className="flex justify-center py-6">
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            </div>
          ) : offers.length === 0 ? (
            <p className="text-sm text-muted-foreground">No upsell offers yet.</p>
          ) : (
            offers.map((offer) => (
              <div
                key={offer.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{offer.title}</span>
                    <Badge variant="outline" className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                      {offer.kind.replace(/_/g, " ")}
                    </Badge>
                    {!offer.enabled ? (
                      <Badge variant="outline" className="border-gold-600/40 text-gold-700 dark:text-gold-400">
                        Disabled
                      </Badge>
                    ) : (
                      <Badge variant="outline" className="border-forest-700/40 bg-forest-50 text-forest-800 dark:bg-forest-800 dark:text-ivory">
                        Enabled
                      </Badge>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {offer.amount}
                    {offer.description ? ` · ${offer.description}` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Switch
                    checked={offer.enabled}
                    onCheckedChange={(v) => toggleOffer(offer, v)}
                  />
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    onClick={() => removeOffer(offer)}
                    aria-label="Delete offer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
