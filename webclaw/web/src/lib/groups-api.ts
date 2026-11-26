import { fetchApi } from "./api";

export async function listGroups(hotelId?: string, status?: string) {
  const qs = new URLSearchParams();
  if (hotelId) qs.set("hotel_id", hotelId);
  if (status) qs.set("status", status);
  const q = qs.toString();
  return fetchApi(`/hotel/groups${q ? `?${q}` : ""}`);
}

export async function getGroup(id: string) {
  return fetchApi(`/hotel/groups/${encodeURIComponent(id)}`);
}

export async function createGroup(body: Record<string, unknown>) {
  return fetchApi("/hotel/groups", { method: "POST", body: JSON.stringify(body) });
}

export async function updateGroup(id: string, body: Record<string, unknown>) {
  return fetchApi(`/hotel/groups/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function addRooming(blockId: string, body: Record<string, unknown>) {
  return fetchApi(`/hotel/groups/${encodeURIComponent(blockId)}/rooming`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateRooming(roomingId: string, body: Record<string, unknown>) {
  return fetchApi(`/hotel/groups/rooming/${encodeURIComponent(roomingId)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

export async function deleteRooming(roomingId: string) {
  return fetchApi(`/hotel/groups/rooming/${encodeURIComponent(roomingId)}`, {
    method: "DELETE",
  });
}
