"""Checks that every query is one safe, read-only SELECT before it runs.

The query is parsed into a syntax tree instead of being searched for bad words,
so a product called "Drop Bar" is fine and a DELETE hidden in a CTE is not.
The checked tree is turned back into SQL, so what was checked is what runs.

This is one of three layers. The database user also has no write permission,
and every query runs in a read-only transaction with a timeout.
"""

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import traverse_scope

from app.config import ALLOWED_SCHEMAS, BLOCKED_TABLES, MAX_ROWS

FORBIDDEN_NODES = (
    exp.DML,  # INSERT, UPDATE, DELETE, MERGE
    exp.DDL,
    exp.Alter,
    exp.Command,
    exp.Copy,
    exp.Create,
    exp.Drop,
    exp.Grant,
    exp.Into,  # SELECT ... INTO creates a table
    exp.Lock,  # SELECT ... FOR UPDATE
    exp.Set,
    exp.TruncateTable,
)

# sqlglot has a class for common functions. Anything it does not know, such as
# pg_sleep or query_to_xml, is refused unless it is listed here.
ALLOWED_EXTRA_FUNCTIONS = {
    "age",
    "btrim",
    "cume_dist",
    "date",
    "div",
    "isfinite",
    "justify_days",
    "make_date",
    "make_interval",
    "num_nonnulls",
    "regr_slope",
    "scale",
    "to_number",
    "trim_scale",
    "width_bucket",
}


class GuardrailError(ValueError):
    """The query is not allowed to run."""


def check_sql(sql: str, max_rows: int = MAX_ROWS) -> str:
    """Return a safe version of the query with a row limit, or raise GuardrailError."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except (SqlglotError, RecursionError) as exc:
        raise GuardrailError("The query is not valid PostgreSQL.") from exc

    if len(statements) != 1:
        raise GuardrailError("Exactly one SQL statement is allowed.")
    query = statements[0]
    if not isinstance(query, (exp.Select, exp.SetOperation)):
        raise GuardrailError("Only SELECT queries are allowed.")
    # Lowercase unquoted names, exactly as PostgreSQL does.
    query = normalize_identifiers(query, dialect="postgres")

    for node in query.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise GuardrailError(f"{node.key.upper()} is not allowed.")
        if isinstance(node, exp.Anonymous) and node.name.lower() not in ALLOWED_EXTRA_FUNCTIONS:
            raise GuardrailError(f"The function {node.name} is not allowed.")

    _check_tables(query)
    return _limit_rows(query, max_rows).sql(dialect="postgres", comments=False)


def _check_tables(query: exp.Expression) -> None:
    cte_references = _cte_references(query)
    for table in query.find_all(exp.Table):
        if isinstance(table.this, exp.Func):
            continue  # a function used as a table; already checked above
        if id(table) in cte_references:
            continue
        name = f"{table.db}.{table.name}".lower().lstrip(".")
        if table.catalog or not table.db:
            raise GuardrailError(f"Table {name} must be written as schema.table.")
        if table.db.lower() not in ALLOWED_SCHEMAS or name in BLOCKED_TABLES:
            raise GuardrailError(f"Table {name} is not available.")


def _cte_references(query: exp.Expression) -> set[int]:
    """Find the table nodes that refer to a CTE instead of a real table."""
    references = set()
    try:
        scopes = traverse_scope(query)
    except SqlglotError as exc:
        raise GuardrailError("The query could not be checked.") from exc
    for scope in scopes:
        for table in scope.tables:
            if not table.db and table.name in scope.cte_sources:
                references.add(id(table))
    return references


def _limit_rows(query: exp.Query, max_rows: int) -> exp.Query:
    """Keep a smaller limit from the query, or fetch one row more than the maximum.

    The extra row tells the caller that the result was cut short.
    """
    limit = query.args.get("limit")
    value = None
    if isinstance(limit, exp.Limit):
        value = limit.expression
    elif isinstance(limit, exp.Fetch):
        options = limit.args.get("limit_options")
        if options and (options.args.get("percent") or options.args.get("with_ties")):
            raise GuardrailError("Use LIMIT instead of FETCH with PERCENT or TIES.")
        value = limit.args.get("count")
    if isinstance(value, exp.Literal) and value.is_int and int(value.this) <= max_rows:
        return query
    return query.limit(max_rows + 1)
