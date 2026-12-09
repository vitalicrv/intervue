# Quickstart: Validating the CI pipeline

Run these after the workflow file is on a branch. Names and settings are in
[contracts/ci-checks.md](contracts/ci-checks.md). All commands are PowerShell, from the repo root.

## Prerequisites

- The branch with `.github/workflows/ci.yml` is pushed and a pull request into `main` is open.
- `gh` is signed in to `vitalicrv/intervue`.

## 1. Local baseline (the same commands the pipeline runs)

Note: `npm ci` deletes and reinstalls `frontend/node_modules`; skip it if you prefer to keep yours.

```powershell
Remove-Item Env:ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
uv run --locked --directory backend pytest
npm ci --prefix frontend
npm run build --prefix frontend
npm run lint --prefix frontend
```

Expected: 48+ tests pass, build and lint exit 0 (lint prints warnings; that is fine).

## 2. Story 1: checks run and pass on a PR

```powershell
gh pr checks --watch
```

Expected: three checks named `Backend tests`, `Frontend build`, `Frontend lint`, all passing, within
10 minutes (SC-002).

## 3. Each check can fail (and fails alone)

On a throwaway branch, break one thing at a time and push; each time only the matching check goes
red and the other two still report (FR-006):

| Break | Expected red check |
|-------|--------------------|
| change an assertion in `backend/tests/test_quiz.py` | `Backend tests` |
| add a type error in `frontend/src/api.ts` | `Frontend build` |
| add a `rules-of-hooks` violation in a page component | `Frontend lint` |

Then close the throwaway PR and delete its branch.

## 4. Stale runs are cancelled on a PR

Push two commits to an open PR in quick succession. Expected: the run for the first commit shows
`cancelled`; only the second decides the result (FR-010).

## 5. No secrets involved

```powershell
Select-String -Path .github\workflows\*.yml -Pattern 'secrets\.'
```

Expected: no output, and step 2 green (FR-007). The repo and environment secret lists are not the
proof; the workflow simply never references one.

## 6. A broken workflow file blocks the merge

On a throwaway branch, introduce a YAML error in `ci.yml` and open a PR. Expected: the workflow
shows an error and the three required checks never report. Once the ruleset is on (step 8), the
merge stays blocked; fix the file and the checks appear. Close the throwaway PR afterwards.

## 7. Story 3: every `main` commit is re-checked

Merge two small PRs within a minute of each other, then:

```powershell
gh run list --branch main --limit 5
```

Expected: one `CI` run per merge commit, none cancelled (FR-010), each finishing with success.

## 8. Story 2: rules on `main` (owner applies them first)

Prerequisite: the owner has extended `default-branch-ruleset` as in the contract, after step 2 has
shown the three check names. Then:

```powershell
gh api repos/vitalicrv/intervue/rulesets/28648992 --jq '[.rules[].type, .bypass_actors]'
```

Expected: `deletion`, `non_fast_forward`, `pull_request`, `required_status_checks`, and the Admin
bypass. Then confirm:
- a PR with a red or pending check cannot be merged by the normal flow (the only way through is the
  explicit bypass, which GitHub records);
- `git push origin main` with a direct commit is refused, including for the owner.

## 9. Documentation (FR-014)

Expected: the constitution's CI/CD bullet, `AGENTS.md` and the README say PR checks exist and
dev/prod deploy is still planned; the constitution version is 1.0.1; the PR says `Refs #14`.
