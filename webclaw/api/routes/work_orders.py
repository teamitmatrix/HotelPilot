"""Hotel maintenance / OOO work orders."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from auth.deps import get_current_user, require_hotel_tenant
from rbac import require_any_permission, require_permission
from services import work_orders as wo

router = APIRouter(prefix="/api/v1/hotel/work-orders", tags=["work-orders"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


class CreateWorkOrderBody(BaseModel):
    hotel_id: str
    title: str
    description: str | None = None
    category: str = "maintenance"
    priority: str = "normal"
    room_id: str | None = None
    assignee_id: str | None = None
    set_room_ooo: bool = False
    due_date: str | None = None
    asset_id: str | None = None
    vendor_name: str | None = None
    estimated_cost: str | None = None


class UpdateWorkOrderBody(BaseModel):
    status: str | None = None
    assignee_id: str | None = None
    clear_assignee: bool = False
    priority: str | None = None
    title: str | None = None
    description: str | None = None
    restore_room: bool = False
    vendor_name: str | None = None
    estimated_cost: str | None = None
    actual_cost: str | None = None
    labor_hours: str | None = None
    asset_id: str | None = None


@router.get("")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def list_orders(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    hotel_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    room_id: str | None = Query(default=None),
):
    try:
        items = wo.list_work_orders(
            tenant_id, hotel_id=hotel_id, status=status, room_id=room_id,
        )
        return {"status": "ok", "work_orders": items}
    except Exception as exc:
        return _error(exc, 500)


@router.post("")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def create_order(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = CreateWorkOrderBody(**(await request.json()))
    except Exception as exc:
        return _error(exc, 400)
    ctx = get_current_user(request)
    try:
        item = wo.create_work_order(
            tenant_id,
            hotel_id=body.hotel_id,
            title=body.title,
            description=body.description,
            category=body.category,
            priority=body.priority,
            room_id=body.room_id,
            assignee_id=body.assignee_id,
            set_room_ooo=body.set_room_ooo,
            due_date=body.due_date,
            created_by=getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None),
            asset_id=body.asset_id,
            vendor_name=body.vendor_name,
            estimated_cost=body.estimated_cost,
        )
        return {"status": "ok", "work_order": item}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/{work_order_id}")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def patch_order(
    work_order_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = UpdateWorkOrderBody(**(await request.json()))
    except Exception as exc:
        return _error(exc, 400)
    ctx = get_current_user(request)
    actor = getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None)
    try:
        item = wo.update_work_order(
            tenant_id,
            work_order_id,
            status=body.status,
            assignee_id=body.assignee_id,
            clear_assignee=body.clear_assignee,
            priority=body.priority,
            title=body.title,
            description=body.description,
            restore_room=body.restore_room,
            actor_user_id=actor,
            vendor_name=body.vendor_name,
            estimated_cost=body.estimated_cost,
            actual_cost=body.actual_cost,
            labor_hours=body.labor_hours,
            asset_id=body.asset_id,
        )
        return {"status": "ok", "work_order": item}
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/{work_order_id}/notes")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def notes(work_order_id: str, request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return wo.list_notes(tenant_id, work_order_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{work_order_id}/notes")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def post_note(work_order_id: str, request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        ctx = get_current_user(request)
        actor = getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None)
        return wo.add_note(tenant_id, work_order_id, str(body.get("body") or ""), created_by=actor)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/{work_order_id}/parts")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def parts(work_order_id: str, request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return wo.list_parts(tenant_id, work_order_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/{work_order_id}/parts")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def post_part(work_order_id: str, request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return wo.add_part(tenant_id, work_order_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


maint_router = APIRouter(prefix="/api/v1/hotel/maintenance", tags=["maintenance-cmms"])


@maint_router.get("/assets")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def assets(request: Request, tenant_id: str = Depends(require_hotel_tenant), hotel_id: str | None = Query(default=None)):
    try:
        return wo.list_assets(tenant_id, hotel_id=hotel_id)
    except Exception as exc:
        return _error(exc, 500)


@maint_router.post("/assets")
@require_any_permission("rooms.write", "hotel.manage")
async def save_asset(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return wo.upsert_asset(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@maint_router.get("/pm")
@require_any_permission("rooms.write", "rooms.update_status", "hotel.manage")
async def pm_list(request: Request, tenant_id: str = Depends(require_hotel_tenant), hotel_id: str | None = Query(default=None)):
    try:
        return wo.list_pm(tenant_id, hotel_id=hotel_id)
    except Exception as exc:
        return _error(exc, 500)


@maint_router.post("/pm")
@require_any_permission("rooms.write", "hotel.manage")
async def save_pm(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return wo.upsert_pm(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@maint_router.post("/pm/generate")
@require_any_permission("rooms.write", "hotel.manage")
async def generate_pm(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        return wo.generate_due_pm_work_orders(tenant_id, hotel_id=body.get("hotel_id"))
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
