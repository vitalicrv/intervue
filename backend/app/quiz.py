from app.models import QuizItem, Score, Skill, SkillScore

QUESTION_COUNT = 30


def split_counts(total: int, gap_ratio: int, skills: list[Skill]) -> list[tuple[Skill, int]]:
    """How many questions each skill gets: gap_ratio% to gaps, rest to matched, even within a group."""
    gaps = [s for s in skills if s.kind == "gap"]
    matched = [s for s in skills if s.kind == "matched"]
    if gaps and matched:
        n_gap = round(total * gap_ratio / 100)
    else:
        n_gap = total if gaps else 0
    out = []
    for group, n in ((gaps, n_gap), (matched, total - n_gap)):
        if not group:
            continue
        base, extra = divmod(n, len(group))
        out += [(s, base + (i < extra)) for i, s in enumerate(group)]
    return [(s, c) for s, c in out if c > 0]


def is_correct(selected: list[int], correct: list[int]) -> bool:
    return set(selected) == set(correct)


def compute_score(items: list[QuizItem]) -> Score:
    per: dict[str, SkillScore] = {}
    for it in items:
        q = it.question
        if q.flagged:
            continue
        s = per.setdefault(q.skill, SkillScore(skill=q.skill, kind=q.kind, correct=0, total=0))
        s.total += 1
        s.correct += bool(it.answer and it.answer.is_correct)
    scores = list(per.values())
    return Score(correct=sum(s.correct for s in scores), total=sum(s.total for s in scores), per_skill=scores)


def missed_question_ids(items: list[QuizItem]) -> list[int]:
    return [it.question.id for it in items
            if not it.question.flagged and it.answer and not it.answer.is_correct]
