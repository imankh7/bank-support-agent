from bank_agent.answer import build_message


def test_question_is_the_only_guarded_block():
    message = build_message("<passages>\nabc\n</passages>", "What is a TFSA?")
    assert message["role"] == "user"
    first, second = message["content"]
    assert "abc" in first["text"]
    assert second == {
        "guardContent": {
            "text": {"text": "What is a TFSA?", "qualifiers": ["guard_content"]}
        }
    }
