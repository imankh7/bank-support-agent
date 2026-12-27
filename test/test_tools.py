from contextlib import closing

import pytest

from bank_agent import database, tools

SAM, PRIYA = 1, 2


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.setup()


def type_answers(monkeypatch, *answers):
    replies = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))


def statuses(customer_id):
    return {card["last4"]: card["status"] for card in database.get_cards(customer_id)}


def tickets():
    with closing(database.connect()) as db:
        return [
            tuple(row)
            for row in db.execute(
                "SELECT customer_id, category, session_id FROM tickets"
            )
        ]


def test_freezes_only_the_chosen_card(monkeypatch):
    type_answers(monkeypatch, "2")
    tools.run_freeze_card(PRIYA, "session")
    assert statuses(PRIYA) == {"7730": "active", "1159": "frozen"}


def test_zero_freezes_nothing(monkeypatch):
    type_answers(monkeypatch, "0")
    tools.run_freeze_card(PRIYA, "session")
    assert statuses(PRIYA) == {"7730": "active", "1159": "active"}


def test_cannot_freeze_another_customers_card():
    assert database.freeze_card(SAM, "7730") is False
    assert statuses(PRIYA)["7730"] == "active"


def test_freeze_opens_a_fraud_ticket(monkeypatch):
    type_answers(monkeypatch, "1")
    result = tools.run_freeze_card(SAM, "session")
    assert result["ticket_number"] == 1
    assert tickets() == [(SAM, "fraud", "session")]


def test_zero_still_opens_a_fraud_ticket(monkeypatch):
    type_answers(monkeypatch, "0")
    result = tools.run_freeze_card(SAM, "session")
    assert statuses(SAM) == {"4821": "active"}
    assert result["ticket_number"] == 1
    assert tickets() == [(SAM, "fraud", "session")]


def test_no_active_cards_freezes_nothing(monkeypatch):
    type_answers(monkeypatch, "1")
    tools.run_freeze_card(SAM, "session")
    result = tools.run_freeze_card(SAM, "session")
    assert "error" in result
    assert len(tickets()) == 1


def test_report_card_problem_opens_ticket_and_freezes_nothing():
    result = tools.report_card_problem(SAM, "session")
    assert result["ticket_number"] == 1
    assert statuses(SAM) == {"4821": "active"}
    assert tickets() == [(SAM, "fraud", "session")]
