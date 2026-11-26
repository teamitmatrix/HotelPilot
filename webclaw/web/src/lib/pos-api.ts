import { fetchApi } from "./api";

export async function listOutlets(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  return fetchApi(`/hotel/pos/outlets${qs}`);
}

export async function saveOutlet(body: Record<string, unknown>) {
  return fetchApi(`/hotel/pos/outlets`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function lookupPosFolio(params: {
  room_number?: string;
  folio_id?: string;
}) {
  const qs = new URLSearchParams();
  if (params.room_number) qs.set("room_number", params.room_number);
  if (params.folio_id) qs.set("folio_id", params.folio_id);
  return fetchApi(`/hotel/pos/lookup?${qs.toString()}`);
}

export async function postPosCharge(body: Record<string, unknown>) {
  return fetchApi(`/hotel/pos/post`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}
