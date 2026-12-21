"""Run the eval set through the agent and report accuracy.

Usage (from the project root):
    python -m evals.run_evals                                  # provider/model from .env
    python -m evals.run_evals --model gemini-3.5-flash-lite
    python -m evals.run_evals --provider ollama --only ev_count top_brand
    python -m evals.run_evals --out evals/results/flash-lite.md
"""

import argparse
import contextlib
import statistics
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

from app import db
from app.agent import Answer, ask
from app.llm import ProviderBusyError, get_llm
from app.schema_context import build_schema_context

QUESTIONS_PATH = Path(__file__).with_name("questions.yaml")


def _numbers(row: pd.Series) -> list[float]:
    out = []
    for v in row:
        with contextlib.suppress(TypeError, ValueError):  # skip non-numeric cells
            out.append(float(v))
    return out


def check(answer: Answer, expected: dict) -> bool:
    """True if the agent's result matches the expected answer (see questions.yaml)."""
    if not answer.ok or answer.result.empty:
        return False
    first = answer.result.iloc[0]
    if "value" in expected:
        target = float(expected["value"])
        tolerance = max(abs(target) * 0.005, 0.15)
        return any(abs(n - target) <= tolerance for n in _numbers(first))
    if "contains" in expected:
        return any(str(v).strip() == str(expected["contains"]) for v in first)
    if "contains_all" in expected:
        cells = {str(v).strip() for v in answer.result.to_numpy().ravel()}
        return all(str(item) in cells for item in expected["contains_all"])
    raise ValueError(f"Unknown expectation: {expected}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report text-to-SQL accuracy on the eval set.")
    parser.add_argument("--provider", help="gemini or ollama (default: LLM_PROVIDER)")
    parser.add_argument("--model", help="model name (default: from .env)")
    parser.add_argument("--only", nargs="+", metavar="ID", help="run only these question ids")
    parser.add_argument("--sleep", type=float, default=0, help="seconds between questions (rate limits)")
    parser.add_argument("--out", type=Path, help="also write a Markdown report here")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    questions = yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8"))["questions"]
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]

    llm = get_llm(args.provider, args.model)
    con = db.connect()
    schema = build_schema_context(con)
    print(f"Running {len(questions)} questions with {llm.name}\n")

    rows = []
    for i, q in enumerate(questions):
        if i and args.sleep:
            time.sleep(args.sleep)
        busy = False
        try:
            answer = ask(q["question"], llm, con, schema)
        except ProviderBusyError as exc:
            # The provider never answered: not the agent's mistake, so it is
            # reported separately instead of being counted as a wrong answer.
            answer, busy = Answer(question=q["question"], error=str(exc)), True
        except Exception as exc:  # any other error should not stop the whole run
            answer = Answer(question=q["question"], error=f"{type(exc).__name__}: {exc}")
        passed = None if busy else check(answer, q["expected"])
        rows.append((q, answer, passed))
        retries = max(len(answer.attempts) - 1, 0)
        status = "BUSY" if busy else ("PASS" if passed else "FAIL")
        print(f"{status}  {q['id']:<18} {answer.seconds:5.1f}s  retries={retries}  {q['question']}")
        if busy:
            continue
        if not passed:
            print(f"      sql: {(answer.attempts[-1].sql if answer.attempts else '-')!r}")
            if answer.error:
                print(f"      error: {answer.error[:200]}")
            elif answer.ok:
                print(f"      got: {answer.result.head(3).to_dict('records')}")

    answered = [r for r in rows if r[2] is not None]
    passed = sum(1 for _, _, p in answered if p)
    busy = len(rows) - len(answered)
    latencies = [a.seconds for _, a, p in answered]
    retried = sum(1 for _, a, _ in answered if len(a.attempts) > 1)
    accuracy = passed / len(answered) if answered else 0
    median_s = statistics.median(latencies) if latencies else 0
    summary = (
        f"{llm.name}: {passed}/{len(answered)} correct ({accuracy:.0%}), "
        f"median {median_s:.1f}s per question, {retried} needed a SQL retry"
        + (f", {busy} skipped (provider busy)" if busy else "")
    )
    print(f"\n{summary}")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        lines = [f"# Eval results: {llm.name}", "", summary, "",
                 "| Result | Question | Seconds | Retries |", "|---|---|---|---|"]
        for q, a, p in rows:
            mark = "⏳" if p is None else ("✅" if p else "❌")
            retries = max(len(a.attempts) - 1, 0)
            lines.append(f"| {mark} | {q['question']} | {a.seconds:.1f} | {retries} |")
        args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Report written to {args.out}")
    return 0 if answered and passed == len(answered) else 1


if __name__ == "__main__":
    raise SystemExit(main())
