import json
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from bank_agent.tracing import observe

LOG_FILE = Path("logs/latency.jsonl")


@contextmanager
def timed(steps: dict, name: str):
    start = time.perf_counter()
    try:
        with observe(name):
            yield
    finally:
        steps[name] = round((time.perf_counter() - start) * 1000)


def log_latency(info: dict) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    line = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "route": info["route"],
        "steps": info["steps"],
        "total_ms": sum(info["steps"].values()),
        "cost_usd": info.get("cost"),
    }
    with LOG_FILE.open("a") as file:
        file.write(json.dumps(line) + "\n")
