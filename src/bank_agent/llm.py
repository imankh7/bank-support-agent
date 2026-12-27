import boto3

from bank_agent.config import GUARDRAIL_ID, GUARDRAIL_VERSION, REGION
from bank_agent.prompts import SYSTEM_PROMPT
from bank_agent.tracing import observe

MODEL_ID = "us.amazon.nova-2-lite-v1:0"
client = boto3.client("bedrock-runtime", region_name=REGION)
MAX_ROUNDS = 5

GUARDRAIL = {
    "guardrailIdentifier": GUARDRAIL_ID,
    "guardrailVersion": GUARDRAIL_VERSION,
    "trace": "enabled",
}


def converse(name: str, **kwargs) -> dict:
    with observe(
        name,
        as_type="generation",
        model=kwargs["modelId"],
        input=kwargs["messages"],
        model_parameters=kwargs.get("inferenceConfig"),
    ) as generation:
        response = client.converse(**kwargs)
        usage = response.get("usage", {})
        generation.update(
            output=response["output"]["message"],
            usage_details={
                "input": usage.get("inputTokens", 0),
                "output": usage.get("outputTokens", 0),
            },
            metadata={"stop_reason": response["stopReason"]},
        )
    return response


def apply_guardrail(name: str, **kwargs) -> dict:
    with observe(name, as_type="guardrail", input=kwargs["content"]) as observation:
        response = client.apply_guardrail(
            guardrailIdentifier=GUARDRAIL["guardrailIdentifier"],
            guardrailVersion=GUARDRAIL["guardrailVersion"],
            **kwargs,
        )
        observation.update(
            output=response["action"], metadata={"usage": response.get("usage", {})}
        )
    return response


def guardrail_reasons(trace: dict) -> list[str]:
    assessments = list(trace.get("inputAssessment", {}).values())
    for items in trace.get("outputAssessments", {}).values():
        assessments += items
    found = []
    for a in assessments:
        found += [t["name"] for t in a.get("topicPolicy", {}).get("topics", [])]
        found += [f["type"] for f in a.get("contentPolicy", {}).get("filters", [])]
        found += [
            p["type"]
            for p in a.get("sensitiveInformationPolicy", {}).get("piiEntities", [])
        ]
    return found


def log_guardrail(response: dict) -> None:
    if response["stopReason"] == "guardrail_intervened":
        reasons = guardrail_reasons(response.get("trace", {}).get("guardrail", {}))
        print(f"[Guardrail] stepped in: {', '.join(reasons)}")


def is_blocked_input(text: str) -> bool:
    response = apply_guardrail(
        "input_guardrail",
        source="INPUT",
        content=[{"text": {"text": text}}],
    )
    if response["action"] != "GUARDRAIL_INTERVENED":
        return False
    reasons = guardrail_reasons(
        {"inputAssessment": dict(enumerate(response["assessments"]))}
    )
    print(f"[Guardrail] stepped in: {', '.join(reasons)}")
    return True


def check_grounding(passages: str, question: str, reply: str) -> dict:
    response = apply_guardrail(
        "grounding_guardrail",
        source="OUTPUT",
        content=[
            {"text": {"text": passages, "qualifiers": ["grounding_source"]}},
            {"text": {"text": question, "qualifiers": ["query"]}},
            {"text": {"text": reply, "qualifiers": ["guard_content"]}},
        ],
    )
    scores = {
        f["type"]: f["score"]
        for a in response["assessments"]
        for f in a.get("contextualGroundingPolicy", {}).get("filters", [])
    }
    print(
        f"[Guardrail] grounding {scores.get('GROUNDING', 0):.2f}, relevance {scores.get('RELEVANCE', 0):.2f}"
    )
    return scores


def chat(messages: list[dict]) -> str:
    response = converse(
        "reply",
        modelId=MODEL_ID,
        messages=messages,
        system=[{"text": SYSTEM_PROMPT}],
        guardrailConfig=GUARDRAIL,
    )
    log_guardrail(response)
    return response["output"]["message"]["content"][0]["text"].strip()


def chat_with_tools(
    messages: list[dict], tools: dict, run, force_first: bool = False
) -> str:
    messages = list(messages)
    for round_number in range(MAX_ROUNDS):
        config = tools
        # forcing a tool call first means the model can't claim a ticket it never made
        if force_first and round_number == 0:
            config = {**tools, "toolChoice": {"any": {}}}
        response = converse(
            "reply_with_tools",
            modelId=MODEL_ID,
            messages=messages,
            system=[{"text": SYSTEM_PROMPT}],
            toolConfig=config,
            guardrailConfig=GUARDRAIL,
        )
        log_guardrail(response)
        message = response["output"]["message"]
        if response["stopReason"] != "tool_use":
            return "".join(
                block.get("text", "") for block in message["content"]
            ).strip()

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
