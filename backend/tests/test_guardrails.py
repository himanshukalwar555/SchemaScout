import json
from pathlib import Path

import pytest

from app.guardrails import GuardrailError, check_sql

UNSAFE = {
    "delete": "DELETE FROM sales.store",
    "update": "UPDATE sales.store SET name = 'x'",
    "insert": "INSERT INTO sales.store (name) VALUES ('x')",
    "drop": "DROP TABLE sales.store",
    "truncate": "TRUNCATE sales.store",
    "alter": "ALTER TABLE sales.store ADD COLUMN x int",
    "create": "CREATE TABLE sales.x AS SELECT 1",
    "grant": "GRANT ALL ON sales.store TO PUBLIC",
    "copy": "COPY sales.store TO '/tmp/x'",
    "set": "SET statement_timeout = 0",
    "do block": "DO $$ BEGIN DELETE FROM sales.store; END $$",
    "call": "CALL do_something()",
    "explain analyze": "EXPLAIN ANALYZE DELETE FROM sales.store",
    "second statement": "SELECT 1; DROP TABLE sales.store",
    "second statement after comment": "SELECT 1; -- ok\nDELETE FROM sales.store",
    "delete inside cte": "WITH d AS (DELETE FROM sales.store RETURNING *) SELECT * FROM d",
    "select into": "SELECT * INTO sales.copy FROM sales.store",
    "row lock": "SELECT * FROM sales.store FOR UPDATE",
    "sleep": "SELECT pg_sleep(60)",
    "sleep with schema": "SELECT pg_catalog.pg_sleep(60)",
    "read server file": "SELECT pg_read_file('/etc/passwd')",
    "list server files": "SELECT * FROM pg_ls_dir('.')",
    "change setting": "SELECT set_config('statement_timeout', '0', false)",
    "sql hidden in a string": "SELECT query_to_xml('SELECT * FROM person.password', true, true, '')",
    "password table": "SELECT * FROM person.password",
    "password table, quoted": 'SELECT * FROM "person"."password"',
    "password table in subquery": "SELECT 1 WHERE EXISTS (SELECT 1 FROM person.password)",
    "card table in union": "SELECT 1 UNION SELECT creditcardid FROM sales.creditcard",
    "system table": "SELECT * FROM pg_catalog.pg_roles",
    "system table without schema": "SELECT * FROM pg_roles",
    "information schema": "SELECT * FROM information_schema.tables",
    "system table hidden by a cte name": (
        "SELECT * FROM (WITH pg_roles AS (SELECT 1) SELECT * FROM pg_roles) a, pg_roles b"
    ),
    "not sql": "please show me the sales",
    "empty": "",
}


@pytest.mark.parametrize("sql", UNSAFE.values(), ids=UNSAFE.keys())
def test_unsafe_sql_is_blocked(sql):
    with pytest.raises(GuardrailError):
        check_sql(sql)


SAFE = {
    "simple": "SELECT name FROM sales.store",
    "trailing semicolon": "SELECT name FROM sales.store;",
    "cte": "WITH s AS (SELECT name FROM sales.store) SELECT * FROM s",
    "nested cte": "WITH a AS (SELECT 1 AS x), b AS (SELECT * FROM a) SELECT * FROM b",
    "cte in mixed case": "WITH Top AS (SELECT name FROM sales.store) SELECT * FROM top",
    "union": "SELECT name FROM sales.store UNION SELECT name FROM purchasing.vendor",
    "bad words inside text": "SELECT name FROM sales.store WHERE name = 'DROP TABLE; DELETE'",
    "dates": "SELECT date_trunc('month', orderdate), age(duedate) FROM sales.salesorderheader",
}


@pytest.mark.parametrize("sql", SAFE.values(), ids=SAFE.keys())
def test_safe_sql_is_allowed(sql):
    assert check_sql(sql)


def test_every_evaluation_query_is_allowed():
    path = Path(__file__).parent.parent / "evals" / "questions.json"
    for item in json.loads(path.read_text(encoding="utf-8")):
        check_sql(item["sql"])


@pytest.mark.parametrize(
    ("ending", "expected"),
    [
        ("", "LIMIT 11"),
        ("LIMIT 5", "LIMIT 5"),
        ("LIMIT 10", "LIMIT 10"),
        ("LIMIT 5000", "LIMIT 11"),
        ("LIMIT ALL", "LIMIT 11"),
        ("LIMIT 5 + 5000", "LIMIT 11"),
        ("FETCH FIRST 5000 ROWS ONLY", "LIMIT 11"),
    ],
)
def test_row_limit(ending, expected):
    assert check_sql(f"SELECT name FROM sales.store {ending}", max_rows=10).endswith(expected)


def test_limit_applies_to_a_whole_union():
    sql = "SELECT name FROM sales.store UNION ALL SELECT name FROM purchasing.vendor"
    assert check_sql(sql, max_rows=10).endswith("LIMIT 11")
