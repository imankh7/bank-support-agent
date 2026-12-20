from bank_agent import make_message
from bank_agent.llm import chat
from bank_agent.rag import search
from bank_agent.router import choose_route

HANDOFF_NOTE = "Note: this customer needs a human advisor."


def build_prompt(question: str, passages: list[dict], route: str) -> str:
    context = "No relevant passages found."
    if passages:
        context = "\n\n".join(
            f"[{number}] {p['text']}" for number, p in enumerate(passages, start=1)
        )
    prompt = f"<passages>\n{context}\n</passages>\n\nCustomer question: {question}"
    if route == "escalate":
        prompt += f"\n\n{HANDOFF_NOTE}"
    return prompt


def find_passages(history: list[dict], question: str) -> list[dict]:
    passages = search(question)
    if not passages and history:
        previous = history[-2]["content"][0]["text"]
        passages = search(f"{previous} {question}")
    return passages


def answer(history: list[dict], question: str) -> tuple[str, dict]:
    route = choose_route(history, question)
    print(f"[debug] route: {route}")
    passages = [] if route == "direct" else find_passages(history, question)
    prompt = build_prompt(question, passages, route)
    reply = chat(history + [make_message("user", prompt)])
    sources = {
        p["url"]: p["title"]
        for number, p in enumerate(passages, start=1)
        if f"[{number}]" in reply
    }
    return reply, sources