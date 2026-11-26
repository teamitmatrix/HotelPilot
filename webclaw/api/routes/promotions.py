"""Hotel promotions and packages."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import promotions as promo

router = APIRouter(prefix="/api/v1/hotel/promotions", tags=["promotions"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("")
@require_any_permission("rooms.write", "hotel.manage", "reports.generate")
async def list_all(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
):
    try:
        return {
            "status": "ok",
            "promotions": promo.list_promotions(tenant_id, hotel_id=hotel_id),
            "packages": promo.list_packages(tenant_id, hotel_id=hotel_id),
        }
    except Exception as exc:
        return _error(exc, 500)


@router.post("/codes")
@require_any_permission("rooms.write", "hotel.manage")
async def upsert_promo(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        item = promo.save_promotion(tenant_id, body)
        return {"status": "ok", "promotion": item}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/codes/{promo_id}")
@require_any_permission("rooms.write", "hotel.manage")
async def remove_promo(
    promo_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        promo.delete_promotion(tenant_id, promo_id)
        return {"status": "ok"}
    except Exception as exc:
        return _error(exc, 500)


@router.post("/packages")
@require_any_permission("rooms.write", "hotel.manage")
async def upsert_package(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        item = promo.save_package(tenant_id, body)
        return {"status": "ok", "package": item}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/packages/{package_id}")
@require_any_permission("rooms.write", "hotel.manage")
async def remove_package(
    package_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        promo.delete_package(tenant_id, package_id)
        return {"status": "ok"}
    except Exception as exc:
        return _error(exc, 500)
