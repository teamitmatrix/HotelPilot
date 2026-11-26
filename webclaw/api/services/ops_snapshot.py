"""Mobile ops snapshot for owner / duty manager / housekeeping."""
from __future__ import annotations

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


def ensure_schema(conn) -> None:
    try:
        from hospitalityclaw.init_db import init_db
        init_db(conn)
    except Exception:
        pass


def ops_snapshot(tenant_id: str, *, user_id: str | None = None) -> dict:
    today = date.today().isoformat()
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel = conn.execute(
            """SELECT id, name, currency FROM hospitalityclaw_hotel
               WHERE tenant_id = ? ORDER BY created_at ASC LIMIT 1""",
            (tenant_id,),
        ).fetchone()
        hotel_meta = {
            "id": str(_g(hotel, "id")) if hotel else None,
            "name": _g(hotel, "name") if hotel else None,
            "currency": _g(hotel, "currency") if hotel else "USD",
        }

        arrivals = conn.execute(
            """SELECT COUNT(*) FROM hospitalityclaw_reservation
               WHERE tenant_id = ? AND check_in = ?
                 AND status IN ('reserved', 'pre_checked_in')""",
            (tenant_id, today),
        ).fetchone()[0]
        departures = conn.execute(
            """SELECT COUNT(*) FROM hospitalityclaw_reservation
               WHERE tenant_id = ? AND check_out = ?
                 AND status = 'checked_in'""",
            (tenant_id, today),
        ).fetchone()[0]
        in_house = conn.execute(
            """SELECT COUNT(*) FROM hospitalityclaw_reservation
               WHERE tenant_id = ? AND status = 'checked_in'""",
            (tenant_id,),
        ).fetchone()[0]

        rooms = conn.execute(
            """SELECT status, COUNT(*) AS n FROM hospitalityclaw_room
               WHERE tenant_id = ? GROUP BY status""",
            (tenant_id,),
        ).fetchall()
        room_counts = {str(_g(r, "status") or "unknown"): int(_g(r, "n") or 0) for r in rooms}
        dirty = int(room_counts.get("dirty") or 0)
        ooo = int(room_counts.get("out_of_order") or 0)
        vacant = int(room_counts.get("vacant") or 0)
        occupied = int(room_counts.get("occupied") or 0)

        my_dirty = 0
        if user_id:
            my_dirty = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_room
                   WHERE tenant_id = ? AND status = 'dirty'
                     AND hk_assignee_id = ?""",
                (tenant_id, user_id),
            ).fetchone()[0]

        open_wo = 0
        try:
            open_wo = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_work_order
                   WHERE tenant_id = ?
                     AND status IN ('open', 'in_progress')""",
                (tenant_id,),
            ).fetchone()[0]
        except Exception:
            open_wo = 0

        open_folios = conn.execute(
            """SELECT COUNT(*) FROM hospitalityclaw_folio
               WHERE tenant_id = ? AND status = 'open'
                 AND CAST(balance AS REAL) > 0.009""",
            (tenant_id,),
        ).fetchone()[0]

        open_threads = 0
        try:
            open_threads = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_message_thread
                   WHERE tenant_id = ? AND status = 'open'""",
                (tenant_id,),
            ).fetchone()[0]
        except Exception:
            open_threads = 0

        # Light flash: occupied rooms vs sellable + ADR of in-house
        total_rooms = dirty + ooo + vacant + occupied + int(room_counts.get("clean") or 0)
        sellable = max(0, total_rooms - ooo)
        occ_pct = round((occupied / sellable) * 100, 1) if sellable else 0.0
        rate_row = conn.execute(
            """SELECT AVG(CAST(rate AS REAL)) FROM hospitalityclaw_reservation
               WHERE tenant_id = ? AND status = 'checked_in'""",
            (tenant_id,),
        ).fetchone()
        adr = _money(rate_row[0] if rate_row else 0)

        links = [
            {"label": "Front desk", "href": "/app/hotel/desk"},
            {"label": "Housekeeping", "href": "/app/hotel/housekeeping"},
            {"label": "My HK rooms", "href": "/app/hotel/housekeeping?mine=1"},
            {"label": "Maintenance", "href": "/app/hotel/maintenance"},
            {"label": "Inbox", "href": "/app/hotel/inbox"},
            {"label": "POS", "href": "/app/hotel/pos"},
            {"label": "Billing", "href": "/app/hotel/billing"},
        ]

        return {
            "status": "ok",
            "as_of": today,
            "hotel": hotel_meta,
            "summary": {
                "arrivals_today": int(arrivals or 0),
                "departures_today": int(departures or 0),
                "in_house": int(in_house or 0),
                "dirty_rooms": dirty,
                "my_dirty_rooms": int(my_dirty or 0),
                "ooo_rooms": ooo,
                "vacant_clean": vacant,
                "open_work_orders": int(open_wo or 0),
                "open_folios_with_balance": int(open_folios or 0),
                "open_inbox_threads": int(open_threads or 0),
                "occupancy_pct": occ_pct,
                "adr": adr,
            },
            "room_counts": room_counts,
            "quick_links": links,
        }
    finally:
        conn.close()
