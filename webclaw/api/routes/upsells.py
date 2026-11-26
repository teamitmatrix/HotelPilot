"""Staff + guest upsell offer management."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from auth.deps import require_hotel_tenant
from rbac import require_any_permission, require_permission
from services import upsells as us

router = APIRouter(prefix="/api/v1/hotel/upsells", tags=["upsells"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


class UpsellOfferBody(BaseModel):
    hotel_id: str
    kind: str
    title: str
    amount: str | float = "0"
    description: str | None = None
    currency: str | None = None
    enabled: bool = True
    sort_order: int = 0
    id: str | None = None


@router.get("")
@require_any_permission("hotel.manage", "rooms.write", "reports.generate")
async def list_upsell_offers(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        offers = us.list_offers(tenant_id, hotel_id)
        return {"status": "ok", "offers": offers}
    except Exception as exc:
        return _error(exc, 500)


@router.put("")
@require_permission("hotel.manage")
async def put_upsell_offer(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        payload = UpsellOfferBody(**(body or {}))
        result = us.upsert_offer(
            tenant_id,
            hotel_id=payload.hotel_id,
            kind=payload.kind,
            title=payload.title,
            amount=payload.amount,
            description=payload.description,
            currency=payload.currency,
            enabled=payload.enabled,
            sort_order=payload.sort_order,
            offer_id=payload.id,
        )
        return {"status": "ok", "offer": result}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/{offer_id}")
@require_permission("hotel.manage")
async def delete_upsell_offer(
    offer_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return {"status": "ok", **us.delete_offer(tenant_id, offer_id)}
    except Exception as exc:
        return _error(exc, 500)
