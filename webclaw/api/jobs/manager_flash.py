"""Scheduled daily manager flash email to hotel owners."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import db
from jobs.night_audit import (
    _parse_settings,
    _row_get,
    _staff_finance_emails,
    hotel_local_now,
    list_hotels_for_audit,
)

log = logging.getLogger("webclaw.jobs.manager_flash")


def _flash_policy(settings: dict) -> dict:
    block = settings.get("daily_flash")
    if not isinstance(block, dict):
        block = {}
    enabled_raw = block.get("enabled", settings.get("daily_flash_enabled", False))
    if isinstance(enabled_raw, str):
        enabled = enabled_raw.strip().lower() in ("1", "true", "yes", "on")
    else:
        enabled = bool(enabled_raw)
    try:
        hour = int(block.get("hour") if block.get("hour") is not None else settings.get("daily_flash_hour") or 7)
    except Exception:
        hour = 7
    return {"enabled": enabled, "hour": max(0, min(23, hour))}


def _already_sent_today(tenant_id: str, hotel_id: str, business_date: str) -> bool:
    """Track sends in night_audit-style marker table if present; else webclaw key-value."""
    conn = db.get_connection()
    try:
        try:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS webclaw_job_marker (
                    id TEXT PRIMARY KEY,
                    job_key TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    hotel_id TEXT,
                    business_date TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(job_key, tenant_id, hotel_id, business_date)
                )"""
            )
            conn.commit()
        except Exception:
            pass
        row = conn.execute(
            """SELECT id FROM webclaw_job_marker
               WHERE job_key = 'manager_flash'
                 AND tenant_id = ? AND hotel_id = ? AND business_date = ?
               LIMIT 1""",
            (tenant_id, hotel_id, business_date),
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def _mark_sent(tenant_id: str, hotel_id: str, business_date: str) -> None:
    import uuid
    conn = db.get_connection()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO webclaw_job_marker
               (id, job_key, tenant_id, hotel_id, business_date)
               VALUES (?, 'manager_flash', ?, ?, ?)""",
            (str(uuid.uuid4()), tenant_id, hotel_id, business_date),
        )
        conn.commit()
    except Exception:
        # PostgreSQL may need ON CONFLICT
        try:
            conn.execute(
                """INSERT INTO webclaw_job_marker
                   (id, job_key, tenant_id, hotel_id, business_date)
                   VALUES (?, 'manager_flash', ?, ?, ?)
                   ON CONFLICT DO NOTHING""",
                (str(uuid.uuid4()), tenant_id, hotel_id, business_date),
            )
            conn.commit()
        except Exception:
            pass
    finally:
        conn.close()


async def _send_flash_email(
    *,
    hotel_name: str,
    business_date: str,
    currency: str,
    kpis: dict,
    recipients: list[dict],
) -> list[dict]:
    if not recipients:
        return []
    from notifications import channels

    if not channels.email_configured():
        return [{"status": "skipped", "reason": "email not configured"}]

    subject = f"Manager flash — {hotel_name} — {business_date}"
    body = (
        f"Daily manager flash for {hotel_name} ({business_date}).\n\n"
        f"Room revenue: {kpis.get('room_revenue')} {currency}\n"
        f"Occupancy: {kpis.get('occupancy_pct')}%\n"
        f"ADR: {kpis.get('adr')}\n"
        f"RevPAR: {kpis.get('revpar')}\n"
        f"Rooms sold: {kpis.get('rooms_sold')}\n"
        f"Cancellations: {kpis.get('cancellations')}\n\n"
        "Open Reports → Manager flash in the PMS for the full view."
    )
    results = []
    for r in recipients:
        try:
            res = await channels.send_email(
                to=r["email"],
                subject=subject,
                body=body,
            )
            results.append({"email": r["email"], "role": r.get("role_code"), **res})
        except Exception as exc:
            log.exception("manager flash email failed to %s", r.get("email"))
            results.append({"email": r["email"], "status": "error", "message": str(exc)})
    return results


async def run_manager_flash_for_hotel(
    *,
    tenant_id: str,
    hotel: dict,
    force: bool = False,
) -> dict:
    settings = _parse_settings(hotel.get("settings_json"))
    policy = _flash_policy(settings)
    if not force and not policy["enabled"]:
        return {"status": "skipped", "reason": "disabled"}

    local_now = hotel_local_now(hotel.get("timezone"))
    if not force and local_now.hour < policy["hour"]:
        return {"status": "skipped", "reason": "before_flash_hour"}

    bdate = local_now.date().isoformat()
    # Flash covers prior business day once morning hour is reached
    if local_now.hour < 12:
        bdate = (local_now.date() - timedelta(days=1)).isoformat()

    hotel_id = str(hotel["id"])
    if not force and _already_sent_today(tenant_id, hotel_id, bdate):
        return {"status": "skipped", "reason": "already_sent", "business_date": bdate}

    from services import analytics as ax

    try:
        payload = ax.performance(tenant_id, from_date=bdate, to_date=bdate)
    except Exception as exc:
        log.exception("manager flash analytics failed")
        return {"status": "error", "message": str(exc)}

    kpis = payload.get("kpis") or {}
    recipients = _staff_finance_emails(tenant_id)
    # Prefer owners only for flash; fall back to finance list
    owners = [r for r in recipients if r.get("role_code") == "HOTEL_OWNER"]
    send_to = owners or recipients
    email_results = await _send_flash_email(
        hotel_name=str(hotel.get("name") or "Hotel"),
        business_date=bdate,
        currency=str(hotel.get("currency") or "USD"),
        kpis=kpis,
        recipients=send_to,
    )
    _mark_sent(tenant_id, hotel_id, bdate)
    return {
        "status": "ok",
        "hotel_id": hotel_id,
        "business_date": bdate,
        "emails": email_results,
        "kpis": kpis,
    }


async def run_due_manager_flash_emails() -> dict:
    hotels = list_hotels_for_audit()
    ran = []
    for hotel in hotels:
        tid = str(hotel.get("tenant_id") or "")
        if not tid:
            continue
        try:
            result = await run_manager_flash_for_hotel(tenant_id=tid, hotel=hotel)
            if result.get("status") == "ok":
                ran.append(result)
        except Exception:
            log.exception("manager flash failed for hotel %s", hotel.get("id"))
    return {"status": "ok", "ran": ran, "checked": len(hotels)}
