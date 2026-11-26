"""Master / city ledger folios and company accounts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import master_folios as mf

router = APIRouter(prefix="/api/v1/hotel/master-folios", tags=["master-folios"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/accounts")
@require_any_permission("folios.read", "folios.write", "hotel.manage")
async def accounts(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {"status": "ok", "accounts": mf.list_accounts(tenant_id, hotel_id=hotel_id)}
    except Exception as exc:
        return _error(exc, 500)


@router.post("/accounts")
@require_any_permission("folios.write", "hotel.manage")
async def upsert_account(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        return {"status": "ok", "account": mf.save_account(tenant_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("")
@require_any_permission("folios.read", "folios.write", "hotel.manage")
async def list_folios(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {
            "status": "ok",
            "folios": mf.list_master_folios(tenant_id, hotel_id=hotel_id),
        }
    except Exception as exc:
        return _error(exc, 500)


@router.post("")
@require_any_permission("folios.write", "hotel.manage")
async def create_folio(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        return {"status": "ok", "folio": mf.create_master_folio(tenant_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/{folio_id}")
@require_any_permission("folios.read", "folios.write", "hotel.manage")
async def get_folio(
    folio_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return {"status": "ok", "folio": mf.get_master_folio(tenant_id, folio_id)}
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{master_id}/link")
@require_any_permission("folios.write", "hotel.manage")
async def link_folio(
    master_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        folio_id = str(body.get("folio_id") or "")
        return {
            "status": "ok",
            "folio": mf.link_folio_to_master(tenant_id, folio_id, master_id),
        }
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{master_id}/transfer-charge")
@require_any_permission("folios.write", "hotel.manage")
async def transfer_charge(
    master_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        charge_id = str(body.get("charge_id") or "")
        return mf.transfer_charge_to_master(
            tenant_id, charge_id=charge_id, master_folio_id=master_id,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
