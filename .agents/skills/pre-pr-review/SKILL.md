---
name: pre-pr-review
description: >-
  Run a local pre-PR code review using this repository's
  `.github/workflows/claude-review.yml` rubric before pushing or opening a pull
  request, fixing issues and re-reviewing until zero critical or high findings
  remain. Use before `git push` or `gh pr create` in any repo with a Claude
  review workflow.
---

# Pre-PR Review

Catch and fix everything the CI `claude-review` gate would flag **before** pushing, so CI and the GitHub review gate pass on the first run.

## Workflow

### 1. Load this repository's exact review rubric
1. Read `.github/workflows/claude-review.yml` and extract the `prompt` passed to the reviewer — including repo-specific focus areas, security-critical invariants, and the severity scale.
2. Read the conventions and design docs referenced by that prompt (such as `AGENTS.md`, `CLAUDE.md`, `README.md`, or design docs).

### 2. Inspect the full diff and surrounding context
1. Determine the base branch:
   ```bash
   BASE=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || (git rev-parse --verify --quiet origin/main >/dev/null && echo origin/main) || echo origin/master)
   ```
2. Check `git status` and gather all branch changes:
   - Committed changes: `git diff "$BASE"...HEAD`
   - Staged / unstaged changes: `git diff --cached` and `git diff`
   - Any new untracked files that are part of the change.
3. Read the full changed files (not only diff hunks) and relevant callers, schemas, rules, or tests so you understand invariants and edge cases.

### 3. Run an adversarial review pass
- If your harness supports spawning a fresh-context read-only subagent, delegate the review pass to a subagent with the extracted `claude-review.yml` prompt and diff so authoring bias is removed.
- Otherwise, perform a dedicated adversarial review pass yourself.
- Apply the exact severity scale from `.github/workflows/claude-review.yml`:
  - **critical**: data loss, security hole, secret/PII exposure, auth/redaction bypass, or a change that breaks production on deploy.
  - **high**: a definite bug that gives wrong results or crashes on a realistic input.
  - **medium**: a probable bug or a risky edge case.
  - **low**: a minor issue or maintainability concern.
  - **nit**: cosmetic (do not block on linter-level style nits).
- List every real finding with `[severity] path:line — title` and concrete details of why it fails.

### 4. Fix, verify locally, and re-review until clean
1. Fix all **critical** and **high** findings, plus any **medium** finding that could plausibly be judged `high` or cause a real bug.
2. Run the repository's local verification commands (typecheck, lint, tests, build) to confirm the fixes pass and introduce no regressions.
3. Re-run Step 2 and Step 3 on the updated diff.
4. Repeat until a full review pass reports **zero critical and zero high findings** and local checks pass.
   - Cap at 4 iterations. If a remaining finding is a genuine false positive or intentional design trade-off after verification, explain why to the user before pushing.

### 5. Push / open the PR
Only push the branch or run `gh pr create` after the final review pass is clean and local checks succeed.
