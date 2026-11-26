"""Guest reputation / review management (manual + stub sync)."""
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


def _dec(val) -> Decimal:
    try:
        return Decimal(str(val or "0"))
    except Exception:
        return Decimal("0")


def _money(val) -> str:
    return str(_dec(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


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


def _sentiment_from_rating(rating: Decimal, max_rating: Decimal = Decimal("5")) -> str:
    if max_rating <= 0:
        return "unknown"
    ratio = float(rating / max_rating)
    if ratio >= 0.7:
        return "positive"
    if ratio >= 0.4:
        return "neutral"
    return "negative"


def _row_review(r) -> dict:
    return {
        "id": str(_g(r, "id")),
        "hotel_id": _g(r, "hotel_id"),
        "connection_id": _g(r, "connection_id"),
        "reservation_id": _g(r, "reservation_id"),
        "guest_id": _g(r, "guest_id"),
        "provider": _g(r, "provider"),
        "external_id": _g(r, "external_id"),
        "rating": _g(r, "rating"),
        "max_rating": _g(r, "max_rating") or "5",
        "title": _g(r, "title"),
        "body": _g(r, "body"),
        "author_name": _g(r, "author_name"),
        "language": _g(r, "language"),
        "reviewed_at": _g(r, "reviewed_at"),
        "responded_at": _g(r, "responded_at"),
        "response_body": _g(r, "response_body"),
        "sentiment": _g(r, "sentiment"),
        "status": _g(r, "status"),
        "created_at": _g(r, "created_at"),
        "updated_at": _g(r, "updated_at"),
    }


def list_connections(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_review_connection
               WHERE tenant_id = ? AND hotel_id = ?
               ORDER BY provider""",
            (tenant_id, hid),
        ).fetchall()
        return {
            "status": "ok",
            "hotel_id": hid,
            "connections": [
                {
                    "id": str(_g(r, "id")),
                    "provider": _g(r, "provider"),
                    "status": _g(r, "status"),
                    "external_property_id": _g(r, "external_property_id"),
                    "api_base_url": _g(r, "api_base_url"),
                    "api_key_configured": bool(_g(r, "api_key")),
                    "last_sync_at": _g(r, "last_sync_at"),
                    "last_error": _g(r, "last_error"),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def save_connection(tenant_id: str, body: dict) -> dict:
    provider = str(body.get("provider") or "manual").strip().lower()
    if provider not in ("manual", "google", "booking_com", "tripadvisor", "stub"):
        raise ValueError("provider must be manual, google, booking_com, tripadvisor, or stub")
    status = str(body.get("status") or "connected").strip().lower()
    if status not in ("connected", "disconnected", "error"):
        raise ValueError("status must be connected or disconnected")
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        existing = conn.execute(
            """SELECT id, api_key FROM hospitalityclaw_review_connection
               WHERE tenant_id = ? AND hotel_id = ? AND provider = ?""",
            (tenant_id, hid, provider),
        ).fetchone()
        api_key = body.get("api_key")
        if existing and (api_key is None or str(api_key).strip() == ""):
            api_key = _g(existing, "api_key")
        external = str(body.get("external_property_id") or "").strip() or None
        base = str(body.get("api_base_url") or "").strip() or None
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_review_connection
                   SET status = ?, external_property_id = ?, api_key = ?, api_base_url = ?,
                       last_error = NULL, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (status, external, api_key or "", base, _g(existing, "id")),
            )
            row_id = str(_g(existing, "id"))
        else:
            row_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO hospitalityclaw_review_connection
                   (id, tenant_id, hotel_id, provider, status, external_property_id,
                    api_key, api_base_url)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (row_id, tenant_id, hid, provider, status, external, api_key or "", base),
            )
        conn.commit()
        return {"status": "ok", "id": row_id, "provider": provider}
    finally:
        conn.close()


def list_reviews(
    tenant_id: str,
    *,
    hotel_id: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    provider: str | None = None,
    status: str | None = None,
    limit: int = 200,
) -> dict:
    today = date.today()
    start = date.fromisoformat(from_date) if from_date else today.replace(day=1)
    end = date.fromisoformat(to_date) if to_date else today
    if end < start:
        raise ValueError("to_date must be on or after from_date")
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        sql = """SELECT * FROM hospitalityclaw_review
                 WHERE tenant_id = ? AND hotel_id = ?
                   AND date(COALESCE(reviewed_at, created_at)) >= date(?)
                   AND date(COALESCE(reviewed_at, created_at)) <= date(?)"""
        params: list[Any] = [tenant_id, hid, start.isoformat(), end.isoformat()]
        if provider:
            sql += " AND provider = ?"
            params.append(provider)
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY COALESCE(reviewed_at, created_at) DESC LIMIT ?"
        params.append(max(1, min(int(limit or 200), 500)))
        rows = [_row_review(r) for r in conn.execute(sql, params).fetchall()]
        open_count = sum(1 for r in rows if r["status"] == "open")
        responded = sum(1 for r in rows if r["status"] == "responded")
        avg = Decimal("0")
        if rows:
            avg = sum((_dec(r["rating"]) for r in rows), Decimal("0")) / Decimal(len(rows))
        return {
            "status": "ok",
            "hotel_id": hid,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "review_count": len(rows),
                "open_count": open_count,
                "responded_count": responded,
                "avg_rating": _money(avg),
                "response_rate": round((responded / len(rows)) * 100, 1) if rows else 0,
            },
            "reviews": rows,
        }
    finally:
        conn.close()


def upsert_review(tenant_id: str, body: dict) -> dict:
    rating = _dec(body.get("rating"))
    if rating <= 0:
        raise ValueError("rating is required")
    max_rating = _dec(body.get("max_rating") or 5) or Decimal("5")
    provider = str(body.get("provider") or "manual").strip().lower() or "manual"
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        review_id = str(body.get("id") or uuid.uuid4())
        external_id = str(body.get("external_id") or f"manual-{review_id}").strip()
        sentiment = str(body.get("sentiment") or "").strip().lower()
        if sentiment not in ("positive", "neutral", "negative", "unknown"):
            sentiment = _sentiment_from_rating(rating, max_rating)
        reviewed_at = str(body.get("reviewed_at") or date.today().isoformat())
        existing = conn.execute(
            """SELECT id FROM hospitalityclaw_review
               WHERE tenant_id = ? AND provider = ? AND external_id = ?""",
            (tenant_id, provider, external_id),
        ).fetchone()
        if existing:
            review_id = str(_g(existing, "id"))
            conn.execute(
                """UPDATE hospitalityclaw_review
                   SET rating = ?, max_rating = ?, title = ?, body = ?, author_name = ?,
                       language = ?, reviewed_at = ?, sentiment = ?,
                       reservation_id = COALESCE(?, reservation_id),
                       guest_id = COALESCE(?, guest_id),
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (
                    _money(rating), _money(max_rating),
                    body.get("title"), body.get("body"), body.get("author_name"),
                    body.get("language"), reviewed_at, sentiment,
                    body.get("reservation_id"), body.get("guest_id"),
                    review_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_review
                   (id, tenant_id, hotel_id, connection_id, reservation_id, guest_id,
                    provider, external_id, rating, max_rating, title, body, author_name,
                    language, reviewed_at, sentiment, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open')""",
                (
                    review_id, tenant_id, hid, body.get("connection_id"),
                    body.get("reservation_id"), body.get("guest_id"),
                    provider, external_id, _money(rating), _money(max_rating),
                    body.get("title"), body.get("body"), body.get("author_name"),
                    body.get("language"), reviewed_at, sentiment,
                ),
            )
        conn.commit()
        return {"status": "ok", "id": review_id}
    finally:
        conn.close()


def respond_to_review(tenant_id: str, review_id: str, response_body: str) -> dict:
    text = str(response_body or "").strip()
    if not text:
        raise ValueError("response_body is required")
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            """SELECT id FROM hospitalityclaw_review
               WHERE id = ? AND tenant_id = ?""",
            (review_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Review not found")
        stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        conn.execute(
            """UPDATE hospitalityclaw_review
               SET response_body = ?, responded_at = ?, status = 'responded',
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (text, stamp, review_id),
        )
        conn.commit()
        return {"status": "ok", "id": review_id, "responded_at": stamp}
    finally:
        conn.close()


def sync_reviews_stub(tenant_id: str, hotel_id: str | None = None) -> dict:
    """Parity stub: mark connections synced and optionally seed a sample review."""
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        links = conn.execute(
            """SELECT * FROM hospitalityclaw_review_connection
               WHERE tenant_id = ? AND hotel_id = ? AND status = 'connected'
                 AND provider IN ('stub','google','booking_com','tripadvisor')""",
            (tenant_id, hid),
        ).fetchall()
        inserted = 0
        for link in links:
            provider = str(_g(link, "provider"))
            conn.execute(
                """UPDATE hospitalityclaw_review_connection
                   SET last_sync_at = ?, last_error = NULL, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (stamp, _g(link, "id")),
            )
            if provider == "stub":
                external = f"stub-{date.today().isoformat()}"
                exists = conn.execute(
                    """SELECT id FROM hospitalityclaw_review
                       WHERE tenant_id = ? AND provider = ? AND external_id = ?""",
                    (tenant_id, provider, external),
                ).fetchone()
                if not exists:
                    upsert_payload = {
                        "hotel_id": hid,
                        "connection_id": _g(link, "id"),
                        "provider": "stub",
                        "external_id": external,
                        "rating": "4.5",
                        "title": "Great stay",
                        "body": "Stub sync sample review for reputation trends.",
                        "author_name": "Sample Guest",
                        "reviewed_at": date.today().isoformat(),
                    }
                    # inline insert without nested connection
                    rid = str(uuid.uuid4())
                    conn.execute(
                        """INSERT INTO hospitalityclaw_review
                           (id, tenant_id, hotel_id, connection_id, provider, external_id,
                            rating, max_rating, title, body, author_name, reviewed_at,
                            sentiment, status)
                           VALUES (?, ?, ?, ?, 'stub', ?, '4.50', '5.00', ?, ?, ?, ?,
                                   'positive', 'open')""",
                        (
                            rid, tenant_id, hid, _g(link, "id"), external,
                            upsert_payload["title"], upsert_payload["body"],
                            upsert_payload["author_name"], upsert_payload["reviewed_at"],
                        ),
                    )
                    inserted += 1
        conn.commit()
        return {
            "status": "ok",
            "synced_connections": len(links),
            "inserted_reviews": inserted,
            "synced_at": stamp,
            "message": "Stub sync complete (no live Google/Tripadvisor calls).",
        }
    finally:
        conn.close()
