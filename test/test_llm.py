from bank_agent import llm

TOOLS = {"tools": []}


def fake_converse(monkeypatch):
    calls = []
    replies = [
        {
            "stopReason": "tool_use",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "toolUse": {
                                "toolUseId": "t1",
                                "name": "create_support_ticket",
                                "input": {},
                            }
                        }
                    ],
                }
            },
        },
        {
            "stopReason": "end_turn",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Ticket 1 created."}],
                }
            },
        },
    ]
    monkeypatch.setattr(
        llm.client, "converse", lambda **kw: calls.append(kw) or replies[len(calls) - 1]
    )
    return calls


def test_force_first_only_forces_the_first_turn(monkeypatch):
    calls = fake_converse(monkeypatch)
    reply = llm.chat_with_tools(
        [], TOOLS, lambda name, inputs: {"ticket_number": 1}, force_first=True
    )
    assert reply == "Ticket 1 created."
    assert calls[0]["toolConfig"]["toolChoice"] == {"any": {}}
    assert "toolChoice" not in calls[1]["toolConfig"]


def test_without_force_the_model_chooses(monkeypatch):
    calls = fake_converse(monkeypatch)
    llm.chat_with_tools([], TOOLS, lambda name, inputs: {"ticket_number": 1})
    assert "toolChoice" not in calls[0]["toolConfig"]
