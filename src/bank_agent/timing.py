import json
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

LOG_FILE = Path("logs/latency.jsonl")


@contextmanager
def timed(steps: dict, name: str):
    start = time.perf_counter()
    try:
        yield
    finally:
        steps[name] = round((time.perf_counter() - start) * 1000)
    


def log_latency(info: dict) -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "route": info["route"],
        "steps": info["steps"],
        "total_ms": sum(info["steps"].values()),
    }
    with LOG_FILE.open("a") as file:
        file.write(json.dumps(line) + "\n")