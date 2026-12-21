# Repository Guidelines

Read `README.md` for repository overview and conventions.

## Pre-PR Review

Before pushing a branch to open or update a pull request, run the `pre-pr-review` skill (`.agents/skills/pre-pr-review/SKILL.md` / `.claude/skills/pre-pr-review/SKILL.md`). It reviews your full diff against `.github/workflows/claude-review.yml`'s rubric. Fix all `critical` and `high` findings (plus any risky `medium` findings), re-run local checks, and repeat the review until a pass reports zero `critical` or `high` findings before running `git push` or `gh pr create`.
