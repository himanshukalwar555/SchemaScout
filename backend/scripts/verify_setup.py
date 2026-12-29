"""Check that the database is set up correctly.

Usage (from the backend folder):
    python scripts/verify_setup.py
"""

import sys

import psycopg

from common import SCHEMAS, connect

results = []


def check(name: str, passed: bool, detail: str) -> None:
    results.append(passed)
    print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")


def expect_refused(conn, name: str, statement: str, error: type, before: str = "") -> None:
    """Run a statement that must fail. It is always rolled back."""
    try:
        if before:
            conn.execute(before)
        conn.execute(statement)
        check(name, False, "the statement was ALLOWED")
    except error as exc:
        check(name, True, f"refused ({exc.diag.message_primary})")
    except psycopg.Error as exc:
        check(name, False, f"unexpected error: {exc}")
    finally:
        conn.rollback()


with connect("ADMIN_DATABASE_URL") as admin:
    distance = admin.execute("SELECT '[1,2]'::vector <-> '[1,5]'::vector").fetchone()[0]
    check("pgvector works", distance == 3, f"distance = {distance}")

with connect("READONLY_DATABASE_URL") as conn:
    orders = conn.execute("SELECT count(*) FROM sales.salesorderheader").fetchone()[0]
    check("Orders loaded", orders == 31465, f"{orders:,} rows")

    tables = conn.execute(
        """SELECT count(*) FROM pg_tables WHERE schemaname = ANY(%s)
           AND has_table_privilege(format('%%I.%%I', schemaname, tablename), 'SELECT')""",
        (SCHEMAS,),
    ).fetchone()[0]
    check("Readable tables", tables == 65, f"{tables} (68 minus 3 sensitive ones)")

    timeout = conn.execute("SHOW statement_timeout").fetchone()[0]
    check("Query timeout", timeout == "10s", timeout)
    conn.rollback()

    delete = "DELETE FROM sales.salesorderheader"
    expect_refused(conn, "DELETE", delete, psycopg.errors.ReadOnlySqlTransaction)
    expect_refused(
        conn,
        "DELETE with read-only mode switched off",
        delete,
        psycopg.errors.InsufficientPrivilege,
        before="SET TRANSACTION READ WRITE",
    )
    expect_refused(
        conn,
        "Reading password hashes",
        "SELECT * FROM person.password",
        psycopg.errors.InsufficientPrivilege,
    )

print()
if all(results):
    print(f"All {len(results)} checks passed. Setup is complete.")
else:
    sys.exit(f"{results.count(False)} of {len(results)} checks failed.")
