import logging
import sys

from mcp.server.mcpserver import MCPServer

from bank_agent import database
from bank_agent.tools import CATEGORIES

# stdout carries the MCP messages, so logs go to stderr
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
log = logging.getLogger("bank_mcp")

mcp = MCPServer("maple-ledger-bank")


@mcp.tool()
def get_cards(customer_id: int) -> list[dict]:
    """List the customer's cards with their type, last four digits and status."""
    return database.get_cards(customer_id)


@mcp.tool()
def create_support_ticket(
    customer_id: int, session_id: str, category: str, summary: str
) -> dict:
    """Create a ticket so a human advisor can follow up with the customer.

    category is one of: fraud, complaint, financial_hardship, account_service,
    special_support, investment, other. summary is one sentence describing
    what the customer needs.
    """
    summary = summary.strip()
    if category not in CATEGORIES or not summary:
        return {"error": "A valid category and a summary are required."}
    number = database.create_ticket(customer_id, session_id, category, summary)
    log.info("Ticket %s created", number)
    return {"result": f"Ticket {number} was created.", "ticket_number": number}


@mcp.tool()
def freeze_card(customer_id: int, session_id: str, last4: str) -> dict:
    """Freeze the customer's active card with these last four digits.

    Use it when a card is lost, stolen or used by someone else. A fraud ticket
    is opened automatically, so don't create another ticket for the same card.
    """
    card = next(
        (c for c in database.get_cards(customer_id) if c["last4"] == last4), None
    )
    if card is None:
        return {"error": f"This customer has no card ending in {last4}."}
    if card["status"] != "active":
        return {"error": f"The card ending in {last4} is already {card['status']}."}
    if not database.freeze_card(customer_id, last4):
        return {"error": "The card could not be frozen."}
    name = f"{card['type'].capitalize()} card ending in {last4}"
    number = database.create_ticket(
        customer_id, session_id, "fraud", f"{name} reported lost or stolen and frozen."
    )
    log.info("%s frozen, ticket %s created", name, number)
    return {
        "result": f"The {name.lower()} is now frozen. Fraud ticket {number} was opened for a human advisor.",
        "ticket_number": number,
    }


def main() -> None:
    database.setup()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
