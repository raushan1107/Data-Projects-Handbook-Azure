"""
vault.py - everything that talks to the careers_vault database.

The same helper as M3 (azure_sql.py), with new demo users. It knows nothing
about web pages, so setup_vault.py, app.py and your own scripts can use it.

What this file teaches (DP-900, "Security and governance of data"):
  1. Connecting with Microsoft Entra ID (no password)
  2. Seeing the SAME query through different people's eyes with EXECUTE AS,
     so masking and row-level security can be checked, not just believed
"""

import os
import re
import time
from contextlib import closing
from pathlib import Path

import mssql_python
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

import vault_data

load_dotenv()  # copies the values in .env into environment variables

HERE = Path(__file__).parent
SQL_DIR = HERE / "sql"

# The only users the app may impersonate. Never take a user name from typing.
DEMO_USERS = tuple(vault_data.DEMO_USERS)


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


def run_as(conn, user: str, sql: str, params: tuple = ()) -> tuple[list[str], list[tuple]]:
    """Run SQL with ANOTHER user's permissions, then switch back.

    EXECUTE AS USER ... WITH COOKIE means only someone holding the cookie
    (this function) can switch back with REVERT. If the SQL you type contains
    REVERT on its own, the database refuses it, so typed SQL can never climb
    back up to your admin rights.
    """
    if user not in DEMO_USERS:  # the name goes into SQL text, so only allow known names
        raise ValueError(f"Unknown demo user: {user}")
    with closing(conn.cursor()) as cur:
        cur.execute("SET NOCOUNT ON; DECLARE @cookie VARBINARY(8000); "
                    f"EXECUTE AS USER = '{user}' WITH COOKIE INTO @cookie; SELECT @cookie;")
        cookie = cur.fetchone()[0]
        try:
            cur.execute(sql, params)
            return _results(cur)
        finally:
            cur.execute("DECLARE @cookie VARBINARY(8000) = ?; REVERT WITH COOKIE = @cookie;", (cookie,))


def load_named(name: str) -> dict[str, str]:
    """Split a .sql file on its '-- name:' lines into {title: sql}."""
    text = (SQL_DIR / name).read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(.+)$", text, flags=re.M)
    return {title.strip(): sql.strip() for title, sql in zip(parts[1::2], parts[2::2])}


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
    if "block predicate" in text:
        return ("🧱 Blocked by row-level security: the row would end up somewhere you aren't allowed to see "
                "(a BLOCK predicate on dbo.applications).")
    if "fn_get_audit_file" in text or "AUDIT_STORAGE" in text:
        return ("📜 Couldn't read the audit log. Turn auditing on (SQL server → Auditing → Storage), use the app "
                "once, then put your storage account and server names into the URL in sql/inspect.sql.")
    if "permission was denied" in text:
        return f"🛡️ Permission denied, as the role intends: {text.split('[SQL Server]')[-1].strip()}"
    if "revert" in text.lower() or "cookie" in text.lower():
        return "🛡️ Refused: typed SQL can't switch back to the admin's rights. That's the point of the cookie."
    return f"⚠️ {text.split('[SQL Server]')[-1].strip()}"
