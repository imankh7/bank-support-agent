import os

REGION = os.environ.get("BANK_REGION", "us-east-2")
GUARDRAIL_ID = os.environ.get("BANK_GUARDRAIL_ID", "iiempjk0fehj")
GUARDRAIL_VERSION = os.environ.get("BANK_GUARDRAIL_VERSION", "3")

# USD per million tokens for the us. profiles; check aws.amazon.com/bedrock/pricing
TOKEN_PRICES = {
    "us.amazon.nova-2-lite-v1:0": {"input": 0.33, "output": 2.75},
    "amazon.titan-embed-text-v2:0": {"input": 0.02, "output": 0.0},
}

# USD per 1,000 text units; regex sensitive-info filters are free
GUARDRAIL_PRICES = {
    "topicPolicyUnits": 0.15,
    "contentPolicyUnits": 0.15,
    "contextualGroundingPolicyUnits": 0.10,
    "sensitiveInformationPolicyUnits": 0.10,
}
