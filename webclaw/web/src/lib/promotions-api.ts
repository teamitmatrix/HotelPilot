import { fetchApi } from "./api";

export type Promotion = {
  id: string;
  hotel_id: string;
  code: string;
  name: string;
  description?: string | null;
  discount_type: "percent" | "fixed";
  discount_value: string;
  start_date?: string | null;
  end_date?: string | null;
  min_nights: number;
  max_uses?: number | null;
  used_count: number;
  is_active: boolean;
  package_id?: string | null;
};

export type HotelPackage = {
  id: string;
  hotel_id: string;
  code: string;
  name: string;
  description?: string | null;
  inclusions: string[];
  rate_plan_id?: string | null;
  nightly_addon: string;
  start_date?: string | null;
  end_date?: string | null;
  is_active: boolean;
};

export async function listPromotions(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  return fetchApi(`/hotel/promotions${qs}`);
}

export async function savePromotion(body: Record<string, unknown>) {
  return fetchApi("/hotel/promotions/codes", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deletePromotion(id: string) {
  return fetchApi(`/hotel/promotions/codes/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export async function savePackage(body: Record<string, unknown>) {
  return fetchApi("/hotel/promotions/packages", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deletePackage(id: string) {
  return fetchApi(`/hotel/promotions/packages/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}
