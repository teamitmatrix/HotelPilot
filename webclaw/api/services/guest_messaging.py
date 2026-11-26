"""Two-way guest messaging inbox (email / WhatsApp / SMS inquiries)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _ser_thread(r) -> dict:
    return {
        "id": str(_g(r, "id")),
        "hotel_id": str(_g(r, "hotel_id")),
        "guest_id": _g(r, "guest_id"),
        "reservation_id": _g(r, "reservation_id"),
        "channel": str(_g(r, "channel") or "email"),
        "external_address": _g(r, "external_address"),
        "subject": _g(r, "subject"),
        "status": str(_g(r, "status") or "open"),
        "last_message_at": _g(r, "last_message_at"),
        "guest_name": _g(r, "guest_name"),
        "created_at": _g(r, "created_at"),
    }


def list_threads(
    tenant_id: str,
    *,
    status: str | None = None,
    channel: str | None = None,
    limit: int = 50,
) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT t.*,
                        TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
                 FROM hospitalityclaw_message_thread t
                 LEFT JOIN hospitalityclaw_guest g ON g.id = t.guest_id
                 WHERE t.tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if status:
            sql += " AND t.status = ?"
            params.append(status)
        if channel:
            sql += " AND t.channel = ?"
            params.append(channel)
        sql += " ORDER BY COALESCE(t.last_message_at, t.created_at) DESC LIMIT ?"
        params.append(max(1, min(200, int(limit))))
        rows = conn.execute(sql, params).fetchall()
        return {"status": "ok", "threads": [_ser_thread(r) for r in rows]}
    finally:
        conn.close()


def get_thread(tenant_id: str, thread_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            """SELECT t.*,
                      TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
               FROM hospitalityclaw_message_thread t
               LEFT JOIN hospitalityclaw_guest g ON g.id = t.guest_id
               WHERE t.id = ? AND t.tenant_id = ?""",
            (thread_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Thread not found")
        msgs = conn.execute(
            """SELECT id, direction, body, channel, provider_message_id,
                      staff_user_id, created_at
               FROM hospitalityclaw_message
               WHERE tenant_id = ? AND thread_id = ?
               ORDER BY created_at ASC""",
            (tenant_id, thread_id),
        ).fetchall()
        return {
            "status": "ok",
            "thread": _ser_thread(row),
            "messages": [
                {
                    "id": str(_g(m, "id")),
                    "direction": _g(m, "direction"),
                    "body": _g(m, "body"),
                    "channel": _g(m, "channel"),
                    "provider_message_id": _g(m, "provider_message_id"),
                    "staff_user_id": _g(m, "staff_user_id"),
                    "created_at": _g(m, "created_at"),
                }
                for m in msgs
            ],
        }
    finally:
        conn.close()


def create_thread(tenant_id: str, body: dict) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel_id = body.get("hotel_id") or _hotel_id(conn, tenant_id)
        channel = str(body.get("channel") or "email").lower()
        if channel not in ("email", "whatsapp", "sms", "phone", "other"):
            raise ValueError("Invalid channel")
        tid = str(uuid.uuid4())
        now = _now()
        initial = str(body.get("body") or body.get("message") or "").strip()
        conn.execute(
            """INSERT INTO hospitalityclaw_message_thread
               (id, tenant_id, hotel_id, guest_id, reservation_id, channel,
                external_address, subject, status, last_message_at, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)""",
            (
                tid, tenant_id, hotel_id,
                body.get("guest_id"), body.get("reservation_id"), channel,
                body.get("external_address") or body.get("from_address"),
                body.get("subject") or "Guest inquiry",
                now if initial else None, now, now,
            ),
        )
        if initial:
            mid = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO hospitalityclaw_message
                   (id, tenant_id, thread_id, direction, body, channel, created_at)
                   VALUES (?, ?, ?, 'inbound', ?, ?, ?)""",
                (mid, tenant_id, tid, initial, channel, now),
            )
        conn.commit()
        return get_thread(tenant_id, tid)
    finally:
        conn.close()


def reply_thread(
    tenant_id: str,
    thread_id: str,
    body: str,
    *,
    staff_user_id: str | None = None,
    send: bool = True,
) -> dict:
    text = (body or "").strip()
    if not text:
        raise ValueError("Message body is required")
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            """SELECT * FROM hospitalityclaw_message_thread
               WHERE id = ? AND tenant_id = ?""",
            (thread_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Thread not found")
        now = _now()
        mid = str(uuid.uuid4())
        channel = str(_g(row, "channel") or "email")
        conn.execute(
            """INSERT INTO hospitalityclaw_message
               (id, tenant_id, thread_id, direction, body, channel, staff_user_id, created_at)
               VALUES (?, ?, ?, 'outbound', ?, ?, ?, ?)""",
            (mid, tenant_id, thread_id, text, channel, staff_user_id, now),
        )
        conn.execute(
            """UPDATE hospitalityclaw_message_thread
               SET last_message_at = ?, status = 'pending', updated_at = ?
               WHERE id = ?""",
            (now, now, thread_id),
        )
        conn.commit()
        result = get_thread(tenant_id, thread_id)
        result["send_hint"] = {
            "channel": channel,
            "address": str(_g(row, "external_address") or ""),
            "subject": str(_g(row, "subject") or "Message from hotel"),
            "body": text,
            "should_send": bool(send),
        }
        return result
    finally:
        conn.close()


async def deliver_outbound_hint(hint: dict | None) -> dict | None:
    """Optionally send a staff reply via configured email/SMS/WhatsApp providers."""
    if not hint or not hint.get("should_send"):
        return None
    address = str(hint.get("address") or "").strip()
    if not address:
        return {"status": "skipped", "reason": "no_address"}
    channel = str(hint.get("channel") or "email")
    body = str(hint.get("body") or "")
    subject = str(hint.get("subject") or "Message from hotel")
    try:
        from notifications import channels as ch
        creds = ch.load_messaging_credentials()
        if channel == "email":
            return await ch.send_email(to=address, subject=subject, body=body, creds=creds)
        if channel == "sms":
            return await ch.send_sms(to=address, body=body, creds=creds)
        if channel == "whatsapp":
            return await ch.send_whatsapp(to=address, body=body, creds=creds)
        return {"status": "skipped", "reason": f"channel_{channel}_manual"}
    except Exception as exc:
        return {"status": "failed", "error": str(exc)}


def ingest_inbound(
    *,
    tenant_id: str | None,
    channel: str,
    from_address: str,
    body: str,
    provider_message_id: str | None = None,
    hotel_id: str | None = None,
) -> dict:
    """Create or append to a thread for an inbound guest message."""
    text = (body or "").strip()
    if not text:
        raise ValueError("Empty message")
    channel = (channel or "other").lower()
    if channel not in ("email", "whatsapp", "sms", "phone", "other"):
        channel = "other"
    conn = _erp()
    try:
        ensure_schema(conn)
        if not tenant_id:
            # Best-effort: match guest phone/email across tenants is unsafe; require tenant.
            raise ValueError("tenant_id required for inbound ingest")
        hid = hotel_id or _hotel_id(conn, tenant_id)
        guest_id = None
        addr = (from_address or "").strip()
        if addr:
            like = addr.replace("whatsapp:", "").replace("+", "").strip()
            g = conn.execute(
                """SELECT id FROM hospitalityclaw_guest
                   WHERE tenant_id = ?
                     AND (
                       LOWER(COALESCE(email,'')) = LOWER(?)
                       OR REPLACE(REPLACE(COALESCE(phone,''),'+',''),' ','') LIKE ?
                     )
                   LIMIT 1""",
                (tenant_id, addr, f"%{like[-10:]}%" if len(like) >= 7 else like),
            ).fetchone()
            if g:
                guest_id = str(_g(g, "id"))
        existing = None
        if addr:
            existing = conn.execute(
                """SELECT id FROM hospitalityclaw_message_thread
                   WHERE tenant_id = ? AND channel = ?
                     AND external_address = ? AND status != 'closed'
                   ORDER BY last_message_at DESC LIMIT 1""",
                (tenant_id, channel, addr),
            ).fetchone()
        now = _now()
        if existing:
            tid = str(_g(existing, "id"))
        else:
            tid = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO hospitalityclaw_message_thread
                   (id, tenant_id, hotel_id, guest_id, channel, external_address,
                    subject, status, last_message_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)""",
                (
                    tid, tenant_id, hid, guest_id, channel, addr or None,
                    f"Inbound {channel}", now, now, now,
                ),
            )
        mid = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_message
               (id, tenant_id, thread_id, direction, body, channel,
                provider_message_id, created_at)
               VALUES (?, ?, ?, 'inbound', ?, ?, ?, ?)""",
            (mid, tenant_id, tid, text, channel, provider_message_id, now),
        )
        conn.execute(
            """UPDATE hospitalityclaw_message_thread
               SET last_message_at = ?, status = 'open', updated_at = ?,
                   guest_id = COALESCE(guest_id, ?)
               WHERE id = ?""",
            (now, now, guest_id, tid),
        )
        conn.commit()
        return {"status": "ok", "thread_id": tid, "message_id": mid}
    finally:
        conn.close()


def update_thread_status(tenant_id: str, thread_id: str, status: str) -> dict:
    if status not in ("open", "pending", "closed"):
        raise ValueError("Invalid status")
    conn = _erp()
    try:
        ensure_schema(conn)
        cur = conn.execute(
            """UPDATE hospitalityclaw_message_thread
               SET status = ?, updated_at = ?
               WHERE id = ? AND tenant_id = ?""",
            (status, _now(), thread_id, tenant_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Thread not found")
        conn.commit()
        return get_thread(tenant_id, thread_id)
    finally:
        conn.close()
