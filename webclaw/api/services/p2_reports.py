"""P2 hospitality reports — company/TA, nationality/segment, repeat guests,
package/promo performance, direct vs OTA profitability, ancillary/upsell,
multi-property consolidation, budget vs actual, lost & found, room moves / VIP."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from services import analytics as ax


def _dec(val) -> Decimal:
    try:
        return Decimal(str(val or "0"))
    except Exception:
        return Decimal("0")


def _money(val) -> str:
    return str(_dec(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _nights(check_in, check_out) -> int:
    try:
        cin = date.fromisoformat(str(check_in)[:10])
        cout = date.fromisoformat(str(check_out)[:10])
        return max(1, (cout - cin).days)
    except Exception:
        return 1


def _resolve_range(from_date: str | None, to_date: str | None) -> tuple[date, date]:
    today = date.today()
    start = date.fromisoformat(from_date) if from_date else today.replace(day=1)
    end = date.fromisoformat(to_date) if to_date else today
    if end < start:
        raise ValueError("to_date must be on or after from_date")
    return start, end


def _overlap_nights(check_in, check_out, start: date, end: date) -> int:
    try:
        cin = date.fromisoformat(str(check_in)[:10])
        cout = date.fromisoformat(str(check_out)[:10])
    except Exception:
        return 0
    left = max(cin, start)
    right = min(cout, end + __import__("datetime").timedelta(days=1))
    if right <= left:
        return 0
    return (right - left).days


_COMPANY_RE = re.compile(r"(?:company|corp|corporate)\s*[:=]\s*([^|;]+)", re.I)
_AGENT_RE = re.compile(r"(?:travel\s*agent|agent|ta)\s*[:=]\s*([^|;]+)", re.I)
_SEGMENT_RE = re.compile(r"(?:segment|market)\s*[:=]\s*([^|;]+)", re.I)


def _parse_note_field(notes: str | None, pattern: re.Pattern) -> str | None:
    if not notes:
        return None
    m = pattern.search(notes)
    if not m:
        return None
    return m.group(1).strip() or None


def _active_status(status: str | None) -> bool:
    return str(status or "") in ("reserved", "pre_checked_in", "checked_in", "checked_out")


def company_travel_agent_production(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Room nights and revenue by company / travel agent."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        try:
            rows = conn.execute(
                """SELECT r.id, r.check_in, r.check_out, r.rate, r.status, r.notes,
                          r.company_name, r.travel_agent, g.company_name AS guest_company
                   FROM hospitalityclaw_reservation r
                   JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                   WHERE r.tenant_id = ?
                     AND date(r.check_in) <= date(?)
                     AND date(r.check_out) > date(?)""",
                (tenant_id, end.isoformat(), start.isoformat()),
            ).fetchall()
        except Exception:
            rows = conn.execute(
                """SELECT r.id, r.check_in, r.check_out, r.rate, r.status, r.notes
                   FROM hospitalityclaw_reservation r
                   WHERE r.tenant_id = ?
                     AND date(r.check_in) <= date(?)
                     AND date(r.check_out) > date(?)""",
                (tenant_id, end.isoformat(), start.isoformat()),
            ).fetchall()

        buckets: dict[tuple[str, str], dict[str, Any]] = {}
        for row in rows:
            if not _active_status(ax._g(row, "status")):
                continue
            rn = _overlap_nights(ax._g(row, "check_in"), ax._g(row, "check_out"), start, end)
            if rn <= 0:
                continue
            rate = _dec(ax._g(row, "rate"))
            rev = rate * Decimal(rn)
            company = (
                ax._g(row, "company_name")
                or ax._g(row, "guest_company")
                or _parse_note_field(ax._g(row, "notes"), _COMPANY_RE)
            )
            agent = ax._g(row, "travel_agent") or _parse_note_field(ax._g(row, "notes"), _AGENT_RE)
            if company:
                key = ("company", str(company).strip())
            elif agent:
                key = ("travel_agent", str(agent).strip())
            else:
                key = ("unassigned", "No company / agent")
            slot = buckets.setdefault(key, {
                "kind": key[0],
                "name": key[1],
                "bookings": 0,
                "room_nights": 0,
                "revenue": Decimal("0"),
            })
            slot["bookings"] += 1
            slot["room_nights"] += rn
            slot["revenue"] += rev

        lines = []
        for slot in sorted(buckets.values(), key=lambda s: (-s["room_nights"], s["name"])):
            rn = int(slot["room_nights"])
            rev = slot["revenue"]
            lines.append({
                "kind": slot["kind"],
                "name": slot["name"],
                "bookings": slot["bookings"],
                "room_nights": rn,
                "revenue": _money(rev),
                "adr": _money(rev / Decimal(rn) if rn else 0),
            })
        total_rn = sum(int(l["room_nights"]) for l in lines)
        total_rev = sum((_dec(l["revenue"]) for l in lines), Decimal("0"))
        total_bookings = sum(int(l["bookings"]) for l in lines)
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "bookings": total_bookings,
                "room_nights": total_rn,
                "revenue": _money(total_rev),
                "adr": _money(total_rev / Decimal(total_rn) if total_rn else 0),
                "companies": sum(1 for l in lines if l["kind"] == "company"),
                "travel_agents": sum(1 for l in lines if l["kind"] == "travel_agent"),
            },
            "lines": lines,
        }
    finally:
        conn.close()


def nationality_market_segment(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Guest stays by nationality and market segment."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        channel_map = ax._channel_reservation_ids(conn, tenant_id)
        try:
            rows = conn.execute(
                """SELECT r.id, r.check_in, r.check_out, r.rate, r.status, r.notes,
                          r.market_segment, r.booking_source,
                          g.nationality, g.market_segment AS guest_segment
                   FROM hospitalityclaw_reservation r
                   JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                   WHERE r.tenant_id = ?
                     AND date(r.check_in) <= date(?)
                     AND date(r.check_out) > date(?)""",
                (tenant_id, end.isoformat(), start.isoformat()),
            ).fetchall()
        except Exception:
            rows = conn.execute(
                """SELECT r.id, r.check_in, r.check_out, r.rate, r.status, r.notes,
                          g.nationality
                   FROM hospitalityclaw_reservation r
                   JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                   WHERE r.tenant_id = ?
                     AND date(r.check_in) <= date(?)
                     AND date(r.check_out) > date(?)""",
                (tenant_id, end.isoformat(), start.isoformat()),
            ).fetchall()

        by_nat: dict[str, dict[str, Any]] = {}
        by_seg: dict[str, dict[str, Any]] = {}

        for row in rows:
            if not _active_status(ax._g(row, "status")):
                continue
            rn = _overlap_nights(ax._g(row, "check_in"), ax._g(row, "check_out"), start, end)
            if rn <= 0:
                continue
            rev = _dec(ax._g(row, "rate")) * Decimal(rn)
            nat = (ax._g(row, "nationality") or "").strip() or "Unknown"
            segment = (
                ax._g(row, "market_segment")
                or ax._g(row, "guest_segment")
                or _parse_note_field(ax._g(row, "notes"), _SEGMENT_RE)
            )
            if not segment:
                ota = channel_map.get(str(ax._g(row, "id")))
                bucket, label = ax._classify_source(ax._g(row, "notes"), ota)
                if ax._g(row, "booking_source") == "direct_website" or bucket == "direct_website":
                    segment = "Direct"
                elif bucket == "ota":
                    segment = f"OTA / {label}"
                else:
                    segment = "Walk-in / other"

            for store, key in ((by_nat, nat), (by_seg, str(segment))):
                slot = store.setdefault(key, {
                    "label": key,
                    "bookings": 0,
                    "room_nights": 0,
                    "revenue": Decimal("0"),
                })
                slot["bookings"] += 1
                slot["room_nights"] += rn
                slot["revenue"] += rev

        def _lines(store: dict) -> list[dict]:
            out = []
            for slot in sorted(store.values(), key=lambda s: (-s["room_nights"], s["label"])):
                rn = int(slot["room_nights"])
                rev = slot["revenue"]
                out.append({
                    "label": slot["label"],
                    "bookings": slot["bookings"],
                    "room_nights": rn,
                    "revenue": _money(rev),
                    "adr": _money(rev / Decimal(rn) if rn else 0),
                })
            return out

        nationalities = _lines(by_nat)
        segments = _lines(by_seg)
        total_rn = sum(int(l["room_nights"]) for l in nationalities)
        total_rev = sum((_dec(l["revenue"]) for l in nationalities), Decimal("0"))
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "bookings": sum(int(l["bookings"]) for l in nationalities),
                "room_nights": total_rn,
                "revenue": _money(total_rev),
                "nationalities": len(nationalities),
                "segments": len(segments),
            },
            "nationalities": nationalities,
            "segments": segments,
        }
    finally:
        conn.close()


def repeat_guest_report(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Guests with 2+ lifetime stays who had activity in the date range."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        rows = conn.execute(
            """SELECT r.id, r.guest_id, r.check_in, r.check_out, r.rate, r.status,
                      g.first_name, g.last_name, g.email, g.phone, g.nationality
               FROM hospitalityclaw_reservation r
               JOIN hospitalityclaw_guest g ON g.id = r.guest_id
               WHERE r.tenant_id = ?
                 AND r.status IN ('reserved','pre_checked_in','checked_in','checked_out')""",
            (tenant_id,),
        ).fetchall()

        # Identity key: prefer email, else phone, else guest_id
        identity: dict[str, dict[str, Any]] = {}
        for row in rows:
            email = (ax._g(row, "email") or "").strip().lower()
            phone = (ax._g(row, "phone") or "").strip()
            gid = str(ax._g(row, "guest_id"))
            key = f"email:{email}" if email else (f"phone:{phone}" if phone else f"guest:{gid}")
            slot = identity.setdefault(key, {
                "key": key,
                "guest_ids": set(),
                "first_name": ax._g(row, "first_name"),
                "last_name": ax._g(row, "last_name"),
                "email": ax._g(row, "email"),
                "phone": ax._g(row, "phone"),
                "nationality": ax._g(row, "nationality"),
                "stays": [],
            })
            slot["guest_ids"].add(gid)
            slot["stays"].append(row)

        lines = []
        for slot in identity.values():
            stays = [s for s in slot["stays"] if _active_status(ax._g(s, "status"))]
            if len(stays) < 2:
                continue
            # Must overlap report window
            in_range = [
                s for s in stays
                if _overlap_nights(ax._g(s, "check_in"), ax._g(s, "check_out"), start, end) > 0
            ]
            if not in_range:
                continue
            lifetime_rn = sum(_nights(ax._g(s, "check_in"), ax._g(s, "check_out")) for s in stays)
            lifetime_rev = sum(
                (_dec(ax._g(s, "rate")) * Decimal(_nights(ax._g(s, "check_in"), ax._g(s, "check_out")))
                 for s in stays),
                Decimal("0"),
            )
            range_rn = sum(
                _overlap_nights(ax._g(s, "check_in"), ax._g(s, "check_out"), start, end)
                for s in in_range
            )
            range_rev = sum(
                (_dec(ax._g(s, "rate")) * Decimal(
                    _overlap_nights(ax._g(s, "check_in"), ax._g(s, "check_out"), start, end)
                ) for s in in_range),
                Decimal("0"),
            )
            last_stay = max(str(ax._g(s, "check_in") or "") for s in stays)
            lines.append({
                "guest_name": f"{slot['first_name'] or ''} {slot['last_name'] or ''}".strip(),
                "email": slot["email"],
                "phone": slot["phone"],
                "nationality": slot["nationality"] or "—",
                "lifetime_stays": len(stays),
                "lifetime_nights": lifetime_rn,
                "lifetime_revenue": _money(lifetime_rev),
                "period_stays": len(in_range),
                "period_nights": range_rn,
                "period_revenue": _money(range_rev),
                "last_check_in": last_stay,
            })

        lines.sort(key=lambda l: (-int(l["lifetime_stays"]), -_dec(l["lifetime_revenue"]), l["guest_name"]))
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "repeat_guests": len(lines),
                "period_stays": sum(int(l["period_stays"]) for l in lines),
                "period_revenue": _money(sum((_dec(l["period_revenue"]) for l in lines), Decimal("0"))),
                "lifetime_stays": sum(int(l["lifetime_stays"]) for l in lines),
            },
            "guests": lines,
        }
    finally:
        conn.close()


def package_promotion_performance(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Bookings and revenue attributed to promo codes and packages."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        try:
            rows = conn.execute(
                """SELECT id, check_in, check_out, rate, status, promo_code, package_id, notes
                   FROM hospitalityclaw_reservation
                   WHERE tenant_id = ?
                     AND date(check_in) <= date(?)
                     AND date(check_out) > date(?)""",
                (tenant_id, end.isoformat(), start.isoformat()),
            ).fetchall()
        except Exception:
            rows = []

        packages = {}
        try:
            for p in conn.execute(
                "SELECT id, code, name FROM hospitalityclaw_package WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchall():
                packages[str(ax._g(p, "id"))] = {
                    "code": ax._g(p, "code"),
                    "name": ax._g(p, "name"),
                }
        except Exception:
            packages = {}

        promo_buckets: dict[str, dict[str, Any]] = {}
        pkg_buckets: dict[str, dict[str, Any]] = {}

        for row in rows:
            if not _active_status(ax._g(row, "status")):
                continue
            rn = _overlap_nights(ax._g(row, "check_in"), ax._g(row, "check_out"), start, end)
            if rn <= 0:
                continue
            rev = _dec(ax._g(row, "rate")) * Decimal(rn)
            code = (ax._g(row, "promo_code") or "").strip().upper()
            if not code:
                notes = str(ax._g(row, "notes") or "")
                m = re.search(r"promo\s*[:=]\s*([A-Z0-9_-]+)", notes, re.I)
                if m:
                    code = m.group(1).upper()
            if code:
                slot = promo_buckets.setdefault(code, {
                    "code": code, "bookings": 0, "room_nights": 0, "revenue": Decimal("0"),
                })
                slot["bookings"] += 1
                slot["room_nights"] += rn
                slot["revenue"] += rev

            pkg_id = ax._g(row, "package_id")
            if pkg_id:
                meta_p = packages.get(str(pkg_id), {})
                key = str(pkg_id)
                slot = pkg_buckets.setdefault(key, {
                    "package_id": key,
                    "code": meta_p.get("code") or key[:8],
                    "name": meta_p.get("name") or "Package",
                    "bookings": 0,
                    "room_nights": 0,
                    "revenue": Decimal("0"),
                })
                slot["bookings"] += 1
                slot["room_nights"] += rn
                slot["revenue"] += rev

        def _lines(store: dict, label_key: str = "code") -> list[dict]:
            out = []
            for slot in sorted(store.values(), key=lambda s: (-s["room_nights"], s.get(label_key, ""))):
                rn = int(slot["room_nights"])
                rev = slot["revenue"]
                line = {
                    "bookings": slot["bookings"],
                    "room_nights": rn,
                    "revenue": _money(rev),
                    "adr": _money(rev / Decimal(rn) if rn else 0),
                }
                for k, v in slot.items():
                    if k not in ("bookings", "room_nights", "revenue"):
                        line[k] = v
                out.append(line)
            return out

        promos = _lines(promo_buckets)
        pkgs = _lines(pkg_buckets, "name")
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "promo_bookings": sum(int(p["bookings"]) for p in promos),
                "promo_revenue": _money(sum((_dec(p["revenue"]) for p in promos), Decimal("0"))),
                "package_bookings": sum(int(p["bookings"]) for p in pkgs),
                "package_revenue": _money(sum((_dec(p["revenue"]) for p in pkgs), Decimal("0"))),
            },
            "promotions": promos,
            "packages": pkgs,
        }
    finally:
        conn.close()


def direct_vs_ota_profitability(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Direct vs OTA mix with estimated OTA commission and net revenue."""
    from services import p1_reports as p1
    prod = p1.channel_production(tenant_id, from_date=from_date, to_date=to_date)
    comm = p1.commission_estimate(tenant_id, from_date=from_date, to_date=to_date)

    channels = []
    direct_rev = Decimal("0")
    direct_rn = 0
    direct_bookings = 0
    ota_rev = Decimal("0")
    ota_rn = 0
    ota_bookings = 0
    ota_comm = Decimal("0")

    comm_by_label = {
        (c.get("label") or c.get("ota")): c
        for c in (comm.get("channels") or [])
    }

    for ch in prod.get("channels") or []:
        bucket = ch.get("bucket") or ""
        rev = _dec(ch.get("revenue"))
        rn = int(ch.get("room_nights") or 0)
        bookings = int(ch.get("bookings") or 0)
        line = {
            "label": ch.get("label"),
            "bucket": bucket,
            "bookings": bookings,
            "room_nights": rn,
            "revenue": _money(rev),
            "adr": ch.get("adr"),
            "commission_estimate": "0.00",
            "net_revenue": _money(rev),
        }
        if bucket == "ota":
            ota_rev += rev
            ota_rn += rn
            ota_bookings += bookings
            match = comm_by_label.get(ch.get("label")) or {}
            c_est = _dec(match.get("commission_estimate"))
            ota_comm += c_est
            line["commission_estimate"] = _money(c_est)
            line["net_revenue"] = _money(rev - c_est)
            line["commission_percent"] = match.get("commission_percent")
        else:
            direct_rev += rev
            direct_rn += rn
            direct_bookings += bookings
        channels.append(line)

    total_rev = direct_rev + ota_rev
    return {
        "hotel": prod.get("hotel"),
        "from_date": (prod.get("period") or {}).get("from_date") or from_date,
        "to_date": (prod.get("period") or {}).get("to_date") or to_date,
        "summary": {
            "direct_bookings": direct_bookings,
            "direct_room_nights": direct_rn,
            "direct_revenue": _money(direct_rev),
            "ota_bookings": ota_bookings,
            "ota_room_nights": ota_rn,
            "ota_revenue": _money(ota_rev),
            "ota_commission": _money(ota_comm),
            "ota_net": _money(ota_rev - ota_comm),
            "total_revenue": _money(total_rev),
            "total_net": _money(direct_rev + ota_rev - ota_comm),
            "direct_share_pct": str(
                ((direct_rev / total_rev) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if total_rev else Decimal("0")
            ),
        },
        "channels": channels,
    }


def ancillary_upsell_revenue(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Upsell acceptances + non-room folio charges (F&B / other ancillaries)."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)

        upsell_lines = []
        upsell_total = Decimal("0")
        try:
            rows = conn.execute(
                """SELECT a.id, a.kind, a.amount, a.status, a.created_at,
                          a.reservation_id, o.title AS offer_title
                   FROM hospitalityclaw_upsell_acceptance a
                   LEFT JOIN hospitalityclaw_upsell_offer o ON o.id = a.offer_id
                   WHERE a.tenant_id = ?
                     AND a.status = 'accepted'
                     AND date(a.created_at) >= date(?)
                     AND date(a.created_at) <= date(?)
                   ORDER BY a.created_at DESC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            by_kind: dict[str, dict[str, Any]] = {}
            for r in rows:
                amt = _dec(ax._g(r, "amount"))
                upsell_total += amt
                kind = str(ax._g(r, "kind") or "upsell")
                slot = by_kind.setdefault(kind, {
                    "kind": kind, "count": 0, "revenue": Decimal("0"),
                })
                slot["count"] += 1
                slot["revenue"] += amt
                upsell_lines.append({
                    "id": str(ax._g(r, "id")),
                    "kind": kind,
                    "title": ax._g(r, "offer_title") or kind,
                    "amount": _money(amt),
                    "reservation_id": ax._g(r, "reservation_id"),
                    "created_at": ax._g(r, "created_at"),
                })
            upsell_summary = [
                {
                    "kind": s["kind"],
                    "count": s["count"],
                    "revenue": _money(s["revenue"]),
                }
                for s in sorted(by_kind.values(), key=lambda x: -x["revenue"])
            ]
        except Exception:
            upsell_summary = []
            upsell_lines = []

        ancillary_total = Decimal("0")
        by_type: dict[str, dict[str, Any]] = {}
        try:
            charges = conn.execute(
                """SELECT charge_type, description, amount, posting_date, folio_id
                   FROM hospitalityclaw_folio_charge
                   WHERE tenant_id = ?
                     AND date(posting_date) >= date(?)
                     AND date(posting_date) <= date(?)
                     AND charge_type IN ('fnb', 'other')
                     AND CAST(amount AS REAL) > 0
                   ORDER BY posting_date DESC""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            for c in charges:
                desc = str(ax._g(c, "description") or "").lower()
                # Skip transfers, promo discounts, and upsell postings (counted via acceptance).
                if (
                    desc.startswith("[transferred]")
                    or "promo " in desc
                    or desc.startswith("upsell:")
                    or desc.startswith("upsell ")
                ):
                    continue
                amt = _dec(ax._g(c, "amount"))
                ancillary_total += amt
                ctype = str(ax._g(c, "charge_type") or "other")
                slot = by_type.setdefault(ctype, {
                    "charge_type": ctype, "lines": 0, "revenue": Decimal("0"),
                })
                slot["lines"] += 1
                slot["revenue"] += amt
            charge_summary = [
                {
                    "charge_type": s["charge_type"],
                    "lines": s["lines"],
                    "revenue": _money(s["revenue"]),
                }
                for s in sorted(by_type.values(), key=lambda x: -x["revenue"])
            ]
        except Exception:
            charge_summary = []

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "upsell_revenue": _money(upsell_total),
                "upsell_count": len(upsell_lines),
                "ancillary_revenue": _money(ancillary_total),
                "total_extra_revenue": _money(upsell_total + ancillary_total),
            },
            "upsells_by_kind": upsell_summary,
            "upsell_lines": upsell_lines[:200],
            "charges_by_type": charge_summary,
        }
    finally:
        conn.close()


def multi_property_consolidation(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    property_ids: list[str] | None = None,
) -> dict:
    """Owner/group rollup of occupancy, ADR, RevPAR, and room revenue by property."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        ids: list[str] = []
        for pid in property_ids or [tenant_id]:
            if pid and pid not in ids:
                ids.append(str(pid))
        if tenant_id not in ids:
            ids.insert(0, tenant_id)

        branches = []
        tot_rev = Decimal("0")
        tot_sold = 0
        tot_avail = 0
        for pid in ids:
            try:
                row = ax._branch_row(conn, pid, start, end)
                branches.append(row)
                tot_rev += _dec(row.get("room_revenue"))
                tot_sold += int(row.get("rooms_sold") or 0)
                tot_avail += int(row.get("rooms_available") or 0)
            except Exception:
                continue

        occ = round((tot_sold / tot_avail) * 100, 1) if tot_avail else 0.0
        adr = (tot_rev / Decimal(tot_sold)) if tot_sold else Decimal("0")
        revpar = (tot_rev / Decimal(tot_avail)) if tot_avail else Decimal("0")

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "properties": len(branches),
                "room_revenue": _money(tot_rev),
                "rooms_sold": tot_sold,
                "rooms_available": tot_avail,
                "occupancy_pct": occ,
                "adr": _money(adr),
                "revpar": _money(revpar),
            },
            "branches": branches,
        }
    finally:
        conn.close()


def budget_vs_actual(
    tenant_id: str,
    *,
    fiscal_year_id: str | None = None,
) -> dict:
    """ERP GL budget vs actual for the hotel company (empty if no budgets)."""
    conn = ax._erp()
    try:
        meta = ax._hotel_meta(conn, tenant_id)
        # Detect budget table
        try:
            conn.execute("SELECT 1 FROM budget LIMIT 1").fetchone()
        except Exception:
            return {
                "hotel": meta,
                "available": False,
                "message": "Budget table not available in this database.",
                "summary": {"budget_total": "0.00", "actual_total": "0.00", "variance_total": "0.00"},
                "lines": [],
                "fiscal_years": [],
            }

        fys = []
        try:
            for r in conn.execute(
                """SELECT id, name, start_date, end_date FROM fiscal_year
                   WHERE company_id = ? ORDER BY start_date DESC LIMIT 20""",
                (tenant_id,),
            ).fetchall():
                fys.append({
                    "id": str(ax._g(r, "id")),
                    "name": ax._g(r, "name"),
                    "start_date": ax._g(r, "start_date"),
                    "end_date": ax._g(r, "end_date"),
                })
        except Exception:
            fys = []

        fy_id = fiscal_year_id
        if not fy_id and fys:
            fy_id = fys[0]["id"]
        if not fy_id:
            return {
                "hotel": meta,
                "available": False,
                "message": "No fiscal year configured. Create budgets in Finance first.",
                "summary": {"budget_total": "0.00", "actual_total": "0.00", "variance_total": "0.00"},
                "lines": [],
                "fiscal_years": fys,
            }

        fy = conn.execute(
            "SELECT id, name, start_date, end_date FROM fiscal_year WHERE id = ?",
            (fy_id,),
        ).fetchone()
        if not fy:
            raise ValueError("Fiscal year not found")

        budget_count = conn.execute(
            "SELECT COUNT(*) FROM budget WHERE company_id = ? AND fiscal_year_id = ?",
            (tenant_id, fy_id),
        ).fetchone()[0]
        if not int(budget_count or 0):
            return {
                "hotel": meta,
                "available": False,
                "fiscal_year": {
                    "id": str(ax._g(fy, "id")),
                    "name": ax._g(fy, "name"),
                    "start_date": ax._g(fy, "start_date"),
                    "end_date": ax._g(fy, "end_date"),
                },
                "fiscal_years": fys,
                "message": "No budget lines for this fiscal year.",
                "summary": {"budget_total": "0.00", "actual_total": "0.00", "variance_total": "0.00"},
                "lines": [],
            }

        budgets = conn.execute(
            """SELECT b.id, b.account_id, b.cost_center_id, b.budget_amount,
                      a.name AS account_name, a.code AS account_code,
                      cc.name AS cost_center_name
               FROM budget b
               LEFT JOIN account a ON a.id = b.account_id
               LEFT JOIN cost_center cc ON cc.id = b.cost_center_id
               WHERE b.company_id = ? AND b.fiscal_year_id = ?
               ORDER BY a.name""",
            (tenant_id, fy_id),
        ).fetchall()

        start_d = str(ax._g(fy, "start_date"))[:10]
        end_d = str(ax._g(fy, "end_date"))[:10]
        lines = []
        bud_tot = Decimal("0")
        act_tot = Decimal("0")
        for b in budgets:
            budget_amt = _dec(ax._g(b, "budget_amount"))
            account_id = ax._g(b, "account_id")
            cc_id = ax._g(b, "cost_center_id")
            sql = """SELECT COALESCE(SUM(CAST(debit AS REAL)),0)
                            - COALESCE(SUM(CAST(credit AS REAL)),0) AS amt
                     FROM gl_entry
                     WHERE company_id = ?
                       AND COALESCE(is_cancelled, 0) = 0
                       AND date(posting_date) >= date(?)
                       AND date(posting_date) <= date(?)"""
            params: list[Any] = [tenant_id, start_d, end_d]
            if account_id:
                sql += " AND account_id = ?"
                params.append(account_id)
            if cc_id:
                sql += " AND cost_center_id = ?"
                params.append(cc_id)
            try:
                actual = _dec(conn.execute(sql, params).fetchone()[0])
            except Exception:
                actual = Decimal("0")
            variance = budget_amt - actual
            bud_tot += budget_amt
            act_tot += actual
            lines.append({
                "account_code": ax._g(b, "account_code"),
                "account_name": ax._g(b, "account_name") or "—",
                "cost_center": ax._g(b, "cost_center_name"),
                "budget": _money(budget_amt),
                "actual": _money(actual),
                "variance": _money(variance),
            })

        return {
            "hotel": meta,
            "available": True,
            "fiscal_year": {
                "id": str(ax._g(fy, "id")),
                "name": ax._g(fy, "name"),
                "start_date": start_d,
                "end_date": end_d,
            },
            "fiscal_years": fys,
            "summary": {
                "budget_total": _money(bud_tot),
                "actual_total": _money(act_tot),
                "variance_total": _money(bud_tot - act_tot),
                "line_count": len(lines),
            },
            "lines": lines,
        }
    finally:
        conn.close()


def lost_found_report(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    status: str | None = None,
) -> dict:
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)
        sql = """SELECT lf.*, rm.room_number,
                        TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
                 FROM hospitalityclaw_lost_found lf
                 LEFT JOIN hospitalityclaw_room rm ON rm.id = lf.room_id
                 LEFT JOIN hospitalityclaw_guest g ON g.id = lf.guest_id
                 WHERE lf.tenant_id = ?
                   AND date(lf.found_at) >= date(?)
                   AND date(lf.found_at) <= date(?)"""
        params: list[Any] = [tenant_id, start.isoformat(), end.isoformat()]
        if status:
            sql += " AND lf.status = ?"
            params.append(status)
        sql += " ORDER BY lf.found_at DESC"
        try:
            rows = conn.execute(sql, params).fetchall()
        except Exception:
            rows = []
        items = []
        by_status: dict[str, int] = {}
        for r in rows:
            st = str(ax._g(r, "status") or "stored")
            by_status[st] = by_status.get(st, 0) + 1
            items.append({
                "id": str(ax._g(r, "id")),
                "status": st,
                "found_at": ax._g(r, "found_at"),
                "location": ax._g(r, "location"),
                "description": ax._g(r, "description"),
                "category": ax._g(r, "category"),
                "room_number": ax._g(r, "room_number"),
                "guest_name": ax._g(r, "guest_name"),
                "found_by": ax._g(r, "found_by"),
                "claimed_at": ax._g(r, "claimed_at"),
                "claimed_by": ax._g(r, "claimed_by"),
                "notes": ax._g(r, "notes"),
            })
        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "total": len(items),
                "stored": by_status.get("stored", 0),
                "claimed": by_status.get("claimed", 0),
                "disposed": by_status.get("disposed", 0),
            },
            "items": items,
        }
    finally:
        conn.close()


def create_lost_found_item(tenant_id: str, body: dict) -> dict:
    import uuid
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        desc = str(body.get("description") or "").strip()
        if not desc:
            raise ValueError("description is required")
        hotel_id = body.get("hotel_id") or ax._hotel_meta(conn, tenant_id).get("hotel_id")
        if not hotel_id:
            raise ValueError("hotel_id is required")
        lid = str(uuid.uuid4())
        found_at = str(body.get("found_at") or date.today().isoformat())[:10]
        conn.execute(
            """INSERT INTO hospitalityclaw_lost_found
               (id, tenant_id, hotel_id, status, found_at, location, description,
                category, room_id, reservation_id, guest_id, found_by, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                lid, tenant_id, hotel_id,
                str(body.get("status") or "stored"),
                found_at,
                body.get("location"),
                desc,
                body.get("category"),
                body.get("room_id"),
                body.get("reservation_id"),
                body.get("guest_id"),
                body.get("found_by"),
                body.get("notes"),
            ),
        )
        conn.commit()
        return {"status": "ok", "id": lid}
    finally:
        conn.close()


def update_lost_found_item(tenant_id: str, item_id: str, body: dict) -> dict:
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        row = conn.execute(
            "SELECT id FROM hospitalityclaw_lost_found WHERE id = ? AND tenant_id = ?",
            (item_id, tenant_id),
        ).fetchone()
        if not row:
            raise ValueError("Item not found")
        fields = {}
        for key in ("status", "location", "description", "category", "found_by",
                    "claimed_by", "notes", "room_id"):
            if key in body:
                fields[key] = body[key]
        if body.get("status") == "claimed" and "claimed_at" not in body:
            fields["claimed_at"] = date.today().isoformat()
        if "claimed_at" in body:
            fields["claimed_at"] = body["claimed_at"]
        if not fields:
            raise ValueError("No fields to update")
        sets = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(
            f"""UPDATE hospitalityclaw_lost_found
               SET {sets}, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND tenant_id = ?""",
            (*fields.values(), item_id, tenant_id),
        )
        conn.commit()
        return {"status": "ok", "id": item_id}
    finally:
        conn.close()


def room_moves_and_vip(
    tenant_id: str,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Room move log + VIP / special-request arrivals in the period."""
    start, end = _resolve_range(from_date, to_date)
    conn = ax._erp()
    try:
        try:
            from hospitalityclaw.init_db import init_db
            init_db(conn)
        except Exception:
            pass
        meta = ax._hotel_meta(conn, tenant_id)

        moves = []
        try:
            rows = conn.execute(
                """SELECT e.id, e.reservation_id, e.reason, e.created_at,
                          e.from_room_id, e.to_room_id,
                          fr.room_number AS from_room,
                          tr.room_number AS to_room,
                          r.check_in, r.check_out, r.status,
                          TRIM(COALESCE(g.first_name,'') || ' ' || COALESCE(g.last_name,'')) AS guest_name
                   FROM hospitalityclaw_reservation_room_event e
                   LEFT JOIN hospitalityclaw_room fr ON fr.id = e.from_room_id
                   LEFT JOIN hospitalityclaw_room tr ON tr.id = e.to_room_id
                   LEFT JOIN hospitalityclaw_reservation r ON r.id = e.reservation_id
                   LEFT JOIN hospitalityclaw_guest g ON g.id = r.guest_id
                   WHERE e.tenant_id = ?
                     AND date(e.created_at) >= date(?)
                     AND date(e.created_at) <= date(?)
                   ORDER BY e.created_at DESC
                   LIMIT 500""",
                (tenant_id, start.isoformat(), end.isoformat()),
            ).fetchall()
            for r in rows:
                moves.append({
                    "id": str(ax._g(r, "id")),
                    "reservation_id": ax._g(r, "reservation_id"),
                    "guest_name": ax._g(r, "guest_name"),
                    "from_room": ax._g(r, "from_room"),
                    "to_room": ax._g(r, "to_room"),
                    "reason": ax._g(r, "reason"),
                    "check_in": ax._g(r, "check_in"),
                    "check_out": ax._g(r, "check_out"),
                    "status": ax._g(r, "status"),
                    "created_at": ax._g(r, "created_at"),
                })
        except Exception:
            moves = []

        vip_rows = conn.execute(
            """SELECT r.id AS reservation_id, r.check_in, r.check_out, r.status,
                      r.notes AS reservation_notes,
                      g.id AS guest_id, g.first_name, g.last_name, g.vip,
                      g.preferences_json, g.tags, g.notes AS guest_notes,
                      g.loyalty_tier, g.is_repeat,
                      rm.room_number
               FROM hospitalityclaw_reservation r
               JOIN hospitalityclaw_guest g ON g.id = r.guest_id
               LEFT JOIN hospitalityclaw_room rm ON rm.id = r.room_id
               WHERE r.tenant_id = ?
                 AND r.status NOT IN ('cancelled')
                 AND date(r.check_in) >= date(?)
                 AND date(r.check_in) <= date(?)
                 AND (
                   COALESCE(g.vip, 0) = 1
                   OR COALESCE(g.is_repeat, 0) = 1
                   OR (g.preferences_json IS NOT NULL AND TRIM(g.preferences_json) NOT IN ('', '{}'))
                   OR (g.tags IS NOT NULL AND TRIM(g.tags) <> '')
                   OR (r.notes IS NOT NULL AND TRIM(r.notes) <> '')
                   OR (g.notes IS NOT NULL AND TRIM(g.notes) <> '')
                 )
               ORDER BY r.check_in, g.last_name
               LIMIT 500""",
            (tenant_id, start.isoformat(), end.isoformat()),
        ).fetchall()

        vip_list = []
        vip_count = 0
        for r in vip_rows:
            is_vip = bool(int(ax._g(r, "vip") or 0))
            if is_vip:
                vip_count += 1
            prefs = ax._g(r, "preferences_json") or ""
            vip_list.append({
                "reservation_id": str(ax._g(r, "reservation_id")),
                "guest_name": f"{ax._g(r, 'first_name') or ''} {ax._g(r, 'last_name') or ''}".strip(),
                "vip": is_vip,
                "is_repeat": bool(int(ax._g(r, "is_repeat") or 0)),
                "loyalty_tier": ax._g(r, "loyalty_tier"),
                "tags": ax._g(r, "tags"),
                "preferences": prefs,
                "guest_notes": ax._g(r, "guest_notes"),
                "reservation_notes": ax._g(r, "reservation_notes"),
                "room_number": ax._g(r, "room_number"),
                "check_in": ax._g(r, "check_in"),
                "check_out": ax._g(r, "check_out"),
                "status": ax._g(r, "status"),
            })

        return {
            "hotel": meta,
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "summary": {
                "room_moves": len(moves),
                "vip_special_count": len(vip_list),
                "vip_count": vip_count,
            },
            "room_moves": moves,
            "vip_special_requests": vip_list,
        }
    finally:
        conn.close()
