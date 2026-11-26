"""Guest upsell offers — room upgrade and late checkout."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import db


KINDS = ("room_upgrade", "late_checkout")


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


def list_offers(tenant_id: str, hotel_id: str | None = None, *, enabled_only: bool = False) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT * FROM hospitalityclaw_upsell_offer
                 WHERE tenant_id = ?"""
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        if enabled_only:
            sql += " AND enabled = 1"
        sql += " ORDER BY sort_order ASC, kind ASC, created_at ASC"
        rows = conn.execute(sql, params).fetchall()
        return [
            {
                "id": str(_g(r, "id")),
                "hotel_id": str(_g(r, "hotel_id") or ""),
                "kind": str(_g(r, "kind") or ""),
                "title": str(_g(r, "title") or ""),
                "description": str(_g(r, "description") or ""),
                "amount": _money(_g(r, "amount")),
                "currency": _g(r, "currency"),
                "enabled": bool(int(_g(r, "enabled") or 0)),
                "sort_order": int(_g(r, "sort_order") or 0),
                "created_at": _g(r, "created_at"),
                "updated_at": _g(r, "updated_at"),
            }
            for r in rows
        ]
    finally:
        conn.close()


def upsert_offer(
    tenant_id: str,
    *,
    hotel_id: str,
    kind: str,
    title: str,
    amount: str | float | Decimal,
    description: str | None = None,
    currency: str | None = None,
    enabled: bool = True,
    sort_order: int = 0,
    offer_id: str | None = None,
) -> dict:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    title = (title or "").strip()
    if not title:
        raise ValueError("title is required")
    amt = _money(amount)
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel = conn.execute(
            "SELECT id, currency FROM hospitalityclaw_hotel WHERE id = ? AND tenant_id = ?",
            (hotel_id, tenant_id),
        ).fetchone()
        if not hotel:
            raise ValueError("Hotel not found")
        cur = currency or str(_g(hotel, "currency") or "USD")
        now = datetime.now(timezone.utc).isoformat()
        if offer_id:
            row = conn.execute(
                "SELECT id FROM hospitalityclaw_upsell_offer WHERE id = ? AND tenant_id = ?",
                (offer_id, tenant_id),
            ).fetchone()
            if not row:
                raise ValueError("Offer not found")
            conn.execute(
                """UPDATE hospitalityclaw_upsell_offer
                   SET hotel_id = ?, kind = ?, title = ?, description = ?, amount = ?,
                       currency = ?, enabled = ?, sort_order = ?, updated_at = ?
                   WHERE id = ? AND tenant_id = ?""",
                (
                    hotel_id, kind, title, description or "", amt, cur,
                    1 if enabled else 0, int(sort_order or 0), now, offer_id, tenant_id,
                ),
            )
            oid = offer_id
        else:
            oid = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO hospitalityclaw_upsell_offer
                   (id, tenant_id, hotel_id, kind, title, description, amount, currency,
                    enabled, sort_order, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    oid, tenant_id, hotel_id, kind, title, description or "", amt, cur,
                    1 if enabled else 0, int(sort_order or 0), now, now,
                ),
            )
        conn.commit()
        return {"id": oid, "hotel_id": hotel_id, "kind": kind, "title": title, "amount": amt}
    finally:
        conn.close()


def delete_offer(tenant_id: str, offer_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            "DELETE FROM hospitalityclaw_upsell_offer WHERE id = ? AND tenant_id = ?",
            (offer_id, tenant_id),
        )
        conn.commit()
        return {"deleted": True, "id": offer_id}
    finally:
        conn.close()


def offers_for_reservation(tenant_id: str, reservation_id: str) -> list[dict]:
    """Enabled offers for the reservation's hotel, excluding already-accepted kinds."""
    conn = _erp()
    try:
        ensure_schema(conn)
        res = conn.execute(
            """SELECT id, hotel_id, status FROM hospitalityclaw_reservation
               WHERE id = ? AND tenant_id = ?""",
            (reservation_id, tenant_id),
        ).fetchone()
        if not res:
            return []
        status = str(_g(res, "status") or "")
        if status not in ("reserved", "pre_checked_in", "checked_in"):
            return []
        hotel_id = str(_g(res, "hotel_id"))
        accepted = {
            str(_g(r, "offer_id"))
            for r in conn.execute(
                """SELECT offer_id FROM hospitalityclaw_upsell_acceptance
                   WHERE tenant_id = ? AND reservation_id = ? AND status = 'accepted'""",
                (tenant_id, reservation_id),
            ).fetchall()
        }
        offers = []
        for o in list_offers(tenant_id, hotel_id, enabled_only=True):
            if o["id"] in accepted:
                o = {**o, "already_accepted": True}
            else:
                o = {**o, "already_accepted": False}
            offers.append(o)
        return offers
    finally:
        conn.close()


def accept_offer(
    tenant_id: str,
    *,
    reservation_id: str,
    offer_id: str,
) -> dict:
    """Accept an upsell: post folio charge and record acceptance."""
    conn = _erp()
    try:
        ensure_schema(conn)
        res = conn.execute(
            """SELECT r.id, r.hotel_id, r.guest_id, r.status, r.check_out,
                      f.id AS folio_id, f.status AS folio_status
               FROM hospitalityclaw_reservation r
               LEFT JOIN hospitalityclaw_folio f
                 ON f.reservation_id = r.id AND f.tenant_id = r.tenant_id
                    AND f.status = 'open'
               WHERE r.id = ? AND r.tenant_id = ?
               ORDER BY f.created_at DESC LIMIT 1""",
            (reservation_id, tenant_id),
        ).fetchone()
        if not res:
            raise ValueError("Reservation not found")
        status = str(_g(res, "status") or "")
        if status not in ("reserved", "pre_checked_in", "checked_in"):
            raise ValueError(f"Cannot accept upsell in status '{status}'")
        offer = conn.execute(
            """SELECT * FROM hospitalityclaw_upsell_offer
               WHERE id = ? AND tenant_id = ? AND enabled = 1""",
            (offer_id, tenant_id),
        ).fetchone()
        if not offer:
            raise ValueError("Offer not found or disabled")
        if str(_g(offer, "hotel_id")) != str(_g(res, "hotel_id")):
            raise ValueError("Offer does not belong to this hotel")

        existing = conn.execute(
            """SELECT id FROM hospitalityclaw_upsell_acceptance
               WHERE tenant_id = ? AND reservation_id = ? AND offer_id = ?
                 AND status = 'accepted'""",
            (tenant_id, reservation_id, offer_id),
        ).fetchone()
        if existing:
            raise ValueError("Offer already accepted")

        folio_id = _g(res, "folio_id")
        if not folio_id:
            raise ValueError("No open folio for this reservation")

        amount = _money(_g(offer, "amount"))
        kind = str(_g(offer, "kind"))
        title = str(_g(offer, "title") or kind.replace("_", " ").title())
        desc = f"Upsell: {title}"
        charge_id = str(uuid.uuid4())
        today = datetime.now(timezone.utc).date().isoformat()

        bal = conn.execute(
            "SELECT balance FROM hospitalityclaw_folio WHERE id = ?",
            (folio_id,),
        ).fetchone()
        new_bal = Decimal(str(_g(bal, "balance") or "0")) + Decimal(amount)
        conn.execute(
            """INSERT INTO hospitalityclaw_folio_charge
               (id, tenant_id, folio_id, description, amount, charge_type, posting_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (charge_id, tenant_id, folio_id, desc, amount, "other", today),
        )
        conn.execute(
            """UPDATE hospitalityclaw_folio
               SET balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (str(new_bal.quantize(Decimal("0.01"))), folio_id),
        )

        # Late checkout: nudge reservation check_out +1 day when still future
        if kind == "late_checkout":
            try:
                from datetime import date as date_cls, timedelta
                cout = date_cls.fromisoformat(str(_g(res, "check_out"))[:10])
                # Keep same calendar day but note via notes; checkout time is hotel setting.
                # Optionally extend by 0 days — late checkout is same-day later departure.
                notes_row = conn.execute(
                    "SELECT notes FROM hospitalityclaw_reservation WHERE id = ?",
                    (reservation_id,),
                ).fetchone()
                notes = str(_g(notes_row, "notes") or "")
                tag = "[late_checkout]"
                if tag not in notes:
                    notes = (notes + " " + tag).strip()
                    conn.execute(
                        """UPDATE hospitalityclaw_reservation
                           SET notes = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                        (notes, reservation_id),
                    )
            except Exception:
                pass

        acc_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_upsell_acceptance
               (id, tenant_id, hotel_id, reservation_id, offer_id, kind, amount, status, folio_charge_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'accepted', ?)""",
            (
                acc_id, tenant_id, str(_g(res, "hotel_id")), reservation_id,
                offer_id, kind, amount, charge_id,
            ),
        )
        conn.commit()
        return {
            "status": "ok",
            "acceptance_id": acc_id,
            "offer_id": offer_id,
            "kind": kind,
            "amount": amount,
            "folio_charge_id": charge_id,
            "folio_id": folio_id,
        }
    finally:
        conn.close()
