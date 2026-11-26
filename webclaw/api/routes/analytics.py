"""Executive hospitality analytics — performance KPIs and exports."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response

from auth.deps import get_current_user, require_hotel_tenant
from rbac import require_any_permission
from services import analytics as ax
from tenant import TenantContext

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


def _error(exc: Exception, status: int = 400):
    return JSONResponse({"status": "error", "message": str(exc)}, status_code=status)


def _property_ids(ctx: TenantContext, tenant_id: str) -> list[str]:
    ids: list[str] = []
    if ctx.scope_all_properties and ctx.assigned_properties:
        ids.extend(str(p) for p in ctx.assigned_properties if p)
    elif ctx.group_id:
        ids.extend(ax.list_group_property_ids(ctx.group_id, fallback=[tenant_id]))
    if tenant_id not in ids:
        ids.insert(0, tenant_id)
    # de-dupe preserve order
    seen: set[str] = set()
    out: list[str] = []
    for pid in ids:
        if pid not in seen:
            seen.add(pid)
            out.append(pid)
    return out


def _payload(
    tenant_id: str,
    ctx: TenantContext,
    from_date: str | None,
    to_date: str | None,
) -> dict:
    return ax.performance(
        tenant_id,
        from_date=from_date,
        to_date=to_date,
        property_ids=_property_ids(ctx, tenant_id),
    )


@router.get("/performance")
@require_any_permission("reports.generate", "hotel.manage")
async def performance(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    ctx = get_current_user(request)
    try:
        return _payload(tenant_id, ctx, from_date, to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/performance/export.csv")
@require_any_permission("reports.generate", "hotel.manage")
async def export_csv(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    ctx = get_current_user(request)
    try:
        payload = _payload(tenant_id, ctx, from_date, to_date)
        data = ax.export_csv(payload)
    except Exception as exc:
        return _error(exc, 500)
    filename = f"hotel-analytics-{payload['period']['from_date']}.csv"
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/expected-occupancy")
@require_any_permission("reports.generate", "hotel.manage")
async def expected_occupancy(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    days: int = Query(default=14, ge=1, le=90),
    from_date: str | None = Query(default=None),
):
    try:
        return ax.expected_occupancy(tenant_id, days=days, from_date=from_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/channel-production")
@require_any_permission("reports.generate", "hotel.manage")
async def channel_production(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.channel_production(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/channel-commission")
@require_any_permission("reports.generate", "hotel.manage")
async def channel_commission(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.commission_estimate(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/pickup-pace")
@require_any_permission("reports.generate", "hotel.manage")
async def pickup_pace(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    as_of: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=90),
):
    from services import p1_reports as p1
    try:
        return p1.pickup_pace(tenant_id, as_of=as_of, days=days)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/forecast")
@require_any_permission("reports.generate", "hotel.manage")
async def forecast(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    days: int = Query(default=30, ge=1, le=90),
    from_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.forward_forecast(tenant_id, days=days, from_date=from_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/cancellations-by-source")
@require_any_permission("reports.generate", "hotel.manage")
async def cancellations_by_source(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.cancellations_by_source(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/los-mix")
@require_any_permission("reports.generate", "hotel.manage")
async def los_mix(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.los_mix(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/lead-time")
@require_any_permission("reports.generate", "hotel.manage")
async def lead_time(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.lead_time(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/rate-plan-mix")
@require_any_permission("reports.generate", "hotel.manage")
async def rate_plan_mix(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.rate_plan_mix(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/hk-by-floor")
@require_any_permission("reports.generate", "hotel.manage", "rooms.write")
async def hk_by_floor(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    from services import p1_reports as p1
    try:
        return p1.hk_status_by_floor(tenant_id)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/hk-turnaround")
@require_any_permission("reports.generate", "hotel.manage", "rooms.write")
async def hk_turnaround(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.hk_turnaround(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/ooo-log")
@require_any_permission("reports.generate", "hotel.manage", "rooms.write")
async def ooo_log(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.ooo_maintenance_log(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/folio-detail")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def folio_detail(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    folio_id: str | None = Query(default=None),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.folio_detail(
            tenant_id, folio_id=folio_id, from_date=from_date, to_date=to_date, status=status,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/ar-aging")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def ar_aging(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    as_of: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.ar_aging(tenant_id, as_of=as_of)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/payment-mix")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def payment_mix(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.payment_method_mix(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/deposits")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def deposits(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.deposit_report(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/refund-adjustment-log")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def refund_adjustment_log(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.refund_adjustment_log(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/night-audit-exceptions")
@require_any_permission("reports.generate", "hotel.manage", "finance.night_audit")
async def night_audit_exceptions_report(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.night_audit_exceptions_report(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/rate-override-log")
@require_any_permission("reports.generate", "hotel.manage", "folios.read")
async def rate_override_log(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.rate_override_log(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/user-activity")
@require_any_permission("reports.generate", "hotel.manage")
async def user_activity(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p1_reports as p1
    try:
        return p1.user_activity_void_log(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/company-agent-production")
@require_any_permission("reports.generate", "hotel.manage")
async def company_agent_production(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.company_travel_agent_production(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/nationality-segment")
@require_any_permission("reports.generate", "hotel.manage")
async def nationality_segment(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.nationality_market_segment(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/repeat-guests")
@require_any_permission("reports.generate", "hotel.manage")
async def repeat_guests(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.repeat_guest_report(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/package-promotion-performance")
@require_any_permission("reports.generate", "hotel.manage")
async def package_promotion_performance(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.package_promotion_performance(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/direct-vs-ota")
@require_any_permission("reports.generate", "hotel.manage")
async def direct_vs_ota(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.direct_vs_ota_profitability(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/ancillary-upsell")
@require_any_permission("reports.generate", "hotel.manage")
async def ancillary_upsell(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.ancillary_upsell_revenue(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/multi-property-consolidation")
@require_any_permission("reports.generate", "hotel.manage")
async def multi_property_consolidation(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    ctx = get_current_user(request)
    try:
        return p2.multi_property_consolidation(
            tenant_id,
            from_date=from_date,
            to_date=to_date,
            property_ids=_property_ids(ctx, tenant_id),
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/budget-vs-actual")
@require_any_permission("reports.generate", "hotel.manage")
async def budget_vs_actual_report(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    fiscal_year_id: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.budget_vs_actual(tenant_id, fiscal_year_id=fiscal_year_id)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/lost-found")
@require_any_permission("reports.generate", "hotel.manage", "rooms.read")
async def lost_found(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.lost_found_report(
            tenant_id, from_date=from_date, to_date=to_date, status=status,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/lost-found")
@require_any_permission("hotel.manage", "rooms.write", "rooms.update_status", "bookings.write")
async def create_lost_found(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    from services import p2_reports as p2
    try:
        body = await request.json()
        return p2.create_lost_found_item(tenant_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.patch("/lost-found/{item_id}")
@require_any_permission("hotel.manage", "rooms.write", "rooms.update_status", "bookings.write")
async def patch_lost_found(
    item_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    from services import p2_reports as p2
    try:
        body = await request.json()
        return p2.update_lost_found_item(tenant_id, item_id, body)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/room-moves-vip")
@require_any_permission("reports.generate", "hotel.manage")
async def room_moves_vip(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p2_reports as p2
    try:
        return p2.room_moves_and_vip(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/competitor-shopping")
@require_any_permission("reports.generate", "hotel.manage")
async def competitor_shopping(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import competitor_rates as cr
    try:
        return cr.shopping_report(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/department-pnl")
@require_any_permission("reports.generate", "ledger.read", "hotel.manage")
async def department_pnl(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.department_pnl(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/reputation-trends")
@require_any_permission("reports.generate", "hotel.manage")
async def reputation_trends(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.reputation_score_trends(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/staff-productivity")
@require_any_permission("reports.generate", "rooms.update_status", "hotel.manage")
async def staff_productivity(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.staff_productivity_labor_vs_occupancy(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/energy-cpor")
@require_any_permission("reports.generate", "hotel.manage")
async def energy_cpor(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.energy_cost_per_occupied_room(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/energy-readings")
@require_any_permission("reports.generate", "hotel.manage")
async def energy_readings(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.list_energy_readings(tenant_id, from_date=from_date, to_date=to_date)
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.post("/energy-readings")
@require_any_permission("hotel.manage", "reports.generate")
async def save_energy_reading(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    from services import p3_reports as p3
    try:
        return p3.upsert_energy_reading(tenant_id, await request.json())
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.delete("/energy-readings/{reading_id}")
@require_any_permission("hotel.manage", "reports.generate")
async def delete_energy_reading(
    reading_id: str,
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
):
    from services import p3_reports as p3
    try:
        return p3.delete_energy_reading(tenant_id, reading_id)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/long-stay-performance")
@require_any_permission("reports.generate", "hotel.manage")
async def long_stay_performance(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    from services import p3_reports as p3
    try:
        return p3.long_stay_performance(
            tenant_id, from_date=from_date, to_date=to_date,
        )
    except ValueError as exc:
        return _error(exc, 400)
    except Exception as exc:
        return _error(exc, 500)


@router.get("/performance/export.pdf")
@require_any_permission("reports.generate", "hotel.manage")
async def export_pdf(
    request: Request,
    tenant_id: str = Depends(require_hotel_tenant),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
):
    ctx = get_current_user(request)
    try:
        payload = _payload(tenant_id, ctx, from_date, to_date)
        data = ax.export_pdf(payload)
    except Exception as exc:
        return _error(exc, 500)
    filename = f"hotel-analytics-{payload['period']['from_date']}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
