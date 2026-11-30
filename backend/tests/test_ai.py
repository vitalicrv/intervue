import pytest
from pydantic import ValidationError

from app.ai import build_analyze_content, build_generate_prompt
from app.models import GeneratedQuestion, Skill


def gq(**kw):
    base = dict(skill="Kafka", kind="gap", text="t", options=["a", "b", "c", "d"], correct=[0], explanation="e")
    return GeneratedQuestion(**{**base, **kw})


def test_generated_question_accepts_valid_multi_answer():
    assert gq(correct=[0, 3]).correct == [0, 3]


def test_generated_question_rejects_three_options():
    with pytest.raises(ValidationError):
        gq(options=["a", "b", "c"])


def test_generated_question_rejects_out_of_range_index():
    with pytest.raises(ValidationError):
        gq(correct=[4])


def test_generated_question_rejects_empty_and_duplicate_correct():
    with pytest.raises(ValidationError):
        gq(correct=[])
    with pytest.raises(ValidationError):
        gq(correct=[1, 1])


def test_analyze_content_puts_pdf_before_text():
    c = build_analyze_content("JOB", None, "QkFTRTY0")
    assert c[0]["type"] == "document"
    assert c[0]["source"] == {"type": "base64", "media_type": "application/pdf", "data": "QkFTRTY0"}
    assert c[-1]["type"] == "text" and "JOB" in c[-1]["text"]


def test_analyze_content_text_profile_has_no_document():
    c = build_analyze_content("JOB", "PROFILE", None)
    assert all(b["type"] == "text" for b in c) and "PROFILE" in c[-1]["text"]


def test_generate_prompt_lists_each_skill_count_and_seniority():
    p = build_generate_prompt("senior", [(Skill(name="Kafka", kind="gap"), 7), (Skill(name="C#", kind="matched"), 3)])
    assert "Kafka" in p and "7" in p and "C#" in p and "3" in p and "senior" in p
    assert "10" in p  # total


def test_missing_api_key_is_readable_ai_error(monkeypatch):
    from app import ai
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ai.AIError, match="ANTHROPIC_API_KEY"):
        ai.analyze("job", "profile", None)


def _fake_call_returning(monkeypatch, questions):
    from app import ai
    from app.models import GeneratedQuiz
    monkeypatch.setattr(ai, "_call", lambda *a: GeneratedQuiz(questions=questions))


PLAN = [(Skill(name="Kubernetes", kind="gap"), 20), (Skill(name="C#", kind="matched"), 10)]


def test_generate_rejects_far_off_question_count(monkeypatch):
    from app import ai
    _fake_call_returning(monkeypatch, [gq(skill="Kubernetes") for _ in range(12)])
    with pytest.raises(ai.AIError, match="12"):
        ai.generate_questions("senior", PLAN)
    _fake_call_returning(monkeypatch, [])
    with pytest.raises(ai.AIError):
        ai.generate_questions("senior", PLAN)


def test_generate_accepts_near_count_and_normalizes_skill_names(monkeypatch):
    from app import ai
    qs = [gq(skill="kubernetes", kind="matched") for _ in range(19)] + [gq(skill="C#", kind="gap") for _ in range(9)]
    _fake_call_returning(monkeypatch, qs)
    out = ai.generate_questions("senior", PLAN)
    assert len(out) == 28
    assert {(q.skill, q.kind) for q in out} == {("Kubernetes", "gap"), ("C#", "matched")}
