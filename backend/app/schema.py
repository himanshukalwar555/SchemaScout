"""Describes database tables as compact text for the LLM prompt."""

from psycopg_pool import ConnectionPool

COLUMNS_QUERY = """
SELECT n.nspname || '.' || c.relname, a.attname, format_type(a.atttypid, a.atttypmod)
FROM pg_attribute a
JOIN pg_class c ON c.oid = a.attrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname || '.' || c.relname = ANY(%s) AND a.attnum > 0 AND NOT a.attisdropped
  AND a.attname NOT IN ('rowguid', 'modifieddate')
ORDER BY 1, a.attnum
"""

FOREIGN_KEYS_QUERY = """
SELECT fn.nspname || '.' || f.relname, fa.attname, tn.nspname || '.' || t.relname, ta.attname
FROM pg_constraint k
JOIN pg_class f ON f.oid = k.conrelid
JOIN pg_namespace fn ON fn.oid = f.relnamespace
JOIN pg_class t ON t.oid = k.confrelid
JOIN pg_namespace tn ON tn.oid = t.relnamespace
JOIN pg_attribute fa ON fa.attrelid = f.oid AND fa.attnum = k.conkey[1]
JOIN pg_attribute ta ON ta.attrelid = t.oid AND ta.attnum = k.confkey[1]
WHERE k.contype = 'f' AND cardinality(k.conkey) = 1
ORDER BY 1, 2
"""


def describe_tables(pool: ConnectionPool, tables: list[str]) -> str:
    """Return one line per table, followed by the joins between those tables."""
    with pool.connection() as conn:
        columns = conn.execute(COLUMNS_QUERY, (tables,)).fetchall()
        foreign_keys = conn.execute(FOREIGN_KEYS_QUERY).fetchall()

    by_table: dict[str, list[str]] = {table: [] for table in tables}
    for table, column, data_type in columns:
        by_table[table].append(f"{_quote(column)} {_short_type(data_type)}")

    missing = [table for table, table_columns in by_table.items() if not table_columns]
    if missing:
        raise RuntimeError(f"Tables not found in the database: {', '.join(missing)}")

    lines = ["Tables:"]
    lines += [f"{table}({', '.join(cols)})" for table, cols in by_table.items()]
    lines += ["", "Joins:"]
    lines += [
        f"{source}.{source_column} = {target}.{target_column}"
        for source, source_column, target, target_column in foreign_keys
        if source in by_table and target in by_table
    ]
    return "\n".join(lines)


def _quote(column: str) -> str:
    return f'"{column}"' if column == "group" else column


def _short_type(data_type: str) -> str:
    names = {
        "timestamp without time zone": "timestamp",
        '"Flag"': "boolean",
        '"NameStyle"': "boolean",
        '"Name"': "text",
        '"Phone"': "text",
        '"OrderNumber"': "text",
        '"AccountNumber"': "text",
    }
    if data_type in names:
        return names[data_type]
    return "text" if data_type.startswith("character") else data_type
