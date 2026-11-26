/** Client-side report favorites + saved date presets (per user / tenant). */

export type ReportDatePreset = { from: string; to: string };

export type ReportPrefs = {
  favorites: string[];
  presets: Record<string, ReportDatePreset>;
};

function storageKey(userId: string, tenantId: string) {
  return `hotel-report-prefs:${userId}:${tenantId}`;
}

export function loadReportPrefs(userId?: string | null, tenantId?: string | null): ReportPrefs {
  if (typeof window === "undefined" || !userId || !tenantId) {
    return { favorites: [], presets: {} };
  }
  try {
    const raw = localStorage.getItem(storageKey(userId, tenantId));
    if (!raw) return { favorites: [], presets: {} };
    const parsed = JSON.parse(raw);
    return {
      favorites: Array.isArray(parsed.favorites) ? parsed.favorites.map(String) : [],
      presets:
        parsed.presets && typeof parsed.presets === "object" ? parsed.presets : {},
    };
  } catch {
    return { favorites: [], presets: {} };
  }
}

export function saveReportPrefs(
  userId: string,
  tenantId: string,
  prefs: ReportPrefs,
) {
  if (typeof window === "undefined") return;
  localStorage.setItem(storageKey(userId, tenantId), JSON.stringify(prefs));
}

export function toggleFavorite(
  userId: string,
  tenantId: string,
  href: string,
): ReportPrefs {
  const prefs = loadReportPrefs(userId, tenantId);
  const set = new Set(prefs.favorites);
  if (set.has(href)) set.delete(href);
  else set.add(href);
  const next = { ...prefs, favorites: Array.from(set) };
  saveReportPrefs(userId, tenantId, next);
  return next;
}

export function saveDatePreset(
  userId: string,
  tenantId: string,
  href: string,
  from: string,
  to: string,
): ReportPrefs {
  const prefs = loadReportPrefs(userId, tenantId);
  const next = {
    ...prefs,
    presets: { ...prefs.presets, [href]: { from, to } },
  };
  saveReportPrefs(userId, tenantId, next);
  return next;
}

export const PRESET_SHORTCUTS = [
  {
    id: "today",
    label: "Today",
    range: () => {
      const t = new Date().toISOString().slice(0, 10);
      return { from: t, to: t };
    },
  },
  {
    id: "mtd",
    label: "MTD",
    range: () => {
      const d = new Date();
      const from = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
      return { from, to: d.toISOString().slice(0, 10) };
    },
  },
  {
    id: "last7",
    label: "Last 7d",
    range: () => {
      const to = new Date();
      const from = new Date();
      from.setDate(from.getDate() - 6);
      return {
        from: from.toISOString().slice(0, 10),
        to: to.toISOString().slice(0, 10),
      };
    },
  },
  {
    id: "last30",
    label: "Last 30d",
    range: () => {
      const to = new Date();
      const from = new Date();
      from.setDate(from.getDate() - 29);
      return {
        from: from.toISOString().slice(0, 10),
        to: to.toISOString().slice(0, 10),
      };
    },
  },
] as const;
