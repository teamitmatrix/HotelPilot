"""HospitalityClaw schema — hotel PMS tables, all row-scoped by tenant_id.

tenant_id == company.id (the hotel's ERP company UUID). Money is TEXT.
"""

from __future__ import annotations


def _is_postgres(conn) -> bool:
    """True when ``conn`` is a Postgres facade / psycopg2 connection.

    Prefer the concrete connection module over the process-wide dialect: unit
    tests use in-memory SQLite even when the workspace ``.env`` points at
    Postgres, and treating those connections as Postgres rolls back DDL.
    """
    raw = getattr(conn, "_conn", conn)
    mod = type(raw).__module__
    if "psycopg" in mod:
        return True
    if "sqlite3" in mod or type(raw).__name__ == "Connection" and hasattr(raw, "executescript"):
        # Plain sqlite3.Connection (and thin test wrappers) are never Postgres.
        try:
            raw.execute("PRAGMA foreign_keys")
            return False
        except Exception:
            pass
    try:
        from db_access import get_dialect

        return get_dialect() == "postgresql"
    except Exception:
        return False


def _table_columns(conn, table: str) -> set[str]:
    """Column names for ``table`` on SQLite or PostgreSQL."""
    if _is_postgres(conn):
        try:
            rows = conn.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = ?
                """,
                (table,),
            ).fetchall()
            return {r[0] for r in rows}
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            return set()
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        if rows:
            return {r[1] for r in rows}
    except Exception:
        pass
    return set()


HOSPITALITY_DDL = """
CREATE TABLE IF NOT EXISTS hospitalityclaw_hotel (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    name            TEXT NOT NULL,
    timezone        TEXT NOT NULL DEFAULT 'UTC',
    currency        TEXT NOT NULL DEFAULT 'USD',
    country         TEXT NOT NULL DEFAULT 'United States',
    star_rating     INTEGER,
    address         TEXT,
    phone           TEXT,
    email           TEXT,
    settings_json   TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_hotel_tenant ON hospitalityclaw_hotel(tenant_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_room_type (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    hotel_id        TEXT NOT NULL REFERENCES hospitalityclaw_hotel(id) ON DELETE RESTRICT,
    name            TEXT NOT NULL,
    code            TEXT NOT NULL,
    base_rate       TEXT NOT NULL DEFAULT '0',
    max_occupancy   INTEGER NOT NULL DEFAULT 2,
    description     TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id, hotel_id, code)
);
CREATE INDEX IF NOT EXISTS idx_hclaw_room_type_tenant ON hospitalityclaw_room_type(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_room_type_hotel ON hospitalityclaw_room_type(hotel_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_room (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    hotel_id        TEXT NOT NULL REFERENCES hospitalityclaw_hotel(id) ON DELETE RESTRICT,
    room_type_id    TEXT NOT NULL REFERENCES hospitalityclaw_room_type(id) ON DELETE RESTRICT,
    room_number     TEXT NOT NULL,
    floor           TEXT,
    status          TEXT NOT NULL DEFAULT 'vacant'
                    CHECK(status IN ('vacant','occupied','dirty','out_of_order')),
    -- Earliest check-in date after dirty cleaning (ISO YYYY-MM-DD).
    -- Unused for maintenance: out_of_order rooms stay off inventory until clean.
    available_from  TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id, hotel_id, room_number)
);
CREATE INDEX IF NOT EXISTS idx_hclaw_room_tenant ON hospitalityclaw_room(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_room_hotel ON hospitalityclaw_room(hotel_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_room_status ON hospitalityclaw_room(tenant_id, status);

CREATE TABLE IF NOT EXISTS hospitalityclaw_guest (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    nationality     TEXT,
    id_number       TEXT,
    notes           TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_guest_tenant ON hospitalityclaw_guest(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_guest_email ON hospitalityclaw_guest(tenant_id, email);

CREATE TABLE IF NOT EXISTS hospitalityclaw_reservation (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    hotel_id        TEXT NOT NULL REFERENCES hospitalityclaw_hotel(id) ON DELETE RESTRICT,
    guest_id        TEXT NOT NULL REFERENCES hospitalityclaw_guest(id) ON DELETE RESTRICT,
    room_id         TEXT REFERENCES hospitalityclaw_room(id) ON DELETE RESTRICT,
    room_type_id    TEXT NOT NULL REFERENCES hospitalityclaw_room_type(id) ON DELETE RESTRICT,
    check_in        TEXT NOT NULL,
    check_out       TEXT NOT NULL,
    adults          INTEGER NOT NULL DEFAULT 1,
    children        INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'reserved'
                    CHECK(status IN ('reserved','pre_checked_in','checked_in','checked_out','cancelled','no_show')),
    rate            TEXT NOT NULL DEFAULT '0',
    notes           TEXT,
    booking_token   TEXT UNIQUE,
    pre_check_in_at TEXT,
    registration_signed_at TEXT,
    checkout_requested_at TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_res_tenant ON hospitalityclaw_reservation(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_res_dates ON hospitalityclaw_reservation(tenant_id, check_in, check_out);
CREATE INDEX IF NOT EXISTS idx_hclaw_res_status ON hospitalityclaw_reservation(tenant_id, status);
-- idx_hclaw_res_token is created in _migrate_reservation_guest_portal after
-- booking_token exists on upgraded databases (CREATE TABLE IF NOT EXISTS is a no-op).

CREATE TABLE IF NOT EXISTS hospitalityclaw_guest_document (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    guest_id        TEXT NOT NULL REFERENCES hospitalityclaw_guest(id) ON DELETE CASCADE,
    reservation_id  TEXT REFERENCES hospitalityclaw_reservation(id) ON DELETE CASCADE,
    doc_type        TEXT NOT NULL DEFAULT 'id_photo'
                    CHECK(doc_type IN ('id_photo','passport','registration_signature','other')),
    file_name       TEXT,
    mime_type       TEXT,
    storage_path    TEXT NOT NULL,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_guest_doc_tenant ON hospitalityclaw_guest_document(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_guest_doc_res ON hospitalityclaw_guest_document(reservation_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_folio (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    reservation_id  TEXT NOT NULL REFERENCES hospitalityclaw_reservation(id) ON DELETE RESTRICT,
    guest_id        TEXT NOT NULL REFERENCES hospitalityclaw_guest(id) ON DELETE RESTRICT,
    status          TEXT NOT NULL DEFAULT 'open'
                    CHECK(status IN ('open','closed','cancelled')),
    balance         TEXT NOT NULL DEFAULT '0',
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id, reservation_id)
);
CREATE INDEX IF NOT EXISTS idx_hclaw_folio_tenant ON hospitalityclaw_folio(tenant_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_folio_charge (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    folio_id        TEXT NOT NULL REFERENCES hospitalityclaw_folio(id) ON DELETE RESTRICT,
    description     TEXT NOT NULL,
    amount          TEXT NOT NULL DEFAULT '0',
    charge_type     TEXT NOT NULL DEFAULT 'room'
                    CHECK(charge_type IN ('room','tax','fnb','other','payment')),
    posting_date    TEXT NOT NULL,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_charge_tenant ON hospitalityclaw_folio_charge(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_charge_folio ON hospitalityclaw_folio_charge(folio_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_ledger_entry (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    folio_id        TEXT NOT NULL REFERENCES hospitalityclaw_folio(id) ON DELETE RESTRICT,
    debit           TEXT NOT NULL DEFAULT '0',
    credit          TEXT NOT NULL DEFAULT '0',
    account_code    TEXT,
    description     TEXT NOT NULL,
    posting_date    TEXT NOT NULL,
    source_charge_id TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_ledger_tenant ON hospitalityclaw_ledger_entry(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_ledger_folio ON hospitalityclaw_ledger_entry(folio_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_transaction (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    folio_id        TEXT NOT NULL REFERENCES hospitalityclaw_folio(id) ON DELETE RESTRICT,
    amount          TEXT NOT NULL DEFAULT '0',
    payment_method  TEXT NOT NULL DEFAULT 'cash'
                    CHECK(payment_method IN ('cash','card','bank','other')),
    status          TEXT NOT NULL DEFAULT 'posted'
                    CHECK(status IN ('draft','posted','void')),
    posted_at       TEXT,
    reference       TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_hclaw_txn_tenant ON hospitalityclaw_transaction(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_txn_folio ON hospitalityclaw_transaction(folio_id);

CREATE TABLE IF NOT EXISTS hospitalityclaw_rate_plan (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    hotel_id        TEXT NOT NULL REFERENCES hospitalityclaw_hotel(id) ON DELETE RESTRICT,
    room_type_id    TEXT REFERENCES hospitalityclaw_room_type(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    code            TEXT NOT NULL,
    start_date      TEXT NOT NULL,
    end_date        TEXT NOT NULL,
    nightly_rate    TEXT NOT NULL DEFAULT '0',
    priority        INTEGER NOT NULL DEFAULT 0,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
    notes           TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id, hotel_id, code)
);
CREATE INDEX IF NOT EXISTS idx_hclaw_rate_plan_tenant ON hospitalityclaw_rate_plan(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_rate_plan_dates
    ON hospitalityclaw_rate_plan(tenant_id, hotel_id, start_date, end_date);

CREATE TABLE IF NOT EXISTS hospitalityclaw_tax_rule (
    id                  TEXT PRIMARY KEY,
    tenant_id           TEXT NOT NULL REFERENCES company(id) ON DELETE RESTRICT,
    hotel_id            TEXT NOT NULL REFERENCES hospitalityclaw_hotel(id) ON DELETE RESTRICT,
    name                TEXT NOT NULL,
    rate_percent        TEXT NOT NULL DEFAULT '0',
    applies_to          TEXT NOT NULL DEFAULT 'room'
                        CHECK(applies_to IN ('room','fnb','all')),
    erp_tax_template_id TEXT,
    is_default          INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
    is_active           INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
    created_at          TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at          TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id, hotel_id, name)
);
CREATE INDEX IF NOT EXISTS idx_hclaw_tax_rule_tenant ON hospitalityclaw_tax_rule(tenant_id);
CREATE INDEX IF NOT EXISTS idx_hclaw_tax_rule_hotel ON hospitalityclaw_tax_rule(hotel_id);
"""


def _recover_tx(conn) -> None:
    """Clear an aborted Postgres transaction so later DDL/DML can proceed."""
    if not _is_postgres(conn):
        return
    try:
        conn.rollback()
    except Exception:
        pass


def _safe_exec(conn, stmt: str) -> None:
    """Execute one DDL/DML statement; roll back aborted Postgres txs on error."""
    for attempt in range(2):
        try:
            conn.execute(stmt)
            return
        except Exception as exc:
            _recover_tx(conn)
            msg = str(exc).lower()
            aborted = (
                "current transaction is aborted" in msg
                or "infailedsqltransaction" in msg.replace(" ", "")
            )
            if aborted and attempt == 0:
                # Prior statement left the tx aborted; clear and retry once.
                continue
            if (
                aborted
                or "no such column" in msg
                or "duplicate column" in msg
                or "already exists" in msg
                or "duplicate key" in msg
            ):
                return
            raise


def _exec_script(conn, script: str) -> None:
    """Run a multi-statement DDL script on SQLite or PostgreSQL."""
    executescript = getattr(conn, "executescript", None)
    if callable(executescript) and not _is_postgres(conn):
        executescript(script)
        return
    # Clear any prior aborted Postgres transaction (e.g. failed PRAGMA probe).
    _recover_tx(conn)
    for stmt in _split_sql_statements(script):
        _safe_exec(conn, stmt)


def init_db(conn) -> None:
    """Create hospitality tables. Idempotent. Shared ERP database."""
    # On PostgreSQL the full schema is created by init_postgres.py. Re-running
    # the SQLite-shaped HOSPITALITY_DDL is unnecessary and can abort the
    # transaction; only apply additive migrations.
    if not (_is_postgres(conn) and _table_columns(conn, "hospitalityclaw_hotel")):
        for stmt in _split_sql_statements(HOSPITALITY_DDL):
            try:
                conn.execute(stmt)
            except Exception as exc:
                if _is_postgres(conn):
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                msg = str(exc).lower()
                # Older reservation tables lack booking_token until migration below.
                if "no such column" in msg or "duplicate column" in msg:
                    continue
                if "already exists" in msg:
                    continue
                raise
    cols = _table_columns(conn, "hospitalityclaw_hotel")
    if cols and "settings_json" not in cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_hotel ADD COLUMN settings_json TEXT")
    room_cols = _table_columns(conn, "hospitalityclaw_room")
    if room_cols and "available_from" not in room_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_room ADD COLUMN available_from TEXT")
    if room_cols and "hk_assignee_id" not in room_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_room ADD COLUMN hk_assignee_id TEXT")
    if room_cols and "hk_assigned_at" not in room_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_room ADD COLUMN hk_assigned_at TEXT")
    _migrate_folio_status_cancelled(conn)
    _backfill_cancelled_folios(conn)
    _migrate_reservation_guest_portal(conn)
    _migrate_night_audit_tables(conn)
    _migrate_ledger_source(conn)
    _migrate_hk_and_upsell_tables(conn)
    _migrate_work_order_tables(conn)
    _migrate_p2_tables(conn)
    _migrate_p2b_tables(conn)
    _migrate_p2c_tables(conn)
    _migrate_p2d_tables(conn)
    _migrate_p3_tables(conn)
    _migrate_p3b_tables(conn)
    conn.commit()


def _split_sql_statements(script: str) -> list[str]:
    """Split a SQL script into executable statements (semicolon-delimited)."""
    parts: list[str] = []
    buf: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buf.append(line)
        if ";" in line:
            chunk = "\n".join(buf).strip()
            buf = []
            for piece in chunk.split(";"):
                piece = piece.strip()
                if piece:
                    parts.append(piece)
    tail = "\n".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


NIGHT_AUDIT_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_night_audit_run (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            business_date   TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'completed'
                            CHECK(status IN ('running','completed','completed_with_exceptions','failed')),
            triggered_by    TEXT,
            summary_json    TEXT,
            started_at      TEXT,
            completed_at    TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_night_audit_tenant
            ON hospitalityclaw_night_audit_run(tenant_id, business_date);
        CREATE INDEX IF NOT EXISTS idx_hclaw_night_audit_hotel
            ON hospitalityclaw_night_audit_run(hotel_id, business_date);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_cash_drawer_day (
            id                  TEXT PRIMARY KEY,
            tenant_id           TEXT NOT NULL,
            hotel_id            TEXT NOT NULL,
            business_date       TEXT NOT NULL,
            opening_balance     TEXT NOT NULL DEFAULT '0',
            cash_received       TEXT NOT NULL DEFAULT '0',
            card_received       TEXT NOT NULL DEFAULT '0',
            bank_received       TEXT NOT NULL DEFAULT '0',
            other_received      TEXT NOT NULL DEFAULT '0',
            expected_cash       TEXT NOT NULL DEFAULT '0',
            closing_balance     TEXT NOT NULL DEFAULT '0',
            variance            TEXT NOT NULL DEFAULT '0',
            status              TEXT NOT NULL DEFAULT 'open'
                                CHECK(status IN ('open','closed')),
            closed_at           TEXT,
            closed_by           TEXT,
            night_audit_run_id  TEXT,
            notes               TEXT,
            created_at          TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at          TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, business_date)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_cash_drawer_tenant
            ON hospitalityclaw_cash_drawer_day(tenant_id, business_date);
"""


def _migrate_night_audit_tables(conn) -> None:
    """Night audit run log + cash drawer day close (shared ERP/hospitality DB)."""
    _exec_script(conn, NIGHT_AUDIT_DDL)
    _migrate_night_audit_run_status_check(conn)


def _migrate_night_audit_run_status_check(conn) -> None:
    """Allow completed_with_exceptions on night audit runs (existing DBs)."""
    if not _table_columns(conn, "hospitalityclaw_night_audit_run"):
        return
    if _is_postgres(conn):
        # Drop any prior status CHECK, then re-add with the expanded set.
        try:
            rows = conn.execute(
                """SELECT con.conname
                   FROM pg_constraint con
                   JOIN pg_class rel ON rel.oid = con.conrelid
                   JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
                   WHERE rel.relname = 'hospitalityclaw_night_audit_run'
                     AND con.contype = 'c'
                     AND pg_get_constraintdef(con.oid) ILIKE '%status%'"""
            ).fetchall()
            for row in rows:
                name = row[0] if isinstance(row, tuple) else row["conname"]
                if name:
                    _safe_exec(
                        conn,
                        f'ALTER TABLE hospitalityclaw_night_audit_run DROP CONSTRAINT IF EXISTS "{name}"',
                    )
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            _safe_exec(
                conn,
                "ALTER TABLE hospitalityclaw_night_audit_run "
                "DROP CONSTRAINT IF EXISTS hospitalityclaw_night_audit_run_status_check",
            )
        _safe_exec(
            conn,
            """ALTER TABLE hospitalityclaw_night_audit_run
               ADD CONSTRAINT hospitalityclaw_night_audit_run_status_check
               CHECK (status IN ('running','completed','completed_with_exceptions','failed'))""",
        )
        return

    # SQLite: rebuild when the table DDL still omits completed_with_exceptions.
    try:
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='hospitalityclaw_night_audit_run'"
        ).fetchone()
        ddl = (row[0] if isinstance(row, tuple) else (row["sql"] if row else None)) or ""
        if "completed_with_exceptions" in ddl.replace(" ", ""):
            return
        if "CHECK" not in ddl.upper() or "status" not in ddl.lower():
            return
        _exec_script(
            conn,
            """
            CREATE TABLE IF NOT EXISTS hospitalityclaw_night_audit_run__mig (
                id              TEXT PRIMARY KEY,
                tenant_id       TEXT NOT NULL,
                hotel_id        TEXT NOT NULL,
                business_date   TEXT NOT NULL,
                status          TEXT NOT NULL DEFAULT 'completed'
                                CHECK(status IN ('running','completed','completed_with_exceptions','failed')),
                triggered_by    TEXT,
                summary_json    TEXT,
                started_at      TEXT,
                completed_at    TEXT,
                created_at      TEXT DEFAULT CURRENT_TIMESTAMP
            );
            INSERT OR IGNORE INTO hospitalityclaw_night_audit_run__mig
                (id, tenant_id, hotel_id, business_date, status, triggered_by,
                 summary_json, started_at, completed_at, created_at)
            SELECT id, tenant_id, hotel_id, business_date, status, triggered_by,
                   summary_json, started_at, completed_at, created_at
            FROM hospitalityclaw_night_audit_run;
            DROP TABLE hospitalityclaw_night_audit_run;
            ALTER TABLE hospitalityclaw_night_audit_run__mig RENAME TO hospitalityclaw_night_audit_run;
            CREATE INDEX IF NOT EXISTS idx_hclaw_night_audit_tenant
                ON hospitalityclaw_night_audit_run(tenant_id, business_date);
            CREATE INDEX IF NOT EXISTS idx_hclaw_night_audit_hotel
                ON hospitalityclaw_night_audit_run(hotel_id, business_date);
            """,
        )
    except Exception:
        pass


HK_UPSELL_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_room_status_event (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT,
            room_id         TEXT NOT NULL,
            from_status     TEXT,
            to_status       TEXT NOT NULL,
            actor_user_id   TEXT,
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_room_status_evt
            ON hospitalityclaw_room_status_event(tenant_id, room_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_hclaw_room_status_evt_day
            ON hospitalityclaw_room_status_event(tenant_id, created_at);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_upsell_offer (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            kind            TEXT NOT NULL
                            CHECK(kind IN ('room_upgrade','late_checkout')),
            title           TEXT NOT NULL,
            description     TEXT,
            amount          TEXT NOT NULL DEFAULT '0',
            currency        TEXT,
            enabled         INTEGER NOT NULL DEFAULT 1,
            sort_order      INTEGER NOT NULL DEFAULT 0,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_upsell_offer_hotel
            ON hospitalityclaw_upsell_offer(tenant_id, hotel_id);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_upsell_acceptance (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            reservation_id  TEXT NOT NULL,
            offer_id        TEXT NOT NULL,
            kind            TEXT NOT NULL,
            amount          TEXT NOT NULL DEFAULT '0',
            status          TEXT NOT NULL DEFAULT 'accepted'
                            CHECK(status IN ('accepted','declined','cancelled')),
            folio_charge_id TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_upsell_acc_res
            ON hospitalityclaw_upsell_acceptance(tenant_id, reservation_id);
"""


def _migrate_hk_and_upsell_tables(conn) -> None:
    """HK status events + guest upsell offers/acceptances."""
    _exec_script(conn, HK_UPSELL_DDL)


WORK_ORDER_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_work_order (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            room_id         TEXT,
            title           TEXT NOT NULL,
            description     TEXT,
            category        TEXT NOT NULL DEFAULT 'maintenance'
                            CHECK(category IN ('maintenance','ooo','housekeeping','other')),
            priority        TEXT NOT NULL DEFAULT 'normal'
                            CHECK(priority IN ('low','normal','high','urgent')),
            status          TEXT NOT NULL DEFAULT 'open'
                            CHECK(status IN ('open','in_progress','completed','cancelled')),
            assignee_id     TEXT,
            set_room_ooo    INTEGER NOT NULL DEFAULT 0,
            due_date        TEXT,
            completed_at    TEXT,
            created_by      TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_wo_tenant
            ON hospitalityclaw_work_order(tenant_id, status);
        CREATE INDEX IF NOT EXISTS idx_hclaw_wo_room
            ON hospitalityclaw_work_order(tenant_id, room_id);
"""


def _migrate_work_order_tables(conn) -> None:
    """Light maintenance / OOO work orders."""
    _exec_script(conn, WORK_ORDER_DDL)


P2_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_promotion (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            code            TEXT NOT NULL,
            name            TEXT NOT NULL,
            description     TEXT,
            discount_type   TEXT NOT NULL DEFAULT 'percent'
                            CHECK(discount_type IN ('percent','fixed')),
            discount_value  TEXT NOT NULL DEFAULT '0',
            start_date      TEXT,
            end_date        TEXT,
            min_nights      INTEGER NOT NULL DEFAULT 1,
            max_uses        INTEGER,
            used_count      INTEGER NOT NULL DEFAULT 0,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            package_id      TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, code)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_promo_tenant
            ON hospitalityclaw_promotion(tenant_id, hotel_id, is_active);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_package (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            code            TEXT NOT NULL,
            name            TEXT NOT NULL,
            description     TEXT,
            inclusions_json TEXT,
            rate_plan_id    TEXT,
            nightly_addon   TEXT NOT NULL DEFAULT '0',
            start_date      TEXT,
            end_date        TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, code)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_pkg_tenant
            ON hospitalityclaw_package(tenant_id, hotel_id, is_active);
"""


def _migrate_p2_tables(conn) -> None:
    """Booking CRM fields, derived rates, promotions, and packages."""
    _exec_script(conn, P2_DDL)

    plan_cols = _table_columns(conn, "hospitalityclaw_rate_plan")
    if plan_cols:
        for col, ddl in (
            ("parent_rate_plan_id",
             "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN parent_rate_plan_id TEXT"),
            ("derive_mode",
             "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN derive_mode TEXT"),
            ("derive_offset",
             "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN derive_offset TEXT"),
        ):
            if col not in plan_cols:
                _safe_exec(conn, ddl)

    res_cols = _table_columns(conn, "hospitalityclaw_reservation")
    if res_cols:
        for col, ddl in (
            ("company_name",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN company_name TEXT"),
            ("travel_agent",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN travel_agent TEXT"),
            ("market_segment",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN market_segment TEXT"),
            ("promo_code",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN promo_code TEXT"),
            ("booking_source",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN booking_source TEXT"),
            ("package_id",
             "ALTER TABLE hospitalityclaw_reservation ADD COLUMN package_id TEXT"),
        ):
            if col not in res_cols:
                _safe_exec(conn, ddl)

    guest_cols = _table_columns(conn, "hospitalityclaw_guest")
    if guest_cols and "company_name" not in guest_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_guest ADD COLUMN company_name TEXT")
    if guest_cols and "market_segment" not in guest_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_guest ADD COLUMN market_segment TEXT")


P2B_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_group_block (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            company_name    TEXT,
            travel_agent    TEXT,
            check_in        TEXT NOT NULL,
            check_out       TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'tentative'
                            CHECK(status IN ('tentative','definite','cancelled','checked_out')),
            release_date    TEXT,
            cutoff_date     TEXT,
            notes           TEXT,
            master_folio_id TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_group_block_tenant
            ON hospitalityclaw_group_block(tenant_id, hotel_id, status);
        CREATE INDEX IF NOT EXISTS idx_hclaw_group_block_dates
            ON hospitalityclaw_group_block(tenant_id, check_in, check_out);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_group_allotment (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            group_block_id  TEXT NOT NULL,
            room_type_id    TEXT NOT NULL,
            allotment       INTEGER NOT NULL DEFAULT 0,
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(group_block_id, room_type_id)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_group_allot
            ON hospitalityclaw_group_allotment(tenant_id, group_block_id);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_group_rooming (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            group_block_id  TEXT NOT NULL,
            guest_name      TEXT NOT NULL,
            room_type_id    TEXT,
            room_id         TEXT,
            reservation_id  TEXT,
            share_with      TEXT,
            status          TEXT NOT NULL DEFAULT 'expected'
                            CHECK(status IN ('expected','assigned','checked_in','cancelled','no_show')),
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_group_rooming
            ON hospitalityclaw_group_rooming(tenant_id, group_block_id);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_account (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            account_type    TEXT NOT NULL DEFAULT 'company'
                            CHECK(account_type IN ('company','travel_agent','other')),
            email           TEXT,
            phone           TEXT,
            billing_address TEXT,
            notes           TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_account_tenant
            ON hospitalityclaw_account(tenant_id, hotel_id, account_type);
"""


def _migrate_p2b_tables(conn) -> None:
    """Group blocks, master folio fields, guest CRM preferences, accounts."""
    _exec_script(conn, P2B_DDL)

    guest_cols = _table_columns(conn, "hospitalityclaw_guest") or []
    for col, ddl in (
        ("travel_agent",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN travel_agent TEXT"),
        ("preferences_json",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN preferences_json TEXT"),
        ("tags",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN tags TEXT"),
        ("vip",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN vip INTEGER DEFAULT 0"),
    ):
        if col not in guest_cols:
            _safe_exec(conn, ddl)

    res_cols = _table_columns(conn, "hospitalityclaw_reservation") or []
    if "group_block_id" not in res_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_reservation ADD COLUMN group_block_id TEXT")
    if "account_id" not in res_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_reservation ADD COLUMN account_id TEXT")

    folio_cols = _table_columns(conn, "hospitalityclaw_folio") or []
    for col, ddl in (
        ("folio_kind",
         "ALTER TABLE hospitalityclaw_folio ADD COLUMN folio_kind TEXT DEFAULT 'guest'"),
        ("parent_folio_id",
         "ALTER TABLE hospitalityclaw_folio ADD COLUMN parent_folio_id TEXT"),
        ("company_name",
         "ALTER TABLE hospitalityclaw_folio ADD COLUMN company_name TEXT"),
        ("account_id",
         "ALTER TABLE hospitalityclaw_folio ADD COLUMN account_id TEXT"),
    ):
        if col not in folio_cols:
            _safe_exec(conn, ddl)

    # Allow master/city folios without a reservation (nullable reservation_id).
    if folio_cols and _is_postgres(conn):
        try:
            row = conn.execute(
                """SELECT is_nullable FROM information_schema.columns
                   WHERE table_schema = current_schema()
                     AND table_name = 'hospitalityclaw_folio'
                     AND column_name = 'reservation_id'"""
            ).fetchone()
            nullable = str((row[0] if row is not None else "") or "").upper() == "YES"
            if not nullable:
                conn.execute(
                    "ALTER TABLE hospitalityclaw_folio ALTER COLUMN reservation_id DROP NOT NULL"
                )
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
    elif folio_cols and "reservation_id" in folio_cols:
        # SQLite: rebuild once if NOT NULL still present and no master columns rebuilt yet
        try:
            row = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='hospitalityclaw_folio'"
            ).fetchone()
            ddl = (row[0] if isinstance(row, tuple) else row["sql"]) if row else ""
            if ddl and "reservation_id  TEXT NOT NULL" in ddl.replace("\n", " ").replace("  ", " "):
                # Heuristic: rebuild with nullable reservation_id + new columns
                _exec_script(
                    conn,
                    """
                    CREATE TABLE IF NOT EXISTS hospitalityclaw_folio__p2b (
                        id              TEXT PRIMARY KEY,
                        tenant_id       TEXT NOT NULL,
                        reservation_id  TEXT,
                        guest_id        TEXT,
                        status          TEXT NOT NULL DEFAULT 'open'
                                        CHECK(status IN ('open','closed','cancelled')),
                        balance         TEXT NOT NULL DEFAULT '0',
                        folio_kind      TEXT DEFAULT 'guest',
                        parent_folio_id  TEXT,
                        company_name    TEXT,
                        account_id      TEXT,
                        created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
                        updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
                    );
                    INSERT OR IGNORE INTO hospitalityclaw_folio__p2b
                        (id, tenant_id, reservation_id, guest_id, status, balance,
                         folio_kind, parent_folio_id, company_name, account_id, created_at, updated_at)
                    SELECT id, tenant_id, reservation_id, guest_id, status, balance,
                           COALESCE(folio_kind, 'guest'), parent_folio_id, company_name, account_id,
                           created_at, updated_at
                    FROM hospitalityclaw_folio;
                    DROP TABLE hospitalityclaw_folio;
                    ALTER TABLE hospitalityclaw_folio__p2b RENAME TO hospitalityclaw_folio;
                    CREATE INDEX IF NOT EXISTS idx_hclaw_folio_tenant ON hospitalityclaw_folio(tenant_id);
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_hclaw_folio_res_unique
                        ON hospitalityclaw_folio(tenant_id, reservation_id)
                        WHERE reservation_id IS NOT NULL;
                    """,
                )
        except Exception:
            pass


def _migrate_reservation_guest_portal(conn) -> None:
    """Add booking_token / pre_checked_in / portal columns + guest documents."""
    # Ensure guest_document table exists even on older DBs that already had DDL run.
    _exec_script(
        conn,
        """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_guest_document (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            guest_id        TEXT NOT NULL,
            reservation_id  TEXT,
            doc_type        TEXT NOT NULL DEFAULT 'id_photo'
                            CHECK(doc_type IN ('id_photo','passport','registration_signature','other')),
            file_name       TEXT,
            mime_type       TEXT,
            storage_path    TEXT NOT NULL,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_guest_doc_tenant ON hospitalityclaw_guest_document(tenant_id);
        CREATE INDEX IF NOT EXISTS idx_hclaw_guest_doc_res ON hospitalityclaw_guest_document(reservation_id);
        """,
    )

    res_cols = _table_columns(conn, "hospitalityclaw_reservation")
    if not res_cols:
        return

    for col, ddl in (
        ("booking_token", "ALTER TABLE hospitalityclaw_reservation ADD COLUMN booking_token TEXT"),
        ("pre_check_in_at", "ALTER TABLE hospitalityclaw_reservation ADD COLUMN pre_check_in_at TEXT"),
        ("registration_signed_at", "ALTER TABLE hospitalityclaw_reservation ADD COLUMN registration_signed_at TEXT"),
        ("checkout_requested_at", "ALTER TABLE hospitalityclaw_reservation ADD COLUMN checkout_requested_at TEXT"),
    ):
        if col not in res_cols:
            conn.execute(ddl)

    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_hclaw_res_token ON hospitalityclaw_reservation(booking_token)"
    )

    # Rebuild reservation table if CHECK constraint lacks pre_checked_in (SQLite only).
    if _is_postgres(conn):
        return
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'hospitalityclaw_reservation'"
    ).fetchone()
    if not row:
        return
    ddl = row[0] if not hasattr(row, "keys") else row["sql"]
    if not ddl or "pre_checked_in" in ddl:
        return

    conn.execute("DROP TABLE IF EXISTS hospitalityclaw_reservation__mig")
    # Collect current columns for copy
    cols = list(_table_columns(conn, "hospitalityclaw_reservation"))
    col_list = ", ".join(cols)
    _exec_script(
        conn,
        f"""
        CREATE TABLE hospitalityclaw_reservation__mig (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            guest_id        TEXT NOT NULL,
            room_id         TEXT,
            room_type_id    TEXT NOT NULL,
            check_in        TEXT NOT NULL,
            check_out       TEXT NOT NULL,
            adults          INTEGER NOT NULL DEFAULT 1,
            children        INTEGER NOT NULL DEFAULT 0,
            status          TEXT NOT NULL DEFAULT 'reserved'
                            CHECK(status IN ('reserved','pre_checked_in','checked_in','checked_out','cancelled','no_show')),
            rate            TEXT NOT NULL DEFAULT '0',
            notes           TEXT,
            booking_token   TEXT,
            pre_check_in_at TEXT,
            registration_signed_at TEXT,
            checkout_requested_at TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO hospitalityclaw_reservation__mig ({col_list})
        SELECT {col_list} FROM hospitalityclaw_reservation;
        DROP TABLE hospitalityclaw_reservation;
        ALTER TABLE hospitalityclaw_reservation__mig RENAME TO hospitalityclaw_reservation;
        CREATE INDEX IF NOT EXISTS idx_hclaw_res_tenant ON hospitalityclaw_reservation(tenant_id);
        CREATE INDEX IF NOT EXISTS idx_hclaw_res_dates ON hospitalityclaw_reservation(tenant_id, check_in, check_out);
        CREATE INDEX IF NOT EXISTS idx_hclaw_res_status ON hospitalityclaw_reservation(tenant_id, status);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_hclaw_res_token ON hospitalityclaw_reservation(booking_token);
        """
    )

    # Backfill tokens for existing reservations
    import secrets
    import uuid as _uuid

    missing = conn.execute(
        "SELECT id FROM hospitalityclaw_reservation WHERE booking_token IS NULL OR booking_token = ''"
    ).fetchall()
    for m in missing:
        rid = m[0] if isinstance(m, tuple) else m["id"]
        token = secrets.token_urlsafe(24)
        try:
            conn.execute(
                "UPDATE hospitalityclaw_reservation SET booking_token = ? WHERE id = ?",
                (token, rid),
            )
        except Exception:
            conn.execute(
                "UPDATE hospitalityclaw_reservation SET booking_token = ? WHERE id = ?",
                (secrets.token_urlsafe(24) + _uuid.uuid4().hex[:8], rid),
            )

def _migrate_ledger_source(conn) -> None:
    """Mark guest-ledger rows with the selling channel (Booking.com, Airbnb, …)."""
    try:
        cols = _table_columns(conn, "hospitalityclaw_ledger_entry")
    except Exception:
        return
    if cols and "source" not in cols:
        conn.execute("ALTER TABLE hospitalityclaw_ledger_entry ADD COLUMN source TEXT")


def _migrate_folio_status_cancelled(conn) -> None:
    """Allow folio status = cancelled (SQLite CHECK is baked into CREATE TABLE)."""
    if _is_postgres(conn):
        return
    conn.execute("DROP TABLE IF EXISTS hospitalityclaw_folio__mig")
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'hospitalityclaw_folio'"
    ).fetchone()
    if not row:
        return
    ddl = row[0] if not hasattr(row, "keys") else row["sql"]
    if not ddl or "cancelled" in ddl:
        return
    _exec_script(
        conn,
        """
        CREATE TABLE hospitalityclaw_folio__mig (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            reservation_id  TEXT NOT NULL,
            guest_id        TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'open'
                            CHECK(status IN ('open','closed','cancelled')),
            balance         TEXT NOT NULL DEFAULT '0',
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, reservation_id)
        );
        INSERT INTO hospitalityclaw_folio__mig
            (id, tenant_id, reservation_id, guest_id, status, balance, created_at, updated_at)
        SELECT id, tenant_id, reservation_id, guest_id, status, balance, created_at, updated_at
        FROM hospitalityclaw_folio;
        DROP TABLE hospitalityclaw_folio;
        ALTER TABLE hospitalityclaw_folio__mig RENAME TO hospitalityclaw_folio;
        CREATE INDEX IF NOT EXISTS idx_hclaw_folio_tenant ON hospitalityclaw_folio(tenant_id);
        """
    )


def _backfill_cancelled_folios(conn) -> None:
    """Mark folios cancelled when their reservation is already cancelled."""
    conn.execute(
        """UPDATE hospitalityclaw_folio
           SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
           WHERE status != 'cancelled'
             AND reservation_id IN (
               SELECT id FROM hospitalityclaw_reservation WHERE status = 'cancelled'
             )"""
    )


P2C_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_message_thread (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            guest_id        TEXT,
            reservation_id  TEXT,
            channel         TEXT NOT NULL DEFAULT 'email'
                            CHECK(channel IN ('email','whatsapp','sms','phone','other')),
            external_address TEXT,
            subject         TEXT,
            status          TEXT NOT NULL DEFAULT 'open'
                            CHECK(status IN ('open','pending','closed')),
            last_message_at TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_msg_thread_tenant
            ON hospitalityclaw_message_thread(tenant_id, hotel_id, status, last_message_at);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_message (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            thread_id       TEXT NOT NULL,
            direction       TEXT NOT NULL DEFAULT 'inbound'
                            CHECK(direction IN ('inbound','outbound')),
            body            TEXT NOT NULL,
            channel         TEXT,
            provider_message_id TEXT,
            staff_user_id   TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_msg_thread
            ON hospitalityclaw_message(tenant_id, thread_id, created_at);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_outlet (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            code            TEXT,
            default_charge_type TEXT NOT NULL DEFAULT 'fnb'
                            CHECK(default_charge_type IN ('fnb','other','room')),
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_outlet_tenant
            ON hospitalityclaw_outlet(tenant_id, hotel_id, is_active);
"""


def _migrate_p2c_tables(conn) -> None:
    """Loyalty flags, guest messaging inbox, POS outlets."""
    _exec_script(conn, P2C_DDL)

    guest_cols = _table_columns(conn, "hospitalityclaw_guest") or []
    for col, ddl in (
        ("is_repeat",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN is_repeat INTEGER DEFAULT 0"),
        ("loyalty_tier",
         "ALTER TABLE hospitalityclaw_guest ADD COLUMN loyalty_tier TEXT"),
    ):
        if col not in guest_cols:
            _safe_exec(conn, ddl)


P2D_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_lost_found (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'stored'
                            CHECK(status IN ('stored','claimed','disposed')),
            found_at        TEXT NOT NULL,
            location        TEXT,
            description     TEXT NOT NULL,
            category        TEXT,
            room_id         TEXT,
            reservation_id  TEXT,
            guest_id        TEXT,
            found_by        TEXT,
            claimed_at      TEXT,
            claimed_by      TEXT,
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_lost_found_tenant
            ON hospitalityclaw_lost_found(tenant_id, hotel_id, status, found_at);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_reservation_room_event (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            reservation_id  TEXT NOT NULL,
            from_room_id    TEXT,
            to_room_id      TEXT,
            reason          TEXT,
            actor_user_id   TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_res_room_evt
            ON hospitalityclaw_reservation_room_event(tenant_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_hclaw_res_room_evt_res
            ON hospitalityclaw_reservation_room_event(tenant_id, reservation_id);
"""


def _migrate_p2d_tables(conn) -> None:
    """Lost & found register and reservation room-move events."""
    _exec_script(conn, P2D_DDL)


P3_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_pricing_recommendation (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            stay_date       TEXT NOT NULL,
            room_type_id    TEXT,
            room_type_name  TEXT,
            current_rate    TEXT,
            suggested_rate  TEXT NOT NULL,
            confidence      TEXT,
            rationale_json  TEXT,
            status          TEXT NOT NULL DEFAULT 'pending'
                            CHECK(status IN ('pending','applied','dismissed')),
            applied_rate_plan_id TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_price_rec_tenant
            ON hospitalityclaw_pricing_recommendation(tenant_id, hotel_id, stay_date, status);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_competitor_property (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            market_segment  TEXT,
            url             TEXT,
            notes           TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_competitor_tenant
            ON hospitalityclaw_competitor_property(tenant_id, hotel_id, is_active);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_competitor_rate_observation (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            competitor_id   TEXT NOT NULL,
            stay_date       TEXT NOT NULL,
            room_type_label TEXT,
            channel         TEXT,
            currency        TEXT,
            nightly_rate    TEXT NOT NULL,
            source          TEXT NOT NULL DEFAULT 'manual',
            notes           TEXT,
            captured_at     TEXT DEFAULT CURRENT_TIMESTAMP,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_comp_rate_date
            ON hospitalityclaw_competitor_rate_observation(tenant_id, hotel_id, stay_date);
        CREATE INDEX IF NOT EXISTS idx_hclaw_comp_rate_comp
            ON hospitalityclaw_competitor_rate_observation(tenant_id, competitor_id, stay_date);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_venue (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            code            TEXT,
            kind            TEXT NOT NULL DEFAULT 'spa'
                            CHECK(kind IN ('spa','activity','venue','other')),
            outlet_id       TEXT,
            capacity        INTEGER,
            description     TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_venue_tenant
            ON hospitalityclaw_venue(tenant_id, hotel_id, kind, is_active);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_venue_offering (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            venue_id        TEXT NOT NULL,
            title           TEXT NOT NULL,
            duration_minutes INTEGER,
            price           TEXT NOT NULL DEFAULT '0',
            capacity        INTEGER,
            description     TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_venue_offer
            ON hospitalityclaw_venue_offering(tenant_id, venue_id, is_active);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_venue_booking (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            venue_id        TEXT NOT NULL,
            offering_id     TEXT,
            reservation_id  TEXT,
            guest_name      TEXT,
            scheduled_at    TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'booked'
                            CHECK(status IN ('booked','completed','cancelled','no_show')),
            amount          TEXT,
            notes           TEXT,
            folio_charge_id TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_venue_booking
            ON hospitalityclaw_venue_booking(tenant_id, hotel_id, scheduled_at, status);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_saved_report (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT,
            name            TEXT NOT NULL,
            dataset         TEXT NOT NULL,
            definition_json TEXT NOT NULL,
            created_by      TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_saved_report_tenant
            ON hospitalityclaw_saved_report(tenant_id, hotel_id);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_review_connection (
            id                  TEXT PRIMARY KEY,
            tenant_id           TEXT NOT NULL,
            hotel_id            TEXT NOT NULL,
            provider            TEXT NOT NULL
                                CHECK(provider IN ('manual','google','booking_com','tripadvisor','stub')),
            status              TEXT NOT NULL DEFAULT 'disconnected'
                                CHECK(status IN ('connected','disconnected','error')),
            external_property_id TEXT,
            api_key             TEXT,
            api_base_url        TEXT,
            last_sync_at        TEXT,
            last_error          TEXT,
            created_at          TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at          TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, provider)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_review_conn
            ON hospitalityclaw_review_connection(tenant_id, hotel_id, status);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_review (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            connection_id   TEXT,
            reservation_id  TEXT,
            guest_id        TEXT,
            provider        TEXT NOT NULL DEFAULT 'manual',
            external_id     TEXT,
            rating          TEXT NOT NULL,
            max_rating      TEXT NOT NULL DEFAULT '5',
            title           TEXT,
            body            TEXT,
            author_name     TEXT,
            language        TEXT,
            reviewed_at     TEXT,
            responded_at    TEXT,
            response_body   TEXT,
            sentiment       TEXT NOT NULL DEFAULT 'unknown'
                            CHECK(sentiment IN ('positive','neutral','negative','unknown')),
            status          TEXT NOT NULL DEFAULT 'open'
                            CHECK(status IN ('open','responded','archived')),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, provider, external_id)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_review_tenant_date
            ON hospitalityclaw_review(tenant_id, hotel_id, reviewed_at, status);
        CREATE INDEX IF NOT EXISTS idx_hclaw_review_provider
            ON hospitalityclaw_review(tenant_id, provider, reviewed_at);
"""


def _migrate_p3_tables(conn) -> None:
    """Pricing recommendations, competitors, venues, saved reports, reputation."""
    _exec_script(conn, P3_DDL)
    # Optional GDS fields on channel connections (parity stub).
    # Use _table_columns (not PRAGMA) so Postgres does not abort the transaction.
    cols = _table_columns(conn, "hospitalityclaw_channel_connection")
    if cols and "gds_pseudo_city" not in cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_channel_connection ADD COLUMN gds_pseudo_city TEXT")
    if cols and "gds_chain_code" not in cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_channel_connection ADD COLUMN gds_chain_code TEXT")
    if cols and "gds_protocol" not in cols:
        _safe_exec(
            conn,
            "ALTER TABLE hospitalityclaw_channel_connection ADD COLUMN gds_protocol TEXT DEFAULT 'json_stub'",
        )


P3B_DDL = """
        CREATE TABLE IF NOT EXISTS hospitalityclaw_saved_report_schedule (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT,
            saved_report_id TEXT NOT NULL,
            cron_preset     TEXT NOT NULL DEFAULT 'daily'
                            CHECK(cron_preset IN ('daily','weekly','monthly')),
            hour            INTEGER NOT NULL DEFAULT 7,
            weekday         INTEGER,
            recipients_json TEXT,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            last_run_at     TEXT,
            last_status     TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_report_sched
            ON hospitalityclaw_saved_report_schedule(tenant_id, is_active, cron_preset);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_fx_rate (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            from_currency   TEXT NOT NULL,
            to_currency     TEXT NOT NULL,
            rate            TEXT NOT NULL,
            as_of_date      TEXT NOT NULL,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, from_currency, to_currency, as_of_date)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_fx_rate
            ON hospitalityclaw_fx_rate(tenant_id, hotel_id, as_of_date);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_document_template (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            doc_kind        TEXT NOT NULL
                            CHECK(doc_kind IN ('folio','invoice','registration_card')),
            locale          TEXT NOT NULL DEFAULT 'en',
            title           TEXT NOT NULL,
            body_json       TEXT,
            is_default      INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tenant_id, hotel_id, doc_kind, locale)
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_doc_tmpl
            ON hospitalityclaw_document_template(tenant_id, hotel_id, doc_kind);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_maintenance_asset (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            name            TEXT NOT NULL,
            code            TEXT,
            location        TEXT,
            room_id         TEXT,
            status          TEXT NOT NULL DEFAULT 'active'
                            CHECK(status IN ('active','retired','out_of_service')),
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_maint_asset
            ON hospitalityclaw_maintenance_asset(tenant_id, hotel_id, status);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_work_order_note (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            work_order_id   TEXT NOT NULL,
            body            TEXT NOT NULL,
            created_by      TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_wo_note
            ON hospitalityclaw_work_order_note(tenant_id, work_order_id, created_at);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_work_order_part (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            work_order_id   TEXT NOT NULL,
            sku             TEXT,
            description     TEXT NOT NULL,
            qty             TEXT NOT NULL DEFAULT '1',
            unit_cost       TEXT NOT NULL DEFAULT '0',
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_wo_part
            ON hospitalityclaw_work_order_part(tenant_id, work_order_id);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_pm_schedule (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            asset_id        TEXT,
            title           TEXT NOT NULL,
            interval_days   INTEGER NOT NULL DEFAULT 90,
            next_due_date   TEXT NOT NULL,
            is_active       INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)),
            last_generated_at TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_pm_due
            ON hospitalityclaw_pm_schedule(tenant_id, hotel_id, next_due_date, is_active);

        CREATE TABLE IF NOT EXISTS hospitalityclaw_energy_reading (
            id              TEXT PRIMARY KEY,
            tenant_id       TEXT NOT NULL,
            hotel_id        TEXT NOT NULL,
            reading_date    TEXT NOT NULL,
            meter_type      TEXT NOT NULL DEFAULT 'electricity'
                            CHECK(meter_type IN ('electricity','water','gas','other')),
            quantity        TEXT NOT NULL DEFAULT '0',
            unit            TEXT NOT NULL DEFAULT 'kWh',
            cost            TEXT NOT NULL DEFAULT '0',
            notes           TEXT,
            created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_hclaw_energy_date
            ON hospitalityclaw_energy_reading(tenant_id, hotel_id, reading_date, meter_type);
"""


def _migrate_p3b_tables(conn) -> None:
    """Report schedules, FX/docs, extended-stay rate fields, deeper CMMS, energy."""
    _exec_script(conn, P3B_DDL)
    # Rate plan extended-stay columns (avoid PRAGMA — aborts Postgres txs)
    rp_cols = _table_columns(conn, "hospitalityclaw_rate_plan")
    if rp_cols and "charge_basis" not in rp_cols:
        _safe_exec(
            conn,
            "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN charge_basis TEXT DEFAULT 'nightly'",
        )
    if rp_cols and "period_rate" not in rp_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN period_rate TEXT")
    if rp_cols and "min_nights" not in rp_cols:
        _safe_exec(
            conn,
            "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN min_nights INTEGER DEFAULT 1",
        )
    if rp_cols and "max_nights" not in rp_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_rate_plan ADD COLUMN max_nights INTEGER")
    # Folio display currency
    folio_cols = _table_columns(conn, "hospitalityclaw_folio")
    if folio_cols and "currency" not in folio_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_folio ADD COLUMN currency TEXT")
    # Reservation ↔ rate plan link (charge_basis / long-stay reporting)
    res_cols = _table_columns(conn, "hospitalityclaw_reservation")
    if res_cols and "rate_plan_id" not in res_cols:
        _safe_exec(conn, "ALTER TABLE hospitalityclaw_reservation ADD COLUMN rate_plan_id TEXT")
    # Work order cost / asset fields
    wo_cols = _table_columns(conn, "hospitalityclaw_work_order")
    for col, ddl in (
        ("asset_id", "ALTER TABLE hospitalityclaw_work_order ADD COLUMN asset_id TEXT"),
        ("vendor_name", "ALTER TABLE hospitalityclaw_work_order ADD COLUMN vendor_name TEXT"),
        ("estimated_cost", "ALTER TABLE hospitalityclaw_work_order ADD COLUMN estimated_cost TEXT"),
        ("actual_cost", "ALTER TABLE hospitalityclaw_work_order ADD COLUMN actual_cost TEXT"),
        ("labor_hours", "ALTER TABLE hospitalityclaw_work_order ADD COLUMN labor_hours TEXT"),
    ):
        if wo_cols and col not in wo_cols:
            _safe_exec(conn, ddl)