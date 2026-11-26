"""Competitor properties and rate shopping observations."""
from __future__ import annotations

import uuid
from datetime import date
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


def list_competitors(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_competitor_property WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        sql += " ORDER BY name"
        return [
            {
                "id": str(_g(r, "id")),
                "hotel_id": str(_g(r, "hotel_id")),
                "name": str(_g(r, "name") or ""),
                "market_segment": _g(r, "market_segment"),
                "url": _g(r, "url"),
                "notes": _g(r, "notes"),
                "is_active": bool(int(_g(r, "is_active") or 0)),
            }
            for r in conn.execute(sql, params).fetchall()
        ]
    finally:
        conn.close()


def upsert_competitor(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = body.get("hotel_id") or _hotel_id(conn, tenant_id)
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("name is required")
        cid = body.get("id") or str(uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_competitor_property WHERE id = ? AND tenant_id = ?",
            (cid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_competitor_property
                   SET name = ?, market_segment = ?, url = ?, notes = ?,
                       is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (
                    name, body.get("market_segment"), body.get("url"), body.get("notes"),
                    0 if body.get("is_active") is False else 1, cid, tenant_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_competitor_property
                   (id, tenant_id, hotel_id, name, market_segment, url, notes, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                (cid, tenant_id, hid, name, body.get("market_segment"), body.get("url"), body.get("notes")),
            )
        conn.commit()
        items = [c for c in list_competitors(tenant_id, hid) if c["id"] == cid]
        return {"status": "ok", "competitor": items[0] if items else {"id": cid, "name": name}}
    finally:
        conn.close()


def add_observation(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = body.get("hotel_id") or _hotel_id(conn, tenant_id)
        competitor_id = body.get("competitor_id")
        if not competitor_id:
            raise ValueError("competitor_id is required")
        rate = _dec(body.get("nightly_rate"))
        if rate <= 0:
            raise ValueError("nightly_rate must be positive")
        stay_date = str(body.get("stay_date") or date.today().isoformat())[:10]
        oid = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_competitor_rate_observation
               (id, tenant_id, hotel_id, competitor_id, stay_date, room_type_label,
                channel, currency, nightly_rate, source, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                oid, tenant_id, hid, competitor_id, stay_date,
                body.get("room_type_label"), body.get("channel") or "web",
                body.get("currency"), _money(rate),
                body.get("source") or "manual", body.get("notes"),
            ),
        )
        conn.commit()
        return {"status": "ok", "id": oid}
    finally:
        conn.close()


def shopping_report(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    hotel_id: str | None = None,
) -> dict:
    """Competitor rate shopping vs own baseline ADR."""
    today = date.today()
    start = date.fromisoformat(from_date) if from_date else today
    end = date.fromisoformat(to_date) if to_date else today + __import__("datetime").timedelta(days=7)
    if end < start:
        raise ValueError("to_date must be on or after from_date")
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = hotel_id or _hotel_id(conn, tenant_id)
        meta = conn.execute(
            "SELECT id, name, currency FROM hospitalityclaw_hotel WHERE id = ? AND tenant_id = ?",
            (hid, tenant_id),
        ).fetchone()
        hotel = {
            "hotel_id": hid,
            "name": _g(meta, "name") if meta else None,
            "currency": _g(meta, "currency") if meta else "USD",
        }
        rows = conn.execute(
            """SELECT o.stay_date, o.nightly_rate, o.room_type_label, o.channel,
                      c.name AS competitor_name, c.id AS competitor_id
               FROM hospitalityclaw_competitor_rate_observation o
               JOIN hospitalityclaw_competitor_property c ON c.id = o.competitor_id
               WHERE o.tenant_id = ? AND o.hotel_id = ?
                 AND o.stay_date >= ? AND o.stay_date <= ?
               ORDER BY o.stay_date, c.name""",
            (tenant_id, hid, start.isoformat(), end.isoformat()),
        ).fetchall()

        by_date: dict[str, dict[str, Any]] = {}
        by_comp: dict[str, dict[str, Any]] = {}
        observations = []
        for r in rows:
            day = str(_g(r, "stay_date"))
            rate = _dec(_g(r, "nightly_rate"))
            cname = str(_g(r, "competitor_name") or "Competitor")
            cid = str(_g(r, "competitor_id"))
            observations.append({
                "stay_date": day,
                "competitor_id": cid,
                "competitor_name": cname,
                "room_type_label": _g(r, "room_type_label"),
                "channel": _g(r, "channel"),
                "nightly_rate": _money(rate),
            })
            slot = by_date.setdefault(day, {"stay_date": day, "count": 0, "sum": Decimal("0"), "min": None, "max": None})
            slot["count"] += 1
            slot["sum"] += rate
            slot["min"] = rate if slot["min"] is None else min(slot["min"], rate)
            slot["max"] = rate if slot["max"] is None else max(slot["max"], rate)
            cslot = by_comp.setdefault(cid, {"competitor_id": cid, "name": cname, "count": 0, "sum": Decimal("0")})
            cslot["count"] += 1
            cslot["sum"] += rate

        # Own rates for comparison: avg base rate across room types for each day
        own_by_date = []
        for day, slot in sorted(by_date.items()):
            own_row = conn.execute(
                """SELECT AVG(CAST(nightly_rate AS REAL)) AS avg_rate
                   FROM hospitalityclaw_rate_plan
                   WHERE tenant_id = ? AND hotel_id = ?
                     AND COALESCE(is_active,1) = 1
                     AND (start_date IS NULL OR start_date <= ?)
                     AND (end_date IS NULL OR end_date >= ?)
                     AND COALESCE(code,'') NOT LIKE 'YLD-%'""",
                (tenant_id, hid, day, day),
            ).fetchone()
            own_avg = _dec(_g(own_row, "avg_rate") if own_row else 0)
            comp_avg = slot["sum"] / Decimal(slot["count"]) if slot["count"] else Decimal("0")
            own_by_date.append({
                "stay_date": day,
                "competitor_avg": _money(comp_avg),
                "competitor_min": _money(slot["min"] or 0),
                "competitor_max": _money(slot["max"] or 0),
                "observation_count": slot["count"],
                "own_avg": _money(own_avg),
                "parity_gap": _money(own_avg - comp_avg) if own_avg > 0 and comp_avg > 0 else None,
            })

        competitors = [
            {
                "competitor_id": s["competitor_id"],
                "name": s["name"],
                "observations": s["count"],
                "avg_rate": _money(s["sum"] / Decimal(s["count"]) if s["count"] else 0),
            }
            for s in sorted(by_comp.values(), key=lambda x: x["name"])
        ]

        return {
            "hotel": hotel,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "observation_count": len(observations),
                "competitor_count": len(competitors),
                "days_covered": len(own_by_date),
            },
            "by_date": own_by_date,
            "by_competitor": competitors,
            "observations": observations[:500],
        }
    finally:
        conn.close()
