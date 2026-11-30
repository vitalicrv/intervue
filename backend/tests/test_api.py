import base64

import pytest
from fastapi.testclient import TestClient

from app import ai, db
from app.main import app, get_conn
from app.models import Analysis, GeneratedQuestion, Skill

ANALYSIS = Analysis(title="Backend Eng", company="Acme", seniority="senior",
                    skills=[Skill(name="Kafka", kind="gap"), Skill(name="C#", kind="matched")])
PDF_B64 = base64.b64encode(b"%PDF-1.7 fake").decode()


@pytest.fixture
def calls():
    return {"analyze": [], "generate": []}


@pytest.fixture
def client(tmp_path, monkeypatch, calls):
    path = str(tmp_path / "t.db")

    def conn_override():
        c = db.connect(path)
        try:
            yield c
        finally:
            c.close()

    def fake_analyze(job_text, profile_text, profile_pdf_b64):
        calls["analyze"].append((job_text, profile_text, profile_pdf_b64))
        return ANALYSIS

    def fake_generate(seniority, plan):
        calls["generate"].append((seniority, plan))
        return [GeneratedQuestion(skill=s.name, kind=s.kind, text=f"{s.name} q{i}", options=["a", "b", "c", "d"],
                                  correct=[0], explanation="why") for s, n in plan for i in range(n)]

    monkeypatch.setattr(ai, "analyze", fake_analyze)
    monkeypatch.setattr(ai, "generate_questions", fake_generate)
    app.dependency_overrides[get_conn] = conn_override
    yield TestClient(app)
    app.dependency_overrides.clear()


def new_session(client, **body):
    return client.post("/api/sessions", json={"job_text": "Senior backend job", "profile_text": "I know C#", **body})


def new_quiz(client, gap_ratio=70):
    sid = new_session(client).json()["id"]
    r = client.post(f"/api/sessions/{sid}/quizzes",
                    json={"skills": [s.model_dump() for s in ANALYSIS.skills], "gap_ratio": gap_ratio})
    assert r.status_code == 200, r.text
    return r.json()


def answer(client, quiz, idx, selected):
    return client.post(f"/api/quizzes/{quiz['id']}/answers",
                       json={"question_id": quiz["items"][idx]["question"]["id"], "selected": selected})


def test_create_session_uses_and_saves_pasted_profile(client):
    r = new_session(client)
    assert r.status_code == 200 and r.json()["title"] == "Backend Eng"
    assert client.get("/api/profile").json() == {"text": "I know C#", "has_pdf": False}


def test_create_session_falls_back_to_saved_profile(client, calls):
    new_session(client)
    r = client.post("/api/sessions", json={"job_text": "Another job"})
    assert r.status_code == 200
    assert calls["analyze"][-1] == ("Another job", "I know C#", None)


def test_create_session_saves_pdf_profile(client, calls):
    r = new_session(client, profile_text=None, profile_pdf_b64=PDF_B64)
    assert r.status_code == 200
    assert calls["analyze"][-1][2] == PDF_B64
    assert client.get("/api/profile").json() == {"text": None, "has_pdf": True}


def test_create_session_requires_profile(client):
    r = client.post("/api/sessions", json={"job_text": "job"})
    assert r.status_code == 400 and "profile" in r.json()["detail"].lower()


def test_create_session_rejects_blank_job(client, calls):
    r = new_session(client, job_text="   ")
    assert r.status_code == 400 and calls["analyze"] == []


def test_create_session_rejects_bad_pdf(client, calls):
    r = new_session(client, profile_text=None, profile_pdf_b64=base64.b64encode(b"hello").decode())
    assert r.status_code == 400 and "PDF" in r.json()["detail"]
    r = new_session(client, profile_text=None, profile_pdf_b64="not base64!!")
    assert r.status_code == 400
    assert calls["analyze"] == []


def test_create_session_ai_error_is_502(client, monkeypatch):
    def boom(*a):
        raise ai.AIError("boom")
    monkeypatch.setattr(ai, "analyze", boom)
    r = new_session(client)
    assert r.status_code == 502 and r.json()["detail"] == "boom"


def test_get_session_404(client):
    assert client.get("/api/sessions/999").status_code == 404


def test_breakdown_update(client):
    sid = new_session(client).json()["id"]
    skills = [{"name": "Kafka", "kind": "matched"}, {"name": "Terraform", "kind": "gap"}]
    r = client.put(f"/api/sessions/{sid}/skills", json={"skills": skills})
    assert r.status_code == 200 and r.json()["skills"] == skills
    assert client.get(f"/api/sessions/{sid}").json()["skills"] == skills


def test_breakdown_rejects_duplicate_names(client):
    sid = new_session(client).json()["id"]
    r = client.put(f"/api/sessions/{sid}/skills",
                   json={"skills": [{"name": "Kafka", "kind": "gap"}, {"name": "kafka ", "kind": "matched"}]})
    assert r.status_code == 422
    assert client.get(f"/api/sessions/{sid}").json()["skills"] == [s.model_dump() for s in ANALYSIS.skills]


def test_create_quiz_has_30_questions_split_70_30(client, calls):
    quiz = new_quiz(client)
    kinds = [it["question"]["kind"] for it in quiz["items"]]
    assert len(kinds) == 30 and kinds.count("gap") == 21 and kinds.count("matched") == 9
    assert calls["generate"][-1][0] == "senior"


def test_create_quiz_validates_body(client):
    sid = new_session(client).json()["id"]
    assert client.post(f"/api/sessions/{sid}/quizzes", json={"skills": [], "gap_ratio": 70}).status_code == 422
    assert client.post(f"/api/sessions/{sid}/quizzes",
                       json={"skills": [{"name": "A", "kind": "gap"}], "gap_ratio": 101}).status_code == 422


def test_create_quiz_ai_error_saves_nothing(client, monkeypatch):
    sid = new_session(client).json()["id"]

    def boom(*a):
        raise ai.AIError("boom")
    monkeypatch.setattr(ai, "generate_questions", boom)
    r = client.post(f"/api/sessions/{sid}/quizzes", json={"skills": [{"name": "A", "kind": "gap"}], "gap_ratio": 70})
    assert r.status_code == 502 and r.json()["detail"] == "boom"
    assert client.get("/api/sessions").json()[0]["quizzes"] == []


def test_answer_reveals_correct_and_explanation(client):
    quiz = new_quiz(client)
    r = answer(client, quiz, 0, [1])
    assert r.json() == {"is_correct": False, "correct": [0], "explanation": "why"}
    assert answer(client, quiz, 1, [0]).json()["is_correct"] is True


def test_answer_validates_selection(client):
    quiz = new_quiz(client)
    assert answer(client, quiz, 0, []).status_code == 422
    assert answer(client, quiz, 0, [4]).status_code == 422
    assert answer(client, quiz, 0, [1, 1]).status_code == 422


def test_answer_twice_is_409(client):
    quiz = new_quiz(client)
    answer(client, quiz, 0, [0])
    assert answer(client, quiz, 0, [1]).status_code == 409
    assert client.get(f"/api/quizzes/{quiz['id']}").json()["items"][0]["answer"]["selected"] == [0]


def test_answer_for_question_not_in_quiz_is_404(client):
    quiz = new_quiz(client)
    r = client.post(f"/api/quizzes/{quiz['id']}/answers", json={"question_id": 99999, "selected": [0]})
    assert r.status_code == 404


def test_flag_excludes_from_score_and_can_be_removed(client):
    quiz = new_quiz(client)
    qid = quiz["items"][0]["question"]["id"]
    assert client.put(f"/api/questions/{qid}/flag", json={"flagged": True}).json() == {"flagged": True}
    assert client.get(f"/api/quizzes/{quiz['id']}").json()["score"]["total"] == 29
    client.put(f"/api/questions/{qid}/flag", json={"flagged": False})
    assert client.get(f"/api/quizzes/{quiz['id']}").json()["score"]["total"] == 30
    assert client.put("/api/questions/99999/flag", json={"flagged": True}).status_code == 404


def finish(client, quiz, wrong: set[int]):
    for i in range(len(quiz["items"])):
        answer(client, quiz, i, [1] if i in wrong else [0])


def test_retake_requires_completed_quiz(client):
    quiz = new_quiz(client)
    answer(client, quiz, 0, [1])
    assert client.post(f"/api/quizzes/{quiz['id']}/retake").status_code == 409


def test_retake_contains_only_missed_unflagged(client):
    quiz = new_quiz(client)
    finish(client, quiz, wrong={2, 5, 9})
    ids = [quiz["items"][i]["question"]["id"] for i in (2, 5, 9)]
    client.put(f"/api/questions/{ids[0]}/flag", json={"flagged": True})
    r = client.post(f"/api/quizzes/{quiz['id']}/retake")
    assert r.status_code == 200
    retake = r.json()
    assert retake["retake_of"] == quiz["id"]
    assert sorted(it["question"]["id"] for it in retake["items"]) == sorted(ids[1:])


def test_retake_with_nothing_missed_is_400(client):
    quiz = new_quiz(client)
    finish(client, quiz, wrong=set())
    assert client.post(f"/api/quizzes/{quiz['id']}/retake").status_code == 400


def test_list_sessions_shows_quiz_scores(client):
    quiz = new_quiz(client)
    finish(client, quiz, wrong={0})
    s = client.get("/api/sessions").json()
    assert s[0]["quizzes"][0]["score"] == {**s[0]["quizzes"][0]["score"], "correct": 29, "total": 30}
    assert s[0]["quizzes"][0]["completed_at"] is not None


def test_create_session_dedupes_skills_from_claude(client, monkeypatch):
    dup = Analysis(title="T", company=None, seniority="mid",
                   skills=[Skill(name="AWS", kind="gap"), Skill(name="aws", kind="matched"), Skill(name="Go", kind="gap")])
    monkeypatch.setattr(ai, "analyze", lambda *a: dup)
    r = new_session(client)
    assert r.json()["skills"] == [{"name": "AWS", "kind": "gap"}, {"name": "Go", "kind": "gap"}]
