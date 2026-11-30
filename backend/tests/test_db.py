import pytest

from app import db
from app.models import Analysis, GeneratedQuestion, Skill


@pytest.fixture
def conn(tmp_path):
    c = db.connect(str(tmp_path / "t.db"))
    yield c
    c.close()


ANALYSIS = Analysis(title="Backend Eng", company="Acme", seniority="senior",
                    skills=[Skill(name="Kafka", kind="gap"), Skill(name="C#", kind="matched")])


def gq(skill="Kafka", kind="gap"):
    return GeneratedQuestion(skill=skill, kind=kind, text=f"about {skill}?",
                             options=["a", "b", "c", "d"], correct=[0], explanation="because")


def make_quiz(conn, n=3):
    sid = db.create_session(conn, "job", ANALYSIS)
    qid = db.create_quiz(conn, sid, 70, ANALYSIS.skills, [gq() for _ in range(n)])
    return sid, qid


def test_profile_roundtrip_overwrites(conn):
    assert db.get_profile(conn) is None
    db.save_profile(conn, "a", None)
    db.save_profile(conn, None, "b")
    assert db.get_profile(conn) == {"text": None, "pdf_b64": "b"}


def test_session_roundtrip_and_skill_update(conn):
    sid = db.create_session(conn, "job", ANALYSIS)
    s = db.get_session(conn, sid)
    assert (s.title, s.company, s.seniority, s.skills) == ("Backend Eng", "Acme", "senior", ANALYSIS.skills)
    new = [Skill(name="Kafka", kind="matched"), Skill(name="Terraform", kind="gap")]
    db.update_skills(conn, sid, new)
    assert db.get_session(conn, sid).skills == new
    assert db.get_session(conn, 999) is None


def test_create_quiz_and_get_items_in_order(conn):
    sid = db.create_session(conn, "job", ANALYSIS)
    qid = db.create_quiz(conn, sid, 70, ANALYSIS.skills, [gq("A"), gq("B"), gq("C")])
    quiz = db.get_quiz(conn, qid)
    assert [it.question.skill for it in quiz.items] == ["A", "B", "C"]
    assert all(it.answer is None for it in quiz.items)
    assert quiz.score.total == 3 and quiz.session_id == sid and quiz.retake_of is None
    assert db.get_quiz(conn, 999) is None


def test_answer_once_then_already_answered(conn):
    _, qid = make_quiz(conn)
    first = db.get_quiz(conn, qid).items[0].question.id
    db.save_answer(conn, qid, first, [0], True)
    with pytest.raises(db.AlreadyAnswered):
        db.save_answer(conn, qid, first, [1], False)
    assert db.get_quiz(conn, qid).items[0].answer.selected == [0]


def test_completed_at_set_after_last_answer(conn):
    _, qid = make_quiz(conn)
    ids = [it.question.id for it in db.get_quiz(conn, qid).items]
    for i in ids[:2]:
        db.save_answer(conn, qid, i, [0], True)
    assert db.get_quiz(conn, qid).completed_at is None
    db.save_answer(conn, qid, ids[2], [0], True)
    assert db.get_quiz(conn, qid).completed_at is not None


def test_retake_links_same_rows_and_flag_is_shared(conn):
    _, qid = make_quiz(conn)
    x = db.get_quiz(conn, qid).items[1].question.id
    rid = db.create_retake(conn, qid, [x])
    retake = db.get_quiz(conn, rid)
    assert retake.retake_of == qid and [it.question.id for it in retake.items] == [x]
    assert db.set_flag(conn, x, True) is True
    assert db.get_quiz(conn, qid).items[1].question.flagged
    assert db.get_quiz(conn, rid).items[0].question.flagged
    assert db.get_quiz(conn, qid).score.total == 2
    assert db.get_quiz(conn, rid).score.total == 0
    assert db.set_flag(conn, 999, True) is False


def test_list_sessions_newest_first_with_quiz_scores(conn):
    s1, q1 = make_quiz(conn, 2)
    s2 = db.create_session(conn, "job2", ANALYSIS)
    sessions = db.list_sessions(conn)
    assert [s.id for s in sessions] == [s2, s1]
    assert sessions[0].quizzes == []
    assert [q.id for q in sessions[1].quizzes] == [q1]
    assert sessions[1].quizzes[0].score.total == 2
