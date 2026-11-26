import { fetchApi } from "./api";

export type UpsellOffer = {
  id: string;
  hotel_id: string;
  kind: "room_upgrade" | "late_checkout" | string;
  title: string;
  description?: string;
  amount: string;
  currency?: string | null;
  enabled: boolean;
  sort_order?: number;
};

export async function listUpsellOffers(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  const data = await fetchApi(`/hotel/upsells${qs}`);
  return (data.offers as UpsellOffer[]) || [];
}

export async function saveUpsellOffer(body: Partial<UpsellOffer> & {
  hotel_id: string;
  kind: string;
  title: string;
  amount: string | number;
}) {
  return fetchApi("/hotel/upsells", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export async function deleteUpsellOffer(offerId: string) {
  return fetchApi(`/hotel/upsells/${encodeURIComponent(offerId)}`, {
    method: "DELETE",
  });
}
