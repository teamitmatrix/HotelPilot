import { fetchApi } from "./api";

export async function listCrmGuests(params?: {
  search?: string;
  company?: string;
  vip_only?: boolean;
  repeat_only?: boolean;
  limit?: number;
}) {
  const qs = new URLSearchParams();
  if (params?.search) qs.set("search", params.search);
  if (params?.company) qs.set("company", params.company);
  if (params?.vip_only) qs.set("vip_only", "true");
  if (params?.repeat_only) qs.set("repeat_only", "true");
  if (params?.limit) qs.set("limit", String(params.limit));
  const q = qs.toString();
  return fetchApi(`/hotel/crm/guests${q ? `?${q}` : ""}`);
}

export async function refreshCrmLoyalty(guestId?: string) {
  return fetchApi(`/hotel/crm/guests/refresh-loyalty`, {
    method: "POST",
    body: JSON.stringify(guestId ? { guest_id: guestId } : {}),
  });
}

export async function getCrmGuest(id: string) {
  return fetchApi(`/hotel/crm/guests/${encodeURIComponent(id)}`);
}

export async function updateCrmGuest(id: string, body: Record<string, unknown>) {
  return fetchApi(`/hotel/crm/guests/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
