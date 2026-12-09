---

description: "Task list for the CI pipeline (issue #14, CI part)"
---

# Tasks: Continuous Integration Pipeline

**Input**: Design documents from `/specs/001-ci-pipeline/`

**Prerequisites**: plan.md, spec.md, research.md, contracts/ci-checks.md, quickstart.md
(no data-model.md: the feature stores no application data)

**Tests**: No unit tests are requested. This feature adds no backend logic; it runs the existing
48 tests. The "tests" here are the verification steps from `quickstart.md`, written as tasks
(step numbers in brackets). A check that cannot fail proves nothing, so each check is forced red
once.

**Organization**: Grouped by user story. User Story 4 (deploy to dev and prod) is deferred by
decision and has no tasks.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: US1, US2, US3 map to the stories in `spec.md`
- **Owner action**: changes a repository setting or posts to GitHub; it is done by the repository
  owner, or only after the owner approves in chat. Claude does not apply it unasked.

## Path Conventions

Repo root `C:\Development\intervue`; commands are PowerShell. Work happens on `feat/ci-pipeline`.

---

## Phase 1: Setup

**Purpose**: Confirm the starting point before writing anything.

- [X] T001 Run the local baseline from quickstart step 1 (`uv run --locked --directory backend pytest`, `npm ci --prefix frontend`, `npm run build --prefix frontend`, `npm run lint --prefix frontend`) with `ANTHROPIC_API_KEY` unset, and confirm all pass. Record nothing; if anything fails, stop and fix it first so a CI failure later is not blamed on the pipeline.

## Phase 2: Foundational

None. The only prerequisite is T001.

---

## Phase 3: User Story 1 - Every pull request is checked automatically (Priority: P1) 🎯 MVP

**Goal**: Backend tests, frontend build and frontend lint run on every PR into `main` and every push to `main`, each as its own named check.

**Independent Test**: Open a PR with a trivial change and see `Backend tests`, `Frontend build` and `Frontend lint` all pass; break each in turn and see only that one fail.

### Implementation for User Story 1

All three jobs live in one file, so these are sequential (no [P]). Names, steps and the concurrency block are fixed in `contracts/ci-checks.md` sections 1 and 2; versions and reasons are in `research.md` decisions 3 to 6.

- [X] T002 [US1] Create `.github/workflows/ci.yml` with the workflow name `CI`, triggers `pull_request` (base `main`) and `push` (branch `main`) only, workflow-level `permissions: contents: read`, and the `concurrency` block from the contract (group keyed by `github.ref` for pull requests and `github.sha` for pushes; `cancel-in-progress` only for pull requests). Add the **Backend tests** job: `name: Backend tests`, `runs-on: ubuntu-latest`, `timeout-minutes: 15`, steps `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2` with caching enabled, then `uv run --locked --directory backend pytest`. No `secrets.*`, no `ANTHROPIC_API_KEY`.
- [X] T003 [US1] Add the **Frontend build** job to `.github/workflows/ci.yml`: `name: Frontend build`, `ubuntu-latest`, `timeout-minutes: 15`, steps `actions/checkout@v7`, `actions/setup-node@v7` with `node-version: 24` and npm cache using `frontend/package-lock.json`, then `npm ci --prefix frontend` and `npm run build --prefix frontend`. No `needs` on any job.
- [X] T004 [US1] Add the **Frontend lint** job to `.github/workflows/ci.yml`: same setup as T003 with `name: Frontend lint`, then `npm ci --prefix frontend` and `npm run lint --prefix frontend`.
- [X] T005 [US1] Check `.github/workflows/ci.yml` by eye against the contract: exactly the three job names, no `needs`, no `secrets.` (run `Select-String -Path .github\workflows\*.yml -Pattern 'secrets\.'` and expect no output, quickstart step 5), and valid YAML (an editor or `gh` will flag errors on push). Commit as `ci: add pull request checks` with `Refs #14`.
- [ ] T006 [US1] Push `feat/ci-pipeline` and open a PR into `main` titled in Conventional Commit form (for example `ci: run tests, build and lint on every PR`) whose description says `Refs #14`, not `Closes #14`. Run `gh pr checks --watch` and confirm the three checks pass within 10 minutes (quickstart step 2). If a Linux-only failure appears (paths, line endings), fix it in the project, not in the pipeline.
- [ ] T007 [US1] Prove each check can fail on its own (quickstart step 3): on a throwaway branch off `feat/ci-pipeline`, make one break at a time (an assertion in `backend/tests/test_quiz.py`, a type error in `frontend/src/api.ts`, a `rules-of-hooks` violation in a page under `frontend/src/pages/`), open a throwaway PR into `main` for each, and confirm only the matching check goes red while the other two still report. Close each throwaway PR and delete its branch without merging.
- [ ] T008 [US1] Prove stale PR runs are cancelled (quickstart step 4): push two commits to an open PR within seconds and confirm the first commit's run shows `cancelled` and only the second decides the result.

**Checkpoint**: Story 1 is done when T006 is green and T007 and T008 behave as described.

---

## Phase 4: User Story 2 - Broken changes cannot reach `main` (Priority: P2)

**Goal**: `main` requires a pull request and the three checks, with an explicit recorded owner bypass, on top of the existing delete and force-push blocks.

**Independent Test**: With the rules on, a PR with a red or pending check cannot be merged by the normal flow, and a direct push to `main` is refused, including for the owner.

**Depends on**: T006 (the three check names must have appeared on a PR so they can be selected).

- [ ] T009 [US2] **Owner action.** Extend the existing `default-branch-ruleset` (id 28648992) as in `contracts/ci-checks.md` section 3: keep `deletion` and `non_fast_forward`, add `pull_request` (0 approvals) and `required_status_checks` with `Backend tests`, `Frontend build`, `Frontend lint`, and add the Admin bypass limited to pull requests. `GET` the current ruleset first and merge into it; review the result in the repository settings, because the payload in the contract has not been run against the live API.
- [ ] T010 [US2] Verify the ruleset (quickstart step 8): `gh api repos/vitalicrv/intervue/rulesets/28648992 --jq '[.rules[].type, .bypass_actors]'` lists `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks` and the Admin bypass.
- [ ] T011 [US2] Verify enforcement (quickstart step 8): a throwaway PR with a red check cannot be merged by the normal flow (only the explicit bypass option appears), and `git push origin main` with a direct commit is refused for the owner too. Then close the throwaway PR and delete its branch.
- [ ] T012 [US2] Verify a broken workflow blocks the merge (quickstart step 6): on a throwaway branch put a YAML error in `.github/workflows/ci.yml`, open a PR, and confirm the required checks never report and the merge stays blocked; fix the file and confirm the checks appear. Close the throwaway PR.

**Checkpoint**: Story 2 is done when T010 to T012 behave as described.

---

## Phase 5: User Story 3 - `main` is re-checked after every merge (Priority: P3)

**Goal**: Every commit that lands on `main` gets its own check results, and none are cancelled by a later one.

**Independent Test**: Merge two small PRs within a minute of each other and confirm each merge commit has its own successful `CI` run.

**Depends on**: T015 to T017 (the docs must be in the delivering PR before it is merged) and T009 (so the merge itself goes through the gate).

- [ ] T013 [US3] Merge the delivering PR through the normal flow once all three checks are green, using a squash or merge commit with a Conventional Commit title and `Refs #14` (the ticket stays open for deploy work).
- [ ] T014 [US3] Verify `main` is re-checked (quickstart step 7): open and merge a second small PR (for example the README or a spec fix) within a minute of the first, then run `gh run list --branch main --limit 5` and confirm one `CI` run per merge commit, none `cancelled`, each `success`.

**Checkpoint**: Story 3 is done when T014 shows a separate successful run per merge commit.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation required by FR-014 and closing the loop on the ticket. T015 to T017 must be committed to the delivering PR before T013 merges it.

- [X] T015 [P] Amend `.specify/memory/constitution.md`: change the "CI/CD" bullet under Development Workflow (and the "Until it exists, the gate above is run locally" sentence) to say pull request checks now run the merge gate and dev/prod deploy is still planned (issue #14, deferred until hosting, issue #12); bump the version line from 1.0.0 to 1.0.1 and set Last Amended to the date of the change; state in the PR description why (wording only), as the constitution's Governance section requires.
- [X] T016 [P] Update the Git section of `AGENTS.md` so its CI/CD bullet matches T015: PRs run the three checks, branch rules on `main` require them, deploy to dev and prod is still planned.
- [X] T017 [P] Add one line to `README.md` saying a pull request runs the backend tests, frontend build and frontend lint automatically, and where the workflow is (`.github/workflows/ci.yml`).
- [ ] T018 Check the documentation requirement (quickstart step 9): constitution, `AGENTS.md` and README all say PR checks exist and deploy is still planned; the constitution version is 1.0.1; the PR says `Refs #14`.
- [ ] T019 **Needs the owner's approval in chat.** Post a short comment on issue #14 linking the final spec commit and the merged PR, noting that the CI part is done and the deploy part (Story 4) remains open. The earlier comment links to the first spec commit and is out of date.

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (T001)**: no dependencies.
- **US1 (T002 to T008)**: after T001. T002 to T004 edit one file, so they run in order. T005 follows T004; T006 follows T005; T007 and T008 follow T006 and may be done in either order.
- **US2 (T009 to T012)**: after T006. T009 is the owner's action; T010 to T012 follow it.
- **Polish docs (T015 to T017)**: independent of each other, can be written any time after T001, and **must** be committed to the delivering PR before T013.
- **US3 (T013, T014)**: after T006, T009 and T015 to T017.
- **T018**: after T015 to T017. **T019**: after T014 and the owner's approval.

### User story dependencies

- **US1** has no dependency on other stories and is the MVP: with it alone, every PR is checked.
- **US2** needs US1's checks to exist (their names). **US3** needs US1 and the delivering PR merged; it does not need US2, but is best done after it so the merge goes through the gate.
- **US4** (deploy) is deferred; nothing here depends on it.

### Parallel opportunities

- T015, T016 and T017 touch different files and can be done together while the PR from T006 is running its checks.
- T007 and T008 can be done in either order. Everything else is sequential because it edits one file or depends on a previous result.

### Parallel example

```text
# While T006's checks run, in parallel:
Task: "Amend .specify/memory/constitution.md (T015)"
Task: "Update AGENTS.md Git section (T016)"
Task: "Add one line to README.md (T017)"
```

---

## Implementation Strategy

### MVP first (User Story 1 only)

1. T001 baseline.
2. T002 to T006: write the workflow, push, see three green checks on a PR.
3. **Stop and validate** with T007 and T008. At this point every PR is checked automatically, which is what the ticket's CI part asks for, even before any enforcement.

### Incremental delivery

1. US1 delivers visible checks on every PR.
2. Docs (T015 to T017) go into the same PR.
3. US2: the owner extends the ruleset, which turns the checks into a gate.
4. Merge (T013), then prove `main` re-checks (US3).
5. US4 (deploy to dev and prod) gets its own spec when hosting exists.

---

## Notes

- Every task names its file or command; where a design document holds the detail, the task points to it instead of copying it.
- Throwaway PRs in T007, T011 and T012 are always closed unmerged and their branches deleted.
- Commit after T005, after T015 to T017, and after any fix from T006.
- Avoid: a path filter on the workflow, `needs` between the checks, any `secrets.*`, and `workflow_call` (all rejected in `research.md`).
