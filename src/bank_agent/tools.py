from bank_agent.mcp_client import call_tool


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


def open_fraud_ticket(customer_id: int, session_id: str, summary: str) -> dict:
    return call_tool(
        "create_support_ticket",
        {
            "customer_id": customer_id,
            "session_id": session_id,
            "category": "fraud",
            "summary": summary,
        },
    )


def run_freeze_card(customer_id: int, session_id: str) -> dict:
    cards = call_tool("get_cards", {"customer_id": customer_id})
    active = [card for card in cards if card["status"] == "active"]
    if not active:
        return {"error": "This customer has no active cards to freeze."}
    card = choose_card(active)
    if card is None:
        ticket = open_fraud_ticket(
            customer_id,
            session_id,
            "Customer reported a lost or stolen card but chose not to freeze it.",
        )
        if "error" in ticket:
            return ticket
        number = ticket["ticket_number"]
        print(f"[Bank system] Ticket {number} created.")
        return {
            "result": f"The customer chose not to freeze a card. Nothing was frozen. Fraud ticket {number} was opened so an advisor can follow up.",
            "ticket_number": number,
        }
    result = call_tool(
        "freeze_card",
        {"customer_id": customer_id, "session_id": session_id, "last4": card["last4"]},
    )
    if "error" not in result:
        print(f"[Bank system] {result['result']}")
    return result


def report_card_problem(customer_id: int, session_id: str) -> dict:
    ticket = open_fraud_ticket(
        customer_id,
        session_id,
        "Customer reported a lost, stolen or misused card in the web chat. No card was frozen yet.",
    )
    if "error" in ticket:
        return ticket
    number = ticket["ticket_number"]
    print(f"[Bank system] Ticket {number} created.")
    return {
        "result": f"No card was frozen yet. Fraud ticket {number} was opened so an advisor can freeze the card and follow up.",
        "ticket_number": number,
    }
