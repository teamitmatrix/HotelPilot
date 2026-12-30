"""Public direct booking engine — commission-free website reservations."""
from __future__ import annotations

import json
import re
import secrets
import uuid
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import db

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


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
        import sys
        from env_loader import pms_root
        root = pms_root()
        if root not in sys.path:
            sys.path.insert(0, root)
        from hospitalityclaw.init_db import init_db
        init_db(conn)
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass


def _parse_settings(raw) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _hotel_by_slug(conn, slug: str):
    slug = (slug or "").strip().lower()
    if not slug or not _SLUG_RE.match(slug):
        return None
    rows = conn.execute(
        """SELECT id, tenant_id, name, currency, timezone, country, address, phone, email, settings_json
           FROM hospitalityclaw_hotel"""
    ).fetchall()
    for row in rows:
        settings = _parse_settings(_g(row, "settings_json"))
        be = settings.get("booking_engine") if isinstance(settings.get("booking_engine"), dict) else {}
        if not be:
            # Flat keys supported for older settings writers
            if str(settings.get("booking_slug") or "").strip().lower() == slug:
                enabled = str(settings.get("booking_enabled") or "1") not in ("0", "false", "no")
                if enabled:
                    return row, settings
            continue
        if str(be.get("slug") or "").strip().lower() == slug and be.get("enabled", True):
            return row, settings
    return None


def get_public_hotel(slug: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        found = _hotel_by_slug(conn, slug)
        if not found:
            raise ValueError("Booking page not found or disabled")
        hotel, settings = found
        be = settings.get("booking_engine") if isinstance(settings.get("booking_engine"), dict) else {}
        return {
            "slug": slug,
            "hotel_id": _g(hotel, "id"),
            "tenant_id": _g(hotel, "tenant_id"),
            "name": _g(hotel, "name"),
            "currency": _g(hotel, "currency") or "USD",
            "timezone": _g(hotel, "timezone") or "UTC",
            "country": _g(hotel, "country"),
            "address": _g(hotel, "address"),
            "phone": _g(hotel, "phone"),
            "email": _g(hotel, "email"),
            "check_in_time": settings.get("check_in_time") or "15:00",
            "check_out_time": settings.get("check_out_time") or "11:00",
            "headline": be.get("headline") or f"Book {_g(hotel, 'name')}",
            "intro": be.get("intro") or "Reserve direct — no OTA commission fees.",
        }
    finally:
        conn.close()


def _availability_for_type(conn, tenant_id, hotel_id, room_type_id, check_in, check_out) -> int:
    physical = conn.execute(
        """SELECT COUNT(*) FROM hospitalityclaw_room
           WHERE tenant_id = ? AND hotel_id = ? AND room_type_id = ?
             AND status != 'out_of_order'""",
        (tenant_id, hotel_id, room_type_id),
    ).fetchone()[0]
    occupied = conn.execute(
        """SELECT COUNT(*) FROM hospitalityclaw_reservation
           WHERE tenant_id = ? AND hotel_id = ? AND room_type_id = ?
             AND status IN ('reserved', 'pre_checked_in', 'checked_in')
             AND check_in < ? AND check_out > ?""",
        (tenant_id, hotel_id, room_type_id, check_out, check_in),
    ).fetchone()[0]
    return max(0, int(physical or 0) - int(occupied or 0))


def search_availability(
    slug: str,
    *,
    check_in: str,
    check_out: str,
    adults: int = 1,
    children: int = 0,
    promo_code: str | None = None,
) -> dict:
    if not check_in or not check_out:
        raise ValueError("check_in and check_out are required")
    if check_out <= check_in:
        raise ValueError("check_out must be after check_in")
    try:
        cin = date.fromisoformat(check_in[:10])
        cout = date.fromisoformat(check_out[:10])
    except ValueError as exc:
        raise ValueError("Invalid dates") from exc
    if cin < date.today():
        raise ValueError("check_in cannot be in the past")
    nights = (cout - cin).days
    if nights < 1 or nights > 60:
        raise ValueError("Stay must be between 1 and 60 nights")

    conn = _erp()
    try:
        ensure_schema(conn)
        found = _hotel_by_slug(conn, slug)
        if not found:
            raise ValueError("Booking page not found or disabled")
        hotel, _settings = found
        tenant_id = str(_g(hotel, "tenant_id"))
        hotel_id = str(_g(hotel, "id"))

        from hospitalityclaw.scripts import db_query as hq
        from services import promotions as promo_svc

        types = conn.execute(
            """SELECT id, name, code, base_rate, max_occupancy, description
               FROM hospitalityclaw_room_type
               WHERE tenant_id = ? AND hotel_id = ?
               ORDER BY name""",
            (tenant_id, hotel_id),
        ).fetchall()

        promo = None
        if promo_code:
            try:
                promo = promo_svc.validate_promo(
                    tenant_id, hotel_id, promo_code, check_in=check_in, check_out=check_out,
                )
            except ValueError:
                promo = None

        offers = []
        for rt in types:
            rt_id = str(_g(rt, "id"))
            max_occ = int(_g(rt, "max_occupancy") or 2)
            if adults + children > max_occ:
                continue
            try:
                from services.revenue import required_min_nights
                from services.inventory_controls import assert_stay_allowed
                required = required_min_nights(
                    conn, tenant_id, hotel_id, rt_id, check_in, check_out,
                )
                if nights < int(required or 1):
                    continue
                assert_stay_allowed(conn, tenant_id, hotel_id, rt_id, check_in, check_out)
            except ValueError:
                continue
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass

            avail = _availability_for_type(conn, tenant_id, hotel_id, rt_id, check_in, check_out)
            if avail <= 0:
                continue

            nightly_total = Decimal("0")
            nightly_rows = []
            for night in hq._iter_nights(check_in, check_out):
                looked = hq._lookup_rate_for_night(
                    conn, tenant_id, hotel_id, rt_id, night, _g(rt, "base_rate") or "0",
                )
                amt = _dec(looked["rate"])
                nightly_total += amt
                nightly_rows.append({
                    "date": night,
                    "rate": _money(amt),
                    "rate_plan_name": looked.get("rate_plan_name"),
                })

            discount = Decimal("0")
            if promo:
                discount = promo_svc.compute_discount(promo, nightly_total, nights)

            room_total = nightly_total - discount
            if room_total < 0:
                room_total = Decimal("0")

            offers.append({
                "room_type_id": rt_id,
                "name": _g(rt, "name"),
                "code": _g(rt, "code"),
                "description": _g(rt, "description"),
                "max_occupancy": max_occ,
                "available": avail,
                "nights": nights,
                "nightly_rates": nightly_rows,
                "subtotal": _money(nightly_total),
                "discount": _money(discount),
                "total": _money(room_total),
                "avg_nightly": _money(room_total / Decimal(nights) if nights else 0),
            })

        return {
            "hotel": {
                "slug": slug,
                "hotel_id": hotel_id,
                "name": _g(hotel, "name"),
                "currency": _g(hotel, "currency") or "USD",
            },
            "check_in": check_in[:10],
            "check_out": check_out[:10],
            "nights": nights,
            "adults": adults,
            "children": children,
            "promo_code": (promo or {}).get("code") if promo else None,
            "promo_valid": bool(promo),
            "offers": offers,
        }
    finally:
        conn.close()


def create_booking(slug: str, body: dict) -> dict:
    check_in = str(body.get("check_in") or "")[:10]
    check_out = str(body.get("check_out") or "")[:10]
    room_type_id = str(body.get("room_type_id") or "").strip()
    first_name = str(body.get("first_name") or "").strip()
    last_name = str(body.get("last_name") or "").strip()
    email = str(body.get("email") or "").strip() or None
    phone = str(body.get("phone") or "").strip() or None
    adults = max(1, int(body.get("adults") or 1))
    children = max(0, int(body.get("children") or 0))
    promo_code = str(body.get("promo_code") or "").strip().upper() or None
    package_id = str(body.get("package_id") or "").strip() or None
    company_name = str(body.get("company_name") or "").strip() or None
    notes_extra = str(body.get("notes") or "").strip()

    if not first_name or not last_name:
        raise ValueError("first_name and last_name are required")
    if not room_type_id:
        raise ValueError("room_type_id is required")

    quote = search_availability(
        slug,
        check_in=check_in,
        check_out=check_out,
        adults=adults,
        children=children,
        promo_code=promo_code,
    )
    offer = next((o for o in quote["offers"] if o["room_type_id"] == room_type_id), None)
    if not offer:
        raise ValueError("Selected room type is not available for these dates")

    conn = _erp()
    try:
        ensure_schema(conn)
        found = _hotel_by_slug(conn, slug)
        if not found:
            raise ValueError("Booking page not found or disabled")
        hotel, _settings = found
        tenant_id = str(_g(hotel, "tenant_id"))
        hotel_id = str(_g(hotel, "id"))

        from hospitalityclaw.scripts import db_query as hq
        from services import promotions as promo_svc

        # Re-check capacity under lock-ish sequential insert
        if _availability_for_type(conn, tenant_id, hotel_id, room_type_id, check_in, check_out) <= 0:
            raise ValueError("Sold out for these dates")

        guest_id = None
        if email:
            existing = conn.execute(
                """SELECT id FROM hospitalityclaw_guest
                   WHERE tenant_id = ? AND lower(email) = lower(?)
                   ORDER BY created_at DESC LIMIT 1""",
                (tenant_id, email),
            ).fetchone()
            if existing:
                guest_id = _g(existing, "id")
                conn.execute(
                    """UPDATE hospitalityclaw_guest
                       SET first_name = ?, last_name = ?, phone = COALESCE(?, phone),
                           company_name = COALESCE(?, company_name),
                           updated_at = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (first_name, last_name, phone, company_name, guest_id),
                )
        if not guest_id:
            guest_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO hospitalityclaw_guest
                   (id, tenant_id, first_name, last_name, email, phone, company_name)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (guest_id, tenant_id, first_name, last_name, email, phone, company_name),
            )

        rate = offer["avg_nightly"]
        booking_token = secrets.token_urlsafe(24)
        rid = str(uuid.uuid4())
        note_parts = ["website booking", "direct website"]
        if promo_code:
            note_parts.append(f"promo:{promo_code}")
        if notes_extra:
            note_parts.append(notes_extra)
        notes = " | ".join(note_parts)

        cols = []
        try:
            from hospitalityclaw.init_db import _table_columns
            cols = _table_columns(conn, "hospitalityclaw_reservation") or []
        except Exception:
            cols = []

        base_cols = [
            "id", "tenant_id", "hotel_id", "guest_id", "room_type_id",
            "check_in", "check_out", "adults", "children", "status", "rate", "notes",
        ]
        base_vals: list[Any] = [
            rid, tenant_id, hotel_id, guest_id, room_type_id,
            check_in, check_out, adults, children, "reserved", rate, notes,
        ]
        if "booking_token" in cols:
            base_cols.append("booking_token")
            base_vals.append(booking_token)
        if "booking_source" in cols:
            base_cols.append("booking_source")
            base_vals.append("direct_website")
        if "company_name" in cols and company_name:
            base_cols.append("company_name")
            base_vals.append(company_name)
        if "promo_code" in cols and promo_code:
            base_cols.append("promo_code")
            base_vals.append(promo_code)
        if "package_id" in cols and package_id:
            base_cols.append("package_id")
            base_vals.append(package_id)
        if "market_segment" in cols:
            base_cols.append("market_segment")
            base_vals.append("direct")

        placeholders = ", ".join("?" for _ in base_cols)
        conn.execute(
            f"INSERT INTO hospitalityclaw_reservation ({', '.join(base_cols)}) VALUES ({placeholders})",
            base_vals,
        )

        folio_id = hq._open_folio(conn, tenant_id, rid, guest_id)

        if promo_code:
            try:
                promo_svc.increment_usage(conn, tenant_id, hotel_id, promo_code)
            except Exception:
                pass

        # Optional discount line when promo applied
        discount = _dec(offer.get("discount"))
        if discount > 0:
            try:
                hq._post_folio_line(
                    conn, tenant_id, folio_id,
                    f"Promo {promo_code}", f"-{_money(discount)}", "other", check_in,
                    channel_source="direct_website",
                )
                hq._bump_folio_balance(conn, tenant_id, folio_id, -discount)
            except Exception:
                pass

        conn.commit()

        try:
            from services import channel_manager as cm
            cm.push_outbound(tenant_id, hotel_id=hotel_id, reason="direct_booking")
        except Exception:
            pass

        return {
            "reservation_id": rid,
            "folio_id": folio_id,
            "booking_token": booking_token,
            "guest_portal_path": f"/guest/{booking_token}",
            "rate": rate,
            "total": offer["total"],
            "hotel_name": _g(hotel, "name"),
            "check_in": check_in,
            "check_out": check_out,
            "room_type": offer["name"],
        }
    finally:
        conn.close()


def get_staff_settings(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        if hotel_id:
            row = conn.execute(
                """SELECT id, name, settings_json FROM hospitalityclaw_hotel
                   WHERE tenant_id = ? AND id = ?""",
                (tenant_id, hotel_id),
            ).fetchone()
        else:
            row = conn.execute(
                """SELECT id, name, settings_json FROM hospitalityclaw_hotel
                   WHERE tenant_id = ? ORDER BY created_at LIMIT 1""",
                (tenant_id,),
            ).fetchone()
        if not row:
            raise ValueError("Hotel not found")
        settings = _parse_settings(_g(row, "settings_json"))
        be = settings.get("booking_engine") if isinstance(settings.get("booking_engine"), dict) else {}
        slug = be.get("slug") or settings.get("booking_slug") or ""
        enabled = be.get("enabled", True) if be else str(settings.get("booking_enabled") or "0") not in ("0", "false")
        return {
            "hotel_id": _g(row, "id"),
            "hotel_name": _g(row, "name"),
            "enabled": bool(enabled) if be else bool(slug) and enabled,
            "slug": slug,
            "headline": be.get("headline") or "",
            "intro": be.get("intro") or "",
            "public_path": f"/book/{slug}" if slug else None,
        }
    finally:
        conn.close()


def save_staff_settings(tenant_id: str, body: dict) -> dict:
    hotel_id = str(body.get("hotel_id") or "").strip()
    slug = str(body.get("slug") or "").strip().lower()
    enabled = bool(body.get("enabled", True))
    headline = str(body.get("headline") or "").strip()
    intro = str(body.get("intro") or "").strip()

    if slug and not _SLUG_RE.match(slug):
        raise ValueError("Slug must be 2–63 chars: lowercase letters, digits, hyphens")

    conn = _erp()
    try:
        ensure_schema(conn)
        if hotel_id:
            row = conn.execute(
                """SELECT id, settings_json FROM hospitalityclaw_hotel
                   WHERE tenant_id = ? AND id = ?""",
                (tenant_id, hotel_id),
            ).fetchone()
        else:
            row = conn.execute(
                """SELECT id, settings_json FROM hospitalityclaw_hotel
                   WHERE tenant_id = ? ORDER BY created_at LIMIT 1""",
                (tenant_id,),
            ).fetchone()
        if not row:
            raise ValueError("Hotel not found")
        hotel_id = str(_g(row, "id"))

        if slug:
            # Uniqueness across hotels
            others = conn.execute(
                "SELECT id, settings_json FROM hospitalityclaw_hotel WHERE id != ?",
                (hotel_id,),
            ).fetchall()
            for other in others:
                s = _parse_settings(_g(other, "settings_json"))
                be = s.get("booking_engine") if isinstance(s.get("booking_engine"), dict) else {}
                other_slug = (be.get("slug") or s.get("booking_slug") or "").strip().lower()
                if other_slug == slug:
                    raise ValueError("This booking slug is already in use")

        settings = _parse_settings(_g(row, "settings_json"))
        settings["booking_engine"] = {
            "enabled": enabled,
            "slug": slug,
            "headline": headline,
            "intro": intro,
        }
        conn.execute(
            """UPDATE hospitalityclaw_hotel
               SET settings_json = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (json.dumps(settings), hotel_id, tenant_id),
        )
        conn.commit()
        return get_staff_settings(tenant_id, hotel_id=hotel_id)
    finally:
        conn.close()
