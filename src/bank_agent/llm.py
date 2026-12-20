import boto3

from bank_agent.prompts import SYSTEM_PROMPT

REGION = "us-east-2"
MODEL_ID = "us.amazon.nova-2-lite-v1:0"
client = boto3.client("bedrock-runtime", region_name=REGION)
MAX_ROUNDS = 5

def chat(messages:list[dict]) -> str:
    response = client.converse(
        modelId= MODEL_ID,
        messages=messages,
        system=[{"text": SYSTEM_PROMPT}],

    )
    return response["output"]["message"]["content"][0]["text"].strip()


def chat_with_tools(messages: list[dict], tools: dict, run) -> str:
    messages = list(messages)
    for _ in range(MAX_ROUNDS):
        response = client.converse(
            modelId=MODEL_ID,
            messages=messages,
            system=[{"text": SYSTEM_PROMPT}],
            toolConfig=tools,
        )
        message = response["output"]["message"]
        if response["stopReason"] != "tool_use":
            return "".join(block.get("text", "") for block in message["content"]).strip()

        messages.append(message)
        results = []
        for block in message["content"]:
            if "toolUse" in block:
                request = block["toolUse"]
                output = run(request["name"], request["input"])
                results.append(
                    {
                        "toolResult": {
                            "toolUseId": request["toolUseId"],
                            "content": [{"json": output}],
                        }
                    }
                )
        messages.append({"role": "user", "content": results})
    return "Sorry, I couldn't complete that. Please contact the bank."