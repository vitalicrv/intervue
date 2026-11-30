# Intervue MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local, single-user web app that turns a pasted job description and profile into a ~30-question multiple-choice quiz focused on skill gaps, with teaching notes, saved history, flags and retakes.

**Architecture:** FastAPI backend (`backend/`) with Pydantic models, pure quiz logic, a thin `sqlite3` data layer and a module wrapping two Claude calls (analyze, generate). React + TypeScript SPA (`frontend/`, Vite) talking to `/api/*` through Vite's dev proxy. Learning mode is a frontend-only setting.

**Tech Stack:** Python 3.12+ (machine has 3.14), uv, FastAPI, uvicorn, Pydantic v2, `anthropic` SDK, stdlib `sqlite3`, pytest + httpx (TestClient). Node 24, Vite, React 19, TypeScript, react-router-dom.

**Spec:** `docs/superpowers/specs/2026-11-30-intervue-mvp-design.md`

## Global Constraints

- Single user, local only. No auth, no accounts.
- No LinkedIn scraping/URLs/API. Input = pasted text or uploaded PDF.
- `ANTHROPIC_API_KEY` lives only in `backend/.env`; never sent to the browser; `.env` and `*.db` are git-ignored.
- Model: `claude-opus-5-5`, via `anthropic` SDK structured outputs. Server-side refusal fallbacks on (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`).
- Question count: `QUESTION_COUNT = 30`. Exactly 4 options. 1+ correct. Concept questions only, plain text, no code blocks.
- Gaps-vs-matched slider: integer 0–100 = gap percentage, default **70**.
- Scoring: all-or-nothing (selected set == correct set). Flagged questions excluded from score and from "retake missed".
- Answers are written once (no overwrite, no Back).
- A flag belongs to the question row; retakes link to existing question rows, never copy them. Flags can be removed.
- Earlier questions are NOT sent to Claude when generating a new quiz for the same job.
- Tests never call the real Claude API.

## Review Focus

1. **Claude returns a malformed question** (3 options, index 4, empty `correct`, duplicate indexes) → request fails with 502 and a readable message; nothing is saved. Test: Task 3 `test_generated_question_rejects_*`, Task 4 `test_create_quiz_ai_error_saves_nothing`.
2. **Double-click on Next submits the same answer twice** → second call is 409, first answer kept. Test: Task 4 `test_answer_twice_is_409`; frontend disables the button while submitting (Task 6).
3. **Uploaded file is not a PDF or is huge** → 400 "Profile must be a PDF under 10 MB" before any AI call. Test: Task 4 `test_create_session_rejects_bad_pdf`.
4. **Adding a skill that already exists with different case** ("kafka" vs "Kafka") → 422, list unchanged. Test: Task 4 `test_breakdown_rejects_duplicate_names`.
5. **No profile pasted and none saved / blank job text** → 400 with a message naming what's missing. Test: Task 4 `test_create_session_requires_profile`, `test_create_session_rejects_blank_job`.

---

## File Structure

```
.gitignore
README.md                      run instructions
backend/
  pyproject.toml
  .env.example                 ANTHROPIC_API_KEY=
  app/__init__.py
  app/models.py                all Pydantic models (AI shapes + API shapes)
  app/quiz.py                  pure logic: split, scoring, missed selection
  app/db.py                    sqlite schema + data functions
  app/ai.py                    the two Claude calls + prompts
  app/main.py                  FastAPI app and routes
  tests/test_quiz.py
  tests/test_db.py
  tests/test_ai.py
  tests/test_api.py
frontend/                      created by `npm create vite`
  vite.config.ts               + /api proxy
  src/api.ts                   TS types mirroring API shapes + fetch helpers
  src/learningMode.ts          localStorage-backed toggle hook
  src/App.tsx                  routes
  src/pages/Home.tsx
  src/pages/NewSession.tsx
  src/pages/Review.tsx
  src/pages/Quiz.tsx
  src/pages/Results.tsx
```

---

### Task 1: Backend scaffold + models + pure quiz logic

**Files:**
- Create: `.gitignore`, `backend/pyproject.toml`, `backend/.env.example`, `backend/app/__init__.py`, `backend/app/models.py`, `backend/app/quiz.py`
- Test: `backend/tests/test_quiz.py`

**Interfaces:**
- Produces (`app/models.py`):
  - `Kind = Literal["gap", "matched"]`
  - `Skill(BaseModel)`: `name: str` (stripped, min length 1), `kind: Kind`
  - `Analysis(BaseModel)`: `title: str`, `company: str | None`, `seniority: Literal["junior","mid","senior","lead"]`, `skills: list[Skill]` (required skills only, each labelled gap/matched)
  - `GeneratedQuestion(BaseModel)`: `skill: str`, `kind: Kind`, `text: str`, `options: list[str]`, `correct: list[int]`, `explanation: str`; `model_validator` raises if `len(options) != 4`, `correct` empty, duplicates in `correct`, or any index outside 0–3
  - `GeneratedQuiz(BaseModel)`: `questions: list[GeneratedQuestion]`
  - `Question(GeneratedQuestion)`: `id: int`, `flagged: bool`
  - `Answer(BaseModel)`: `selected: list[int]`, `is_correct: bool`
  - `QuizItem(BaseModel)`: `question: Question`, `answer: Answer | None`
  - `SkillScore(BaseModel)`: `skill: str`, `kind: Kind`, `correct: int`, `total: int`
  - `Score(BaseModel)`: `correct: int`, `total: int`, `per_skill: list[SkillScore]`
- Produces (`app/quiz.py`):
  - `QUESTION_COUNT = 30`
  - `split_counts(total: int, gap_ratio: int, skills: list[Skill]) -> list[tuple[Skill, int]]`
  - `is_correct(selected: list[int], correct: list[int]) -> bool`
  - `compute_score(items: list[QuizItem]) -> Score`
  - `missed_question_ids(items: list[QuizItem]) -> list[int]`

- [ ] **Step 1: Scaffold.** `uv init --app backend --python ">=3.12"` (or hand-write `pyproject.toml`), then in `backend/`: `uv add fastapi uvicorn anthropic` and `uv add --dev pytest httpx`. Add `[tool.pytest.ini_options] pythonpath = ["."]`. `.gitignore`: `.venv/`, `__pycache__/`, `backend/.env`, `*.db`, `node_modules/`, `dist/`. `.env.example` contains `ANTHROPIC_API_KEY=`. Delete any `main.py`/`hello.py` uv generated at the backend root.

- [ ] **Step 2: Write the failing tests** in `tests/test_quiz.py`:

```python
G = lambda n: Skill(name=n, kind="gap")
M = lambda n: Skill(name=n, kind="matched")

def test_split_70_30_even_within_group():
    out = dict((s.name, c) for s, c in split_counts(30, 70, [G("k8s"), G("kafka"), G("gql"), M("c#"), M("aws")]))
    assert out == {"k8s": 7, "kafka": 7, "gql": 7, "c#": 5, "aws": 4}
    assert sum(out.values()) == 30

def test_split_all_to_matched_when_no_gaps():
    out = split_counts(30, 70, [M("c#")])
    assert out == [(M("c#"), 30)]

def test_split_all_to_gaps_when_no_matched():
    assert sum(c for _, c in split_counts(30, 70, [G("a"), G("b")])) == 30

def test_split_ratio_extremes():
    assert all(s.kind == "gap" for s, _ in split_counts(30, 100, [G("a"), M("b")]))
    assert all(s.kind == "matched" for s, _ in split_counts(30, 0, [G("a"), M("b")]))

def test_split_drops_zero_count_skills():
    skills = [G(f"s{i}") for i in range(40)]
    out = split_counts(30, 100, skills)
    assert len(out) == 30 and all(c == 1 for _, c in out)

def test_is_correct_exact_set_only():
    assert is_correct([2, 0], [0, 2])
    assert not is_correct([0], [0, 2])
    assert not is_correct([0, 1, 2], [0, 2])

def test_score_excludes_flagged_and_counts_unanswered_as_wrong():
    # build 3 QuizItems: correct answer, flagged-wrong, unanswered (skill "kafka", gap)
    score = compute_score(items)
    assert (score.correct, score.total) == (1, 2)
    assert score.per_skill == [SkillScore(skill="kafka", kind="gap", correct=1, total=2)]

def test_missed_ids_skip_flagged_and_correct():
    assert missed_question_ids(items) == [<id of the wrong, unflagged one>]
```

- [ ] **Step 3: Run** `uv run pytest tests/test_quiz.py -v` → FAIL (import errors).

- [ ] **Step 4: Implement** `models.py` and `quiz.py`. `split_counts`: `n_gap = round(total * gap_ratio / 100)` if both groups non-empty, else all to the non-empty group; within a group, `divmod(n, len(group))`, the first `remainder` skills get +1; drop zero counts; return gaps first, then matched, in input order. `compute_score` totals per skill in first-seen order; unanswered non-flagged questions count in `total`.

- [ ] **Step 5: Run** `uv run pytest -v` → all PASS.

- [ ] **Step 6: Commit** `feat(backend): scaffold, models and quiz logic`.

---

### Task 2: SQLite data layer

**Files:**
- Create: `backend/app/db.py`
- Test: `backend/tests/test_db.py`

**Interfaces:**
- Consumes: Task 1 models, `compute_score`.
- Produces (`app/db.py`), every function takes `conn: sqlite3.Connection` first:
  - `connect(path: str) -> sqlite3.Connection` — `check_same_thread=False`, `row_factory=sqlite3.Row`, `PRAGMA foreign_keys=ON`, runs `CREATE TABLE IF NOT EXISTS` for all tables.
  - `get_profile(conn) -> dict | None` (`{"text": str | None, "pdf_b64": str | None}`), `save_profile(conn, text: str | None, pdf_b64: str | None) -> None` (single row, upsert)
  - `create_session(conn, job_text: str, analysis: Analysis) -> int`
  - `get_session(conn, session_id: int) -> SessionOut | None`
  - `list_sessions(conn) -> list[SessionSummary]` (newest first, each with its quizzes newest first and their scores)
  - `update_skills(conn, session_id: int, skills: list[Skill]) -> None`
  - `create_quiz(conn, session_id: int, gap_ratio: int, skills: list[Skill], questions: list[GeneratedQuestion]) -> int` — one transaction
  - `create_retake(conn, quiz_id: int, question_ids: list[int]) -> int` — new quiz row with `retake_of=quiz_id`, same session, links existing question ids in the given order
  - `get_quiz(conn, quiz_id: int) -> QuizOut | None`
  - `save_answer(conn, quiz_id: int, question_id: int, selected: list[int], is_correct: bool) -> None` — raises `AlreadyAnswered` on a second answer; sets `quizzes.completed_at` when every linked question is answered
  - `set_flag(conn, question_id: int, flagged: bool) -> bool` (False if no such question)
  - `class AlreadyAnswered(Exception)`
- Produces (add to `app/models.py`):
  - `SessionOut`: `id: int`, `title: str`, `company: str | None`, `seniority: str`, `skills: list[Skill]`, `created_at: str`
  - `QuizSummary`: `id: int`, `retake_of: int | None`, `created_at: str`, `completed_at: str | None`, `score: Score`
  - `SessionSummary(SessionOut)` + `quizzes: list[QuizSummary]`
  - `QuizOut`: `id: int`, `session_id: int`, `retake_of: int | None`, `created_at: str`, `completed_at: str | None`, `items: list[QuizItem]`, `score: Score`

Schema (timestamps as ISO-8601 UTC strings; JSON columns as TEXT):

```sql
profile(id INTEGER PRIMARY KEY CHECK (id = 1), text TEXT, pdf_b64 TEXT, updated_at TEXT NOT NULL)
prep_sessions(id INTEGER PRIMARY KEY, job_text TEXT NOT NULL, title TEXT NOT NULL, company TEXT,
              seniority TEXT NOT NULL, skills_json TEXT NOT NULL, created_at TEXT NOT NULL)
quizzes(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES prep_sessions(id),
        gap_ratio INTEGER NOT NULL, skills_json TEXT NOT NULL, retake_of INTEGER REFERENCES quizzes(id),
        created_at TEXT NOT NULL, completed_at TEXT)
questions(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES prep_sessions(id),
          skill TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, options_json TEXT NOT NULL,
          correct_json TEXT NOT NULL, explanation TEXT NOT NULL, flagged INTEGER NOT NULL DEFAULT 0)
quiz_questions(quiz_id INTEGER NOT NULL REFERENCES quizzes(id), question_id INTEGER NOT NULL REFERENCES questions(id),
               position INTEGER NOT NULL, PRIMARY KEY (quiz_id, question_id))
answers(quiz_id INTEGER NOT NULL, question_id INTEGER NOT NULL, selected_json TEXT NOT NULL,
        is_correct INTEGER NOT NULL, answered_at TEXT NOT NULL, PRIMARY KEY (quiz_id, question_id),
        FOREIGN KEY (quiz_id, question_id) REFERENCES quiz_questions(quiz_id, question_id))
```

- [ ] **Step 1: Write the failing tests** (`conn = connect(str(tmp_path / "t.db"))` fixture):
  - `test_profile_roundtrip_overwrites`: save text "a", then pdf "b" with text None → `get_profile` == `{"text": None, "pdf_b64": "b"}`.
  - `test_session_roundtrip_and_skill_update`: `create_session` then `update_skills` → `get_session(...).skills` equals the new list.
  - `test_create_quiz_and_get_items_in_order`: 3 generated questions → `get_quiz` items in insert order, `answer is None`, `score.total == 3`.
  - `test_answer_once_then_already_answered`: second `save_answer` raises `AlreadyAnswered`; stored answer unchanged.
  - `test_completed_at_set_after_last_answer`: `completed_at` is None after 2 of 3, set after 3.
  - `test_retake_links_same_rows_and_flag_is_shared`: retake of question X; `set_flag(X, True)` → both `get_quiz(original)` and `get_quiz(retake)` show `flagged=True` and both scores drop it from `total`.
  - `test_list_sessions_newest_first_with_quiz_scores`.

- [ ] **Step 2: Run** `uv run pytest tests/test_db.py -v` → FAIL.

- [ ] **Step 3: Implement** `db.py`. `AlreadyAnswered` = catch `sqlite3.IntegrityError` on the answers insert. `get_quiz` builds `QuizItem`s then calls `compute_score`.

- [ ] **Step 4: Run** `uv run pytest -v` → all PASS.

- [ ] **Step 5: Commit** `feat(backend): sqlite data layer`.

---

### Task 3: Claude integration

**Files:**
- Create: `backend/app/ai.py`
- Test: `backend/tests/test_ai.py`

**Interfaces:**
- Consumes: `Analysis`, `GeneratedQuiz`, `Skill`.
- Produces (`app/ai.py`):
  - `class AIError(Exception)` — message is user-readable
  - `analyze(job_text: str, profile_text: str | None, profile_pdf_b64: str | None) -> Analysis`
  - `generate_questions(seniority: str, plan: list[tuple[Skill, int]]) -> list[GeneratedQuestion]`
  - `build_analyze_content(job_text, profile_text, profile_pdf_b64) -> list[dict]` and `build_generate_prompt(seniority, plan) -> str` (pure, tested)

SDK usage (from the claude-api skill docs; verify against the installed SDK with one real call in Task 7):

```python
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
with client.beta.messages.stream(
    model="claude-opus-5-5",
    max_tokens=64000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",
    output_config={"effort": "high"},      # analyze uses "medium"
    output_format=GeneratedQuiz,           # Analysis for analyze
    system=SYSTEM_PROMPT,
    messages=[{"role": "user", "content": content}],
) as stream:
    msg = stream.get_final_message()
if msg.stop_reason in ("refusal", "max_tokens"): raise AIError(...)
result = msg.parsed_output
```

If the beta stream helper rejects `output_format` in the installed SDK version, drop to `client.messages.stream(...)` without `betas`/`fallbacks` and note it in the commit message. PDF goes in as `{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": b64}}` **before** the text block. Wrap `anthropic.APIError`, `pydantic.ValidationError` and the stop reasons above into `AIError`.

Prompt requirements (exact wording is the implementer's):
- Analyze: list only skills the job requires; label each `gap` (not evidenced in the profile) or `matched`; treat synonyms/sub-technologies as matched when the profile clearly shows them; seniority from title + responsibilities.
- Generate: exactly `count` questions per listed skill, with the given `kind` echoed back; difficulty for `seniority`; concept questions only, no code blocks; exactly 4 options; 1–4 correct; when more than one is correct the question text ends with "(Select all that apply)"; plausible distractors; `explanation` 2–5 sentences covering why the correct options are right and the misconception behind the wrong ones.

- [ ] **Step 1: Write the failing tests**:

```python
def test_generated_question_rejects_three_options(): ValidationError on options of len 3
def test_generated_question_rejects_out_of_range_index(): correct=[4] -> ValidationError
def test_generated_question_rejects_empty_and_duplicate_correct(): [] and [1, 1] -> ValidationError

def test_analyze_content_puts_pdf_before_text():
    c = build_analyze_content("JOB", None, "QkFTRTY0")
    assert c[0]["type"] == "document" and c[0]["source"]["data"] == "QkFTRTY0"
    assert "JOB" in c[-1]["text"]

def test_analyze_content_text_profile_has_no_document():
    c = build_analyze_content("JOB", "PROFILE", None)
    assert all(b["type"] == "text" for b in c) and "PROFILE" in c[-1]["text"]

def test_generate_prompt_lists_each_skill_count_and_seniority():
    p = build_generate_prompt("senior", [(Skill(name="Kafka", kind="gap"), 7), (Skill(name="C#", kind="matched"), 3)])
    assert "Kafka" in p and "7" in p and "C#" in p and "senior" in p
```

(The three `GeneratedQuestion` validator tests can live here even though the validator is in `models.py`.)

- [ ] **Step 2: Run** `uv run pytest tests/test_ai.py -v` → FAIL.

- [ ] **Step 3: Implement** `ai.py`. Create the client lazily inside the functions (so importing `app.ai` without a key works in tests).

- [ ] **Step 4: Run** `uv run pytest -v` → all PASS.

- [ ] **Step 5: Commit** `feat(backend): Claude analyze and generate calls`.

---

### Task 4: API routes

**Files:**
- Create: `backend/app/main.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: everything above. Routes call `ai.analyze(...)` / `ai.generate_questions(...)` through the module (`from app import ai`), so tests can `monkeypatch.setattr(ai, "analyze", fake)`.
- DB: dependency `get_conn()` yields `db.connect(os.environ.get("INTERVUE_DB", "intervue.db"))` and closes it; tests override via `app.dependency_overrides[get_conn]`.
- Produces (all JSON, prefix `/api`):

| Method + path | Body | Returns | Errors |
|---|---|---|---|
| `GET /api/profile` | – | `{"text": str \| null, "has_pdf": bool}` | – |
| `POST /api/sessions` | `{job_text, profile_text?, profile_pdf_b64?}` | `SessionOut` | 400 blank job / no profile / bad PDF; 502 `AIError` |
| `GET /api/sessions` | – | `list[SessionSummary]` | – |
| `GET /api/sessions/{id}` | – | `SessionOut` | 404 |
| `PUT /api/sessions/{id}/skills` | `{skills: list[Skill]}` | `SessionOut` | 404; 422 duplicate names (case-insensitive) |
| `POST /api/sessions/{id}/quizzes` | `{skills: list[Skill] (min 1), gap_ratio: int 0–100}` | `QuizOut` | 404; 422; 502 |
| `GET /api/quizzes/{id}` | – | `QuizOut` | 404 |
| `POST /api/quizzes/{id}/answers` | `{question_id, selected: list[int] (1–4 unique, 0–3)}` | `{is_correct, correct, explanation}` | 404 question not in quiz; 409 already answered |
| `PUT /api/questions/{id}/flag` | `{flagged: bool}` | `{flagged}` | 404 |
| `POST /api/quizzes/{id}/retake` | – | `QuizOut` | 404; 409 quiz not completed; 400 nothing to retake |

Rules:
- `POST /api/sessions`: `job_text.strip()` empty → 400 "Job description is empty". Profile resolution: pasted text or PDF in the body wins and is saved via `save_profile`; else the saved profile; else 400 "Paste your profile or upload a PDF". PDF check: base64-decodes, starts with `b"%PDF"`, decoded size ≤ 10 MB, else 400 "Profile must be a PDF under 10 MB".
- `POST .../quizzes`: `plan = split_counts(QUESTION_COUNT, gap_ratio, skills)`, `ai.generate_questions(session.seniority, plan)`, then `create_quiz`. Nothing is written if the AI call fails.
- Retake: `missed_question_ids`, `random.shuffle`, `create_retake`.

- [ ] **Step 1: Write the failing tests** (TestClient; fake `ai.analyze` returns a fixed `Analysis` with skills Kafka(gap), C#(matched); fake `ai.generate_questions` returns one valid `GeneratedQuestion` per planned count, `correct=[0]`):
  - `test_create_session_uses_and_saves_pasted_profile` → 200; `GET /api/profile` text equals pasted.
  - `test_create_session_falls_back_to_saved_profile` → second call with no profile succeeds and fake `analyze` received the saved text.
  - `test_create_session_requires_profile` → fresh DB, no profile → 400.
  - `test_create_session_rejects_blank_job` → `"   "` → 400.
  - `test_create_session_rejects_bad_pdf` → base64 of `b"hello"` → 400, fake `analyze` not called.
  - `test_breakdown_rejects_duplicate_names` → `[Kafka gap, kafka matched]` → 422; `GET` session unchanged.
  - `test_create_quiz_has_30_questions_split_70_30` → 21 gap / 9 matched.
  - `test_create_quiz_ai_error_saves_nothing` → fake raises `AIError("boom")` → 502 with detail "boom"; `GET /api/sessions` shows 0 quizzes.
  - `test_answer_reveals_correct_and_explanation`.
  - `test_answer_twice_is_409`.
  - `test_answer_for_question_not_in_quiz_is_404`.
  - `test_flag_excludes_from_score` → flag one wrong answer; quiz `score.total` drops by 1.
  - `test_retake_requires_completed_quiz` → 409 before finishing.
  - `test_retake_contains_only_missed_unflagged` → answer 3 wrong, flag 1 → retake has the other 2 question ids, `retake_of` set.
  - `test_retake_with_nothing_missed_is_400`.

- [ ] **Step 2: Run** `uv run pytest tests/test_api.py -v` → FAIL.

- [ ] **Step 3: Implement** `main.py`. Map `AIError` → 502, `AlreadyAnswered` → 409.

- [ ] **Step 4: Run** `uv run pytest -v` → all PASS.

- [ ] **Step 5: Commit** `feat(backend): REST API`.

---

### Task 5: Frontend scaffold, start-session and review screens

**Files:**
- Create: `frontend/` via `npm create vite@latest frontend -- --template react-ts`; then `npm i react-router-dom`
- Modify: `frontend/vite.config.ts` (proxy `"/api": "http://127.0.0.1:8000"`), `frontend/src/App.tsx`, `frontend/src/index.css` (replace template styles with a few plain readable rules); delete template assets/`App.css`.
- Create: `frontend/src/api.ts`, `frontend/src/learningMode.ts`, `frontend/src/pages/NewSession.tsx`, `frontend/src/pages/Review.tsx`

**Interfaces:**
- Consumes: Task 4 routes and shapes.
- Produces:
  - `api.ts`: TS types `Kind`, `Skill`, `SessionOut`, `SessionSummary`, `QuizSummary`, `Question`, `Answer`, `QuizItem`, `Score`, `SkillScore`, `QuizOut`, `AnswerResult` mirroring the Pydantic models field-for-field; functions `getProfile()`, `createSession(body)`, `listSessions()`, `getSession(id)`, `putSkills(id, skills)`, `createQuiz(sessionId, skills, gapRatio)`, `getQuiz(id)`, `submitAnswer(quizId, questionId, selected)`, `setFlag(questionId, flagged)`, `retake(quizId)`. A shared `request<T>()` throws `Error(detail)` from the JSON body on non-2xx.
  - `learningMode.ts`: `useLearningMode(): [boolean, (v: boolean) => void]`, localStorage key `"intervue.learningMode"`, default `true`.
  - Routes in `App.tsx`: `/` Home (Task 7; placeholder link to `/new` for now), `/new` NewSession, `/sessions/:id` Review, `/quizzes/:id` Quiz (Task 6), `/quizzes/:id/results` Results (Task 6).

Screens:
- **NewSession:** job textarea; profile textarea pre-filled from `getProfile().text`; file input `accept="application/pdf"` (read with `FileReader.readAsDataURL`, strip the `data:...;base64,` prefix); hint "Saved profile will be used" when `has_pdf` and nothing new given. **Analyze** button disabled while pending, shows "Analyzing…"; on success navigate to `/sessions/:id`; show `Error.message` on failure.
- **Review:** header "Title — Company (seniority)". Two lists, Gaps and Matched; each skill row has a checkbox (ticked by default, local state only) and a "move to matched/gaps" button. An "Add skill" text input + gap/matched select + Add. Move/add call `putSkills` immediately and use the returned session. Slider `<input type="range" min=0 max=100 step=5>` default 70 with "70 / 30" label. Learning mode checkbox via `useLearningMode`. **Generate quiz** disabled when no skill is ticked or while pending ("Generating… this can take a minute"); on success navigate to `/quizzes/:id`. Empty analysis (no skills) shows "No required skills found — add some above."

- [ ] **Step 1:** Scaffold, proxy, router, `api.ts`, `learningMode.ts`, both pages.
- [ ] **Step 2: Verify** `npm run build` in `frontend/` → exits 0 (type-check passes).
- [ ] **Step 3: Verify in browser** with the backend running (`uv run --env-file .env uvicorn app.main:app --reload` in `backend/`) and `npm run dev`: paste a real job + profile → Review screen shows the breakdown; move a skill, add "Terraform" as gap, reload the page → changes persist; adding "terraform" again shows the 422 message.
- [ ] **Step 4: Commit** `feat(frontend): new session and skill review screens`.

---

### Task 6: Quiz and results screens

**Files:**
- Create: `frontend/src/pages/Quiz.tsx`, `frontend/src/pages/Results.tsx`
- Modify: `frontend/src/App.tsx` (wire routes)

**Interfaces:**
- Consumes: `getQuiz`, `submitAnswer`, `setFlag`, `retake`, `useLearningMode`.

Behaviour:
- **Quiz:** load quiz; start at the first item with `answer === null` (resume); if none, redirect to results. Shows "n / total", the question text, and radios when `correct.length === 1`, checkboxes otherwise. Learning-mode toggle visible. **Next** disabled until something is selected and while submitting.
  - Learning mode ON: Next → `submitAnswer` → show ✓/✗, mark correct options and the user's wrong picks, show `explanation`, and a "This question looks wrong" flag toggle; Next again → following question.
  - OFF: Next → `submitAnswer` → straight to the following question.
  - After the last answer → navigate to `/quizzes/:id/results`.
  - On 409 (already answered, e.g. another tab) → reload the quiz and continue from the next unanswered item.
- **Results:** overall `score.correct / score.total`; per-skill table split into Gaps and Matched; list of wrong answers (question, your answer, correct answer, explanation); every listed question has the flag toggle and flagged ones show a "flagged" marker (toggling re-fetches the quiz so the score updates). Buttons: **Retake missed questions** (hidden when nothing is missed; navigates to the new quiz), **New quiz for this job** (→ `/sessions/:sessionId`), **Home**.

- [ ] **Step 1:** Implement both pages.
- [ ] **Step 2: Verify** `npm run build` → exits 0.
- [ ] **Step 3: Verify in browser:** take a generated quiz with learning mode on for 3 questions, flip it off for 2, close the tab mid-quiz, reopen `/quizzes/:id` → resumes at the right question. Double-click Next fast → only one answer recorded. Finish → results; flag a wrong one → score total drops; Retake missed → new quiz with only the missed, unflagged questions.
- [ ] **Step 4: Commit** `feat(frontend): quiz and results screens`.

---

### Task 7: History home, README, end-to-end check

**Files:**
- Create: `frontend/src/pages/Home.tsx`, `README.md`
- Modify: `frontend/src/App.tsx`

Behaviour:
- **Home:** "New prep session" button (→ `/new`). List from `listSessions()`: per session "Title — Company", date, and its quizzes (label "Quiz" or "Retake", date, `score.correct/score.total`, "in progress" when `completed_at` is null). Click a quiz → `/quizzes/:id` if in progress, else results. Click the session → `/sessions/:id` (start a new quiz for this job). Empty state: "No prep sessions yet."
- **README:** prerequisites (Python 3.12+, uv, Node 24), `cp backend/.env.example backend/.env` and set the key, backend run command, frontend run command, `uv run pytest`, and a note that LinkedIn input is copy-paste / "Save to PDF".

- [ ] **Step 1:** Implement Home and README.
- [ ] **Step 2: Verify** `uv run pytest -v` (backend) all PASS and `npm run build` (frontend) exits 0.
- [ ] **Step 3: End-to-end with the real API** (one analyze + one generate call, roughly a few tens of cents): new session with a real job description and the LinkedIn PDF → review → generate → quiz shows 30 questions with 4 options each, multi-answer ones say "(Select all that apply)" → finish → results → Home lists it. Confirm the SDK call shape from Task 3 worked as written (beta stream + `output_format` + fallbacks); if it needed the fallback path, record that in the README.
- [ ] **Step 4: Commit** `feat: history home and README`.
