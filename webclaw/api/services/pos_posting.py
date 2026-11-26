"""Light POS / outlet posting — F&B and other charges onto in-house folios."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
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


def _hotel_id(conn, tenant_id: str) -> str:
    row = conn.execute(
        """SELECT id FROM hospitalityclaw_hotel
           WHERE tenant_id = ? ORDER BY created_at ASC LIMIT 1""",
        (tenant_id,),
    ).fetchone()
    if not row:
        raise ValueError("Hotel not found")
    return str(_g(row, "id"))


def list_outlets(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_outlet WHERE tenant_id = ?"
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
                "code": _g(r, "code"),
                "default_charge_type": str(_g(r, "default_charge_type") or "fnb"),
                "is_active": bool(int(_g(r, "is_active") or 0)),
            }
            for r in conn.execute(sql, params).fetchall()
        ]
    finally:
        conn.close()


def upsert_outlet(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel_id = body.get("hotel_id") or _hotel_id(conn, tenant_id)
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("Outlet name is required")
        charge_type = str(body.get("default_charge_type") or "fnb")
        if charge_type not in ("fnb", "other", "room"):
            raise ValueError("Invalid charge type")
        oid = body.get("id") or str(uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_outlet WHERE id = ? AND tenant_id = ?",
            (oid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_outlet
                   SET name = ?, code = ?, default_charge_type = ?,
                       is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (
                    name,
                    body.get("code"),
                    charge_type,
                    0 if body.get("is_active") is False else 1,
                    oid, tenant_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_outlet
                   (id, tenant_id, hotel_id, name, code, default_charge_type, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, 1)""",
                (oid, tenant_id, hotel_id, name, body.get("code"), charge_type),
            )
        conn.commit()
        rows = [o for o in list_outlets(tenant_id, hotel_id) if o["id"] == oid]
        return {"status": "ok", "outlet": rows[0] if rows else {"id": oid, "name": name}}
    finally:
        conn.close()


def find_in_house_folio(
    tenant_id: str,
    *,
    room_number: str | None = None,
    folio_id: str | None = None,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        if folio_id:
            row = conn.execute(
                """SELECT f.id AS folio_id, f.balance, f.status AS folio_status,
                          r.id AS reservation_id, r.status AS reservation_status,
                          rm.room_number,
                          TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
                   FROM hospitalityclaw_folio f
                   LEFT JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                   LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                   LEFT JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                   WHERE f.id = ? AND f.tenant_id = ?""",
                (folio_id, tenant_id),
            ).fetchone()
            if not row:
                raise ValueError("Folio not found")
            return {
                "folio_id": str(_g(row, "folio_id")),
                "balance": _money(_g(row, "balance")),
                "folio_status": _g(row, "folio_status"),
                "reservation_id": _g(row, "reservation_id"),
                "reservation_status": _g(row, "reservation_status"),
                "room_number": _g(row, "room_number"),
                "guest_name": _g(row, "guest_name"),
            }
        if not room_number:
            raise ValueError("room_number or folio_id is required")
        rn = str(room_number).strip()
        row = conn.execute(
            """SELECT f.id AS folio_id, f.balance, f.status AS folio_status,
                      r.id AS reservation_id, r.status AS reservation_status,
                      rm.room_number,
                      TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
               FROM hospitalityclaw_reservation r
               JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               JOIN hospitalityclaw_folio f ON f.reservation_id = r.id AND f.tenant_id = r.tenant_id
               LEFT JOIN hospitalityclaw_guest g ON g.id = r.guest_id
               WHERE r.tenant_id = ?
                 AND r.status = 'checked_in'
                 AND f.status = 'open'
                 AND LOWER(rm.room_number) = LOWER(?)
               LIMIT 1""",
            (tenant_id, rn),
        ).fetchone()
        if not row:
            raise ValueError(f"No in-house open folio for room {rn}")
        return {
            "folio_id": str(_g(row, "folio_id")),
            "balance": _money(_g(row, "balance")),
            "folio_status": _g(row, "folio_status"),
            "reservation_id": _g(row, "reservation_id"),
            "reservation_status": _g(row, "reservation_status"),
            "room_number": _g(row, "room_number"),
            "guest_name": _g(row, "guest_name"),
        }
    finally:
        conn.close()


def post_to_folio(tenant_id: str, body: dict) -> dict:
    """Post one or more outlet lines to an in-house guest folio."""
    conn = _erp()
    try:
        ensure_schema(conn)
        folio_info = find_in_house_folio(
            tenant_id,
            room_number=body.get("room_number"),
            folio_id=body.get("folio_id"),
        )
        folio_id = folio_info["folio_id"]
        if folio_info.get("folio_status") != "open":
            raise ValueError("Folio is not open")

        outlet_id = body.get("outlet_id")
        outlet_name = "POS"
        charge_type = str(body.get("charge_type") or "fnb")
        if outlet_id:
            o = conn.execute(
                """SELECT name, default_charge_type FROM hospitalityclaw_outlet
                   WHERE id = ? AND tenant_id = ?""",
                (outlet_id, tenant_id),
            ).fetchone()
            if not o:
                raise ValueError("Outlet not found")
            outlet_name = str(_g(o, "name") or "POS")
            if not body.get("charge_type"):
                charge_type = str(_g(o, "default_charge_type") or "fnb")
        if charge_type not in ("fnb", "other", "room"):
            raise ValueError("Invalid charge_type")

        lines = body.get("lines") or []
        if not lines and body.get("description") and body.get("amount") is not None:
            lines = [{"description": body["description"], "amount": body["amount"]}]
        if not lines:
            raise ValueError("At least one line is required")

        today = str(body.get("posting_date") or date.today().isoformat())
        ticket = body.get("ticket_ref") or body.get("reference")
        posted = []
        total = Decimal("0")
        for line in lines:
            desc = str(line.get("description") or "").strip()
            if not desc:
                raise ValueError("Each line needs a description")
            amt = _dec(line.get("amount"))
            if amt <= 0:
                raise ValueError("Line amount must be positive")
            prefix = f"[{outlet_name}] "
            if ticket:
                prefix += f"#{ticket} "
            full_desc = prefix + desc
            ctype = str(line.get("charge_type") or charge_type)
            if ctype not in ("fnb", "other", "room"):
                ctype = charge_type
            try:
                from hospitalityclaw.scripts.db_query import _post_folio_line, _apply_tax_rules, _hotel_id_for_folio
                charge_id, _gl = _post_folio_line(
                    conn, tenant_id, folio_id, full_desc, str(amt), ctype, today,
                    reference=ticket,
                )
                taxes = []
                if ctype in ("room", "fnb"):
                    hid = _hotel_id_for_folio(conn, tenant_id, folio_id)
                    if hid:
                        taxes = _apply_tax_rules(
                            conn, tenant_id, hid, folio_id, str(amt), ctype, today,
                        )
            except Exception:
                # Fallback without GL helpers
                charge_id = str(uuid.uuid4())
                bal = conn.execute(
                    "SELECT balance FROM hospitalityclaw_folio WHERE id = ?",
                    (folio_id,),
                ).fetchone()
                new_bal = _dec(_g(bal, "balance")) + amt
                conn.execute(
                    """INSERT INTO hospitalityclaw_folio_charge
                       (id, tenant_id, folio_id, description, amount, charge_type, posting_date)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (charge_id, tenant_id, folio_id, full_desc, _money(amt), ctype, today),
                )
                conn.execute(
                    """UPDATE hospitalityclaw_folio
                       SET balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                    (_money(new_bal), folio_id),
                )
                taxes = []
            posted.append({
                "charge_id": charge_id,
                "description": full_desc,
                "amount": _money(amt),
                "charge_type": ctype,
                "taxes": taxes,
            })
            total += amt

        conn.commit()
        return {
            "status": "ok",
            "folio": find_in_house_folio(tenant_id, folio_id=folio_id),
            "posted": posted,
            "total": _money(total),
            "outlet_name": outlet_name,
            "posted_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        conn.close()
