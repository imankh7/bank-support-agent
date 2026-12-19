from bank_agent import make_message
from bank_agent.llm import chat
from bank_agent.rag import search


def build_prompt(question: str, passages: list[dict]) -> str:
    context = "No relevant passages found."
    if passages:
        context = "\n\n".join(
            f"[{number}] {p['text']}" for number, p in enumerate(passages, start=1)
        )
    return f"<passages>\n{context}\n</passages>\n\nCustomer question: {question}"


def answer(history: list[dict], question: str) -> tuple[str, dict]:
    passages = search(question)
    if not passages and history:
        previous = history[-2]["content"][0]["text"]
        passages = search(f"{previous} {question}")
    prompt = build_prompt(question, passages)
    reply = chat(history + [make_message("user", prompt)])
    sources = {
        p["url"]: p["title"]
        for number, p in enumerate(passages, start=1)
        if f"[{number}]" in reply
    }
    return reply, sources