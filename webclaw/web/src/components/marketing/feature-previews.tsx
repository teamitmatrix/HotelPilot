import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

function PreviewShell({
  title,
  children,
  className,
}: {
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex h-[13.75rem] flex-col overflow-hidden rounded-lg border border-forest-900/10 bg-ivory",
        className,
      )}
      aria-hidden="true"
    >
      <div className="flex items-center justify-between gap-2 border-b border-forest-900/10 bg-forest-800 px-3 py-1.5">
        <p className="truncate text-[10px] font-medium tracking-wide text-ivory">
          {title}
        </p>
        <span className="shrink-0 text-[9px] uppercase tracking-[0.14em] text-gold-400">
          HotelPilot
        </span>
      </div>
      <div className="min-h-0 flex-1 p-2.5">{children}</div>
    </div>
  );
}

const tapeDays = ["Mon", "Tue", "Wed", "Thu"];

const tapeRows = [
  { room: "101", start: 0, span: 2, label: "Chen", tone: "in" as const },
  { room: "102", start: 1, span: 2, label: "Patel", tone: "reserved" as const },
  { room: "201", start: 0, span: 3, label: "Okoye", tone: "in" as const },
];

export function ReservationFeaturePreview() {
  return (
    <PreviewShell title="Front desk · Reservation board">
      <div className="mb-2 flex flex-wrap gap-1 text-[9px]">
        <span className="rounded bg-forest-800 px-1.5 py-0.5 text-ivory">In house</span>
        <span className="rounded bg-gold-100 px-1.5 py-0.5 text-gold-700">Reserved</span>
        <span className="rounded border border-border px-1.5 py-0.5 text-muted-foreground">
          Check-in / out
        </span>
      </div>
      <div className="grid grid-cols-[2.4rem_repeat(4,minmax(0,1fr))] gap-1 text-[9px] text-muted-foreground">
        <div />
        {tapeDays.map((day) => (
          <div key={day} className="text-center font-medium">
            {day}
          </div>
        ))}
      </div>
      <div className="mt-1 space-y-1">
        {tapeRows.map((row) => (
          <div
            key={row.room}
            className="grid grid-cols-[2.4rem_repeat(4,minmax(0,1fr))] items-center gap-1"
          >
            <p className="text-[10px] font-semibold text-forest-800">{row.room}</p>
            <div className="relative col-span-4 grid h-6 grid-cols-4 gap-1">
              {tapeDays.map((day) => (
                <div key={day} className="rounded-sm bg-forest-50" />
              ))}
              <div
                className={cn(
                  "absolute top-0.5 bottom-0.5 flex items-center truncate rounded-sm px-1.5 text-[9px] font-medium",
                  row.tone === "in"
                    ? "bg-forest-800 text-ivory"
                    : "bg-gold-400 text-forest-950",
                )}
                style={{
                  left: `calc(${(row.start / 4) * 100}% + 2px)`,
                  width: `calc(${(row.span / 4) * 100}% - 4px)`,
                }}
              >
                {row.label}
              </div>
            </div>
          </div>
        ))}
      </div>
    </PreviewShell>
  );
}

const channels = [
  { name: "Booking.com", status: "Supported", tone: "bg-forest-50 text-forest-800" },
  { name: "Agoda", status: "Supported", tone: "bg-forest-50 text-forest-800" },
  { name: "Airbnb", status: "Supported", tone: "bg-gold-100 text-gold-700" },
  { name: "Expedia", status: "Supported", tone: "bg-gold-100 text-gold-700" },
];

export function ChannelFeaturePreview() {
  return (
    <PreviewShell title="Channel manager · Rates and availability">
      <div className="mb-2 flex items-center justify-between gap-2">
        <p className="text-[10px] text-muted-foreground">Supported booking channels</p>
        <span className="rounded bg-forest-800 px-1.5 py-0.5 text-[9px] font-medium text-ivory">
          Push rates
        </span>
      </div>
      <div className="space-y-1.5">
        {channels.map((channel) => (
          <div
            key={channel.name}
            className="flex items-center justify-between rounded-md border border-border/80 bg-background px-2 py-1.5"
          >
            <span className="text-[11px] font-medium text-forest-800">{channel.name}</span>
            <span className={cn("rounded px-1.5 py-0.5 text-[9px] font-medium", channel.tone)}>
              {channel.status}
            </span>
          </div>
        ))}
      </div>
    </PreviewShell>
  );
}

const housekeepingRooms = [
  { room: "103", status: "Vacant Dirty", action: "In progress", tone: "bg-gold-400/20 text-gold-700" },
  { room: "102", status: "Clean & Inspected", action: "Ready", tone: "bg-forest-50 text-forest-800" },
  { room: "203", status: "Out of Service", action: "Maintenance", tone: "bg-red-50 text-red-700" },
];

export function HousekeepingFeaturePreview() {
  return (
    <PreviewShell title="Housekeeping · Room progress">
      <div className="mb-2 flex flex-wrap gap-1 text-[9px]">
        {["Dirty", "In progress", "Clean", "Maintenance"].map((label, index) => (
          <span
            key={label}
            className={cn(
              "rounded px-1.5 py-0.5",
              index === 0
                ? "bg-forest-800 text-ivory"
                : "border border-border bg-background text-muted-foreground",
            )}
          >
            {label}
          </span>
        ))}
      </div>
      <div className="space-y-1.5">
        {housekeepingRooms.map((room) => (
          <div
            key={room.room}
            className="flex items-center justify-between gap-2 rounded-md border border-border/80 bg-background px-2 py-1.5"
          >
            <div>
              <p className="text-[11px] font-semibold text-forest-800">Room {room.room}</p>
              <p className="text-[9px] text-muted-foreground">{room.status}</p>
            </div>
            <span className={cn("rounded px-1.5 py-0.5 text-[9px] font-medium", room.tone)}>
              {room.action}
            </span>
          </div>
        ))}
      </div>
    </PreviewShell>
  );
}

const guests = [
  { name: "Chen", stays: "Repeat", detail: "4 stays" },
  { name: "Patel", stays: "VIP", detail: "2 stays" },
  { name: "Okoye", stays: "Guest", detail: "1 stay" },
];

export function GuestFeaturePreview() {
  return (
    <PreviewShell title="Guest CRM · Directory">
      <div className="grid h-full grid-cols-[1.05fr_0.95fr] gap-2">
        <div className="space-y-1">
          {guests.map((guest, index) => (
            <div
              key={guest.name}
              className={cn(
                "rounded-md border px-2 py-1.5",
                index === 0
                  ? "border-gold-400/50 bg-gold-100/70"
                  : "border-border/80 bg-background",
              )}
            >
              <p className="text-[11px] font-medium text-forest-800">{guest.name}</p>
              <p className="text-[9px] text-muted-foreground">
                {guest.stays} · {guest.detail}
              </p>
            </div>
          ))}
        </div>
        <div className="rounded-md border border-border/80 bg-background p-2">
          <p className="text-[11px] font-semibold text-forest-800">Chen</p>
          <p className="mt-1 text-[9px] text-muted-foreground">Preferences</p>
          <p className="text-[10px] text-forest-800">High floor · Quiet room</p>
          <p className="mt-2 text-[9px] text-muted-foreground">Stay history</p>
          <p className="text-[10px] text-forest-800">Deluxe · In house</p>
          <p className="mt-2 text-[9px] text-muted-foreground">Profile</p>
          <p className="text-[10px] text-forest-800">Repeat guest</p>
        </div>
      </div>
    </PreviewShell>
  );
}

const analytics = [
  { label: "Occupancy", hint: "Rooms sold" },
  { label: "ADR", hint: "Average daily rate" },
  { label: "RevPAR", hint: "Revenue per room" },
  { label: "Revenue", hint: "Room charges" },
];

export function AnalyticsFeaturePreview() {
  return (
    <PreviewShell title="Analytics · Performance">
      <div className="grid grid-cols-2 gap-1.5">
        {analytics.map((metric) => (
          <div
            key={metric.label}
            className="rounded-md border border-border/80 bg-card px-2 py-2"
          >
            <p className="text-[9px] text-muted-foreground">{metric.label}</p>
            <p className="mt-0.5 text-sm font-semibold tracking-tight text-forest-800">—</p>
            <p className="text-[9px] text-muted-foreground">{metric.hint}</p>
          </div>
        ))}
      </div>
    </PreviewShell>
  );
}

const properties = [
  { name: "Harbour House", status: "Active" },
  { name: "Garden Court", status: "Active" },
  { name: "City Annex", status: "Active" },
];

export function MultiPropertyFeaturePreview() {
  return (
    <PreviewShell title="Portfolio · Multi-property">
      <div className="mb-2 flex items-center justify-between text-[9px] text-muted-foreground">
        <span>All properties</span>
        <span>Occ · ADR · RevPAR</span>
      </div>
      <div className="space-y-1.5">
        {properties.map((property) => (
          <div
            key={property.name}
            className="grid grid-cols-[1fr_auto] items-center gap-2 rounded-md border border-border/80 bg-background px-2 py-1.5"
          >
            <div>
              <p className="text-[11px] font-medium text-forest-800">{property.name}</p>
              <p className="text-[9px] text-muted-foreground">{property.status}</p>
            </div>
            <p className="text-[10px] tabular-nums text-forest-800">— · — · —</p>
          </div>
        ))}
      </div>
    </PreviewShell>
  );
}
