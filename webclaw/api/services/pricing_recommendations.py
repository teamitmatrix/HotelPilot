"""Rule-based (Pulse-style) pricing recommendations from occupancy + competitors."""
from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import db


def _erp():
    conn = db.get_skill_db("erpclaw") or db.get_skill_db("hospitalityclaw")
    if conn is None:
        raise RuntimeError("Hospitality database is not available")
    return conn


def _g(row, key, default=None):
    if row is None:
        return default
    try:
        if hasattr(row, "keys") and key in row.keys():
            return row[key]
    except Exception:
        pass
    try:
        return row[key]
    except Exception:
        return default


def _money(val) -> str:
    try:
        return str(Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    except Exception:
        return "0.00"


def _dec(val) -> Decimal:
    try:
        return Decimal(str(val or "0"))
    except Exception:
        return Decimal("0")


def ensure_schema(conn) -> None:
    try:
        from hospitalityclaw.init_db import init_db
        init_db(conn)
    except Exception:
        pass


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
    return str(_g(row, "id"))


def _base_rate(conn, tenant_id: str, hotel_id: str, room_type_id: str, day: str) -> Decimal:
    row = conn.execute(
        """SELECT nightly_rate FROM hospitalityclaw_rate_plan
           WHERE tenant_id = ? AND hotel_id = ? AND room_type_id = ?
             AND COALESCE(is_active,1) = 1
             AND (start_date IS NULL OR start_date <= ?)
             AND (end_date IS NULL OR end_date >= ?)
             AND COALESCE(code,'') NOT LIKE 'YLD-%'
           ORDER BY priority DESC, updated_at DESC LIMIT 1""",
        (tenant_id, hotel_id, room_type_id, day, day),
    ).fetchone()
    if row:
        return _dec(_g(row, "nightly_rate"))
    rt = conn.execute(
        "SELECT base_rate FROM hospitalityclaw_room_type WHERE id = ? AND tenant_id = ?",
        (room_type_id, tenant_id),
    ).fetchone()
    return _dec(_g(rt, "base_rate") if rt else 0)


def _occ_pct(conn, tenant_id: str, hotel_id: str, day: str) -> float:
    total = conn.execute(
        """SELECT COUNT(*) FROM hospitalityclaw_room
           WHERE tenant_id = ? AND hotel_id = ?
             AND status != 'out_of_order'""",
        (tenant_id, hotel_id),
    ).fetchone()[0]
    sold = conn.execute(
        """SELECT COUNT(*) FROM hospitalityclaw_reservation
           WHERE tenant_id = ? AND hotel_id = ?
             AND status NOT IN ('cancelled','no_show')
             AND check_in <= ? AND check_out > ?""",
        (tenant_id, hotel_id, day, day),
    ).fetchone()[0]
    total_n = int(total or 0)
    if total_n <= 0:
        return 0.0
    return round(100.0 * int(sold or 0) / total_n, 1)


def _competitor_avg(conn, tenant_id: str, hotel_id: str, day: str) -> Decimal | None:
    try:
        row = conn.execute(
            """SELECT AVG(CAST(nightly_rate AS REAL)) AS avg_rate
               FROM hospitalityclaw_competitor_rate_observation
               WHERE tenant_id = ? AND hotel_id = ? AND stay_date = ?""",
            (tenant_id, hotel_id, day),
        ).fetchone()
        if row and _g(row, "avg_rate") is not None:
            return _dec(_g(row, "avg_rate"))
    except Exception:
        pass
    return None


def generate_recommendations(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    horizon_days: int = 14,
) -> dict:
    """Generate pending recommendations from occupancy bands + competitor position."""
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        types = conn.execute(
            """SELECT id, name, code FROM hospitalityclaw_room_type
               WHERE tenant_id = ? AND hotel_id = ?
               ORDER BY name""",
            (tenant_id, hid),
        ).fetchall()
        today = date.today()
        created = []
        # Clear prior pending in horizon so regenerate is clean
        end = (today + timedelta(days=max(1, horizon_days) - 1)).isoformat()
        conn.execute(
            """DELETE FROM hospitalityclaw_pricing_recommendation
               WHERE tenant_id = ? AND hotel_id = ?
                 AND status = 'pending'
                 AND stay_date >= ? AND stay_date <= ?""",
            (tenant_id, hid, today.isoformat(), end),
        )
        for i in range(max(1, min(60, horizon_days))):
            day = (today + timedelta(days=i)).isoformat()
            occ = _occ_pct(conn, tenant_id, hid, day)
            comp_avg = _competitor_avg(conn, tenant_id, hid, day)
            for rt in types:
                rtid = str(_g(rt, "id"))
                current = _base_rate(conn, tenant_id, hid, rtid, day)
                if current <= 0:
                    continue
                adj = Decimal("0")
                reasons = [f"occupancy={occ}%"]
                if occ >= 90:
                    adj += Decimal("0.12")
                    reasons.append("high_demand_+12%")
                elif occ >= 75:
                    adj += Decimal("0.06")
                    reasons.append("strong_demand_+6%")
                elif occ <= 35:
                    adj -= Decimal("0.08")
                    reasons.append("soft_demand_-8%")
                elif occ <= 50:
                    adj -= Decimal("0.04")
                    reasons.append("moderate_soft_-4%")
                if comp_avg is not None and comp_avg > 0:
                    reasons.append(f"competitor_avg={_money(comp_avg)}")
                    if current < comp_avg * Decimal("0.92"):
                        adj += Decimal("0.04")
                        reasons.append("below_comp_+4%")
                    elif current > comp_avg * Decimal("1.12"):
                        adj -= Decimal("0.05")
                        reasons.append("above_comp_-5%")
                if adj == 0:
                    continue
                suggested = (current * (Decimal("1") + adj)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP,
                )
                conf = "high" if abs(adj) >= Decimal("0.08") else "medium"
                rid = str(uuid.uuid4())
                conn.execute(
                    """INSERT INTO hospitalityclaw_pricing_recommendation
                       (id, tenant_id, hotel_id, stay_date, room_type_id, room_type_name,
                        current_rate, suggested_rate, confidence, rationale_json, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                    (
                        rid, tenant_id, hid, day, rtid, _g(rt, "name"),
                        _money(current), _money(suggested), conf,
                        json.dumps({"reasons": reasons, "occupancy_pct": occ, "adjustment": str(adj)}),
                    ),
                )
                created.append(rid)
        conn.commit()
        return {"status": "ok", "created": len(created), "hotel_id": hid}
    finally:
        conn.close()


def list_recommendations(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    status: str | None = "pending",
    from_date: str | None = None,
    to_date: str | None = None,
    limit: int = 200,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT * FROM hospitalityclaw_pricing_recommendation
                 WHERE tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        if status:
            sql += " AND status = ?"
            params.append(status)
        if from_date:
            sql += " AND stay_date >= ?"
            params.append(from_date)
        if to_date:
            sql += " AND stay_date <= ?"
            params.append(to_date)
        sql += " ORDER BY stay_date, room_type_name LIMIT ?"
        params.append(max(1, min(500, int(limit))))
        rows = conn.execute(sql, params).fetchall()
        items = []
        for r in rows:
            rationale = {}
            try:
                rationale = json.loads(_g(r, "rationale_json") or "{}")
            except Exception:
                pass
            items.append({
                "id": str(_g(r, "id")),
                "hotel_id": _g(r, "hotel_id"),
                "stay_date": _g(r, "stay_date"),
                "room_type_id": _g(r, "room_type_id"),
                "room_type_name": _g(r, "room_type_name"),
                "current_rate": _money(_g(r, "current_rate")),
                "suggested_rate": _money(_g(r, "suggested_rate")),
                "confidence": _g(r, "confidence"),
                "status": _g(r, "status"),
                "rationale": rationale,
                "created_at": _g(r, "created_at"),
            })
        return {"status": "ok", "recommendations": items, "count": len(items)}
    finally:
        conn.close()


def apply_recommendation(tenant_id: str, recommendation_id: str) -> dict:
    """Materialize suggested rate as a YLD-* rate plan for that stay date."""
    from services.revenue import _upsert_yield_rate, ensure_schema as ensure_rev, YIELD_PRIORITY_BASE

    conn = _erp()
    try:
        ensure_schema(conn)
        ensure_rev(conn)
        row = conn.execute(
            """SELECT * FROM hospitalityclaw_pricing_recommendation
               WHERE id = ? AND tenant_id = ?""",
            (recommendation_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Recommendation not found")
        if str(_g(row, "status")) != "pending":
            raise ValueError(f"Cannot apply status '{_g(row, 'status')}'")
        rtid = str(_g(row, "room_type_id") or "")
        rt = conn.execute(
            "SELECT id, code, name FROM hospitalityclaw_room_type WHERE id = ? AND tenant_id = ?",
            (rtid, tenant_id),
        ).fetchone()
        if not rt:
            raise ValueError("Room type missing")
        code = str(_g(rt, "code") or _g(rt, "name") or "RT")[:12]
        day = str(_g(row, "stay_date"))
        plan_id = _upsert_yield_rate(
            conn, tenant_id, str(_g(row, "hotel_id")), rtid, code, day,
            _money(_g(row, "suggested_rate")),
            YIELD_PRIORITY_BASE + 20,
            "pricing_recommendation",
            recommendation_id,
        )
        conn.execute(
            """UPDATE hospitalityclaw_pricing_recommendation
               SET status = 'applied', applied_rate_plan_id = ?,
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (plan_id, recommendation_id),
        )
        conn.commit()
        return {"status": "ok", "recommendation_id": recommendation_id, "rate_plan_id": plan_id}
    finally:
        conn.close()


def dismiss_recommendation(tenant_id: str, recommendation_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        cur = conn.execute(
            """UPDATE hospitalityclaw_pricing_recommendation
               SET status = 'dismissed', updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ? AND status = 'pending'""",
            (recommendation_id, tenant_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Pending recommendation not found")
        conn.commit()
        return {"status": "ok", "recommendation_id": recommendation_id}
    finally:
        conn.close()
