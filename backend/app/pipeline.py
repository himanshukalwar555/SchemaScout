"""Question -> SQL -> guardrails -> result."""

import time
from typing import Any, Literal, Protocol

import psycopg
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from app.database import run_query
from app.guardrails import GuardrailError, check_sql
from app.llm import SqlDraft, Usage


class SqlWriter(Protocol):
    def write_sql(self, question: str, schema_text: str) -> tuple[SqlDraft, Usage]: ...


class Answer(BaseModel):
    """status: ok, unanswerable, blocked (guardrails) or failed (database error)."""

    status: Literal["ok", "unanswerable", "blocked", "failed"]
    question: str
    sql: str = ""
    message: str = ""
    columns: list[str] = []
    rows: list[list[Any]] = []
    truncated: bool = False
    llm_ms: int = 0
    llm_retries: int = 0
    db_ms: int = 0
    total_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def answer_question(
    question: str, llm: SqlWriter, pool: ConnectionPool, schema_text: str
) -> Answer:
    started = time.perf_counter()
    draft, usage = llm.write_sql(question, schema_text)
    answer = Answer(
        status="ok",
        question=question,
        sql=draft.sql.strip(),
        llm_ms=_elapsed_ms(started),
        llm_retries=usage.retries,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=usage.cost_usd,
    )

    if not answer.sql:
        answer.status = "unanswerable"
        answer.message = draft.reason or "The available data cannot answer this question."
    else:
        _run(answer, pool)

    answer.total_ms = _elapsed_ms(started)
    return answer


def _run(answer: Answer, pool: ConnectionPool) -> None:
    try:
        answer.sql = check_sql(answer.sql)
    except GuardrailError as exc:
        answer.status, answer.message = "blocked", str(exc)
        return

    db_started = time.perf_counter()
    try:
        result = run_query(pool, answer.sql)
    except psycopg.errors.QueryCanceled:
        answer.status, answer.message = "failed", "The query took too long and was stopped."
    except psycopg.Error as exc:
        if exc.sqlstate is None:
            raise  # a connection problem, not a problem with the query
        answer.status = "failed"
        answer.message = exc.diag.message_primary or "The database rejected the query."
    else:
        answer.columns = result.columns
        answer.rows = result.rows
        answer.truncated = result.truncated
    answer.db_ms = _elapsed_ms(db_started)


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
