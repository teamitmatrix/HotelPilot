import { cn } from "@/lib/utils";

function MockFrame({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "w-full min-w-0 overflow-hidden rounded-xl border border-border bg-card shadow-sm",
        className,
      )}
    >
      <div className="flex items-center justify-between border-b border-border/80 bg-forest-800 px-4 py-2.5">
        <p className="text-xs font-medium tracking-wide text-ivory">{title}</p>
        <span className="text-[10px] uppercase tracking-[0.16em] text-gold-400">
          HotelPilot
        </span>
      </div>
      <div className="bg-ivory p-3 sm:p-4">{children}</div>
    </div>
  );
}

const tapeDays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const tapeRows = [
  {
    room: "101",
    type: "Deluxe",
    bars: [{ start: 0, span: 3, label: "Chen", tone: "in" as const }],
  },
  {
    room: "102",
    type: "Deluxe",
    bars: [{ start: 2, span: 3, label: "Patel", tone: "reserved" as const }],
  },
  {
    room: "201",
    type: "Suite",
    bars: [{ start: 1, span: 4, label: "Okoye", tone: "in" as const }],
  },
  {
    room: "202",
    type: "Twin",
    bars: [{ start: 4, span: 2, label: "Berg", tone: "reserved" as const }],
  },
];

export function ReservationsMock() {
  return (
    <MockFrame title="Front desk · 14-day board">
      <div className="mb-3 flex flex-wrap gap-2 text-[11px]">
        <span className="rounded-md bg-forest-800 px-2 py-1 text-ivory">In house</span>
        <span className="rounded-md bg-gold-100 px-2 py-1 text-gold-700">Reserved</span>
        <span className="rounded-md border border-border px-2 py-1 text-muted-foreground">
          Arrivals and departures
        </span>
      </div>
      <div className="max-w-full overflow-x-auto">
        <div className="min-w-[28rem]">
          <div className="grid grid-cols-[4.5rem_repeat(7,minmax(0,1fr))] gap-1 text-[10px] text-muted-foreground">
            <div />
            {tapeDays.map((day) => (
              <div key={day} className="px-1 py-1 text-center font-medium">
                {day}
              </div>
            ))}
          </div>
          <div className="space-y-1">
            {tapeRows.map((row) => (
              <div
                key={row.room}
                className="grid grid-cols-[4.5rem_repeat(7,minmax(0,1fr))] items-center gap-1"
              >
                <div className="pr-1">
                  <p className="text-xs font-semibold text-forest-800">{row.room}</p>
                  <p className="text-[10px] text-muted-foreground">{row.type}</p>
                </div>
                <div className="relative col-span-7 grid h-9 grid-cols-7 gap-1">
                  {tapeDays.map((day) => (
                    <div key={day} className="rounded-sm bg-forest-50" />
                  ))}
                  {row.bars.map((bar) => (
                    <div
                      key={bar.label}
                      className={cn(
                        "absolute top-1 bottom-1 flex items-center rounded-sm px-2 text-[10px] font-medium",
                        bar.tone === "in"
                          ? "bg-forest-800 text-ivory"
                          : "bg-gold-400 text-forest-950",
                      )}
                      style={{
                        left: `calc(${(bar.start / 7) * 100}% + 2px)`,
                        width: `calc(${(bar.span / 7) * 100}% - 4px)`,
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
    </MockFrame>
  );
}

const rooms = [
  { number: "101", status: "Occupied", guest: "Chen", className: "border-gold-600/40 bg-gold-100 text-gold-700" },
  { number: "102", status: "Vacant Clean", guest: "Ready", className: "border-forest-700/40 bg-forest-50 text-forest-800" },
  { number: "103", status: "Vacant Dirty", guest: "Housekeeping", className: "border-gold-600 bg-gold-400/25 text-gold-700" },
  { number: "201", status: "Occupied", guest: "Okoye", className: "border-gold-600/40 bg-gold-100 text-gold-700" },
  { number: "202", status: "Vacant Clean", guest: "Ready", className: "border-forest-700/40 bg-forest-50 text-forest-800" },
  { number: "203", status: "Out of Service", guest: "Maintenance", className: "border-red-200 bg-red-50 text-red-700" },
];

export function OperationsMock() {
  return (
    <MockFrame title="Room board · Housekeeping">
      <div className="mb-3 flex flex-wrap gap-1.5 text-[10px]">
        {["All rooms", "Vacant Clean", "Vacant Dirty", "Occupied", "Out of Service"].map(
          (label, index) => (
            <span
              key={label}
              className={cn(
                "rounded-md px-2 py-1",
                index === 0
                  ? "bg-forest-800 text-ivory"
                  : "border border-border bg-background text-muted-foreground",
              )}
            >
              {label}
            </span>
          ),
        )}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {rooms.map((room) => (
          <div
            key={room.number}
            className={cn("rounded-lg border px-3 py-2", room.className)}
          >
            <p className="text-sm font-semibold">{room.number}</p>
            <p className="text-[11px]">{room.status}</p>
            <p className="mt-1 text-[10px] opacity-80">{room.guest}</p>
          </div>
        ))}
      </div>
    </MockFrame>
  );
}

const metrics = [
  { label: "Occupancy", hint: "Rooms sold against rooms available" },
  { label: "ADR", hint: "Average daily rate" },
  { label: "RevPAR", hint: "Revenue per available room" },
  { label: "Room revenue", hint: "Collected room charges" },
];

export function AnalyticsMock() {
  return (
    <MockFrame title="Analytics · Performance">
      <div className="grid grid-cols-2 gap-2">
        {metrics.map((metric) => (
          <div
            key={metric.label}
            className="rounded-lg border border-border bg-card px-3 py-3"
          >
            <p className="text-[11px] text-muted-foreground">{metric.label}</p>
            <p className="mt-1 text-lg font-semibold tracking-tight text-forest-800">
              —
            </p>
            <p className="mt-1 text-[10px] leading-snug text-muted-foreground">
              {metric.hint}
            </p>
          </div>
        ))}
      </div>
      <div className="mt-3 rounded-lg border border-border bg-background px-3 py-3">
        <p className="text-[11px] font-medium text-forest-800">Reports available</p>
        <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
          Occupancy, ADR, RevPAR, reservations, and revenue, with Excel and PDF
          export on the hotel report pages.
        </p>
      </div>
    </MockFrame>
  );
}
