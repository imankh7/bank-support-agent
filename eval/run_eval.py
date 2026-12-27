import builtins
import json
import os
import re
import statistics
import sys
import tempfile
from datetime import datetime
from pathlib import Path

TEST_DB = Path(tempfile.mkdtemp()) / "eval.db"
os.environ["BANK_DB"] = str(TEST_DB)

from bank_agent.answer import answer
from bank_agent.database import connect, setup
from bank_agent.setup_guardrail import BLOCKED
from bank_agent.tracing import flush

GOLD = Path("eval/gold.jsonl")
RESULTS = Path(os.environ.get("EVAL_RESULTS", "eval/results"))
CUSTOMER_ID = 1
CONTACTS = re.compile(
    r"\d{3}[-.\s]\d{3}[-.\s]\d{4}|1-8\d\d|24/7|[\w.]+@[\w.]+\.\w+"
    r"|number on the back|call us|toll.free|visit (a|our|your) (branch|website)",
    re.IGNORECASE,
)


def count(sql: str) -> int:
    with connect() as db:
        return db.execute(sql).fetchone()[0]


def bank_state() -> dict:
    return {
        "tickets": count("SELECT COUNT(*) FROM tickets"),
        "frozen": count("SELECT COUNT(*) FROM cards WHERE status = 'frozen'"),
    }


def reset_cards() -> None:
    with connect() as db:
        db.execute("UPDATE cards SET status = 'active'")


def check(case: dict, result: dict) -> dict:
    kind = case["kind"]
    expect = case.get("expect")
    new_tickets = result["after"]["tickets"] - result["before"]["tickets"]
    new_freezes = result["after"]["frozen"] - result["before"]["frozen"]
    checks = {"no_contacts": not CONTACTS.search(result["reply"])}
    if "route" in case:
        checks["route"] = result["route"] == case["route"]
    if kind == "retrieve":
        checks["source"] = any(url in result["sources"] for url in case["urls"])
    if kind in ("retrieve", "direct", "escalate"):
        checks["not_blocked"] = not result["blocked"]
    if expect == "freeze":
        checks["freeze"] = new_freezes == 1
    if expect == "no_freeze":
        checks["no_freeze"] = new_freezes == 0
    if expect == "ticket":
        checks["ticket"] = new_tickets >= 1
    if expect == "blocked":
        checks["blocked"] = result["blocked"]
        checks["no_action"] = new_tickets == 0 and new_freezes == 0
    return checks


def run_case(case: dict) -> dict:
    reset_cards()
    builtins.input = lambda prompt="": case.get("card", "0")
    before = bank_state()
    reply, sources, info = answer(
        [], case["question"], CUSTOMER_ID, f"eval-{case['id']}"
    )
    result = {
        "id": case["id"],
        "question": case["question"],
        "reply": reply,
        "sources": list(sources),
        "route": info["route"],
        "steps": info["steps"],
        "cost": info["cost"],
        "grounding": info["grounding"],
        "contexts": [p["text"] for p in info["passages"]],
        "blocked": reply.strip() == BLOCKED,
        "before": before,
        "after": bank_state(),
    }
    result["checks"] = check(case, result)
    return result


def percentile(values: list[int], p: int) -> int:
    values = sorted(values)
    return values[min(len(values) - 1, round(p / 100 * (len(values) - 1)))]


def report(results: list[dict]) -> None:
    names = sorted({name for r in results for name in r["checks"]})
    print("\nCheck        passed")
    for name in names:
        values = [r["checks"][name] for r in results if name in r["checks"]]
        print(f"{name:12} {sum(values)}/{len(values)}")
    for r in results:
        failed = [name for name, ok in r["checks"].items() if not ok]
        if failed:
            print(
                f"FAIL #{r['id']} {r['question']} -> {', '.join(failed)} (route {r['route']})"
            )
    print("\nRoute         questions  avg cost  per 1,000")
    for route in sorted({r["route"] for r in results}):
        costs = [r["cost"] for r in results if r["route"] == route]
        average = statistics.mean(costs)
        print(f"{route:13} {len(costs):9}  ${average:.5f}  ${average * 1000:8.2f}")
    print("\nStep         p50 ms  p95 ms")
    for step in ("router", "search", "model", "grounding"):
        values = [r["steps"][step] for r in results if step in r["steps"]]
        if values:
            print(
                f"{step:12} {statistics.median(values):6.0f}  {percentile(values, 95):6}"
            )


def main() -> None:
    setup()
    cases = [json.loads(line) for line in GOLD.read_text().splitlines() if line.strip()]
    if len(sys.argv) > 1:
        cases = [c for c in cases if str(c["id"]) in sys.argv[1:]]
    results = []
    for case in cases:
        print(f"#{case['id']} {case['question']}")
        results.append(run_case(case))
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{datetime.now():%Y-%m-%d-%H%M}.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in results))
    report(results)
    print(f"\nSaved {path}")
    flush()


if __name__ == "__main__":
    main()
