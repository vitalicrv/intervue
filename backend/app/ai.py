"""The two Claude calls: analyze a job against a profile, and generate quiz questions."""
import os

import anthropic
import pydantic

from app.models import Analysis, GeneratedQuestion, GeneratedQuiz, Skill

ANALYZE_MODEL = "claude-opus-5-5"
GENERATE_MODEL = "claude-sonnet-5-5"


class AIError(Exception):
    """User-readable failure of a Claude call."""


ANALYZE_SYSTEM = """You help a software engineer prepare for a technical interview.
You get a job description and the candidate's profile. Return:
- title: the job title; company: the hiring company, or null if not stated
- seniority: one of junior, mid, senior, lead, judged from the title and responsibilities
- skills: ONLY the technical skills the job requires or clearly prefers (languages, frameworks, tools,
  platforms, practices). Label each "matched" if the profile clearly shows it (treat synonyms and
  sub-technologies as matched, e.g. "EKS" counts for "Kubernetes"), otherwise "gap".
  Use short canonical names ("Kubernetes", not "experience with Kubernetes"). No duplicates.
Ignore skills that are only in the profile."""

GENERATE_SYSTEM = """You write multiple-choice questions that help a software engineer prepare for a
technical interview. Rules for every question:
- Concept questions only. Plain text. No code blocks or code snippets.
- Exactly 4 options. Between 1 and 4 options are correct; `correct` holds their 0-based indexes.
- When more than one option is correct, end the question text with "(Select all that apply)".
- Distractors must be plausible to someone with a shallow understanding, not silly.
- Pitch difficulty at the given seniority level: test understanding and trade-offs, not trivia.
- `explanation`: 2-5 sentences. Say why the correct options are right and name the misconception
  behind the wrong ones. It should teach something on its own.
- Echo back each question's `skill` and `kind` exactly as given.
- Accuracy matters more than cleverness: only use facts you are certain of."""


def build_analyze_content(job_text: str, profile_text: str | None, profile_pdf_b64: str | None) -> list[dict]:
    content: list[dict] = []
    if profile_pdf_b64:
        content.append({"type": "document",
                        "source": {"type": "base64", "media_type": "application/pdf", "data": profile_pdf_b64}})
        profile_part = "The candidate's profile is the attached PDF."
    else:
        profile_part = f"<profile>\n{profile_text}\n</profile>"
    content.append({"type": "text", "text": f"<job_description>\n{job_text}\n</job_description>\n\n{profile_part}"})
    return content


def build_generate_prompt(seniority: str, plan: list[tuple[Skill, int]]) -> str:
    lines = "\n".join(f"- {s.name} (kind: {s.kind}): {n} questions" for s, n in plan)
    total = sum(n for _, n in plan)
    return (f"Seniority level: {seniority}\n\nWrite exactly {total} questions, distributed like this:\n{lines}\n\n"
            "Vary the sub-topics within each skill.")


def _call(model: str, system: str, content, output_format, effort: str):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise AIError("ANTHROPIC_API_KEY is not set. Put it in backend/.env and restart the backend.")
    try:
        client = anthropic.Anthropic()
        with client.beta.messages.stream(
            model=model,
            max_tokens=64000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": effort},
            output_format=output_format,
            system=system,
            messages=[{"role": "user", "content": content}],
        ) as stream:
            msg = stream.get_final_message()
    except pydantic.ValidationError as e:
        raise AIError("Claude returned data in an unexpected shape. Please try again.") from e
    except anthropic.AnthropicError as e:  # API errors, connection errors, missing API key
        raise AIError(f"Claude API error: {e}") from e
    if msg.stop_reason == "refusal":
        raise AIError("Claude declined this request.")
    if msg.stop_reason == "max_tokens":
        raise AIError("Claude's answer was cut off. Please try again.")
    if msg.parsed_output is None:
        raise AIError("Claude returned no usable answer. Please try again.")
    return msg.parsed_output


def analyze(job_text: str, profile_text: str | None, profile_pdf_b64: str | None) -> Analysis:
    return _call(ANALYZE_MODEL, ANALYZE_SYSTEM, build_analyze_content(job_text, profile_text, profile_pdf_b64), Analysis, "medium")


COUNT_TOLERANCE = 3  # ponytail: accept small miscounts rather than paying for a full regeneration


def generate_questions(seniority: str, plan: list[tuple[Skill, int]]) -> list[GeneratedQuestion]:
    questions = _call(GENERATE_MODEL, GENERATE_SYSTEM, build_generate_prompt(seniority, plan), GeneratedQuiz, "high").questions
    expected = sum(n for _, n in plan)
    if not questions or abs(len(questions) - expected) > COUNT_TOLERANCE:
        raise AIError(f"Claude wrote {len(questions)} questions instead of {expected}. Please try again.")
    by_name = {s.name.casefold(): s for s, _ in plan}
    for q in questions:  # keep per-skill scores consistent with the plan's names and labels
        if s := by_name.get(q.skill.strip().casefold()):
            q.skill, q.kind = s.name, s.kind
    return questions
