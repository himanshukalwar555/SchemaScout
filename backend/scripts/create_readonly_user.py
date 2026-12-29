"""Create the read-only database user that the copilot will run queries with.

Usage (from the backend folder):
    python scripts/create_readonly_user.py

Safe to run again: it resets the password and updates .env.
"""

import secrets
from urllib.parse import urlsplit, urlunsplit

from dotenv import set_key
from psycopg import sql

from common import BLOCKED_TABLES, ENV_FILE, SCHEMAS, connect, get_url

ROLE = "copilot_readonly"


def main() -> None:
    password = secrets.token_urlsafe(32)
    role = sql.Identifier(ROLE)

    with connect("ADMIN_DATABASE_URL") as conn:
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,)).fetchone()
        action = sql.SQL("ALTER" if exists else "CREATE")
        conn.execute(
            sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(action, role, sql.Literal(password))
        )

        # Remove default rights that every user gets.
        database = sql.Identifier(conn.info.dbname)
        conn.execute(sql.SQL("REVOKE TEMPORARY ON DATABASE {} FROM PUBLIC").format(database))
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")

        # Allow reading the business tables, and nothing else.
        for name in SCHEMAS:
            schema = sql.Identifier(name)
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role))
            conn.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(schema, role)
            )
        for table in BLOCKED_TABLES:
            conn.execute(
                sql.SQL("REVOKE ALL ON {} FROM {}").format(
                    sql.Identifier(*table.split(".")), role
                )
            )

        # Second layer: safe defaults for every session.
        for setting, value in {
            "default_transaction_read_only": "on",
            "statement_timeout": "10s",
            "idle_in_transaction_session_timeout": "30s",
        }.items():
            conn.execute(
                sql.SQL("ALTER ROLE {} SET {} = {}").format(
                    role, sql.Identifier(setting), sql.Literal(value)
                )
            )

    parts = urlsplit(get_url("ADMIN_DATABASE_URL"))
    host = parts.netloc.rpartition("@")[2]
    url = urlunsplit(parts._replace(netloc=f"{ROLE}:{password}@{host}"))
    set_key(ENV_FILE, "READONLY_DATABASE_URL", url, encoding="utf-8")
    print(f"Done: user {ROLE} is ready and READONLY_DATABASE_URL was saved to .env")


if __name__ == "__main__":
    main()
