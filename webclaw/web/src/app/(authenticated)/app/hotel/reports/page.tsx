"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  Archive,
  ArrowRightLeft,
  BarChart3,
  BedDouble,
  BookOpen,
  Building2,
  CalendarCheck2,
  CircleDollarSign,
  ClipboardList,
  Clock,
  FileSpreadsheet,
  Globe2,
  History,
  Layers,
  LogIn,
  LogOut,
  Scale,
  ScrollText,
  Sparkles,
  Star,
  Timer,
  Users,
  Percent,
  Radio,
  RefreshCw,
  TrendingUp,
  Undo2,
  Wallet,
  Wrench,
  XCircle,
  Zap,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";
import { ChatToggleButton } from "@/components/chat-panel";
import { ThemeToggle } from "@/components/theme-toggle";
import { ConnectionStatus } from "@/components/connection-status";
import { HotelOpsHeader } from "@/components/hotel/hotel-ops-header";
import { useAuth } from "@/lib/auth";
import { useHotelPermissions } from "@/lib/rbac";
import { loadReportPrefs, toggleFavorite } from "@/lib/report-prefs";
import { cn } from "@/lib/utils";

type ReportSection = "Favorites" | "Operations" | "Revenue" | "Finance" | "Accounting";

type ReportCard = {
  href: string;
  title: string;
  description: string;
  icon: React.ElementType;
  section: ReportSection;
  show: boolean;
};

export default function HotelReportsHubPage() {
  const { user } = useAuth();
  const perms = useHotelPermissions(user);
  const tenantId = user?.tenant_id || user?.active_property_id || "";
  const [favorites, setFavorites] = useState<string[]>(() =>
    loadReportPrefs(user?.user_id, tenantId).favorites,
  );

  const cards: ReportCard[] = [
    {
      href: "/app/hotel/analytics",
      title: "Performance analytics",
      description: "Occupancy, ADR, RevPAR, trends, booking sources, and branch comparison. Excel/PDF export.",
      icon: BarChart3,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/arrivals",
      title: "Arrival list",
      description: "Expected check-ins for a date range — guest, room, pax, and status. Excel/PDF export.",
      icon: LogIn,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/departures",
      title: "Departure list",
      description: "Scheduled check-outs, still in-house vs already departed. Excel/PDF export.",
      icon: LogOut,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/in-house",
      title: "In-house list",
      description: "Guests staying on a business date with room, stay dates, and pax. Excel/PDF export.",
      icon: Users,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/check-ins",
      title: "Check-in / check-out log",
      description: "Combined arrivals and departures for a date range. Excel/PDF export.",
      icon: ClipboardList,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/bookings",
      title: "Bookings & cancellations",
      description: "Stays overlapping the period, including cancelled and no-show counts. Excel/PDF export.",
      icon: CalendarCheck2,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/rooms",
      title: "Rooms status",
      description: "Vacant / dirty / OOO ops view with filters and floor grouping. Excel/PDF export.",
      icon: BedDouble,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/cashier-shift",
      title: "Cashier / shift report",
      description: "Posted payments for a shift window with totals by payment method. Excel/PDF export.",
      icon: Wallet,
      section: "Operations",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/manager-flash",
      title: "Manager flash",
      description: "Daily occupancy, ADR, RevPAR, and room revenue with prior-day compare. Excel/PDF export.",
      icon: Zap,
      section: "Operations",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/expected-occupancy",
      title: "Expected occupancy",
      description: "Forward 7–14 day sold / vacant / occupancy outlook with arrivals and departures. Excel/PDF export.",
      icon: BarChart3,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/channel-sync",
      title: "Channel sync / booking import log",
      description:
        "Ops sync health plus audit trail of OTA bookings mapped to PMS reservations. Excel/PDF export.",
      icon: Radio,
      section: "Operations",
      show: perms.canGenerateReports || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/company-agent",
      title: "Company / travel-agent production",
      description: "Room nights and revenue by corporate account or travel agent. Excel/PDF export.",
      icon: Users,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/nationality-segment",
      title: "Nationality / market segment",
      description: "Stay mix by guest nationality and booking market segment. Excel/PDF export.",
      icon: Globe2,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/repeat-guests",
      title: "Repeat-guest report",
      description: "Returning guests with lifetime and period stay/revenue totals. Excel/PDF export.",
      icon: RefreshCw,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/promo-performance",
      title: "Package / promotion performance",
      description: "Bookings and revenue tagged with promo codes or packages. Excel/PDF export.",
      icon: Percent,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/direct-vs-ota",
      title: "Direct vs OTA profitability",
      description: "Channel mix with OTA commission estimates and net revenue. Excel/PDF export.",
      icon: Scale,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/ancillary-upsell",
      title: "Ancillary / upsell revenue",
      description: "Accepted upsells plus F&B and other folio charges. Excel/PDF export.",
      icon: Sparkles,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/builder",
      title: "Custom report builder",
      description: "Pick/reorder columns, save definitions, and schedule emailed CSV delivery. Excel/PDF export.",
      icon: FileSpreadsheet,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/competitor-shopping",
      title: "Competitor rate shopping",
      description: "Own rates vs competitor observations by stay date with parity gap. Excel/PDF export.",
      icon: TrendingUp,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/multi-property",
      title: "Multi-property consolidation",
      description: "Owner rollup of occupancy, ADR, RevPAR, and revenue by branch. Excel/PDF export.",
      icon: Building2,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/budget-vs-actual",
      title: "Budget vs actual",
      description: "ERP account budgets compared to GL actuals by fiscal year. Excel/PDF export.",
      icon: Scale,
      section: "Finance",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/lost-found",
      title: "Lost & found",
      description: "Found-item register with stored / claimed / disposed status. Excel/PDF export.",
      icon: Archive,
      section: "Operations",
      show: perms.canGenerateReports || perms.canSeeRooms,
    },
    {
      href: "/app/hotel/reports/room-moves-vip",
      title: "Room moves & VIP / special requests",
      description: "Room reassignment log plus VIP, repeat, and preference arrivals. Excel/PDF export.",
      icon: ArrowRightLeft,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/channel-production",
      title: "Channel production",
      description: "Bookings, room nights, revenue, and ADR by OTA vs direct. Excel/PDF export.",
      icon: BarChart3,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/channel-commission",
      title: "Commission estimate",
      description: "OTA revenue × connection commission % with net after commission. Excel/PDF export.",
      icon: Percent,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/pickup-pace",
      title: "Pickup / pace",
      description: "On-the-books room nights for the next N days vs last year. Excel/PDF export.",
      icon: TrendingUp,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/forecast",
      title: "Forecast (30 / 90 days)",
      description: "Forward occupancy and projected room revenue / ADR / RevPAR. Excel/PDF export.",
      icon: TrendingUp,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/cancellations-by-source",
      title: "Cancellation & no-show by source",
      description: "Lost bookings and estimated lost revenue by channel. Excel/PDF export.",
      icon: XCircle,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/los-mix",
      title: "Length-of-stay mix",
      description: "Stay-length distribution with ALOS for overlapping reservations. Excel/PDF export.",
      icon: Layers,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/lead-time",
      title: "Lead-time report",
      description: "Booking lead time (created → arrival) buckets for arrivals in range. Excel/PDF export.",
      icon: Clock,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/rate-plan-mix",
      title: "Rate-plan mix",
      description: "Room nights and revenue by resolved rate plan per night. Excel/PDF export.",
      icon: Percent,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/hk-by-floor",
      title: "HK status by floor",
      description: "Live clean / dirty / occupied / OOO counts grouped by floor. Excel/PDF export.",
      icon: Sparkles,
      section: "Operations",
      show: perms.canGenerateReports || perms.canToggleRoomStatus,
    },
    {
      href: "/app/hotel/reports/hk-turnaround",
      title: "Rooms cleaned vs pending",
      description: "Pending dirty rooms and dirty→clean turnaround time from status events. Excel/PDF export.",
      icon: Timer,
      section: "Operations",
      show: perms.canGenerateReports || perms.canToggleRoomStatus,
    },
    {
      href: "/app/hotel/reports/ooo-log",
      title: "Out-of-order / maintenance log",
      description: "OOO status events and rooms currently out of order. Excel/PDF export.",
      icon: Wrench,
      section: "Operations",
      show: perms.canGenerateReports || perms.canToggleRoomStatus,
    },
    {
      href: "/app/hotel/revenue",
      title: "Revenue by booking",
      description: "Collected payments, charges, and outstanding balances by reservation. Excel/PDF export.",
      icon: CircleDollarSign,
      section: "Revenue",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/folio-detail",
      title: "Guest folio detail",
      description: "Folio statements with charge and payment lines for export. Excel/PDF export.",
      icon: FileSpreadsheet,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/ar-aging",
      title: "City ledger / AR aging",
      description: "Open guest folio balances by Current / 30 / 60 / 90+ days. Excel/PDF export.",
      icon: BookOpen,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/payment-mix",
      title: "Payment method mix",
      description: "Posted payments by cash / card / bank / other with share %. Excel/PDF export.",
      icon: Wallet,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/deposits",
      title: "Deposit / advance payments",
      description: "Guarantee and deposit captures posted to folios. Excel/PDF export.",
      icon: CircleDollarSign,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/refund-adjustment",
      title: "Refund & adjustment log",
      description: "Negative folio lines, discounts, refunds, and voided payments. Excel/PDF export.",
      icon: Undo2,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/rate-override",
      title: "Rate override / complimentary / house-use",
      description: "Booked vs plan rate, zero-rate stays, and discount folio lines. Excel/PDF export.",
      icon: Percent,
      section: "Revenue",
      show: perms.canGenerateReports || perms.canSeeFolios,
    },
    {
      href: "/app/hotel/reports/profit-loss",
      title: "Profit & Loss",
      description: "Income, expenses, and net income for a date range. Excel/PDF export.",
      icon: Scale,
      section: "Finance",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/balance-sheet",
      title: "Balance sheet",
      description: "Assets, liabilities, and equity as of a date. Excel/PDF export.",
      icon: Scale,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/cash-flow",
      title: "Cash flow",
      description: "Operating, investing, and financing cash movements. Excel/PDF export.",
      icon: Wallet,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/department-pnl",
      title: "Department / cost-center P&L",
      description: "GL actuals rolled up by cost center for the period. Excel/PDF export.",
      icon: Building2,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/journals",
      title: "Journal entries",
      description: "Read-only journal list from the property ERP company. Excel/PDF export.",
      icon: BookOpen,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canSeeLedger || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/tax",
      title: "Tax summary",
      description: "Tax collected, paid, and net liability by tax account. Excel/PDF export.",
      icon: FileSpreadsheet,
      section: "Finance",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/invoices",
      title: "Invoices / AR",
      description: "Corporate city-ledger invoices with billed and outstanding totals. Excel/PDF export.",
      icon: BookOpen,
      section: "Finance",
      show: perms.canGenerateReports || perms.canSeeInvoices,
    },
    {
      href: "/app/hotel/reports/reputation-trends",
      title: "Reputation / review score trends",
      description: "Average rating, volume, and response rate by day and provider. Excel/PDF export.",
      icon: Star,
      section: "Operations",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/staff-productivity",
      title: "Staff productivity / labor vs occupancy",
      description: "HK cleans by attendant compared with daily occupancy. Excel/PDF export.",
      icon: Users,
      section: "Operations",
      show: perms.canGenerateReports || perms.canToggleRoomStatus,
    },
    {
      href: "/app/hotel/reports/energy-cpor",
      title: "Energy / cost per occupied room",
      description: "Meter readings and utility cost vs occupied nights (CPOR). Excel/PDF export.",
      icon: Zap,
      section: "Operations",
      show: perms.canGenerateReports || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/long-stay",
      title: "Long-stay / weekly-monthly performance",
      description: "Short vs weekly vs monthly stay production by LOS and charge basis. Excel/PDF export.",
      icon: BedDouble,
      section: "Revenue",
      show: perms.canGenerateReports,
    },
    {
      href: "/app/hotel/reports/night-audit",
      title: "Night audit history",
      description: "Past closeouts with KPI summary, Excel/PDF list export, and per-run PDF.",
      icon: History,
      section: "Accounting",
      show: perms.canRunNightAudit,
    },
    {
      href: "/app/hotel/reports/night-audit-exceptions",
      title: "Night-audit variance / exceptions",
      description: "Exceptions across runs plus cash drawer expected vs closing variance. Excel/PDF export.",
      icon: History,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canRunNightAudit,
    },
    {
      href: "/app/hotel/reports/user-activity",
      title: "User activity / void audit",
      description: "Staff skill mutations, voided payments, and attributed HK status changes. Excel/PDF export.",
      icon: ScrollText,
      section: "Accounting",
      show: perms.canGenerateReports || perms.canManageHotel,
    },
    {
      href: "/app/hotel/reports/ledger",
      title: "Trial balance / GL",
      description: "Period trial balance and general ledger detail. Excel/PDF export.",
      icon: BookOpen,
      section: "Accounting",
      show: perms.canSeeLedger || perms.canSeeTaxReports || perms.canManageHotel,
    },
  ];

  const visibleCards = useMemo(() => cards.filter((c) => c.show), [cards]);
  const favoriteItems = useMemo(
    () => visibleCards.filter((c) => favorites.includes(c.href)),
    [visibleCards, favorites],
  );

  const sections = (
    ["Favorites", "Operations", "Revenue", "Finance", "Accounting"] as const
  ).map((section) => ({
    section,
    items:
      section === "Favorites"
        ? favoriteItems
        : visibleCards.filter((c) => c.section === section),
  }));

  const canSeeAny = visibleCards.length > 0;

  function onToggleFavorite(e: React.MouseEvent, href: string) {
    e.preventDefault();
    e.stopPropagation();
    if (!user?.user_id || !tenantId) return;
    const next = toggleFavorite(user.user_id, tenantId, href);
    setFavorites(next.favorites);
  }

  return (
    <div className="flex flex-col">
      <header className="flex h-14 items-center gap-4 border-b border-gold-100 bg-background px-6 dark:border-border">
        <SidebarTrigger />
        <Separator orientation="vertical" className="h-6" />
        <h1 className="text-lg font-semibold">Reports</h1>
        <div className="ml-auto flex items-center gap-2">
          <ConnectionStatus />
          <ThemeToggle />
          <ChatToggleButton />
        </div>
      </header>

      <div className="flex-1 space-y-6 p-6">
        <HotelOpsHeader
          title="Reports"
          subtitle="Star favorites and use Today / MTD / Last 7d / Last 30d presets on report pages"
          perms={perms}
        />

        {!canSeeAny ? (
          <p className="text-sm text-muted-foreground">
            No reports are available for your role.
          </p>
        ) : (
          <div className="space-y-8">
            {sections.map(({ section, items }) =>
              items.length === 0 ? null : (
                <section key={section} className="space-y-3">
                  <div className="flex items-center gap-2">
                    {section === "Favorites" ? (
                      <Star className="h-4 w-4 text-muted-foreground" />
                    ) : (
                      <ClipboardList className="h-4 w-4 text-muted-foreground" />
                    )}
                    <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
                      {section}
                    </h2>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                    {items.map((card) => {
                      const Icon = card.icon;
                      const starred = favorites.includes(card.href);
                      return (
                        <Link key={card.href} href={card.href} className="group relative">
                          <Card className="h-full transition-colors group-hover:border-gold-600/40">
                            <CardHeader className="flex flex-row items-start gap-3 space-y-0">
                              <div className="rounded-md border border-gold-100 bg-gold-100/60 p-2 dark:border-border dark:bg-gold-400/15">
                                <Icon className="h-4 w-4 text-gold-700 dark:text-gold-400" />
                              </div>
                              <div className="min-w-0 flex-1 space-y-1 pr-8">
                                <CardTitle className="text-base">{card.title}</CardTitle>
                                <CardDescription>{card.description}</CardDescription>
                              </div>
                              <Button
                                type="button"
                                size="icon"
                                variant="ghost"
                                className="absolute right-2 top-2 h-8 w-8"
                                aria-label={starred ? "Remove favorite" : "Add favorite"}
                                onClick={(e) => onToggleFavorite(e, card.href)}
                              >
                                <Star
                                  className={cn(
                                    "h-4 w-4",
                                    starred
                                      ? "fill-gold-400 text-gold-600"
                                      : "text-muted-foreground",
                                  )}
                                />
                              </Button>
                            </CardHeader>
                            <CardContent>
                              <span className="text-xs font-medium text-muted-foreground group-hover:text-foreground">
                                Open report →
                              </span>
                            </CardContent>
                          </Card>
                        </Link>
                      );
                    })}
                  </div>
                </section>
              ),
            )}
          </div>
        )}
      </div>
    </div>
  );
}
