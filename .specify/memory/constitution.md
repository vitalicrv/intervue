# Intervue Constitution

## Core Principles

### I. Tests Never Call the Claude API
Automated tests MUST NOT make a real call to the Claude API. Tests stub `app.ai.analyze` and
`app.ai.generate_questions` with `monkeypatch`. Routes MUST call them through the module
(`ai.analyze(...)`, not `from app.ai import analyze`) so the stubs take effect. A real API key
MUST NOT appear in any test, fixture or snapshot.

Rationale: tests stay free, fast and deterministic, and no secret can leak through them.

### II. Test-First for Backend Logic (NON-NEGOTIABLE)
Backend logic (scoring, gaps/matched split, missed-question selection, flag exclusion, DB
queries, routes) MUST be written test-first: reproduce the behaviour or bug in a test, watch it
fail, then make it pass. There is one pytest file per backend module under `backend/tests/`.

Rationale: the quiz is a learning tool, and a wrong score or answer key teaches the wrong
thing, so the logic that decides them has to be pinned down by tests before it is written.

### III. Shared Shapes Change in Both Places
`backend/app/models.py` is the single source of every shape Claude must return and the API
returns. `frontend/src/api.ts` mirrors it. A field added, removed or renamed in one MUST be
changed in the other in the same change.

Rationale: the two are kept in sync by hand, so drift is a silent runtime bug.

### IV. One Model Constant, Wrapped Failures
The Claude model is named once, in the `MODEL` constant in `backend/app/ai.py`; no other file
names a model. Calls MUST use `client.beta.messages.stream(...)` with
`output_format=<PydanticModel>` and server-side refusal fallbacks. Every SDK failure MUST be
wrapped in `AIError`, which the API turns into a 502 with a user-readable message.

Rationale: a model change is a one-line edit, and the user always sees a clear, retryable
error instead of a stack trace.

### V. Never Save a Half-Built Quiz
All AI calls for an operation MUST complete successfully before anything is written to the
database. A failed or partial generation leaves no rows behind.

Rationale: a half-built quiz cannot be told from a finished one and would be taken at face
value by the user.

### VI. Quiz Rules Always Hold
These rules from the MVP spec MUST hold in code, tests and any new feature:

- Every question has exactly 4 options, and one or more of them are correct.
- Scoring is all-or-nothing per question: correct only if the selected options exactly match
  the correct set.
- Flagged questions are excluded from the score and from "retake missed".
- An answer is written once; a second answer for the same quiz and question returns 409.
- A flag belongs to the question row. Retakes link to the existing question rows instead of
  copying them, so a flag shows up in every quiz that contains the question.

Rationale: these are what make the quiz trustworthy and let it be taken over several days.
Spec: `docs/superpowers/specs/2026-11-30-intervue-mvp-design.md`.

### VII. Keep It Small
Intervue is a single-user, local app. Auth, an ORM, and state or form libraries MUST NOT be
added unless a GitHub issue asks for them. Storage uses the standard-library `sqlite3` module
with plain SQL in `backend/app/db.py`.

Rationale: the app has one user and a handful of tables, so extra layers cost more than they
save.

## Additional Constraints

- **Secrets.** `ANTHROPIC_API_KEY` lives only in `backend/.env`, which is git-ignored, as is
  `*.db`. Neither is ever committed, and the key is never sent to the browser.
- **Stack.** Backend: Python 3.12+ managed with `uv`, FastAPI, Pydantic, the `anthropic` SDK.
  Frontend: React, TypeScript and Vite on Node 24. The API lives under `/api`.
- **Runs locally.** One command starts the backend and one starts the frontend (see
  `AGENTS.md`). Do not add `--reload` to uvicorn; its reload worker does not start on the
  author's Windows setup.

## Development Workflow

- **Branching.** Trunk-based: `main` is always deployable. Work happens on a short-lived
  branch (`feat/...`, `fix/...`, `chore/...`) and lands through a pull request into `main`.
- **Commits.** Conventional Commit messages, for example `feat(backend): ...` or
  `fix(frontend): ...`.
- **Merge gate.** Before merge, `uv run --directory backend pytest`,
  `npm run build --prefix frontend` and `npm run lint --prefix frontend` MUST all pass.
- **CI/CD.** Pull requests into `main` run the merge gate above automatically as three checks
  (`.github/workflows/ci.yml`), and `main` requires them. Deploying to dev on merge and to prod
  on a `v*` tag is still planned (issue #25, deferred until hosting exists, issue #12).

## Governance

This constitution supersedes other practices in this repository. `AGENTS.md` is the runtime
guidance file for day-to-day commands and layout; if the two conflict, the constitution wins
and `AGENTS.md` is corrected.

- **Amendments** are made by pull request that edits this file, states why, and bumps the
  version below.
- **Versioning** follows semantic versioning. MAJOR: a principle is removed or redefined in a
  backward-incompatible way. MINOR: a principle or section is added or materially expanded.
  PATCH: wording or clarification only.
- **Compliance.** Every pull request and review MUST check the change against these principles.
  Any departure MUST be called out in the PR description with its justification.

**Version**: 1.0.2 | **Ratified**: 2026-12-09 | **Last Amended**: 2026-12-09
