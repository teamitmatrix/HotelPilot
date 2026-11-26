import { fetchApi } from "./api";

// Pricing recommendations
export async function listPricingRecommendations(params?: {
  status?: string;
  from_date?: string;
  to_date?: string;
}) {
  const qs = new URLSearchParams();
  if (params?.status) qs.set("status", params.status);
  if (params?.from_date) qs.set("from_date", params.from_date);
  if (params?.to_date) qs.set("to_date", params.to_date);
  const q = qs.toString();
  return fetchApi(`/hotel/pricing-recommendations${q ? `?${q}` : ""}`);
}

export async function generatePricingRecommendations(horizonDays = 14) {
  return fetchApi(`/hotel/pricing-recommendations/generate`, {
    method: "POST",
    body: JSON.stringify({ horizon_days: horizonDays }),
  });
}

export async function applyPricingRecommendation(id: string) {
  return fetchApi(`/hotel/pricing-recommendations/${encodeURIComponent(id)}/apply`, {
    method: "POST",
    body: "{}",
  });
}

export async function dismissPricingRecommendation(id: string) {
  return fetchApi(`/hotel/pricing-recommendations/${encodeURIComponent(id)}/dismiss`, {
    method: "POST",
    body: "{}",
  });
}

// Competitors
export async function listCompetitors() {
  return fetchApi(`/hotel/competitors`);
}

export async function saveCompetitor(body: Record<string, unknown>) {
  return fetchApi(`/hotel/competitors`, { method: "POST", body: JSON.stringify(body) });
}

export async function addCompetitorObservation(body: Record<string, unknown>) {
  return fetchApi(`/hotel/competitors/observations`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getCompetitorShopping(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/competitor-shopping${q ? `?${q}` : ""}`);
}

// Venues
export async function listVenues(kind?: string) {
  const qs = kind ? `?kind=${encodeURIComponent(kind)}` : "";
  return fetchApi(`/hotel/venues${qs}`);
}

export async function saveVenue(body: Record<string, unknown>) {
  return fetchApi(`/hotel/venues`, { method: "POST", body: JSON.stringify(body) });
}

export async function saveVenueOffering(body: Record<string, unknown>) {
  return fetchApi(`/hotel/venues/offerings`, { method: "POST", body: JSON.stringify(body) });
}

export async function listVenueBookings(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/hotel/venues/bookings${q ? `?${q}` : ""}`);
}

export async function createVenueBooking(body: Record<string, unknown>) {
  return fetchApi(`/hotel/venues/bookings`, { method: "POST", body: JSON.stringify(body) });
}

export async function patchVenueBooking(id: string, status: string) {
  return fetchApi(`/hotel/venues/bookings/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

// Report builder
export async function listReportDatasets() {
  return fetchApi(`/hotel/report-builder/datasets`);
}

export async function listSavedReports() {
  return fetchApi(`/hotel/report-builder/saved`);
}

export async function saveCustomReport(body: Record<string, unknown>) {
  return fetchApi(`/hotel/report-builder/saved`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deleteSavedReport(id: string) {
  return fetchApi(`/hotel/report-builder/saved/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function runCustomReport(body: Record<string, unknown>) {
  return fetchApi(`/hotel/report-builder/run`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

// Reputation
export async function listReputationConnections() {
  return fetchApi(`/hotel/reputation/connections`);
}

export async function saveReputationConnection(body: Record<string, unknown>) {
  return fetchApi(`/hotel/reputation/connections`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listReviews(params?: {
  from_date?: string;
  to_date?: string;
  provider?: string;
  status?: string;
}) {
  const qs = new URLSearchParams();
  if (params?.from_date) qs.set("from_date", params.from_date);
  if (params?.to_date) qs.set("to_date", params.to_date);
  if (params?.provider) qs.set("provider", params.provider);
  if (params?.status) qs.set("status", params.status);
  const q = qs.toString();
  return fetchApi(`/hotel/reputation/reviews${q ? `?${q}` : ""}`);
}

export async function saveReview(body: Record<string, unknown>) {
  return fetchApi(`/hotel/reputation/reviews`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function respondToReview(id: string, responseBody: string) {
  return fetchApi(`/hotel/reputation/reviews/${encodeURIComponent(id)}/respond`, {
    method: "POST",
    body: JSON.stringify({ response_body: responseBody }),
  });
}

export async function syncReviews() {
  return fetchApi(`/hotel/reputation/sync`, { method: "POST", body: "{}" });
}

// P3 analytics reports
export async function getDepartmentPnl(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/department-pnl${q ? `?${q}` : ""}`);
}

export async function getReputationTrends(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/reputation-trends${q ? `?${q}` : ""}`);
}

export async function getStaffProductivity(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/staff-productivity${q ? `?${q}` : ""}`);
}

export async function getEnergyCpor(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/energy-cpor${q ? `?${q}` : ""}`);
}

export async function listEnergyReadings(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/energy-readings${q ? `?${q}` : ""}`);
}

export async function saveEnergyReading(body: Record<string, unknown>) {
  return fetchApi(`/analytics/energy-readings`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deleteEnergyReading(id: string) {
  return fetchApi(`/analytics/energy-readings/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function getLongStayPerformance(fromDate?: string, toDate?: string) {
  const qs = new URLSearchParams();
  if (fromDate) qs.set("from_date", fromDate);
  if (toDate) qs.set("to_date", toDate);
  const q = qs.toString();
  return fetchApi(`/analytics/long-stay-performance${q ? `?${q}` : ""}`);
}

// Report schedules
export async function listReportSchedules() {
  return fetchApi(`/hotel/report-builder/schedules`);
}

export async function saveReportSchedule(body: Record<string, unknown>) {
  return fetchApi(`/hotel/report-builder/schedules`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deleteReportSchedule(id: string) {
  return fetchApi(`/hotel/report-builder/schedules/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function runReportScheduleNow(id: string) {
  return fetchApi(`/hotel/report-builder/schedules/${encodeURIComponent(id)}/run-now`, {
    method: "POST",
    body: "{}",
  });
}

// Guest documents / FX
export async function listFxRates() {
  return fetchApi(`/hotel/fx-rates`);
}

export async function saveFxRate(body: Record<string, unknown>) {
  return fetchApi(`/hotel/fx-rates`, { method: "POST", body: JSON.stringify(body) });
}

export async function listDocumentTemplates() {
  return fetchApi(`/hotel/guest-documents/templates`);
}

export async function saveDocumentTemplate(body: Record<string, unknown>) {
  return fetchApi(`/hotel/guest-documents/templates`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function renderGuestDocument(body: Record<string, unknown>) {
  return fetchApi(`/hotel/guest-documents/render`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

// CMMS
export async function listMaintenanceAssets() {
  return fetchApi(`/hotel/maintenance/assets`);
}

export async function saveMaintenanceAsset(body: Record<string, unknown>) {
  return fetchApi(`/hotel/maintenance/assets`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listPmSchedules() {
  return fetchApi(`/hotel/maintenance/pm`);
}

export async function savePmSchedule(body: Record<string, unknown>) {
  return fetchApi(`/hotel/maintenance/pm`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function generatePmWorkOrders(hotelId?: string) {
  return fetchApi(`/hotel/maintenance/pm/generate`, {
    method: "POST",
    body: JSON.stringify(hotelId ? { hotel_id: hotelId } : {}),
  });
}

export async function listWorkOrderNotes(id: string) {
  return fetchApi(`/hotel/work-orders/${encodeURIComponent(id)}/notes`);
}

export async function addWorkOrderNote(id: string, body: string) {
  return fetchApi(`/hotel/work-orders/${encodeURIComponent(id)}/notes`, {
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export async function listWorkOrderParts(id: string) {
  return fetchApi(`/hotel/work-orders/${encodeURIComponent(id)}/parts`);
}

export async function addWorkOrderPart(id: string, body: Record<string, unknown>) {
  return fetchApi(`/hotel/work-orders/${encodeURIComponent(id)}/parts`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}
