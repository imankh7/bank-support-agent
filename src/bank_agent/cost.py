from contextlib import contextmanager
from contextvars import ContextVar

from bank_agent.config import GUARDRAIL_PRICES, TOKEN_PRICES

current_meter = ContextVar("current_meter", default=None)


class Meter:
    def __init__(self):
        self.costs = []

    @property
    def total(self) -> float:
        return sum(self.costs)


@contextmanager
def meter():
    spent = Meter()
    token = current_meter.set(spent)
    try:
        yield spent
    finally:
        current_meter.reset(token)


def add(amount: float) -> None:
    spent = current_meter.get()
    if spent is not None:
        spent.costs.append(amount)


def token_cost(model: str, usage: dict) -> dict:
    prices = TOKEN_PRICES.get(model, {})
    cost = {
        key: usage.get(key, 0) * prices.get(key, 0) / 1_000_000
        for key in ("input", "output")
    }
    cost["total"] = cost["input"] + cost["output"]
    return cost


def guardrail_cost(usage: dict) -> float:
    billed = dict(usage)
    billed["sensitiveInformationPolicyUnits"] = max(
        0,
        usage.get("sensitiveInformationPolicyUnits", 0)
        - usage.get("sensitiveInformationPolicyFreeUnits", 0),
    )
    return sum(
        billed.get(name, 0) * price / 1000 for name, price in GUARDRAIL_PRICES.items()
    )


def converse_guardrail_usage(trace: dict) -> dict:
    assessments = list(trace.get("inputAssessment", {}).values())
    for items in trace.get("outputAssessments", {}).values():
        assessments += items
    total = {}
    for assessment in assessments:
        for name, units in (
            assessment.get("invocationMetrics", {}).get("usage", {}).items()
        ):
            total[name] = total.get(name, 0) + units
    return total
