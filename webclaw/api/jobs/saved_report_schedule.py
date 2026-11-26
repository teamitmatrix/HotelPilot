"""Run due saved custom reports and email CSV summaries."""
from __future__ import annotations

import csv
import io
import logging
import uuid
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import db
log = logging.getLogger("webclaw.jobs.saved_report_schedule")


def _already_sent(tenant_id: str, schedule_id: str, business_date: str) -> bool:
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
               WHERE job_key = ? AND tenant_id = ? AND hotel_id = ? AND business_date = ?
               LIMIT 1""",
            (f"saved_report:{schedule_id}", tenant_id, schedule_id, business_date),
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def _mark_sent(tenant_id: str, schedule_id: str, business_date: str) -> None:
    conn = db.get_connection()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO webclaw_job_marker
               (id, job_key, tenant_id, hotel_id, business_date)
               VALUES (?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), f"saved_report:{schedule_id}", tenant_id, schedule_id, business_date),
        )
        conn.commit()
    except Exception:
        try:
            conn.execute(
                """INSERT INTO webclaw_job_marker
                   (id, job_key, tenant_id, hotel_id, business_date)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT DO NOTHING""",
                (str(uuid.uuid4()), f"saved_report:{schedule_id}", tenant_id, schedule_id, business_date),
            )
            conn.commit()
        except Exception:
            pass
    finally:
        conn.close()


def _should_run(preset: str, weekday: Any, local_now: datetime) -> bool:
    if preset == "daily":
        return True
    if preset == "weekly":
        # Python Monday=0
        want = 0 if weekday is None or str(weekday).strip() == "" else int(weekday)
        return local_now.weekday() == want
    if preset == "monthly":
        return local_now.day == 1
    return False


def _rows_to_csv(columns: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(c, "") for c in columns])
    return buf.getvalue()


async def run_schedule_once(sched: dict, *, force: bool = False) -> dict:
    from services import saved_reports as sr

    tenant_id = str(sched["tenant_id"])
    schedule_id = str(sched["id"])
    try:
        tz = ZoneInfo(str(sched.get("timezone") or "UTC"))
    except Exception:
        tz = ZoneInfo("UTC")
    local_now = datetime.now(tz)
    hour = int(sched.get("hour") or 7)
    if not force and local_now.hour < hour:
        return {"status": "skipped", "reason": "before_hour"}
    if not force and not _should_run(str(sched.get("cron_preset") or "daily"), sched.get("weekday"), local_now):
        return {"status": "skipped", "reason": "not_due_today"}
    bdate = local_now.date().isoformat()
    if not force and _already_sent(tenant_id, schedule_id, bdate):
        return {"status": "skipped", "reason": "already_sent", "business_date": bdate}

    result = sr.run_report(tenant_id, dataset="", report_id=str(sched["saved_report_id"]))
    columns = list(result.get("columns") or [])
    rows = list(result.get("rows") or [])
    csv_body = _rows_to_csv(columns, rows)
    recipients = [str(e).strip() for e in (sched.get("recipients") or []) if str(e).strip()]
    email_results: list[dict] = []
    if recipients:
        from notifications import channels
        if channels.email_configured():
            subject = f"Scheduled report — {sched.get('report_name') or 'Custom'} — {bdate}"
            body = (
                f"Scheduled custom report for {sched.get('hotel_name') or 'hotel'} ({bdate}).\n"
                f"Dataset: {result.get('label') or sched.get('dataset')}\n"
                f"Rows: {result.get('row_count') or len(rows)}\n\n"
                f"{csv_body[:15000]}"
            )
            for email in recipients:
                try:
                    res = await channels.send_email(to=email, subject=subject, body=body)
                    email_results.append({"email": email, **res})
                except Exception as exc:
                    email_results.append({"email": email, "status": "error", "message": str(exc)})
        else:
            email_results.append({"status": "skipped", "reason": "email not configured"})
    else:
        email_results.append({"status": "skipped", "reason": "no recipients"})

    _mark_sent(tenant_id, schedule_id, bdate)
    sr.mark_schedule_run(tenant_id, schedule_id, "ok")
    return {
        "status": "ok",
        "schedule_id": schedule_id,
        "business_date": bdate,
        "row_count": len(rows),
        "emails": email_results,
    }


async def run_due_saved_report_emails() -> dict:
    from services import saved_reports as sr

    schedules = sr.due_schedules_snapshot()
    ran = []
    for sched in schedules:
        try:
            result = await run_schedule_once(sched)
            if result.get("status") == "ok":
                ran.append(result)
        except Exception:
            log.exception("saved report schedule failed for %s", sched.get("id"))
            try:
                sr.mark_schedule_run(str(sched["tenant_id"]), str(sched["id"]), "error")
            except Exception:
                pass
    return {"status": "ok", "ran": ran, "checked": len(schedules)}
