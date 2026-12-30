"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { getOpsSnapshot } from "@/lib/ops-api";
import { formatMoney, hotelCurrency } from "@/lib/hospitality";
import { Loader2, RefreshCw } from "lucide-react";

export default function MobileOpsPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const canView =
    perms.canSeeFrontDesk ||
    perms.canToggleRoomStatus ||
    perms.canSeeRooms ||
    perms.canSeeFolios ||
    perms.canManageHotel ||
    perms.canGenerateReports;

  const q = useQuery({
    queryKey: ["ops-snapshot"],
    queryFn: getOpsSnapshot,
    enabled: canView,
    refetchInterval: 30_000,
  });

  const summary = (q.data?.summary || {}) as Record<string, unknown>;
  const links = useMemo(
    () => (Array.isArray(q.data?.quick_links) ? q.data.quick_links : []),
    [q.data],
  );
  const currency = hotelCurrency(q.data?.hotel?.currency);

  const cards = [
    { label: "Arrivals", value: summary.arrivals_today ?? 0 },
    { label: "Departures", value: summary.departures_today ?? 0 },
    { label: "In house", value: summary.in_house ?? 0 },
    { label: "Dirty", value: summary.dirty_rooms ?? 0 },
    { label: "My dirty", value: summary.my_dirty_rooms ?? 0 },
    { label: "OOO", value: summary.ooo_rooms ?? 0 },
    { label: "Open WOs", value: summary.open_work_orders ?? 0 },
    { label: "Open folios", value: summary.open_folios_with_balance ?? 0 },
    { label: "Inbox", value: summary.open_inbox_threads ?? 0 },
    { label: "Occupancy", value: `${summary.occupancy_pct ?? 0}%` },
    { label: "ADR", value: formatMoney(summary.adr, currency) },
  ];

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center gap-2 border-b border-gold-100 bg-background px-3 dark:border-border sm:h-14 sm:px-4">
        <SidebarTrigger className="-ml-1 size-9 touch-manipulation" />
        <Separator orientation="vertical" className="mr-1 hidden h-4 sm:mr-2 sm:block" />
        <div className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold">Mobile ops</span>
          <span className="block truncate text-[11px] text-muted-foreground">
            {String(q.data?.hotel?.name || "Today at a glance")}
          </span>
        </div>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="size-9"
          onClick={() => q.refetch()}
          disabled={q.isFetching}
        >
          {q.isFetching ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
        </Button>
        <div className="hidden sm:contents">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>

      <div className="min-h-0 flex-1 space-y-4 overflow-auto overscroll-y-contain px-3 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 sm:p-6">
        {!canView ? (
          <p className="text-sm text-muted-foreground">Ops access required.</p>
        ) : q.isLoading ? (
          <div className="flex justify-center py-16">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : q.isError ? (
          <p className="text-sm text-destructive">Could not load ops snapshot.</p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {cards.map((c) => (
                <Card key={c.label} className="shadow-none">
                  <CardHeader className="pb-1 pt-3 px-3">
                    <CardTitle className="text-xs font-medium text-muted-foreground">{c.label}</CardTitle>
                  </CardHeader>
                  <CardContent className="px-3 pb-3">
                    <div className="text-xl font-semibold tabular-nums text-gold-700 dark:text-gold-400">{String(c.value)}</div>
                  </CardContent>
                </Card>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {links.map((l: { label: string; href: string }) => (
                <Button key={l.href} asChild variant="outline" className="min-h-12 justify-start">
                  <Link href={l.href}>{l.label}</Link>
                </Button>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
