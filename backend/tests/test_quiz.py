from app.models import Answer, Question, QuizItem, Skill, SkillScore
from app.quiz import compute_score, is_correct, missed_question_ids, split_counts


def G(n):
    return Skill(name=n, kind="gap")


def M(n):
    return Skill(name=n, kind="matched")


def q(id, flagged=False):
    return Question(id=id, flagged=flagged, skill="kafka", kind="gap", text="t",
                    options=["a", "b", "c", "d"], correct=[0], explanation="e")


# items: 1 correct, 2 flagged+wrong, 3 unanswered, 4 wrong
ITEMS = [
    QuizItem(question=q(1), answer=Answer(selected=[0], is_correct=True)),
    QuizItem(question=q(2, flagged=True), answer=Answer(selected=[1], is_correct=False)),
    QuizItem(question=q(3), answer=None),
    QuizItem(question=q(4), answer=Answer(selected=[2], is_correct=False)),
]


def test_split_70_30_even_within_group():
    out = {s.name: c for s, c in split_counts(30, 70, [G("k8s"), G("kafka"), G("gql"), M("c#"), M("aws")])}
    assert out == {"k8s": 7, "kafka": 7, "gql": 7, "c#": 5, "aws": 4}
    assert sum(out.values()) == 30


def test_split_all_to_matched_when_no_gaps():
    assert split_counts(30, 70, [M("c#")]) == [(M("c#"), 30)]


def test_split_all_to_gaps_when_no_matched():
    assert sum(c for _, c in split_counts(30, 70, [G("a"), G("b")])) == 30


def test_split_ratio_extremes():
    assert all(s.kind == "gap" for s, _ in split_counts(30, 100, [G("a"), M("b")]))
    assert all(s.kind == "matched" for s, _ in split_counts(30, 0, [G("a"), M("b")]))


def test_split_drops_zero_count_skills():
    out = split_counts(30, 100, [G(f"s{i}") for i in range(40)])
    assert len(out) == 30 and all(c == 1 for _, c in out)


def test_is_correct_exact_set_only():
    assert is_correct([2, 0], [0, 2])
    assert not is_correct([0], [0, 2])
    assert not is_correct([0, 1, 2], [0, 2])


def test_score_excludes_flagged_and_counts_unanswered_as_wrong():
    score = compute_score(ITEMS)
    assert (score.correct, score.total) == (1, 3)
    assert score.per_skill == [SkillScore(skill="kafka", kind="gap", correct=1, total=3)]


def test_missed_ids_skip_flagged_correct_and_unanswered():
    assert missed_question_ids(ITEMS) == [4]


def test_ci_proof_fails():
    assert False, "deliberate failure to prove the Backend tests check can fail"
# second commit: supersedes the first run
