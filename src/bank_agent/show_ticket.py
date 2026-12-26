import sys
from contextlib import closing

from bank_agent.database import connect, get_messages


def main() -> None:
    with closing(connect()) as db:
        ticket = db.execute(
            "SELECT * FROM tickets WHERE id = ?", (sys.argv[1],)
        ).fetchone()
    if ticket is None:
        print("No ticket with that number.")
        return
    for key in ticket.keys():  # noqa: SIM118 - iterating a sqlite3.Row gives values, not keys
        print(f"{key}: {ticket[key]}")
    print("\nConversation")
    for message in get_messages(ticket["session_id"]):
        print(f"{message['role']}: {message['text']}")


if __name__ == "__main__":
    main()
