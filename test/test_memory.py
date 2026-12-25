import pytest

from bank_agent import database

SAM, PRIYA = 1, 2


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.setup()


def test_messages_are_saved_in_order():
    database.start_session(SAM, "a")
    database.save_message("a", "user", "What is a TFSA?")
    database.save_message("a", "assistant", "A savings account.")
    assert [m["role"] for m in database.get_messages("a")] == ["user", "assistant"]


def test_private_data_is_hidden_everywhere():
    database.start_session(SAM, "a")
    database.save_message("a", "user", "My PIN is 4432")
    database.save_summary("a", "The customer said their PIN is 4432")
    database.create_ticket(SAM, "a", "fraud", "Customer shared PIN 4432")
    with database.connect() as db:
        ticket = db.execute("SELECT summary FROM tickets").fetchone()["summary"]
    assert "4432" not in database.get_messages("a")[0]["text"]
    assert "4432" not in database.get_last_summary(SAM)
    assert "4432" not in ticket


def test_first_session_has_no_summary():
    assert database.get_last_summary(SAM) is None


def test_latest_available_summary_is_used():
    for session_id in ("a", "b", "c"):
        database.start_session(SAM, session_id)
    database.save_summary("a", "Old")
    database.save_summary("b", "New")
    assert database.get_last_summary(SAM) == "New"


def test_customers_never_see_each_others_summary():
    database.start_session(PRIYA, "p")
    database.save_summary("p", "Priya asked about fraud")
    assert database.get_last_summary(SAM) is None
