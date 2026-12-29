"""Run every correct query on your database and compare with the saved answers.

Usage (from the backend folder, after setup is complete):
    python evals/check_questions.py

Uses the read-only user. Does not call any LLM.
"""

import json
import os
import sys
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv

EVALS_DIR = Path(__file__).resolve().parent


def clean(value):
    """Turn a database value into the form stored in questions.json."""
    if isinstance(value, (Decimal, float)):
        return round(float(value), 4)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    return str(value)


def same(actual: list, expected: list, ordered: bool) -> bool:
    if not ordered:
        actual, expected = sorted(actual, key=repr), sorted(expected, key=repr)
    return actual == expected


def main() -> None:
    load_dotenv(EVALS_DIR.parent / ".env", override=True, encoding="utf-8-sig")
    url = os.getenv("READONLY_DATABASE_URL", "")
    if not url:
        sys.exit("ERROR: READONLY_DATABASE_URL is empty. Run scripts/create_readonly_user.py first.")

    questions = json.loads((EVALS_DIR / "questions.json").read_text(encoding="utf-8"))
    failed = 0
    with psycopg.connect(url, connect_timeout=30, autocommit=True) as conn:
        for item in questions:
            try:
                rows = conn.execute(item["sql"]).fetchall()
                rows = [[clean(value) for value in row] for row in rows]
                problem = "" if same(rows, item["answer"], item["ordered"]) else "different answer"
            except psycopg.Error as exc:
                problem = str(exc).splitlines()[0]
            if problem:
                failed += 1
                print(f"[FAIL] {item['id']}: {problem}")

    print(f"{len(questions) - failed} of {len(questions)} questions match.")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
