from types import SimpleNamespace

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
    """Stands in for anthropic.Anthropic: one tool call, then a final text."""

    def __init__(self, final_text, stop="end_turn"):
        self.final_text, self.stop, self.calls = final_text, stop, 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        assert kwargs["model"] == assistant.LLM_MODEL and kwargs["tools"]
        if self.calls == 1:
            return SimpleNamespace(stop_reason="tool_use", content=[
                SimpleNamespace(type="tool_use", id="t1", name="get_recommendation", input={})])
        return SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text=self.final_text)])


def test_llm_answer_validated(report):
    rec = assistant.tool_get_recommendation(report)
    ok = assistant.answer_llm(report, "Why?", FakeClient(f"{rec['package_id']} lowers the result to {rec['objective']}."))
    assert ok["engine"].startswith("llm:") and ok["validated"]


def test_llm_ungrounded_answer_falls_back(report):
    bad = assistant.answer_llm(report, "Why?", FakeClient("This will cut your bills by 73%."))
    assert bad["engine"] == assistant.VERSION and "ungrounded" in bad["fallback_reason"] and bad["validated"]


def test_llm_refusal_falls_back(report):
    out = assistant.answer_llm(report, "Why?", FakeClient("", stop="refusal"))
    assert out["fallback_reason"] == "model refused"
