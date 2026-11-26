import { fetchApi } from "./api";

export type WorkOrder = {
  id: string;
  hotel_id: string;
  room_id?: string | null;
  room_number?: string | null;
  floor?: string | null;
  title: string;
  description?: string;
  category: string;
  priority: string;
  status: string;
  assignee_id?: string | null;
  set_room_ooo?: boolean;
  due_date?: string | null;
  completed_at?: string | null;
  created_at?: string;
};

export async function listWorkOrders(opts?: {
  hotelId?: string;
  status?: string;
  roomId?: string;
}) {
  const qs = new URLSearchParams();
  if (opts?.hotelId) qs.set("hotel_id", opts.hotelId);
  if (opts?.status) qs.set("status", opts.status);
  if (opts?.roomId) qs.set("room_id", opts.roomId);
  const q = qs.toString();
  const data = await fetchApi(`/hotel/work-orders${q ? `?${q}` : ""}`);
  return (data.work_orders as WorkOrder[]) || [];
}

export async function createWorkOrder(body: {
  hotel_id: string;
  title: string;
  description?: string;
  category?: string;
  priority?: string;
  room_id?: string | null;
  set_room_ooo?: boolean;
  due_date?: string | null;
}) {
  return fetchApi("/hotel/work-orders", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function updateWorkOrder(
  id: string,
  body: {
    status?: string;
    assignee_id?: string | null;
    clear_assignee?: boolean;
    priority?: string;
    restore_room?: boolean;
  },
) {
  return fetchApi(`/hotel/work-orders/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
