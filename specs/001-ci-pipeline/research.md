# Research: Continuous Integration Pipeline

All Technical Context items were resolvable from the repository and the checks below; no
`NEEDS CLARIFICATION` remains. Facts marked *(verified)* were run on 2026-12-09.

## Baseline *(verified)*

Run locally before designing anything, with `ANTHROPIC_API_KEY` unset:

| Check | Command | Result |
|-------|---------|--------|
| Backend tests | `uv run --directory backend pytest` | 48 passed, about 6-8 s, no key needed |
| Frontend lint | `npm run lint --prefix frontend` | exit 0, 2 warnings (`Quiz.tsx:32`, `Quiz.tsx:115`) |
| Frontend build | `npm run build --prefix frontend` | exit 0, about 1 s |

The tests already satisfy FR-007 (no secret, no real API call). Lint reports warnings but exits
0, so it will not fail CI; fixing those warnings is separate work. `uv lock --check` is clean, so
`--locked` will pass.

## Repository state *(verified, re-checked after review)*

- The repository is **public** (it was private when this work started; the owner changed it).
- `GET .../branches/main/protection` returns 404 "Branch not protected".
- An active **ruleset**, `default-branch-ruleset` (created 2026-12-03), targets the default branch
  with rules `deletion` and `non_fast_forward` and no bypass actors.
- Workflow default token permission is `read`; fork-PR approval policy is
  `first_time_contributors`.
- Full history was scanned for keys, emails, phone numbers and personal data: nothing found
  (recorded on issue #14).

## Decision 1: one workflow file, three jobs

- **Decision**: A single `.github/workflows/ci.yml` with three jobs named **Backend tests**,
  **Frontend build** and **Frontend lint**.
- **Rationale**: FR-005 wants a distinct named result per check, and FR-006 wants one failure not
  to hide the others. Separate jobs give both: each is its own status check, they run in
  parallel, and the rule can require each by name.
- **Alternatives**: One job with three steps stops at the first failed step (breaks FR-006) and
  shows one combined result (breaks FR-005). A matrix over {backend, frontend} gives odd check
  names and still needs special handling for build vs lint.

## Decision 2: triggers

- **Decision**: `pull_request` targeting `main` and `push` to `main`. No `workflow_call`.
- **Rationale**: FR-001 to FR-004 and Story 3. FR-013 only needs the checks to be separate,
  self-contained jobs, which they are, so a deploy job can later be added to the same file with
  `needs`.
- **Alternatives**:
  - `workflow_call` (dropped after review): a called workflow inherits the caller's `github.ref`
    and `github.workflow`, so a shared concurrency group can collide, and the check names become
    `Caller / Backend tests`, which would not match the required names. It also is untested and
    builds for a need that does not exist yet (constitution VII).
  - `pull_request` for every branch (noisy: the project is trunk-based, so PRs into `main` are the
    only ones that matter).
  - Path filters (rejected in the spec: a skipped required check stays "pending" forever).

## Decision 3: toolchain setup

- **Decision**:
  - Backend: `astral-sh/setup-uv` with caching, then `uv run --locked --directory backend pytest`.
    `.python-version` (3.12) tells uv which Python to install, so no `setup-python` step.
  - Frontend: `actions/setup-node` with `node-version: 24` and npm cache keyed on
    `frontend/package-lock.json`, then `npm ci --prefix frontend` and the build or lint script.
- **Rationale**: Matches the constitution's stack (Python 3.12+, uv, Node 24) and FR-008:
  `--locked` fails if `uv.lock` is out of date and `npm ci` fails if `package-lock.json` is. Both
  built-in caches are one input each, so there is nothing custom to maintain.
- **Alternatives**: `setup-python` + `pip install uv` (extra step, no gain). Node version from a
  `.nvmrc` (does not exist; adding a file for one number is not worth it).

## Decision 4: action versions

- **Decision**: `actions/checkout@v7`, `actions/setup-node@v7`, `astral-sh/setup-uv@v10.4.2`.
- **Rationale** *(verified)*: latest releases are checkout 7.0.1, setup-node 7.2.0 and setup-uv
  10.4.2. `v7` tags exist for checkout and setup-node, but `setup-uv` has no `v10` or `v10.4`
  floating tag (the lookup returned 404), so it must be pinned to the full `v10.4.2`.
- **Alternatives**: Pinning all three to commit SHAs is the stricter supply-chain choice. Deferred:
  the repo is single-user with read-only token permissions (Decision 6), and SHAs need an update
  process (Dependabot) that this ticket does not ask for.

## Decision 5: stale runs, timeouts, partial failure

- **Decision**:
  - Concurrency group is the branch ref for pull requests and the commit SHA for pushes, and
    `cancel-in-progress` is on only for pull requests (exact YAML in the contract).
  - `timeout-minutes: 15` on every job (FR-009).
  - No `needs` between jobs, so all three always run (FR-006).
- **Rationale**: FR-010 needs a newer PR commit to supersede the older run. A per-ref group with
  `cancel-in-progress: false` would still keep only one pending run, dropping older pending ones
  when merges land quickly. Keying `main` runs on the SHA gives each its own group, so every
  `main` commit keeps its result (Story 3, scenario 2).
- **Alternatives**: Cancel on `main` too (loses per-commit results). Per-ref group without
  cancelling (loses intermediate pending runs, as above).

## Decision 6: permissions, secrets and forks

- **Decision**: Workflow-level `permissions: contents: read`. No `secrets.*` anywhere.
- **Rationale**: FR-007 and the constitution's secrets rule. Checks need only to read code. Since
  no secret is referenced, fork and bot PRs behave the same; the one difference is that the repo's
  policy holds a first-time fork contributor's run until the owner approves it, which is accepted
  for a single-user project (spec, edge cases).
- **Alternatives**: Default token permissions (already `read` here, but being explicit costs one
  line and survives a settings change).

## Decision 7: extend the existing ruleset, owner applies it

- **Decision**: Add two rules, `pull_request` (0 approvals) and `required_status_checks` (the three
  names), plus an Admin bypass limited to pull requests, to the existing `default-branch-ruleset`.
  The owner applies it after the first green run. It is not committed as code and not applied by
  the workflow. The payload sketch is in the contract.
- **Rationale**: The repo already uses a ruleset (deletion and force-push blocks), so a second
  mechanism (classic branch protection) would split the rules in two places and duplicate the
  existing ones. A solo author cannot approve their own PR, hence 0 approvals. Bypass mode
  `pull_request` means the owner can override only by an explicit, recorded merge-through, and a
  direct push to `main` stays refused for everyone. Changing a security control only the owner
  manages is the owner's action.
- **Alternatives**: Classic branch protection with `enforce_admins: false` (the admin can then push
  straight to `main`, contradicting Story 2) or `enforce_admins: true` (no emergency override
  without toggling the setting). Terraform or a settings-as-code app (a new moving part for one
  setting).
- **Not verified**: the exact payload was not run against the live API; the contract says to
  review it before relying on it.

## Decision 8: documentation updates (FR-014)

- **Decision**: In the same PR, update the constitution's "CI/CD" bullet and its "Merge gate"
  wording and bump its version 1.0.0 to 1.0.1 (wording only), update `AGENTS.md` (Git section)
  to say PR checks exist and dev/prod deploy is still planned, and add a one-line pointer in
  `README.md`. The PR description uses `Refs #14`, not `Closes #14`, since deployment is not done.
- **Rationale**: The constitution currently says "Until it exists, the gate above is run
  locally", which becomes false. Its own amendment rule requires a PR that states why and bumps
  the version.

## Risks

- **Linux vs Windows**: all local runs are on Windows; CI runs on Linux. `package-lock.json`
  was checked *(verified)* and includes the `linux-x64-gnu` binaries for oxlint, rolldown and
  lightningcss, so `npm ci` should succeed. Path or line-ending differences in the Python tests
  can only be seen on the first CI run; if one appears it is fixed in the project, not worked
  around in the pipeline (spec assumption).
- **A check that never reports**: an invalid workflow file means the required checks never
  appear and the merge stays blocked. That is the safe direction, and it is fixed by correcting the
  file; the quickstart exercises it.
- **First-run proof**: the quickstart includes deliberately failing PRs to prove each check can
  fail, since a check that cannot fail proves nothing.
