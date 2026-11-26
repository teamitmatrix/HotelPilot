"""Spa / activity / venue routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import venues as vn

router = APIRouter(prefix="/api/v1/hotel/venues", tags=["venues"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("")
@require_any_permission("folios.read", "bookings.read", "hotel.manage")
async def list_venues(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
    kind: str | None = Query(default=None),
):
    try:
        return vn.list_venues(tenant_id, hotel_id=hotel_id, kind=kind)
    except Exception as exc:
        return _error(exc, 500)


@router.post("")
@require_any_permission("folios.write", "hotel.manage")
async def save_venue(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return vn.upsert_venue(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/offerings")
@require_any_permission("folios.write", "hotel.manage")
async def save_offering(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return vn.upsert_offering(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/bookings")
@require_any_permission("folios.read", "bookings.read", "hotel.manage")
async def bookings(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    try:
        return vn.list_bookings(
            tenant_id, hotel_id=hotel_id, from_date=from_date, to_date=to_date,
        )
    except Exception as exc:
        return _error(exc, 500)


@router.post("/bookings")
@require_any_permission("folios.write", "bookings.write", "hotel.manage")
async def create_booking(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return vn.create_booking(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/bookings/{booking_id}")
@require_any_permission("folios.write", "bookings.write", "hotel.manage")
async def patch_booking(
    booking_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return vn.update_booking_status(tenant_id, booking_id, str(body.get("status") or ""))
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
