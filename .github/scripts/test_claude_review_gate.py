from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

_PATH = Path(__file__).resolve().parent / "claude_review_gate.py"
_SPEC = importlib.util.spec_from_file_location("claude_review_gate", _PATH)
gate = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = gate
_SPEC.loader.exec_module(gate)


def _output(*severities: str) -> str:
    findings = [{"severity": s, "file": "a.py", "line": 3, "title": f"{s} thing"} for s in severities]
    return json.dumps({"summary": "ok", "findings": findings})


class EvaluateTests(unittest.TestCase):
    def test_no_findings_approves(self):
        self.assertTrue(gate.evaluate(_output()).approve)

    def test_only_minor_findings_approve(self):
        decision = gate.evaluate(_output("medium", "low", "nit"))
        self.assertTrue(decision.approve)
        self.assertEqual(decision.counts["medium"], 1)

    def test_high_or_critical_blocks(self):
        for severity in ("high", "critical", "HIGH"):
            decision = gate.evaluate(_output("low", severity))
            self.assertFalse(decision.approve, severity)
            self.assertEqual(len(decision.blocking), 1)

    def test_fails_closed_on_bad_output(self):
        for raw in (None, "", "  ", "not json", "[]", '{"summary": "x"}', '{"findings": ["x"]}',
                    json.dumps({"findings": [{"severity": "blocker"}]})):
            self.assertFalse(gate.evaluate(raw).approve, raw)

    def test_report_lists_blocking_findings(self):
        report = gate.render_report(gate.evaluate(_output("critical")))
        self.assertIn("NOT APPROVED", report)
        self.assertIn("`a.py:3`", report)


class MainTests(unittest.TestCase):
    def _run(self, findings: str, head: str = "abc", can_dismiss: bool = True, bot_latest: str = "APPROVED"):
        calls = []

        def fake_gh(*args, input_text=None):
            calls.append((args, input_text))
            if "PUT" in args and not can_dismiss:
                raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 403")
            if args[-2:] == ("--jq", ".head.sha"):
                return head + "\n"
            if "--paginate" in args:
                reviews = [
                    {"id": 7, "state": "APPROVED", "user": {"login": gate.BOT_LOGIN}},
                    {"id": 8, "state": "APPROVED", "user": {"login": "human"}},
                ]
                if bot_latest != "APPROVED":
                    reviews.append({"id": 9, "state": bot_latest, "user": {"login": gate.BOT_LOGIN}})
                return json.dumps([reviews])
            return ""

        with patch.object(gate, "gh", side_effect=fake_gh), \
                patch.dict("os.environ", {"CLAUDE_FINDINGS": findings, "GITHUB_STEP_SUMMARY": ""}):
            code = gate.main(["gate", "--repo", "o/r", "--pr", "5", "--sha", "abc"])
        return code, calls

    def test_clean_review_approves_reviewed_commit(self):
        code, calls = self._run(_output("low"))
        self.assertEqual(code, 0)
        posts = [c for c in calls if "POST" in c[0]]
        self.assertEqual(len(posts), 1)
        payload = json.loads(posts[0][1])
        self.assertEqual((payload["event"], payload["commit_id"]), ("APPROVE", "abc"))

    def test_blocking_review_dismisses_only_bot_approvals(self):
        code, calls = self._run(_output("high"))
        self.assertEqual(code, 1)
        dismissals = [c[0][3] for c in calls if "PUT" in c[0]]
        self.assertEqual(dismissals, ["repos/o/r/pulls/5/reviews/7/dismissals"])
        self.assertFalse([c for c in calls if "POST" in c[0]])

    def test_blocked_dismissal_requests_changes(self):
        code, calls = self._run(_output("critical"), can_dismiss=False)
        self.assertEqual(code, 1)
        posts = [json.loads(c[1]) for c in calls if "POST" in c[0]]
        self.assertEqual([p["event"] for p in posts], ["REQUEST_CHANGES"])

    def test_blocked_dismissal_skips_request_when_already_superseded(self):
        code, calls = self._run(_output("critical"), can_dismiss=False, bot_latest="CHANGES_REQUESTED")
        self.assertEqual(code, 1)
        self.assertFalse([c for c in calls if "POST" in c[0]])

    def test_moved_head_skips_approval(self):
        code, calls = self._run(_output(), head="def")
        self.assertEqual(code, 1)
        self.assertFalse([c for c in calls if "POST" in c[0]])


if __name__ == "__main__":
    unittest.main()
