# Feature Specification: Continuous Integration Pipeline

**Feature Branch**: `feat/ci-pipeline`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "We need to add a CI/CD to this project. This is a ticket https://github.com/vitalicrv/intervue/issues/14 The CD steps can be postponed till we have a hosting for a project, but the build pipeline should run on every PR"

## Clarifications

### Session 2026-12-09

- Q: How should "main can't be merged without green checks" be enforced, given the repo is private
  on a free plan, where GitHub refuses branch protection? → A: Make the repo public, then enable
  branch protection (free).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Every pull request is checked automatically (Priority: P1)

The author opens a pull request into `main`. Without anyone running anything locally, the project's
checks run on the proposed change: the backend automated tests, the frontend production build
(which includes the type check) and the frontend lint check. The pull request shows one clear
pass or fail result per check, so the author sees whether the change is safe to merge.

**Why this priority**: Today the merge gate is only run by hand on the author's machine, so a
broken change can reach `main` if a step is skipped. Automatic checks on every pull request are
the whole point of the ticket and deliver value on their own, even with no deployment.

**Independent Test**: Open a pull request with a trivial change and confirm the three checks run
and report success. Open another with a deliberately failing backend test and confirm the pull
request shows a failed check.

**Acceptance Scenarios**:

1. **Given** a pull request targeting `main`, **When** it is opened or updated with new commits,
   **Then** the backend tests, frontend build and frontend lint checks run on the latest commit
   and each reports pass or fail on the pull request.
2. **Given** a change that breaks a backend test, a frontend type check or a lint rule, **When**
   the checks run, **Then** the matching check fails and the pull request shows which one.
3. **Given** a change that only passes the checks, **When** all three finish, **Then** the pull
   request shows every check green.
4. **Given** a new commit is pushed to an open pull request while checks are still running for
   the previous commit, **When** the new run starts, **Then** the older, now outdated run no
   longer decides the outcome.

---

### User Story 2 - Broken changes cannot reach `main` (Priority: P2)

The `main` branch is protected so that a change lands only through a pull request whose required
checks have passed. This keeps `main` always deployable, as the project's workflow requires.
The repository is made public first, because branch protection is not available on a private
repository on the current free plan.

**Why this priority**: Checks that can be ignored only advise. Enforcing them turns the pipeline
into a real gate, but it only matters once the checks from Story 1 exist.

**Independent Test**: With the repository public and protection on, try to merge a pull request that has a failing check
and try to push a commit straight to `main`; both are refused.

**Acceptance Scenarios**:

1. **Given** a pull request with a failing or still-running required check, **When** the author
   tries to merge it, **Then** the merge is blocked.
2. **Given** all required checks have passed, **When** the author merges, **Then** the merge is
   allowed.
3. **Given** a commit made directly on `main`, **When** the author tries to push it, **Then** the
   push is refused because a pull request is required.

---

### User Story 3 - `main` is re-checked after every merge (Priority: P3)

Each time a change lands on `main`, the same checks run on the resulting `main` commit. This
confirms that the merged result, not just the pull request in isolation, is healthy.

**Why this priority**: Pull request checks already catch almost everything; this is a safety net
for changes that interact after merging, and a stable status for `main` to build deployments on
later.

**Independent Test**: Merge a pull request and confirm the checks run again against `main` and
report a result.

**Acceptance Scenarios**:

1. **Given** a pull request is merged, **When** `main` receives the new commit, **Then** the same
   three checks run on `main` and report a result.
2. **Given** the checks on `main` fail, **When** the author looks at the repository, **Then** the
   failing commit and the failed check are visible without running anything locally.

---

### User Story 4 - Deployment to dev and prod (Priority: P4, deferred)

Merging to `main` would deploy automatically to a **dev** environment, and pushing a `v*` version
tag would deploy the same build to **prod** after a manual approval. Secrets such as
`ANTHROPIC_API_KEY` and deploy credentials would be held per environment, never in the repository.

**Why this priority**: Deferred by decision. There is no hosting yet (issue #12), so there is
nothing to deploy to. It is recorded here so the pipeline is designed to be extended, not so it
is built now.

**Independent Test**: Not applicable until a hosting target exists. This story is out of scope
for this feature and gets its own specification when hosting is chosen.

**Acceptance Scenarios**:

1. **Given** the hosting target is chosen and credentials exist, **When** this story is taken up,
   **Then** it is specified and planned on its own, building on the checks delivered here.

---

### Edge Cases

- A pull request changes only documentation: the checks still run and must pass (no
  path-based skipping in this version), so a required check is never left "pending forever".
- A pull request comes from a fork or an automation bot: the checks must not depend on any secret
  or credential, so they run the same way for everyone.
- A flaky or hung check: a run that exceeds a maximum time is stopped and reported as failed
  instead of waiting indefinitely.
- Two checks fail in the same run: both failures are reported, not just the first.
- Dependencies cannot be downloaded (outage on a package registry): the run fails clearly as an
  infrastructure failure and can be re-run without pushing a new commit.
- A new commit lands on a pull request mid-run: the outdated run is cancelled or ignored (see
  Story 1, scenario 4).
- Someone adds a test that calls the real Claude API: the checks have no API key, so such a test
  fails instead of quietly spending money (this upholds the constitution's rule that tests never
  call the API).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST run the backend automated tests on every pull request targeting
  `main` and on every push to `main`.
- **FR-002**: The system MUST run the frontend production build, including its type check, on
  every pull request targeting `main` and on every push to `main`.
- **FR-003**: The system MUST run the frontend lint check on every pull request targeting `main`
  and on every push to `main`.
- **FR-004**: The checks MUST run again on each new commit pushed to an open pull request.
- **FR-005**: Each check MUST report a distinct, clearly named pass or fail result on the pull
  request, so the author can see which one failed without opening logs first.
- **FR-006**: A failure in any one check MUST NOT stop the other checks from running and
  reporting.
- **FR-007**: The checks MUST NOT require `ANTHROPIC_API_KEY` or any other secret, and MUST NOT
  make a real call to the Claude API.
- **FR-008**: The checks MUST run from a clean checkout with dependencies installed from the
  committed lock files, so that the result does not depend on any one person's machine.
- **FR-009**: Each check MUST have a maximum run time of 15 minutes, after which it is stopped
  and reported as failed.
- **FR-010**: When a newer commit is pushed to the same pull request, the system MUST stop or
  disregard runs for the older commit.
- **FR-011**: The `main` branch MUST require a pull request and require the three checks to pass
  before a change can be merged. This depends on FR-015.
- **FR-015**: Before the repository is made public, the owner MUST confirm that nothing sensitive
  is in the repository or its history (no API keys, no `*.db` files, no personal profile or
  job-description data, no `.env` files). Making the repository public is a decision and action
  for the owner; it is not performed by the pipeline work.
- **FR-012**: The checks MUST be the same set the constitution names as the merge gate (backend
  tests, frontend build, frontend lint), so that the automated gate and the documented gate never
  disagree.
- **FR-013**: The delivery steps (deploy to dev on merge, deploy to prod on a `v*` tag with
  approval, per-environment secrets) are explicitly OUT of scope. The checks MUST be organised so
  they can later be reused by a deployment pipeline without being rewritten.
- **FR-014**: The project's documentation that describes the merge gate and the planned CI/CD
  (the constitution and `AGENTS.md`) MUST be updated to say that pull request checks now exist
  and what still remains planned.

### Key Entities *(include if feature involves data)*

- **Check**: One named automated verification (backend tests, frontend build, frontend lint)
  with a result of pass, fail or cancelled, attached to a specific commit.
- **Pull Request**: A proposed change into `main`; carries the latest result of each required
  check and is mergeable only when all are green.
- **Protected Branch (`main`)**: The branch whose rules require a pull request and passing
  checks before a change can land.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of pull requests into `main` show a pass or fail result for all three checks
  without the author running anything locally.
- **SC-002**: Results for a typical pull request are available within 10 minutes of the last
  commit being pushed.
- **SC-003**: A change known to break a backend test, the frontend build or the lint check is
  blocked from merging in 100% of attempts once branch protection is on.
- **SC-004**: No change reaches `main` without a pull request with passing checks, other than a
  deliberate, visible bypass by the repository owner. This holds from the moment the repository is
  public and protection is enabled.
- **SC-005**: Re-running the checks on the same commit gives the same result, so a rerun is never
  needed just to "make it green" unless a download or infrastructure outage occurred.
- **SC-006**: The checks run with no secrets configured, so adding the pipeline requires no
  credential setup by the author.
- **SC-007**: When hosting is later chosen, the delivery steps can be added without changing the
  three existing checks.

## Assumptions

- The repository is hosted on GitHub and the pipeline uses its built-in automation, as the ticket
  (issue #14) describes. The repository is currently private on a free plan, where branch
  protection is refused; the owner chose to make it public (see Clarifications), which enables
  branch protection at no cost and removes any limit on automation run time.
- Checks run in a hosted environment with a 15-minute limit per check, far above the expected
  run time (SC-002), so it only catches hung runs.
- The three checks are exactly the ones in the constitution's merge gate. The ticket lists only
  the backend tests and the frontend build; frontend lint is added because the constitution
  requires it before merge.
- A single repository owner administers the repository, so a "deliberate bypass" in SC-004 means
  that person using an admin override, which GitHub records.
- No path-based filtering: every pull request runs all checks. The project is small, so
  simplicity beats saving a few minutes.
- The pipeline runs on Linux-based runners. The author's Windows setup is not reproduced; any
  difference that shows up (for example line endings or path separators) is fixed in the project
  rather than in the pipeline.
- The existing tests already pass offline and need no database server or API key; they use stubs
  and a local SQLite file.
- Deployment (Story 4), hosting choice (issue #12) and the database choice per environment are
  decided later and are not part of this feature.
