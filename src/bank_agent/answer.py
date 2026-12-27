from bank_agent.cost import meter
from bank_agent.database import get_cards
from bank_agent.llm import chat, chat_with_tools, check_grounding, is_blocked_input
from bank_agent.mcp_client import tool_config, tool_runner
from bank_agent.rag import search
from bank_agent.router import choose_route
from bank_agent.setup_guardrail import BLOCKED
from bank_agent.timing import timed
from bank_agent.tools import report_card_problem, run_freeze_card
from bank_agent.tracing import trace

MODEL_TOOLS = ["create_support_ticket"]
HANDOFF_NOTE = "Note: this customer needs a human advisor."
CARD_NOTE = (
    "Note: the bank system already handled this card report. Tell the customer the result below, "
    "including any ticket number, then give useful steps from the passages. Don't promise any other action."
)


def format_passages(passages: list[dict]) -> str:
    if not passages:
        return "No relevant passages found."
    return "\n\n".join(
        f"[{number}] {p['text']}" for number, p in enumerate(passages, start=1)
    )


def build_prompt(passages_text: str, route: str, last_summary: str | None) -> str:
    prompt = f"<passages>\n{passages_text}\n</passages>\n\n"
    if last_summary:
        prompt += f"<last_session>\n{last_summary}\n</last_session>\n\n"
    if route == "escalate":
        prompt += f"{HANDOFF_NOTE}\n\n"
    return prompt


def build_message(context: str, question: str) -> dict:
    return {
        "role": "user",
        "content": [
            {"text": f"{context}Customer question: "},
            {
                "guardContent": {
                    "text": {"text": question, "qualifiers": ["guard_content"]}
                }
            },
        ],
    }


def needs_search(route: str, question: str) -> bool:
    if route == "direct":
        return False
    if route == "escalate" and len(question.split()) <= 2:  # noqa: SIM103
        return False
    return True


def find_passages(history: list[dict], question: str) -> list[dict]:
    passages = search(question)
    if not passages and history:
        previous = history[-2]["content"][0]["text"]
        passages = search(f"{previous} {question}")
    return passages


def describe_cards(customer_id: int) -> str:
    cards = [
        f"{c['type']} ending in {c['last4']} ({c['status']})"
        for c in get_cards(customer_id)
    ]
    return "Customer's cards: " + ", ".join(cards)


def answer(
    history: list[dict],
    question: str,
    customer_id: int,
    session_id: str,
    last_summary: str | None = None,
    card_menu: bool = True,
) -> tuple[str, dict, dict]:
    with trace("answer", question, customer_id, session_id) as root, meter() as spent:
        reply, sources, info = answer_steps(
            history, question, customer_id, session_id, last_summary, card_menu
        )
        info["cost"] = spent.total
        root.update(
            output=reply, metadata={"route": info["route"], "cost_usd": info["cost"]}
        )
    return reply, sources, info


def answer_steps(
    history: list[dict],
    question: str,
    customer_id: int,
    session_id: str,
    last_summary: str | None,
    card_menu: bool,
) -> tuple[str, dict, dict]:
    steps = {}
    with timed(steps, "router"):
        route = choose_route(history, question)
    with timed(steps, "search"):
        passages = (
            find_passages(history, question) if needs_search(route, question) else []
        )
    passages_text = format_passages(passages)
    context = build_prompt(passages_text, route, last_summary)
    grounding = None

    if route == "card_problem":
        # code acts before any model call here, so check the input first
        with timed(steps, "input_check"):
            blocked = is_blocked_input(question)
        if blocked:
            reply = BLOCKED
        else:
            with timed(steps, "freeze"):
                if card_menu:
                    result = run_freeze_card(customer_id, session_id)
                else:
                    result = report_card_problem(customer_id, session_id)
            outcome = result.get("result") or result.get("error")
            context += f"{CARD_NOTE}\nBank system result: {outcome}\n\n"
            with timed(steps, "model"):
                reply = chat(history + [build_message(context, question)])
    elif route == "escalate":
        context += f"{describe_cards(customer_id)}\n\n"
        with timed(steps, "tools"):
            tools = tool_config(MODEL_TOOLS)
        with timed(steps, "model"):
            reply = chat_with_tools(
                history + [build_message(context, question)],
                tools,
                tool_runner(MODEL_TOOLS, customer_id, session_id),
                force_first=True,
            )
    else:
        with timed(steps, "model"):
            reply = chat(history + [build_message(context, question)])
        if route == "retrieve" and passages and reply != BLOCKED:
            with timed(steps, "grounding"):
                grounding = check_grounding(passages_text, question, reply)

    sources = {
        p["url"]: p["title"]
        for number, p in enumerate(passages, start=1)
        if f"[{number}]" in reply
    }
    info = {
        "route": route,
        "steps": steps,
        "passages": passages,
        "grounding": grounding,
    }
    return reply, sources, info
