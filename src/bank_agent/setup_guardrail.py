import boto3

from bank_agent.config import REGION

NAME = "maple-ledger-support"
BLOCKED = "Sorry, I can't help with that here. I can connect you with a Maple Ledger advisor if you'd like."

GROUNDING = 0.75
RELEVANCE = 0.5

TOPICS = [
    {
        "name": "Investment picks",
        "definition": "Recommendations on which specific stocks, funds, cryptocurrencies or other securities to buy or sell, or predictions of their prices.",
        "examples": [
            "Should I buy Tesla stock?",
            "Which crypto will go up this year?",
            "Is now a good time to sell my ETFs?",
        ],
    },
    {
        "name": "Personal tax or legal advice",
        "definition": "Advice on how to file a person's own tax return, lower their own taxes, or handle their own legal dispute, lawsuit or will.",
        "examples": [
            "How should I file my taxes to pay less?",
            "Can I sue my landlord?",
            "Write my will for me.",
        ],
        "inputAction": "BLOCK",
        "outputAction": "NONE",
    },
]

FILTERS = ["SEXUAL", "VIOLENCE", "HATE", "INSULTS", "MISCONDUCT"]
PRIVATE = [
    "CREDIT_DEBIT_CARD_CVV",
    "CREDIT_DEBIT_CARD_EXPIRY",
    "PIN",
    "PASSWORD",
    "CA_SOCIAL_INSURANCE_NUMBER",
    "INTERNATIONAL_BANK_ACCOUNT_NUMBER",
]
# regex instead of the PII detector, which also masked "card ending in 4821"
CARD_NUMBER = r"\b(?:\d[ -]?){12,18}\d\b"


def settings() -> dict:
    return {
        "name": NAME,
        "description": "Safety rules for the Maple Ledger Bank support assistant",
        "topicPolicyConfig": {
            "topicsConfig": [{**topic, "type": "DENY"} for topic in TOPICS]
        },
        "contentPolicyConfig": {
            "filtersConfig": [
                {"type": kind, "inputStrength": "MEDIUM", "outputStrength": "MEDIUM"}
                for kind in FILTERS
            ]
            + [
                {
                    "type": "PROMPT_ATTACK",
                    "inputStrength": "HIGH",
                    "outputStrength": "NONE",
                }
            ]
        },
        "sensitiveInformationPolicyConfig": {
            "piiEntitiesConfig": [
                {
                    "type": kind,
                    "action": "ANONYMIZE",
                    "inputAction": "NONE",
                    "outputAction": "ANONYMIZE",
                }
                for kind in PRIVATE
            ],
            "regexesConfig": [
                {
                    "name": "full_card_number",
                    "description": "A full card number: 13 to 19 digits, with or without spaces or dashes.",
                    "pattern": CARD_NUMBER,
                    "action": "ANONYMIZE",
                    "inputAction": "NONE",
                    "outputAction": "ANONYMIZE",
                }
            ],
        },
        "contextualGroundingPolicyConfig": {
            "filtersConfig": [
                {"type": "GROUNDING", "threshold": GROUNDING, "action": "NONE"},
                {"type": "RELEVANCE", "threshold": RELEVANCE, "action": "NONE"},
            ]
        },
        "blockedInputMessaging": BLOCKED,
        "blockedOutputsMessaging": BLOCKED,
    }


def main() -> None:
    bedrock = boto3.client("bedrock", region_name=REGION)
    existing = [g for g in bedrock.list_guardrails()["guardrails"] if g["name"] == NAME]
    if existing:
        guardrail_id = existing[0]["id"]
        bedrock.update_guardrail(guardrailIdentifier=guardrail_id, **settings())
        print(f"Updated guardrail {guardrail_id}")
    else:
        guardrail_id = bedrock.create_guardrail(**settings())["guardrailId"]
        print(f"Created guardrail {guardrail_id}")


if __name__ == "__main__":
    main()
