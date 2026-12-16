import importlib.util
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "validate_scaffold.py"
SPEC = importlib.util.spec_from_file_location("validate_scaffold", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ValidateScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "task").mkdir()
        self.checker = MODULE.Checker(self.root, strict=False)

    def tearDown(self):
        self.temporary.cleanup()

    def test_container_agent_home_passes_the_host_path_scan(self):
        environment = self.root / "task/environment"
        environment.mkdir()
        (environment / "Dockerfile").write_text(
            "FROM --platform=linux/amd64 debian:bookworm-slim\n"
            "RUN useradd --create-home --home-dir /opt/agent --shell /bin/bash agent\n"
            "ENV HOME=/opt/agent\nUSER agent\n")
        self.checker.check_paths_and_markers()
        self.assertFalse(any("machine-local" in error for error in self.checker.errors))

    def test_task_slug_is_kebab_case_and_at_most_three_words(self):
        self.checker.check_task_name("aligned/target-evidence-ranking-workflow")
        self.assertTrue(any("at most three" in error for error in self.checker.errors))

        checker = MODULE.Checker(self.root, strict=False)
        checker.check_task_name("aligned/target_evidence")
        self.assertTrue(any("kebab-case" in error for error in checker.errors))

    def test_runtime_image_override_and_templated_log_dir_are_rejected(self):
        path = self.root / "task/task.toml"
        path.write_text('[environment]\ndocker_image = "local-only:latest"\n'
                        '[verifier.env]\nLOG_DIR = "${LOG_DIR:-/logs/verifier}"\n')
        self.checker.check_toml()
        self.assertTrue(any("bypasses environment/Dockerfile" in e for e in self.checker.errors))
        self.assertTrue(any("LOG_DIR must be the literal" in e for e in self.checker.errors))
        path.write_text('[environment]\n[verifier.env]\nLOG_DIR = "/logs/verifier"\n')
        checker = MODULE.Checker(self.root, strict=False)
        checker.check_toml()
        self.assertFalse(any("bypasses" in e or "LOG_DIR" in e for e in checker.errors))

    def test_source_requires_string_even_with_namespaced_task_name(self):
        path = self.root / "task/task.toml"
        for value, rejected in (('["paper-a", "paper-b"]', True), ('"paper-a; paper-b"', False), ('3', True)):
            path.write_text(f'source={value}\n[task]\nname="aligned/valid-name"\n')
            checker = MODULE.Checker(self.root, strict=False)
            checker.check_toml()
            self.assertEqual(any("source must be a string" in error for error in checker.errors), rejected)

    def test_modal_runtime_rejects_add_but_accepts_copy_and_extraction(self):
        directory = self.root / "task/environment"
        directory.mkdir()
        path = directory / "Dockerfile"
        path.write_text("FROM --platform=linux/amd64 python:3.12-slim\nADD wheels/deps.tar.gz /opt/deps/\n")
        self.checker.check_dockerfiles()
        self.assertTrue(any("local ADD" in error for error in self.checker.errors))
        path.write_text("FROM --platform=linux/amd64 python:3.12-slim\nCOPY data/ /workspace/data/\nCOPY wheels/deps.tar.gz /opt/deps.tar.gz\nRUN mkdir /opt/deps && tar -xzf /opt/deps.tar.gz -C /opt/deps && rm /opt/deps.tar.gz\nRUN ln -sf /usr/local/bin/python3 /usr/bin/python3\n")
        checker = MODULE.Checker(self.root, strict=False)
        checker.check_dockerfiles()
        self.assertFalse(checker.errors, checker.errors)

    def test_official_python_base_must_expose_python3_on_the_minimal_path(self):
        directory = self.root / "task/environment"
        directory.mkdir()
        path = directory / "Dockerfile"
        for base, fixed, rejected in (
            ("python:3.12-slim-bookworm@sha256:" + "a" * 64, False, True),
            ("docker.io/library/python:3.11-slim", False, True),
            ("python:3.12-slim", True, False),
            ("debian:bookworm-slim", False, False),
            ("ghcr.io/acme/python:3.12", False, False),
        ):
            with self.subTest(base=base, fixed=fixed):
                fix = "RUN ln -sf /usr/local/bin/python3 /usr/bin/python3\n" if fixed else ""
                path.write_text(f"FROM --platform=linux/amd64 {base}\nCOPY data/ /workspace/data/\n{fix}")
                checker = MODULE.Checker(self.root, strict=False)
                checker.check_dockerfiles()
                errors = [error for error in checker.errors if "/usr/local/bin" in error]
                self.assertEqual(bool(errors), rejected, checker.errors)
                if rejected:
                    self.assertIn("RUN ln -sf /usr/local/bin/python3 /usr/bin/python3", errors[0])
        # Only the final stage is the runtime image.
        path.write_text(
            "FROM --platform=linux/amd64 python:3.12-slim AS build\n"
            "FROM --platform=linux/amd64 debian:bookworm-slim\nCOPY data/ /workspace/data/\n"
        )
        checker = MODULE.Checker(self.root, strict=False)
        checker.check_dockerfiles()
        self.assertFalse([error for error in checker.errors if "/usr/local/bin" in error])

    def test_runtime_image_must_copy_vendored_data(self):
        directory = self.root / "task/environment"
        directory.mkdir()
        path = directory / "Dockerfile"
        path.write_text("FROM --platform=linux/amd64 python:3.12-slim\n")
        self.checker.check_dockerfiles()
        self.assertTrue(any("must copy vendored data/" in error for error in self.checker.errors))

    def test_exact_starter_fixture_is_rejected(self):
        data = self.root / "task/environment/data"
        data.mkdir(parents=True)
        (data / "input.csv").write_text(
            "\n".join(MODULE.SCAFFOLD_INPUT_LINES) + "\n", encoding="utf-8"
        )
        self.checker.check_leftover_authoring_artifacts()
        self.assertTrue(any("unchanged six-line scaffold" in error for error in self.checker.errors))

    def test_instruction_inputs_must_be_vendored(self):
        (self.root / "task/instruction.md").write_text(
            "Read `/workspace/data/observations.csv` and write `/workspace/output/result.json`.\n"
        )
        self.checker.check_paths_and_markers()
        self.assertIn(
            "runtime input is not vendored: /workspace/data/observations.csv",
            self.checker.errors,
        )
        data = self.root / "task/environment/data"
        data.mkdir(parents=True)
        (data / "observations.csv").write_text("id,value\nA,1\n")
        checker = MODULE.Checker(self.root, strict=False)
        checker.check_paths_and_markers()
        self.assertFalse(checker.errors, checker.errors)

    def test_public_network_mode_is_rejected(self):
        path = self.root / "task/task.toml"
        path.write_text('[environment]\nnetwork_mode = "public"\n')
        self.checker.check_toml()
        self.assertTrue(any('network_mode must be "no-network"' in error for error in self.checker.errors))

    def test_instruction_input_cannot_escape_vendored_data(self):
        (self.root / "task/instruction.md").write_text(
            "Read `/workspace/data/linked.csv` and write `/workspace/output/result.json`.\n"
        )
        data = self.root / "task/environment/data"
        data.mkdir(parents=True)
        external = self.root / "external.csv"
        external.write_text("id,value\nA,1\n")
        (data / "linked.csv").symlink_to(external)
        self.checker.check_paths_and_markers()
        self.assertTrue(any("escapes vendored data/" in error for error in self.checker.errors))

    def test_authoring_generator_is_rejected_from_runtime_tree(self):
        environment = self.root / "task/environment"
        environment.mkdir(parents=True)
        (environment / "generate_data.py").write_text("print('fixture')\n", encoding="utf-8")
        self.checker.check_leftover_authoring_artifacts()
        self.assertTrue(any("authoring generator" in error for error in self.checker.errors))

    def test_unsupported_optional_pytest_guard_is_rejected(self):
        tests = self.root / "task/tests"
        tests.mkdir(parents=True)
        (tests / "test.sh").write_text(
            """#!/usr/bin/env bash
if python3 -m pytest --version >/dev/null 2>&1; then
  python3 -m pytest /tests/test_outputs.py
else
  python3 /tests/test_outputs.py
fi
echo 1 > /logs/verifier/reward.txt
""",
            encoding="utf-8",
        )
        self.checker.check_scripts()
        self.assertTrue(any("optional pytest guard" in error for error in self.checker.errors))


if __name__ == "__main__":
    unittest.main()
