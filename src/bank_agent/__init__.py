import sys


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: uv run bank-agent "your question"')
        return

    from bank_agent.llm import chat

    question = " ".join(sys.argv[1:])
    print(chat(question))