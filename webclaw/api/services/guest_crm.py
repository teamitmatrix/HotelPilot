"""Guest CRM directory — history, preferences, companies, travel agents."""
from __future__ import annotations

import json
import uuid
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


def _prefs(raw) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _tier_for_stays(stays: int) -> str | None:
    if stays >= 10:
        return "platinum"
    if stays >= 5:
        return "gold"
    if stays >= 2:
        return "silver"
    return None


def _apply_loyalty_flags(conn, tenant_id: str, guest_id: str) -> dict:
    """Recompute is_repeat + suggested loyalty_tier from stay count; keep VIP/manual tier if higher."""
    stays = conn.execute(
        """SELECT COUNT(*) FROM hospitalityclaw_reservation
           WHERE tenant_id = ? AND guest_id = ?
             AND status NOT IN ('cancelled', 'no_show')""",
        (tenant_id, guest_id),
    ).fetchone()[0]
    stays_n = int(stays or 0)
    is_repeat = 1 if stays_n >= 2 else 0
    suggested = _tier_for_stays(stays_n)
    row = conn.execute(
        "SELECT tags, loyalty_tier FROM hospitalityclaw_guest WHERE id = ? AND tenant_id = ?",
        (guest_id, tenant_id),
    ).fetchone()
    tags = str(_g(row, "tags") or "")
    tag_parts = [t.strip() for t in tags.split(",") if t.strip()]
    if is_repeat and "repeat" not in {t.lower() for t in tag_parts}:
        tag_parts.append("repeat")
    elif not is_repeat:
        tag_parts = [t for t in tag_parts if t.lower() != "repeat"]
    current_tier = str(_g(row, "loyalty_tier") or "").strip().lower() or None
    rank = {"silver": 1, "gold": 2, "platinum": 3}
    if suggested and (not current_tier or rank.get(suggested, 0) >= rank.get(current_tier, 0)):
        new_tier = suggested
    else:
        new_tier = current_tier
    conn.execute(
        """UPDATE hospitalityclaw_guest
           SET is_repeat = ?, loyalty_tier = ?, tags = ?, updated_at = CURRENT_TIMESTAMP
           WHERE id = ? AND tenant_id = ?""",
        (is_repeat, new_tier, ", ".join(tag_parts) if tag_parts else None, guest_id, tenant_id),
    )
    return {
        "guest_id": guest_id,
        "lifetime_stays": stays_n,
        "is_repeat": bool(is_repeat),
        "loyalty_tier": new_tier,
    }


def refresh_loyalty_flags(tenant_id: str, guest_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        if guest_id:
            result = _apply_loyalty_flags(conn, tenant_id, guest_id)
            conn.commit()
            return {"status": "ok", "updated": [result]}
        rows = conn.execute(
            "SELECT id FROM hospitalityclaw_guest WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchall()
        updated = []
        for r in rows:
            updated.append(_apply_loyalty_flags(conn, tenant_id, str(_g(r, "id"))))
        conn.commit()
        return {"status": "ok", "updated": updated, "count": len(updated)}
    finally:
        conn.close()


def list_directory(
    tenant_id: str,
    *,
    search: str | None = None,
    company: str | None = None,
    vip_only: bool = False,
    repeat_only: bool = False,
    limit: int = 100,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_guest WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if search:
            like = f"%{search.strip()}%"
            sql += """ AND (
                first_name LIKE ? OR last_name LIKE ?
                OR COALESCE(email,'') LIKE ? OR COALESCE(phone,'') LIKE ?
                OR COALESCE(company_name,'') LIKE ?
                OR COALESCE(travel_agent,'') LIKE ?
            )"""
            params.extend([like, like, like, like, like, like])
        if company:
            sql += " AND COALESCE(company_name,'') LIKE ?"
            params.append(f"%{company}%")
        if vip_only:
            sql += " AND COALESCE(vip, 0) = 1"
        if repeat_only:
            # Stay-count OR flag/tag — bind LIKE pattern (raw '%…%' breaks Postgres %s adapt)
            sql += """ AND (
                COALESCE(is_repeat, 0) = 1
                OR LOWER(COALESCE(tags,'')) LIKE ?
                OR (
                    SELECT COUNT(*) FROM hospitalityclaw_reservation r
                    WHERE r.tenant_id = hospitalityclaw_guest.tenant_id
                      AND r.guest_id = hospitalityclaw_guest.id
                      AND r.status NOT IN ('cancelled', 'no_show')
                ) >= 2
            )"""
            params.append("%repeat%")
        sql += " ORDER BY last_name, first_name LIMIT ?"
        params.append(max(1, min(500, int(limit))))
        rows = conn.execute(sql, params).fetchall()
        guests = []
        for r in rows:
            gid = str(_g(r, "id"))
            stays = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_reservation
                   WHERE tenant_id = ? AND guest_id = ?
                     AND status NOT IN ('cancelled')""",
                (tenant_id, gid),
            ).fetchone()[0]
            guests.append({
                "id": gid,
                "first_name": _g(r, "first_name"),
                "last_name": _g(r, "last_name"),
                "email": _g(r, "email"),
                "phone": _g(r, "phone"),
                "nationality": _g(r, "nationality"),
                "company_name": _g(r, "company_name"),
                "travel_agent": _g(r, "travel_agent"),
                "market_segment": _g(r, "market_segment"),
                "vip": bool(int(_g(r, "vip") or 0)),
                "is_repeat": bool(int(_g(r, "is_repeat") or 0)) or int(stays or 0) >= 2,
                "loyalty_tier": _g(r, "loyalty_tier") or _tier_for_stays(int(stays or 0)),
                "tags": _g(r, "tags"),
                "preferences": _prefs(_g(r, "preferences_json")),
                "lifetime_stays": int(stays or 0),
            })
        return {"status": "ok", "guests": guests, "count": len(guests)}
    finally:
        conn.close()


def get_guest_profile(tenant_id: str, guest_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_guest WHERE id = ? AND tenant_id = ?",
            (guest_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Guest not found")
        stays = conn.execute(
            """SELECT r.id, r.check_in, r.check_out, r.status, r.rate, r.notes,
                      r.company_name, r.travel_agent, r.promo_code, r.booking_source,
                      rt.name AS room_type_name, rm.room_number,
                      f.id AS folio_id, f.balance AS folio_balance
               FROM hospitalityclaw_reservation r
               LEFT JOIN hospitalityclaw_room_type rt ON rt.id = r.room_type_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               LEFT JOIN hospitalityclaw_folio f ON f.reservation_id = r.id AND f.tenant_id = r.tenant_id
               WHERE r.tenant_id = ? AND r.guest_id = ?
               ORDER BY r.check_in DESC""",
            (tenant_id, guest_id),
        ).fetchall()
        lifetime_rev = Decimal("0")
        history = []
        for s in stays:
            try:
                from datetime import date
                cin = date.fromisoformat(str(_g(s, "check_in"))[:10])
                cout = date.fromisoformat(str(_g(s, "check_out"))[:10])
                nights = max(1, (cout - cin).days)
            except Exception:
                nights = 1
            rev = _dec(_g(s, "rate")) * Decimal(nights)
            if str(_g(s, "status")) not in ("cancelled", "no_show"):
                lifetime_rev += rev
            history.append({
                "reservation_id": str(_g(s, "id")),
                "check_in": _g(s, "check_in"),
                "check_out": _g(s, "check_out"),
                "status": _g(s, "status"),
                "rate": _money(_g(s, "rate")),
                "nights": nights,
                "revenue": _money(rev),
                "room_type": _g(s, "room_type_name"),
                "room_number": _g(s, "room_number"),
                "company_name": _g(s, "company_name"),
                "travel_agent": _g(s, "travel_agent"),
                "promo_code": _g(s, "promo_code"),
                "booking_source": _g(s, "booking_source"),
                "folio_id": _g(s, "folio_id"),
                "folio_balance": _money(_g(s, "folio_balance")),
            })
        return {
            "status": "ok",
            "guest": {
                "id": guest_id,
                "first_name": _g(row, "first_name"),
                "last_name": _g(row, "last_name"),
                "email": _g(row, "email"),
                "phone": _g(row, "phone"),
                "nationality": _g(row, "nationality"),
                "id_number": _g(row, "id_number"),
                "notes": _g(row, "notes"),
                "company_name": _g(row, "company_name"),
                "travel_agent": _g(row, "travel_agent"),
                "market_segment": _g(row, "market_segment"),
                "vip": bool(int(_g(row, "vip") or 0)),
                "is_repeat": bool(int(_g(row, "is_repeat") or 0)) or len(
                    [h for h in history if h["status"] not in ("cancelled", "no_show")]
                ) >= 2,
                "loyalty_tier": _g(row, "loyalty_tier") or _tier_for_stays(
                    len([h for h in history if h["status"] not in ("cancelled", "no_show")])
                ),
                "tags": _g(row, "tags"),
                "preferences": _prefs(_g(row, "preferences_json")),
            },
            "summary": {
                "lifetime_stays": len([h for h in history if h["status"] not in ("cancelled", "no_show")]),
                "lifetime_revenue": _money(lifetime_rev),
            },
            "stays": history,
        }
    finally:
        conn.close()


def update_guest_profile(tenant_id: str, guest_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT id FROM hospitalityclaw_guest WHERE id = ? AND tenant_id = ?",
            (guest_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Guest not found")
        fields = {}
        for key in (
            "first_name", "last_name", "email", "phone", "nationality",
            "id_number", "notes", "company_name", "travel_agent",
            "market_segment", "tags", "loyalty_tier",
        ):
            if key in body:
                fields[key] = body[key]
        if "vip" in body:
            fields["vip"] = 1 if body["vip"] else 0
        if "is_repeat" in body:
            fields["is_repeat"] = 1 if body["is_repeat"] else 0
        if "preferences" in body:
            prefs = body["preferences"]
            if isinstance(prefs, dict):
                fields["preferences_json"] = json.dumps(prefs)
            elif isinstance(prefs, str):
                fields["preferences_json"] = prefs
        if not fields:
            raise ValueError("No fields to update")
        sets = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(
            f"""UPDATE hospitalityclaw_guest
               SET {sets}, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (*fields.values(), guest_id, tenant_id),
        )
        conn.commit()
        return get_guest_profile(tenant_id, guest_id)
    finally:
        conn.close()
