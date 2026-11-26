"""Pricing recommendation routes (Pulse-style)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import pricing_recommendations as pr

router = APIRouter(prefix="/api/v1/hotel/pricing-recommendations", tags=["pricing-recommendations"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("")
@require_any_permission("rooms.write", "reports.generate", "hotel.manage")
async def list_recs(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    status: str | None = Query(default="pending"),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    try:
        return pr.list_recommendations(
            tenant_id, status=status or None, from_date=from_date, to_date=to_date,
        )
    except Exception as exc:
        return _error(exc, 500)


@router.post("/generate")
@require_any_permission("rooms.write", "hotel.manage")
async def generate(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        return pr.generate_recommendations(
            tenant_id,
            hotel_id=body.get("hotel_id"),
            horizon_days=int(body.get("horizon_days") or 14),
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{recommendation_id}/apply")
@require_any_permission("rooms.write", "hotel.manage")
async def apply_rec(
    recommendation_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return pr.apply_recommendation(tenant_id, recommendation_id)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{recommendation_id}/dismiss")
@require_any_permission("rooms.write", "hotel.manage")
async def dismiss_rec(
    recommendation_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return pr.dismiss_recommendation(tenant_id, recommendation_id)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
