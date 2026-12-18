import boto3

from bank_agent.prompts import SYSTEM_PROMPT

REGION = "us-east-2"
MODEL_ID = "us.amazon.nova-2-lite-v1:0"
client = boto3.client("bedrock-runtime", region_name=REGION)


def chat(message: str) -> str:
    text_block = {"text": message}
    user_message = {"role": "user", "content": [text_block]}
    messages = [user_message]
    response = client.converse(modelId=MODEL_ID, messages=messages, system=[{"text": SYSTEM_PROMPT}])
    return response["output"]["message"]["content"][0]["text"].strip()
