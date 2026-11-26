"""P3 hospitality reports — department P&L, reputation, staff, energy, long-stay."""
from __future__ import annotations

import uuid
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


def _resolve_range(from_date: str | None, to_date: str | None) -> tuple[date, date]:
    today = date.today()
    start = date.fromisoformat(from_date) if from_date else today.replace(day=1)
    end = date.fromisoformat(to_date) if to_date else today
    if end < start:
        raise ValueError("to_date must be on or after from_date")
    return start, end


def department_pnl(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """GL actuals rolled up by cost center / department for the period."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        meta = ax._hotel_meta(conn, tenant_id)
        try:
            conn.execute("SELECT 1 FROM gl_entry LIMIT 1").fetchone()
        except Exception:
            return {
                "hotel": meta,
                "available": False,
                "message": "General ledger not available in this database.",
                "from_date": start.isoformat(),
                "to_date": end.isoformat(),
                "summary": {"debit_total": "0.00", "credit_total": "0.00", "net_total": "0.00"},
                "departments": [],
            }

        rows = []
        try:
            rows = conn.execute(
                """SELECT COALESCE(cc.id, '') AS cost_center_id,
                          COALESCE(cc.name, 'Unassigned') AS cost_center_code,
                          COALESCE(cc.name, 'Unassigned') AS cost_center_name,
                          COALESCE(SUM(CAST(g.debit AS REAL)), 0) AS debit_sum,
                          COALESCE(SUM(CAST(g.credit AS REAL)), 0) AS credit_sum
                   FROM gl_entry g
                   JOIN account a ON a.id = g.account_id
                   LEFT JOIN cost_center cc ON cc.id = g.cost_center_id
                   WHERE a.company_id = ?
                     AND COALESCE(g.is_cancelled, 0) = 0
                     AND date(g.posting_date) >= date(?)
                     AND date(g.posting_date) <= date(?)
                   GROUP BY COALESCE(cc.id, ''), COALESCE(cc.name, 'Unassigned')
                   ORDER BY cost_center_name""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            # Fallback without cost_center join
            try:
                rows = conn.execute(
                    """SELECT '' AS cost_center_id, '' AS cost_center_code,
                              'Unassigned' AS cost_center_name,
                              COALESCE(SUM(CAST(g.debit AS REAL)), 0) AS debit_sum,
                              COALESCE(SUM(CAST(g.credit AS REAL)), 0) AS credit_sum
                       FROM gl_entry g
                       JOIN account a ON a.id = g.account_id
                       WHERE a.company_id = ?
                         AND COALESCE(g.is_cancelled, 0) = 0
                         AND date(g.posting_date) >= date(?)
                         AND date(g.posting_date) <= date(?)""",
                    (tenant_id, start.isoformat(), end.isoformat()),
                ).fetchall()
            except Exception:
                rows = []

        departments = []
        deb_tot = Decimal("0")
        cred_tot = Decimal("0")
        for r in rows:
            deb = _dec(ax._g(r, "debit_sum"))
            cred = _dec(ax._g(r, "credit_sum"))
            net = deb - cred
            deb_tot += deb
            cred_tot += cred
            departments.append({
                "cost_center_id": ax._g(r, "cost_center_id") or None,
                "code": ax._g(r, "cost_center_code") or None,
                "name": ax._g(r, "cost_center_name") or "Unassigned",
                "debit": _money(deb),
                "credit": _money(cred),
                "net": _money(net),
            })

        return {
            "hotel": meta,
            "available": True,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "debit_total": _money(deb_tot),
                "credit_total": _money(cred_tot),
                "net_total": _money(deb_tot - cred_tot),
                "department_count": len(departments),
            },
            "departments": departments,
        }
    finally:
        conn.close()


def reputation_score_trends(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Daily avg rating / volume / response rate and by-provider breakdown."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        try:
            rows = conn.execute(
                """SELECT rating, max_rating, provider, status,
                          COALESCE(reviewed_at, created_at) AS reviewed_at,
                          responded_at
                   FROM hospitalityclaw_review
                   WHERE tenant_id = ?
                     AND date(COALESCE(reviewed_at, created_at)) >= date(?)
                     AND date(COALESCE(reviewed_at, created_at)) <= date(?)
                   ORDER BY COALESCE(reviewed_at, created_at)""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            rows = []

        by_day: dict[str, dict[str, Any]] = {}
        by_provider: dict[str, dict[str, Any]] = {}
        total = 0
        rating_sum = Decimal("0")
        responded = 0
        for r in rows:
            total += 1
            rating = _dec(ax._g(r, "rating"))
            rating_sum += rating
            if ax._g(r, "responded_at") or str(ax._g(r, "status")) == "responded":
                responded += 1
            day = str(ax._g(r, "reviewed_at") or "")[:10]
            if day:
                slot = by_day.setdefault(day, {"stay_date": day, "count": 0, "sum": Decimal("0"), "responded": 0})
                slot["count"] += 1
                slot["sum"] += rating
                if ax._g(r, "responded_at") or str(ax._g(r, "status")) == "responded":
                    slot["responded"] += 1
            provider = str(ax._g(r, "provider") or "manual")
            pslot = by_provider.setdefault(
                provider, {"provider": provider, "count": 0, "sum": Decimal("0"), "responded": 0},
            )
            pslot["count"] += 1
            pslot["sum"] += rating
            if ax._g(r, "responded_at") or str(ax._g(r, "status")) == "responded":
                pslot["responded"] += 1

        trends = []
        for day, slot in sorted(by_day.items()):
            avg = slot["sum"] / Decimal(slot["count"]) if slot["count"] else Decimal("0")
            trends.append({
                "date": day,
                "review_count": slot["count"],
                "avg_rating": _money(avg),
                "responded_count": slot["responded"],
                "response_rate": round((slot["responded"] / slot["count"]) * 100, 1) if slot["count"] else 0,
            })

        providers = []
        for p in sorted(by_provider.values(), key=lambda x: x["provider"]):
            avg = p["sum"] / Decimal(p["count"]) if p["count"] else Decimal("0")
            providers.append({
                "provider": p["provider"],
                "review_count": p["count"],
                "avg_rating": _money(avg),
                "responded_count": p["responded"],
                "response_rate": round((p["responded"] / p["count"]) * 100, 1) if p["count"] else 0,
            })

        avg_all = rating_sum / Decimal(total) if total else Decimal("0")
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "review_count": total,
                "avg_rating": _money(avg_all),
                "responded_count": responded,
                "response_rate": round((responded / total) * 100, 1) if total else 0,
                "provider_count": len(providers),
                "days_covered": len(trends),
            },
            "by_date": trends,
            "by_provider": providers,
        }
    finally:
        conn.close()


def staff_productivity_labor_vs_occupancy(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """HK cleans attributed to staff vs daily occupancy (no payroll clocks)."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        available = ax._available_rooms(conn, tenant_id)

        # Daily occupancy
        by_date = []
        day = start
        while day <= end:
            sold = ax._sold_on_night(conn, tenant_id, day)
            occ = (float(sold) / float(available) * 100.0) if available else 0.0
            by_date.append({
                "date": day.isoformat(),
                "sold": sold,
                "available": available,
                "occupancy_pct": round(occ, 1),
                "cleans": 0,
            })
            day += timedelta(days=1)
        day_index = {r["date"]: r for r in by_date}

        events = []
        try:
            events = conn.execute(
                """SELECT e.room_id, e.from_status, e.to_status, e.actor_user_id, e.created_at,
                          rm.room_number, rm.hk_assignee_id
                   FROM hospitalityclaw_room_status_event e
                   LEFT JOIN hospitalityclaw_room rm
                     ON rm.id = e.room_id AND rm.tenant_id = e.tenant_id
                   WHERE e.tenant_id = ?
                     AND date(e.created_at) >= date(?) AND date(e.created_at) <= date(?)
                   ORDER BY e.created_at ASC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            events = []

        by_staff: dict[str, dict[str, Any]] = {}
        total_cleans = 0
        for e in events:
            to_s = str(ax._g(e, "to_status") or "")
            from_s = str(ax._g(e, "from_status") or "")
            is_clean = to_s == "vacant" and from_s in ("dirty", "out_of_order", "occupied")
            if not is_clean:
                continue
            total_cleans += 1
            day_key = str(ax._g(e, "created_at") or "")[:10]
            if day_key in day_index:
                day_index[day_key]["cleans"] += 1
            staff_id = str(ax._g(e, "actor_user_id") or ax._g(e, "hk_assignee_id") or "unassigned")
            slot = by_staff.setdefault(
                staff_id,
                {"staff_id": staff_id, "cleans": 0, "rooms": set()},
            )
            slot["cleans"] += 1
            rid = ax._g(e, "room_id")
            if rid:
                slot["rooms"].add(str(rid))

        # Resolve staff names from web DB when possible
        names: dict[str, str] = {}
        try:
            import db as _db
            web = _db.get_connection()
            ids = [s for s in by_staff.keys() if s != "unassigned"]
            if ids and web is not None:
                ph = ",".join("?" for _ in ids)
                for u in web.execute(
                    f"SELECT id, full_name, email FROM webclaw_user WHERE id IN ({ph})",
                    ids,
                ).fetchall():
                    uid = str(ax._g(u, "id"))
                    names[uid] = str(ax._g(u, "full_name") or ax._g(u, "email") or uid)
        except Exception:
            names = {}

        staff_rows = []
        for s in sorted(by_staff.values(), key=lambda x: (-x["cleans"], x["staff_id"])):
            sid = s["staff_id"]
            staff_rows.append({
                "staff_id": sid,
                "staff_name": names.get(sid, "Unassigned" if sid == "unassigned" else sid),
                "cleans": s["cleans"],
                "unique_rooms": len(s["rooms"]),
            })

        avg_occ = (
            sum(r["occupancy_pct"] for r in by_date) / len(by_date) if by_date else 0.0
        )
        avg_sold = (
            sum(r["sold"] for r in by_date) / len(by_date) if by_date else 0.0
        )
        cleans_per_occ = (total_cleans / avg_sold) if avg_sold else 0.0

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "total_cleans": total_cleans,
                "staff_count": len([s for s in staff_rows if s["staff_id"] != "unassigned"]),
                "avg_occupancy_pct": round(avg_occ, 1),
                "avg_sold_rooms": round(avg_sold, 1),
                "cleans_per_occupied_room": round(cleans_per_occ, 2),
                "available_rooms": available,
            },
            "by_date": by_date,
            "by_staff": staff_rows,
        }
    finally:
        conn.close()


def _hotel_id(conn, tenant_id: str, hotel_id: str | None = None) -> str:
    if hotel_id:
        return hotel_id
    row = conn.execute(
        """SELECT id FROM hospitalityclaw_hotel
           WHERE tenant_id = ? ORDER BY created_at ASC LIMIT 1""",
        (tenant_id,),
    ).fetchone()
    if not row:
        raise ValueError("Hotel not found")
    return str(ax._g(row, "id"))


def _nights(check_in, check_out) -> int:
    try:
        cin = date.fromisoformat(str(check_in)[:10])
        cout = date.fromisoformat(str(check_out)[:10])
        return max(1, (cout - cin).days)
    except Exception:
        return 1


def _overlap_nights(check_in, check_out, start: date, end: date) -> int:
    try:
        cin = date.fromisoformat(str(check_in)[:10])
        cout = date.fromisoformat(str(check_out)[:10])
    except Exception:
        return 0
    left = max(cin, start)
    right = min(cout, end + timedelta(days=1))
    if right <= left:
        return 0
    return (right - left).days


def list_energy_readings(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    hotel_id: str | None = None,
) -> dict:
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_energy_reading
               WHERE tenant_id = ? AND hotel_id = ?
                 AND reading_date >= ? AND reading_date <= ?
               ORDER BY reading_date DESC, meter_type""",
            (tenant_id, hid, start.isoformat(), end.isoformat()),
        ).fetchall()
        return {
            "status": "ok",
            "hotel_id": hid,
            "readings": [
                {
                    "id": str(ax._g(r, "id")),
                    "reading_date": ax._g(r, "reading_date"),
                    "meter_type": ax._g(r, "meter_type"),
                    "quantity": ax._g(r, "quantity"),
                    "unit": ax._g(r, "unit"),
                    "cost": _money(ax._g(r, "cost")),
                    "notes": ax._g(r, "notes"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def upsert_energy_reading(tenant_id: str, body: dict) -> dict:
    reading_date = str(body.get("reading_date") or "").strip()[:10]
    if not reading_date:
        raise ValueError("reading_date is required")
    meter_type = str(body.get("meter_type") or "electricity").strip().lower()
    if meter_type not in ("electricity", "water", "gas", "other"):
        raise ValueError("meter_type must be electricity, water, gas, or other")
    unit = str(body.get("unit") or ("kWh" if meter_type == "electricity" else "unit")).strip() or "unit"
    quantity = _dec(body.get("quantity"))
    cost = _dec(body.get("cost"))
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        rid = str(body.get("id") or uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_energy_reading WHERE id = ? AND tenant_id = ?",
            (rid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_energy_reading
                   SET reading_date = ?, meter_type = ?, quantity = ?, unit = ?, cost = ?,
                       notes = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (
                    reading_date, meter_type, str(quantity), unit, _money(cost),
                    body.get("notes"), rid,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_energy_reading
                   (id, tenant_id, hotel_id, reading_date, meter_type, quantity, unit, cost, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    rid, tenant_id, hid, reading_date, meter_type,
                    str(quantity), unit, _money(cost), body.get("notes"),
                ),
            )
        conn.commit()
        return {"status": "ok", "id": rid}
    finally:
        conn.close()


def delete_energy_reading(tenant_id: str, reading_id: str) -> dict:
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        conn.execute(
            "DELETE FROM hospitalityclaw_energy_reading WHERE id = ? AND tenant_id = ?",
            (reading_id, tenant_id),
        )
        conn.commit()
        return {"status": "ok"}
    finally:
        conn.close()


def energy_cost_per_occupied_room(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Utility cost and usage vs occupied room nights (manual meter readings)."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        occupied_nights = 0
        day = start
        while day <= end:
            occupied_nights += ax._sold_on_night(conn, tenant_id, day)
            day += timedelta(days=1)

        readings = []
        try:
            readings = conn.execute(
                """SELECT reading_date, meter_type, quantity, unit, cost
                   FROM hospitalityclaw_energy_reading
                   WHERE tenant_id = ?
                     AND reading_date >= ? AND reading_date <= ?
                   ORDER BY reading_date, meter_type""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
        except Exception:
            readings = []

        by_meter: dict[str, dict[str, Any]] = {}
        by_date: dict[str, dict[str, Any]] = {}
        total_cost = Decimal("0")
        total_qty = Decimal("0")
        for r in readings:
            mtype = str(ax._g(r, "meter_type") or "other")
            cost = _dec(ax._g(r, "cost"))
            qty = _dec(ax._g(r, "quantity"))
            day_key = str(ax._g(r, "reading_date") or "")[:10]
            total_cost += cost
            total_qty += qty
            mslot = by_meter.setdefault(
                mtype,
                {"meter_type": mtype, "cost": Decimal("0"), "quantity": Decimal("0"), "unit": ax._g(r, "unit") or "unit", "readings": 0},
            )
            mslot["cost"] += cost
            mslot["quantity"] += qty
            mslot["readings"] += 1
            if ax._g(r, "unit"):
                mslot["unit"] = ax._g(r, "unit")
            dslot = by_date.setdefault(
                day_key,
                {"date": day_key, "cost": Decimal("0"), "quantity": Decimal("0"), "occupied": 0},
            )
            dslot["cost"] += cost
            dslot["quantity"] += qty

        for dkey, dslot in by_date.items():
            try:
                dslot["occupied"] = ax._sold_on_night(conn, tenant_id, date.fromisoformat(dkey))
            except Exception:
                dslot["occupied"] = 0

        meter_rows = []
        for m in sorted(by_meter.values(), key=lambda x: x["meter_type"]):
            cost = m["cost"]
            meter_rows.append({
                "meter_type": m["meter_type"],
                "readings": m["readings"],
                "quantity": str(m["quantity"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "unit": m["unit"],
                "cost": _money(cost),
                "cost_per_occupied_room": _money(cost / Decimal(occupied_nights)) if occupied_nights else None,
            })

        date_rows = []
        for d in sorted(by_date.values(), key=lambda x: x["date"]):
            occ = int(d["occupied"] or 0)
            cost = d["cost"]
            date_rows.append({
                "date": d["date"],
                "occupied": occ,
                "quantity": str(d["quantity"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "cost": _money(cost),
                "cost_per_occupied_room": _money(cost / Decimal(occ)) if occ else None,
            })

        # Also try GL utility-like accounts as optional enrichment (no hard dependency)
        gl_utility_cost = None
        try:
            row = conn.execute(
                """SELECT COALESCE(SUM(CAST(g.debit AS REAL) - CAST(g.credit AS REAL)), 0) AS amt
                   FROM gl_entry g
                   LEFT JOIN account a ON a.id = g.account_id
                   WHERE g.company_id = ?
                     AND COALESCE(g.is_cancelled, 0) = 0
                     AND date(g.posting_date) >= date(?)
                     AND date(g.posting_date) <= date(?)
                     AND (
                       lower(COALESCE(a.name,'')) LIKE '%utilit%'
                       OR lower(COALESCE(a.name,'')) LIKE '%electric%'
                       OR lower(COALESCE(a.name,'')) LIKE '%energy%'
                       OR lower(COALESCE(a.name,'')) LIKE '%water%'
                       OR lower(COALESCE(a.name,'')) LIKE '%gas%'
                     )""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchone()
            gl_utility_cost = _money(ax._g(row, "amt") if row else 0)
        except Exception:
            gl_utility_cost = None

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "available": True,
            "summary": {
                "occupied_room_nights": occupied_nights,
                "reading_count": len(readings),
                "total_cost": _money(total_cost),
                "total_quantity": str(total_qty.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "cost_per_occupied_room": _money(total_cost / Decimal(occupied_nights)) if occupied_nights else None,
                "gl_utility_cost": gl_utility_cost,
                "has_readings": len(readings) > 0,
            },
            "by_meter": meter_rows,
            "by_date": date_rows,
            "message": None if readings else "No energy readings in range. Add meter readings below.",
        }
    finally:
        conn.close()


def long_stay_performance(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Weekly / monthly (long-stay) vs short-stay production for overlapping stays."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        res_cols = set()
        try:
            res_cols = {
                str(r[1]) if not hasattr(r, "keys") else str(r["name"])
                for r in conn.execute("PRAGMA table_info(hospitalityclaw_reservation)").fetchall()
            }
        except Exception:
            res_cols = set()
        if "rate_plan_id" in res_cols:
            rows = conn.execute(
                """SELECT r.id, r.check_in, r.check_out, r.rate, r.status, r.rate_plan_id,
                          rp.code AS rate_plan_code, rp.name AS rate_plan_name,
                          rp.charge_basis
                   FROM hospitalityclaw_reservation r
                   LEFT JOIN hospitalityclaw_rate_plan rp ON rp.id = r.rate_plan_id
                   WHERE r.tenant_id = ?
                     AND r.status NOT IN ('cancelled', 'no_show')
                     AND r.check_in < ? AND r.check_out > ?""",
                (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT id, check_in, check_out, rate, status
                   FROM hospitalityclaw_reservation
                   WHERE tenant_id = ?
                     AND status NOT IN ('cancelled', 'no_show')
                     AND check_in < ? AND check_out > ?""",
                (tenant_id, (end + timedelta(days=1)).isoformat(), start.isoformat()),
            ).fetchall()

        def bucket_for(los: int, basis: str | None) -> str:
            b = (basis or "").lower()
            if b == "monthly" or los >= 28:
                return "monthly"
            if b == "weekly" or los >= 7:
                return "weekly"
            return "short_stay"

        labels = {
            "short_stay": "Short stay (<7 nights)",
            "weekly": "Weekly / extended (7–27)",
            "monthly": "Monthly / long-stay (28+)",
        }
        buckets: dict[str, dict[str, Any]] = {
            k: {"key": k, "label": labels[k], "bookings": 0, "room_nights": 0, "revenue": Decimal("0")}
            for k in ("short_stay", "weekly", "monthly")
        }
        by_basis: dict[str, dict[str, Any]] = {}
        detail = []

        for row in rows:
            los = _nights(ax._g(row, "check_in"), ax._g(row, "check_out"))
            overlap = _overlap_nights(ax._g(row, "check_in"), ax._g(row, "check_out"), start, end)
            if overlap <= 0:
                continue
            basis = None
            try:
                basis = ax._g(row, "charge_basis")
            except Exception:
                basis = None
            key = bucket_for(los, str(basis) if basis else None)
            rate = _dec(ax._g(row, "rate"))
            rev = rate * Decimal(overlap)
            slot = buckets[key]
            slot["bookings"] += 1
            slot["room_nights"] += overlap
            slot["revenue"] += rev

            basis_key = str(basis or "nightly")
            bslot = by_basis.setdefault(
                basis_key,
                {"charge_basis": basis_key, "bookings": 0, "room_nights": 0, "revenue": Decimal("0")},
            )
            bslot["bookings"] += 1
            bslot["room_nights"] += overlap
            bslot["revenue"] += rev

            if key in ("weekly", "monthly"):
                detail.append({
                    "reservation_id": str(ax._g(row, "id")),
                    "check_in": ax._g(row, "check_in"),
                    "check_out": ax._g(row, "check_out"),
                    "los": los,
                    "overlap_nights": overlap,
                    "segment": key,
                    "charge_basis": basis_key,
                    "rate_plan": ax._g(row, "rate_plan_code") or ax._g(row, "rate_plan_name"),
                    "nightly_rate": _money(rate),
                    "revenue": _money(rev),
                })

        segment_rows = []
        total_rn = 0
        total_rev = Decimal("0")
        total_bk = 0
        for k in ("short_stay", "weekly", "monthly"):
            s = buckets[k]
            rn = int(s["room_nights"])
            rev = s["revenue"]
            total_rn += rn
            total_rev += rev
            total_bk += int(s["bookings"])
            segment_rows.append({
                "key": k,
                "label": s["label"],
                "bookings": s["bookings"],
                "room_nights": rn,
                "revenue": _money(rev),
                "adr": _money(rev / Decimal(rn)) if rn else "0.00",
                "share_pct": round((rn / total_rn * 100) if total_rn else 0, 1),
            })
        # Fix share_pct after totals known
        for row in segment_rows:
            rn = int(row["room_nights"])
            row["share_pct"] = round((rn / total_rn * 100) if total_rn else 0, 1)

        basis_rows = []
        for b in sorted(by_basis.values(), key=lambda x: x["charge_basis"]):
            rn = int(b["room_nights"])
            rev = b["revenue"]
            basis_rows.append({
                "charge_basis": b["charge_basis"],
                "bookings": b["bookings"],
                "room_nights": rn,
                "revenue": _money(rev),
                "adr": _money(rev / Decimal(rn)) if rn else "0.00",
            })

        long_rn = buckets["weekly"]["room_nights"] + buckets["monthly"]["room_nights"]
        long_rev = buckets["weekly"]["revenue"] + buckets["monthly"]["revenue"]

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "bookings": total_bk,
                "room_nights": total_rn,
                "revenue": _money(total_rev),
                "adr": _money(total_rev / Decimal(total_rn)) if total_rn else "0.00",
                "long_stay_bookings": buckets["weekly"]["bookings"] + buckets["monthly"]["bookings"],
                "long_stay_room_nights": long_rn,
                "long_stay_revenue": _money(long_rev),
                "long_stay_share_pct": round((long_rn / total_rn * 100) if total_rn else 0, 1),
            },
            "by_segment": segment_rows,
            "by_charge_basis": basis_rows,
            "long_stay_stays": detail[:200],
        }
    finally:
        conn.close()
