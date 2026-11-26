"""Spa / activity / venue catalog and bookings."""
from __future__ import annotations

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


def list_venues(tenant_id: str, hotel_id: str | None = None, kind: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_venue WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        if kind:
            sql += " AND kind = ?"
            params.append(kind)
        sql += " ORDER BY kind, name"
        venues = []
        for r in conn.execute(sql, params).fetchall():
            vid = str(_g(r, "id"))
            offers = conn.execute(
                """SELECT * FROM hospitalityclaw_venue_offering
                   WHERE tenant_id = ? AND venue_id = ? AND COALESCE(is_active,1) = 1
                   ORDER BY title""",
                (tenant_id, vid),
            ).fetchall()
            venues.append({
                "id": vid,
                "hotel_id": str(_g(r, "hotel_id")),
                "name": str(_g(r, "name") or ""),
                "code": _g(r, "code"),
                "kind": str(_g(r, "kind") or "spa"),
                "outlet_id": _g(r, "outlet_id"),
                "capacity": _g(r, "capacity"),
                "description": _g(r, "description"),
                "is_active": bool(int(_g(r, "is_active") or 0)),
                "offerings": [
                    {
                        "id": str(_g(o, "id")),
                        "title": _g(o, "title"),
                        "duration_minutes": _g(o, "duration_minutes"),
                        "price": _money(_g(o, "price")),
                        "capacity": _g(o, "capacity"),
                        "description": _g(o, "description"),
                    }
                    for o in offers
                ],
            })
        return {"status": "ok", "venues": venues}
    finally:
        conn.close()


def upsert_venue(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = body.get("hotel_id") or _hotel_id(conn, tenant_id)
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("name is required")
        kind = str(body.get("kind") or "spa")
        if kind not in ("spa", "activity", "venue", "other"):
            raise ValueError("Invalid kind")
        vid = body.get("id") or str(uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_venue WHERE id = ? AND tenant_id = ?",
            (vid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_venue
                   SET name = ?, code = ?, kind = ?, outlet_id = ?, capacity = ?,
                       description = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (
                    name, body.get("code"), kind, body.get("outlet_id"), body.get("capacity"),
                    body.get("description"),
                    0 if body.get("is_active") is False else 1, vid, tenant_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_venue
                   (id, tenant_id, hotel_id, name, code, kind, outlet_id, capacity, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    vid, tenant_id, hid, name, body.get("code"), kind,
                    body.get("outlet_id"), body.get("capacity"), body.get("description"),
                ),
            )
        conn.commit()
        return list_venues(tenant_id, hid)
    finally:
        conn.close()


def upsert_offering(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        venue_id = body.get("venue_id")
        title = str(body.get("title") or "").strip()
        if not venue_id or not title:
            raise ValueError("venue_id and title are required")
        oid = body.get("id") or str(uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_venue_offering WHERE id = ? AND tenant_id = ?",
            (oid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_venue_offering
                   SET title = ?, duration_minutes = ?, price = ?, capacity = ?,
                       description = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (
                    title, body.get("duration_minutes"), _money(body.get("price")),
                    body.get("capacity"), body.get("description"),
                    0 if body.get("is_active") is False else 1, oid, tenant_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_venue_offering
                   (id, tenant_id, venue_id, title, duration_minutes, price, capacity, description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    oid, tenant_id, venue_id, title, body.get("duration_minutes"),
                    _money(body.get("price")), body.get("capacity"), body.get("description"),
                ),
            )
        conn.commit()
        return {"status": "ok", "offering_id": oid}
    finally:
        conn.close()


def list_bookings(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT b.*, v.name AS venue_name, v.kind AS venue_kind,
                        o.title AS offering_title
                 FROM hospitalityclaw_venue_booking b
                 JOIN hospitalityclaw_venue v ON v.id = b.venue_id
                 LEFT JOIN hospitalityclaw_venue_offering o ON o.id = b.offering_id
                 WHERE b.tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND b.hotel_id = ?"
            params.append(hotel_id)
        if from_date:
            sql += " AND date(b.scheduled_at) >= date(?)"
            params.append(from_date)
        if to_date:
            sql += " AND date(b.scheduled_at) <= date(?)"
            params.append(to_date)
        sql += " ORDER BY b.scheduled_at DESC LIMIT 200"
        rows = conn.execute(sql, params).fetchall()
        return {
            "status": "ok",
            "bookings": [
                {
                    "id": str(_g(r, "id")),
                    "venue_id": _g(r, "venue_id"),
                    "venue_name": _g(r, "venue_name"),
                    "venue_kind": _g(r, "venue_kind"),
                    "offering_id": _g(r, "offering_id"),
                    "offering_title": _g(r, "offering_title"),
                    "guest_name": _g(r, "guest_name"),
                    "reservation_id": _g(r, "reservation_id"),
                    "scheduled_at": _g(r, "scheduled_at"),
                    "status": _g(r, "status"),
                    "amount": _money(_g(r, "amount")),
                    "notes": _g(r, "notes"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def create_booking(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        venue_id = body.get("venue_id")
        scheduled_at = body.get("scheduled_at")
        if not venue_id or not scheduled_at:
            raise ValueError("venue_id and scheduled_at are required")
        venue = conn.execute(
            "SELECT hotel_id FROM hospitalityclaw_venue WHERE id = ? AND tenant_id = ?",
            (venue_id, tenant_id),
        ).fetchone()
        if not venue:
            raise ValueError("Venue not found")
        amount = body.get("amount")
        if amount is None and body.get("offering_id"):
            off = conn.execute(
                "SELECT price FROM hospitalityclaw_venue_offering WHERE id = ? AND tenant_id = ?",
                (body["offering_id"], tenant_id),
            ).fetchone()
            amount = _g(off, "price") if off else "0"
        bid = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_venue_booking
               (id, tenant_id, hotel_id, venue_id, offering_id, reservation_id,
                guest_name, scheduled_at, status, amount, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'booked', ?, ?)""",
            (
                bid, tenant_id, str(_g(venue, "hotel_id")), venue_id,
                body.get("offering_id"), body.get("reservation_id"),
                body.get("guest_name"), scheduled_at, _money(amount), body.get("notes"),
            ),
        )
        conn.commit()
        return {"status": "ok", "booking_id": bid}
    finally:
        conn.close()


def update_booking_status(tenant_id: str, booking_id: str, status: str) -> dict:
    if status not in ("booked", "completed", "cancelled", "no_show"):
        raise ValueError("Invalid status")
    conn = _erp()
    try:
        ensure_schema(conn)
        cur = conn.execute(
            """UPDATE hospitalityclaw_venue_booking
               SET status = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (status, booking_id, tenant_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Booking not found")
        conn.commit()
        return {"status": "ok", "booking_id": booking_id}
    finally:
        conn.close()
