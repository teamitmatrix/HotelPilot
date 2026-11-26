"""Reputation / review management routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import reputation as rep

router = APIRouter(prefix="/api/v1/hotel/reputation", tags=["reputation"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/connections")
@require_any_permission("bookings.read", "hotel.manage", "reports.generate")
async def connections(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return rep.list_connections(tenant_id, hotel_id=hotel_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/connections")
@require_any_permission("hotel.manage", "bookings.write")
async def save_connection(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return rep.save_connection(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/reviews")
@require_any_permission("bookings.read", "hotel.manage", "reports.generate")
async def reviews(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
    provider: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    try:
        return rep.list_reviews(
            tenant_id,
            hotel_id=hotel_id,
            from_date=from_date,
            to_date=to_date,
            provider=provider,
            status=status,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/reviews")
@require_any_permission("hotel.manage", "bookings.write")
async def create_review(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return rep.upsert_review(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/reviews/{review_id}/respond")
@require_any_permission("hotel.manage", "bookings.write")
async def respond(
    review_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return rep.respond_to_review(tenant_id, review_id, str(body.get("response_body") or ""))
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/sync")
@require_any_permission("hotel.manage", "bookings.write")
async def sync(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        return rep.sync_reviews_stub(tenant_id, hotel_id=body.get("hotel_id"))
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
