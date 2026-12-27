import asyncio
import json
from contextlib import closing

import pytest
from mcp.client import Client

from bank_agent import database, mcp_server

SAM, PRIYA = 1, 2


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.setup()


async def _call(name, arguments):
    async with Client(mcp_server.mcp) as client:
        return await client.call_tool(name, arguments)


def call(name, arguments):
    result = asyncio.run(_call(name, arguments))
    if result.is_error:
        return {"error": result.content[0].text}
    if result.structured_content is not None:
        return result.structured_content.get("result", result.structured_content)
    return json.loads(result.content[0].text)


def list_tools():
    async def run():
        async with Client(mcp_server.mcp) as client:
            return (await client.list_tools()).tools

    return asyncio.run(run())


def statuses(customer_id):
    return {card["last4"]: card["status"] for card in database.get_cards(customer_id)}


def ticket_count():
    with closing(database.connect()) as db:
        return db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def test_lists_the_three_tools_with_customer_id():
    tools = {tool.name: tool for tool in list_tools()}
    assert set(tools) == {"get_cards", "create_support_ticket", "freeze_card"}
    for tool in tools.values():
        assert "customer_id" in tool.input_schema["required"]
        assert tool.description


def test_get_cards_returns_only_that_customers_cards():
    cards = call("get_cards", {"customer_id": PRIYA})
    assert {card["last4"] for card in cards} == {"7730", "1159"}


def test_freezes_the_card_by_last4_and_opens_a_ticket():
    result = call(
        "freeze_card", {"customer_id": SAM, "session_id": "s1", "last4": "4821"}
    )
    assert "ticket_number" in result
    assert statuses(SAM)["4821"] == "frozen"
    assert ticket_count() == 1


def test_refuses_another_customers_card():
    result = call(
        "freeze_card", {"customer_id": SAM, "session_id": "s1", "last4": "7730"}
    )
    assert "error" in result
    assert statuses(PRIYA)["7730"] == "active"
    assert ticket_count() == 0


def test_refuses_a_card_that_is_already_frozen():
    args = {"customer_id": SAM, "session_id": "s1", "last4": "4821"}
    call("freeze_card", args)
    assert "error" in call("freeze_card", args)
    assert ticket_count() == 1


def test_creates_a_ticket():
    result = call(
        "create_support_ticket",
        {
            "customer_id": SAM,
            "session_id": "s1",
            "category": "complaint",
            "summary": "Customer wants to complain about a fee.",
        },
    )
    assert "ticket_number" in result
    assert ticket_count() == 1


def test_refuses_a_bad_category():
    result = call(
        "create_support_ticket",
        {"customer_id": SAM, "session_id": "s1", "category": "lunch", "summary": "Hi"},
    )
    assert "error" in result
    assert ticket_count() == 0


def test_tools_print_nothing_to_stdout(capsys):
    call("get_cards", {"customer_id": SAM})
    call("freeze_card", {"customer_id": SAM, "session_id": "s1", "last4": "4821"})
    assert capsys.readouterr().out == ""
