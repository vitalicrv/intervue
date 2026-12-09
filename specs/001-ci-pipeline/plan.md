# Implementation Plan: Continuous Integration Pipeline

**Branch**: `feat/ci-pipeline` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-ci-pipeline/spec.md`

## Summary

Run the three checks from the constitution's merge gate (backend tests, frontend build, frontend
lint) automatically on every pull request into `main` and on every push to `main`, as three
independent, clearly named GitHub Actions jobs. The existing ruleset on `main` is then extended
(by the owner) to require a pull request and those checks, and the docs that say "CI/CD is
planned" are updated. Deploying to dev and prod is out of scope until hosting exists (issue #12).
The change is one workflow file plus documentation; no application code changes.

## Technical Context

**Language/Version**: Python 3.12 (pinned by `backend/.python-version`), Node 24; workflow YAML

**Primary Dependencies**: GitHub Actions: `actions/checkout@v7`, `actions/setup-node@v7`,
`astral-sh/setup-uv@v10.4.2`. No new project dependencies.

**Storage**: N/A (CI holds no data; backend tests use a local SQLite file inside the runner)

**Testing**: The workflow is verified by running it (see [quickstart.md](quickstart.md)): all
checks green on a clean PR, each one forced red in turn, and a broken workflow file blocking the
merge. The pipeline runs the existing `pytest` suite (48 tests) and adds no backend logic, so
there is no new unit test to write first.

**Target Platform**: GitHub-hosted Linux runners (`ubuntu-latest`)

**Project Type**: Web application (FastAPI backend + React/Vite frontend), CI configuration only

**Performance Goals**: Results within 10 minutes of the last push (spec SC-002); local baseline is
about 6-8 s of tests plus a 1 s build, so the expectation is a few minutes including setup

**Constraints**: No secrets and no real Claude API calls in any check; 15-minute limit per job;
read-only token permissions; must run from a clean checkout using the lock files

**Scale/Scope**: One workflow file, three jobs, one repository, one maintainer

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle / rule | Status | Note |
|------------------|--------|------|
| I. Tests never call the Claude API | PASS | Checks have no `ANTHROPIC_API_KEY`; a test that tried a real call would fail rather than spend money (verified: 48 tests pass with the key unset) |
| II. Test-first for backend logic | PASS (n/a) | No backend logic changes. The pipeline's own proof is the red/green runs in the quickstart |
| III. Shared shapes change in both places | PASS (n/a) | No model or API shape touched |
| IV. One model constant, wrapped failures | PASS (n/a) | `ai.py` untouched |
| V. Never save a half-built quiz | PASS (n/a) | No data path touched |
| VI. Quiz rules always hold | PASS (n/a) | Tests that enforce them now run on every PR |
| VII. Keep it small | PASS | One file, built-in caching only, no matrix, no `workflow_call`, no new tools or dependencies |
| Secrets | PASS | No `secrets.*` referenced; `contents: read` only |
| Stack | PASS | Python 3.12 via `.python-version`, Node 24, `uv` |
| Merge gate | PASS | The three checks are exactly `pytest`, `npm run build`, `npm run lint` |
| Development Workflow: CI/CD bullet | **AMENDMENT** | Says "Until it exists, the gate is run locally"; becomes wrong. Fixed by a PATCH amendment (1.0.0 to 1.0.1) in the same PR, as the constitution's governance requires. A planned change, not a violation |

Result: no unjustified violations; Complexity Tracking is empty.

**Post-design re-check**: unchanged. The review removed `workflow_call` and the separate data
model, which only makes the design smaller.

## Project Structure

### Documentation (this feature)

```text
specs/001-ci-pipeline/
├── plan.md              # This file
├── research.md          # Phase 0: decisions and verified facts
├── quickstart.md        # Phase 1: how to prove it works
├── contracts/
│   └── ci-checks.md     # Phase 1: check names, triggers, states, ruleset payload
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Phase 2 (/speckit-tasks, not created here)
```

There is no `data-model.md`: the feature stores no application data, and the Check and Pull
Request entities are described in the spec and the contract's "Check states".

### Source Code (repository root)

```text
.github/
└── workflows/
    └── ci.yml                         # NEW: three jobs (Backend tests, Frontend build, Frontend lint)

.specify/memory/constitution.md        # EDIT: CI/CD and merge-gate wording, version 1.0.1
AGENTS.md                              # EDIT: Git section says PR checks exist; deploy still planned
README.md                              # EDIT: one line pointing at the checks
```

**Structure Decision**: Keep the existing `backend/` and `frontend/` layout untouched. The only
new directory is `.github/workflows/`, which GitHub requires. One workflow file with three jobs
rather than three files, so triggers, permissions and concurrency are stated once.

## Out of Scope (recorded so it is not lost)

- Deploy to dev on merge and to prod on a `v*` tag with approval, plus per-environment secrets
  (spec Story 4; waits for hosting, issue #12). When it comes, add it to `ci.yml` with `needs`.
- Extending the existing `default-branch-ruleset` (required PR, required checks, owner bypass):
  an owner action after the first green run (spec FR-011), documented in the contract and
  quickstart.
- The two existing oxlint warnings in `frontend/src/pages/Quiz.tsx` (they do not fail lint).
- SHA-pinning actions and Dependabot for actions.

## Delivery notes

- The delivering pull request references the ticket as `Refs #14`, not `Closes #14`, so the ticket
  stays open for the deploy work.

## Complexity Tracking

No constitution violations to justify.
