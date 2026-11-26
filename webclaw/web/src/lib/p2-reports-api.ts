import { fetchApi } from "./api";

export async function getCompanyAgentProduction(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/company-agent-production${q ? `?${q}` : ""}`);
}

export async function getNationalitySegment(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/nationality-segment${q ? `?${q}` : ""}`);
}

export async function getRepeatGuests(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/repeat-guests${q ? `?${q}` : ""}`);
}

export async function getPackagePromotionPerformance(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/package-promotion-performance${q ? `?${q}` : ""}`);
}

export async function getDirectVsOta(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/direct-vs-ota${q ? `?${q}` : ""}`);
}

export async function getAncillaryUpsell(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/ancillary-upsell${q ? `?${q}` : ""}`);
}

export async function getMultiPropertyConsolidation(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/multi-property-consolidation${q ? `?${q}` : ""}`);
}

export async function getBudgetVsActual(fiscalYearId?: string) {
  const qs = new URLSearchParams();
  if (fiscalYearId) qs.set("fiscal_year_id", fiscalYearId);
  const q = qs.toString();
  return fetchApi(`/analytics/budget-vs-actual${q ? `?${q}` : ""}`);
}

export async function getLostFound(fromDate?: string, toDate?: string, status?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  if (status) qs.set("status", status);
  const q = qs.toString();
  return fetchApi(`/analytics/lost-found${q ? `?${q}` : ""}`);
}

export async function createLostFound(body: Record<string, unknown>) {
  return fetchApi(`/analytics/lost-found`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function patchLostFound(id: string, body: Record<string, unknown>) {
  return fetchApi(`/analytics/lost-found/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function getRoomMovesVip(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/room-moves-vip${q ? `?${q}` : ""}`);
}
