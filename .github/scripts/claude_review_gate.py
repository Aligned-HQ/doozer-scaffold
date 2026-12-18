#!/usr/bin/env python3
"""CI gate for the Claude PR review workflow.

Claude reviews the pull request and returns its findings as structured JSON.
This script, not Claude, decides whether the PR gets an approval:

* ``dismiss``: withdraw earlier approvals from the workflow bot. Run this at
  the start of each review, so an approval never outlives the commit it was
  given for (branch protection does not dismiss stale reviews here).
  Branch protection can restrict who may dismiss reviews; when the bot may
  not dismiss, it submits a REQUEST_CHANGES review instead. GitHub counts only
  each reviewer's latest review, so this replaces the bot's approval until
  the gate approves again.
* ``gate``: parse Claude's findings. With zero critical or high findings, the
  script submits an APPROVE review pinned to the reviewed commit. Otherwise it
  dismisses bot approvals and exits non-zero. Missing or invalid output fails
  closed: no approval.

GitHub calls go through the ``gh`` CLI, authenticated by ``GH_TOKEN``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field

SEVERITIES = ("critical", "high", "medium", "low", "nit")
BLOCKING_SEVERITIES = frozenset({"critical", "high"})
BOT_LOGIN = "github-actions[bot]"
APPROVAL_MARKER = "<!-- claude-review-gate -->"


@dataclass
class Decision:
    approve: bool
    reason: str
    counts: dict[str, int] = field(default_factory=dict)
    blocking: list[dict] = field(default_factory=list)
    summary: str = ""


def evaluate(raw: str | None) -> Decision:
    """Decide from Claude's structured output. Fails closed on bad input."""
    if not raw or not raw.strip():
        return Decision(False, "Claude returned no structured output.")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return Decision(False, f"Claude output is not valid JSON: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        return Decision(False, "Claude output has no 'findings' list.")

    counts = {severity: 0 for severity in SEVERITIES}
    blocking: list[dict] = []
    for index, finding in enumerate(data["findings"]):
        if not isinstance(finding, dict):
            return Decision(False, f"Finding {index} is not an object.")
        severity = str(finding.get("severity", "")).strip().lower()
        if severity not in counts:
            return Decision(False, f"Finding {index} has unknown severity {finding.get('severity')!r}.")
        counts[severity] += 1
        if severity in BLOCKING_SEVERITIES:
            blocking.append(finding)

    summary = str(data.get("summary", "")).strip()
    if blocking:
        return Decision(False, f"{len(blocking)} critical/high finding(s).", counts, blocking, summary)
    return Decision(True, "No critical or high findings.", counts, [], summary)


def _counts_line(counts: dict[str, int]) -> str:
    return ", ".join(f"{severity}: {counts.get(severity, 0)}" for severity in SEVERITIES)


def render_report(decision: Decision) -> str:
    verdict = "APPROVED" if decision.approve else "NOT APPROVED"
    lines = [f"### Claude review gate: {verdict}", "", decision.reason]
    if decision.counts:
        lines += ["", f"Findings by severity: {_counts_line(decision.counts)}"]
    if decision.summary:
        lines += ["", decision.summary]
    if decision.blocking:
        lines += ["", "Blocking findings:"]
        for finding in decision.blocking:
            where = finding.get("file", "?")
            if finding.get("line"):
                where = f"{where}:{finding['line']}"
            lines.append(f"- **{finding.get('severity')}** `{where}`: {finding.get('title', '')}")
    return "\n".join(lines) + "\n"


def gh(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(["gh", *args], input=input_text, capture_output=True, text=True, check=True)
    return result.stdout


def _bot_reviews(repo: str, pr: str) -> list[dict]:
    raw = gh("api", "--paginate", "--slurp", f"repos/{repo}/pulls/{pr}/reviews")
    pages = json.loads(raw or "[]")
    return [review for page in pages for review in page if (review.get("user") or {}).get("login") == BOT_LOGIN]


def dismiss_bot_approvals(repo: str, pr: str, message: str) -> int:
    """Withdraw the bot's approvals. Returns the number of approvals withdrawn."""
    reviews = _bot_reviews(repo, pr)
    approvals = [review for review in reviews if review.get("state") == "APPROVED"]
    withdrawn = 0
    blocked = False
    for review in approvals:
        try:
            gh(
                "api", "--method", "PUT",
                f"repos/{repo}/pulls/{pr}/reviews/{review['id']}/dismissals",
                "-f", f"message={message}", "-f", "event=DISMISS",
            )
            withdrawn += 1
        except subprocess.CalledProcessError as exc:
            print(f"Cannot dismiss review {review['id']}: {(exc.stderr or '').strip()}")
            blocked = True
    # Reviews come back oldest first. If dismissal is not allowed and the bot's
    # latest decisive review is still an approval, supersede it.
    decisive = [review for review in reviews if review.get("state") in ("APPROVED", "CHANGES_REQUESTED")]
    if blocked and decisive and decisive[-1].get("state") == "APPROVED":
        payload = json.dumps({"event": "REQUEST_CHANGES", "body": f"{APPROVAL_MARKER}\n{message}"})
        gh("api", "--method", "POST", f"repos/{repo}/pulls/{pr}/reviews", "--input", "-", input_text=payload)
        withdrawn = len(approvals)
    return withdrawn


def approve(repo: str, pr: str, sha: str, body: str) -> None:
    payload = json.dumps({"commit_id": sha, "event": "APPROVE", "body": f"{APPROVAL_MARKER}\n{body}"})
    gh("api", "--method", "POST", f"repos/{repo}/pulls/{pr}/reviews", "--input", "-", input_text=payload)


def current_head(repo: str, pr: str) -> str:
    return gh("api", f"repos/{repo}/pulls/{pr}", "--jq", ".head.sha").strip()


def write_step_summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("dismiss", "gate"))
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--sha", help="Commit that Claude reviewed (gate only).")
    parser.add_argument("--findings-env", default="CLAUDE_FINDINGS",
                        help="Environment variable that holds Claude's structured output.")
    args = parser.parse_args(argv)

    if args.command == "dismiss":
        count = dismiss_bot_approvals(args.repo, args.pr, "New commits pushed; Claude review is running again.")
        print(f"Dismissed {count} earlier bot approval(s).")
        return 0

    if not args.sha:
        parser.error("gate needs --sha")
    decision = evaluate(os.environ.get(args.findings_env))
    report = render_report(decision)
    print(report)
    write_step_summary(report)

    if not decision.approve:
        dismiss_bot_approvals(args.repo, args.pr, f"Claude review gate: {decision.reason}")
        return 1

    head = current_head(args.repo, args.pr)
    if head != args.sha:
        print(f"PR head moved to {head}; reviewed {args.sha}. Skipping approval; the new run will decide.")
        return 1
    approve(args.repo, args.pr, args.sha, report)
    print("Submitted APPROVE review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
