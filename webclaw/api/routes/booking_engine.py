"""Public direct booking engine + staff settings."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import booking_engine as be

public_router = APIRouter(prefix="/api/v1/public/book", tags=["booking-engine-public"])
staff_router = APIRouter(prefix="/api/v1/hotel/booking-engine", tags=["booking-engine"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


class BookBody(BaseModel):
    check_in: str
    check_out: str
    room_type_id: str
    first_name: str
    last_name: str
    email: str | None = None
    phone: str | None = None
    adults: int = 1
    children: int = 0
    promo_code: str | None = None
    package_id: str | None = None
    company_name: str | None = None
    notes: str | None = None


class SettingsBody(BaseModel):
    hotel_id: str | None = None
    enabled: bool = True
    slug: str = ""
    headline: str = ""
    intro: str = ""


@public_router.get("/{slug}")
async def public_hotel(slug: str):
    try:
        return {"status": "ok", **be.get_public_hotel(slug)}
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@public_router.get("/{slug}/availability")
async def public_availability(
    slug: str,
    check_in: str = Query(...),
    check_out: str = Query(...),
    adults: int = Query(default=1, ge=1, le=20),
    children: int = Query(default=0, ge=0, le=20),
    promo_code: str | None = Query(default=None),
):
    try:
        data = be.search_availability(
            slug,
            check_in=check_in,
            check_out=check_out,
            adults=adults,
            children=children,
            promo_code=promo_code,
        )
        return {"status": "ok", **data}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@public_router.post("/{slug}/reservations")
async def public_book(slug: str, request: Request):
    try:
        body = BookBody(**(await request.json()))
    except Exception as exc:
        return _error(exc, 400)
    try:
        result = be.create_booking(slug, body.model_dump())
        return {"status": "ok", **result}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@staff_router.get("")
@require_any_permission("hotel.manage", "rooms.write", "reports.generate")
async def get_settings(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {"status": "ok", **be.get_staff_settings(tenant_id, hotel_id=hotel_id)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@staff_router.put("")
@require_any_permission("hotel.manage", "rooms.write")
async def put_settings(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = SettingsBody(**(await request.json()))
    except Exception as exc:
        return _error(exc, 400)
    try:
        data = be.save_staff_settings(tenant_id, body.model_dump())
        return {"status": "ok", **data}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
