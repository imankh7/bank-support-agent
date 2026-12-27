from bank_agent import make_message
from bank_agent.llm import MODEL_ID, converse

ROUTES = ["direct", "retrieve", "escalate", "card_problem"]

ROUTER_PROMPT = """
You route messages for a bank's support assistant. Choose one route for the customer's latest message.
* direct: greetings, thanks, small talk, questions about this chat, or anything not about banking.
* retrieve: general questions about banking, products, fees, rights or fraud prevention, including how something works.
* card_problem: the customer says their own card is lost, stolen, cloned or being used by someone else ("my card", "I lost my wallet", "someone is using my card").
* escalate: the customer needs a human. This includes other fraud on their account (a charge they didn't make, missing money, scams), a formal complaint, asking for a person in any way (even one word like "agent", "human" or "representative"), serious financial distress, wanting an account opened or another service done, personal investment advice, or special support (accessibility needs, a death in the family, a vulnerable customer).
* A card problem happening to the customer is card_problem. Other fraud happening to them, like a charge they want to dispute, is escalate ("how do I dispute a fraudulent charge?"). General questions about what anyone should do ("What should you do if a card is stolen?") are retrieve.
* If the customer asks how something works, choose retrieve. If they want it done, choose escalate. Examples: "How do I open an account?" is retrieve. "I want to open an account today" is escalate.
""".strip()

ROUTE_TOOL = {
    "tools": [
        {
            "toolSpec": {
                "name": "choose_route",
                "description": "Record the route for the customer's message.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {"route": {"type": "string", "enum": ROUTES}},
                        "required": ["route"],
                    }
                },
            }
        }
    ],
    "toolChoice": {"tool": {"name": "choose_route"}},
}


def choose_route(history: list[dict], question: str) -> str:
    response = converse(
        "route",
        modelId=MODEL_ID,
        system=[{"text": ROUTER_PROMPT}],
        messages=history[-2:] + [make_message("user", question)],
        toolConfig=ROUTE_TOOL,
        inferenceConfig={"temperature": 0, "maxTokens": 200},
    )
    for block in response["output"]["message"]["content"]:
        route = block.get("toolUse", {}).get("input", {}).get("route")
        if route in ROUTES:
            return route
    return "retrieve"
