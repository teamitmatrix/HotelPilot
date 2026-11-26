#!/usr/bin/env python3
"""Seed rich sample operational data for IMTA Hotels (both branches) + admin extras.

Idempotent: uses deterministic UUIDs (uuid5) and ON CONFLICT / existence checks.
Safe to re-run. Does not delete existing non-sample rows.

Usage (from repo root, with venv):
  python scripts/seed_imta_sample_data.py
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NS = uuid.UUID("a1b2c3d4-e5f6-7890-abcd-ef1234567890")
SAMPLE_TAG = "[imta-sample-seed]"
SAMPLE_EMAIL_DOMAIN = "sample.imta.hotel"

GROUP_ID = "877a3f91-d0e7-45a5-8494-b38c3f7cf171"
BRANCHES = [
    {
        "key": "main",
        "tenant_id": "ccce028c-9b1d-4e37-b413-6b8c149f1ca5",
        "hotel_id": "c076237a-0161-4388-9104-749c755991ad",
        "name": "IMTA hotels",
        "room_prefix": "",
        "floors": {
            "STD": [("101", "Ground"), ("102", "Ground"), ("103", "Ground"), ("104", "Ground"), ("105", "Ground")],
            "DLX": [("201", "1"), ("202", "1"), ("203", "1"), ("204", "1"), ("205", "1")],
            "STE": [("301", "2"), ("302", "2"), ("303", "2")],
        },
    },
    {
        "key": "g92",
        "tenant_id": "4187f610-b644-465f-b557-6a676e6cbde4",
        "hotel_id": "d41a45b2-eb1d-4894-9a7a-44b2ee426ecb",
        "name": "IMTA hotels — G-9/2",
        "room_prefix": "G",
        "floors": {
            "STD": [("G101", "1"), ("G102", "1"), ("G103", "1"), ("G104", "1")],
            "DLX": [("G201", "2"), ("G202", "2"), ("G203", "2"), ("G204", "2")],
            "STE": [("G301", "3"), ("G302", "3")],
        },
    },
]

# Staff user ids already present for IMTA (housekeeping / desk)
STAFF = {
    "owner": "00e0f764-545c-4f04-99ae-88d5b9bd1282",  # imta@hotel.com
    "desk": "293d19bb-93e7-442c-9ee9-455426bf0060",   # desk@hotel.com
    "hk": "caca23ff-4d5c-4f02-96ab-a1310f0d2c80",     # house@hotel.com
    "accounts": "3a883cce-02c3-420d-89e7-ca9bc8832231",
}

HARBORVIEW_TENANT = "969b48dd-dca4-4596-93ee-ed0f154f4012"


def _load_env() -> None:
    path_keys = {
        "ERPCLAW_HOME",
        "DATA_DIR",
        "ERPCLAW_DB_PATH",
        "WEBCLAW_DB_PATH",
        "ERPCLAW_ENGINE_PATH",
    }
    for parts in (("webclaw", "api", ".env"), ("erpclaw-engine", ".env")):
        path = os.path.join(ROOT, *parts)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("'").strip('"')
                if key and key not in os.environ:
                    value = os.path.expanduser(value)
                    if key in path_keys and value and not os.path.isabs(value):
                        value = os.path.abspath(os.path.join(ROOT, value))
                    os.environ[key] = value


def uid(*parts: str) -> str:
    return str(uuid.uuid5(NS, ":".join(parts)))


def money(value) -> str:
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def d(iso_offset: int, today: date | None = None) -> str:
    today = today or date.today()
    return (today + timedelta(days=iso_offset)).isoformat()


def iso_ts(day: str, hour: int = 10, minute: int = 0) -> str:
    return f"{day}T{hour:02d}:{minute:02d}:00"


def g(row, key, default=None):
    if row is None:
        return default
    if hasattr(row, "keys") and key in row.keys():
        return row[key]
    try:
        return row[key]
    except Exception:
        return default


def exec_ok(conn, sql: str, params=()) -> None:
    try:
        conn.execute(sql, params)
    except Exception as exc:
        msg = str(exc).lower()
        try:
            conn.rollback()
        except Exception:
            pass
        if "already exists" in msg or "duplicate" in msg or "unique" in msg:
            return
        # Postgres may abort tx; re-raise unexpected
        raise


def table_exists(conn, name: str) -> bool:
    try:
        row = conn.execute(
            """SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'public' AND table_name = ? LIMIT 1""",
            (name,),
        ).fetchone()
        return bool(row)
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        return False


def _run_ddl_script(conn, script: str) -> None:
    """Run CREATE TABLE IF NOT EXISTS scripts with per-statement rollback safety."""
    for raw in script.split(";"):
        stmt = raw.strip()
        if not stmt:
            continue
        try:
            conn.execute(stmt)
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass


def ensure_schema(conn, tenant_id: str) -> None:
    """Ensure extended hospitality + channel tables exist without full init_db.

    Full ``init_db()`` can abort the Postgres transaction on older DBs; this seed
    only needs additive IF NOT EXISTS tables for reports/analytics sample data.
    """
    try:
        conn.rollback()
    except Exception:
        pass

    sys.path.insert(0, os.path.join(ROOT, "hospitalityclaw"))
    from init_db import (
        HK_UPSELL_DDL,
        WORK_ORDER_DDL,
        P2_DDL,
        P2B_DDL,
        P2D_DDL,
        P3_DDL,
        P3B_DDL,
    )

    for script in (HK_UPSELL_DDL, WORK_ORDER_DDL, P2_DDL, P2B_DDL, P2D_DDL, P3_DDL, P3B_DDL):
        _run_ddl_script(conn, script)

    # Soft-add CRM / booking columns used by reports
    alter_stmts = [
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS company_name TEXT",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS market_segment TEXT",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS travel_agent TEXT",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS preferences_json TEXT",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS tags TEXT",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS vip INTEGER DEFAULT 0",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS is_repeat INTEGER DEFAULT 0",
        "ALTER TABLE hospitalityclaw_guest ADD COLUMN IF NOT EXISTS loyalty_tier TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS company_name TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS travel_agent TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS market_segment TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS promo_code TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS booking_source TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS package_id TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS group_block_id TEXT",
        "ALTER TABLE hospitalityclaw_reservation ADD COLUMN IF NOT EXISTS account_id TEXT",
        "ALTER TABLE hospitalityclaw_room ADD COLUMN IF NOT EXISTS hk_assignee_id TEXT",
        "ALTER TABLE hospitalityclaw_room ADD COLUMN IF NOT EXISTS hk_assigned_at TEXT",
        "ALTER TABLE hospitalityclaw_folio ADD COLUMN IF NOT EXISTS company_name TEXT",
        "ALTER TABLE hospitalityclaw_folio ADD COLUMN IF NOT EXISTS account_id TEXT",
    ]
    for stmt in alter_stmts:
        try:
            conn.execute(stmt)
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass

    sys.path.insert(0, os.path.join(ROOT, "webclaw", "api"))
    try:
        from services.channel_manager import CHANNEL_DDL

        _run_ddl_script(conn, CHANNEL_DDL)
    except Exception as exc:
        print("  ! channel DDL skipped:", str(exc).splitlines()[0][:100])

    try:
        from erpclaw_lib.tenant import bind_connection

        bind_connection(conn, tenant_id)
    except Exception:
        pass


def get_room_types(conn, tenant_id: str, hotel_id: str) -> dict[str, dict]:
    rows = conn.execute(
        """SELECT id, code, name, base_rate, max_occupancy
           FROM hospitalityclaw_room_type
           WHERE tenant_id = ? AND hotel_id = ?""",
        (tenant_id, hotel_id),
    ).fetchall()
    out = {}
    for r in rows:
        out[str(g(r, "code"))] = {
            "id": g(r, "id"),
            "name": g(r, "name"),
            "base_rate": money(g(r, "base_rate") or "0"),
            "max_occupancy": int(g(r, "max_occupancy") or 2),
        }
    return out


def ensure_rooms(conn, branch: dict, types: dict[str, dict]) -> dict[str, str]:
    """Return map room_number -> room_id."""
    tenant_id = branch["tenant_id"]
    hotel_id = branch["hotel_id"]
    room_ids: dict[str, str] = {}
    for code, rooms in branch["floors"].items():
        rt = types.get(code)
        if not rt:
            print(f"  ! missing room type {code} for {branch['name']}")
            continue
        for number, floor in rooms:
            rid = uid(branch["key"], "room", number)
            existing = conn.execute(
                """SELECT id, status FROM hospitalityclaw_room
                   WHERE tenant_id = ? AND hotel_id = ? AND room_number = ?""",
                (tenant_id, hotel_id, number),
            ).fetchone()
            if existing:
                room_ids[number] = g(existing, "id")
                continue
            conn.execute(
                """INSERT INTO hospitalityclaw_room
                   (id, tenant_id, hotel_id, room_type_id, room_number, floor, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'vacant')""",
                (rid, tenant_id, hotel_id, rt["id"], number, floor),
            )
            room_ids[number] = rid
    conn.commit()
    return room_ids


def ensure_cost_centers(conn, tenant_id: str, branch_key: str) -> dict[str, str]:
    names = {
        "rooms": "Rooms Division",
        "fnb": "Food & Beverage",
        "hk": "Housekeeping",
        "admin": "Administration",
    }
    out = {}
    for key, name in names.items():
        cid = uid(branch_key, "cc", key)
        row = conn.execute(
            "SELECT id FROM cost_center WHERE company_id = ? AND name = ?",
            (tenant_id, name),
        ).fetchone()
        if row:
            out[key] = g(row, "id")
            continue
        # Keep existing Main CC as rooms if present
        if key == "rooms":
            main = conn.execute(
                "SELECT id FROM cost_center WHERE company_id = ? ORDER BY created_at LIMIT 1",
                (tenant_id,),
            ).fetchone()
            if main:
                out[key] = g(main, "id")
                # Rename for clarity if still default
                try:
                    conn.execute(
                        "UPDATE cost_center SET name = ? WHERE id = ? AND name LIKE '%Main%'",
                        (name, out[key]),
                    )
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                continue
        conn.execute(
            """INSERT INTO cost_center (id, name, parent_id, company_id, is_group)
               VALUES (?, ?, NULL, ?, 0)""",
            (cid, name, tenant_id),
        )
        out[key] = cid
    conn.commit()
    return out


def pick_accounts(conn, tenant_id: str) -> dict[str, str]:
    rows = conn.execute(
        """SELECT id, name, account_number, root_type, account_type
           FROM account WHERE company_id = ? AND COALESCE(is_group, 0) = 0""",
        (tenant_id,),
    ).fetchall()
    by_num = {str(g(r, "account_number")): g(r, "id") for r in rows}
    return {
        "cash": by_num.get("1111") or by_num.get("1112"),
        "ar": by_num.get("1121"),
        "revenue": by_num.get("4110"),
        "service_rev": by_num.get("4120"),
        "salaries": by_num.get("5210"),
        "utilities": by_num.get("5230"),
        "marketing": by_num.get("5270"),
        "cogs_labor": by_num.get("5120"),
        "misc": by_num.get("5350"),
        "tax_payable": by_num.get("2121"),
    }


def seed_guests(conn, branch: dict) -> list[dict]:
    tenant_id = branch["tenant_id"]
    key = branch["key"]
    guests_spec = [
        ("sara", "Sara", "Khan", "PK", True, True, "gold", "corporate"),
        ("james", "James", "Miller", "US", False, True, "silver", "leisure"),
        ("aisha", "Aisha", "Rahman", "BD", True, False, None, "corporate"),
        ("chen", "Wei", "Chen", "CN", False, False, None, "leisure"),
        ("omar", "Omar", "Hassan", "AE", False, True, "silver", "group"),
        ("emma", "Emma", "Walsh", "GB", True, False, "gold", "corporate"),
        ("bilal", "Bilal", "Ahmed", "PK", False, True, None, "leisure"),
        ("nina", "Nina", "Petrova", "RU", False, False, None, "ota"),
        ("raj", "Raj", "Sharma", "IN", False, True, None, "corporate"),
        ("fatima", "Fatima", "Noor", "PK", True, False, "gold", "leisure"),
    ]
    out = []
    for slug, first, last, nat, vip, repeat, loyalty, segment in guests_spec:
        gid = uid(key, "guest", slug)
        email = f"{slug}@{SAMPLE_EMAIL_DOMAIN}"
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_guest WHERE id = ?", (gid,)
        ).fetchone()
        if existing:
            out.append({"id": gid, "slug": slug, "first": first, "last": last, "segment": segment})
            continue
        # Prefer update-by-email if collision
        by_email = conn.execute(
            "SELECT id FROM hospitalityclaw_guest WHERE tenant_id = ? AND email = ?",
            (tenant_id, email),
        ).fetchone()
        if by_email:
            out.append({"id": g(by_email, "id"), "slug": slug, "first": first, "last": last, "segment": segment})
            continue
        conn.execute(
            """INSERT INTO hospitalityclaw_guest
               (id, tenant_id, first_name, last_name, email, phone, nationality,
                notes, company_name, market_segment, vip, is_repeat, loyalty_tier, tags)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                gid, tenant_id, first, last, email, f"+92-300-{abs(hash(slug)) % 9000000 + 1000000}",
                nat, SAMPLE_TAG,
                "IMTA Corp" if segment == "corporate" else None,
                segment, 1 if vip else 0, 1 if repeat else 0, loyalty,
                "sample,vip" if vip else "sample",
            ),
        )
        out.append({"id": gid, "slug": slug, "first": first, "last": last, "segment": segment})
    conn.commit()
    return out


def _open_folio(conn, tenant_id: str, reservation_id: str, guest_id: str, folio_id: str) -> str:
    existing = conn.execute(
        "SELECT id FROM hospitalityclaw_folio WHERE tenant_id = ? AND reservation_id = ?",
        (tenant_id, reservation_id),
    ).fetchone()
    if existing:
        return g(existing, "id")
    conn.execute(
        """INSERT INTO hospitalityclaw_folio
           (id, tenant_id, reservation_id, guest_id, status, balance)
           VALUES (?, ?, ?, ?, 'open', '0')""",
        (folio_id, tenant_id, reservation_id, guest_id),
    )
    return folio_id


def _post_charge(
    conn,
    tenant_id: str,
    folio_id: str,
    charge_id: str,
    description: str,
    amount: str,
    charge_type: str,
    posting_date: str,
) -> None:
    exists = conn.execute(
        "SELECT id FROM hospitalityclaw_folio_charge WHERE id = ?", (charge_id,)
    ).fetchone()
    if exists:
        return
    conn.execute(
        """INSERT INTO hospitalityclaw_folio_charge
           (id, tenant_id, folio_id, description, amount, charge_type, posting_date)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (charge_id, tenant_id, folio_id, description, amount, charge_type, posting_date),
    )
    # ledger
    lid = uid("ledger", charge_id)
    if charge_type == "payment":
        debit, credit = "0", amount
    else:
        debit, credit = amount, "0"
    if not conn.execute("SELECT id FROM hospitalityclaw_ledger_entry WHERE id = ?", (lid,)).fetchone():
        conn.execute(
            """INSERT INTO hospitalityclaw_ledger_entry
               (id, tenant_id, folio_id, debit, credit, account_code, description,
                posting_date, source_charge_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                lid, tenant_id, folio_id, debit, credit,
                "ROOM" if charge_type == "room" else charge_type.upper(),
                description, posting_date, charge_id,
            ),
        )


def _recompute_folio_balance(conn, tenant_id: str, folio_id: str) -> None:
    rows = conn.execute(
        """SELECT charge_type, amount FROM hospitalityclaw_folio_charge
           WHERE tenant_id = ? AND folio_id = ?""",
        (tenant_id, folio_id),
    ).fetchall()
    bal = Decimal("0")
    for r in rows:
        amt = Decimal(str(g(r, "amount") or "0"))
        if g(r, "charge_type") == "payment":
            bal -= amt
        else:
            bal += amt
    conn.execute(
        "UPDATE hospitalityclaw_folio SET balance = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND tenant_id = ?",
        (money(bal), folio_id, tenant_id),
    )


def _add_payment_txn(
    conn, tenant_id: str, folio_id: str, txn_id: str, amount: str, method: str, day: str, ref: str
) -> None:
    if conn.execute("SELECT id FROM hospitalityclaw_transaction WHERE id = ?", (txn_id,)).fetchone():
        return
    conn.execute(
        """INSERT INTO hospitalityclaw_transaction
           (id, tenant_id, folio_id, amount, payment_method, status, posted_at, reference)
           VALUES (?, ?, ?, ?, ?, 'posted', ?, ?)""",
        (txn_id, tenant_id, folio_id, amount, method, iso_ts(day, 16), ref),
    )


def seed_reservations(
    conn,
    branch: dict,
    types: dict[str, dict],
    rooms: dict[str, str],
    guests: list[dict],
) -> list[dict]:
    """Create a mix of past / current / future stays with folios and charges."""
    tenant_id = branch["tenant_id"]
    hotel_id = branch["hotel_id"]
    key = branch["key"]
    today = date.today()

    # Prefer STD/DLX/STE room lists
    std_rooms = [n for n, _ in branch["floors"]["STD"]]
    dlx_rooms = [n for n, _ in branch["floors"]["DLX"]]
    ste_rooms = [n for n, _ in branch["floors"]["STE"]]

    sources = ["direct", "booking_com", "expedia", "walk_in", "corporate", "agency"]
    scenarios = []

    # Past checked-out stays (last 40 days)
    for i in range(8):
        ci = -40 + i * 4
        nights = 2 + (i % 3)
        code = ["STD", "DLX", "STE"][i % 3]
        room_list = {"STD": std_rooms, "DLX": dlx_rooms, "STE": ste_rooms}[code]
        scenarios.append({
            "slug": f"past-{i}",
            "guest": guests[i % len(guests)],
            "code": code,
            "room": room_list[i % len(room_list)],
            "check_in": d(ci, today),
            "check_out": d(ci + nights, today),
            "status": "checked_out",
            "source": sources[i % len(sources)],
            "promo": "WELCOME10" if i % 3 == 0 else None,
            "company": "IMTA Corp" if guests[i % len(guests)]["segment"] == "corporate" else None,
            "agent": "Sky Travel" if i % 4 == 0 else None,
            "settle": True,
            "fnb": True,
        })

    # Current in-house
    for i, (code, room_list, nights) in enumerate([
        ("DLX", dlx_rooms, 4),
        ("STD", std_rooms, 3),
        ("STE", ste_rooms, 5),
    ]):
        scenarios.append({
            "slug": f"inhouse-{i}",
            "guest": guests[(i + 2) % len(guests)],
            "code": code,
            "room": room_list[(i + 1) % len(room_list)],
            "check_in": d(-2 + i, today) if i < 2 else d(-1, today),
            "check_out": d(-2 + i + nights, today) if i < 2 else d(-1 + nights, today),
            "status": "checked_in",
            "source": sources[(i + 1) % len(sources)],
            "promo": None,
            "company": "Acme Trading" if i == 0 else None,
            "agent": None,
            "settle": False,
            "fnb": True,
        })

    # Arriving today / tomorrow (arrivals + expected occupancy reports)
    scenarios.append({
        "slug": "arrive-today",
        "guest": guests[6 % len(guests)],
        "code": "STD",
        "room": std_rooms[0],
        "check_in": d(0, today),
        "check_out": d(2, today),
        "status": "reserved",
        "source": "direct",
        "promo": None,
        "company": None,
        "agent": None,
        "settle": False,
        "fnb": False,
        "assign_room": True,
    })
    scenarios.append({
        "slug": "arrive-tomorrow",
        "guest": guests[7 % len(guests)],
        "code": "DLX",
        "room": dlx_rooms[0],
        "check_in": d(1, today),
        "check_out": d(3, today),
        "status": "reserved",
        "source": "booking_com",
        "promo": "WELCOME10",
        "company": None,
        "agent": None,
        "settle": False,
        "fnb": False,
        "assign_room": True,
    })
    # Departing today (still checked in → shows on departures report)
    scenarios.append({
        "slug": "depart-today",
        "guest": guests[8 % len(guests)],
        "code": "STD",
        "room": std_rooms[1 % len(std_rooms)],
        "check_in": d(-2, today),
        "check_out": d(0, today),
        "status": "checked_in",
        "source": "walk_in",
        "promo": None,
        "company": None,
        "agent": None,
        "settle": False,
        "fnb": True,
    })

    # Future reserved
    for i in range(5):
        code = ["STD", "DLX", "STE", "STD", "DLX"][i]
        room_list = {"STD": std_rooms, "DLX": dlx_rooms, "STE": ste_rooms}[code]
        scenarios.append({
            "slug": f"future-{i}",
            "guest": guests[(i + 4) % len(guests)],
            "code": code,
            "room": room_list[i % len(room_list)],
            "check_in": d(3 + i * 2, today),
            "check_out": d(3 + i * 2 + 2 + (i % 2), today),
            "status": "reserved",
            "source": sources[i % len(sources)],
            "promo": "WEEKEND15" if i % 2 else None,
            "company": None,
            "agent": "Booking Partner" if i == 1 else None,
            "settle": False,
            "fnb": False,
            "assign_room": True,
        })

    # Cancelled + no_show
    scenarios.append({
        "slug": "cancelled-0",
        "guest": guests[0],
        "code": "STD",
        "room": None,
        "check_in": d(10, today),
        "check_out": d(12, today),
        "status": "cancelled",
        "source": "booking_com",
        "promo": None,
        "company": None,
        "agent": None,
        "settle": True,
        "fnb": False,
    })
    scenarios.append({
        "slug": "noshow-0",
        "guest": guests[1],
        "code": "DLX",
        "room": None,
        "check_in": d(-5, today),
        "check_out": d(-3, today),
        "status": "no_show",
        "source": "expedia",
        "promo": None,
        "company": None,
        "agent": None,
        "settle": True,
        "fnb": False,
        "deposit": True,
    })

    created = []
    occupied_rooms: set[str] = set()

    for sc in scenarios:
        rid = uid(key, "res", sc["slug"])
        if conn.execute("SELECT id FROM hospitalityclaw_reservation WHERE id = ?", (rid,)).fetchone():
            created.append({"id": rid, **sc})
            continue

        rt = types[sc["code"]]
        rate = rt["base_rate"]
        room_id = rooms.get(sc["room"]) if sc.get("room") else None
        if sc["status"] == "checked_in" and room_id:
            # avoid double-assign if collision
            if room_id in occupied_rooms:
                # pick another vacant of same type
                for n in {"STD": std_rooms, "DLX": dlx_rooms, "STE": ste_rooms}[sc["code"]]:
                    cand = rooms.get(n)
                    if cand and cand not in occupied_rooms:
                        room_id = cand
                        sc["room"] = n
                        break
            occupied_rooms.add(room_id)

        guest_id = sc["guest"]["id"]
        token = uid(key, "token", sc["slug"]).replace("-", "")[:24]
        conn.execute(
            """INSERT INTO hospitalityclaw_reservation
               (id, tenant_id, hotel_id, guest_id, room_id, room_type_id,
                check_in, check_out, adults, children, status, rate, notes,
                booking_token, company_name, travel_agent, market_segment,
                promo_code, booking_source, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rid, tenant_id, hotel_id, guest_id, room_id, rt["id"],
                sc["check_in"], sc["check_out"],
                2 if sc["code"] != "STE" else 3, 0 if sc["code"] == "STD" else 1,
                sc["status"], rate, SAMPLE_TAG, token,
                sc.get("company"), sc.get("agent"),
                sc["guest"]["segment"], sc.get("promo"), sc.get("source"),
                iso_ts(sc["check_in"], 9), iso_ts(sc["check_in"], 9),
            ),
        )

        folio_id = uid(key, "folio", sc["slug"])
        folio_status = "closed" if sc["status"] in ("checked_out", "cancelled", "no_show") else "open"
        if sc["status"] == "cancelled":
            folio_status = "cancelled"
        conn.execute(
            """INSERT INTO hospitalityclaw_folio
               (id, tenant_id, reservation_id, guest_id, status, balance, company_name)
               VALUES (?, ?, ?, ?, ?, '0', ?)""",
            (folio_id, tenant_id, rid, guest_id, folio_status, sc.get("company")),
        )

        # Charges for nights stayed / in-house nights to date
        if sc["status"] in ("checked_out", "checked_in", "no_show"):
            ci = date.fromisoformat(sc["check_in"])
            co = date.fromisoformat(sc["check_out"])
            end = min(co, today + timedelta(days=1)) if sc["status"] == "checked_in" else co
            if sc["status"] == "no_show":
                # one night deposit + tax
                charge_day = sc["check_in"]
                room_amt = money(rate)
                tax_amt = money(Decimal(room_amt) * Decimal("0.10"))
                _post_charge(
                    conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "room0"),
                    f"No-show room charge {charge_day}", room_amt, "room", charge_day,
                )
                _post_charge(
                    conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "tax0"),
                    "Occupancy Tax (10%)", tax_amt, "tax", charge_day,
                )
                pay = money(Decimal(room_amt) + Decimal(tax_amt))
                _post_charge(
                    conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "pay0"),
                    "Deposit settlement", pay, "payment", charge_day,
                )
                _add_payment_txn(
                    conn, tenant_id, folio_id, uid(key, "txn", sc["slug"]),
                    pay, "card", charge_day, f"NS-{sc['slug']}",
                )
            else:
                night = ci
                n_idx = 0
                while night < end:
                    day = night.isoformat()
                    room_amt = money(rate)
                    tax_amt = money(Decimal(room_amt) * Decimal("0.10"))
                    _post_charge(
                        conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], f"room{n_idx}"),
                        f"Room tariff {day}", room_amt, "room", day,
                    )
                    _post_charge(
                        conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], f"tax{n_idx}"),
                        "Occupancy Tax (10%)", tax_amt, "tax", day,
                    )
                    if sc.get("fnb") and n_idx % 2 == 0:
                        fnb = money(Decimal(rate) * Decimal("0.08"))
                        _post_charge(
                            conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], f"fnb{n_idx}"),
                            "Restaurant / mini-bar", fnb, "fnb", day,
                        )
                    if sc.get("fnb") and n_idx == 1:
                        _post_charge(
                            conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "other1"),
                            "Laundry", money("850.00"), "other", day,
                        )
                    night += timedelta(days=1)
                    n_idx += 1

                if sc.get("settle"):
                    # sum non-payment charges
                    rows = conn.execute(
                        """SELECT amount, charge_type FROM hospitalityclaw_folio_charge
                           WHERE folio_id = ?""",
                        (folio_id,),
                    ).fetchall()
                    total = Decimal("0")
                    for r in rows:
                        if g(r, "charge_type") != "payment":
                            total += Decimal(str(g(r, "amount") or 0))
                    pay = money(total)
                    pay_day = sc["check_out"] if sc["status"] == "checked_out" else today.isoformat()
                    method = ["card", "cash", "bank"][hash(sc["slug"]) % 3]
                    _post_charge(
                        conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "pay"),
                        "Settlement", pay, "payment", pay_day,
                    )
                    _add_payment_txn(
                        conn, tenant_id, folio_id, uid(key, "txn", sc["slug"]),
                        pay, method, pay_day, f"SET-{sc['slug']}",
                    )
                elif sc["status"] == "checked_in":
                    # partial deposit
                    deposit = money(Decimal(rate) * Decimal("1.1"))
                    _post_charge(
                        conn, tenant_id, folio_id, uid(key, "chg", sc["slug"], "dep"),
                        "Advance deposit", deposit, "payment", sc["check_in"],
                    )
                    _add_payment_txn(
                        conn, tenant_id, folio_id, uid(key, "txn", sc["slug"], "dep"),
                        deposit, "card", sc["check_in"], f"DEP-{sc['slug']}",
                    )

        _recompute_folio_balance(conn, tenant_id, folio_id)

        # Update room status for in-house
        if sc["status"] == "checked_in" and room_id:
            conn.execute(
                """UPDATE hospitalityclaw_room
                   SET status = 'occupied', updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (room_id, tenant_id),
            )
        elif sc["status"] == "checked_out" and room_id and room_id not in occupied_rooms:
            # leave as vacant (cleaned) for inventory
            conn.execute(
                """UPDATE hospitalityclaw_room
                   SET status = 'vacant', available_from = NULL, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ? AND status != 'occupied'""",
                (room_id, tenant_id),
            )

        created.append({"id": rid, "folio_id": folio_id, **sc})

    # Mark one dirty + one OOO room for HK / OOO reports
    if std_rooms:
        dirty = rooms.get(std_rooms[-1])
        if dirty and dirty not in occupied_rooms:
            conn.execute(
                """UPDATE hospitalityclaw_room
                   SET status = 'dirty', available_from = ?, hk_assignee_id = ?,
                       hk_assigned_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (d(1, today), STAFF["hk"], dirty),
            )
    if dlx_rooms:
        ooo = rooms.get(dlx_rooms[-1])
        if ooo and ooo not in occupied_rooms:
            conn.execute(
                """UPDATE hospitalityclaw_room
                   SET status = 'out_of_order', available_from = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (d(7, today), ooo),
            )

    conn.commit()
    return created


def seed_rate_plans_promos(conn, branch: dict, types: dict[str, dict]) -> None:
    tenant_id = branch["tenant_id"]
    hotel_id = branch["hotel_id"]
    key = branch["key"]
    today = date.today()
    plans = [
        ("BAR", "Best Available Rate", None, "1.00"),
        ("CORP", "Corporate Rate", "STD", "0.90"),
        ("WKND", "Weekend Getaway", "DLX", "1.15"),
    ]
    for code, name, rt_code, mult in plans:
        pid = uid(key, "rate", code)
        if conn.execute("SELECT id FROM hospitalityclaw_rate_plan WHERE id = ?", (pid,)).fetchone():
            continue
        # unique on (tenant, hotel, code)
        if conn.execute(
            "SELECT id FROM hospitalityclaw_rate_plan WHERE tenant_id=? AND hotel_id=? AND code=?",
            (tenant_id, hotel_id, code),
        ).fetchone():
            continue
        base = Decimal(types.get(rt_code or "STD", types["STD"])["base_rate"])
        nightly = money(base * Decimal(mult))
        conn.execute(
            """INSERT INTO hospitalityclaw_rate_plan
               (id, tenant_id, hotel_id, room_type_id, name, code, start_date, end_date,
                nightly_rate, priority, is_active, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (
                pid, tenant_id, hotel_id,
                types[rt_code]["id"] if rt_code else None,
                name, code, d(-60, today), d(180, today),
                nightly, 10 if code == "BAR" else 20, SAMPLE_TAG,
            ),
        )

    # Promotions
    if table_exists(conn, "hospitalityclaw_promotion"):
        for code, name, dtype, dval in [
            ("WELCOME10", "Welcome 10% Off", "percent", "10"),
            ("WEEKEND15", "Weekend 15% Off", "percent", "15"),
            ("FLAT2000", "Flat 2000 Off", "fixed", "2000"),
        ]:
            pid = uid(key, "promo", code)
            if conn.execute("SELECT id FROM hospitalityclaw_promotion WHERE id = ?", (pid,)).fetchone():
                continue
            if conn.execute(
                "SELECT id FROM hospitalityclaw_promotion WHERE tenant_id=? AND hotel_id=? AND code=?",
                (tenant_id, hotel_id, code),
            ).fetchone():
                continue
            conn.execute(
                """INSERT INTO hospitalityclaw_promotion
                   (id, tenant_id, hotel_id, code, name, description, discount_type,
                    discount_value, start_date, end_date, min_nights, used_count, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 1)""",
                (
                    pid, tenant_id, hotel_id, code, name, SAMPLE_TAG, dtype, dval,
                    d(-30, today), d(90, today), 3 + hash(code) % 5,
                ),
            )

    if table_exists(conn, "hospitalityclaw_package"):
        pkg_id = uid(key, "pkg", "ROMANCE")
        if not conn.execute("SELECT id FROM hospitalityclaw_package WHERE id = ?", (pkg_id,)).fetchone():
            if not conn.execute(
                "SELECT id FROM hospitalityclaw_package WHERE tenant_id=? AND hotel_id=? AND code=?",
                (tenant_id, hotel_id, "ROMANCE"),
            ).fetchone():
                conn.execute(
                    """INSERT INTO hospitalityclaw_package
                       (id, tenant_id, hotel_id, code, name, description, inclusions_json,
                        nightly_addon, start_date, end_date, is_active)
                       VALUES (?, ?, ?, 'ROMANCE', 'Romance Package', ?, ?, '3500.00', ?, ?, 1)""",
                    (
                        pkg_id, tenant_id, hotel_id, SAMPLE_TAG,
                        json.dumps(["cake", "flowers", "late checkout"]),
                        d(-30, today), d(120, today),
                    ),
                )
    conn.commit()


def seed_accounts_groups(conn, branch: dict, types: dict, rooms: dict, guests: list) -> None:
    tenant_id = branch["tenant_id"]
    hotel_id = branch["hotel_id"]
    key = branch["key"]
    today = date.today()
    if not table_exists(conn, "hospitalityclaw_account"):
        return

    accounts = [
        ("corp", "IMTA Corp", "company", "billing@imtacorp.example"),
        ("agent", "Sky Travel", "travel_agent", "desk@skytravel.example"),
    ]
    account_ids = {}
    for slug, name, atype, email in accounts:
        aid = uid(key, "acct", slug)
        account_ids[slug] = aid
        if conn.execute("SELECT id FROM hospitalityclaw_account WHERE id = ?", (aid,)).fetchone():
            continue
        conn.execute(
            """INSERT INTO hospitalityclaw_account
               (id, tenant_id, hotel_id, name, account_type, email, notes, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
            (aid, tenant_id, hotel_id, name, atype, email, SAMPLE_TAG),
        )

    # Link some reservations to accounts
    conn.execute(
        """UPDATE hospitalityclaw_reservation
           SET account_id = ?, company_name = 'IMTA Corp'
           WHERE tenant_id = ? AND notes = ? AND booking_source = 'corporate'
             AND account_id IS NULL""",
        (account_ids["corp"], tenant_id, SAMPLE_TAG),
    )

    if table_exists(conn, "hospitalityclaw_group_block"):
        gbid = uid(key, "gblock", "techsummit")
        if not conn.execute("SELECT id FROM hospitalityclaw_group_block WHERE id = ?", (gbid,)).fetchone():
            conn.execute(
                """INSERT INTO hospitalityclaw_group_block
                   (id, tenant_id, hotel_id, name, company_name, travel_agent,
                    check_in, check_out, status, release_date, cutoff_date, notes)
                   VALUES (?, ?, ?, 'Tech Summit 2026', 'IMTA Corp', 'Sky Travel',
                           ?, ?, 'definite', ?, ?, ?)""",
                (gbid, tenant_id, hotel_id, d(14, today), d(17, today), d(10, today), d(12, today), SAMPLE_TAG),
            )
            if table_exists(conn, "hospitalityclaw_group_allotment"):
                for code, qty in [("STD", 4), ("DLX", 2)]:
                    aid = uid(key, "gallot", code)
                    conn.execute(
                        """INSERT INTO hospitalityclaw_group_allotment
                           (id, tenant_id, group_block_id, room_type_id, allotment, notes)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (aid, tenant_id, gbid, types[code]["id"], qty, SAMPLE_TAG),
                    )
    conn.commit()


def seed_ops_analytics(conn, branch: dict, rooms: dict, reservations: list) -> None:
    tenant_id = branch["tenant_id"]
    hotel_id = branch["hotel_id"]
    key = branch["key"]
    today = date.today()

    # Room status events for HK / staff productivity
    if table_exists(conn, "hospitalityclaw_room_status_event"):
        room_ids = list(rooms.values())
        for i in range(min(12, len(room_ids))):
            eid = uid(key, "rse", str(i))
            if conn.execute("SELECT id FROM hospitalityclaw_room_status_event WHERE id = ?", (eid,)).fetchone():
                continue
            day = d(-i, today)
            conn.execute(
                """INSERT INTO hospitalityclaw_room_status_event
                   (id, tenant_id, hotel_id, room_id, from_status, to_status,
                    actor_user_id, notes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    eid, tenant_id, hotel_id, room_ids[i],
                    "dirty" if i % 2 else "occupied",
                    "vacant" if i % 2 else "dirty",
                    STAFF["hk"] if i % 2 else STAFF["desk"],
                    SAMPLE_TAG,
                    iso_ts(day, 8 + (i % 6)),
                ),
            )

    # Work orders
    if table_exists(conn, "hospitalityclaw_work_order"):
        room_list = list(rooms.items())
        specs = [
            ("ac-fix", "AC not cooling", "maintenance", "high", "open", 0),
            ("leak", "Bathroom leak", "maintenance", "urgent", "in_progress", 1),
            ("deep-clean", "Deep clean after checkout", "housekeeping", "normal", "completed", 2),
            ("ooo-paint", "Repaint after water damage", "ooo", "high", "open", 3),
        ]
        for slug, title, cat, prio, status, idx in specs:
            wid = uid(key, "wo", slug)
            if conn.execute("SELECT id FROM hospitalityclaw_work_order WHERE id = ?", (wid,)).fetchone():
                continue
            room_id = room_list[idx % len(room_list)][1] if room_list else None
            conn.execute(
                """INSERT INTO hospitalityclaw_work_order
                   (id, tenant_id, hotel_id, room_id, title, description, category,
                    priority, status, assignee_id, set_room_ooo, due_date, completed_at,
                    created_by, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    wid, tenant_id, hotel_id, room_id, title, SAMPLE_TAG, cat, prio, status,
                    STAFF["hk"], 1 if cat == "ooo" else 0,
                    d(2 + idx, today),
                    iso_ts(d(-1, today)) if status == "completed" else None,
                    STAFF["desk"],
                    iso_ts(d(-3 + idx, today)), iso_ts(d(-3 + idx, today)),
                ),
            )

    # Upsells
    if table_exists(conn, "hospitalityclaw_upsell_offer"):
        for kind, title, amount in [
            ("room_upgrade", "Upgrade to Suite", "5000.00"),
            ("late_checkout", "Late checkout 2pm", "2500.00"),
        ]:
            oid = uid(key, "upsell", kind)
            if conn.execute("SELECT id FROM hospitalityclaw_upsell_offer WHERE id = ?", (oid,)).fetchone():
                continue
            conn.execute(
                """INSERT INTO hospitalityclaw_upsell_offer
                   (id, tenant_id, hotel_id, kind, title, description, amount, enabled, sort_order)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0)""",
                (oid, tenant_id, hotel_id, kind, title, SAMPLE_TAG, amount),
            )
            # acceptance on an in-house res if any
            inhouse = next((r for r in reservations if r.get("status") == "checked_in"), None)
            if inhouse and table_exists(conn, "hospitalityclaw_upsell_acceptance"):
                aid = uid(key, "upsellacc", kind)
                if not conn.execute("SELECT id FROM hospitalityclaw_upsell_acceptance WHERE id = ?", (aid,)).fetchone():
                    conn.execute(
                        """INSERT INTO hospitalityclaw_upsell_acceptance
                           (id, tenant_id, hotel_id, reservation_id, offer_id, kind, amount, status)
                           VALUES (?, ?, ?, ?, ?, ?, ?, 'accepted')""",
                        (aid, tenant_id, hotel_id, inhouse["id"], oid, kind, amount),
                    )

    # Lost & found
    if table_exists(conn, "hospitalityclaw_lost_found"):
        for i, (desc, status) in enumerate([
            ("Black leather wallet", "stored"),
            ("USB charger", "claimed"),
            ("Reading glasses", "disposed"),
        ]):
            lid = uid(key, "lf", str(i))
            if conn.execute("SELECT id FROM hospitalityclaw_lost_found WHERE id = ?", (lid,)).fetchone():
                continue
            room_id = list(rooms.values())[i % max(1, len(rooms))] if rooms else None
            conn.execute(
                """INSERT INTO hospitalityclaw_lost_found
                   (id, tenant_id, hotel_id, status, found_at, location, description,
                    category, room_id, found_by, claimed_at, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'personal', ?, ?, ?, ?)""",
                (
                    lid, tenant_id, hotel_id, status, d(-5 + i, today), f"Room floor {i+1}",
                    desc, room_id, STAFF["hk"],
                    iso_ts(d(-2, today)) if status == "claimed" else None,
                    SAMPLE_TAG,
                ),
            )

    # Reviews
    if table_exists(conn, "hospitalityclaw_review"):
        reviews = [
            (5, "Excellent stay", "positive", "responded"),
            (4, "Great location", "positive", "open"),
            (2, "Noisy AC", "negative", "responded"),
            (3, "Average breakfast", "neutral", "open"),
            (5, "Wonderful staff", "positive", "archived"),
        ]
        for i, (rating, title, sentiment, status) in enumerate(reviews):
            rid = uid(key, "review", str(i))
            if conn.execute("SELECT id FROM hospitalityclaw_review WHERE id = ?", (rid,)).fetchone():
                continue
            conn.execute(
                """INSERT INTO hospitalityclaw_review
                   (id, tenant_id, hotel_id, provider, external_id, rating, max_rating,
                    title, body, author_name, language, reviewed_at, responded_at,
                    response_body, sentiment, status)
                   VALUES (?, ?, ?, 'manual', ?, ?, '5', ?, ?, ?, 'en', ?, ?, ?, ?, ?)""",
                (
                    rid, tenant_id, hotel_id, f"sample-{key}-{i}", str(rating),
                    title, f"{title}. {SAMPLE_TAG}", f"Guest {i+1}",
                    d(-10 + i * 2, today),
                    iso_ts(d(-8 + i * 2, today)) if status == "responded" else None,
                    "Thank you for your feedback!" if status == "responded" else None,
                    sentiment, status,
                ),
            )

    # Energy readings
    if table_exists(conn, "hospitalityclaw_energy_reading"):
        for i in range(14):
            day = d(-13 + i, today)
            for meter, unit, qty, cost in [
                ("electricity", "kWh", 420 + i * 8, 18500 + i * 300),
                ("water", "m3", 28 + i, 4200 + i * 50),
            ]:
                eid = uid(key, "energy", meter, day)
                if conn.execute("SELECT id FROM hospitalityclaw_energy_reading WHERE id = ?", (eid,)).fetchone():
                    continue
                conn.execute(
                    """INSERT INTO hospitalityclaw_energy_reading
                       (id, tenant_id, hotel_id, reading_date, meter_type, quantity, unit, cost, notes)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (eid, tenant_id, hotel_id, day, meter, money(qty), unit, money(cost), SAMPLE_TAG),
                )

    # Competitors + rates
    if table_exists(conn, "hospitalityclaw_competitor_property"):
        for slug, name in [("pearl", "Pearl Continental Sample"), ("serena", "Islamabad Serena Sample")]:
            cid = uid(key, "comp", slug)
            if not conn.execute("SELECT id FROM hospitalityclaw_competitor_property WHERE id = ?", (cid,)).fetchone():
                conn.execute(
                    """INSERT INTO hospitalityclaw_competitor_property
                       (id, tenant_id, hotel_id, name, market_segment, notes, is_active)
                       VALUES (?, ?, ?, ?, 'upscale', ?, 1)""",
                    (cid, tenant_id, hotel_id, name, SAMPLE_TAG),
                )
            if table_exists(conn, "hospitalityclaw_competitor_rate_observation"):
                for i in range(7):
                    day = d(-3 + i, today)
                    oid = uid(key, "comprate", slug, day)
                    if conn.execute(
                        "SELECT id FROM hospitalityclaw_competitor_rate_observation WHERE id = ?", (oid,)
                    ).fetchone():
                        continue
                    conn.execute(
                        """INSERT INTO hospitalityclaw_competitor_rate_observation
                           (id, tenant_id, hotel_id, competitor_id, stay_date, room_type_label,
                            channel, currency, nightly_rate, source, notes)
                           VALUES (?, ?, ?, ?, ?, 'Deluxe', 'booking_com', 'PKR', ?, 'manual', ?)""",
                        (oid, tenant_id, hotel_id, cid, day, money(22000 + i * 500), SAMPLE_TAG),
                    )

    # Venues
    if table_exists(conn, "hospitalityclaw_venue"):
        vid = uid(key, "venue", "spa")
        if not conn.execute("SELECT id FROM hospitalityclaw_venue WHERE id = ?", (vid,)).fetchone():
            conn.execute(
                """INSERT INTO hospitalityclaw_venue
                   (id, tenant_id, hotel_id, name, code, kind, capacity, description, is_active)
                   VALUES (?, ?, ?, 'IMTA Spa', 'SPA', 'spa', 8, ?, 1)""",
                (vid, tenant_id, hotel_id, SAMPLE_TAG),
            )
        oid = uid(key, "venueoff", "massage")
        if table_exists(conn, "hospitalityclaw_venue_offering"):
            if not conn.execute("SELECT id FROM hospitalityclaw_venue_offering WHERE id = ?", (oid,)).fetchone():
                conn.execute(
                    """INSERT INTO hospitalityclaw_venue_offering
                       (id, tenant_id, venue_id, title, duration_minutes, price, capacity, is_active)
                       VALUES (?, ?, ?, 'Swedish Massage', 60, '7500.00', 2, 1)""",
                    (oid, tenant_id, vid),
                )
        if table_exists(conn, "hospitalityclaw_venue_booking"):
            for i in range(3):
                bid = uid(key, "venuebook", str(i))
                if conn.execute("SELECT id FROM hospitalityclaw_venue_booking WHERE id = ?", (bid,)).fetchone():
                    continue
                conn.execute(
                    """INSERT INTO hospitalityclaw_venue_booking
                       (id, tenant_id, hotel_id, venue_id, offering_id, guest_name,
                        scheduled_at, status, amount, notes)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, '7500.00', ?)""",
                    (
                        bid, tenant_id, hotel_id, vid, oid, f"Spa Guest {i+1}",
                        iso_ts(d(i, today), 15),
                        ["booked", "completed", "cancelled"][i],
                        SAMPLE_TAG,
                    ),
                )

    # Channels
    if table_exists(conn, "hospitalityclaw_channel_connection"):
        for ota in ("booking_com", "expedia", "airbnb"):
            cid = uid(key, "chan", ota)
            if not conn.execute(
                "SELECT id FROM hospitalityclaw_channel_connection WHERE id = ?", (cid,)
            ).fetchone():
                # unique tenant/hotel/ota
                if not conn.execute(
                    """SELECT id FROM hospitalityclaw_channel_connection
                       WHERE tenant_id=? AND hotel_id=? AND ota=?""",
                    (tenant_id, hotel_id, ota),
                ).fetchone():
                    conn.execute(
                        """INSERT INTO hospitalityclaw_channel_connection
                           (id, tenant_id, hotel_id, ota, provider, status,
                            property_external_id, last_success_at)
                           VALUES (?, ?, ?, ?, 'channex', 'connected', ?, ?)""",
                        (cid, tenant_id, hotel_id, ota, f"{key}-{ota}", iso_ts(d(0, today), 6)),
                    )
            if table_exists(conn, "hospitalityclaw_channel_sync_log"):
                for i in range(3):
                    lid = uid(key, "chansync", ota, str(i))
                    if conn.execute(
                        "SELECT id FROM hospitalityclaw_channel_sync_log WHERE id = ?", (lid,)
                    ).fetchone():
                        continue
                    conn.execute(
                        """INSERT INTO hospitalityclaw_channel_sync_log
                           (id, tenant_id, hotel_id, ota, direction, kind, status, message, created_at)
                           VALUES (?, ?, ?, ?, 'outbound', 'rates', ?, ?, ?)""",
                        (
                            lid, tenant_id, hotel_id, ota,
                            "ok" if i < 2 else "error",
                            SAMPLE_TAG if i < 2 else "Rate push timeout",
                            iso_ts(d(-i, today), 6),
                        ),
                    )

    # Cash drawer enrichment for recent days if missing variance samples
    if table_exists(conn, "hospitalityclaw_cash_drawer_day"):
        for i in range(5):
            day = d(-i, today)
            existing = conn.execute(
                """SELECT id FROM hospitalityclaw_cash_drawer_day
                   WHERE tenant_id = ? AND hotel_id = ? AND business_date = ?""",
                (tenant_id, hotel_id, day),
            ).fetchone()
            if existing:
                continue
            cid = uid(key, "cash", day)
            cash = money(25000 + i * 1500)
            card = money(80000 + i * 4000)
            conn.execute(
                """INSERT INTO hospitalityclaw_cash_drawer_day
                   (id, tenant_id, hotel_id, business_date, opening_balance, cash_received,
                    card_received, bank_received, other_received, expected_cash,
                    closing_balance, variance, status, closed_at, closed_by, notes)
                   VALUES (?, ?, ?, ?, '10000.00', ?, ?, '5000.00', '0', ?, ?, ?,
                           'closed', ?, ?, ?)""",
                (
                    cid, tenant_id, hotel_id, day, cash, card,
                    money(Decimal(cash) + Decimal("10000")),
                    money(Decimal(cash) + Decimal("10000") + (Decimal("200") if i == 1 else 0)),
                    money("200.00" if i == 1 else "0"),
                    iso_ts(day, 23), STAFF["accounts"], SAMPLE_TAG,
                ),
            )

    conn.commit()


def seed_gl(conn, branch: dict, cost_centers: dict[str, str], accounts: dict[str, str]) -> None:
    """Balanced GL sample postings for department P&L / finance reports."""
    tenant_id = branch["tenant_id"]
    key = branch["key"]
    today = date.today()
    if not accounts.get("revenue") or not accounts.get("cash"):
        print("  ! skip GL — missing accounts")
        return

    # Create a few department CCs already done; post weekly revenue/expense
    for week in range(4):
        day = d(-7 * week - 1, today)
        voucher = uid(key, "glv", day)
        # Revenue credit + AR/cash debit (rooms)
        pairs = [
            (accounts["cash"], money(120000), "0", cost_centers.get("rooms"), "Room revenue collection"),
            (accounts["revenue"], "0", money(120000), cost_centers.get("rooms"), "Room revenue"),
            (accounts.get("service_rev") or accounts["revenue"], "0", money(18000), cost_centers.get("fnb"), "F&B revenue"),
            (accounts["cash"], money(18000), "0", cost_centers.get("fnb"), "F&B collection"),
            (accounts.get("salaries") or accounts.get("misc"), money(45000), "0", cost_centers.get("hk"), "HK wages"),
            (accounts["cash"], "0", money(45000), cost_centers.get("hk"), "HK wages paid"),
            (accounts.get("utilities") or accounts.get("misc"), money(22000), "0", cost_centers.get("admin"), "Utilities"),
            (accounts["cash"], "0", money(22000), cost_centers.get("admin"), "Utilities paid"),
            (accounts.get("marketing") or accounts.get("misc"), money(8000), "0", cost_centers.get("admin"), "Marketing"),
            (accounts["cash"], "0", money(8000), cost_centers.get("admin"), "Marketing paid"),
        ]
        for i, (acct, debit, credit, cc, remarks) in enumerate(pairs):
            if not acct:
                continue
            gid = uid(key, "gl", day, str(i))
            if conn.execute("SELECT id FROM gl_entry WHERE id = ?", (gid,)).fetchone():
                continue
            conn.execute(
                """INSERT INTO gl_entry
                   (id, posting_date, account_id, debit, credit, currency,
                    debit_base, credit_base, exchange_rate, voucher_type, voucher_id,
                    entry_set, cost_center_id, remarks, fiscal_year, is_cancelled, sequence)
                   VALUES (?, ?, ?, ?, ?, 'PKR', ?, ?, '1', 'journal_entry', ?,
                           'primary', ?, ?, '2026', 0, ?)""",
                (
                    gid, day, acct, debit, credit, debit, credit, voucher,
                    cc, f"{SAMPLE_TAG} {remarks}", i + 1,
                ),
            )
    conn.commit()


def seed_admin(conn) -> None:
    """Admin-platform sample rows: onboarding pipeline + audit activity."""
    # Use direct psycopg for webclaw schema
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from urllib.parse import quote

    host = os.environ.get("DB_HOST", "localhost")
    port = os.environ.get("DB_PORT", "5432")
    name = os.environ.get("DB_NAME", "pms")
    user = os.environ.get("DB_USER", "postgres")
    password = os.environ.get("DB_PASSWORD", "")
    url = os.environ.get("WEBCLAW_DB_URL") or f"postgresql://{user}:{quote(password)}@{host}:{port}/{name}"
    pg = psycopg2.connect(url)
    cur = pg.cursor(cursor_factory=RealDictCursor)

    # Ensure onboarding table
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS webclaw.webclaw_tenant_onboarding (
            tenant_id           TEXT PRIMARY KEY,
            hotel_name          TEXT,
            admin_email         TEXT,
            source              TEXT NOT NULL DEFAULT 'admin',
            status              TEXT NOT NULL DEFAULT 'in_progress',
            owner_invite_status TEXT NOT NULL DEFAULT 'not_needed',
            go_live_at          TEXT,
            go_live_by          TEXT,
            notes               TEXT NOT NULL DEFAULT '',
            created_at          TEXT NOT NULL,
            updated_at          TEXT NOT NULL
        )
        """
    )

    now = datetime.now(timezone.utc).isoformat()
    # Harborview: blocked/abandoned for admin pipeline
    cur.execute(
        "SELECT tenant_id FROM webclaw.webclaw_tenant_onboarding WHERE tenant_id = %s",
        (HARBORVIEW_TENANT,),
    )
    if not cur.fetchone():
        cur.execute(
            """INSERT INTO webclaw.webclaw_tenant_onboarding
               (tenant_id, hotel_name, admin_email, source, status, owner_invite_status,
                notes, created_at, updated_at)
               VALUES (%s, %s, %s, 'admin', 'blocked', 'pending', %s, %s, %s)""",
            (
                HARBORVIEW_TENANT, "Harborview Inn", "ivan.p@example.net",
                SAMPLE_TAG, now, now,
            ),
        )

    # IMTA main as live
    cur.execute(
        "SELECT tenant_id FROM webclaw.webclaw_tenant_onboarding WHERE tenant_id = %s",
        (BRANCHES[0]["tenant_id"],),
    )
    if not cur.fetchone():
        cur.execute(
            """INSERT INTO webclaw.webclaw_tenant_onboarding
               (tenant_id, hotel_name, admin_email, source, status, owner_invite_status,
                go_live_at, notes, created_at, updated_at)
               VALUES (%s, %s, %s, 'self_serve', 'live', 'accepted', %s, %s, %s, %s)""",
            (
                BRANCHES[0]["tenant_id"], "IMTA hotels", "imta@hotel.com",
                now, SAMPLE_TAG, now, now,
            ),
        )

    # G-9/2 as ready
    cur.execute(
        "SELECT tenant_id FROM webclaw.webclaw_tenant_onboarding WHERE tenant_id = %s",
        (BRANCHES[1]["tenant_id"],),
    )
    if not cur.fetchone():
        cur.execute(
            """INSERT INTO webclaw.webclaw_tenant_onboarding
               (tenant_id, hotel_name, admin_email, source, status, owner_invite_status,
                notes, created_at, updated_at)
               VALUES (%s, %s, %s, 'admin', 'ready', 'accepted', %s, %s, %s)""",
            (
                BRANCHES[1]["tenant_id"], "IMTA hotels — G-9/2", "imta@hotel.com",
                SAMPLE_TAG, now, now,
            ),
        )

    # Bump IMTA group main branch to professional for MRR variety in admin analytics
    try:
        conn.execute(
            """UPDATE pms_tenant SET subscription_tier = 'professional'
               WHERE id = ? AND subscription_tier = 'starter'""",
            (BRANCHES[0]["tenant_id"],),
        )
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass

    # Audit log breadcrumbs in public schema
    try:
        for i, (skill, action, desc) in enumerate([
            ("webclaw", "plan_upgrade", "Sample plan upgrade event"),
            ("webclaw", "tenant_suspend", "Sample Harborview suspension"),
            ("hospitalityclaw", "seed", "IMTA sample data seeded"),
        ]):
            aid = uid("admin", "audit", str(i))
            if conn.execute("SELECT id FROM audit_log WHERE id = ?", (aid,)).fetchone():
                continue
            conn.execute(
                """INSERT INTO audit_log
                   (id, timestamp, user_id, skill, action, entity_type, entity_id, description)
                   VALUES (?, ?, ?, ?, ?, 'tenant', ?, ?)""",
                (aid, now, STAFF["owner"], skill, action, GROUP_ID, f"{SAMPLE_TAG} {desc}"),
            )
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        print("  ! audit_log seed skipped:", str(exc).splitlines()[0][:100])

    pg.commit()
    pg.close()


def seed_branch(conn, branch: dict) -> dict[str, Any]:
    print(f"\n=== Seeding {branch['name']} ({branch['tenant_id'][:8]}…) ===")
    ensure_schema(conn, branch["tenant_id"])
    types = get_room_types(conn, branch["tenant_id"], branch["hotel_id"])
    if len(types) < 3:
        print("  seeding default room types via hospitality-seed-defaults pattern…")
        # Minimal fallback
        for name, code, rate, occ in (("Standard", "STD", "12000.00", 2), ("Deluxe", "DLX", "18000.00", 3), ("Suite", "STE", "28000.00", 4)):
            if code in types:
                continue
            rtid = uid(branch["key"], "rtype", code)
            conn.execute(
                """INSERT INTO hospitalityclaw_room_type
                   (id, tenant_id, hotel_id, name, code, base_rate, max_occupancy)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (rtid, branch["tenant_id"], branch["hotel_id"], name, code, rate, occ),
            )
        conn.commit()
        types = get_room_types(conn, branch["tenant_id"], branch["hotel_id"])

    rooms = ensure_rooms(conn, branch, types)
    print(f"  rooms: {len(rooms)}")
    guests = seed_guests(conn, branch)
    print(f"  guests: {len(guests)}")
    reservations = seed_reservations(conn, branch, types, rooms, guests)
    print(f"  reservations (sample set): {len(reservations)}")
    seed_rate_plans_promos(conn, branch, types)
    seed_accounts_groups(conn, branch, types, rooms, guests)
    seed_ops_analytics(conn, branch, rooms, reservations)
    ccs = ensure_cost_centers(conn, branch["tenant_id"], branch["key"])
    accts = pick_accounts(conn, branch["tenant_id"])
    seed_gl(conn, branch, ccs, accts)
    print("  ops/analytics/GL seeded")
    return {"rooms": len(rooms), "guests": len(guests), "reservations": len(reservations)}


def main() -> int:
    _load_env()
    sys.path.insert(0, os.path.join(ROOT, "erpclaw-engine", "scripts", "erpclaw-setup", "lib"))
    from erpclaw_lib.db import get_connection

    print("Connecting…")
    conn = get_connection()

    summary = {}
    for branch in BRANCHES:
        summary[branch["key"]] = seed_branch(conn, branch)

    print("\n=== Admin sample data ===")
    seed_admin(conn)

    # Final counts
    print("\n=== Summary counts ===")
    for branch in BRANCHES:
        tid = branch["tenant_id"]
        for label, table in [
            ("rooms", "hospitalityclaw_room"),
            ("guests", "hospitalityclaw_guest"),
            ("reservations", "hospitalityclaw_reservation"),
            ("charges", "hospitalityclaw_folio_charge"),
            ("transactions", "hospitalityclaw_transaction"),
            ("work_orders", "hospitalityclaw_work_order"),
        ]:
            try:
                c = conn.execute(
                    f"SELECT COUNT(*) AS c FROM {table} WHERE tenant_id = ?", (tid,)
                ).fetchone()
                print(f"  {branch['key']} {label}: {g(c, 'c')}")
            except Exception as e:
                try:
                    conn.rollback()
                except Exception:
                    pass
                print(f"  {branch['key']} {label}: ERR {str(e).splitlines()[0][:80]}")
        for label, table in [
            ("reviews", "hospitalityclaw_review"),
            ("energy", "hospitalityclaw_energy_reading"),
            ("venues", "hospitalityclaw_venue_booking"),
        ]:
            try:
                c = conn.execute(
                    f"SELECT COUNT(*) AS c FROM {table} WHERE tenant_id = ?", (tid,)
                ).fetchone()
                print(f"  {branch['key']} {label}: {g(c, 'c')}")
            except Exception as e:
                try:
                    conn.rollback()
                except Exception:
                    pass
                print(f"  {branch['key']} {label}: ERR {str(e).splitlines()[0][:80]}")

    try:
        glc = conn.execute("SELECT COUNT(*) AS c FROM gl_entry WHERE remarks LIKE ?", (f"%{SAMPLE_TAG}%",)).fetchone()
        print(f"  sample GL entries: {g(glc, 'c')}")
    except Exception:
        pass

    conn.close()
    print("\nDone. Open hotel reports/analytics and admin analytics to verify.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
