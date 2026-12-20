from bank_agent import make_message
from bank_agent.llm import MODEL_ID, client

ROUTES = ["direct", "retrieve", "escalate"]

ROUTER_PROMPT = """
You route messages for a bank's support assistant. Choose one route for the customer's latest message.
* direct: greetings, thanks, small talk, questions about this chat, or anything not about banking.
* retrieve: general questions about banking, products, fees, rights or fraud prevention, including how something works.
* escalate: the customer needs a human. This includes fraud or a lost or stolen card, a formal complaint, asking for a person, serious financial distress, wanting an account opened or another service done, personal investment advice, or special support (accessibility needs, a death in the family, a vulnerable customer).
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
    response = client.converse(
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