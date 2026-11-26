"use client";

import type { HotelPermissions } from "@/lib/rbac";

export function HotelOpsHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  /** Kept for call-site compatibility; navigation lives in the sidebar. */
  perms?: HotelPermissions;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle ? <p className="text-sm text-muted-foreground mt-1">{subtitle}</p> : null}
      </div>
      {actions}
    </div>
  );
}
