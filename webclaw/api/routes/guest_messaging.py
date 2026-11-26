"""Guest messaging inbox routes + Twilio inbound webhook."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from auth.deps import get_current_user, require_hotel_tenant
from rbac import require_any_permission
from services import guest_messaging as gm

router = APIRouter(prefix="/api/v1/hotel/inbox", tags=["guest-messaging"])
webhook_router = APIRouter(prefix="/api/v1/webhooks", tags=["messaging-webhooks"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/threads")
@require_any_permission("bookings.read", "guests.read", "hotel.manage", "folios.read")
async def threads(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    status: str | None = Query(default=None),
    channel: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    try:
        return gm.list_threads(tenant_id, status=status, channel=channel, limit=limit)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/threads")
@require_any_permission("bookings.write", "guests.write", "hotel.manage")
async def create_thread(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        return gm.create_thread(tenant_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/threads/{thread_id}")
@require_any_permission("bookings.read", "guests.read", "hotel.manage", "folios.read")
async def thread_detail(
    thread_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return gm.get_thread(tenant_id, thread_id)
    except ValueError as exc:
        return _error(exc, 404)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/threads/{thread_id}/reply")
@require_any_permission("bookings.write", "guests.write", "hotel.manage")
async def reply(
    thread_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        ctx = get_current_user(request)
        uid = getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None)
        result = gm.reply_thread(
            tenant_id,
            thread_id,
            str(body.get("body") or ""),
            staff_user_id=uid,
            send=bool(body.get("send", True)),
        )
        hint = result.pop("send_hint", None)
        delivery = await gm.deliver_outbound_hint(hint)
        if delivery is not None:
            result["delivery"] = delivery
        return result
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/threads/{thread_id}")
@require_any_permission("bookings.write", "guests.write", "hotel.manage")
async def patch_thread(
    thread_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        body = await request.json()
        status = body.get("status")
        if not status:
            raise ValueError("status is required")
        return gm.update_thread_status(tenant_id, thread_id, str(status))
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@webhook_router.post("/twilio/whatsapp")
async def twilio_whatsapp_inbound(
    request: Request,
    From: str = Form(default=""),
    Body: str = Form(default=""),
    MessageSid: str = Form(default=""),
    tenant_id: str | None = Query(default=None),
):
    """Twilio WhatsApp inbound webhook. Pass ?tenant_id= for multi-tenant routing."""
    tid = tenant_id or request.query_params.get("tenant_id")
    if not tid:
        # Accept silently so Twilio does not retry forever when misconfigured
        return PlainTextResponse("", status_code=200)
    try:
        gm.ingest_inbound(
            tenant_id=tid,
            channel="whatsapp",
            from_address=From,
            body=Body,
            provider_message_id=MessageSid or None,
        )
    except Exception:
        pass
    return PlainTextResponse("", status_code=200)
