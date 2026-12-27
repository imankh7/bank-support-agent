import sys
from uuid import uuid4

from bank_agent.tracing import flush


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": [{"text": text}]}


def print_reply(reply: str, sources: dict) -> None:
    print(f"Assistant: {reply}")
    for url, title in sources.items():
        print(f"  Source: {title} - {url}")


def choose_customer() -> int:
    from bank_agent.database import CUSTOMERS, setup

    setup()
    names = {str(number): name for number, name in CUSTOMERS}
    for number, name in names.items():
        print(f"{number}. {name}")
    while True:
        choice = input("Log in as customer number: ").strip()
        if choice in names:
            print(f"Logged in as {names[choice]}.")
            return int(choice)


def save_session_summary(session_id: str) -> None:
    from bank_agent.database import get_messages, save_summary
    from bank_agent.memory import summarize

    messages = get_messages(session_id)
    if not messages:
        return
    try:
        save_summary(session_id, summarize(messages))
    except Exception as error:  # noqa: BLE001 - a failed summary shouldn't crash the exit
        print(f"Could not save a summary: {error}")


def run_chat() -> None:
    from bank_agent.answer import answer
    from bank_agent.database import get_last_summary, save_message, start_session
    from bank_agent.timing import log_latency

    messages = []
    session_id = str(uuid4())
    print("Maple Ledger Bank assistant. Type quit to leave.")
    try:
        customer_id = choose_customer()
        last_summary = get_last_summary(customer_id)
        start_session(customer_id, session_id)
        while True:
            question = input("You: ").strip()
            if not question:
                continue
            if question.lower() == "quit":
                break

            reply, sources, info = answer(
                messages, question, customer_id, session_id, last_summary
            )
            log_latency(info)
            print_reply(reply, sources)
            messages.append(make_message("user", question))
            messages.append(make_message("assistant", reply))
            save_message(session_id, "user", question)
            save_message(session_id, "assistant", reply)
    except (KeyboardInterrupt, EOFError):
        print()
    save_session_summary(session_id)
    flush()
    print("Goodbye!")


def main() -> None:
    if len(sys.argv) < 2:
        run_chat()
        return

    from bank_agent.answer import answer

    question = " ".join(sys.argv[1:])
    reply, sources, _ = answer([], question, choose_customer(), str(uuid4()))
    print_reply(reply, sources)
    flush()
