import { cn } from "@/lib/utils";
import {
  BarChart3,
  BedDouble,
  CalendarDays,
  LayoutDashboard,
  Sparkles,
  UserRound,
} from "lucide-react";

const navItems = [
  { label: "Dashboard", icon: LayoutDashboard, active: false },
  { label: "Front desk", icon: CalendarDays, active: true },
  { label: "Housekeeping", icon: Sparkles, active: false },
  { label: "Guest CRM", icon: UserRound, active: false },
  { label: "Analytics", icon: BarChart3, active: false },
];

const occupancy = [
  { label: "Occupied", value: "2", tone: "bg-gold-100 text-gold-700" },
  { label: "Vacant Clean", value: "2", tone: "bg-forest-50 text-forest-800" },
  { label: "Vacant Dirty", value: "1", tone: "bg-gold-400/25 text-gold-700" },
  { label: "Out of Service", value: "1", tone: "bg-red-50 text-red-700" },
];

const rooms = [
  { number: "101", type: "Deluxe", status: "Occupied", guest: "Chen", className: "border-gold-600/40 bg-gold-100/70" },
  { number: "102", type: "Deluxe", status: "Vacant Clean", guest: "Ready", className: "border-forest-700/40 bg-forest-50" },
  { number: "103", type: "Twin", status: "Vacant Dirty", guest: "Housekeeping", className: "border-gold-600/50 bg-gold-400/15" },
  { number: "201", type: "Suite", status: "Occupied", guest: "Okoye", className: "border-gold-600/40 bg-gold-100/70" },
  { number: "202", type: "Twin", status: "Vacant Clean", guest: "Ready", className: "border-forest-700/40 bg-forest-50" },
  { number: "203", type: "Twin", status: "Out of Service", guest: "Maintenance", className: "border-red-200 bg-red-50" },
];

const tapeDays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const tapeRows = [
  { room: "101", bars: [{ start: 0, span: 3, label: "Chen", tone: "in" as const }] },
  { room: "102", bars: [{ start: 2, span: 3, label: "Patel", tone: "reserved" as const }] },
  { room: "201", bars: [{ start: 1, span: 4, label: "Okoye", tone: "in" as const }] },
  { room: "202", bars: [{ start: 4, span: 2, label: "Berg", tone: "reserved" as const }] },
];

const arrivals = [
  { guest: "Patel", room: "102 · Deluxe", status: "Reserved" },
  { guest: "Berg", room: "202 · Twin", status: "Reserved" },
];

function DashboardScreen() {
  return (
    <div className="flex min-h-[22rem] bg-ivory text-forest-800 sm:min-h-[26rem] lg:min-h-[28rem]">
      <aside className="hidden w-[7.25rem] shrink-0 flex-col border-r border-forest-900/40 bg-forest-900 px-2 py-3 sm:flex">
        <div className="mb-4 px-1.5">
          <p className="text-[10px] font-semibold tracking-[0.14em] text-ivory">
            HOTELPILOT
          </p>
          <p className="mt-0.5 text-[9px] text-gold-400">Hospitality Simplified.</p>
        </div>
        <nav className="space-y-0.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className={cn(
                  "flex items-center gap-1.5 rounded-md px-1.5 py-1.5 text-[10px]",
                  item.active
                    ? "bg-gold-400/15 text-gold-400"
                    : "text-ivory/75",
                )}
              >
                <Icon className="h-3 w-3 shrink-0" />
                <span className="truncate">{item.label}</span>
              </div>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-9 items-center gap-2 border-b border-gold-100 bg-background px-3">
          <span className="text-[11px] font-semibold">Front desk</span>
          <span className="hidden text-[10px] text-muted-foreground sm:inline">
            Room status, walk-ins, and the reservation tape chart
          </span>
        </div>

        <div className="flex-1 space-y-2.5 p-2.5 sm:p-3">
          <div>
            <p className="text-[12px] font-bold tracking-tight sm:text-[13px]">
              Front desk board
            </p>
            <p className="text-[10px] text-muted-foreground">
              Occupancy overview for this property
            </p>
          </div>

          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {occupancy.map((item) => (
              <div
                key={item.label}
                className={cn("rounded-md px-2 py-1.5", item.tone)}
              >
                <p className="text-[9px] font-medium uppercase tracking-wide opacity-80">
                  {item.label}
                </p>
                <p className="text-sm font-semibold tabular-nums">{item.value}</p>
              </div>
            ))}
          </div>

          <div className="grid gap-2 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
            <div className="rounded-lg border border-border bg-card p-2">
              <div className="mb-1.5 flex items-center justify-between">
                <p className="text-[11px] font-semibold">Tape chart</p>
                <p className="text-[9px] text-muted-foreground">14-day board</p>
              </div>
              <div className="overflow-hidden">
                <div className="grid grid-cols-[2.4rem_repeat(7,minmax(0,1fr))] gap-0.5 text-[8px] text-muted-foreground">
                  <div />
                  {tapeDays.map((day) => (
                    <div key={day} className="py-0.5 text-center font-medium">
                      {day}
                    </div>
                  ))}
                </div>
                <div className="space-y-0.5">
                  {tapeRows.map((row) => (
                    <div
                      key={row.room}
                      className="grid grid-cols-[2.4rem_repeat(7,minmax(0,1fr))] items-center gap-0.5"
                    >
                      <p className="text-[9px] font-semibold">{row.room}</p>
                      <div className="relative col-span-7 grid h-6 grid-cols-7 gap-0.5">
                        {tapeDays.map((day) => (
                          <div key={day} className="rounded-[2px] bg-forest-50" />
                        ))}
                        {row.bars.map((bar) => (
                          <div
                            key={bar.label}
                            className={cn(
                              "absolute top-0.5 bottom-0.5 flex items-center rounded-[2px] px-1 text-[8px] font-medium",
                              bar.tone === "in"
                                ? "bg-forest-800 text-ivory"
                                : "bg-gold-400 text-forest-950",
                            )}
                            style={{
                              left: `calc(${(bar.start / 7) * 100}% + 1px)`,
                              width: `calc(${(bar.span / 7) * 100}% - 2px)`,
                            }}
                          >
                            {bar.label}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <div className="rounded-lg border border-border bg-card p-2">
                <p className="mb-1.5 text-[11px] font-semibold">Room board</p>
                <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
                  {rooms.map((room, index) => (
                    <div
                      key={room.number}
                      className={cn(
                        "rounded-md border px-1.5 py-1.5",
                        room.className,
                        index > 3 ? "hidden sm:block" : undefined,
                      )}
                    >
                      <div className="flex items-center gap-1">
                        <BedDouble className="h-2.5 w-2.5 text-muted-foreground" />
                        <p className="text-[10px] font-semibold">{room.number}</p>
                      </div>
                      <p className="text-[8px] text-muted-foreground">{room.type}</p>
                      <p className="mt-0.5 truncate text-[8px]">{room.status}</p>
                      <p className="truncate text-[8px] opacity-80">{room.guest}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-lg border border-border bg-card p-2">
                <p className="mb-1.5 text-[11px] font-semibold">Arrivals</p>
                <div className="space-y-1">
                  {arrivals.map((arrival) => (
                    <div
                      key={arrival.guest}
                      className="flex items-center justify-between gap-2 rounded-md bg-ivory px-1.5 py-1"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-[10px] font-medium">{arrival.guest}</p>
                        <p className="truncate text-[8px] text-muted-foreground">
                          {arrival.room}
                        </p>
                      </div>
                      <span className="rounded bg-gold-100 px-1.5 py-0.5 text-[8px] text-gold-700">
                        {arrival.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function FloatCard({
  className,
  title,
  detail,
}: {
  className?: string;
  title: string;
  detail: string;
}) {
  return (
    <div
      className={cn(
        "hero-float rounded-xl border border-border bg-card/95 px-3 py-2 shadow-lg backdrop-blur-sm",
        className,
      )}
    >
      <p className="text-[11px] font-semibold text-forest-800">{title}</p>
      <p className="text-[10px] text-muted-foreground">{detail}</p>
    </div>
  );
}

export function HeroDashboard() {
  return (
    <div className="hero-visual relative mx-auto w-full max-w-[38rem] lg:max-w-none">
      <div className="pointer-events-none absolute -inset-6 hidden rounded-[2rem] bg-[radial-gradient(circle_at_50%_40%,rgba(201,162,84,0.16),transparent_62%)] lg:block" />

      <div className="relative">
        <div className="hero-laptop overflow-hidden rounded-[1.15rem] border border-forest-900 bg-[#1a1d1b] p-[0.45rem] shadow-[0_28px_60px_-28px_rgba(22,38,28,0.55)] sm:rounded-[1.35rem] sm:p-2">
          <div className="mb-1.5 flex items-center justify-center">
            <span className="h-1.5 w-1.5 rounded-full bg-forest-700" />
          </div>
          <div className="overflow-hidden rounded-[0.7rem] border border-forest-950/40 bg-ivory sm:rounded-[0.85rem]">
            <DashboardScreen />
          </div>
        </div>
        <div className="mx-auto h-2.5 w-[72%] rounded-b-xl bg-[#2a2e2b] sm:h-3" />
        <div className="mx-auto h-1.5 w-[28%] rounded-b-md bg-[#3a3f3b]" />
      </div>

      <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3 lg:hidden">
        <FloatCard title="Arrivals" detail="Patel · Room 102 · Reserved" />
        <FloatCard title="Housekeeping" detail="Room 103 · Vacant Dirty" />
        <FloatCard title="Analytics" detail="Occupancy, ADR, and RevPAR" />
      </div>

      <FloatCard
        className="absolute -left-3 top-16 hidden lg:block xl:-left-8"
        title="Arrivals"
        detail="Patel · Room 102 · Reserved"
      />
      <FloatCard
        className="absolute -right-2 top-28 hidden lg:block xl:-right-6"
        title="Housekeeping"
        detail="Room 103 · Vacant Dirty"
      />
      <FloatCard
        className="absolute -bottom-2 left-8 hidden lg:block"
        title="Analytics"
        detail="Occupancy, ADR, and RevPAR"
      />
    </div>
  );
}
