import base64
import binascii
import os
import random
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app import ai, db
from app.models import QuizOut, SessionOut, SessionSummary, Skill
from app.quiz import QUESTION_COUNT, is_correct, missed_question_ids, split_counts

MAX_PDF_BYTES = 10 * 1024 * 1024

app = FastAPI(title="Intervue")


@app.exception_handler(ai.AIError)
def _ai_error(_, exc: ai.AIError):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


def get_conn():
    conn = db.connect(os.environ.get("INTERVUE_DB", "intervue.db"))
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[object, Depends(get_conn)]


def _unique_names(skills: list[Skill]) -> list[Skill]:
    names = [s.name.casefold() for s in skills]
    if len(names) != len(set(names)):
        raise ValueError("each skill can only appear once")
    return skills


class CreateSessionIn(BaseModel):
    job_text: str
    profile_text: str | None = None
    profile_pdf_b64: str | None = None


class SkillsIn(BaseModel):
    skills: list[Skill]
    _unique = field_validator("skills")(_unique_names)


class CreateQuizIn(BaseModel):
    skills: list[Skill] = Field(min_length=1)
    gap_ratio: int = Field(ge=0, le=100)
    _unique = field_validator("skills")(_unique_names)


class AnswerIn(BaseModel):
    question_id: int
    selected: list[Annotated[int, Field(ge=0, le=3)]] = Field(min_length=1, max_length=4)

    @field_validator("selected")
    @classmethod
    def _no_duplicates(cls, v):
        if len(set(v)) != len(v):
            raise ValueError("duplicate option")
        return v


class FlagIn(BaseModel):
    flagged: bool


def _check_pdf(b64: str) -> None:
    try:
        data = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        data = b""
    if not data.startswith(b"%PDF") or len(data) > MAX_PDF_BYTES:
        raise HTTPException(400, "Profile must be a PDF under 10 MB")


def _session_or_404(conn, session_id: int) -> SessionOut:
    s = db.get_session(conn, session_id)
    if not s:
        raise HTTPException(404, "Prep session not found")
    return s


def _quiz_or_404(conn, quiz_id: int) -> QuizOut:
    q = db.get_quiz(conn, quiz_id)
    if not q:
        raise HTTPException(404, "Quiz not found")
    return q


@app.get("/api/profile")
def get_profile(conn: Conn):
    p = db.get_profile(conn) or {"text": None, "pdf_b64": None}
    return {"text": p["text"], "has_pdf": bool(p["pdf_b64"])}


@app.post("/api/sessions")
def create_session(body: CreateSessionIn, conn: Conn) -> SessionOut:
    job = body.job_text.strip()
    if not job:
        raise HTTPException(400, "Job description is empty")
    text = (body.profile_text or "").strip() or None
    pdf = body.profile_pdf_b64 or None
    if pdf:
        _check_pdf(pdf)
        text = None
    if text or pdf:
        db.save_profile(conn, text, pdf)
    else:
        saved = db.get_profile(conn)
        if not saved:
            raise HTTPException(400, "Paste your profile or upload a PDF")
        text, pdf = saved["text"], saved["pdf_b64"]
    analysis = ai.analyze(job, text, pdf)
    seen: set[str] = set()  # Claude may repeat a skill; duplicates would make every later skills edit fail with 422
    analysis.skills = [s for s in analysis.skills if not (s.name.casefold() in seen or seen.add(s.name.casefold()))]
    return db.get_session(conn, db.create_session(conn, job, analysis))


@app.get("/api/sessions")
def list_sessions(conn: Conn) -> list[SessionSummary]:
    return db.list_sessions(conn)


@app.get("/api/sessions/{session_id}")
def get_session(session_id: int, conn: Conn) -> SessionOut:
    return _session_or_404(conn, session_id)


@app.put("/api/sessions/{session_id}/skills")
def put_skills(session_id: int, body: SkillsIn, conn: Conn) -> SessionOut:
    _session_or_404(conn, session_id)
    db.update_skills(conn, session_id, body.skills)
    return db.get_session(conn, session_id)


@app.post("/api/sessions/{session_id}/quizzes")
def create_quiz(session_id: int, body: CreateQuizIn, conn: Conn) -> QuizOut:
    session = _session_or_404(conn, session_id)
    plan = split_counts(QUESTION_COUNT, body.gap_ratio, body.skills)
    questions = ai.generate_questions(session.seniority, plan)
    return db.get_quiz(conn, db.create_quiz(conn, session_id, body.gap_ratio, body.skills, questions))


@app.get("/api/quizzes/{quiz_id}")
def get_quiz(quiz_id: int, conn: Conn) -> QuizOut:
    return _quiz_or_404(conn, quiz_id)


@app.post("/api/quizzes/{quiz_id}/answers")
def submit_answer(quiz_id: int, body: AnswerIn, conn: Conn):
    quiz = _quiz_or_404(conn, quiz_id)
    question = next((it.question for it in quiz.items if it.question.id == body.question_id), None)
    if not question:
        raise HTTPException(404, "Question is not part of this quiz")
    ok = is_correct(body.selected, question.correct)
    try:
        db.save_answer(conn, quiz_id, question.id, body.selected, ok)
    except db.AlreadyAnswered:
        raise HTTPException(409, "This question was already answered")
    return {"is_correct": ok, "correct": question.correct, "explanation": question.explanation}


@app.put("/api/questions/{question_id}/flag")
def flag_question(question_id: int, body: FlagIn, conn: Conn):
    if not db.set_flag(conn, question_id, body.flagged):
        raise HTTPException(404, "Question not found")
    return {"flagged": body.flagged}


@app.post("/api/quizzes/{quiz_id}/retake")
def retake(quiz_id: int, conn: Conn) -> QuizOut:
    quiz = _quiz_or_404(conn, quiz_id)
    if not quiz.completed_at:
        raise HTTPException(409, "Finish the quiz before retaking it")
    ids = missed_question_ids(quiz.items)
    if not ids:
        raise HTTPException(400, "No missed questions to retake")
    random.shuffle(ids)
    return db.get_quiz(conn, db.create_retake(conn, quiz_id, ids))
