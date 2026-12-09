# AGENTS.md

Intervue is a single-user, local interview-prep app. You paste a job description and your profile
(text or LinkedIn "Save to PDF"). Claude splits the job's skills into **gaps** (not on the profile)
and **matched**, then generates a ~30-question multiple-choice quiz with a teaching note on every
question. Quizzes, answers and flags are saved, so you can come back over several days and retake
the questions you missed.

- Spec (the authority on behaviour): `docs/superpowers/specs/2026-11-30-intervue-mvp-design.md`
- Open work: GitHub issues on `vitalicrv/intervue`

## Layout

```
backend/   FastAPI + Pydantic, stdlib sqlite3, anthropic SDK (Python 3.12+, uv)
  app/models.py   all Pydantic shapes: what Claude must return and what the API returns
  app/quiz.py     pure logic: gaps/matched split, scoring, missed-question selection
  app/db.py       SQLite schema and every query (no ORM)
  app/ai.py       the two Claude calls (analyze, generate) and their prompts
  app/main.py     FastAPI routes under /api
  tests/          pytest, one file per module above
frontend/  React + TypeScript, Vite (Node 24)
  src/api.ts      TS types mirroring the Pydantic models, plus fetch helpers
  src/pages/      Home, NewSession, Review, Quiz, Results
```

## Commands

Run these from the repo root. The shell is PowerShell on Windows.

```powershell
uv run --directory backend pytest                 # backend tests
npm run build --prefix frontend                   # frontend type-check + build
npm run lint --prefix frontend                    # oxlint
uv run --directory backend --env-file .env uvicorn app.main:app --port 8000   # backend
npm run dev --prefix frontend                     # frontend, http://localhost:5173 (proxies /api)
```

`.claude/launch.json` defines `backend` and `frontend` for the desktop app's preview. Don't add
`--reload` to uvicorn: its reload worker never starts on this Windows setup.

## Rules

- **Tests never call the Claude API.** Stub `app.ai.analyze` / `app.ai.generate_questions` with
  `monkeypatch`. Routes call them through the module (`ai.analyze(...)`) so the stubs take effect.
  Keep it that way.
- **Write tests first** for backend logic: reproduce the behaviour or bug, watch the test fail,
  then fix it.
- **Change a shape in both places.** A field changed in `app/models.py` must also change in
  `frontend/src/api.ts`.
- **One model constant.** `MODEL` in `app/ai.py` (currently `claude-sonnet-5-5`). Calls use
  `client.beta.messages.stream(...)` with `output_format=<PydanticModel>` and server-side refusal
  fallbacks. Wrap every SDK failure in `AIError`, which the API turns into a 502 with a
  user-readable message.
- **Never save a half-built quiz.** All AI calls complete before anything is written to the DB.
- **Spec rules that must hold:**
  - 4 options per question; one or more are correct.
  - Scoring is all-or-nothing.
  - Flagged questions don't count in the score or in "retake missed".
  - An answer is written once; a second answer gets 409.
  - A flag belongs to the question row, and retakes link to the existing rows instead of
    copying them.
- **Secrets.** `ANTHROPIC_API_KEY` lives only in `backend/.env`, which is git-ignored, as is
  `*.db`. Never commit either, and never put a real key in a test.
- **Keep it small.** Single user, local. Don't add auth, an ORM, or a state or form library unless
  an issue asks for it.

## Git

- Trunk-based. `main` is always deployable.
- Work on a short-lived branch (`feat/...`, `fix/...`) and open a PR into `main`.
- Use Conventional Commit messages (`feat(backend): ...`, `fix(frontend): ...`).
- CI: PRs into `main` run three checks (`Backend tests`, `Frontend build`, `Frontend lint`) from
  `.github/workflows/ci.yml`, and `main` requires them. Deploy (merging to `main` deploys to dev;
  a `v*` tag deploys to prod) is still planned in issue #14.
