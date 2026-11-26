import { fetchApi } from "./api";

export async function getOpsSnapshot() {
  return fetchApi(`/hotel/ops/snapshot`);
}
