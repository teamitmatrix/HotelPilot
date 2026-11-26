"""Group blocks, allotments, rooming lists."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import require_hotel_tenant
from rbac import require_any_permission
from services import group_blocks as gb

router = APIRouter(prefix="/api/v1/hotel/groups", tags=["group-blocks"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("")
@require_any_permission("bookings.read", "bookings.write", "hotel.manage")
async def list_groups(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    try:
        return {"status": "ok", "groups": gb.list_blocks(tenant_id, hotel_id=hotel_id, status=status)}
    except Exception as exc:
        return _error(exc, 500)


@router.post("")
@require_any_permission("bookings.write", "hotel.manage")
async def create_group(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        return {"status": "ok", "group": gb.create_block(tenant_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/{block_id}")
@require_any_permission("bookings.read", "bookings.write", "hotel.manage")
async def get_group(
    block_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return {"status": "ok", "group": gb.get_block(tenant_id, block_id)}
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/{block_id}")
@require_any_permission("bookings.write", "hotel.manage")
async def patch_group(
    block_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return {"status": "ok", "group": gb.update_block(tenant_id, block_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{block_id}/rooming")
@require_any_permission("bookings.write", "hotel.manage")
async def add_rooming(
    block_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return {"status": "ok", "group": gb.add_rooming(tenant_id, block_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/rooming/{rooming_id}")
@require_any_permission("bookings.write", "hotel.manage")
async def patch_rooming(
    rooming_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return {"status": "ok", "group": gb.update_rooming(tenant_id, rooming_id, body)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/rooming/{rooming_id}")
@require_any_permission("bookings.write", "hotel.manage")
async def remove_rooming(
    rooming_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return {"status": "ok", "group": gb.delete_rooming(tenant_id, rooming_id)}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
