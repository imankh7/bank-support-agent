import boto3

REGION = "us-east-2"
MODEL_ID = "us.meta.llama3-1-8b-instruct-v1:0"
client = boto3.client("bedrock-runtime", region_name=REGION)


def chat(message: str) -> str:
    text_block = {"text": message}
    user_message = {"role": "user", "content": [text_block]}
    messages = [user_message]
    response = client.converse(modelId=MODEL_ID, messages=messages)
    return response["output"]["message"]["content"][0]["text"].strip()
