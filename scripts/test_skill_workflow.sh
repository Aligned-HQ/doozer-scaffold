#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -R .agents .claude scripts skill-status.md task_implementation.toml "$tmp/"
cd "$tmp"
mkdir task trajectories
python3 - <<'PY'
import json
from pathlib import Path
trials = [dict(agent_id="gemini-4-neon", trial_id=str(i), finished_at="2026-12-16",
               verdict="FAIL", reward=0) for i in range(8)]
Path("trajectories/summary.json").write_text(json.dumps({"trials": trials}))
PY
echo -e '[environment]\nnetwork_mode = "no-network"' > task/task.toml
cat > codex <<'STUB'
#!/usr/bin/env bash
if [[ "$*" == *--help* ]]; then exit 0; fi
[[ "$*" == *'--model gpt-6.3-astra --config model_reasoning_effort="medium"'* ]] || exit 2
if [[ "$*" == *"Run the local task-review skill"* ]]; then
    [[ "$*" == *'.review-evidence/'* && "$*" == *'Overlap alone'* ]] || exit 3
fi
echo '**Status:** PASS'
echo 'Fixture evidence'
STUB
chmod +x codex
export PATH="$tmp:$PATH" SKILL_DOCKER_ACCESS=off
for skill in task-fixer task-review trajectory-review final-audit; do
    target=task
    if [[ "$skill" == trajectory-review ]]; then target=trajectories; fi
    "./scripts/run-$skill.sh" --runner codex "$target"
    grep -q 'Fixture evidence' "skill-reports/$skill.md"
done
./scripts/verify-skill-runs.sh --trajectory trajectories
echo changed > task/instruction.md
if ./scripts/verify-skill-runs.sh > check.log; then exit 1; fi
grep -q 'task-review: task changed' check.log
rm task/instruction.md
cp skill-reports/task-review.md saved.md
for field in 'Codex model' 'Codex reasoning effort' 'Rubric SHA-256' 'Task SHA-256'; do
    grep -v "$field" saved.md > skill-reports/task-review.md
    if ./scripts/verify-skill-runs.sh > check.log; then exit 1; fi
done
grep -v 'Rules SHA-256' saved.md > skill-reports/task-review.md
if ./scripts/verify-skill-runs.sh > check.log; then exit 1; fi
grep -q 'missing or outdated approved rules hash' check.log
mv saved.md skill-reports/task-review.md
sed -i '/Started (UTC)/s/[0-9]\{4\}-/2000-/' skill-reports/final-audit.md
if ./scripts/verify-skill-runs.sh > check.log; then exit 1; fi
grep -q 'trajectory-review must finish before final-audit' check.log

echo 'echo changed >> task_implementation.toml' >> codex
if ./scripts/run-task-review.sh --runner codex task > check.log 2>&1; then exit 1; fi
grep -q 'review rules changed during this run' check.log
grep -Fq '**Status:** Fail' skill-reports/task-review.md
