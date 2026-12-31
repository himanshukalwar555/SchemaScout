"""Ask Gemini a few simple questions and compare with the known answers.

Usage (from the backend folder):
    python scripts/try_questions.py

Uses 5 Gemini requests.
"""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import CORE_TABLES, GEMINI_MODEL  # noqa: E402
from app.database import create_pool  # noqa: E402
from app.llm import GeminiClient, LLMError  # noqa: E402
from app.pipeline import answer_question  # noqa: E402
from app.schema import describe_tables  # noqa: E402

QUESTION_IDS = ["q02", "q05", "q07", "q11", "q15"]


def main() -> None:
    path = BACKEND_DIR / "evals" / "questions.json"
    questions = {item["id"]: item for item in json.loads(path.read_text(encoding="utf-8"))}
    correct = 0

    print(f"Model: {GEMINI_MODEL}\n")
    with create_pool() as pool:
        llm = GeminiClient()
        schema_text = describe_tables(pool, CORE_TABLES)
        for question_id in QUESTION_IDS:
            item = questions[question_id]
            answer = answer_question(item["question"], llm, pool, schema_text)
            matches = answer.status == "ok" and answer.rows == item["answer"]
            correct += matches

            print(f"{question_id}: {item['question']}")
            print(f"  SQL:      {' '.join(answer.sql.split())}")
            print(f"  Result:   {answer.rows if answer.status == 'ok' else answer.message}")
            print(f"  Expected: {item['answer']}  [{'MATCH' if matches else 'DIFFERENT'}]")
            print(
                f"  LLM {answer.llm_ms} ms, database {answer.db_ms} ms, "
                f"{answer.input_tokens} + {answer.output_tokens} tokens, "
                f"${answer.cost_usd:.6f}\n"
            )
    print(f"{correct} of {len(QUESTION_IDS)} match.")


if __name__ == "__main__":
    try:
        main()
    except (LLMError, RuntimeError) as exc:
        sys.exit(f"ERROR: {exc}")
