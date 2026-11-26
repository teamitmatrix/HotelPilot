/** Public booking engine + staff settings client. */

import { fetchApi } from "./api";

const API_BASE = "/api/v1";

async function publicFetch(path: string, init?: RequestInit) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.status === "error") {
    throw new Error(data.message || `Request failed (${res.status})`);
  }
  return data;
}

export async function getPublicHotel(slug: string) {
  return publicFetch(`/public/book/${encodeURIComponent(slug)}`);
}

export async function searchPublicAvailability(
  slug: string,
  params: {
    check_in: string;
    check_out: string;
    adults?: number;
    children?: number;
    promo_code?: string;
  },
) {
  const qs = new URLSearchParams();
  qs.set("check_in", params.check_in);
  qs.set("check_out", params.check_out);
  if (params.adults) qs.set("adults", String(params.adults));
  if (params.children) qs.set("children", String(params.children));
  if (params.promo_code) qs.set("promo_code", params.promo_code);
  return publicFetch(`/public/book/${encodeURIComponent(slug)}/availability?${qs}`);
}

export async function createPublicBooking(slug: string, body: Record<string, unknown>) {
  return publicFetch(`/public/book/${encodeURIComponent(slug)}/reservations`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getBookingEngineSettings(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  return fetchApi(`/hotel/booking-engine${qs}`);
}

export async function saveBookingEngineSettings(body: {
  hotel_id?: string;
  enabled: boolean;
  slug: string;
  headline?: string;
  intro?: string;
}) {
  return fetchApi("/hotel/booking-engine", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}
