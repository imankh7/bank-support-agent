import asyncio
import json
import os
import sys
from functools import cache

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

from bank_agent.tracing import observe

HIDDEN = ("customer_id", "session_id")


def server() -> StdioServerParameters:
    # the SDK passes only a few safe variables by default, and the server needs BANK_DB
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "bank_agent.mcp_server"],
        env=dict(os.environ),
    )


async def _list_tools() -> list:
    async with Client(server()) as client:
        return (await client.list_tools()).tools


async def _call_tool(name: str, arguments: dict):
    async with Client(server()) as client:
        return await client.call_tool(name, arguments)


@cache
def list_tools() -> list:
    return asyncio.run(_list_tools())


def call_tool(name: str, arguments: dict) -> dict | list:
    with observe(name, as_type="tool", input=arguments) as observation:
        output = read_result(asyncio.run(_call_tool(name, arguments)))
        observation.update(output=output)
    return output


def read_result(result) -> dict | list:
    if result.is_error:
        return {"error": result.content[0].text}
    if result.structured_content is not None:
        return result.structured_content.get("result", result.structured_content)
    return json.loads(result.content[0].text)


def to_bedrock(tool) -> dict:
    schema = tool.input_schema
    properties = {
        key: value
        for key, value in schema.get("properties", {}).items()
        if key not in HIDDEN
    }
    required = [key for key in schema.get("required", []) if key not in HIDDEN]
    return {
        "toolSpec": {
            "name": tool.name,
            "description": tool.description or "",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                }
            },
        }
    }


def tool_config(names: list[str]) -> dict:
    return {"tools": [to_bedrock(tool) for tool in list_tools() if tool.name in names]}


def tool_runner(names: list[str], customer_id: int, session_id: str):
    def run(name: str, inputs: dict) -> dict:
        if name not in names:
            return {"error": f"Unknown tool: {name}"}
        # host values go last, so the model can't pick another customer
        result = call_tool(
            name, {**inputs, "customer_id": customer_id, "session_id": session_id}
        )
        if "ticket_number" in result:
            print(f"[Bank system] Ticket {result['ticket_number']} created.")
        return result

    return run
