from bank_agent import make_message
from bank_agent.database import get_cards
from bank_agent.llm import chat, chat_with_tools
from bank_agent.rag import search
from bank_agent.router import choose_route
from bank_agent.tools import TOOLS, run_tool

HANDOFF_NOTE = "Note: this customer needs a human advisor."


def build_prompt(
    question: str, passages: list[dict], route: str, last_summary: str | None
) -> str:
    context = "No relevant passages found."
    if passages:
        context = "\n\n".join(
            f"[{number}] {p['text']}" for number, p in enumerate(passages, start=1)
        )
    prompt = f"<passages>\n{context}\n</passages>\n\n"
    if last_summary:
        prompt += f"<last_session>\n{last_summary}\n</last_session>\n\n"
    prompt += f"Customer question: {question}"
    if route == "escalate":
        prompt += f"\n\n{HANDOFF_NOTE}"
    return prompt


def find_passages(history: list[dict], question: str) -> list[dict]:
    passages = search(question)
    if not passages and history:
        previous = history[-2]["content"][0]["text"]
        passages = search(f"{previous} {question}")
    return passages


def describe_cards(customer_id: int) -> str:
    cards = [f"{c['type']} ending in {c['last4']} ({c['status']})" for c in get_cards(customer_id)]
    return "Customer's cards: " + ", ".join(cards)


def answer(
    history: list[dict],
    question: str,
    customer_id: int,
    session_id: str,
    last_summary: str | None = None,
) -> tuple[str, dict]:
    route = choose_route(history, question)
    passages = [] if route == "direct" else find_passages(history, question)
    prompt = build_prompt(question, passages, route, last_summary)

    if route == "escalate":
        prompt += f"\n{describe_cards(customer_id)}"

        def run(name: str, inputs: dict) -> dict:
            return run_tool(name, inputs, customer_id, session_id)

        reply = chat_with_tools(history + [make_message("user", prompt)], TOOLS, run)
    else:
        reply = chat(history + [make_message("user", prompt)])

    sources = {
        p["url"]: p["title"]
        for number, p in enumerate(passages, start=1)
        if f"[{number}]" in reply
    }
    return reply, sources
