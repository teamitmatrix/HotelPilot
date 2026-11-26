"""P1 hospitality reports — channel production, commission, pickup, forecast, cancels."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from services import analytics as ax


def _dec(val) -> Decimal:
    try:
        return Decimal(str(val or "0"))
    except Exception:
        return Decimal("0")


def _money(val) -> str:
    return str(_dec(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _pct(val) -> str:
    return str(_dec(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _nights(check_in, check_out) -> int:
    try:
        cin = date.fromisoformat(str(check_in)[:10])
        cout = date.fromisoformat(str(check_out)[:10])
        return max(1, (cout - cin).days)
    except Exception:
        return 1


def _resolve_range(from_date: str | None, to_date: str | None) -> tuple[date, date]:
    today = date.today()
    start = date.fromisoformat(from_date) if from_date else today.replace(day=1)
    end = date.fromisoformat(to_date) if to_date else today
    if end < start:
        raise ValueError("to_date must be on or after from_date")
    return start, end


def channel_production(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Bookings, room-nights, revenue, ADR by OTA vs direct for overlapping stays."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        channel_map = ax._channel_reservation_ids(conn, tenant_id)
        rows = conn.execute(
            """SELECT id, status, check_in, check_out, rate, notes, created_at
               FROM hospitalityclaw_reservation
               WHERE tenant_id = ?
                 AND status NOT IN ('cancelled')
                 AND check_in < ? AND check_out > ?""",
            (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
        ).fetchall()

        buckets: dict[str, dict[str, Any]] = {}
        for row in rows:
            rid = str(ax._g(row, "id"))
            ota = channel_map.get(rid)
            bucket, label = ax._classify_source(ax._g(row, "notes"), ota)
            key = f"{bucket}:{label}"
            slot = buckets.setdefault(
                key,
                {
                    "bucket": bucket,
                    "label": label,
                    "ota": ota if bucket == "ota" else None,
                    "bookings": 0,
                    "room_nights": 0,
                    "revenue": Decimal("0"),
                },
            )
            nights = _nights(ax._g(row, "check_in"), ax._g(row, "check_out"))
            # Overlap nights within window
            try:
                cin = date.fromisoformat(str(ax._g(row, "check_in"))[:10])
                cout = date.fromisoformat(str(ax._g(row, "check_out"))[:10])
                overlap_start = max(cin, start)
                overlap_end = min(cout, end + timedelta(days=1))
                nights = max(0, (overlap_end - overlap_start).days) or nights
            except Exception:
                pass
            slot["bookings"] += 1
            slot["room_nights"] += nights
            slot["revenue"] += _dec(ax._g(row, "rate")) * Decimal(nights)

        channels = []
        for slot in sorted(buckets.values(), key=lambda s: s["revenue"], reverse=True):
            rn = int(slot["room_nights"])
            rev = slot["revenue"]
            adr = (rev / Decimal(rn)) if rn else Decimal("0")
            channels.append({
                "bucket": slot["bucket"],
                "label": slot["label"],
                "ota": slot["ota"],
                "bookings": slot["bookings"],
                "room_nights": rn,
                "revenue": _money(rev),
                "adr": _money(adr),
            })

        total_rev = sum((_dec(c["revenue"]) for c in channels), Decimal("0"))
        total_rn = sum(int(c["room_nights"]) for c in channels)
        total_bookings = sum(int(c["bookings"]) for c in channels)
        return {
            "status": "ok",
            "hotel": meta,
            "period": {
                "from_date": start.isoformat(),
                "to_date": end.isoformat(),
            },
            "summary": {
                "bookings": total_bookings,
                "room_nights": total_rn,
                "revenue": _money(total_rev),
                "adr": _money((total_rev / Decimal(total_rn)) if total_rn else 0),
            },
            "channels": channels,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def commission_estimate(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Estimate OTA commission from channel production × connection commission %."""
    prod = channel_production(tenant_id, from_date=from_date, to_date=to_date)
    conn = ax._erp()
    try:
        try:
            from services import channel_manager as cm
            cm.ensure_schema(conn)
        except Exception:
            pass
        rates = {}
        try:
            rows = conn.execute(
                """SELECT ota, commission_percent FROM hospitalityclaw_channel_connection
                   WHERE tenant_id = ?""",
                (tenant_id,),
            ).fetchall()
            for r in rows:
                try:
                    rates[str(ax._g(r, "ota"))] = float(ax._g(r, "commission_percent") or 0)
                except Exception:
                    rates[str(ax._g(r, "ota"))] = 0.0
        except Exception:
            rates = {}

        lines = []
        total_comm = Decimal("0")
        total_rev = Decimal("0")
        for ch in prod.get("channels") or []:
            if ch.get("bucket") != "ota":
                continue
            ota = ch.get("ota") or ""
            pct = Decimal(str(rates.get(ota, 0)))
            rev = _dec(ch.get("revenue"))
            comm = (rev * pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            total_comm += comm
            total_rev += rev
            lines.append({
                **ch,
                "commission_percent": _pct(pct),
                "commission_estimate": _money(comm),
                "net_revenue": _money(rev - comm),
            })

        return {
            "status": "ok",
            "hotel": prod.get("hotel"),
            "period": prod.get("period"),
            "summary": {
                "ota_revenue": _money(total_rev),
                "commission_estimate": _money(total_comm),
                "net_revenue": _money(total_rev - total_comm),
                "channels_with_rate": sum(1 for v in rates.values() if v > 0),
            },
            "commission_rates": [
                {"ota": k, "ota_label": ax.OTA_LABELS.get(k, k), "commission_percent": _pct(v)}
                for k, v in sorted(rates.items())
            ],
            "channels": lines,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def pickup_pace(
    tenant_id: str,
    *,
    as_of: str | None = None,
    days: int = 30,
) -> dict:
    """On-the-books room-nights for the next N days vs same window last year."""
    days = max(1, min(90, int(days or 30)))
    as_of_d = date.fromisoformat(as_of) if as_of else date.today()
    ly = date(as_of_d.year - 1, as_of_d.month, min(as_of_d.day, 28 if as_of_d.month == 2 else as_of_d.day))
    try:
        ly = as_of_d.replace(year=as_of_d.year - 1)
    except ValueError:
        ly = as_of_d - timedelta(days=365)

    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        available = ax._available_rooms(conn, tenant_id)

        def curve(anchor: date) -> list[dict]:
            out = []
            for i in range(days):
                night = anchor + timedelta(days=i)
                sold = ax._sold_on_night(conn, tenant_id, night)
                out.append({
                    "offset": i,
                    "date": night.isoformat(),
                    "rooms_sold": sold,
                    "rooms_available": available,
                    "occupancy_pct": _pct(
                        (Decimal(sold) / Decimal(available) * 100) if available else 0
                    ),
                })
            return out

        ty = curve(as_of_d)
        ly_curve = curve(ly)
        ty_rn = sum(r["rooms_sold"] for r in ty)
        ly_rn = sum(r["rooms_sold"] for r in ly_curve)
        aligned = []
        for i in range(days):
            aligned.append({
                "offset": i,
                "ty_date": ty[i]["date"],
                "ly_date": ly_curve[i]["date"],
                "ty_rooms_sold": ty[i]["rooms_sold"],
                "ly_rooms_sold": ly_curve[i]["rooms_sold"],
                "ty_occupancy_pct": ty[i]["occupancy_pct"],
                "ly_occupancy_pct": ly_curve[i]["occupancy_pct"],
                "variance": ty[i]["rooms_sold"] - ly_curve[i]["rooms_sold"],
            })

        return {
            "status": "ok",
            "hotel": meta,
            "as_of": as_of_d.isoformat(),
            "ly_as_of": ly.isoformat(),
            "days": days,
            "summary": {
                "ty_room_nights": ty_rn,
                "ly_room_nights": ly_rn,
                "variance": ty_rn - ly_rn,
                "pace_pct": _pct(
                    ((Decimal(ty_rn) / Decimal(ly_rn) * 100) if ly_rn else 0)
                ),
                "rooms_available": available,
            },
            "daily": aligned,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def forward_forecast(
    tenant_id: str,
    *,
    days: int = 30,
    from_date: str | None = None,
) -> dict:
    """Occupancy + projected room revenue for next 30/90 days."""
    days = max(1, min(90, int(days or 30)))
    base = ax.expected_occupancy(tenant_id, days=days, from_date=from_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        daily = []
        rev_total = Decimal("0")
        for row in base.get("daily") or []:
            night = date.fromisoformat(row["date"])
            # Sum reservation rates overlapping the night
            stays = conn.execute(
                """SELECT rate, check_in, check_out FROM hospitalityclaw_reservation
                   WHERE tenant_id = ?
                     AND status IN ('reserved', 'pre_checked_in', 'checked_in', 'checked_out')
                     AND check_in <= ? AND check_out > ?""",
                (tenant_id, night.isoformat(), night.isoformat()),
            ).fetchall()
            night_rev = Decimal("0")
            for stay in stays:
                night_rev += _dec(ax._g(stay, "rate"))
            rev_total += night_rev
            avail = int(row.get("rooms_available") or 0)
            sold = int(row.get("rooms_sold") or 0)
            daily.append({
                **row,
                "projected_room_revenue": _money(night_rev),
                "projected_adr": _money((night_rev / Decimal(sold)) if sold else 0),
                "projected_revpar": _money((night_rev / Decimal(avail)) if avail else 0),
            })
        avail_nights = int((base.get("summary") or {}).get("available_room_nights") or 0)
        sold_nights = int((base.get("summary") or {}).get("room_nights_sold") or 0)
        return {
            "status": "ok",
            "hotel": base.get("hotel"),
            "period": base.get("period"),
            "summary": {
                **(base.get("summary") or {}),
                "projected_room_revenue": _money(rev_total),
                "projected_adr": _money(
                    (rev_total / Decimal(sold_nights)) if sold_nights else 0
                ),
                "projected_revpar": _money(
                    (rev_total / Decimal(avail_nights)) if avail_nights else 0
                ),
            },
            "daily": daily,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def cancellations_by_source(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Cancelled and no-show counts/revenue by booking source."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        channel_map = ax._channel_reservation_ids(conn, tenant_id)
        rows = conn.execute(
            """SELECT id, status, check_in, check_out, rate, notes, created_at, updated_at
               FROM hospitalityclaw_reservation
               WHERE tenant_id = ?
                 AND status IN ('cancelled', 'no_show')
                 AND (
                   (date(created_at) >= date(?) AND date(created_at) <= date(?))
                   OR (check_in >= ? AND check_in <= ?)
                 )""",
            (
                tenant_id,
                start.isoformat(),
                end.isoformat(),
                start.isoformat(),
                end.isoformat(),
            ),
        ).fetchall()

        buckets: dict[str, dict[str, Any]] = {}
        for row in rows:
            rid = str(ax._g(row, "id"))
            ota = channel_map.get(rid)
            bucket, label = ax._classify_source(ax._g(row, "notes"), ota)
            key = f"{bucket}:{label}"
            slot = buckets.setdefault(
                key,
                {
                    "bucket": bucket,
                    "label": label,
                    "ota": ota if bucket == "ota" else None,
                    "cancellations": 0,
                    "no_shows": 0,
                    "lost_room_nights": 0,
                    "lost_revenue": Decimal("0"),
                },
            )
            nights = _nights(ax._g(row, "check_in"), ax._g(row, "check_out"))
            lost = _dec(ax._g(row, "rate")) * Decimal(nights)
            status = str(ax._g(row, "status") or "")
            if status == "no_show":
                slot["no_shows"] += 1
            else:
                slot["cancellations"] += 1
            slot["lost_room_nights"] += nights
            slot["lost_revenue"] += lost

        sources = []
        for slot in sorted(buckets.values(), key=lambda s: s["lost_revenue"], reverse=True):
            sources.append({
                "bucket": slot["bucket"],
                "label": slot["label"],
                "ota": slot["ota"],
                "cancellations": slot["cancellations"],
                "no_shows": slot["no_shows"],
                "total": slot["cancellations"] + slot["no_shows"],
                "lost_room_nights": slot["lost_room_nights"],
                "lost_revenue": _money(slot["lost_revenue"]),
            })

        cancels = sum(s["cancellations"] for s in sources)
        noshows = sum(s["no_shows"] for s in sources)
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "cancellations": cancels,
                "no_shows": noshows,
                "total": cancels + noshows,
                "lost_revenue": _money(
                    sum((_dec(s["lost_revenue"]) for s in sources), Decimal("0"))
                ),
            },
            "sources": sources,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def _los_bucket(nights: int) -> str:
    if nights <= 1:
        return "1 night"
    if nights == 2:
        return "2 nights"
    if nights == 3:
        return "3 nights"
    if nights <= 6:
        return "4–6 nights"
    if nights <= 13:
        return "7–13 nights"
    return "14+ nights"


_LOS_ORDER = ["1 night", "2 nights", "3 nights", "4–6 nights", "7–13 nights", "14+ nights"]


def los_mix(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Length-of-stay mix for stays overlapping the period."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT id, check_in, check_out, rate, status
               FROM hospitalityclaw_reservation
               WHERE tenant_id = ?
                 AND status NOT IN ('cancelled', 'no_show')
                 AND check_in < ? AND check_out > ?""",
            (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
        ).fetchall()
        buckets: dict[str, dict[str, Any]] = {
            k: {"label": k, "bookings": 0, "room_nights": 0, "revenue": Decimal("0")}
            for k in _LOS_ORDER
        }
        total_nights = 0
        for row in rows:
            nights = _nights(ax._g(row, "check_in"), ax._g(row, "check_out"))
            label = _los_bucket(nights)
            slot = buckets[label]
            slot["bookings"] += 1
            slot["room_nights"] += nights
            slot["revenue"] += _dec(ax._g(row, "rate")) * Decimal(nights)
            total_nights += nights
        total_bookings = sum(b["bookings"] for b in buckets.values())
        mix = []
        for label in _LOS_ORDER:
            slot = buckets[label]
            mix.append({
                "label": label,
                "bookings": slot["bookings"],
                "room_nights": slot["room_nights"],
                "revenue": _money(slot["revenue"]),
                "share_pct": _pct(
                    (Decimal(slot["bookings"]) / Decimal(total_bookings) * 100)
                    if total_bookings else 0
                ),
            })
        alos = (
            (Decimal(total_nights) / Decimal(total_bookings)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if total_bookings else Decimal("0")
        )
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "bookings": total_bookings,
                "room_nights": total_nights,
                "alos": str(alos),
            },
            "buckets": mix,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def _lead_bucket(days: int) -> str:
    if days <= 0:
        return "Same day"
    if days <= 3:
        return "1–3 days"
    if days <= 7:
        return "4–7 days"
    if days <= 14:
        return "8–14 days"
    if days <= 30:
        return "15–30 days"
    if days <= 60:
        return "31–60 days"
    return "61+ days"


_LEAD_ORDER = [
    "Same day", "1–3 days", "4–7 days", "8–14 days",
    "15–30 days", "31–60 days", "61+ days",
]


def lead_time(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Booking lead-time (created_at → check_in) mix for arrivals in range."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT id, check_in, created_at, rate, status
               FROM hospitalityclaw_reservation
               WHERE tenant_id = ?
                 AND status NOT IN ('cancelled')
                 AND check_in >= ? AND check_in <= ?""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        buckets: dict[str, dict[str, Any]] = {
            k: {"label": k, "bookings": 0, "lead_sum": 0}
            for k in _LEAD_ORDER
        }
        lead_values: list[int] = []
        for row in rows:
            try:
                cin = date.fromisoformat(str(ax._g(row, "check_in"))[:10])
                created = str(ax._g(row, "created_at") or "")[:10]
                cdate = date.fromisoformat(created) if created else cin
                days = max(0, (cin - cdate).days)
            except Exception:
                days = 0
            label = _lead_bucket(days)
            buckets[label]["bookings"] += 1
            buckets[label]["lead_sum"] += days
            lead_values.append(days)
        total = len(lead_values)
        mix = []
        for label in _LEAD_ORDER:
            slot = buckets[label]
            n = slot["bookings"]
            mix.append({
                "label": label,
                "bookings": n,
                "share_pct": _pct((Decimal(n) / Decimal(total) * 100) if total else 0),
                "avg_lead_days": _pct(
                    (Decimal(slot["lead_sum"]) / Decimal(n)) if n else 0
                ),
            })
        avg = (
            (sum(lead_values) / total) if total else 0
        )
        median = 0
        if lead_values:
            s = sorted(lead_values)
            mid = len(s) // 2
            median = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "bookings": total,
                "avg_lead_days": _pct(avg),
                "median_lead_days": _pct(median),
            },
            "buckets": mix,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def rate_plan_mix(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Rate-plan mix by resolving the active plan on each stay night (or check-in night)."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT id, hotel_id, room_type_id, check_in, check_out, rate, status
               FROM hospitalityclaw_reservation
               WHERE tenant_id = ?
                 AND status NOT IN ('cancelled', 'no_show')
                 AND check_in < ? AND check_out > ?""",
            (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
        ).fetchall()

        # Local resolve mirroring hospitalityclaw _lookup_rate_for_night
        def resolve_plan(hotel_id, room_type_id, night: str, fallback: str):
            try:
                row = conn.execute(
                    """SELECT id, name, code, nightly_rate
                       FROM hospitalityclaw_rate_plan
                       WHERE tenant_id = ? AND hotel_id = ? AND is_active = 1
                         AND start_date <= ? AND end_date >= ?
                         AND (room_type_id IS NULL OR room_type_id = ?)
                       ORDER BY CASE WHEN room_type_id IS NOT NULL THEN 0 ELSE 1 END,
                                priority DESC, start_date DESC
                       LIMIT 1""",
                    (tenant_id, hotel_id, night, night, room_type_id),
                ).fetchone()
            except Exception:
                row = None
            if not row:
                return {
                    "rate_plan_id": None,
                    "label": "Base rate",
                    "code": "BASE",
                    "rate": fallback,
                }
            return {
                "rate_plan_id": str(ax._g(row, "id")),
                "label": str(ax._g(row, "name") or "Rate plan"),
                "code": str(ax._g(row, "code") or ""),
                "rate": str(ax._g(row, "nightly_rate") or fallback),
            }

        buckets: dict[str, dict[str, Any]] = {}
        for row in rows:
            hotel_id = ax._g(row, "hotel_id")
            room_type_id = ax._g(row, "room_type_id")
            fallback = str(ax._g(row, "rate") or "0")
            try:
                cin = date.fromisoformat(str(ax._g(row, "check_in"))[:10])
                cout = date.fromisoformat(str(ax._g(row, "check_out"))[:10])
            except Exception:
                continue
            night = cin
            while night < cout:
                if start <= night <= end:
                    plan = resolve_plan(
                        hotel_id, room_type_id, night.isoformat(), fallback,
                    )
                    key = plan["rate_plan_id"] or "BASE"
                    slot = buckets.setdefault(
                        key,
                        {
                            "rate_plan_id": plan["rate_plan_id"],
                            "label": plan["label"],
                            "code": plan["code"],
                            "room_nights": 0,
                            "revenue": Decimal("0"),
                            "bookings": set(),
                        },
                    )
                    slot["room_nights"] += 1
                    slot["revenue"] += _dec(plan["rate"])
                    slot["bookings"].add(str(ax._g(row, "id")))
                night += timedelta(days=1)

        plans = []
        for slot in sorted(buckets.values(), key=lambda s: s["revenue"], reverse=True):
            rn = int(slot["room_nights"])
            rev = slot["revenue"]
            plans.append({
                "rate_plan_id": slot["rate_plan_id"],
                "label": slot["label"],
                "code": slot["code"],
                "bookings": len(slot["bookings"]),
                "room_nights": rn,
                "revenue": _money(rev),
                "adr": _money((rev / Decimal(rn)) if rn else 0),
            })
        total_rn = sum(p["room_nights"] for p in plans)
        total_rev = sum((_dec(p["revenue"]) for p in plans), Decimal("0"))
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "room_nights": total_rn,
                "revenue": _money(total_rev),
                "adr": _money((total_rev / Decimal(total_rn)) if total_rn else 0),
                "plans": len(plans),
            },
            "plans": plans,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def hk_status_by_floor(tenant_id: str) -> dict:
    """Current housekeeping status counts grouped by floor."""
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT floor, status, hk_assignee_id
               FROM hospitalityclaw_room WHERE tenant_id = ?""",
            (tenant_id,),
        ).fetchall()
        floors: dict[str, dict[str, Any]] = {}
        totals = {"vacant": 0, "occupied": 0, "dirty": 0, "out_of_order": 0, "assigned": 0}
        for row in rows:
            floor = str(ax._g(row, "floor") or "Unassigned")
            status = str(ax._g(row, "status") or "vacant")
            slot = floors.setdefault(
                floor,
                {
                    "floor": floor,
                    "vacant": 0,
                    "occupied": 0,
                    "dirty": 0,
                    "out_of_order": 0,
                    "assigned": 0,
                    "total": 0,
                },
            )
            if status not in slot:
                status = "vacant"
            slot[status] = int(slot.get(status) or 0) + 1
            slot["total"] += 1
            totals[status] = totals.get(status, 0) + 1
            if ax._g(row, "hk_assignee_id"):
                slot["assigned"] += 1
                totals["assigned"] += 1
        floor_list = sorted(
            floors.values(),
            key=lambda f: (f["floor"] == "Unassigned", f["floor"]),
        )
        return {
            "status": "ok",
            "hotel": meta,
            "summary": {
                **totals,
                "total": sum(int(totals.get(k, 0)) for k in ("vacant", "occupied", "dirty", "out_of_order")),
                "floors": len(floor_list),
            },
            "floors": floor_list,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def hk_turnaround(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Rooms cleaned vs pending and average dirty→clean turnaround from status events."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rooms = conn.execute(
            """SELECT id, room_number, floor, status FROM hospitalityclaw_room
               WHERE tenant_id = ?""",
            (tenant_id,),
        ).fetchall()
        pending = sum(1 for r in rooms if str(ax._g(r, "status")) == "dirty")
        ooo = sum(1 for r in rooms if str(ax._g(r, "status")) == "out_of_order")
        clean = sum(1 for r in rooms if str(ax._g(r, "status")) == "vacant")

        events = []
        try:
            events = conn.execute(
                """SELECT room_id, from_status, to_status, created_at
                   FROM hospitalityclaw_room_status_event
                   WHERE tenant_id = ?
                     AND date(created_at) >= date(?) AND date(created_at) <= date(?)
                   ORDER BY created_at ASC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            events = []

        cleaned_count = sum(
            1 for e in events
            if str(ax._g(e, "to_status")) == "vacant"
            and str(ax._g(e, "from_status")) in ("dirty", "out_of_order", "occupied")
        )
        marked_dirty = sum(
            1 for e in events if str(ax._g(e, "to_status")) == "dirty"
        )

        # Pair last dirty→vacant per room in window for turnaround hours
        last_dirty: dict[str, datetime] = {}
        durations_hours: list[float] = []
        for e in events:
            rid = str(ax._g(e, "room_id"))
            to_s = str(ax._g(e, "to_status") or "")
            from_s = str(ax._g(e, "from_status") or "")
            raw_ts = str(ax._g(e, "created_at") or "")
            try:
                ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if to_s == "dirty":
                last_dirty[rid] = ts
            elif to_s == "vacant" and from_s in ("dirty", "out_of_order"):
                start_ts = last_dirty.pop(rid, None)
                if start_ts:
                    hours = (ts - start_ts).total_seconds() / 3600.0
                    if hours >= 0:
                        durations_hours.append(hours)

        avg_hours = (
            sum(durations_hours) / len(durations_hours) if durations_hours else 0.0
        )
        by_floor: dict[str, dict[str, int]] = {}
        for r in rooms:
            floor = str(ax._g(r, "floor") or "Unassigned")
            st = str(ax._g(r, "status") or "")
            slot = by_floor.setdefault(floor, {"floor": floor, "dirty": 0, "vacant": 0, "out_of_order": 0})
            if st in slot:
                slot[st] += 1

        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "currently_clean": clean,
                "currently_dirty": pending,
                "currently_ooo": ooo,
                "cleaned_in_period": cleaned_count,
                "marked_dirty_in_period": marked_dirty,
                "turnaround_samples": len(durations_hours),
                "avg_turnaround_hours": _pct(avg_hours),
            },
            "by_floor": sorted(
                by_floor.values(),
                key=lambda f: (f["floor"] == "Unassigned", f["floor"]),
            ),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def ooo_maintenance_log(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Out-of-order / maintenance event log with open durations."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        events = []
        try:
            events = conn.execute(
                """SELECT e.id, e.room_id, e.from_status, e.to_status, e.notes, e.created_at,
                          e.actor_user_id, rm.room_number, rm.floor, rm.status AS current_status
                   FROM hospitalityclaw_room_status_event e
                   LEFT JOIN hospitalityclaw_room rm
                     ON rm.id = e.room_id AND rm.tenant_id = e.tenant_id
                   WHERE e.tenant_id = ?
                     AND date(e.created_at) >= date(?) AND date(e.created_at) <= date(?)
                     AND (e.to_status = 'out_of_order' OR e.from_status = 'out_of_order')
                   ORDER BY e.created_at DESC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            events = []

        open_ooo = conn.execute(
            """SELECT id, room_number, floor, status, updated_at
               FROM hospitalityclaw_room
               WHERE tenant_id = ? AND status = 'out_of_order'
               ORDER BY floor, room_number""",
            (tenant_id,),
        ).fetchall()

        # Pair enter→exit for duration when possible
        last_enter: dict[str, datetime] = {}
        rows_out = []
        # Process chronologically for pairing
        chrono = list(reversed(events))
        for e in chrono:
            rid = str(ax._g(e, "room_id") or "")
            to_s = str(ax._g(e, "to_status") or "")
            from_s = str(ax._g(e, "from_status") or "")
            raw_ts = str(ax._g(e, "created_at") or "")
            try:
                ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
            except Exception:
                ts = None
            hours = None
            if to_s == "out_of_order" and ts:
                last_enter[rid] = ts
            elif from_s == "out_of_order" and ts and rid in last_enter:
                hours = round((ts - last_enter.pop(rid)).total_seconds() / 3600.0, 2)

        for e in events:
            rows_out.append({
                "id": str(ax._g(e, "id")),
                "room_id": ax._g(e, "room_id"),
                "room_number": ax._g(e, "room_number"),
                "floor": ax._g(e, "floor"),
                "from_status": ax._g(e, "from_status"),
                "to_status": ax._g(e, "to_status"),
                "notes": ax._g(e, "notes"),
                "created_at": ax._g(e, "created_at"),
                "current_status": ax._g(e, "current_status"),
            })

        currently = [
            {
                "room_id": str(ax._g(r, "id")),
                "room_number": ax._g(r, "room_number"),
                "floor": ax._g(r, "floor"),
                "updated_at": ax._g(r, "updated_at"),
            }
            for r in open_ooo
        ]
        entered = sum(1 for e in events if str(ax._g(e, "to_status")) == "out_of_order")
        cleared = sum(1 for e in events if str(ax._g(e, "from_status")) == "out_of_order")
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "currently_ooo": len(currently),
                "entered_ooo": entered,
                "cleared_ooo": cleared,
                "events": len(rows_out),
            },
            "currently_ooo": currently,
            "events": rows_out,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def folio_detail(
    tenant_id: str,
    *,
    folio_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
) -> dict:
    """Guest folio detail with charges and payments for export."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        sql = """SELECT f.id, f.status, f.balance, f.created_at, f.updated_at,
                        r.id AS reservation_id, r.check_in, r.check_out, r.status AS reservation_status,
                        g.first_name, g.last_name, g.email AS guest_email,
                        rm.room_number
                 FROM hospitalityclaw_folio f
                 JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                 JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                 LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                 WHERE f.tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if folio_id:
            sql += " AND f.id = ?"
            params.append(folio_id)
        else:
            sql += " AND date(COALESCE(f.updated_at, f.created_at)) >= date(?) AND date(COALESCE(f.updated_at, f.created_at)) <= date(?)"
            params.extend([start.isoformat(), end.isoformat()])
        if status:
            sql += " AND f.status = ?"
            params.append(status)
        sql += " ORDER BY f.updated_at DESC"
        folios = conn.execute(sql, params).fetchall()

        detail = []
        for f in folios:
            fid = str(ax._g(f, "id"))
            charges = conn.execute(
                """SELECT id, description, amount, charge_type, posting_date, created_at
                   FROM hospitalityclaw_folio_charge
                   WHERE tenant_id = ? AND folio_id = ?
                   ORDER BY posting_date, created_at""",
                (tenant_id, fid),
            ).fetchall()
            txns = conn.execute(
                """SELECT id, amount, payment_method, status, posted_at, reference, created_at
                   FROM hospitalityclaw_transaction
                   WHERE tenant_id = ? AND folio_id = ?
                   ORDER BY created_at""",
                (tenant_id, fid),
            ).fetchall()
            charge_rows = [
                {
                    "id": str(ax._g(c, "id")),
                    "description": ax._g(c, "description"),
                    "amount": _money(ax._g(c, "amount")),
                    "charge_type": ax._g(c, "charge_type"),
                    "posting_date": ax._g(c, "posting_date"),
                }
                for c in charges
            ]
            payment_rows = [
                {
                    "id": str(ax._g(t, "id")),
                    "amount": _money(ax._g(t, "amount")),
                    "payment_method": ax._g(t, "payment_method"),
                    "status": ax._g(t, "status"),
                    "posted_at": ax._g(t, "posted_at"),
                    "reference": ax._g(t, "reference"),
                }
                for t in txns
            ]
            guest = f"{ax._g(f, 'first_name') or ''} {ax._g(f, 'last_name') or ''}".strip()
            detail.append({
                "folio_id": fid,
                "folio_status": ax._g(f, "status"),
                "balance": _money(ax._g(f, "balance")),
                "guest_name": guest,
                "guest_email": ax._g(f, "guest_email"),
                "room_number": ax._g(f, "room_number"),
                "reservation_id": ax._g(f, "reservation_id"),
                "check_in": ax._g(f, "check_in"),
                "check_out": ax._g(f, "check_out"),
                "reservation_status": ax._g(f, "reservation_status"),
                "charges": charge_rows,
                "payments": payment_rows,
                "charge_count": len(charge_rows),
                "payment_count": len(payment_rows),
            })

        open_bal = sum((_dec(d["balance"]) for d in detail if d["folio_status"] == "open"), Decimal("0"))
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "folios": len(detail),
                "open_balance": _money(open_bal),
                "total_charges": sum(d["charge_count"] for d in detail),
                "total_payments": sum(d["payment_count"] for d in detail),
            },
            "folios": detail,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def _aging_bucket(days: int) -> str:
    if days <= 0:
        return "Current"
    if days <= 30:
        return "1–30"
    if days <= 60:
        return "31–60"
    if days <= 90:
        return "61–90"
    return "90+"


_AGING_ORDER = ["Current", "1–30", "31–60", "61–90", "90+"]


def ar_aging(tenant_id: str, *, as_of: str | None = None) -> dict:
    """Guest folio AR aging (open balances) by days past checkout / updated."""
    as_of_d = date.fromisoformat(as_of) if as_of else date.today()
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT f.id, f.balance, f.status, f.updated_at, f.created_at,
                      r.check_out, r.check_in, r.id AS reservation_id,
                      g.first_name, g.last_name, rm.room_number
               FROM hospitalityclaw_folio f
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE f.tenant_id = ? AND f.status = 'open'
                 AND CAST(f.balance AS REAL) > 0""",
            (tenant_id,),
        ).fetchall()

        buckets: dict[str, dict[str, Any]] = {
            k: {"label": k, "folios": 0, "balance": Decimal("0")} for k in _AGING_ORDER
        }
        lines = []
        for row in rows:
            # Age from checkout date when past, else from folio updated_at
            anchor = str(ax._g(row, "check_out") or "")[:10]
            try:
                ad = date.fromisoformat(anchor) if anchor else as_of_d
            except Exception:
                ad = as_of_d
            if ad > as_of_d:
                # Still in-house — treat as current
                days = 0
            else:
                days = (as_of_d - ad).days
            label = _aging_bucket(days)
            bal = _dec(ax._g(row, "balance"))
            buckets[label]["folios"] += 1
            buckets[label]["balance"] += bal
            guest = f"{ax._g(row, 'first_name') or ''} {ax._g(row, 'last_name') or ''}".strip()
            lines.append({
                "folio_id": str(ax._g(row, "id")),
                "guest_name": guest,
                "room_number": ax._g(row, "room_number"),
                "check_out": ax._g(row, "check_out"),
                "balance": _money(bal),
                "days_past": days,
                "bucket": label,
            })

        bucket_rows = [
            {
                "label": k,
                "folios": buckets[k]["folios"],
                "balance": _money(buckets[k]["balance"]),
            }
            for k in _AGING_ORDER
        ]
        total = sum((_dec(b["balance"]) for b in bucket_rows), Decimal("0"))
        return {
            "status": "ok",
            "hotel": meta,
            "as_of": as_of_d.isoformat(),
            "summary": {
                "folios": len(lines),
                "total_balance": _money(total),
            },
            "buckets": bucket_rows,
            "folios": sorted(lines, key=lambda x: (-int(x["days_past"]), x["guest_name"])),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def payment_method_mix(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Posted payments grouped by payment method."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT payment_method, amount, status, posted_at, created_at, reference
               FROM hospitalityclaw_transaction
               WHERE tenant_id = ?
                 AND status = 'posted'
                 AND date(COALESCE(posted_at, created_at)) >= date(?)
                 AND date(COALESCE(posted_at, created_at)) <= date(?)""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        buckets: dict[str, dict[str, Any]] = {}
        total = Decimal("0")
        for row in rows:
            method = str(ax._g(row, "payment_method") or "other")
            amt = _dec(ax._g(row, "amount"))
            slot = buckets.setdefault(method, {"method": method, "count": 0, "amount": Decimal("0")})
            slot["count"] += 1
            slot["amount"] += amt
            total += amt
        methods = []
        for slot in sorted(buckets.values(), key=lambda s: s["amount"], reverse=True):
            methods.append({
                "method": slot["method"],
                "count": slot["count"],
                "amount": _money(slot["amount"]),
                "share_pct": _pct(
                    (slot["amount"] / total * 100) if total else 0
                ),
            })
        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "payments": sum(m["count"] for m in methods),
                "amount": _money(total),
                "methods": len(methods),
            },
            "methods": methods,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def deposit_report(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Deposit / advance payments (description or reference heuristics)."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        # Charges posted as deposit descriptions
        charge_rows = conn.execute(
            """SELECT c.id, c.folio_id, c.description, c.amount, c.charge_type, c.posting_date,
                      g.first_name, g.last_name, r.check_in, r.check_out, rm.room_number
               FROM hospitalityclaw_folio_charge c
               JOIN hospitalityclaw_folio f ON f.id = c.folio_id
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE c.tenant_id = ?
                 AND c.charge_type = 'payment'
                 AND (
                   lower(c.description) LIKE '%deposit%'
                   OR lower(c.description) LIKE '%guarantee%'
                 )
                 AND date(c.posting_date) >= date(?) AND date(c.posting_date) <= date(?)
               ORDER BY c.posting_date DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()

        txn_rows = conn.execute(
            """SELECT t.id, t.folio_id, t.amount, t.payment_method, t.reference, t.posted_at, t.created_at,
                      g.first_name, g.last_name, r.check_in, rm.room_number
               FROM hospitalityclaw_transaction t
               JOIN hospitalityclaw_folio f ON f.id = t.folio_id
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE t.tenant_id = ?
                 AND t.status = 'posted'
                 AND (
                   lower(COALESCE(t.reference, '')) LIKE 'pi_%'
                   OR lower(COALESCE(t.reference, '')) LIKE '%deposit%'
                 )
                 AND date(COALESCE(t.posted_at, t.created_at)) >= date(?)
                 AND date(COALESCE(t.posted_at, t.created_at)) <= date(?)
               ORDER BY COALESCE(t.posted_at, t.created_at) DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()

        seen_folios: set[str] = set()
        deposits = []
        total = Decimal("0")
        for c in charge_rows:
            fid = str(ax._g(c, "folio_id"))
            key = f"charge:{ax._g(c, 'id')}"
            amt = _dec(ax._g(c, "amount"))
            total += amt
            seen_folios.add(fid)
            deposits.append({
                "id": key,
                "source": "folio_charge",
                "folio_id": fid,
                "guest_name": f"{ax._g(c, 'first_name') or ''} {ax._g(c, 'last_name') or ''}".strip(),
                "room_number": ax._g(c, "room_number"),
                "check_in": ax._g(c, "check_in"),
                "amount": _money(amt),
                "payment_method": "card",
                "reference": ax._g(c, "description"),
                "posted_at": ax._g(c, "posting_date"),
            })
        for t in txn_rows:
            tid = str(ax._g(t, "id"))
            # Skip if we already captured via charge for same PI reference loosely
            ref = str(ax._g(t, "reference") or "")
            if any(ref and ref in str(d.get("reference") or "") for d in deposits):
                continue
            amt = _dec(ax._g(t, "amount"))
            total += amt
            seen_folios.add(str(ax._g(t, "folio_id")))
            deposits.append({
                "id": f"txn:{tid}",
                "source": "transaction",
                "folio_id": str(ax._g(t, "folio_id")),
                "guest_name": f"{ax._g(t, 'first_name') or ''} {ax._g(t, 'last_name') or ''}".strip(),
                "room_number": ax._g(t, "room_number"),
                "check_in": ax._g(t, "check_in"),
                "amount": _money(amt),
                "payment_method": ax._g(t, "payment_method"),
                "reference": ref,
                "posted_at": ax._g(t, "posted_at") or ax._g(t, "created_at"),
            })

        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "deposits": len(deposits),
                "amount": _money(total),
                "folios": len(seen_folios),
            },
            "deposits": deposits,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def refund_adjustment_log(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Refunds, discounts, adjustments, and voided/negative payments."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        lines: list[dict[str, Any]] = []

        charges = conn.execute(
            """SELECT c.id, c.folio_id, c.description, c.amount, c.charge_type, c.posting_date,
                      g.first_name, g.last_name, rm.room_number, r.id AS reservation_id
               FROM hospitalityclaw_folio_charge c
               JOIN hospitalityclaw_folio f ON f.id = c.folio_id
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE c.tenant_id = ?
                 AND date(c.posting_date) >= date(?) AND date(c.posting_date) <= date(?)
                 AND (
                   CAST(c.amount AS REAL) < 0
                   OR lower(c.description) LIKE '%refund%'
                   OR lower(c.description) LIKE '%discount%'
                   OR lower(c.description) LIKE '%adjustment%'
                   OR lower(c.description) LIKE '%override%'
                   OR lower(c.description) LIKE '%comp%'
                 )
               ORDER BY c.posting_date DESC, c.created_at DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        for c in charges:
            amt = _dec(ax._g(c, "amount"))
            desc = str(ax._g(c, "description") or "")
            kind = "refund" if "refund" in desc.lower() or amt < 0 else "adjustment"
            if "discount" in desc.lower() or "comp" in desc.lower():
                kind = "discount"
            lines.append({
                "id": f"charge:{ax._g(c, 'id')}",
                "kind": kind,
                "source": "folio_charge",
                "folio_id": ax._g(c, "folio_id"),
                "reservation_id": ax._g(c, "reservation_id"),
                "guest_name": f"{ax._g(c, 'first_name') or ''} {ax._g(c, 'last_name') or ''}".strip(),
                "room_number": ax._g(c, "room_number"),
                "description": desc,
                "amount": _money(amt),
                "payment_method": None,
                "status": ax._g(c, "charge_type"),
                "posted_at": ax._g(c, "posting_date"),
            })

        txns = conn.execute(
            """SELECT t.id, t.folio_id, t.amount, t.payment_method, t.status, t.reference,
                      t.posted_at, t.created_at,
                      g.first_name, g.last_name, rm.room_number, r.id AS reservation_id
               FROM hospitalityclaw_transaction t
               JOIN hospitalityclaw_folio f ON f.id = t.folio_id
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE t.tenant_id = ?
                 AND date(COALESCE(t.posted_at, t.created_at)) >= date(?)
                 AND date(COALESCE(t.posted_at, t.created_at)) <= date(?)
                 AND (
                   t.status = 'void'
                   OR CAST(t.amount AS REAL) < 0
                 )
               ORDER BY COALESCE(t.posted_at, t.created_at) DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        for t in txns:
            status = str(ax._g(t, "status") or "")
            amt = _dec(ax._g(t, "amount"))
            kind = "void" if status == "void" else "negative_payment"
            lines.append({
                "id": f"txn:{ax._g(t, 'id')}",
                "kind": kind,
                "source": "transaction",
                "folio_id": ax._g(t, "folio_id"),
                "reservation_id": ax._g(t, "reservation_id"),
                "guest_name": f"{ax._g(t, 'first_name') or ''} {ax._g(t, 'last_name') or ''}".strip(),
                "room_number": ax._g(t, "room_number"),
                "description": ax._g(t, "reference") or status,
                "amount": _money(amt),
                "payment_method": ax._g(t, "payment_method"),
                "status": status,
                "posted_at": ax._g(t, "posted_at") or ax._g(t, "created_at"),
            })

        by_kind: dict[str, int] = {}
        total_abs = Decimal("0")
        for line in lines:
            by_kind[line["kind"]] = by_kind.get(line["kind"], 0) + 1
            total_abs += abs(_dec(line["amount"]))

        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "lines": len(lines),
                "amount_abs": _money(total_abs),
                "by_kind": by_kind,
            },
            "lines": lines,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def night_audit_exceptions_report(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Historical night-audit exceptions + cash drawer variance across runs."""
    import json as _json

    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        runs = conn.execute(
            """SELECT id, hotel_id, business_date, status, triggered_by, summary_json,
                      started_at, completed_at
               FROM hospitalityclaw_night_audit_run
               WHERE tenant_id = ?
                 AND business_date >= ? AND business_date <= ?
               ORDER BY business_date DESC, completed_at DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()

        exceptions: list[dict[str, Any]] = []
        code_counts: dict[str, int] = {}
        runs_out = []
        for run in runs:
            summary = {}
            raw = ax._g(run, "summary_json")
            if raw:
                try:
                    summary = _json.loads(raw) if isinstance(raw, str) else (raw or {})
                except Exception:
                    summary = {}
            ex_list = summary.get("exceptions") or []
            if not isinstance(ex_list, list):
                ex_list = []
            run_id = str(ax._g(run, "id"))
            bdate = ax._g(run, "business_date")
            runs_out.append({
                "run_id": run_id,
                "business_date": bdate,
                "status": ax._g(run, "status"),
                "triggered_by": ax._g(run, "triggered_by"),
                "exception_count": len(ex_list),
                "completed_at": ax._g(run, "completed_at"),
            })
            for ex in ex_list:
                if not isinstance(ex, dict):
                    continue
                code = str(ex.get("code") or ex.get("type") or "unknown")
                code_counts[code] = code_counts.get(code, 0) + 1
                exceptions.append({
                    "run_id": run_id,
                    "business_date": bdate,
                    "code": code,
                    "severity": ex.get("severity") or "warning",
                    "message": ex.get("message") or ex.get("detail") or "",
                    "entity_id": ex.get("entity_id") or ex.get("folio_id") or ex.get("room_id"),
                    "entity_label": ex.get("entity_label") or ex.get("room_number") or "",
                })

        drawers = conn.execute(
            """SELECT business_date, hotel_id, opening_balance, cash_received, card_received,
                      bank_received, other_received, expected_cash, closing_balance, variance,
                      status, closed_by, closed_at, notes
               FROM hospitalityclaw_cash_drawer_day
               WHERE tenant_id = ?
                 AND business_date >= ? AND business_date <= ?
               ORDER BY business_date DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        drawer_rows = []
        variance_total = Decimal("0")
        for d in drawers:
            var = _dec(ax._g(d, "variance"))
            variance_total += var
            drawer_rows.append({
                "business_date": ax._g(d, "business_date"),
                "hotel_id": ax._g(d, "hotel_id"),
                "opening_balance": _money(ax._g(d, "opening_balance")),
                "cash_received": _money(ax._g(d, "cash_received")),
                "card_received": _money(ax._g(d, "card_received")),
                "bank_received": _money(ax._g(d, "bank_received")),
                "other_received": _money(ax._g(d, "other_received")),
                "expected_cash": _money(ax._g(d, "expected_cash")),
                "closing_balance": _money(ax._g(d, "closing_balance")),
                "variance": _money(var),
                "status": ax._g(d, "status"),
                "closed_by": ax._g(d, "closed_by"),
                "closed_at": ax._g(d, "closed_at"),
            })

        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "runs": len(runs_out),
                "exceptions": len(exceptions),
                "by_code": code_counts,
                "cash_drawer_days": len(drawer_rows),
                "variance_total": _money(variance_total),
            },
            "runs": runs_out,
            "exceptions": exceptions,
            "cash_drawers": drawer_rows,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def rate_override_log(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Rate overrides, complimentary / house-use stays, and discount folio lines."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)

        def resolve_plan(hotel_id, room_type_id, night: str, fallback: str):
            try:
                row = conn.execute(
                    """SELECT id, name, code, nightly_rate
                       FROM hospitalityclaw_rate_plan
                       WHERE tenant_id = ? AND hotel_id = ? AND is_active = 1
                         AND start_date <= ? AND end_date >= ?
                         AND (room_type_id IS NULL OR room_type_id = ?)
                       ORDER BY CASE WHEN room_type_id IS NOT NULL THEN 0 ELSE 1 END,
                                priority DESC, start_date DESC
                       LIMIT 1""",
                    (tenant_id, hotel_id, night, night, room_type_id),
                ).fetchone()
            except Exception:
                row = None
            if not row:
                return {"label": "Base rate", "rate": fallback, "rate_plan_id": None}
            return {
                "label": str(ax._g(row, "name") or "Rate plan"),
                "rate": str(ax._g(row, "nightly_rate") or fallback),
                "rate_plan_id": str(ax._g(row, "id")),
            }

        rows = conn.execute(
            """SELECT r.id, r.hotel_id, r.room_type_id, r.check_in, r.check_out, r.rate, r.notes,
                      r.status, g.first_name, g.last_name, rm.room_number, rt.name AS room_type_name
               FROM hospitalityclaw_reservation r
               JOIN hospitalityclaw_guest g ON g.id = r.guest_id
               JOIN hospitalityclaw_room_type rt ON rt.id = r.room_type_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE r.tenant_id = ?
                 AND r.status NOT IN ('cancelled')
                 AND r.check_in < ? AND r.check_out > ?""",
            (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
        ).fetchall()

        lines: list[dict[str, Any]] = []
        for row in rows:
            guest = f"{ax._g(row, 'first_name') or ''} {ax._g(row, 'last_name') or ''}".strip()
            booked = _dec(ax._g(row, "rate"))
            notes = str(ax._g(row, "notes") or "")
            notes_l = notes.lower()
            cin = str(ax._g(row, "check_in") or "")[:10]
            plan = resolve_plan(
                ax._g(row, "hotel_id"),
                ax._g(row, "room_type_id"),
                cin,
                str(ax._g(row, "rate") or "0"),
            )
            expected = _dec(plan["rate"])
            kinds: list[str] = []
            if booked == 0 or any(
                k in notes_l for k in ("comp", "complimentary", "house use", "house-use", "houseuse", "staff rate")
            ):
                kinds.append("complimentary_or_house_use")
            if expected > 0 and abs(booked - expected) >= Decimal("0.01"):
                kinds.append("rate_override")
            if not kinds:
                continue
            for kind in kinds:
                lines.append({
                    "id": f"{kind}:{ax._g(row, 'id')}",
                    "kind": kind,
                    "reservation_id": str(ax._g(row, "id")),
                    "guest_name": guest,
                    "room_number": ax._g(row, "room_number"),
                    "room_type": ax._g(row, "room_type_name"),
                    "check_in": cin,
                    "check_out": ax._g(row, "check_out"),
                    "booked_rate": _money(booked),
                    "expected_rate": _money(expected),
                    "rate_plan": plan["label"],
                    "variance": _money(booked - expected),
                    "notes": notes,
                    "status": ax._g(row, "status"),
                })

        # Folio discount / override lines
        charges = conn.execute(
            """SELECT c.id, c.amount, c.description, c.posting_date, c.folio_id,
                      g.first_name, g.last_name, rm.room_number, r.id AS reservation_id
               FROM hospitalityclaw_folio_charge c
               JOIN hospitalityclaw_folio f ON f.id = c.folio_id
               JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
               JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE c.tenant_id = ?
                 AND date(c.posting_date) >= date(?) AND date(c.posting_date) <= date(?)
                 AND (
                   lower(c.description) LIKE '%discount%'
                   OR lower(c.description) LIKE '%override%'
                   OR lower(c.description) LIKE '%comp%'
                   OR lower(c.description) LIKE '%house use%'
                   OR (c.charge_type = 'room' AND CAST(c.amount AS REAL) = 0)
                 )
               ORDER BY c.posting_date DESC""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()
        for c in charges:
            lines.append({
                "id": f"folio:{ax._g(c, 'id')}",
                "kind": "folio_discount_or_comp",
                "reservation_id": ax._g(c, "reservation_id"),
                "guest_name": f"{ax._g(c, 'first_name') or ''} {ax._g(c, 'last_name') or ''}".strip(),
                "room_number": ax._g(c, "room_number"),
                "room_type": None,
                "check_in": None,
                "check_out": None,
                "booked_rate": None,
                "expected_rate": None,
                "rate_plan": None,
                "variance": _money(ax._g(c, "amount")),
                "notes": ax._g(c, "description"),
                "status": ax._g(c, "posting_date"),
            })

        by_kind: dict[str, int] = {}
        for line in lines:
            by_kind[line["kind"]] = by_kind.get(line["kind"], 0) + 1

        return {
            "status": "ok",
            "hotel": meta,
            "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
            "summary": {
                "lines": len(lines),
                "by_kind": by_kind,
            },
            "lines": lines,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()


def user_activity_void_log(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Hotel-scoped user activity (skill audit) + voided payments + HK status actions."""
    start, end = _resolve_range(from_date, to_date)
    meta = {"name": None, "currency": "USD"}
    erp = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(erp)
        except Exception:
            pass
        meta = ax._hotel_meta(erp, tenant_id)

        voids = []
        try:
            void_rows = erp.execute(
                """SELECT t.id, t.folio_id, t.amount, t.payment_method, t.reference,
                          t.posted_at, t.created_at, g.first_name, g.last_name, rm.room_number
                   FROM hospitalityclaw_transaction t
                   JOIN hospitalityclaw_folio f ON f.id = t.folio_id
                   JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                   LEFT JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                   LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                   WHERE t.tenant_id = ? AND t.status = 'void'
                     AND date(COALESCE(t.posted_at, t.created_at)) >= date(?)
                     AND date(COALESCE(t.posted_at, t.created_at)) <= date(?)
                   ORDER BY COALESCE(t.posted_at, t.created_at) DESC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            for t in void_rows:
                voids.append({
                    "id": str(ax._g(t, "id")),
                    "folio_id": ax._g(t, "folio_id"),
                    "guest_name": f"{ax._g(t, 'first_name') or ''} {ax._g(t, 'last_name') or ''}".strip(),
                    "room_number": ax._g(t, "room_number"),
                    "amount": _money(ax._g(t, "amount")),
                    "payment_method": ax._g(t, "payment_method"),
                    "reference": ax._g(t, "reference"),
                    "posted_at": ax._g(t, "posted_at") or ax._g(t, "created_at"),
                })
        except Exception:
            voids = []

        hk_events = []
        try:
            evt_rows = erp.execute(
                """SELECT e.id, e.room_id, e.from_status, e.to_status, e.actor_user_id,
                          e.notes, e.created_at, rm.room_number
                   FROM hospitalityclaw_room_status_event e
                   LEFT JOIN hospitalityclaw_room rm
                     ON rm.id = e.room_id AND rm.tenant_id = e.tenant_id
                   WHERE e.tenant_id = ?
                     AND date(e.created_at) >= date(?) AND date(e.created_at) <= date(?)
                     AND e.actor_user_id IS NOT NULL AND TRIM(e.actor_user_id) != ''
                   ORDER BY e.created_at DESC
                   LIMIT 500""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            for e in evt_rows:
                hk_events.append({
                    "id": str(ax._g(e, "id")),
                    "actor_user_id": ax._g(e, "actor_user_id"),
                    "room_number": ax._g(e, "room_number"),
                    "from_status": ax._g(e, "from_status"),
                    "to_status": ax._g(e, "to_status"),
                    "notes": ax._g(e, "notes"),
                    "created_at": ax._g(e, "created_at"),
                })
        except Exception:
            hk_events = []
    finally:
        erp.close()

    activity = []
    try:
        import db as web_db
        wconn = web_db.get_connection()
        try:
            # Users tied to this tenant (home or membership)
            user_rows = wconn.execute(
                """SELECT DISTINCT u.id, u.email, u.full_name
                   FROM webclaw_user u
                   WHERE COALESCE(u.status, 'active') = 'active'
                     AND (
                       u.tenant_id = ?
                       OR EXISTS (
                         SELECT 1 FROM webclaw_user_tenant ut
                         WHERE ut.user_id = u.id AND ut.tenant_id = ?
                       )
                     )""",
                (tenant_id, tenant_id),
            ).fetchall()
            user_ids = [str(ax._g(u, "id")) for u in user_rows]
            user_map = {
                str(ax._g(u, "id")): {
                    "email": ax._g(u, "email"),
                    "full_name": ax._g(u, "full_name"),
                }
                for u in user_rows
            }
            if user_ids:
                placeholders = ",".join("?" * len(user_ids))
                # Mutating hospitality / billing-ish actions only
                audit_rows = wconn.execute(
                    f"""SELECT id, user_id, skill, action, description, request_id,
                               COALESCE(created_at, timestamp) AS ts
                        FROM audit_log
                        WHERE user_id IN ({placeholders})
                          AND skill IN ('hospitalityclaw', 'hospitality', 'erpclaw')
                          AND date(COALESCE(created_at, timestamp)) >= date(?)
                          AND date(COALESCE(created_at, timestamp)) <= date(?)
                          AND action NOT LIKE 'list-%'
                          AND action NOT LIKE 'get-%'
                          AND action NOT LIKE 'status%'
                        ORDER BY COALESCE(created_at, timestamp) DESC
                        LIMIT 500""",
                    (*user_ids, start.isoformat(), end.isoformat()),
                ).fetchall()
                for a in audit_rows:
                    uid = str(ax._g(a, "user_id") or "")
                    um = user_map.get(uid) or {}
                    activity.append({
                        "id": str(ax._g(a, "id")),
                        "user_id": uid,
                        "user_name": um.get("full_name") or um.get("email") or uid,
                        "user_email": um.get("email"),
                        "skill": ax._g(a, "skill"),
                        "action": ax._g(a, "action"),
                        "description": ax._g(a, "description"),
                        "created_at": ax._g(a, "ts"),
                    })
        finally:
            wconn.close()
    except Exception:
        activity = []

    # Attach names onto HK events when possible
    name_by_id = {a["user_id"]: a["user_name"] for a in activity}
    for e in hk_events:
        e["actor_name"] = name_by_id.get(str(e.get("actor_user_id") or ""), e.get("actor_user_id"))

    return {
        "status": "ok",
        "hotel": meta,
        "period": {"from_date": start.isoformat(), "to_date": end.isoformat()},
        "summary": {
            "activity": len(activity),
            "voids": len(voids),
            "hk_actions": len(hk_events),
        },
        "activity": activity,
        "voids": voids,
        "hk_actions": hk_events,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
