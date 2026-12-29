"""
hub_db.py - one way to connect to BOTH stores.

  connect("azure")    the operational database (Azure SQL): one row at a time, reads and writes
  connect("fabric")   the analytical store (Fabric warehouse): big questions, read by the app

Both speak T-SQL and both accept the same Microsoft Entra ID token, so the code is identical.
Only the address changes.
"""

import os
import re
import time
from contextlib import closing
from pathlib import Path

import mssql_python
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()
SQL_DIR = Path(__file__).parent / "sql"
SETTINGS = {"azure": ("AZURE_SQL_SERVER", "AZURE_SQL_DATABASE"), "fabric": ("FABRIC_SQL_SERVER", "FABRIC_SQL_DATABASE")}
WAKING_UP = ("40613", "not currently available", "40501", "service is currently busy")
_credential = None


def connection_string(store: str) -> str:
    server, database = (os.getenv(name, "").strip() for name in SETTINGS[store])
    if not server or not database or "<" in server:
        raise RuntimeError(f"Set {' and '.join(SETTINGS[store])} in .env (copy .env.example first).")
    return (f"Server=tcp:{server},1433;Database={database};"
            "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30")


def connect(store: str, attempts: int = 6, wait_seconds: int = 10):
    """Open a connection, waiting while a paused free-offer database wakes up."""
    global _credential
    text = connection_string(store)
    _credential = _credential or DefaultAzureCredential(exclude_interactive_browser_credential=True)
    for attempt in range(1, attempts + 1):
        try:
            return mssql_python.connect(text, autocommit=True, token_provider=_credential)
        except mssql_python.Error as exc:
            if attempt == attempts or not any(sign in str(exc) for sign in WAKING_UP):
                raise
            time.sleep(wait_seconds)


def run_script(conn, name: str) -> int:
    """Run sql/<name>, one batch at a time (batches are separated by GO lines)."""
    batches = re.split(r"^\s*GO\s*$", (SQL_DIR / name).read_text(encoding="utf-8"), flags=re.I | re.M)
    batches = [b for b in batches if re.sub(r"--.*", "", b).strip()]
    with closing(conn.cursor()) as cur:
        for batch in batches:
            cur.execute(batch)
    return len(batches)


def query(conn, sql: str, params: tuple = ()) -> tuple[list[str], list[tuple]]:
    with closing(conn.cursor()) as cur:
        cur.execute(sql, params)
        if not cur.description:
            return [], []
        return [d[0] for d in cur.description], [tuple(r) for r in cur.fetchall()]


def friendly_error(exc: Exception) -> str:
    text = str(exc)
    if "is not allowed to access the server" in text or "40615" in text:
        return "The server's firewall blocked your IP address. Portal > SQL server > Networking > Add your client IPv4 address > Save."
    if any(sign in text for sign in WAKING_UP):
        return "The database is still waking up. Wait a minute and try again."
    if "DefaultAzureCredential" in text or "CredentialUnavailable" in text:
        return "Couldn't get a sign-in token. Run `az login`, then try again."
    if "Login failed" in text or "18456" in text:
        return "Login failed. Check `az account show`: that account needs access to this database or Fabric workspace."
    if "Invalid object name" in text:
        return f"A table is missing. Run the earlier steps first. ({text.split(']')[-1].strip()})"
    return text.split("[SQL Server]")[-1].strip()
