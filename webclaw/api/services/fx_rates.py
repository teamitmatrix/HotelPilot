"""Manual FX rates for guest document display currency."""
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


def list_rates(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_fx_rate
               WHERE tenant_id = ? AND hotel_id = ?
               ORDER BY as_of_date DESC, from_currency, to_currency
               LIMIT 200""",
            (tenant_id, hid),
        ).fetchall()
        return {
            "status": "ok",
            "hotel_id": hid,
            "rates": [
                {
                    "id": str(_g(r, "id")),
                    "from_currency": _g(r, "from_currency"),
                    "to_currency": _g(r, "to_currency"),
                    "rate": _g(r, "rate"),
                    "as_of_date": _g(r, "as_of_date"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def upsert_rate(tenant_id: str, body: dict) -> dict:
    frm = str(body.get("from_currency") or "").strip().upper()
    to = str(body.get("to_currency") or "").strip().upper()
    if len(frm) != 3 or len(to) != 3:
        raise ValueError("from_currency and to_currency must be 3-letter codes")
    rate = _dec(body.get("rate"))
    if rate <= 0:
        raise ValueError("rate must be positive")
    as_of = str(body.get("as_of_date") or date.today().isoformat())[:10]
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        existing = conn.execute(
            """SELECT id FROM hospitalityclaw_fx_rate
               WHERE tenant_id = ? AND hotel_id = ?
                 AND from_currency = ? AND to_currency = ? AND as_of_date = ?""",
            (tenant_id, hid, frm, to, as_of),
        ).fetchone()
        rid = str(_g(existing, "id") if existing else uuid.uuid4())
        money = str(rate.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_fx_rate
                   SET rate = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                (money, rid),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_fx_rate
                   (id, tenant_id, hotel_id, from_currency, to_currency, rate, as_of_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (rid, tenant_id, hid, frm, to, money, as_of),
            )
        conn.commit()
        return {"status": "ok", "id": rid}
    finally:
        conn.close()


def convert(
    tenant_id: str,
    amount: Any,
    *,
    from_currency: str,
    to_currency: str,
    hotel_id: str | None = None,
    as_of: str | None = None,
) -> dict:
    frm = str(from_currency or "").strip().upper()
    to = str(to_currency or "").strip().upper()
    amt = _dec(amount)
    if frm == to:
        return {
            "status": "ok",
            "amount": str(amt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "rate": "1",
            "from_currency": frm,
            "to_currency": to,
        }
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        day = (as_of or date.today().isoformat())[:10]
        row = conn.execute(
            """SELECT rate FROM hospitalityclaw_fx_rate
               WHERE tenant_id = ? AND hotel_id = ?
                 AND from_currency = ? AND to_currency = ?
                 AND as_of_date <= ?
               ORDER BY as_of_date DESC LIMIT 1""",
            (tenant_id, hid, frm, to, day),
        ).fetchone()
        if not row:
            # try inverse
            inv = conn.execute(
                """SELECT rate FROM hospitalityclaw_fx_rate
                   WHERE tenant_id = ? AND hotel_id = ?
                     AND from_currency = ? AND to_currency = ?
                     AND as_of_date <= ?
                   ORDER BY as_of_date DESC LIMIT 1""",
                (tenant_id, hid, to, frm, day),
            ).fetchone()
            if not inv:
                raise ValueError(f"No FX rate for {frm}->{to}")
            rate = Decimal("1") / _dec(_g(inv, "rate"))
        else:
            rate = _dec(_g(row, "rate"))
        converted = (amt * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "status": "ok",
            "amount": str(converted),
            "rate": str(rate.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)),
            "from_currency": frm,
            "to_currency": to,
        }
    finally:
        conn.close()
