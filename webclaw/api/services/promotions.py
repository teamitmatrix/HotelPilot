"""Hotel promotions (promo codes) and packages."""
from __future__ import annotations

import json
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


def _ser_promo(row) -> dict:
    return {
        "id": str(_g(row, "id")),
        "hotel_id": str(_g(row, "hotel_id")),
        "code": str(_g(row, "code") or ""),
        "name": str(_g(row, "name") or ""),
        "description": _g(row, "description"),
        "discount_type": str(_g(row, "discount_type") or "percent"),
        "discount_value": _money(_g(row, "discount_value")),
        "start_date": _g(row, "start_date"),
        "end_date": _g(row, "end_date"),
        "min_nights": int(_g(row, "min_nights") or 1),
        "max_uses": _g(row, "max_uses"),
        "used_count": int(_g(row, "used_count") or 0),
        "is_active": bool(int(_g(row, "is_active") or 0)),
        "package_id": _g(row, "package_id"),
        "created_at": _g(row, "created_at"),
        "updated_at": _g(row, "updated_at"),
    }


def _ser_package(row) -> dict:
    raw = _g(row, "inclusions_json") or "[]"
    try:
        inclusions = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except Exception:
        inclusions = []
    if not isinstance(inclusions, list):
        inclusions = []
    return {
        "id": str(_g(row, "id")),
        "hotel_id": str(_g(row, "hotel_id")),
        "code": str(_g(row, "code") or ""),
        "name": str(_g(row, "name") or ""),
        "description": _g(row, "description"),
        "inclusions": inclusions,
        "rate_plan_id": _g(row, "rate_plan_id"),
        "nightly_addon": _money(_g(row, "nightly_addon")),
        "start_date": _g(row, "start_date"),
        "end_date": _g(row, "end_date"),
        "is_active": bool(int(_g(row, "is_active") or 0)),
        "created_at": _g(row, "created_at"),
        "updated_at": _g(row, "updated_at"),
    }


def list_promotions(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_promotion WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        sql += " ORDER BY created_at DESC"
        return [_ser_promo(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def list_packages(tenant_id: str, hotel_id: str | None = None) -> list[dict]:
    conn = _erp()
    try:
        ensure_schema(conn)
        sql = "SELECT * FROM hospitalityclaw_package WHERE tenant_id = ?"
        params: list[Any] = [tenant_id]
        if hotel_id:
            sql += " AND hotel_id = ?"
            params.append(hotel_id)
        sql += " ORDER BY created_at DESC"
        return [_ser_package(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def save_promotion(tenant_id: str, body: dict) -> dict:
    hotel_id = str(body.get("hotel_id") or "").strip()
    code = str(body.get("code") or "").strip().upper()
    name = str(body.get("name") or "").strip()
    if not hotel_id or not code or not name:
        raise ValueError("hotel_id, code, and name are required")
    discount_type = str(body.get("discount_type") or "percent").strip().lower()
    if discount_type not in ("percent", "fixed"):
        raise ValueError("discount_type must be percent or fixed")
    discount_value = _money(body.get("discount_value") or "0")
    if _dec(discount_value) < 0:
        raise ValueError("discount_value cannot be negative")
    promo_id = str(body.get("id") or "").strip() or str(uuid.uuid4())
    is_active = 1 if body.get("is_active", True) else 0
    max_uses = body.get("max_uses")
    max_uses_i = int(max_uses) if max_uses not in (None, "") else None

    conn = _erp()
    try:
        ensure_schema(conn)
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_promotion WHERE id = ? AND tenant_id = ?",
            (promo_id, tenant_id),
        ).fetchone()
        fields = (
            hotel_id, code, name, body.get("description"),
            discount_type, discount_value,
            body.get("start_date") or None, body.get("end_date") or None,
            int(body.get("min_nights") or 1), max_uses_i, is_active,
            body.get("package_id") or None,
        )
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_promotion
                   SET hotel_id=?, code=?, name=?, description=?, discount_type=?, discount_value=?,
                       start_date=?, end_date=?, min_nights=?, max_uses=?, is_active=?, package_id=?,
                       updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND tenant_id=?""",
                (*fields, promo_id, tenant_id),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_promotion
                   (id, tenant_id, hotel_id, code, name, description, discount_type, discount_value,
                    start_date, end_date, min_nights, max_uses, is_active, package_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (promo_id, tenant_id, *fields),
            )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_promotion WHERE id = ?", (promo_id,),
        ).fetchone()
        return _ser_promo(row)
    finally:
        conn.close()


def save_package(tenant_id: str, body: dict) -> dict:
    hotel_id = str(body.get("hotel_id") or "").strip()
    code = str(body.get("code") or "").strip().upper()
    name = str(body.get("name") or "").strip()
    if not hotel_id or not code or not name:
        raise ValueError("hotel_id, code, and name are required")
    inclusions = body.get("inclusions") or []
    if isinstance(inclusions, str):
        inclusions = [x.strip() for x in inclusions.split(",") if x.strip()]
    if not isinstance(inclusions, list):
        inclusions = []
    pkg_id = str(body.get("id") or "").strip() or str(uuid.uuid4())
    is_active = 1 if body.get("is_active", True) else 0

    conn = _erp()
    try:
        ensure_schema(conn)
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_package WHERE id = ? AND tenant_id = ?",
            (pkg_id, tenant_id),
        ).fetchone()
        fields = (
            hotel_id, code, name, body.get("description"),
            json.dumps(inclusions), body.get("rate_plan_id") or None,
            _money(body.get("nightly_addon") or "0"),
            body.get("start_date") or None, body.get("end_date") or None, is_active,
        )
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_package
                   SET hotel_id=?, code=?, name=?, description=?, inclusions_json=?,
                       rate_plan_id=?, nightly_addon=?, start_date=?, end_date=?, is_active=?,
                       updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND tenant_id=?""",
                (*fields, pkg_id, tenant_id),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_package
                   (id, tenant_id, hotel_id, code, name, description, inclusions_json,
                    rate_plan_id, nightly_addon, start_date, end_date, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (pkg_id, tenant_id, *fields),
            )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM hospitalityclaw_package WHERE id = ?", (pkg_id,),
        ).fetchone()
        return _ser_package(row)
    finally:
        conn.close()


def delete_promotion(tenant_id: str, promo_id: str) -> None:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            "DELETE FROM hospitalityclaw_promotion WHERE id = ? AND tenant_id = ?",
            (promo_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_package(tenant_id: str, package_id: str) -> None:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            "DELETE FROM hospitalityclaw_package WHERE id = ? AND tenant_id = ?",
            (package_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()


def validate_promo(
    tenant_id: str,
    hotel_id: str,
    code: str,
    *,
    check_in: str | None = None,
    check_out: str | None = None,
) -> dict:
    code = (code or "").strip().upper()
    if not code:
        raise ValueError("promo code required")
    conn = _erp()
    try:
        ensure_schema(conn)
        row = conn.execute(
            """SELECT * FROM hospitalityclaw_promotion
               WHERE tenant_id = ? AND hotel_id = ? AND upper(code) = ? AND is_active = 1""",
            (tenant_id, hotel_id, code),
        ).fetchone()
        if not row:
            raise ValueError("Invalid or inactive promo code")
        today = date.today().isoformat()
        start = _g(row, "start_date")
        end = _g(row, "end_date")
        if start and today < str(start)[:10]:
            raise ValueError("Promo code is not active yet")
        if end and today > str(end)[:10]:
            raise ValueError("Promo code has expired")
        max_uses = _g(row, "max_uses")
        used = int(_g(row, "used_count") or 0)
        if max_uses not in (None, "") and used >= int(max_uses):
            raise ValueError("Promo code usage limit reached")
        min_nights = int(_g(row, "min_nights") or 1)
        if check_in and check_out:
            nights = max(1, (date.fromisoformat(check_out[:10]) - date.fromisoformat(check_in[:10])).days)
            if nights < min_nights:
                raise ValueError(f"Promo requires at least {min_nights} night(s)")
        return _ser_promo(row)
    finally:
        conn.close()


def compute_discount(promo: dict, room_subtotal: Decimal, nights: int) -> Decimal:
    kind = str(promo.get("discount_type") or "percent")
    value = _dec(promo.get("discount_value"))
    if kind == "fixed":
        # Fixed amount off the stay (not per night)
        disc = value
    else:
        disc = (room_subtotal * value / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if disc > room_subtotal:
        disc = room_subtotal
    if disc < 0:
        disc = Decimal("0")
    return disc


def increment_usage(conn, tenant_id: str, hotel_id: str, code: str) -> None:
    conn.execute(
        """UPDATE hospitalityclaw_promotion
           SET used_count = COALESCE(used_count, 0) + 1, updated_at = CURRENT_TIMESTAMP
           WHERE tenant_id = ? AND hotel_id = ? AND upper(code) = ?""",
        (tenant_id, hotel_id, code.strip().upper()),
    )
