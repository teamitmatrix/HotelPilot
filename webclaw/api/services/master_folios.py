"""Master / city ledger folios and charge routing to company accounts."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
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


def list_accounts(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_account WHERE tenant_id = ?"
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
                "account_type": str(_g(r, "account_type") or "company"),
                "email": _g(r, "email"),
                "phone": _g(r, "phone"),
                "billing_address": _g(r, "billing_address"),
                "notes": _g(r, "notes"),
                "is_active": bool(int(_g(r, "is_active") or 0)),
            }
            for r in conn.execute(sql, params).fetchall()
        ]
    finally:
        conn.close()


def save_account(tenant_id: str, body: dict) -> dict:
    hotel_id = str(body.get("hotel_id") or "").strip()
    name = str(body.get("name") or "").strip()
    if not hotel_id or not name:
        raise ValueError("hotel_id and name are required")
    account_type = str(body.get("account_type") or "company")
    if account_type not in ("company", "travel_agent", "other"):
        raise ValueError("account_type must be company, travel_agent, or other")
    aid = str(body.get("id") or "").strip() or str(uuid.uuid4())
    conn = _erp()
    try:
        ensure_schema(conn)
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_account WHERE id = ? AND tenant_id = ?",
            (aid, tenant_id),
        ).fetchone()
        fields = (
            hotel_id, name, account_type,
            body.get("email"), body.get("phone"),
            body.get("billing_address"), body.get("notes"),
            1 if body.get("is_active", True) else 0,
        )
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_account
                   SET hotel_id=?, name=?, account_type=?, email=?, phone=?,
                       billing_address=?, notes=?, is_active=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND tenant_id=?""",
                (*fields, aid, tenant_id),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_account
                   (id, tenant_id, hotel_id, name, account_type, email, phone,
                    billing_address, notes, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (aid, tenant_id, *fields),
            )
        conn.commit()
        items = list_accounts(tenant_id, hotel_id=hotel_id)
        return next((a for a in items if a["id"] == aid), {"id": aid})
    finally:
        conn.close()


def list_master_folios(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = """SELECT f.*, a.name AS account_name, a.account_type
                 FROM hospitalityclaw_folio f
                 LEFT JOIN hospitalityclaw_account a ON a.id = f.account_id
                 WHERE f.tenant_id = ?
                   AND COALESCE(f.folio_kind, 'guest') IN ('master', 'city')"""
        params: list[Any] = [tenant_id]
        # hotel filter via account or company — folios may lack hotel_id; join via account
        if hotel_id:
            sql += " AND (a.hotel_id = ? OR f.account_id IS NULL OR a.hotel_id IS NULL)"
            params.append(hotel_id)
        sql += " ORDER BY f.created_at DESC"
        rows = conn.execute(sql, params).fetchall()
        out = []
        for r in rows:
            fid = str(_g(r, "id"))
            children = conn.execute(
                """SELECT COUNT(*) FROM hospitalityclaw_folio
                   WHERE tenant_id = ? AND parent_folio_id = ?""",
                (tenant_id, fid),
            ).fetchone()[0]
            out.append({
                "id": fid,
                "folio_kind": str(_g(r, "folio_kind") or "master"),
                "status": str(_g(r, "status") or "open"),
                "balance": _money(_g(r, "balance")),
                "company_name": _g(r, "company_name") or _g(r, "account_name"),
                "account_id": _g(r, "account_id"),
                "account_name": _g(r, "account_name"),
                "account_type": _g(r, "account_type"),
                "child_folios": int(children or 0),
                "created_at": _g(r, "created_at"),
            })
        return out
    finally:
        conn.close()


def create_master_folio(tenant_id: str, body: dict) -> dict:
    company_name = str(body.get("company_name") or "").strip()
    account_id = str(body.get("account_id") or "").strip() or None
    folio_kind = str(body.get("folio_kind") or "master")
    if folio_kind not in ("master", "city"):
        folio_kind = "master"
    hotel_id = str(body.get("hotel_id") or "").strip() or None

    conn = _erp()
    try:
        ensure_schema(conn)
        if account_id:
            acc = conn.execute(
                "SELECT * FROM hospitalityclaw_account WHERE id = ? AND tenant_id = ?",
                (account_id, tenant_id),
            ).fetchone()
            if not acc:
                raise ValueError("Account not found")
            company_name = company_name or str(_g(acc, "name") or "")
            hotel_id = hotel_id or str(_g(acc, "hotel_id") or "")
        if not company_name:
            raise ValueError("company_name or account_id is required")

        # Ensure a guest row for folio FK if required by older schemas
        guest_id = None
        try:
            from hospitalityclaw.init_db import _table_columns
            cols = _table_columns(conn, "hospitalityclaw_folio") or []
        except Exception:
            cols = []
        guest_required = "guest_id" in cols
        # After p2b migration guest_id is nullable; still create contact guest for history
        g = conn.execute(
            """SELECT id FROM hospitalityclaw_guest
               WHERE tenant_id = ? AND company_name = ?
               ORDER BY created_at LIMIT 1""",
            (tenant_id, company_name),
        ).fetchone()
        if g:
            guest_id = _g(g, "id")
        else:
            guest_id = str(uuid.uuid4())
            parts = company_name.split(None, 1)
            first = parts[0][:80]
            last = parts[1][:80] if len(parts) > 1 else "Account"
            try:
                conn.execute(
                    """INSERT INTO hospitalityclaw_guest
                       (id, tenant_id, first_name, last_name, company_name)
                       VALUES (?, ?, ?, ?, ?)""",
                    (guest_id, tenant_id, first, last, company_name),
                )
            except Exception:
                conn.execute(
                    """INSERT INTO hospitalityclaw_guest
                       (id, tenant_id, first_name, last_name)
                       VALUES (?, ?, ?, ?)""",
                    (guest_id, tenant_id, first, last),
                )

        fid = str(uuid.uuid4())
        if "folio_kind" in cols:
            conn.execute(
                """INSERT INTO hospitalityclaw_folio
                   (id, tenant_id, reservation_id, guest_id, status, balance,
                    folio_kind, company_name, account_id)
                   VALUES (?, ?, NULL, ?, 'open', '0', ?, ?, ?)""",
                (fid, tenant_id, guest_id, folio_kind, company_name, account_id),
            )
        else:
            # Fallback: attach to a synthetic reservation if NOT NULL forced
            raise ValueError("Master folio schema not migrated — restart API to migrate")
        conn.commit()
        items = list_master_folios(tenant_id, hotel_id=hotel_id)
        return next((f for f in items if f["id"] == fid), {"id": fid})
    finally:
        conn.close()


def get_master_folio(tenant_id: str, folio_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            """SELECT f.*, a.name AS account_name, a.account_type
               FROM hospitalityclaw_folio f
               LEFT JOIN hospitalityclaw_account a ON a.id = f.account_id
               WHERE f.id = ? AND f.tenant_id = ?""",
            (folio_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Folio not found")
        kind = str(_g(row, "folio_kind") or "guest")
        charges = conn.execute(
            """SELECT * FROM hospitalityclaw_folio_charge
               WHERE tenant_id = ? AND folio_id = ?
               ORDER BY posting_date, created_at""",
            (tenant_id, folio_id),
        ).fetchall()
        children = conn.execute(
            """SELECT f.id, f.balance, f.status, f.reservation_id,
                      g.first_name, g.last_name
               FROM hospitalityclaw_folio f
               LEFT JOIN hospitalityclaw_guest g ON g.id = f.guest_id
               WHERE f.tenant_id = ? AND f.parent_folio_id = ?""",
            (tenant_id, folio_id),
        ).fetchall()
        return {
            "id": folio_id,
            "folio_kind": kind,
            "status": _g(row, "status"),
            "balance": _money(_g(row, "balance")),
            "company_name": _g(row, "company_name") or _g(row, "account_name"),
            "account_id": _g(row, "account_id"),
            "account_name": _g(row, "account_name"),
            "charges": [
                {
                    "id": str(_g(c, "id")),
                    "description": _g(c, "description"),
                    "amount": _money(_g(c, "amount")),
                    "charge_type": _g(c, "charge_type"),
                    "posting_date": _g(c, "posting_date"),
                }
                for c in charges
            ],
            "child_folios": [
                {
                    "id": str(_g(c, "id")),
                    "balance": _money(_g(c, "balance")),
                    "status": _g(c, "status"),
                    "reservation_id": _g(c, "reservation_id"),
                    "guest_name": f"{_g(c, 'first_name') or ''} {_g(c, 'last_name') or ''}".strip(),
                }
                for c in children
            ],
        }
    finally:
        conn.close()


def link_folio_to_master(tenant_id: str, folio_id: str, master_folio_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        master = conn.execute(
            """SELECT id, folio_kind FROM hospitalityclaw_folio
               WHERE id = ? AND tenant_id = ?""",
            (master_folio_id, tenant_id),
        ).fetchone()
        if not master or str(_g(master, "folio_kind") or "") not in ("master", "city"):
            raise ValueError("Master folio not found")
        child = conn.execute(
            "SELECT id FROM hospitalityclaw_folio WHERE id = ? AND tenant_id = ?",
            (folio_id, tenant_id),
        ).fetchone()
        if not child:
            raise ValueError("Guest folio not found")
        conn.execute(
            """UPDATE hospitalityclaw_folio
               SET parent_folio_id = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (master_folio_id, folio_id, tenant_id),
        )
        conn.commit()
        return get_master_folio(tenant_id, master_folio_id)
    finally:
        conn.close()


def transfer_charge_to_master(
    tenant_id: str,
    *,
    charge_id: str,
    master_folio_id: str,
) -> dict:
    """Move a guest folio charge onto the master/city folio."""
    conn = _erp()
    try:
        ensure_schema(conn)
        charge = conn.execute(
            """SELECT * FROM hospitalityclaw_folio_charge
               WHERE id = ? AND tenant_id = ?""",
            (charge_id, tenant_id),
        ).fetchone()
        if not charge:
            raise ValueError("Charge not found")
        src_folio_id = str(_g(charge, "folio_id"))
        master = conn.execute(
            """SELECT * FROM hospitalityclaw_folio
               WHERE id = ? AND tenant_id = ?
                 AND COALESCE(folio_kind, 'guest') IN ('master', 'city')""",
            (master_folio_id, tenant_id),
        ).fetchone()
        if not master:
            raise ValueError("Master folio not found")
        if str(_g(master, "status")) != "open":
            raise ValueError("Master folio is not open")

        amount = _dec(_g(charge, "amount"))
        desc = str(_g(charge, "description") or "Transferred charge")
        posting = str(_g(charge, "posting_date") or date_today())
        ctype = str(_g(charge, "charge_type") or "other")

        # Zero out / reverse on source
        conn.execute(
            """UPDATE hospitalityclaw_folio_charge
               SET description = ?, amount = '0'
               WHERE id = ?""",
            (f"[transferred] {desc}", charge_id),
        )
        src = conn.execute(
            "SELECT balance FROM hospitalityclaw_folio WHERE id = ?", (src_folio_id,),
        ).fetchone()
        src_bal = _dec(_g(src, "balance")) - amount
        conn.execute(
            """UPDATE hospitalityclaw_folio SET balance = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (_money(src_bal), src_folio_id),
        )

        new_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO hospitalityclaw_folio_charge
               (id, tenant_id, folio_id, description, amount, charge_type, posting_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                new_id, tenant_id, master_folio_id,
                f"{desc} (from folio {src_folio_id[:8]})",
                _money(amount), ctype, posting,
            ),
        )
        mbal = _dec(_g(master, "balance")) + amount
        conn.execute(
            """UPDATE hospitalityclaw_folio SET balance = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (_money(mbal), master_folio_id),
        )
        # Ensure parent link
        conn.execute(
            """UPDATE hospitalityclaw_folio
               SET parent_folio_id = COALESCE(parent_folio_id, ?),
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (master_folio_id, src_folio_id, tenant_id),
        )
        conn.commit()
        return {
            "status": "ok",
            "transferred_charge_id": new_id,
            "master_folio_id": master_folio_id,
            "amount": _money(amount),
        }
    finally:
        conn.close()


def date_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()
