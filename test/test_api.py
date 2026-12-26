import pytest
from botocore.exceptions import NoCredentialsError
from fastapi.testclient import TestClient

from bank_agent import api, database, memory

KEY = {"X-API-Key": "test-key"}


@pytest.fixture
def calls(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setenv("BANK_API_KEY", "test-key")
    monkeypatch.setattr(api, "log_latency", lambda info: None)
    monkeypatch.setattr(memory, "summarize", lambda messages: "Asked about TFSAs.")
    recorded = []

    def fake_answer(
        history, question, customer_id, session_id, last_summary=None, card_menu=True
    ):
        recorded.append(
            {
                "history": history,
                "question": question,
                "customer_id": customer_id,
                "card_menu": card_menu,
            }
        )
        info = {"route": "retrieve", "steps": {}, "passages": [], "grounding": None}
        return (
            "A TFSA is a savings account [1].",
            {"https://example.ca/tfsa": "What is a TFSA"},
            info,
        )

    monkeypatch.setattr(api, "answer", fake_answer)
    return recorded


@pytest.fixture
def client(calls):
    with TestClient(api.app) as client:
        yield client


def new_chat(client, customer_id=1) -> str:
    response = client.post("/sessions", json={"customer_id": customer_id}, headers=KEY)
    assert response.status_code == 200
    return response.json()["session_id"]


def test_health_needs_no_key(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_page_is_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Maple Ledger Bank assistant" in page.text


def test_missing_or_wrong_key_is_refused(client):
    assert client.post("/sessions", json={"customer_id": 1}).status_code == 401
    assert (
        client.post(
            "/sessions", json={"customer_id": 1}, headers={"X-API-Key": "nope"}
        ).status_code
        == 401
    )


def test_unknown_customer_and_session(client):
    assert (
        client.post("/sessions", json={"customer_id": 9}, headers=KEY).status_code
        == 404
    )
    assert (
        client.post(
            "/sessions/nope/messages", json={"text": "hi"}, headers=KEY
        ).status_code
        == 404
    )


def test_chat_is_saved_and_never_uses_the_card_menu(client, calls):
    session_id = new_chat(client, customer_id=2)
    first = client.post(
        f"/sessions/{session_id}/messages",
        json={"text": "What is a TFSA?"},
        headers=KEY,
    )
    assert first.json() == {
        "reply": "A TFSA is a savings account [1].",
        "sources": [{"title": "What is a TFSA", "url": "https://example.ca/tfsa"}],
        "route": "retrieve",
    }
    client.post(
        f"/sessions/{session_id}/messages", json={"text": "thanks"}, headers=KEY
    )
    assert [c["card_menu"] for c in calls] == [False, False]
    assert calls[1]["customer_id"] == 2
    assert len(calls[1]["history"]) == 2
    assert len(database.get_messages(session_id)) == 4


def test_empty_message_is_rejected(client):
    session_id = new_chat(client)
    assert (
        client.post(
            f"/sessions/{session_id}/messages", json={"text": ""}, headers=KEY
        ).status_code
        == 422
    )


def test_ending_a_chat_saves_the_summary_and_closes_it(client):
    session_id = new_chat(client)
    client.post(
        f"/sessions/{session_id}/messages",
        json={"text": "What is a TFSA?"},
        headers=KEY,
    )
    ended = client.post(f"/sessions/{session_id}/end", headers=KEY)
    assert ended.json() == {"summary": "Asked about TFSAs."}
    again = client.post(
        f"/sessions/{session_id}/messages", json={"text": "hi"}, headers=KEY
    )
    assert again.status_code == 409


def test_bedrock_failure_gives_a_clear_error(client, monkeypatch):
    def broken(*args, **kwargs):
        raise NoCredentialsError()

    monkeypatch.setattr(api, "answer", broken)
    session_id = new_chat(client)
    response = client.post(
        f"/sessions/{session_id}/messages", json={"text": "hi"}, headers=KEY
    )
    assert response.status_code == 502
    assert database.get_messages(session_id) == []
