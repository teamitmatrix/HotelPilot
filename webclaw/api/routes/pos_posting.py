"""POS / outlet posting routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import pos_posting as pos

router = APIRouter(prefix="/api/v1/hotel/pos", tags=["pos"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/outlets")
@require_any_permission("folios.read", "folios.write", "hotel.manage")
async def outlets(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {"status": "ok", "outlets": pos.list_outlets(tenant_id, hotel_id)}
    except Exception as exc:
        return _error(exc, 500)


@router.post("/outlets")
@require_any_permission("folios.write", "hotel.manage")
async def save_outlet(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return pos.upsert_outlet(tenant_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/lookup")
@require_any_permission("folios.read", "folios.write", "hotel.manage")
async def lookup_room(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    room_number: str | None = Query(default=None),
    folio_id: str | None = Query(default=None),
):
    try:
        return {"status": "ok", "folio": pos.find_in_house_folio(
            tenant_id, room_number=room_number, folio_id=folio_id,
        )}
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/post")
@require_any_permission("folios.write", "hotel.manage")
async def post_charge(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return pos.post_to_folio(tenant_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
