"""Custom / ad-hoc saved report builder routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from auth.deps import get_current_user, require_hotel_tenant
from rbac import require_any_permission
from services import saved_reports as sr

router = APIRouter(prefix="/api/v1/hotel/report-builder", tags=["report-builder"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


@router.get("/datasets")
@require_any_permission("reports.generate", "hotel.manage")
async def datasets(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    return sr.list_datasets()


@router.get("/saved")
@require_any_permission("reports.generate", "hotel.manage")
async def list_saved(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return sr.list_saved(tenant_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/saved")
@require_any_permission("reports.generate", "hotel.manage")
async def save(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        ctx = get_current_user(request)
        uid = getattr(ctx, "user_id", None) or (ctx.get("user_id") if isinstance(ctx, dict) else None)
        return sr.save_report(tenant_id, await request.json(), user_id=uid)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/saved/{report_id}")
@require_any_permission("reports.generate", "hotel.manage")
async def delete_saved(
    report_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return sr.delete_report(tenant_id, report_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/run")
@require_any_permission("reports.generate", "hotel.manage")
async def run(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        body = await request.json()
        return sr.run_report(
            tenant_id,
            dataset=str(body.get("dataset") or ""),
            columns=body.get("columns"),
            from_date=body.get("from_date"),
            to_date=body.get("to_date"),
            status=body.get("status"),
            limit=int(body.get("limit") or 200),
            report_id=body.get("report_id"),
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/run/{report_id}")
@require_any_permission("reports.generate", "hotel.manage")
async def run_saved(
    report_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    try:
        return sr.run_report(
            tenant_id,
            dataset="",
            report_id=report_id,
            from_date=from_date,
            to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/schedules")
@require_any_permission("reports.generate", "hotel.manage")
async def schedules(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return sr.list_schedules(tenant_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/schedules")
@require_any_permission("reports.generate", "hotel.manage")
async def save_schedule(request: Request, tenant_id: str = Depends(require_hotel_tenant)):
    try:
        return sr.upsert_schedule(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/schedules/{schedule_id}")
@require_any_permission("reports.generate", "hotel.manage")
async def delete_schedule(
    schedule_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        return sr.delete_schedule(tenant_id, schedule_id)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/schedules/{schedule_id}/run-now")
@require_any_permission("reports.generate", "hotel.manage")
async def run_schedule_now(
    schedule_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    try:
        schedules = sr.list_schedules(tenant_id).get("schedules") or []
        match = next((s for s in schedules if str(s.get("id")) == schedule_id), None)
        if not match:
            raise ValueError("Schedule not found")
        # Enrich with hotel context for the job runner
        snap = next((s for s in sr.due_schedules_snapshot() if str(s.get("id")) == schedule_id), None)
        payload = {**(snap or {}), **match, "tenant_id": tenant_id}
        from jobs.saved_report_schedule import run_schedule_once
        return await run_schedule_once(payload, force=True)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)
