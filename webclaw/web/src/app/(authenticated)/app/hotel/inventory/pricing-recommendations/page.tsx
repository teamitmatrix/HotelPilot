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
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { useToast } from "@/components/toast-provider";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import {
  applyPricingRecommendation,
  dismissPricingRecommendation,
  generatePricingRecommendations,
  listPricingRecommendations,
} from "@/lib/p3-api";
import { Loader2 } from "lucide-react";

export default function PricingRecommendationsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const { showToast } = useToast();
  const qc = useQueryClient();
  const canView = perms.canManageRooms || perms.canGenerateReports || perms.canManageHotel;
  const canWrite = perms.canManageRooms || perms.canManageHotel;
  const [busy, setBusy] = useState(false);

  const q = useQuery({
    queryKey: ["pricing-recs"],
    queryFn: () => listPricingRecommendations({ status: "pending" }),
    enabled: canView,
  });
  const rows = useMemo(
    () => (Array.isArray(q.data?.recommendations) ? q.data.recommendations : []),
    [q.data],
  );

  return (
    <div className="flex flex-1 flex-col">
      <header className="flex h-14 items-center gap-2 border-b border-gold-100 bg-background px-4 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Pricing recommendations</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>
      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Pulse-style pricing suggestions"
          subtitle="Rule-based recommendations from occupancy bands and competitor rates"
          perms={perms}
          actions={
            canWrite ? (
              <Button
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  try {
                    const res = await generatePricingRecommendations(14);
                    showToast({ type: "success", message: `Generated ${res.created ?? 0} suggestions` });
                    await qc.invalidateQueries({ queryKey: ["pricing-recs"] });
                  } catch (err) {
                    showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                Generate 14-day recommendations
              </Button>
            ) : null
          }
        />
        {!canView ? (
          <p className="text-sm text-muted-foreground">Access required.</p>
        ) : q.isLoading ? (
          <div className="flex justify-center py-16"><Loader2 className="h-6 w-6 animate-spin" /></div>
        ) : (
          <Card>
            <CardHeader><CardTitle className="text-base">Pending ({rows.length})</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Room type</TableHead>
                    <TableHead className="text-right">Current</TableHead>
                    <TableHead className="text-right">Suggested</TableHead>
                    <TableHead>Confidence</TableHead>
                    <TableHead>Why</TableHead>
                    <TableHead></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rows.length === 0 ? (
                    <TableRow><TableCell colSpan={7} className="text-muted-foreground">No pending recommendations. Generate to refresh.</TableCell></TableRow>
                  ) : rows.map((r: Record<string, unknown>) => (
                    <TableRow key={String(r.id)}>
                      <TableCell className="whitespace-nowrap">{String(r.stay_date)}</TableCell>
                      <TableCell className="font-medium">{String(r.room_type_name)}</TableCell>
                      <TableCell className="text-right tabular-nums">{formatMoney(r.current_rate, hotelCurrency(undefined))}</TableCell>
                      <TableCell className="text-right tabular-nums font-medium">{formatMoney(r.suggested_rate, hotelCurrency(undefined))}</TableCell>
                      <TableCell>
                        <Badge variant="outline" className="border-gold-600/40 bg-gold-100 text-gold-700 dark:bg-gold-400/15 dark:text-gold-400">
                          {String(r.confidence)}
                        </Badge>
                      </TableCell>
                      <TableCell className="max-w-[240px] truncate text-xs text-muted-foreground">
                        {Array.isArray((r.rationale as { reasons?: string[] })?.reasons)
                          ? ((r.rationale as { reasons: string[] }).reasons).join(", ")
                          : "—"}
                      </TableCell>
                      <TableCell className="space-x-2 text-right">
                        {canWrite ? (
                          <>
                            <Button size="sm" onClick={async () => {
                              try {
                                await applyPricingRecommendation(String(r.id));
                                showToast({ type: "success", message: "Applied as yield rate" });
                                await qc.invalidateQueries({ queryKey: ["pricing-recs"] });
                              } catch (err) {
                                showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                              }
                            }}>Apply</Button>
                            <Button size="sm" variant="outline" onClick={async () => {
                              try {
                                await dismissPricingRecommendation(String(r.id));
                                await qc.invalidateQueries({ queryKey: ["pricing-recs"] });
                              } catch (err) {
                                showToast({ type: "error", message: err instanceof Error ? err.message : "Failed" });
                              }
                            }}>Dismiss</Button>
                          </>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
