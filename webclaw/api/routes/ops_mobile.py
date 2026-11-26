"""Mobile ops snapshot for owner / duty manager / HK."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from auth.deps import get_current_user, require_hotel_tenant
from rbac import require_any_permission
from services import ops_snapshot as ops

router = APIRouter(prefix="/api/v1/hotel/ops", tags=["mobile-ops"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/snapshot")
@require_any_permission(
    "bookings.read", "rooms.update_status", "rooms.read",
    "folios.read", "hotel.manage", "reports.generate",
)
async def snapshot(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        ctx = get_current_user(request)
        uid = getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None)
        return ops.ops_snapshot(tenant_id, user_id=uid)
    except Exception as exc:
        return _error(exc, 500)
