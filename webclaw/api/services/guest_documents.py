"""Localized guest document templates (folio / registration card polish)."""
from __future__ import annotations

import json
import uuid
from typing import Any

import db
from services import fx_rates as fx

LOCALE_LABELS = {
    "en": {
        "folio_title": "Folio Receipt",
        "registration_title": "Registration Card",
        "guest": "Guest",
        "confirmation": "Confirmation",
        "folio": "Folio",
        "stay": "Stay",
        "charges": "Itemized charges",
        "total": "Total charged",
        "balance": "Balance due",
        "thanks": "Thank you for your stay.",
        "room": "Room",
        "signature": "Guest signature",
        "display_currency": "Display currency",
    },
    "es": {
        "folio_title": "Recibo de folio",
        "registration_title": "Tarjeta de registro",
        "guest": "Huésped",
        "confirmation": "Confirmación",
        "folio": "Folio",
        "stay": "Estancia",
        "charges": "Cargos detallados",
        "total": "Total cobrado",
        "balance": "Saldo pendiente",
        "thanks": "Gracias por su estancia.",
        "room": "Habitación",
        "signature": "Firma del huésped",
        "display_currency": "Moneda de visualización",
    },
    "fr": {
        "folio_title": "Reçu de folio",
        "registration_title": "Fiche d'enregistrement",
        "guest": "Client",
        "confirmation": "Confirmation",
        "folio": "Folio",
        "stay": "Séjour",
        "charges": "Détail des frais",
        "total": "Total facturé",
        "balance": "Solde dû",
        "thanks": "Merci pour votre séjour.",
        "room": "Chambre",
        "signature": "Signature du client",
        "display_currency": "Devise d'affichage",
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


def _labels(locale: str, body_json: str | None = None) -> dict:
    base = dict(LOCALE_LABELS.get(locale) or LOCALE_LABELS["en"])
    if body_json:
        try:
            custom = json.loads(body_json)
            if isinstance(custom, dict):
                base.update({k: str(v) for k, v in custom.items()})
        except Exception:
            pass
    return base


def list_templates(tenant_id: str, hotel_id: str | None = None) -> dict:
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, hotel_id)
        rows = conn.execute(
            """SELECT * FROM hospitalityclaw_document_template
               WHERE tenant_id = ? AND hotel_id = ?
               ORDER BY doc_kind, locale""",
            (tenant_id, hid),
        ).fetchall()
        return {
            "status": "ok",
            "hotel_id": hid,
            "builtin_locales": list(LOCALE_LABELS.keys()),
            "templates": [
                {
                    "id": str(_g(r, "id")),
                    "doc_kind": _g(r, "doc_kind"),
                    "locale": _g(r, "locale"),
                    "title": _g(r, "title"),
                    "body_json": _g(r, "body_json"),
                    "is_default": bool(int(_g(r, "is_default") or 0)),
                }
                for r in rows
            ],
        }
    finally:
        conn.close()


def upsert_template(tenant_id: str, body: dict) -> dict:
    kind = str(body.get("doc_kind") or "").strip()
    if kind not in ("folio", "invoice", "registration_card"):
        raise ValueError("doc_kind must be folio, invoice, or registration_card")
    locale = str(body.get("locale") or "en").strip().lower()[:8] or "en"
    title = str(body.get("title") or LOCALE_LABELS.get(locale, LOCALE_LABELS["en"]).get(
        "folio_title" if kind == "folio" else "registration_title", kind,
    )).strip()
    conn = _erp()
    try:
        ensure_schema(conn)
        hid = _hotel_id(conn, tenant_id, body.get("hotel_id"))
        existing = conn.execute(
            """SELECT id FROM hospitalityclaw_document_template
               WHERE tenant_id = ? AND hotel_id = ? AND doc_kind = ? AND locale = ?""",
            (tenant_id, hid, kind, locale),
        ).fetchone()
        tid = str(body.get("id") or (_g(existing, "id") if existing else uuid.uuid4()))
        body_json = body.get("body_json")
        if isinstance(body_json, dict):
            body_json = json.dumps(body_json)
        is_default = 1 if body.get("is_default") else 0
        if existing:
            conn.execute(
                """UPDATE hospitalityclaw_document_template
                   SET title = ?, body_json = ?, is_default = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (title, body_json, is_default, tid),
            )
        else:
            conn.execute(
                """INSERT INTO hospitalityclaw_document_template
                   (id, tenant_id, hotel_id, doc_kind, locale, title, body_json, is_default)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (tid, tenant_id, hid, kind, locale, title, body_json, is_default),
            )
        if is_default:
            conn.execute(
                """UPDATE hospitalityclaw_document_template
                   SET is_default = 0
                   WHERE tenant_id = ? AND hotel_id = ? AND doc_kind = ? AND id != ?""",
                (tenant_id, hid, kind, tid),
            )
        conn.commit()
        return {"status": "ok", "id": tid}
    finally:
        conn.close()


def render_document(
    tenant_id: str,
    *,
    doc_kind: str,
    reservation_id: str | None = None,
    folio_id: str | None = None,
    locale: str = "en",
    display_currency: str | None = None,
) -> dict:
    if doc_kind not in ("folio", "invoice", "registration_card"):
        raise ValueError("doc_kind must be folio, invoice, or registration_card")
    locale = (locale or "en").lower()[:8]
    conn = _erp()
    try:
        ensure_schema(conn)
        hotel = conn.execute(
            """SELECT id, name, currency FROM hospitalityclaw_hotel
               WHERE tenant_id = ? ORDER BY created_at ASC LIMIT 1""",
            (tenant_id,),
        ).fetchone()
        if not hotel:
            raise ValueError("Hotel not found")
        hid = str(_g(hotel, "id"))
        hotel_currency = str(_g(hotel, "currency") or "USD")
        tmpl = conn.execute(
            """SELECT * FROM hospitalityclaw_document_template
               WHERE tenant_id = ? AND hotel_id = ? AND doc_kind = ? AND locale = ?
               LIMIT 1""",
            (tenant_id, hid, doc_kind, locale),
        ).fetchone()
        labels = _labels(locale, _g(tmpl, "body_json") if tmpl else None)
        title = _g(tmpl, "title") if tmpl else labels.get(
            "folio_title" if doc_kind in ("folio", "invoice") else "registration_title"
        )

        res = None
        if reservation_id:
            res = conn.execute(
                """SELECT r.*, g.first_name, g.last_name, g.email, g.phone,
                          g.preferences_json, rm.room_number
                   FROM hospitalityclaw_reservation r
                   JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                   LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                   WHERE r.id = ? AND r.tenant_id = ?""",
                (reservation_id, tenant_id),
            ).fetchone()
        folio = None
        if folio_id:
            folio = conn.execute(
                """SELECT f.*, g.first_name, g.last_name, r.confirmation_code,
                          r.check_in, r.check_out, rm.room_number
                   FROM hospitalityclaw_folio f
                   JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                   LEFT JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                   LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                   WHERE f.id = ? AND f.tenant_id = ?""",
                (folio_id, tenant_id),
            ).fetchone()
        elif reservation_id:
            folio = conn.execute(
                """SELECT f.*, g.first_name, g.last_name, r.confirmation_code,
                          r.check_in, r.check_out, rm.room_number
                   FROM hospitalityclaw_folio f
                   JOIN hospitalityclaw_guest g ON g.id = f.guest_id
                   LEFT JOIN hospitalityclaw_reservation r ON r.id = f.reservation_id
                   LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
                   WHERE f.reservation_id = ? AND f.tenant_id = ?
                   ORDER BY f.created_at DESC LIMIT 1""",
                (reservation_id, tenant_id),
            ).fetchone()

        base_currency = str(_g(folio, "currency") or hotel_currency)
        disp = (display_currency or base_currency).upper()
        guest_name = ""
        if folio:
            guest_name = f"{_g(folio, 'first_name') or ''} {_g(folio, 'last_name') or ''}".strip()
        elif res:
            guest_name = f"{_g(res, 'first_name') or ''} {_g(res, 'last_name') or ''}".strip()

        charges = []
        total = "0.00"
        balance = "0.00"
        if folio and doc_kind in ("folio", "invoice"):
            fid = str(_g(folio, "id"))
            try:
                for c in conn.execute(
                    """SELECT posting_date, charge_type, description, amount
                       FROM hospitalityclaw_folio_charge
                       WHERE folio_id = ? AND tenant_id = ?
                       ORDER BY posting_date, created_at""",
                    (fid, tenant_id),
                ).fetchall():
                    charges.append({
                        "posting_date": _g(c, "posting_date"),
                        "charge_type": _g(c, "charge_type"),
                        "description": _g(c, "description"),
                        "amount": _g(c, "amount"),
                    })
            except Exception:
                charges = []
            total = str(_g(folio, "total_amount") or "0")
            balance = str(_g(folio, "balance") or "0")

        fx_line = None
        if disp != base_currency and doc_kind in ("folio", "invoice"):
            try:
                conv_total = fx.convert(
                    tenant_id, total, from_currency=base_currency, to_currency=disp, hotel_id=hid,
                )
                conv_bal = fx.convert(
                    tenant_id, balance, from_currency=base_currency, to_currency=disp, hotel_id=hid,
                )
                fx_line = {
                    "display_currency": disp,
                    "rate": conv_total.get("rate"),
                    "total": conv_total.get("amount"),
                    "balance": conv_bal.get("amount"),
                }
            except Exception as exc:
                fx_line = {"error": str(exc)}

        lines = [f"{_g(hotel, 'name')} — {title}", ""]
        lines.append(f"{labels['guest']}: {guest_name or '—'}")
        conf = _g(folio, "confirmation_code") or _g(res, "confirmation_code") or ""
        if conf:
            lines.append(f"{labels['confirmation']}: {conf}")
        if folio:
            lines.append(f"{labels['folio']}: {_g(folio, 'id')}")
        cin = _g(folio, "check_in") or _g(res, "check_in") or ""
        cout = _g(folio, "check_out") or _g(res, "check_out") or ""
        if cin or cout:
            lines.append(f"{labels['stay']}: {cin} → {cout}")
        room = _g(folio, "room_number") or _g(res, "room_number")
        if room:
            lines.append(f"{labels['room']}: {room}")
        lines.append("")
        if doc_kind == "registration_card":
            lines.append(labels["signature"])
            lines.append("_" * 40)
        else:
            lines.append(labels["charges"])
            lines.append("-" * 56)
            for c in charges:
                lines.append(
                    f"{str(c.get('posting_date') or '')[:10]}  "
                    f"{str(c.get('description') or c.get('charge_type') or '')[:36]:<36} "
                    f"{c.get('amount')} {base_currency}"
                )
            lines.append("-" * 56)
            lines.append(f"{labels['total']}: {total} {base_currency}")
            lines.append(f"{labels['balance']}: {balance} {base_currency}")
            if fx_line and not fx_line.get("error"):
                lines.append(
                    f"{labels['display_currency']} ({disp} @ {fx_line.get('rate')}): "
                    f"{fx_line.get('total')} / bal {fx_line.get('balance')}"
                )
            lines.append("")
            lines.append(labels["thanks"])

        # PDF via existing builder when folio-like
        pdf_b64 = None
        if doc_kind in ("folio", "invoice") and folio:
            try:
                import base64
                from notifications.pdf_receipt import build_folio_pdf
                pdf = build_folio_pdf(
                    hotel_name=str(_g(hotel, "name") or "Hotel"),
                    guest_name=guest_name or "Guest",
                    folio_id=str(_g(folio, "id")),
                    confirmation_code=str(conf or ""),
                    checkin_date=str(cin or ""),
                    checkout_date=str(cout or ""),
                    currency=base_currency,
                    charges=charges,
                    total_amount=total,
                    balance=balance,
                    locale_title=str(title),
                    locale_labels=labels,
                    fx_line=fx_line if fx_line and not fx_line.get("error") else None,
                )
                pdf_b64 = base64.b64encode(pdf).decode("ascii")
            except TypeError:
                # Older signature without locale kwargs
                try:
                    import base64
                    from notifications.pdf_receipt import build_folio_pdf
                    pdf = build_folio_pdf(
                        hotel_name=str(_g(hotel, "name") or "Hotel"),
                        guest_name=guest_name or "Guest",
                        folio_id=str(_g(folio, "id")),
                        confirmation_code=str(conf or ""),
                        checkin_date=str(cin or ""),
                        checkout_date=str(cout or ""),
                        currency=base_currency,
                        charges=charges,
                        total_amount=total,
                        balance=balance,
                    )
                    pdf_b64 = base64.b64encode(pdf).decode("ascii")
                except Exception:
                    pdf_b64 = None
            except Exception:
                pdf_b64 = None

        return {
            "status": "ok",
            "doc_kind": doc_kind,
            "locale": locale,
            "title": title,
            "labels": labels,
            "text": "\n".join(lines),
            "currency": base_currency,
            "display_currency": disp,
            "fx": fx_line,
            "pdf_base64": pdf_b64,
        }
    finally:
        conn.close()
