import pytest

from backend.engine import assistant, run


@pytest.fixture(scope="module")
def report():
    r, _ = run.analyze({"name": "assistant", "days": 4, "mc_samples": 3, "budget_bdt": 150000}, created_at="x")
    return r


@pytest.mark.parametrize("intent, question", assistant.SUGGESTED)
def test_suggested_questions_are_grounded(report, intent, question):
    a = assistant.answer(report, question)
    assert a["intent"] == intent and a["validated"] and a["text"]


def test_budget_from_question(report):
    a = assistant.answer(report, "What can I do with 50,000 BDT?")
    assert "50,000" in a["text"] and a["validated"]


def test_validator_flags_invented_numbers():
    assert assistant.validate("It saves 42% for 1,000 BDT", [{"a": 1000}]) == [42.0]
    assert assistant.validate("P10 to P90 band, gate G1", []) == []


class FakeClient:
    """Stands in for gemini_client: one function call, then a final text (or a block)."""

    def __init__(self, final_text, finish="STOP"):
        self.final_text, self.finish, self.calls = final_text, finish, 0

    def __call__(self, payload):
        self.calls += 1
        assert payload["tools"][0]["functionDeclarations"] and payload["systemInstruction"]
        if self.calls == 1:
            return {"candidates": [{"finishReason": "STOP", "content": {"role": "model", "parts": [
                {"functionCall": {"name": "get_recommendation", "args": {}}}]}}]}
        assert payload["contents"][-1]["parts"][0]["functionResponse"]["name"] == "get_recommendation"
        return {"candidates": [{"finishReason": self.finish, "content": {"role": "model", "parts": [{"text": self.final_text}]}}]}


def test_llm_answer_validated(report):
    rec = assistant.tool_get_recommendation(report)
    ok = assistant.answer_llm(report, "Why?", FakeClient(f"{rec['package_id']} lowers the result to {rec['objective']}."))
    assert ok["engine"].startswith("llm:") and ok["validated"]


def test_llm_ungrounded_answer_falls_back(report):
    bad = assistant.answer_llm(report, "Why?", FakeClient("This will cut your bills by 73%."))
    assert bad["engine"] == assistant.VERSION and "ungrounded" in bad["fallback_reason"] and bad["validated"]


def test_llm_refusal_falls_back(report):
    out = assistant.answer_llm(report, "Why?", FakeClient("", finish="SAFETY"))
    assert out["fallback_reason"] == "model refused"


def test_llm_api_error_falls_back(report):
    def broken(payload):
        raise ConnectionError("no network")
    out = assistant.answer_llm(report, "Why?", broken)
    assert out["fallback_reason"] == "API error: ConnectionError" and out["validated"]
