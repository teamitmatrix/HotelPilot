import { fetchApi } from "./api";

export async function listAccounts(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  return fetchApi(`/hotel/master-folios/accounts${qs}`);
}

export async function saveAccount(body: Record<string, unknown>) {
  return fetchApi("/hotel/master-folios/accounts", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listMasterFolios(hotelId?: string) {
  const qs = hotelId ? `?hotel_id=${encodeURIComponent(hotelId)}` : "";
  return fetchApi(`/hotel/master-folios${qs}`);
}

export async function createMasterFolio(body: Record<string, unknown>) {
  return fetchApi("/hotel/master-folios", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getMasterFolio(id: string) {
  return fetchApi(`/hotel/master-folios/${encodeURIComponent(id)}`);
}

export async function linkFolioToMaster(masterId: string, folioId: string) {
  return fetchApi(`/hotel/master-folios/${encodeURIComponent(masterId)}/link`, {
    method: "POST",
    body: JSON.stringify({ folio_id: folioId }),
  });
}

export async function transferChargeToMaster(masterId: string, chargeId: string) {
  return fetchApi(`/hotel/master-folios/${encodeURIComponent(masterId)}/transfer-charge`, {
    method: "POST",
    body: JSON.stringify({ charge_id: chargeId }),
  });
}
