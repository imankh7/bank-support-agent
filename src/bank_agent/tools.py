from bank_agent.database import create_ticket, freeze_card, get_cards

CATEGORIES = [
    "fraud",
    "complaint",
    "financial_hardship",
    "account_service",
    "special_support",
    "investment",
    "other",
]

TOOLS = {
    "tools": [
        {
            "toolSpec": {
                "name": "create_support_ticket",
                "description": "Create a ticket so a human advisor can follow up with the customer.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "category": {"type": "string", "enum": CATEGORIES},
                            "summary": {
                                "type": "string",
                                "description": "One sentence describing what the customer needs.",
                            },
                        },
                        "required": ["category", "summary"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "freeze_card",
                "description": (
                    "Freeze a card that is lost, stolen or used by someone else. "
                    "The app shows the customer their cards, and they choose which one to freeze or cancel."
                    "A fraud ticket is opened automatically, so don't create another ticket for the same card."

                ),
                "inputSchema": {"json": {"type": "object", "properties": {}}},
            }
        },
    ]
}


def choose_card(cards: list[dict]) -> dict | None:
    print("Which card do you want to freeze?")
    for number, card in enumerate(cards, start=1):
        print(f"  {number}. {card['type'].capitalize()} card ending in {card['last4']}")
    print("  0. Don't freeze a card")
    while True:
        choice = input("Number: ").strip()
        if choice == "0":
            return None
        if choice in [str(number) for number in range(1, len(cards) + 1)]:
            return cards[int(choice) - 1]


def run_freeze_card(customer_id: int, session_id: str) -> dict:
    active = [card for card in get_cards(customer_id) if card["status"] == "active"]
    if not active:
        return {"error": "This customer has no active cards to freeze."}
    card = choose_card(active)
    if card is None:
        number = create_ticket(
            customer_id, session_id, "fraud", "Customer reported a lost or stolen card but chose not to freeze it."
        )
        print(f"[Bank system] Ticket {number} created.")
        return {
            "result": f"The customer chose not to freeze a card. Nothing was frozen. Fraud ticket {number} was opened so an advisor can follow up.",
            "ticket_number": number,
        }
    if not freeze_card(customer_id, card["last4"]):
        return {"error": "The card could not be frozen."}
    name = f"{card['type'].capitalize()} card ending in {card['last4']}"
    print(f"[Bank system] {name} frozen.")
    number = create_ticket(customer_id, session_id, "fraud", f"{name} reported lost or stolen and frozen.")
    print(f"[Bank system] Ticket {number} created.")
    return {
        "result": f"The {name.lower()} is now frozen. Fraud ticket {number} was opened for a human advisor.",
        "ticket_number": number,
    }


def report_card_problem(customer_id: int, session_id: str) -> dict:
    """For the web chat, which can't show the card menu: open a fraud ticket so an advisor freezes the card."""
    number = create_ticket(
        customer_id,
        session_id,
        "fraud",
        "Customer reported a lost, stolen or misused card in the web chat. No card was frozen yet.",
    )
    print(f"[Bank system] Ticket {number} created.")
    return {
        "result": f"No card was frozen yet. Fraud ticket {number} was opened so an advisor can freeze the card and follow up.",
        "ticket_number": number,
    }


def run_tool(name: str, inputs: dict, customer_id: int, session_id: str) -> dict:
    if name == "freeze_card":
        return run_freeze_card(customer_id, session_id)
    if name == "create_support_ticket":
        category = inputs.get("category")
        summary = str(inputs.get("summary", "")).strip()
        if category not in CATEGORIES or not summary:
            return {"error": "A valid category and a summary are required."}
        number = create_ticket(customer_id, session_id, category, summary)
        print(f"[Bank system] Ticket {number} created.")
        return {"ticket_number": number}
    return {"error": f"Unknown tool: {name}"}
