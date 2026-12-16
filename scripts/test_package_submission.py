#!/usr/bin/env python3
"""Regression checks for trajectory-based, non-blocking submission packaging."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path


from review_rules import FILES, RELEASE, destinations, task_hash

SCRIPT_DIR = Path(__file__).resolve().parent
REPORTS = {"task-fixer.md", "task-review.md", "trajectory-review.md", "final-audit.md"}


def make_fixture(root: Path, rewards: dict[str, list[int]]) -> None:
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    for name in ("package-submission.sh", "check_trajectory_pass_rate.py", "review_rules.py"):
        shutil.copy2(SCRIPT_DIR / name, scripts / name)
    (scripts / "package-submission.sh").chmod(0o755)

    for name in FILES:
        for target in destinations(root, name):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SCRIPT_DIR.parent / name, target)
    (root / "task").mkdir()
    (root / ".review-evidence").mkdir()
    (root / ".review-evidence/data-provenance.md").write_text("private")
    digest = task_hash(root / "task")
    (root / "skill-reports").mkdir()
    for name in REPORTS | {"debug.log", "extra.md", ".gitkeep"}:
        (root / "skill-reports" / name).write_text(f"{name}\n| Rules SHA-256 | `{RELEASE}` |\n| Task SHA-256 | `{digest}` |\n")
    trajectories = root / "trajectories"
    trajectories.mkdir()
    (trajectories / "README.md").write_text("trajectory fixture\n", encoding="utf-8")

    trials: list[dict[str, object]] = []
    for agent, agent_rewards in rewards.items():
        agent_dir = trajectories / agent
        agent_dir.mkdir()
        for attempt, reward in enumerate(agent_rewards, 1):
            trial_name = f"trial-{attempt}"
            trial_dir = agent_dir / trial_name
            (trial_dir / "verifier").mkdir(parents=True)
            (trial_dir / "verifier/reward.txt").write_text(
                f"{reward}\n", encoding="utf-8"
            )
            trials.append(
                {
                    "trial_id": f"{agent}-{attempt}",
                    "phase": "agent",
                    "agent_id": "gemini-4-neon" if agent == "antigravity" else agent,
                    "verdict": "PASS" if reward else "FAIL",
                    "reward": reward,
                    "finished_at": "2026-07-24T00:00:00Z",
                    "trajectory_ref": f"fixture#trajectories/{agent}/{trial_name}",
                }
            )

    (trajectories / "summary.json").write_text(
        json.dumps({"trials": trials}, indent=2) + "\n", encoding="utf-8"
    )


def run_checker(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "python3",
            str(root / "scripts/check_trajectory_pass_rate.py"),
            "--trajectories",
            str(root / "trajectories"),
        ],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )


def check_neon_gate() -> None:
    for passes, size, valid in [(0, 8, True), (2, 8, True), (3, 8, False),
                                (1, 7, False), (2, 9, False)]:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            make_fixture(root, {"antigravity": [1] * passes + [0] * (size - passes)})
            (root / "trajectories/summary.md").write_text(
                "| Task | Oracle | antigravity | Status |\n"
                "| --- | --- | --- | --- |\n"
                f"| task | pass | {passes}/{size} pass | complete |\n"
            )
            result = run_checker(root)
            assert (result.returncode == 0) == valid, result.stderr
            if valid:
                ledger = root / "trajectories/summary.json"
                ledger.write_text(ledger.read_text().replace("gemini-4-neon", "gemini-3-8-flash"))
                assert run_checker(root).returncode != 0
                ledger.write_text(json.dumps({"results": [
                    {"agent": "antigravity", "model": "google/gemini-4-neon-high"}
                ]}))
                assert run_checker(root).returncode == 0


def check_packaging_reports_hard_failure_but_continues() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        make_fixture(root, {"antigravity": [1, 1, 1, 0, 0, 0, 0, 0]})
        result = subprocess.run(
            [str(root / "scripts/package-submission.sh")],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "\033[31mHARD FAILURE: do not submit this task" in result.stderr
        assert "Criteria details:" in result.stderr
        assert "HARD SUBMISSION FAILURE" in result.stderr
        assert "5/8 non-passes" in result.stderr
        assert "Gemini 4 Neon High 3/8" in result.stderr
        assert (root / "submission/task").is_dir()
        assert (root / "submission/trajectories").is_dir()
        assert {p.name for p in (root / "submission/skill-reports").iterdir()} == REPORTS
        assert not (root / "harbor-jobs").exists()
        assert not (root / "submission/.review-evidence").exists()
        changed = root / "task/instruction.md"
        changed.write_text("updated")
        stale = subprocess.run([str(root / "scripts/package-submission.sh")], cwd=root,
                               text=True, input="yes\n", capture_output=True)
        assert stale.returncode and "task changed" in stale.stderr
        changed.unlink()
        (root / "skill-reports/task-review.md").write_text("unverified")
        rejected = subprocess.run(
            [str(root / "scripts/package-submission.sh")], cwd=root,
            text=True, input="yes\n", capture_output=True, check=False,
        )
        assert rejected.returncode != 0
        assert "missing or outdated review rules" in rejected.stderr
        assert RELEASE in (root / "submission/skill-reports/task-review.md").read_text()


if __name__ == "__main__":
    check_neon_gate()
    check_packaging_reports_hard_failure_but_continues()
    print("Submission packaging checks passed")
