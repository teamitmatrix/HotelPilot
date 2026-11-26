import { fetchApi } from "./api";

export async function getChannelProduction(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/channel-production${q ? `?${q}` : ""}`);
}

export async function getChannelCommission(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/channel-commission${q ? `?${q}` : ""}`);
}

export async function getPickupPace(asOf?: string, days = 30) {
  const qs = new URLSearchParams();
  qs.set("days", String(days));
  if (asOf) qs.set("as_of", asOf);
  return fetchApi(`/analytics/pickup-pace?${qs}`);
}

export async function getForecast(days = 30, fromDate?: string) {
  const qs = new URLSearchParams();
  qs.set("days", String(days));
  if (fromDate) qs.set("from_date", fromDate);
  return fetchApi(`/analytics/forecast?${qs}`);
}

export async function getCancellationsBySource(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/cancellations-by-source${q ? `?${q}` : ""}`);
}

export async function getLosMix(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/los-mix${q ? `?${q}` : ""}`);
}

export async function getLeadTime(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/lead-time${q ? `?${q}` : ""}`);
}

export async function getRatePlanMix(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/rate-plan-mix${q ? `?${q}` : ""}`);
}

export async function getHkByFloor() {
  return fetchApi(`/analytics/hk-by-floor`);
}

export async function getHkTurnaround(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/hk-turnaround${q ? `?${q}` : ""}`);
}

export async function getOooLog(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/ooo-log${q ? `?${q}` : ""}`);
}

export async function getFolioDetail(opts?: {
  folioId?: string;
  fromDate?: string;
  toDate?: string;
  status?: string;
}) {
  const qs = new URLSearchParams();
  if (opts?.folioId) qs.set("folio_id", opts.folioId);
  if (opts?.fromDate) qs.set("from_date", opts.fromDate);
  if (opts?.toDate) qs.set("to_date", opts.toDate);
  if (opts?.status) qs.set("status", opts.status);
  const q = qs.toString();
  return fetchApi(`/analytics/folio-detail${q ? `?${q}` : ""}`);
}

export async function getArAging(asOf?: string) {
  const qs = new URLSearchParams();
  if (asOf) qs.set("as_of", asOf);
  const q = qs.toString();
  return fetchApi(`/analytics/ar-aging${q ? `?${q}` : ""}`);
}

export async function getPaymentMix(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/payment-mix${q ? `?${q}` : ""}`);
}

export async function getDeposits(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/deposits${q ? `?${q}` : ""}`);
}

export async function getRefundAdjustmentLog(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/refund-adjustment-log${q ? `?${q}` : ""}`);
}

export async function getNightAuditExceptionsReport(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/night-audit-exceptions${q ? `?${q}` : ""}`);
}

export async function getRateOverrideLog(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/rate-override-log${q ? `?${q}` : ""}`);
}

export async function getUserActivityLog(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/user-activity${q ? `?${q}` : ""}`);
}
