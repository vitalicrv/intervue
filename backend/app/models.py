from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints, model_validator

Kind = Literal["gap", "matched"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Skill(BaseModel):
    name: Name
    kind: Kind


class Analysis(BaseModel):
    title: str
    company: str | None
    seniority: Literal["junior", "mid", "senior", "lead"]
    skills: list[Skill]


class GeneratedQuestion(BaseModel):
    skill: str
    kind: Kind
    text: str
    options: list[str]
    correct: list[int]
    explanation: str

    @model_validator(mode="after")
    def _check_shape(self):
        if len(self.options) != 4:
            raise ValueError("a question needs exactly 4 options")
        if not self.correct or len(set(self.correct)) != len(self.correct):
            raise ValueError("correct must be non-empty with no duplicates")
        if any(i not in range(4) for i in self.correct):
            raise ValueError("correct indexes must be 0-3")
        return self


class GeneratedQuiz(BaseModel):
    questions: list[GeneratedQuestion]


class Question(GeneratedQuestion):
    id: int
    flagged: bool


class Answer(BaseModel):
    selected: list[int]
    is_correct: bool


class QuizItem(BaseModel):
    question: Question
    answer: Answer | None


class SkillScore(BaseModel):
    skill: str
    kind: Kind
    correct: int
    total: int


class Score(BaseModel):
    correct: int
    total: int
    per_skill: list[SkillScore]


class SessionOut(BaseModel):
    id: int
    title: str
    company: str | None
    seniority: str
    skills: list[Skill]
    created_at: str


class QuizSummary(BaseModel):
    id: int
    retake_of: int | None
    created_at: str
    completed_at: str | None
    score: Score


class SessionSummary(SessionOut):
    quizzes: list[QuizSummary]


class QuizOut(BaseModel):
    id: int
    session_id: int
    retake_of: int | None
    created_at: str
    completed_at: str | None
    items: list[QuizItem]
    score: Score
