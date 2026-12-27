import os
from contextlib import contextmanager
from functools import cache

from bank_agent.privacy import hide_private

ENABLED = bool(
    os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY")
)


class Nothing:
    def update(self, **kwargs) -> None:
        pass


def mask(data, **kwargs):
    if isinstance(data, str):
        return hide_private(data)
    if isinstance(data, list):
        return [mask(item) for item in data]
    if isinstance(data, dict):
        return {key: mask(value) for key, value in data.items()}
    return data


@cache
def client():
    from langfuse import Langfuse

    # customers can type card numbers, so hide them before anything leaves the app
    return Langfuse(mask=mask)


@contextmanager
def observe(name: str, as_type: str = "span", **fields):
    if not ENABLED:
        yield Nothing()
        return
    with client().start_as_current_observation(
        name=name, as_type=as_type, **fields
    ) as observation:
        yield observation


@contextmanager
def trace(name: str, question: str, customer_id: int, session_id: str):
    if not ENABLED:
        yield Nothing()
        return
    from langfuse import propagate_attributes

    with (
        client().start_as_current_observation(
            name=name, as_type="agent", input=question
        ) as root,
        propagate_attributes(
            trace_name=name, session_id=session_id, user_id=str(customer_id)
        ),
    ):
        yield root


def flush() -> None:
    if ENABLED:
        client().flush()
