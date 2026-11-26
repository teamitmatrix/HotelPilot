"""Light maintenance / OOO work orders for hotel rooms."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import db


STATUSES = ("open", "in_progress", "completed", "cancelled")
CATEGORIES = ("maintenance", "ooo", "housekeeping", "other")
PRIORITIES = ("low", "normal", "high", "urgent")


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


def _serialize(row) -> dict:
    return {
        "id": str(_g(row, "id")),
        "hotel_id": str(_g(row, "hotel_id") or ""),
        "room_id": _g(row, "room_id"),
        "room_number": _g(row, "room_number"),
        "floor": _g(row, "floor"),
        "title": str(_g(row, "title") or ""),
        "description": str(_g(row, "description") or ""),
        "category": str(_g(row, "category") or "maintenance"),
        "priority": str(_g(row, "priority") or "normal"),
        "status": str(_g(row, "status") or "open"),
        "assignee_id": _g(row, "assignee_id"),
        "set_room_ooo": bool(int(_g(row, "set_room_ooo") or 0)),
        "due_date": _g(row, "due_date"),
        "completed_at": _g(row, "completed_at"),
        "created_by": _g(row, "created_by"),
        "created_at": _g(row, "created_at"),
        "updated_at": _g(row, "updated_at"),
        "asset_id": _g(row, "asset_id"),
        "vendor_name": _g(row, "vendor_name"),
        "estimated_cost": _g(row, "estimated_cost"),
        "actual_cost": _g(row, "actual_cost"),
        "labor_hours": _g(row, "labor_hours"),
    }


def list_work_orders(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    status: str | None = None,
    room_id: str | None = None,
) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT wo.*, rm.room_number, rm.floor
                 FROM hospitalityclaw_work_order wo
                 LEFT JOIN hospitalityclaw_room rm
                   ON rm.id = wo.room_id AND rm.tenant_id = wo.tenant_id
                 WHERE wo.tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND wo.hotel_id = ?"
            params.append(hotel_id)
        if status:
            sql += " AND wo.status = ?"
            params.append(status)
        if room_id:
            sql += " AND wo.room_id = ?"
            params.append(room_id)
        sql += """ ORDER BY
            CASE wo.status
              WHEN 'open' THEN 0 WHEN 'in_progress' THEN 1
              WHEN 'completed' THEN 2 ELSE 3 END,
            CASE wo.priority
              WHEN 'urgent' THEN 0 WHEN 'high' THEN 1
              WHEN 'normal' THEN 2 ELSE 3 END,
            wo.created_at DESC"""
        return [_serialize(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def create_work_order(
    tenant_id: str,
    *,
    hotel_id: str,
    title: str,
    description: str | None = None,
    category: str = "maintenance",
    priority: str = "normal",
    room_id: str | None = None,
    assignee_id: str | None = None,
    set_room_ooo: bool = False,
    due_date: str | None = None,
    created_by: str | None = None,
    asset_id: str | None = None,
    vendor_name: str | None = None,
    estimated_cost: str | None = None,
) -> dict:
    title = (title or "").strip()
    if not title:
        raise ValueError("title is required")
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of {CATEGORIES}")
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of {PRIORITIES}")

    conn = _erp()
    try:
        ensure_schema(conn)
        hotel = conn.execute(
            "SELECT id FROM hospitalityclaw_hotel WHERE id = ? AND tenant_id = ?",
            (hotel_id, tenant_id),
        ).fetchone()
        if not hotel:
            raise ValueError("Hotel not found")
        if room_id:
            room = conn.execute(
                "SELECT id, status FROM hospitalityclaw_room WHERE id = ? AND tenant_id = ?",
                (room_id, tenant_id),
            ).fetchone()
            if not room:
                raise ValueError("Room not found")

        wid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO hospitalityclaw_work_order
               (id, tenant_id, hotel_id, room_id, title, description, category, priority,
                status, assignee_id, set_room_ooo, due_date, created_by, created_at, updated_at,
                asset_id, vendor_name, estimated_cost)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                wid, tenant_id, hotel_id, room_id, title, description or "",
                category, priority, assignee_id,
                1 if set_room_ooo else 0,
                (due_date or "")[:10] or None,
                created_by, now, now,
                asset_id, vendor_name, estimated_cost,
            ),
        )

        if set_room_ooo and room_id:
            prev = str(_g(room, "status") or "")
            conn.execute(
                """UPDATE hospitalityclaw_room
                   SET status = 'out_of_order', available_from = NULL,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (room_id, tenant_id),
            )
            try:
                conn.execute(
                    """INSERT INTO hospitalityclaw_room_status_event
                       (id, tenant_id, hotel_id, room_id, from_status, to_status, actor_user_id, notes)
                       VALUES (?, ?, ?, ?, ?, 'out_of_order', ?, ?)""",
                    (
                        str(uuid.uuid4()), tenant_id, hotel_id, room_id,
                        prev, created_by, f"work_order:{wid}",
                    ),
                )
            except Exception:
                pass

        conn.commit()
        rows = list_work_orders(tenant_id, hotel_id=hotel_id)
        for r in rows:
            if r["id"] == wid:
                return r
        return {"id": wid, "status": "open", "title": title}
    finally:
        conn.close()


def update_work_order(
    tenant_id: str,
    work_order_id: str,
    *,
    status: str | None = None,
    assignee_id: str | None = None,
    clear_assignee: bool = False,
    priority: str | None = None,
    title: str | None = None,
    description: str | None = None,
    restore_room: bool = False,
    actor_user_id: str | None = None,
    vendor_name: str | None = None,
    estimated_cost: str | None = None,
    actual_cost: str | None = None,
    labor_hours: str | None = None,
    asset_id: str | None = None,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_work_order WHERE id = ? AND tenant_id = ?",
            (work_order_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Work order not found")

        fields: dict[str, Any] = {}
        if status is not None:
            if status not in STATUSES:
                raise ValueError(f"status must be one of {STATUSES}")
            fields["status"] = status
            if status == "completed":
                fields["completed_at"] = datetime.now(timezone.utc).isoformat()
        if clear_assignee:
            fields["assignee_id"] = None
        elif assignee_id is not None:
            fields["assignee_id"] = assignee_id or None
        if priority is not None:
            if priority not in PRIORITIES:
                raise ValueError(f"priority must be one of {PRIORITIES}")
            fields["priority"] = priority
        if title is not None:
            fields["title"] = title.strip() or _g(row, "title")
        if description is not None:
            fields["description"] = description
        if vendor_name is not None:
            fields["vendor_name"] = vendor_name
        if estimated_cost is not None:
            fields["estimated_cost"] = estimated_cost
        if actual_cost is not None:
            fields["actual_cost"] = actual_cost
        if labor_hours is not None:
            fields["labor_hours"] = labor_hours
        if asset_id is not None:
            fields["asset_id"] = asset_id or None

        if not fields:
            raise ValueError("No fields to update")

        fields["updated_at"] = datetime.now(timezone.utc).isoformat()
        sets = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(
            f"UPDATE hospitalityclaw_work_order SET {sets} WHERE id = ? AND tenant_id = ?",
            (*fields.values(), work_order_id, tenant_id),
        )

        room_id = _g(row, "room_id")
        if restore_room and room_id and status == "completed":
            prev = conn.execute(
                "SELECT status FROM hospitalityclaw_room WHERE id = ? AND tenant_id = ?",
                (room_id, tenant_id),
            ).fetchone()
            prev_status = str(_g(prev, "status") or "")
            if prev_status == "out_of_order":
                conn.execute(
                    """UPDATE hospitalityclaw_room
                       SET status = 'dirty', updated_at = CURRENT_TIMESTAMP
                       WHERE id = ? AND tenant_id = ?""",
                    (room_id, tenant_id),
                )
                try:
                    conn.execute(
                        """INSERT INTO hospitalityclaw_room_status_event
                           (id, tenant_id, hotel_id, room_id, from_status, to_status, actor_user_id, notes)
                           VALUES (?, ?, ?, ?, ?, 'dirty', ?, ?)""",
                        (
                            str(uuid.uuid4()), tenant_id, _g(row, "hotel_id"), room_id,
                            prev_status, actor_user_id, f"work_order_complete:{work_order_id}",
                        ),
                    )
                except Exception:
                    pass

        conn.commit()
        items = list_work_orders(tenant_id)
        for item in items:
            if item["id"] == work_order_id:
                return item
        return {"id": work_order_id, **fields}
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
    return str(_g(row, "id"))


def list_assets(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT a.*, rm.room_number
               FROM hospitalityclaw_maintenance_asset a
               LEFT JOIN hospitalityclaw_room rm ON rm.id = a.room_id
               WHERE a.tenant_id = ? AND a.hotel_id = ?
               ORDER BY a.name""",
            (tenant_id, hid),
        ).fetchall()
        return {
            "status": "ok",
            "assets": [
                {
                    "id": str(_g(r, "id")),
                    "name": _g(r, "name"),
                    "code": _g(r, "code"),
                    "location": _g(r, "location"),
                    "room_id": _g(r, "room_id"),
                    "room_number": _g(r, "room_number"),
                    "status": _g(r, "status"),
                    "notes": _g(r, "notes"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def upsert_asset(tenant_id: str, body: dict) -> dict:
    name = str(body.get("name") or "").strip()
    if not name:
        raise ValueError("name is required")
    status = str(body.get("status") or "active")
    if status not in ("active", "retired", "out_of_service"):
        raise ValueError("invalid status")
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        aid = str(body.get("id") or uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_maintenance_asset WHERE id = ? AND tenant_id = ?",
            (aid, tenant_id),
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_maintenance_asset
                   SET name = ?, code = ?, location = ?, room_id = ?, status = ?, notes = ?,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (
                    name, body.get("code"), body.get("location"), body.get("room_id"),
                    status, body.get("notes"), aid,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_maintenance_asset
                   (id, tenant_id, hotel_id, name, code, location, room_id, status, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    aid, tenant_id, hid, name, body.get("code"), body.get("location"),
                    body.get("room_id"), status, body.get("notes"),
                ),
            )
        conn.commit()
        return {"status": "ok", "id": aid}
    finally:
        conn.close()


def add_note(tenant_id: str, work_order_id: str, body: str, *, created_by: str | None = None) -> dict:
    text = str(body or "").strip()
    if not text:
        raise ValueError("body is required")
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT id FROM hospitalityclaw_work_order WHERE id = ? AND tenant_id = ?",
            (work_order_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Work order not found")
        nid = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_work_order_note
               (id, tenant_id, work_order_id, body, created_by)
               VALUES (?, ?, ?, ?, ?)""",
            (nid, tenant_id, work_order_id, text, created_by),
        )
        conn.commit()
        return {"status": "ok", "id": nid}
    finally:
        conn.close()


def list_notes(tenant_id: str, work_order_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_work_order_note
               WHERE tenant_id = ? AND work_order_id = ?
               ORDER BY created_at DESC""",
            (tenant_id, work_order_id),
        ).fetchall()
        return {
            "status": "ok",
            "notes": [
                {
                    "id": str(_g(r, "id")),
                    "body": _g(r, "body"),
                    "created_by": _g(r, "created_by"),
                    "created_at": _g(r, "created_at"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def add_part(tenant_id: str, work_order_id: str, body: dict) -> dict:
    desc = str(body.get("description") or "").strip()
    if not desc:
        raise ValueError("description is required")
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            "SELECT id FROM hospitalityclaw_work_order WHERE id = ? AND tenant_id = ?",
            (work_order_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Work order not found")
        pid = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_work_order_part
               (id, tenant_id, work_order_id, sku, description, qty, unit_cost)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                pid, tenant_id, work_order_id, body.get("sku"), desc,
                str(body.get("qty") or "1"), str(body.get("unit_cost") or "0"),
            ),
        )
        conn.commit()
        return {"status": "ok", "id": pid}
    finally:
        conn.close()


def list_parts(tenant_id: str, work_order_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_work_order_part
               WHERE tenant_id = ? AND work_order_id = ?
               ORDER BY created_at DESC""",
            (tenant_id, work_order_id),
        ).fetchall()
        return {
            "status": "ok",
            "parts": [
                {
                    "id": str(_g(r, "id")),
                    "sku": _g(r, "sku"),
                    "description": _g(r, "description"),
                    "qty": _g(r, "qty"),
                    "unit_cost": _g(r, "unit_cost"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def list_pm(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT p.*, a.name AS asset_name
               FROM hospitalityclaw_pm_schedule p
               LEFT JOIN hospitalityclaw_maintenance_asset a ON a.id = p.asset_id
               WHERE p.tenant_id = ? AND p.hotel_id = ?
               ORDER BY p.next_due_date""",
            (tenant_id, hid),
        ).fetchall()
        return {
            "status": "ok",
            "schedules": [
                {
                    "id": str(_g(r, "id")),
                    "asset_id": _g(r, "asset_id"),
                    "asset_name": _g(r, "asset_name"),
                    "title": _g(r, "title"),
                    "interval_days": int(_g(r, "interval_days") or 90),
                    "next_due_date": _g(r, "next_due_date"),
                    "is_active": bool(int(_g(r, "is_active") or 0)),
                    "last_generated_at": _g(r, "last_generated_at"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def upsert_pm(tenant_id: str, body: dict) -> dict:
    title = str(body.get("title") or "").strip()
    if not title:
        raise ValueError("title is required")
    due = str(body.get("next_due_date") or "").strip()[:10]
    if not due:
        raise ValueError("next_due_date is required")
    try:
        interval = max(1, int(body.get("interval_days") or 90))
    except Exception:
        interval = 90
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        pid = str(body.get("id") or uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_pm_schedule WHERE id = ? AND tenant_id = ?",
            (pid, tenant_id),
        ).fetchone()
        is_active = 1 if body.get("is_active", True) else 0
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_pm_schedule
                   SET asset_id = ?, title = ?, interval_days = ?, next_due_date = ?,
                       is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (body.get("asset_id"), title, interval, due, is_active, pid),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_pm_schedule
                   (id, tenant_id, hotel_id, asset_id, title, interval_days, next_due_date, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (pid, tenant_id, hid, body.get("asset_id"), title, interval, due, is_active),
            )
        conn.commit()
        return {"status": "ok", "id": pid}
    finally:
        conn.close()


def generate_due_pm_work_orders(tenant_id: str, hotel_id: str | None = None) -> dict:
    """Create open WOs for PM schedules that are due (parity stub)."""
    from datetime import date, timedelta
    today = date.today()
    conn = _erp()
    due_rows = []
    hid = ""
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        due_rows = conn.execute(
            """SELECT * FROM hospitalityclaw_pm_schedule
               WHERE tenant_id = ? AND hotel_id = ? AND COALESCE(is_active,1) = 1
                 AND date(next_due_date) <= date(?)""",
            (tenant_id, hid, today.isoformat()),
        ).fetchall()
        due_rows = [dict(zip([c[0] for c in conn.description], r)) if not hasattr(r, "keys") else r for r in due_rows]
    finally:
        conn.close()

    created = []
    for r in due_rows:
        title = f"PM: {_g(r, 'title')}"
        wid = create_work_order(
            tenant_id,
            hotel_id=hid,
            title=title,
            description=f"Auto-generated from PM schedule {_g(r, 'id')}",
            category="maintenance",
            priority="normal",
            asset_id=_g(r, "asset_id"),
            due_date=_g(r, "next_due_date"),
        )
        created.append(wid.get("id"))
        interval = int(_g(r, "interval_days") or 90)
        try:
            next_due = (
                date.fromisoformat(str(_g(r, "next_due_date"))[:10]) + timedelta(days=interval)
            ).isoformat()
        except Exception:
            next_due = (today + timedelta(days=interval)).isoformat()
        conn = _erp()
        try:
            ensure_schema(conn)
            conn.execute(
                """UPDATE hospitalityclaw_pm_schedule
                   SET next_due_date = ?, last_generated_at = CURRENT_TIMESTAMP,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (next_due, _g(r, "id")),
            )
            conn.commit()
        finally:
            conn.close()
    return {"status": "ok", "created": created, "count": len(created)}
