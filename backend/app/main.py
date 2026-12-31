"""HTTP API.

Run from the backend folder:
    uvicorn app.main:app --reload
"""

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, StringConstraints

from app.config import CORE_TABLES
from app.database import create_pool
from app.llm import GeminiClient, LLMError
from app.pipeline import Answer, SqlWriter, answer_question
from app.schema import describe_tables

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> Iterator[None]:
    with create_pool() as pool:
        app.state.pool = pool
        app.state.schema_text = describe_tables(pool, CORE_TABLES)
        yield


app = FastAPI(title="SchemaScout", lifespan=lifespan)


class AskRequest(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
    ]


def get_llm(request: Request) -> SqlWriter:
    if not hasattr(request.app.state, "llm"):
        request.app.state.llm = GeminiClient()
    return request.app.state.llm


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


@app.exception_handler(LLMError)
def handle_llm_error(request: Request, exc: LLMError) -> JSONResponse:
    logger.warning("LLM error: %s", exc)
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
def handle_database_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Database error: %s", exc)
    return JSONResponse({"detail": "The database is not available."}, status_code=503)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask")
def ask(
    body: AskRequest,
    request: Request,
    llm: Annotated[SqlWriter, Depends(get_llm)],
    pool: Annotated[ConnectionPool, Depends(get_pool)],
) -> Answer:
    answer = answer_question(body.question, llm, pool, request.app.state.schema_text)
    logger.info(
        "status=%s total_ms=%s cost_usd=%s", answer.status, answer.total_ms, answer.cost_usd
    )
    return answer
