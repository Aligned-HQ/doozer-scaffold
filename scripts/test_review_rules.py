"""Check the pinned synth-pipeline rubric and both CLI skill mirrors."""

import hashlib
import tempfile
import tomllib
import unittest
from pathlib import Path

import review_rules as rules

ROOT = Path(__file__).resolve().parents[1]
# synth-pipeline 632c64cba23a7d4ef1f55cb446d977fd5a06eb98
RUBRIC_SHA256 = "7c28dc37e8c9530f21a46544444ceb243e098c0d8772d64728302b95049587e6"


def main() -> None:
    rubric = (ROOT / "task_implementation.toml").read_bytes()
    assert hashlib.sha256(rubric).hexdigest() == RUBRIC_SHA256, (
        "Rubric differs from the pinned synth-pipeline copy. Review the skills "
        "against upstream before updating the pin."
    )
    upstream = ROOT / ".agents/skills/task-review/SKILL.md"
    assert hashlib.sha256(upstream.read_bytes()).hexdigest() == (
        "a0e238e014fb42a11e7ce9b6a989060f9c6bd015d41b06c0d28b51b725bb578e"
    ), "Keep the revision-6 skill intact. Put Doozer context in DOOZER.md."
    criteria = tomllib.loads(rubric.decode())["criteria"]
    assert len({row["name"] for row in criteria}) == len(criteria)
    for skill in ("task-fixer", "task-review", "trajectory-review", "final-audit"):
        path = Path("skills", skill, "SKILL.md")
        instructions = (ROOT / ".agents" / path).read_bytes()
        assert instructions == (ROOT / ".claude" / path).read_bytes(), skill
        assert b"task_implementation.toml" in instructions, skill
    print(f"Verified {len(criteria)} rubric criteria and four mirrored skills.")


class ReleaseTests(unittest.TestCase):
    def test_restores_both_mirrors_and_rubric(self):
        release = rules.bundle(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            rules.install(root, release)
            for path in rules.destinations(root, ".agents/skills/task-review/SKILL.md"):
                path.write_text("same unauthorized edit")
            (root / "task_implementation.toml").write_text("different rubric")
            with self.assertRaises(rules.RulesError):
                rules.verify(rules.bundle(root))
            rules.install(root, release)
            self.assertEqual(rules.bundle(root), release)

    def test_corrupt_download_never_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with self.assertRaisesRegex(rules.RulesError, "SHA-256"):
                rules.install(root, rules.bundle(ROOT) + b" ")
            self.assertFalse(list(root.iterdir()))

    def test_refuses_linked_directory_before_restoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".claude").symlink_to(root)
            with self.assertRaisesRegex(rules.RulesError, "linked"):
                rules.install(root, rules.bundle(ROOT))
            self.assertFalse((root / "task_implementation.toml").exists())


if __name__ == "__main__":
    main()
    unittest.main()
