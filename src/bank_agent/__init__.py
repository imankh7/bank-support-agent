import sys


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": [{"text": text}]}

def print_reply(reply: str, sources: dict) -> None:
    print(f"Assistant: {reply}")
    for url, title in sources.items():
        print(f"  Source: {title} - {url}")

def run_chat() -> None:
    from bank_agent.answer import answer

    messages = []
    print("Maple Ledger Bank assistant. Type quit to leave.")
    try:
        while True:
            question = input("You: ").strip()
            if not question:
                continue
            if question.lower() == "quit":
                break

            reply, sources = answer(messages, question)
            print_reply(reply, sources)
            messages.append(make_message("user", question))
            messages.append(make_message("assistant", reply))
            


    except (KeyboardInterrupt, EOFError):
        print()
    print("Goodbye!")


def main() -> None:
    if len(sys.argv) < 2:
        run_chat()
        return

    from bank_agent.answer import answer

    question = " ".join(sys.argv[1:])
    print_reply(*answer([], question))
    