#!/usr/bin/env python3
"""Start the API against PostgreSQL running on the VPS, not in this container.

Waits until the database accepts connections, optionally creates the schema,
then serves uvicorn on 0.0.0.0:8001. The image starts as root only long enough
to make the data volume writable, then drops to the hotelpilot user.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time


def _wait_for_postgres() -> None:
    import psycopg2

    host = (os.environ.get("DB_HOST") or "localhost").strip()
    port = int((os.environ.get("DB_PORT") or "5432").strip())
    user = (os.environ.get("DB_USER") or "postgres").strip()
    password = os.environ.get("DB_PASSWORD") or ""
    name = (os.environ.get("DB_NAME") or "pms").strip()

    last_error: Exception | None = None
    for attempt in range(1, 31):
        try:
            conn = psycopg2.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                dbname=name,
                connect_timeout=3,
            )
            conn.close()
            print(f"postgres ready at {host}:{port}/{name}", flush=True)
            return
        except Exception as exc:  # connection refused, auth, missing db
            last_error = exc
            print(f"waiting for postgres ({attempt}/30): {exc}", flush=True)
            time.sleep(2)
    print(f"postgres did not become ready: {last_error}", file=sys.stderr)
    sys.exit(1)


def _drop_privileges() -> None:
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        return
    os.makedirs("/app/data", exist_ok=True)
    subprocess.check_call(["chown", "-R", "hotelpilot:hotelpilot", "/app/data"])
    os.execvp(
        "runuser",
        ["runuser", "-u", "hotelpilot", "--", sys.executable, __file__, *sys.argv[1:]],
    )


def main() -> None:
    _drop_privileges()
    _wait_for_postgres()
    if os.environ.get("HOTELPILOT_INIT_DB", "0").strip() == "1":
        subprocess.check_call(
            [sys.executable, "/app/erpclaw-engine/scripts/init_postgres.py"]
        )
    # Modules use bare imports such as ``import env_loader``.
    api_dir = "/app/webclaw/api"
    os.environ["PYTHONPATH"] = api_dir + os.pathsep + os.environ.get("PYTHONPATH", "")
    os.chdir(api_dir)
    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8001",
            "--proxy-headers",
            "--forwarded-allow-ips",
            os.environ.get("FORWARDED_ALLOW_IPS", "*"),
        ],
    )


if __name__ == "__main__":
    main()
