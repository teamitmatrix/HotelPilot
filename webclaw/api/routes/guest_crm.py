"""Guest CRM directory."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import guest_crm as crm

router = APIRouter(prefix="/api/v1/hotel/crm", tags=["guest-crm"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/guests")
@require_any_permission("bookings.read", "guests.read", "hotel.manage", "folios.read")
async def directory(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    search: str | None = Query(default=None),
    company: str | None = Query(default=None),
    vip_only: bool = Query(default=False),
    repeat_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
):
    try:
        return crm.list_directory(
            tenant_id,
            search=search,
            company=company,
            vip_only=vip_only,
            repeat_only=repeat_only,
            limit=limit,
        )
    except Exception as exc:
        return _error(exc, 500)


@router.post("/guests/refresh-loyalty")
@require_any_permission("bookings.write", "guests.write", "hotel.manage")
async def refresh_loyalty(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        return crm.refresh_loyalty_flags(tenant_id, guest_id=body.get("guest_id"))
    except Exception as exc:
        return _error(exc, 500)


@router.get("/guests/{guest_id}")
@require_any_permission("bookings.read", "guests.read", "hotel.manage", "folios.read")
async def profile(
    guest_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return crm.get_guest_profile(tenant_id, guest_id)
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/guests/{guest_id}")
@require_any_permission("bookings.write", "guests.write", "hotel.manage")
async def update_profile(
    guest_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return crm.update_guest_profile(tenant_id, guest_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
