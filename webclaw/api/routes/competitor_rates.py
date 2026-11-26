"""Competitor / rate shopping routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import competitor_rates as cr

router = APIRouter(prefix="/api/v1/hotel/competitors", tags=["competitors"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("")
@require_any_permission("rooms.write", "reports.generate", "hotel.manage")
async def list_competitors(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {"status": "ok", "competitors": cr.list_competitors(tenant_id, hotel_id)}
    except Exception as exc:
        return _error(exc, 500)


@router.post("")
@require_any_permission("rooms.write", "hotel.manage")
async def save_competitor(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return cr.upsert_competitor(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/observations")
@require_any_permission("rooms.write", "hotel.manage")
async def add_observation(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return cr.add_observation(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
