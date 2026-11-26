import { fetchApi } from "./api";

export async function listInboxThreads(params?: {
  status?: string;
  channel?: string;
  limit?: number;
}) {
  const qs = new URLSearchParams();
  if (params?.status) qs.set("status", params.status);
  if (params?.channel) qs.set("channel", params.channel);
  if (params?.limit) qs.set("limit", String(params.limit));
  const q = qs.toString();
  return fetchApi(`/hotel/inbox/threads${q ? `?${q}` : ""}`);
}

export async function getInboxThread(id: string) {
  return fetchApi(`/hotel/inbox/threads/${encodeURIComponent(id)}`);
}

export async function createInboxThread(body: Record<string, unknown>) {
  return fetchApi(`/hotel/inbox/threads`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function replyInboxThread(
  id: string,
  body: string,
  send = true,
) {
  return fetchApi(`/hotel/inbox/threads/${encodeURIComponent(id)}/reply`, {
    method: "POST",
    body: JSON.stringify({ body, send }),
  });
}

export async function patchInboxThread(id: string, status: string) {
  return fetchApi(`/hotel/inbox/threads/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}
