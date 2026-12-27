from contextlib import contextmanager

import pytest

from bank_agent import database, llm, mcp_client, rag, tracing


class FakeLangfuse:
    def __init__(self):
        self.observations = []

    @contextmanager
    def start_as_current_observation(self, **fields):
        record = dict(fields)
        self.observations.append(record)

        class Observation:
            def update(self, **more):
                record.update(more)

        yield Observation()

    def find(self, as_type):
        return [o for o in self.observations if o["as_type"] == as_type]


@pytest.fixture
def langfuse(monkeypatch):
    fake = FakeLangfuse()
    monkeypatch.setattr(tracing, "ENABLED", True)
    monkeypatch.setattr(tracing, "client", lambda: fake)
    return fake


def test_without_keys_tracing_does_nothing(monkeypatch):
    monkeypatch.setattr(tracing, "ENABLED", False)
    monkeypatch.setattr(tracing, "client", lambda: pytest.fail("no client"))
    with tracing.observe("step") as observation:
        observation.update(output="anything")
    tracing.flush()


def test_mask_hides_card_numbers_everywhere():
    data = {"messages": [{"text": "my card is 4520 1234 5678 9012"}], "n": 3}
    masked = tracing.mask(data)
    assert "4520 1234 5678 9012" not in str(masked)
    assert masked["n"] == 3


def test_converse_records_model_and_token_usage(langfuse, monkeypatch):
    response = {
        "output": {"message": {"role": "assistant", "content": [{"text": "hi"}]}},
        "stopReason": "end_turn",
        "usage": {"inputTokens": 120, "outputTokens": 30},
    }
    monkeypatch.setattr(llm.client, "converse", lambda **kwargs: response)
    llm.converse("reply", modelId=llm.MODEL_ID, messages=[])
    generation = langfuse.find("generation")[0]
    assert generation["name"] == "reply"
    assert generation["model"] == llm.MODEL_ID
    assert generation["usage_details"] == {"input": 120, "output": 30}


def test_embedding_records_its_tokens(langfuse, monkeypatch):
    class Body:
        def read(self):
            return b'{"embedding": [0.1], "inputTextTokenCount": 7}'

    monkeypatch.setattr(rag.client, "invoke_model", lambda **kwargs: {"body": Body()})
    rag.embed("What is a TFSA?")
    assert langfuse.find("embedding")[0]["usage_details"] == {"input": 7}


def test_mcp_tool_call_is_a_tool_observation(langfuse, tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.setup()
    mcp_client.call_tool("get_cards", {"customer_id": 1})
    tool = langfuse.find("tool")[0]
    assert tool["name"] == "get_cards"
    assert tool["output"][0]["last4"] == "4821"
