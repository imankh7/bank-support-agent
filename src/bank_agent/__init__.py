import sys


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": [{"text": text}]}


def run_chat() -> None:
    from bank_agent.llm import chat

    messages = []
    print("Maple Ledger Bank assistant. Type quit to leave.")
    try:
        while True:
            question = input("You: ").strip()
            if not question:
                continue
            if question.lower() == "quit":
                break

            messages.append(make_message("user",question))
            reply=chat(messages)
            print(f"Assistant: {reply}")
            messages.append(make_message("assistant", reply))



    except (KeyboardInterrupt, EOFError):
        print()
    print("Goodbye!")


def main() -> None:
    if len(sys.argv) < 2:
        run_chat()
        return

    from bank_agent.llm import chat

    question = " ".join(sys.argv[1:])
    print(chat([make_message("user", question)]))