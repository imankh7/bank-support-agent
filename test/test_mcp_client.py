from contextlib import closing

import pytest
from conftest import REAL_SERVER

from bank_agent import database, mcp_client

SAM, PRIYA = 1, 2


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", path)
    monkeypatch.setenv("BANK_DB", str(path))
    database.setup()


def tickets():
    with closing(database.connect()) as db:
        return [
            tuple(row)
            for row in db.execute("SELECT customer_id, category FROM tickets")
        ]


def test_model_sees_only_the_tools_it_is_given():
    config = mcp_client.tool_config(["create_support_ticket"])
    assert [t["toolSpec"]["name"] for t in config["tools"]] == ["create_support_ticket"]


def test_customer_and_session_are_hidden_from_the_model():
    spec = mcp_client.tool_config(["create_support_ticket"])["tools"][0]["toolSpec"]
    schema = spec["inputSchema"]["json"]
    assert set(schema["properties"]) == {"category", "summary"}
    assert schema["required"] == ["category", "summary"]
    assert "fraud" in schema["properties"]["category"]["enum"]
    assert spec["description"]


def test_model_cannot_choose_the_customer():
    run = mcp_client.tool_runner(["create_support_ticket"], SAM, "s1")
    run(
        "create_support_ticket",
        {"customer_id": PRIYA, "category": "complaint", "summary": "A fee."},
    )
    assert tickets() == [(SAM, "complaint")]


def test_model_cannot_call_a_tool_it_was_not_given():
    run = mcp_client.tool_runner(["create_support_ticket"], SAM, "s1")
    result = run("freeze_card", {"last4": "4821"})
    assert "error" in result
    assert database.get_cards(SAM)[0]["status"] == "active"


def test_bad_category_comes_back_as_an_error():
    run = mcp_client.tool_runner(["create_support_ticket"], SAM, "s1")
    result = run("create_support_ticket", {"category": "party", "summary": "Hi"})
    assert "error" in result
    assert tickets() == []


def test_real_server_process_uses_bank_db(monkeypatch):
    monkeypatch.setattr(mcp_client, "server", REAL_SERVER)
    result = mcp_client.call_tool(
        "freeze_card", {"customer_id": SAM, "session_id": "s1", "last4": "4821"}
    )
    assert "ticket_number" in result
    assert database.get_cards(SAM)[0]["status"] == "frozen"
