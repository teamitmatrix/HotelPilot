"""Group blocks, allotments, and rooming lists."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

import db


STATUSES = ("tentative", "definite", "cancelled", "checked_out")
ROOMING_STATUSES = ("expected", "assigned", "checked_in", "cancelled", "no_show")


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


def ensure_schema(conn) -> None:
    try:
        from hospitalityclaw.init_db import init_db
        init_db(conn)
    except Exception:
        pass


def _ser_block(row) -> dict:
    return {
        "id": str(_g(row, "id")),
        "hotel_id": str(_g(row, "hotel_id") or ""),
        "name": str(_g(row, "name") or ""),
        "company_name": _g(row, "company_name"),
        "travel_agent": _g(row, "travel_agent"),
        "check_in": str(_g(row, "check_in") or "")[:10],
        "check_out": str(_g(row, "check_out") or "")[:10],
        "status": str(_g(row, "status") or "tentative"),
        "release_date": _g(row, "release_date"),
        "cutoff_date": _g(row, "cutoff_date"),
        "notes": _g(row, "notes"),
        "master_folio_id": _g(row, "master_folio_id"),
        "created_at": _g(row, "created_at"),
        "updated_at": _g(row, "updated_at"),
    }


def list_blocks(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    status: str | None = None,
) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_group_block WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY check_in DESC, created_at DESC"
        blocks = [_ser_block(r) for r in conn.execute(sql, params).fetchall()]
        for b in blocks:
            allot = conn.execute(
                """SELECT a.*, rt.name AS room_type_name, rt.code AS room_type_code
                   FROM hospitalityclaw_group_allotment a
                   LEFT JOIN hospitalityclaw_room_type rt ON rt.id = a.room_type_id
                   WHERE a.tenant_id = ? AND a.group_block_id = ?""",
                (tenant_id, b["id"]),
            ).fetchall()
            b["allotments"] = [
                {
                    "id": str(_g(a, "id")),
                    "room_type_id": str(_g(a, "room_type_id")),
                    "room_type_name": _g(a, "room_type_name"),
                    "room_type_code": _g(a, "room_type_code"),
                    "allotment": int(_g(a, "allotment") or 0),
                    "notes": _g(a, "notes"),
                }
                for a in allot
            ]
            b["allotment_total"] = sum(int(x["allotment"]) for x in b["allotments"])
            rooming = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_group_rooming
                   WHERE tenant_id = ? AND group_block_id = ?
                     AND status NOT IN ('cancelled')""",
                (tenant_id, b["id"]),
            ).fetchone()[0]
            b["rooming_count"] = int(rooming or 0)
        return blocks
    finally:
        conn.close()


def get_block(tenant_id: str, block_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_group_block WHERE id = ? AND tenant_id = ?",
            (block_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Group block not found")
        block = _ser_block(row)
        allot = conn.execute(
            """SELECT a.*, rt.name AS room_type_name, rt.code AS room_type_code
               FROM hospitalityclaw_group_allotment a
               LEFT JOIN hospitalityclaw_room_type rt ON rt.id = a.room_type_id
               WHERE a.tenant_id = ? AND a.group_block_id = ?""",
            (tenant_id, block_id),
        ).fetchall()
        block["allotments"] = [
            {
                "id": str(_g(a, "id")),
                "room_type_id": str(_g(a, "room_type_id")),
                "room_type_name": _g(a, "room_type_name"),
                "room_type_code": _g(a, "room_type_code"),
                "allotment": int(_g(a, "allotment") or 0),
                "notes": _g(a, "notes"),
            }
            for a in allot
        ]
        rooming = conn.execute(
            """SELECT r.*, rt.name AS room_type_name, rm.room_number
               FROM hospitalityclaw_group_rooming r
               LEFT JOIN hospitalityclaw_room_type rt ON rt.id = r.room_type_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE r.tenant_id = ? AND r.group_block_id = ?
               ORDER BY r.created_at""",
            (tenant_id, block_id),
        ).fetchall()
        block["rooming"] = [
            {
                "id": str(_g(r, "id")),
                "guest_name": str(_g(r, "guest_name") or ""),
                "room_type_id": _g(r, "room_type_id"),
                "room_type_name": _g(r, "room_type_name"),
                "room_id": _g(r, "room_id"),
                "room_number": _g(r, "room_number"),
                "reservation_id": _g(r, "reservation_id"),
                "share_with": _g(r, "share_with"),
                "status": str(_g(r, "status") or "expected"),
                "notes": _g(r, "notes"),
            }
            for r in rooming
        ]
        return block
    finally:
        conn.close()


def create_block(tenant_id: str, body: dict) -> dict:
    hotel_id = str(body.get("hotel_id") or "").strip()
    name = str(body.get("name") or "").strip()
    check_in = str(body.get("check_in") or "")[:10]
    check_out = str(body.get("check_out") or "")[:10]
    if not hotel_id or not name or not check_in or not check_out:
        raise ValueError("hotel_id, name, check_in, and check_out are required")
    if check_out <= check_in:
        raise ValueError("check_out must be after check_in")
    status = str(body.get("status") or "tentative")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")

    bid = str(uuid.uuid4())
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel = conn.execute(
            "SELECT id FROM hospitalityclaw_hotel WHERE id = ? AND tenant_id = ?",
            (hotel_id, tenant_id),
        ).fetchone()
        if not hotel:
            raise ValueError("Hotel not found")
        conn.execute(
            """INSERT INTO hospitalityclaw_group_block
               (id, tenant_id, hotel_id, name, company_name, travel_agent,
                check_in, check_out, status, release_date, cutoff_date, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                bid, tenant_id, hotel_id, name,
                body.get("company_name") or None,
                body.get("travel_agent") or None,
                check_in, check_out, status,
                body.get("release_date") or None,
                body.get("cutoff_date") or None,
                body.get("notes") or None,
            ),
        )
        allotments = body.get("allotments") or []
        if isinstance(allotments, list):
            for a in allotments:
                rt = str(a.get("room_type_id") or "").strip()
                if not rt:
                    continue
                qty = max(0, int(a.get("allotment") or 0))
                conn.execute(
                    """INSERT INTO hospitalityclaw_group_allotment
                       (id, tenant_id, group_block_id, room_type_id, allotment, notes)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), tenant_id, bid, rt, qty, a.get("notes")),
                )
        conn.commit()
        return get_block(tenant_id, bid)
    finally:
        conn.close()


def update_block(tenant_id: str, block_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT id FROM hospitalityclaw_group_block WHERE id = ? AND tenant_id = ?",
            (block_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Group block not found")
        fields = {}
        for key in (
            "name", "company_name", "travel_agent", "check_in", "check_out",
            "status", "release_date", "cutoff_date", "notes", "master_folio_id",
        ):
            if key in body:
                fields[key] = body[key]
        if "status" in fields and fields["status"] not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        if fields:
            sets = ", ".join(f"{k} = ?" for k in fields)
            conn.execute(
                f"""UPDATE hospitalityclaw_group_block
                   SET {sets}, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (*fields.values(), block_id, tenant_id),
            )
        if "allotments" in body and isinstance(body["allotments"], list):
            conn.execute(
                "DELETE FROM hospitalityclaw_group_allotment WHERE group_block_id = ? AND tenant_id = ?",
                (block_id, tenant_id),
            )
            for a in body["allotments"]:
                rt = str(a.get("room_type_id") or "").strip()
                if not rt:
                    continue
                qty = max(0, int(a.get("allotment") or 0))
                conn.execute(
                    """INSERT INTO hospitalityclaw_group_allotment
                       (id, tenant_id, group_block_id, room_type_id, allotment, notes)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), tenant_id, block_id, rt, qty, a.get("notes")),
                )
        conn.commit()
        return get_block(tenant_id, block_id)
    finally:
        conn.close()


def add_rooming(tenant_id: str, block_id: str, body: dict) -> dict:
    guest_name = str(body.get("guest_name") or "").strip()
    if not guest_name:
        raise ValueError("guest_name is required")
    conn = _erp()
    try:
        ensure_schema(conn)
        block = conn.execute(
            "SELECT * FROM hospitalityclaw_group_block WHERE id = ? AND tenant_id = ?",
            (block_id, tenant_id),
        ).fetchone()
        if not block:
            raise ValueError("Group block not found")
        rid = str(uuid.uuid4())
        status = str(body.get("status") or "expected")
        if status not in ROOMING_STATUSES:
            status = "expected"
        conn.execute(
            """INSERT INTO hospitalityclaw_group_rooming
               (id, tenant_id, group_block_id, guest_name, room_type_id, room_id,
                reservation_id, share_with, status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rid, tenant_id, block_id, guest_name,
                body.get("room_type_id") or None,
                body.get("room_id") or None,
                body.get("reservation_id") or None,
                body.get("share_with") or None,
                status,
                body.get("notes") or None,
            ),
        )
        conn.commit()
        return get_block(tenant_id, block_id)
    finally:
        conn.close()


def update_rooming(tenant_id: str, rooming_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_group_rooming WHERE id = ? AND tenant_id = ?",
            (rooming_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Rooming entry not found")
        fields = {}
        for key in (
            "guest_name", "room_type_id", "room_id", "reservation_id",
            "share_with", "status", "notes",
        ):
            if key in body:
                fields[key] = body[key]
        if "status" in fields and fields["status"] not in ROOMING_STATUSES:
            raise ValueError(f"status must be one of {ROOMING_STATUSES}")
        if fields:
            sets = ", ".join(f"{k} = ?" for k in fields)
            conn.execute(
                f"""UPDATE hospitalityclaw_group_rooming
                   SET {sets}, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (*fields.values(), rooming_id, tenant_id),
            )
            conn.commit()
        return get_block(tenant_id, str(_g(row, "group_block_id")))
    finally:
        conn.close()


def delete_rooming(tenant_id: str, rooming_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT group_block_id FROM hospitalityclaw_group_rooming WHERE id = ? AND tenant_id = ?",
            (rooming_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Rooming entry not found")
        block_id = str(_g(row, "group_block_id"))
        conn.execute(
            "DELETE FROM hospitalityclaw_group_rooming WHERE id = ? AND tenant_id = ?",
            (rooming_id, tenant_id),
        )
        conn.commit()
        return get_block(tenant_id, block_id)
    finally:
        conn.close()


def blocked_allotment_for_night(
    conn, tenant_id: str, hotel_id: str, room_type_id: str, night: str,
) -> int:
    """Sum definite/tentative group allotments covering a night (reduces free sell)."""
    try:
        rows = conn.execute(
            """SELECT a.allotment
               FROM hospitalityclaw_group_allotment a
               JOIN hospitalityclaw_group_block b ON b.id = a.group_block_id
               WHERE a.tenant_id = ? AND b.hotel_id = ? AND a.room_type_id = ?
                 AND b.status IN ('tentative', 'definite')
                 AND b.check_in <= ? AND b.check_out > ?
                 AND (b.release_date IS NULL OR b.release_date >= ?)""",
            (tenant_id, hotel_id, room_type_id, night[:10], night[:10], night[:10]),
        ).fetchall()
        return sum(int(_g(r, "allotment") or 0) for r in rows)
    except Exception:
        return 0
