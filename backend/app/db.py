import json
import sqlite3
from datetime import UTC, datetime

from app.models import (Analysis, Answer, GeneratedQuestion, Question, QuizItem, QuizOut, QuizSummary,
                        SessionOut, SessionSummary, Skill)
from app.quiz import compute_score

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY CHECK (id = 1), text TEXT, pdf_b64 TEXT,
    updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS prep_sessions(id INTEGER PRIMARY KEY, job_text TEXT NOT NULL, title TEXT NOT NULL,
    company TEXT, seniority TEXT NOT NULL, skills_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quizzes(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES prep_sessions(id),
    gap_ratio INTEGER NOT NULL, skills_json TEXT NOT NULL, retake_of INTEGER REFERENCES quizzes(id),
    created_at TEXT NOT NULL, completed_at TEXT);
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES prep_sessions(id),
    skill TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, options_json TEXT NOT NULL,
    correct_json TEXT NOT NULL, explanation TEXT NOT NULL, flagged INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS quiz_questions(quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
    question_id INTEGER NOT NULL REFERENCES questions(id), position INTEGER NOT NULL,
    PRIMARY KEY (quiz_id, question_id));
CREATE TABLE IF NOT EXISTS answers(quiz_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
    selected_json TEXT NOT NULL, is_correct INTEGER NOT NULL, answered_at TEXT NOT NULL,
    PRIMARY KEY (quiz_id, question_id),
    FOREIGN KEY (quiz_id, question_id) REFERENCES quiz_questions(quiz_id, question_id));
"""


class AlreadyAnswered(Exception):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _skills_json(skills: list[Skill]) -> str:
    return json.dumps([s.model_dump() for s in skills])


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def get_profile(conn) -> dict | None:
    row = conn.execute("SELECT text, pdf_b64 FROM profile WHERE id = 1").fetchone()
    return dict(row) if row else None


def save_profile(conn, text: str | None, pdf_b64: str | None) -> None:
    with conn:
        conn.execute("INSERT INTO profile(id, text, pdf_b64, updated_at) VALUES (1, ?, ?, ?) "
                     "ON CONFLICT(id) DO UPDATE SET text=excluded.text, pdf_b64=excluded.pdf_b64, "
                     "updated_at=excluded.updated_at", (text, pdf_b64, _now()))


def create_session(conn, job_text: str, analysis: Analysis) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO prep_sessions(job_text, title, company, seniority, skills_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (job_text, analysis.title, analysis.company, analysis.seniority, _skills_json(analysis.skills), _now()))
    return cur.lastrowid


def _session(row) -> SessionOut:
    return SessionOut(id=row["id"], title=row["title"], company=row["company"], seniority=row["seniority"],
                      skills=json.loads(row["skills_json"]), created_at=row["created_at"])


def get_session(conn, session_id: int) -> SessionOut | None:
    row = conn.execute("SELECT * FROM prep_sessions WHERE id = ?", (session_id,)).fetchone()
    return _session(row) if row else None


def list_sessions(conn) -> list[SessionSummary]:
    out = []
    for row in conn.execute("SELECT * FROM prep_sessions ORDER BY id DESC").fetchall():
        quiz_ids = [r["id"] for r in conn.execute(
            "SELECT id FROM quizzes WHERE session_id = ? ORDER BY id DESC", (row["id"],))]
        quizzes = []
        for qid in quiz_ids:
            q = get_quiz(conn, qid)
            quizzes.append(QuizSummary(id=q.id, retake_of=q.retake_of, created_at=q.created_at,
                                       completed_at=q.completed_at, score=q.score))
        out.append(SessionSummary(**_session(row).model_dump(), quizzes=quizzes))
    return out


def update_skills(conn, session_id: int, skills: list[Skill]) -> None:
    with conn:
        conn.execute("UPDATE prep_sessions SET skills_json = ? WHERE id = ?", (_skills_json(skills), session_id))


def _new_quiz(conn, session_id: int, gap_ratio: int, skills_json: str, retake_of: int | None) -> int:
    return conn.execute(
        "INSERT INTO quizzes(session_id, gap_ratio, skills_json, retake_of, created_at) VALUES (?, ?, ?, ?, ?)",
        (session_id, gap_ratio, skills_json, retake_of, _now())).lastrowid


def _link(conn, quiz_id: int, question_ids: list[int]) -> None:
    conn.executemany("INSERT INTO quiz_questions(quiz_id, question_id, position) VALUES (?, ?, ?)",
                     [(quiz_id, qid, i) for i, qid in enumerate(question_ids)])


def create_quiz(conn, session_id: int, gap_ratio: int, skills: list[Skill],
                questions: list[GeneratedQuestion]) -> int:
    with conn:
        quiz_id = _new_quiz(conn, session_id, gap_ratio, _skills_json(skills), None)
        ids = [conn.execute(
            "INSERT INTO questions(session_id, skill, kind, text, options_json, correct_json, explanation) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session_id, q.skill, q.kind, q.text, json.dumps(q.options), json.dumps(q.correct), q.explanation),
        ).lastrowid for q in questions]
        _link(conn, quiz_id, ids)
    return quiz_id


def create_retake(conn, quiz_id: int, question_ids: list[int]) -> int:
    src = conn.execute("SELECT session_id, gap_ratio, skills_json FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    with conn:
        new_id = _new_quiz(conn, src["session_id"], src["gap_ratio"], src["skills_json"], quiz_id)
        _link(conn, new_id, question_ids)
    return new_id


def get_quiz(conn, quiz_id: int) -> QuizOut | None:
    quiz = conn.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    if not quiz:
        return None
    rows = conn.execute(
        "SELECT q.*, a.selected_json, a.is_correct FROM quiz_questions qq "
        "JOIN questions q ON q.id = qq.question_id "
        "LEFT JOIN answers a ON a.quiz_id = qq.quiz_id AND a.question_id = qq.question_id "
        "WHERE qq.quiz_id = ? ORDER BY qq.position", (quiz_id,)).fetchall()
    items = [QuizItem(
        question=Question(id=r["id"], flagged=bool(r["flagged"]), skill=r["skill"], kind=r["kind"], text=r["text"],
                          options=json.loads(r["options_json"]), correct=json.loads(r["correct_json"]),
                          explanation=r["explanation"]),
        answer=None if r["selected_json"] is None else Answer(selected=json.loads(r["selected_json"]),
                                                              is_correct=bool(r["is_correct"])),
    ) for r in rows]
    return QuizOut(id=quiz["id"], session_id=quiz["session_id"], retake_of=quiz["retake_of"],
                   created_at=quiz["created_at"], completed_at=quiz["completed_at"],
                   items=items, score=compute_score(items))


def save_answer(conn, quiz_id: int, question_id: int, selected: list[int], is_correct: bool) -> None:
    try:
        with conn:
            conn.execute("INSERT INTO answers(quiz_id, question_id, selected_json, is_correct, answered_at) "
                         "VALUES (?, ?, ?, ?, ?)", (quiz_id, question_id, json.dumps(selected), is_correct, _now()))
            conn.execute(
                "UPDATE quizzes SET completed_at = ? WHERE id = ? AND completed_at IS NULL AND "
                "(SELECT COUNT(*) FROM quiz_questions WHERE quiz_id = ?) = "
                "(SELECT COUNT(*) FROM answers WHERE quiz_id = ?)", (_now(), quiz_id, quiz_id, quiz_id))
    except sqlite3.IntegrityError as e:
        if "UNIQUE" in str(e) or "PRIMARY KEY" in str(e):
            raise AlreadyAnswered() from e
        raise


def set_flag(conn, question_id: int, flagged: bool) -> bool:
    with conn:
        cur = conn.execute("UPDATE questions SET flagged = ? WHERE id = ?", (int(flagged), question_id))
    return cur.rowcount == 1
