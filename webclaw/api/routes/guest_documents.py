"""Guest document templates + FX rates."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import fx_rates as fx
from services import guest_documents as gd

router = APIRouter(prefix="/api/v1/hotel", tags=["guest-documents"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/fx-rates")
@require_any_permission("folios.read", "hotel.manage", "reports.generate")
async def list_fx(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return fx.list_rates(tenant_id, hotel_id=hotel_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/fx-rates")
@require_any_permission("hotel.manage", "folios.write")
async def save_fx(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return fx.upsert_rate(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/guest-documents/templates")
@require_any_permission("folios.read", "hotel.manage", "bookings.read")
async def templates(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return gd.list_templates(tenant_id, hotel_id=hotel_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/guest-documents/templates")
@require_any_permission("hotel.manage", "folios.write")
async def save_template(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return gd.upsert_template(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/guest-documents/render")
@require_any_permission("folios.read", "hotel.manage", "bookings.read")
async def render(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        return gd.render_document(
            tenant_id,
            doc_kind=str(body.get("doc_kind") or "folio"),
            reservation_id=body.get("reservation_id"),
            folio_id=body.get("folio_id"),
            locale=str(body.get("locale") or "en"),
            display_currency=body.get("display_currency"),
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
