"use client";

import { Button } from "@/components/ui/button";
import { PRESET_SHORTCUTS, saveDatePreset } from "@/lib/report-prefs";

export function ReportDatePresets({
  href,
  userId,
  tenantId,
  onApply,
}: {
  href: string;
  userId?: string | null;
  tenantId?: string | null;
  onApply: (from: string, to: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {PRESET_SHORTCUTS.map((p) => (
        <Button
          key={p.id}
          type="button"
          size="sm"
          variant="outline"
          className="h-8 text-xs"
          onClick={() => {
            const { from, to } = p.range();
            onApply(from, to);
            if (userId && tenantId) {
              saveDatePreset(userId, tenantId, href, from, to);
            }
          }}
        >
          {p.label}
        </Button>
      ))}
    </div>
  );
}
