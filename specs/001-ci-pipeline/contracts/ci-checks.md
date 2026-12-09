# Contract: CI checks and rules on `main`

The interface this feature exposes is the set of status checks that GitHub shows on a pull
request, and the repository rule that depends on their names. Renaming a check breaks the rule,
so the names below are the contract. (This file also holds what would otherwise be a data model:
the feature stores no application data, so there is no `data-model.md`.)

## 1. Workflow triggers

| Trigger | Condition | Why |
|---------|-----------|-----|
| `pull_request` | base branch is `main` | FR-001..FR-004, Story 1 |
| `push` | branch is `main` | Story 3 |

Not triggered by: pushes to other branches, tags, schedules. There is no `workflow_call` yet: a
called workflow shares the caller's `github.ref`, which can collide with this concurrency group,
and its checks would be named `Caller / Backend tests`, which would not match the required names.
When deployment is added, put it in the same file with `needs`, or revisit this then.

## 2. Status checks

| Check name (job `name:`) | Required | Steps | Time limit |
|--------------------------|----------|-------|------------|
| `Backend tests` | yes | checkout, set up uv (cached), `uv run --locked --directory backend pytest` | 15 min |
| `Frontend build` | yes | checkout, set up Node 24 (npm cache), `npm ci --prefix frontend`, `npm run build --prefix frontend` | 15 min |
| `Frontend lint` | yes | checkout, set up Node 24 (npm cache), `npm ci --prefix frontend`, `npm run lint --prefix frontend` | 15 min |

Guarantees:
- Each is an independent job; none uses `needs`, so all three always run (FR-006).
- Workflow permissions are `contents: read` only. No `secrets.*` is referenced and
  `ANTHROPIC_API_KEY` is not set (FR-007).
- Concurrency (FR-010): pull requests share a group per branch and cancel older runs; every push to
  `main` gets its own group (the commit SHA), so no `main` run is cancelled or replaced:

  ```yaml
  concurrency:
    group: ci-${{ github.event_name == 'pull_request' && github.ref || github.sha }}
    cancel-in-progress: ${{ github.event_name == 'pull_request' }}
  ```

  A plain per-ref group with `cancel-in-progress: false` is not enough: GitHub keeps one pending
  run and drops older pending ones, so quick successive merges would lose results.

### Check states

`queued` → `in progress` → `success` | `failure` | `cancelled`. A run stopped by the 15-minute
limit is reported as `failure`. A re-run starts a new attempt for the same commit. A failure in one
check does not change the other two.

## 3. Rules on `main`

`main` already has an active ruleset, `default-branch-ruleset` (id 28648992), with the rules
`deletion` and `non_fast_forward` and no bypass actors. This feature extends it with two rules and
one bypass. It is applied by the owner after the checks have run once, so the names exist
(spec FR-011).

Sketch of the update (`PUT /repos/vitalicrv/intervue/rulesets/28648992`; it replaces the ruleset,
so keep the two existing rules; fetch the current one with `GET` first and merge, do not paste
blindly; `actor_id: 5` is the repository Admin role):

```json
{
  "name": "default-branch-ruleset",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [
    { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request" }
  ],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "pull_request", "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false } },
    { "type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [
          { "context": "Backend tests" },
          { "context": "Frontend build" },
          { "context": "Frontend lint" } ] } }
  ]
}
```

Notes:
- `required_approving_review_count: 0` keeps "a pull request is required" without needing a
  second person to approve.
- Bypass mode `pull_request` lets the owner override only by merging a pull request through the
  explicit bypass option, which GitHub records. A direct push to `main` stays refused for
  everyone (Story 2, scenario 3).
- Status check names must be copied exactly from section 2.
- Applied by the owner on 2026-12-09 through the repository settings and read back from the live
  API: the rules, the three required checks (bound to GitHub Actions) and the Admin bypass in
  `pull_request` mode match this sketch, which confirms `actor_id: 5` is the Admin role. A PR with a
  red check, and one with a broken workflow file, were both reported `BLOCKED`. A direct push to
  `main` was not tried live.
