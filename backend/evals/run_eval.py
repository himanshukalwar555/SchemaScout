"""Run the evaluation questions through the pipeline and save the scores.

Usage (from the backend folder):
    python evals/run_eval.py 01-baseline

Uses the 40 development questions, so about 40 Gemini requests. If the run
stops, use the same command again and it continues where it left off.

Keep the 20 held-out questions for the very end: add --split test.
"""

import argparse
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
sys.path[:0] = [str(EVALS_DIR.parent), str(EVALS_DIR)]

from scoring import is_correct  # noqa: E402

from app.config import CORE_TABLES, GEMINI_MODEL  # noqa: E402
from app.database import create_pool  # noqa: E402
from app.llm import SYSTEM_PROMPT, GeminiClient, LLMError, TemporaryLLMError  # noqa: E402
from app.pipeline import answer_question  # noqa: E402
from app.schema import describe_tables  # noqa: E402

RESULTS_DIR = EVALS_DIR / "results"
SECONDS_BETWEEN_REQUESTS = 7  # stays under 10 requests a minute
WAIT_SECONDS = 65  # long enough for the per-minute limit to reset


def main() -> None:
    args = parse_args()
    path = RESULTS_DIR / f"{args.name}.json"
    questions = json.loads((EVALS_DIR / "questions.json").read_text(encoding="utf-8"))
    questions = [item for item in questions if item["split"] == args.split]

    with create_pool() as pool:
        llm = GeminiClient()
        schema_text = describe_tables(pool, CORE_TABLES)
        setup = {
            "split": args.split,
            "model": GEMINI_MODEL,
            "prompt_id": short_hash(SYSTEM_PROMPT + schema_text),
            "questions_id": short_hash(json.dumps(questions)),
        }
        run = load_run(path, args, setup)
        done = {result["id"] for result in run["results"]}
        if done:
            print(f"Continuing: {len(done)} of {len(questions)} already done.")

        for number, item in enumerate(questions, start=1):
            if item["id"] in done:
                continue
            started = time.monotonic()
            answer, waits = ask_with_wait(
                lambda item=item: answer_question(item["question"], llm, pool, schema_text)
            )
            correct = answer.status == "ok" and is_correct(answer.rows, item)
            run["results"].append(
                {
                    "id": item["id"],
                    "difficulty": item["difficulty"],
                    "question": item["question"],
                    "correct": correct,
                    "status": answer.status,
                    "message": answer.message,
                    "sql": answer.sql,
                    "rows": answer.rows[:10],
                    "waits": waits,
                    "missing_tables": [t for t in item["tables"] if f"\n{t}(" not in schema_text],
                    **answer.model_dump(
                        include={
                            "llm_ms",
                            "llm_retries",
                            "db_ms",
                            "total_ms",
                            "input_tokens",
                            "output_tokens",
                            "cost_usd",
                        }
                    ),
                }
            )
            save(path, run)
            label = "correct" if correct else f"WRONG ({answer.status})"
            print(f"[{number:2}/{len(questions)}] {item['id']} {item['difficulty']:6} {label}")
            if number < len(questions):
                time.sleep(max(0, SECONDS_BETWEEN_REQUESTS - (time.monotonic() - started)))

    run["finished_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    run["summary"] = summarize(run["results"])
    save(path, run)
    print_report(run, path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Measure accuracy, speed and cost.")
    parser.add_argument("name", help="a name for this run, such as 01-baseline")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+", args.name):
        parser.error("the name may only contain letters, digits, - and _")
    return args


def load_run(path: Path, args: argparse.Namespace, setup: dict) -> dict:
    """Start a new run, or load an unfinished one with exactly the same setup."""
    if not path.exists():
        return {"name": args.name, **setup, "commit": git_commit(), "results": []}
    run = json.loads(path.read_text(encoding="utf-8"))
    if "summary" in run:
        sys.exit(f"The run {args.name} is already finished. Choose a new name.")
    changed = [key for key, value in setup.items() if run[key] != value]
    if changed:
        sys.exit(
            f"The setup changed since this run started ({', '.join(changed)}). "
            "Choose a new name so that old and new scores are not mixed."
        )
    return run


def ask_with_wait(ask):
    """Wait out a busy Gemini or the per-minute limit. Give up after two waits.

    Returns the answer and the number of waits, which are not part of its timings.
    """
    for waits in range(3):
        try:
            return ask(), waits
        except TemporaryLLMError as exc:
            if waits == 2:
                raise
            print(f"  {exc} Waiting {WAIT_SECONDS} seconds ...", flush=True)
            time.sleep(WAIT_SECONDS)


def summarize(results: list[dict]) -> dict:
    def score(items: list[dict]) -> dict:
        correct = sum(item["correct"] for item in items)
        return {
            "correct": correct,
            "total": len(items),
            "percent": round(100 * correct / len(items), 1),
        }

    levels = [d for d in ("easy", "medium", "hard") if any(r["difficulty"] == d for r in results)]
    return {
        "accuracy": score(results),
        "by_difficulty": {
            level: score([r for r in results if r["difficulty"] == level]) for level in levels
        },
        "median_total_ms": round(statistics.median(r["total_ms"] for r in results)),
        "p95_total_ms": percentile([r["total_ms"] for r in results], 95),
        "median_llm_ms": round(statistics.median(r["llm_ms"] for r in results)),
        "median_db_ms": round(statistics.median(r["db_ms"] for r in results)),
        "questions_with_llm_retries": sum(
            r["llm_retries"] > 0 or r["waits"] > 0 for r in results
        ),
        "average_input_tokens": round(statistics.mean(r["input_tokens"] for r in results)),
        "average_output_tokens": round(statistics.mean(r["output_tokens"] for r in results)),
        "average_cost_usd": round(statistics.mean(r["cost_usd"] for r in results), 6),
    }


def percentile(values: list[int], percent: int) -> int:
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * percent / 100) - 1]


def print_report(run: dict, path: Path) -> None:
    summary = run["summary"]
    print("\nWrong answers:")
    wrong = [result for result in run["results"] if not result["correct"]]
    for result in wrong:
        print(f"  {result['id']} ({result['difficulty']}, {result['status']}) {result['question']}")
        if result["message"]:
            print(f"      {result['message']}")
        if result["missing_tables"]:
            print(f"      Tables not in the prompt: {', '.join(result['missing_tables'])}")
    if not wrong:
        print("  none")

    print(f"\nRun {run['name']} ({run['split']} questions, {run['model']})")
    for label, score in {"accuracy": summary["accuracy"], **summary["by_difficulty"]}.items():
        print(f"  {label:9} {score['correct']:2} of {score['total']:2}  {score['percent']}%")
    print(f"  total time      median {summary['median_total_ms']} ms, "
          f"95th percentile {summary['p95_total_ms']} ms")
    print(f"  Gemini time     median {summary['median_llm_ms']} ms, "
          f"{summary['questions_with_llm_retries']} questions needed a retry")
    print(f"  database time   median {summary['median_db_ms']} ms")
    print(f"  tokens          average {summary['average_input_tokens']} in, "
          f"{summary['average_output_tokens']} out")
    print(f"  cost            average ${summary['average_cost_usd']:.6f} at paid prices")
    print(f"Saved to {path.relative_to(EVALS_DIR.parent).as_posix()}")


def save(path: Path, run: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    text = json.dumps(run, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def git_commit() -> str:
    """Record which code produced the scores."""
    def git(*command: str) -> str:
        return subprocess.run(
            ["git", *command], cwd=EVALS_DIR, capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        commit = git("rev-parse", "--short", "HEAD")
        return commit + ("+uncommitted" if git("status", "--porcelain") else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


if __name__ == "__main__":
    try:
        main()
    except (LLMError, RuntimeError) as exc:
        sys.exit(f"\nSTOPPED: {exc}\nFinished answers are saved. Run the same command to continue.")
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run the same command to continue.")
