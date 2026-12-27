import pytest

from bank_agent import cost, llm

NOVA = "us.amazon.nova-2-lite-v1:0"


def test_token_cost_is_tokens_times_price_per_million():
    result = cost.token_cost(NOVA, {"input": 1_000_000, "output": 1_000_000})
    assert result["input"] == pytest.approx(0.33)
    assert result["output"] == pytest.approx(2.75)
    assert result["total"] == pytest.approx(3.08)


def test_unknown_model_costs_nothing():
    assert cost.token_cost("some-other-model", {"input": 500})["total"] == 0


def test_guardrail_cost_skips_free_regex_units():
    usage = {
        "topicPolicyUnits": 2,
        "contentPolicyUnits": 2,
        "sensitiveInformationPolicyUnits": 2,
        "sensitiveInformationPolicyFreeUnits": 2,
        "contextualGroundingPolicyUnits": 3,
    }
    assert cost.guardrail_cost(usage) == pytest.approx(
        (2 * 0.15 + 2 * 0.15 + 3 * 0.10) / 1000
    )


def test_converse_guardrail_usage_adds_input_and_output_checks():
    one = {"invocationMetrics": {"usage": {"topicPolicyUnits": 1}}}
    trace = {"inputAssessment": {"g": one}, "outputAssessments": {"g": [one, one]}}
    assert cost.converse_guardrail_usage(trace) == {"topicPolicyUnits": 3}


def test_meter_adds_up_only_inside_its_block():
    cost.add(1.0)
    with cost.meter() as spent:
        cost.add(0.25)
        cost.add(0.5)
    cost.add(1.0)
    assert spent.total == pytest.approx(0.75)


def test_converse_charges_tokens_and_its_guardrail(monkeypatch):
    usage = {"invocationMetrics": {"usage": {"contentPolicyUnits": 1}}}
    response = {
        "output": {"message": {"role": "assistant", "content": [{"text": "hi"}]}},
        "stopReason": "end_turn",
        "usage": {"inputTokens": 1000, "outputTokens": 100},
        "trace": {"guardrail": {"inputAssessment": {"g": usage}}},
    }
    monkeypatch.setattr(llm.client, "converse", lambda **kwargs: response)
    with cost.meter() as spent:
        llm.converse("reply", modelId=NOVA, messages=[])
    tokens = (1000 * 0.33 + 100 * 2.75) / 1_000_000
    assert spent.total == pytest.approx(tokens + 0.15 / 1000)
