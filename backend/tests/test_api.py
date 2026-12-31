"""API tests against the real database, with a fake LLM (no Gemini quota used)."""

import pytest
from fastapi.testclient import TestClient

from app.config import READONLY_DATABASE_URL
from app.llm import LLMError, SqlDraft, Usage
from app.main import app, get_llm

pytestmark = pytest.mark.skipif(not READONLY_DATABASE_URL, reason="no database configured")


class FakeLLM:
    def __init__(self, sql="", reason="", error=None):
        self.draft = SqlDraft(sql=sql, reason=reason)
        self.error = error

    def write_sql(self, question, schema_text):
        assert "sales.salesorderheader(" in schema_text
        if self.error:
            raise self.error
        return self.draft, Usage(input_tokens=1000, output_tokens=100)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def ask(client, question="How many orders are there?", **llm):
    app.dependency_overrides[get_llm] = lambda: FakeLLM(**llm)
    return client.post("/ask", json={"question": question})


def test_answer(client):
    data = ask(client, sql="SELECT count(*) AS orders FROM sales.salesorderheader").json()
    assert data["status"] == "ok"
    assert data["columns"] == ["orders"]
    assert data["rows"] == [[31465]]
    assert data["cost_usd"] == 0.00055


def test_long_results_are_cut(client):
    data = ask(client, sql="SELECT salesorderid FROM sales.salesorderheader").json()
    assert len(data["rows"]) == 200
    assert data["truncated"] is True


def test_values_are_json_friendly(client):
    sql = "SELECT orderdate, subtotal FROM sales.salesorderheader ORDER BY salesorderid LIMIT 1"
    date, subtotal = ask(client, sql=sql).json()["rows"][0]
    assert date == "2022-05-30"
    assert isinstance(subtotal, float)


def test_unsafe_sql_never_reaches_the_database(client):
    data = ask(client, sql="DELETE FROM sales.salesorderheader").json()
    assert data["status"] == "blocked"
    assert data["rows"] == []


def test_database_error_is_reported(client):
    data = ask(client, sql="SELECT no_such_column FROM sales.store").json()
    assert data["status"] == "failed"
    assert "no_such_column" in data["message"]


def test_unanswerable_question(client):
    data = ask(client, reason="There is no weather data.").json()
    assert data["status"] == "unanswerable"
    assert data["message"] == "There is no weather data."


def test_llm_error(client):
    response = ask(client, error=LLMError("limit reached"))
    assert response.status_code == 503
    assert response.json() == {"detail": "limit reached"}


@pytest.mark.parametrize("question", ["", "  ", "x" * 501])
def test_bad_questions_are_refused(client, question):
    assert ask(client, question=question).status_code == 422
