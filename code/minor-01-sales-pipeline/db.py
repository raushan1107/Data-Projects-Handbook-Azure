"""
db.py - connect to the shopnest_dw database in Azure SQL and run SQL scripts.

The same connection code as M3: Microsoft Entra ID tokens instead of
passwords, and retries while a serverless database wakes up.
"""

import os
import re
import time
from contextlib import closing
from pathlib import Path

import mssql_python
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()  # copies the values in .env into environment variables

HERE = Path(__file__).parent
SQL_DIR = HERE / "sql"


# ---------------------------------------------------------------------------
# 1. Settings: read from .env, never hard-coded
# ---------------------------------------------------------------------------
def get_settings() -> dict:
    """Return the server and database names, failing early with a clear message.

    AZURE_SQL_CONNECTION_STRING is an advanced override (for example a local
    SQL Server or a Docker container). Most learners leave it empty.
    """
    override = os.getenv("AZURE_SQL_CONNECTION_STRING", "").strip()
    if override:
        return {"connection_string": override, "server": "(custom connection string)", "database": ""}

    server = os.getenv("AZURE_SQL_SERVER", "").strip()
    database = os.getenv("AZURE_SQL_DATABASE", "").strip()
    missing = [name for name, value in (("AZURE_SQL_SERVER", server), ("AZURE_SQL_DATABASE", database))
               if not value]
    if missing:
        raise RuntimeError(f"Missing settings: {', '.join(missing)}. "
                           "Copy .env.example to .env and fill in your values (see the project page).")
    if not server.endswith(".database.windows.net"):
        server += ".database.windows.net"  # accept the short name too
    return {"server": server, "database": database}


def connection_string(settings: dict) -> str:
    """Where the database is, and how to talk to it.

    There is no user name or password in here: identity comes from Microsoft
    Entra ID through the token provider in connect().
    """
    if settings.get("connection_string"):
        return settings["connection_string"]
    return (f"Server=tcp:{settings['server']},1433;"
            f"Database={settings['database']};"
            "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30")


# ---------------------------------------------------------------------------
# 2. Connect, waiting for a paused database to wake up
# ---------------------------------------------------------------------------
_credential = None


def _token_provider():
    """One shared Entra ID credential.

    On your laptop DefaultAzureCredential finds your 'az login'. Deployed in
    Azure, the same line finds the app's managed identity. No code change.
    """
    global _credential
    if _credential is None:
        _credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    return _credential


WAKING_UP = ("40613", "not currently available", "40501", "service is currently busy")


def connect(autocommit: bool = True, attempts: int = 6, wait_seconds: int = 10):
    """Open a connection. Retries while a serverless database resumes.

    The free-offer database is *serverless*: after an hour or so with no
    connections it pauses, and you pay nothing for compute. The first
    connection after that wakes it up, which can take up to a minute and
    fails with error 40613 in the meantime. Production code retries; so do we.
    """
    settings = get_settings()
    kwargs = {} if settings.get("connection_string") else {"token_provider": _token_provider()}
    for attempt in range(1, attempts + 1):
        try:
            return mssql_python.connect(connection_string(settings), autocommit=autocommit, **kwargs)
        except mssql_python.Error as exc:
            if attempt < attempts and any(sign in str(exc) for sign in WAKING_UP):
                time.sleep(wait_seconds)  # the database is resuming: wait, then try again
                continue
            raise
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------------------
# 3. Running SQL: whole scripts, single queries, procedures
# ---------------------------------------------------------------------------
def split_batches(script: str) -> list[str]:
    """Split a T-SQL script on lines that contain only GO.

    Batches that hold nothing but comments are dropped: there's nothing to run.
    """
    batches = re.split(r"^\s*GO\s*;?\s*$", script, flags=re.I | re.M)
    has_code = lambda b: any(line.strip() and not line.strip().startswith("--") for line in b.splitlines())
    return [b.strip() for b in batches if has_code(b)]


def run_script(conn, name: str) -> int:
    """Run sql/<name> batch by batch. Returns how many batches ran."""
    batches = split_batches((SQL_DIR / name).read_text(encoding="utf-8"))
    with closing(conn.cursor()) as cur:
        for batch in batches:
            cur.execute(batch)
    return len(batches)


def _results(cur) -> tuple[list[str], list[tuple]]:
    """Columns and rows of the last result set that has any (or empty)."""
    columns, rows = [], []
    while True:
        if cur.description:
            columns = [d[0] for d in cur.description]
            rows = [tuple(r) for r in cur.fetchall()]
        if not cur.nextset():
            return columns, rows


def run_query(conn, sql: str, params: tuple = ()) -> tuple[list[str], list[tuple]]:
    """Run SQL as yourself (the database admin) and return (columns, rows)."""
    with closing(conn.cursor()) as cur:
        cur.execute(sql, params)
        return _results(cur)


# ---------------------------------------------------------------------------
# 4. Turn technical errors into messages a learner can act on
# ---------------------------------------------------------------------------
def friendly_error(exc: Exception) -> str:
    text = str(exc)
    ip = re.search(r"IP address '([\d.]+)'", text)
    if "is not allowed to access the server" in text or "40615" in text:
        where = f" ({ip.group(1)})" if ip else ""
        return (f"🧱 The server's firewall blocked your laptop's IP address{where}. Portal → your SQL server → "
                "Networking → Add your client IPv4 address → Save, wait a minute, then try again.")
    if any(sign in text for sign in WAKING_UP):
        return "😴 The database is paused and still waking up. Wait a minute and try again."
    if "DefaultAzureCredential" in text or "CredentialUnavailable" in text or "az login" in text:
        return "🔑 Couldn't get a sign-in token. Run `az login` in the terminal, then restart the app."
    if "Login failed" in text or "18456" in text:
        return ("🔑 Login failed. The account you used in `az login` must be the server's Microsoft Entra admin "
                "(Portal → SQL server → Microsoft Entra ID). Check `az account show`.")
    if "Cannot open database" in text or "4060" in text:
        return "🔍 That database doesn't exist on this server. Check AZURE_SQL_DATABASE in .env."
    if "No such host" in text or "server was not found" in text or "getaddrinfo" in text:
        return "🌐 Server not found. Check AZURE_SQL_SERVER in .env, for example sql-rrdata-priya.database.windows.net."
    if "permission was denied" in text:
        return f"🛡️ Permission denied, as the role intends: {text.split('[SQL Server]')[-1].strip()}"
    return f"⚠️ {text.split('[SQL Server]')[-1].strip()}"
