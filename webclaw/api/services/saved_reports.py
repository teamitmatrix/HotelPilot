"""Saved / ad-hoc report builder over a small set of safe datasets."""
from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import db

DATASETS = {
    "reservations": {
        "label": "Reservations",
        "columns": [
            "id", "check_in", "check_out", "status", "rate", "guest_name",
            "room_number", "company_name", "booking_source", "promo_code",
        ],
    },
    "folio_charges": {
        "label": "Folio charges",
        "columns": [
            "id", "posting_date", "charge_type", "description", "amount",
            "folio_id", "guest_name", "room_number",
        ],
    },
    "competitor_rates": {
        "label": "Competitor rates",
        "columns": [
            "stay_date", "competitor_name", "room_type_label", "channel",
            "nightly_rate", "source",
        ],
    },
    "venue_bookings": {
        "label": "Venue / spa bookings",
        "columns": [
            "scheduled_at", "venue_name", "venue_kind", "offering_title",
            "guest_name", "status", "amount",
        ],
    },
    "work_orders": {
        "label": "Work orders",
        "columns": [
            "created_at", "title", "category", "priority", "status",
            "room_number", "vendor_name", "estimated_cost", "actual_cost",
        ],
    },
}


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


def list_datasets() -> dict:
    return {
        "status": "ok",
        "datasets": [
            {"key": k, "label": v["label"], "columns": list(v["columns"])}
            for k, v in DATASETS.items()
        ],
    }


def list_saved(tenant_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        rows = conn.execute(
            """SELECT id, name, dataset, definition_json, created_by, created_at, updated_at
               FROM hospitalityclaw_saved_report
               WHERE tenant_id = ?
               ORDER BY updated_at DESC""",
            (tenant_id,),
        ).fetchall()
        reports = []
        for r in rows:
            try:
                definition = json.loads(_g(r, "definition_json") or "{}")
            except Exception:
                definition = {}
            reports.append({
                "id": str(_g(r, "id")),
                "name": _g(r, "name"),
                "dataset": _g(r, "dataset"),
                "definition": definition,
                "created_by": _g(r, "created_by"),
                "created_at": _g(r, "created_at"),
                "updated_at": _g(r, "updated_at"),
            })
        return {"status": "ok", "reports": reports}
    finally:
        conn.close()


def save_report(tenant_id: str, body: dict, *, user_id: str | None = None) -> dict:
    name = str(body.get("name") or "").strip()
    dataset = str(body.get("dataset") or "").strip()
    if not name or dataset not in DATASETS:
        raise ValueError("name and valid dataset are required")
    columns = body.get("columns") or DATASETS[dataset]["columns"]
    if not isinstance(columns, list) or not columns:
        raise ValueError("columns required")
    allowed = set(DATASETS[dataset]["columns"])
    columns = [c for c in columns if c in allowed]
    if not columns:
        raise ValueError("No valid columns selected")
    definition = {
        "columns": columns,
        "from_date": body.get("from_date"),
        "to_date": body.get("to_date"),
        "status": body.get("status"),
        "limit": min(1000, int(body.get("limit") or 200)),
    }
    conn = _erp()
    try:
        ensure_schema(conn)
        rid = body.get("id") or str(uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_saved_report WHERE id = ? AND tenant_id = ?",
            (rid, tenant_id),
        ).fetchone()
        payload = json.dumps(definition)
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_saved_report
                   SET name = ?, dataset = ?, definition_json = ?,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND tenant_id = ?""",
                (name, dataset, payload, rid, tenant_id),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_saved_report
                   (id, tenant_id, name, dataset, definition_json, created_by)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (rid, tenant_id, name, dataset, payload, user_id),
            )
        conn.commit()
        return {"status": "ok", "id": rid}
    finally:
        conn.close()


def delete_report(tenant_id: str, report_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            "DELETE FROM hospitalityclaw_saved_report WHERE id = ? AND tenant_id = ?",
            (report_id, tenant_id),
        )
        conn.commit()
        return {"status": "ok"}
    finally:
        conn.close()


def run_report(
    tenant_id: str,
    *,
    dataset: str,
    columns: list[str] | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
    limit: int = 200,
    report_id: str | None = None,
) -> dict:
    if report_id:
        conn = _erp()
        try:
            ensure_schema(conn)
            row = conn.execute(
                """SELECT dataset, definition_json FROM hospitalityclaw_saved_report
                   WHERE id = ? AND tenant_id = ?""",
                (report_id, tenant_id),
            ).fetchone()
            if not row:
                raise ValueError("Saved report not found")
            dataset = str(_g(row, "dataset"))
            try:
                definition = json.loads(_g(row, "definition_json") or "{}")
            except Exception:
                definition = {}
            columns = definition.get("columns") or columns
            from_date = from_date or definition.get("from_date")
            to_date = to_date or definition.get("to_date")
            status = status or definition.get("status")
            limit = int(definition.get("limit") or limit)
        finally:
            conn.close()

    if dataset not in DATASETS:
        raise ValueError("Unknown dataset")
    allowed = DATASETS[dataset]["columns"]
    cols = [c for c in (columns or allowed) if c in allowed] or list(allowed)
    today = date.today()
    start = from_date or today.replace(day=1).isoformat()
    end = to_date or today.isoformat()
    lim = max(1, min(1000, int(limit)))

    conn = _erp()
    try:
        ensure_schema(conn)
        rows_out: list[dict] = []
        if dataset == "reservations":
            sql = """SELECT r.id, r.check_in, r.check_out, r.status, r.rate,
                            r.company_name, r.booking_source, r.promo_code,
                            TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name,
                            rm.room_number
                     FROM hospitalityclaw_reservation r
                     LEFT JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                     LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                     WHERE r.tenant_id = ?
                       AND date(r.check_in) >= date(?)
                       AND date(r.check_in) <= date(?)"""
            params: list[Any] = [tenant_id, start, end]
            if status:
                sql += " AND r.status = ?"
                params.append(status)
            sql += " ORDER BY r.check_in DESC LIMIT ?"
            params.append(lim)
            for r in conn.execute(sql, params).fetchall():
                rows_out.append({
                    "id": _g(r, "id"),
                    "check_in": _g(r, "check_in"),
                    "check_out": _g(r, "check_out"),
                    "status": _g(r, "status"),
                    "rate": _money(_g(r, "rate")),
                    "guest_name": _g(r, "guest_name"),
                    "room_number": _g(r, "room_number"),
                    "company_name": _g(r, "company_name"),
                    "booking_source": _g(r, "booking_source"),
                    "promo_code": _g(r, "promo_code"),
                })
        elif dataset == "folio_charges":
            sql = """SELECT c.id, c.posting_date, c.charge_type, c.description, c.amount,
                            c.folio_id,
                            TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name,
                            rm.room_number
                     FROM hospitalityclaw_folio_charge c
                     LEFT JOIN hospitalityclaw_folio f ON f.id = c.folio_id
                     LEFT JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                     LEFT JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                     LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                     WHERE c.tenant_id = ?
                       AND date(c.posting_date) >= date(?)
                       AND date(c.posting_date) <= date(?)"""
            params = [tenant_id, start, end]
            if status:
                sql += " AND c.charge_type = ?"
                params.append(status)
            sql += " ORDER BY c.posting_date DESC LIMIT ?"
            params.append(lim)
            for r in conn.execute(sql, params).fetchall():
                rows_out.append({
                    "id": _g(r, "id"),
                    "posting_date": _g(r, "posting_date"),
                    "charge_type": _g(r, "charge_type"),
                    "description": _g(r, "description"),
                    "amount": _money(_g(r, "amount")),
                    "folio_id": _g(r, "folio_id"),
                    "guest_name": _g(r, "guest_name"),
                    "room_number": _g(r, "room_number"),
                })
        elif dataset == "competitor_rates":
            sql = """SELECT o.stay_date, o.room_type_label, o.channel, o.nightly_rate, o.source,
                            c.name AS competitor_name
                     FROM hospitalityclaw_competitor_rate_observation o
                     JOIN hospitalityclaw_competitor_property c ON c.id = o.competitor_id
                     WHERE o.tenant_id = ?
                       AND o.stay_date >= ? AND o.stay_date <= ?
                     ORDER BY o.stay_date DESC LIMIT ?"""
            for r in conn.execute(sql, (tenant_id, start, end, lim)).fetchall():
                rows_out.append({
                    "stay_date": _g(r, "stay_date"),
                    "competitor_name": _g(r, "competitor_name"),
                    "room_type_label": _g(r, "room_type_label"),
                    "channel": _g(r, "channel"),
                    "nightly_rate": _money(_g(r, "nightly_rate")),
                    "source": _g(r, "source"),
                })
        elif dataset == "venue_bookings":
            sql = """SELECT b.scheduled_at, b.guest_name, b.status, b.amount,
                            v.name AS venue_name, v.kind AS venue_kind,
                            o.title AS offering_title
                     FROM hospitalityclaw_venue_booking b
                     JOIN hospitalityclaw_venue v ON v.id = b.venue_id
                     LEFT JOIN hospitalityclaw_venue_offering o ON o.id = b.offering_id
                     WHERE b.tenant_id = ?
                       AND date(b.scheduled_at) >= date(?)
                       AND date(b.scheduled_at) <= date(?)"""
            params = [tenant_id, start, end]
            if status:
                sql += " AND b.status = ?"
                params.append(status)
            sql += " ORDER BY b.scheduled_at DESC LIMIT ?"
            params.append(lim)
            for r in conn.execute(sql, params).fetchall():
                rows_out.append({
                    "scheduled_at": _g(r, "scheduled_at"),
                    "venue_name": _g(r, "venue_name"),
                    "venue_kind": _g(r, "venue_kind"),
                    "offering_title": _g(r, "offering_title"),
                    "guest_name": _g(r, "guest_name"),
                    "status": _g(r, "status"),
                    "amount": _money(_g(r, "amount")),
                })
        elif dataset == "work_orders":
            sql = """SELECT wo.created_at, wo.title, wo.category, wo.priority, wo.status,
                            wo.vendor_name, wo.estimated_cost, wo.actual_cost,
                            rm.room_number
                     FROM hospitalityclaw_work_order wo
                     LEFT JOIN hospitalityclaw_room rm
                       ON rm.id = wo.room_id AND rm.tenant_id = wo.tenant_id
                     WHERE wo.tenant_id = ?
                       AND date(wo.created_at) >= date(?)
                       AND date(wo.created_at) <= date(?)"""
            params = [tenant_id, start, end]
            if status:
                sql += " AND wo.status = ?"
                params.append(status)
            sql += " ORDER BY wo.created_at DESC LIMIT ?"
            params.append(lim)
            for r in conn.execute(sql, params).fetchall():
                rows_out.append({
                    "created_at": _g(r, "created_at"),
                    "title": _g(r, "title"),
                    "category": _g(r, "category"),
                    "priority": _g(r, "priority"),
                    "status": _g(r, "status"),
                    "room_number": _g(r, "room_number"),
                    "vendor_name": _g(r, "vendor_name"),
                    "estimated_cost": _money(_g(r, "estimated_cost")),
                    "actual_cost": _money(_g(r, "actual_cost")),
                })

        projected = [{c: row.get(c) for c in cols} for row in rows_out]
        return {
            "status": "ok",
            "dataset": dataset,
            "label": DATASETS[dataset]["label"],
            "columns": cols,
            "from_date": start,
            "to_date": end,
            "row_count": len(projected),
            "rows": projected,
        }
    finally:
        conn.close()


def list_schedules(tenant_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        rows = conn.execute(
            """SELECT s.*, r.name AS report_name, r.dataset
               FROM hospitalityclaw_saved_report_schedule s
               JOIN hospitalityclaw_saved_report r ON r.id = s.saved_report_id
               WHERE s.tenant_id = ?
               ORDER BY s.updated_at DESC""",
            (tenant_id,),
        ).fetchall()
        items = []
        for r in rows:
            try:
                recipients = json.loads(_g(r, "recipients_json") or "[]")
            except Exception:
                recipients = []
            items.append({
                "id": str(_g(r, "id")),
                "saved_report_id": _g(r, "saved_report_id"),
                "report_name": _g(r, "report_name"),
                "dataset": _g(r, "dataset"),
                "cron_preset": _g(r, "cron_preset"),
                "hour": int(_g(r, "hour") or 7),
                "weekday": _g(r, "weekday"),
                "recipients": recipients if isinstance(recipients, list) else [],
                "is_active": bool(int(_g(r, "is_active") or 0)),
                "last_run_at": _g(r, "last_run_at"),
                "last_status": _g(r, "last_status"),
            })
        return {"status": "ok", "schedules": items}
    finally:
        conn.close()


def upsert_schedule(tenant_id: str, body: dict) -> dict:
    report_id = str(body.get("saved_report_id") or "").strip()
    if not report_id:
        raise ValueError("saved_report_id is required")
    preset = str(body.get("cron_preset") or "daily").strip().lower()
    if preset not in ("daily", "weekly", "monthly"):
        raise ValueError("cron_preset must be daily, weekly, or monthly")
    try:
        hour = max(0, min(23, int(body.get("hour") if body.get("hour") is not None else 7)))
    except Exception:
        hour = 7
    weekday = body.get("weekday")
    if weekday is not None and str(weekday).strip() != "":
        try:
            weekday = max(0, min(6, int(weekday)))
        except Exception:
            raise ValueError("weekday must be 0-6 (Mon=0)")
    else:
        weekday = 0 if preset == "weekly" else None
    recipients = body.get("recipients") or []
    if isinstance(recipients, str):
        recipients = [e.strip() for e in recipients.split(",") if e.strip()]
    if not isinstance(recipients, list):
        raise ValueError("recipients must be a list of emails")
    is_active = 1 if body.get("is_active", True) else 0
    conn = _erp()
    try:
        ensure_schema(conn)
        report = conn.execute(
            "SELECT id FROM hospitalityclaw_saved_report WHERE id = ? AND tenant_id = ?",
            (report_id, tenant_id),
        ).fetchone()
        if not report:
            raise ValueError("Saved report not found")
        sid = str(body.get("id") or uuid.uuid4())
        existing = conn.execute(
            "SELECT id FROM hospitalityclaw_saved_report_schedule WHERE id = ? AND tenant_id = ?",
            (sid, tenant_id),
        ).fetchone()
        payload = json.dumps(recipients)
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_saved_report_schedule
                   SET saved_report_id = ?, cron_preset = ?, hour = ?, weekday = ?,
                       recipients_json = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (report_id, preset, hour, weekday, payload, is_active, sid),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_saved_report_schedule
                   (id, tenant_id, saved_report_id, cron_preset, hour, weekday,
                    recipients_json, is_active)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (sid, tenant_id, report_id, preset, hour, weekday, payload, is_active),
            )
        conn.commit()
        return {"status": "ok", "id": sid}
    finally:
        conn.close()


def delete_schedule(tenant_id: str, schedule_id: str) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            "DELETE FROM hospitalityclaw_saved_report_schedule WHERE id = ? AND tenant_id = ?",
            (schedule_id, tenant_id),
        )
        conn.commit()
        return {"status": "ok"}
    finally:
        conn.close()


def mark_schedule_run(tenant_id: str, schedule_id: str, status: str) -> None:
    conn = _erp()
    try:
        ensure_schema(conn)
        conn.execute(
            """UPDATE hospitalityclaw_saved_report_schedule
               SET last_run_at = CURRENT_TIMESTAMP, last_status = ?,
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (status[:80], schedule_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()


def due_schedules_snapshot() -> list[dict]:
    """All active schedules joined with hotel timezone context for the job runner."""
    conn = _erp()
    try:
        ensure_schema(conn)
        rows = conn.execute(
            """SELECT s.*, r.name AS report_name, r.dataset, r.definition_json,
                      h.id AS hotel_id, h.name AS hotel_name, h.timezone, h.tenant_id AS hotel_tenant
               FROM hospitalityclaw_saved_report_schedule s
               JOIN hospitalityclaw_saved_report r ON r.id = s.saved_report_id
               LEFT JOIN hospitalityclaw_hotel h
                 ON h.tenant_id = s.tenant_id
               WHERE COALESCE(s.is_active, 1) = 1
               ORDER BY s.tenant_id, s.id"""
        ).fetchall()
        # Deduplicate: one hotel row per schedule (first hotel for tenant)
        seen: set[str] = set()
        out = []
        for r in rows:
            sid = str(_g(r, "id"))
            if sid in seen:
                continue
            seen.add(sid)
            try:
                recipients = json.loads(_g(r, "recipients_json") or "[]")
            except Exception:
                recipients = []
            out.append({
                "id": sid,
                "tenant_id": _g(r, "tenant_id"),
                "saved_report_id": _g(r, "saved_report_id"),
                "report_name": _g(r, "report_name"),
                "dataset": _g(r, "dataset"),
                "definition_json": _g(r, "definition_json"),
                "cron_preset": _g(r, "cron_preset") or "daily",
                "hour": int(_g(r, "hour") or 7),
                "weekday": _g(r, "weekday"),
                "recipients": recipients if isinstance(recipients, list) else [],
                "hotel_id": _g(r, "hotel_id"),
                "hotel_name": _g(r, "hotel_name"),
                "timezone": _g(r, "timezone") or "UTC",
            })
        return out
    finally:
        conn.close()
