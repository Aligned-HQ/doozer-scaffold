from __future__ import annotations

import contextlib
import io
import importlib.util
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack


SCRIPT = Path(__file__).resolve().parents[1] / "harbor_runner.py"
SPEC = importlib.util.spec_from_file_location("ddp_harbor_runner", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class Response:
    status = 200
    headers: dict[str, str] = {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return b'{"state":"OK"}'


class HarborRunnerResilienceTests(unittest.TestCase):
    def test_system_python_uses_project_venv_once(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(MODULE.os, "execv") as execute:
            root = Path(tmp)
            python = root / ".venv/bin/python3"
            python.parent.mkdir(parents=True)
            python.symlink_to(sys.executable)
            (root / ".venv/pyvenv.cfg").touch()
            with patch.object(sys, "prefix", sys.base_prefix):
                MODULE.use_project_python(root)
                execute.assert_called_once_with(str(python), [str(python), *sys.argv])
                execute.reset_mock()
                with patch.object(sys, "executable", str(python)):
                    MODULE.use_project_python(root)
            with patch.object(sys, "prefix", str(root / "custom")):
                MODULE.use_project_python(root)
            execute.assert_not_called()

    def test_live_dashboard_only_on_interactive_console(self):
        for interactive in (True, False):
            console = SimpleNamespace(is_terminal=True, is_interactive=interactive)
            with patch.object(MODULE, "runner_console", return_value=console), \
                    patch.object(MODULE, "Live") as live, \
                    patch.object(MODULE, "_poll_remote_status_loop") as poll:
                MODULE.poll_remote_status(
                    "https://example.test", "run", None, minimum_delay=1,
                    maximum_delay=2, progress_interval=30, agent_order=None,
                    state_path=Path("state.json"), state={},
                )
                self.assertIs(poll.call_args.kwargs["live"], live.return_value if interactive else None)
                self.assertEqual(live.called, interactive)

    def test_no_submission_when_rule_sync_fails(self):
        with patch.object(MODULE.subprocess, "run", return_value=SimpleNamespace(returncode=1)) as sync, \
                patch.object(MODULE, "run_remote") as submit:
            with self.assertRaisesRegex(SystemExit, "approved Doozer review rules"):
                MODULE.main([str(SCRIPT.parent / "task")])
            self.assertEqual(sync.call_args.args[0][-1], "sync")
            submit.assert_not_called()

    def test_neon_only_default_campaign(self):
        args = SimpleNamespace(run=None, n_concurrent=None,
                               default_concurrency=MODULE.REMOTE_DEFAULT_CONCURRENCY,
                               repeats=MODULE.REMOTE_DEFAULT_REPEATS)
        self.assertEqual(args.repeats, 1)
        self.assertEqual(MODULE.remote_agent_payload(args), [{
            "id": "gemini-4-neon", "agent": "antigravity",
            "model": "google/gemini-4-neon", "concurrency": 8,
        }])

    def test_task_snapshots_default_to_no_network(self):
        self.assertEqual(MODULE.DEFAULT_NETWORK_MODE, "no-network")
        self.assertEqual(MODULE.docker_network_args(MODULE.DEFAULT_NETWORK_MODE), ["--network", "none"])

    def test_oracle_rejection_downloads_archive_and_keeps_verdict_on_archive_failure(self):
        for fail_download in (False, True):
            with self.subTest(fail_download=fail_download), tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
                root = Path(temporary)
                run_id = "hr_oracle_rejected_123"
                args = SimpleNamespace(
                    env="modal", archive_only=False, oracle_sort=False, dry_run=False,
                    env_file=None, agent_env=[], verifier_env=[], environment_kwarg=[],
                    agent_kwarg=[], artifact=[], modal_secret=[], workbench_token="test-token",
                    remote_poll_min=1, remote_poll_max=2, remote_progress_interval_sec=1,
                    service_url="https://example.test", jobs_dir=root / "jobs", run_id=run_id,
                    resume=True, archive_completed=True, completed_trajectories_dir=root / "trajectories",
                )
                status = {"state": "ORACLE_FAILED", "terminal_reason": "ORACLE_REJECTED"}
                results = {"oracle": {"verdict": "FAIL", "reward": 0}, "summary": {}, "trials": []}
                requests = []
                def request(method, url, token, **kwargs):
                    requests.append(url)
                    if url.endswith("/results"):
                        return 200, results, {}
                    if url.endswith("/trajectories"):
                        return 200, {"size_bytes": 100, "entry_count": 1, "sha256": "test"}, {}
                    return 200, status, {}
                stack.enter_context(patch.object(MODULE, "ensure_pipeline_harbor_stage"))
                stack.enter_context(patch.object(MODULE, "remote_agent_payload", return_value=[]))
                stack.enter_context(patch.object(MODULE, "remote_json_request_with_retry", side_effect=request))
                stack.enter_context(patch.object(MODULE, "poll_remote_status", return_value=status))
                archive = root / "trajectories" / run_id
                download = stack.enter_context(patch.object(MODULE, "download_remote_archive", return_value=archive,
                    side_effect=MODULE.RemoteClientError(503, "unavailable", "archive unavailable") if fail_download else None))
                stack.enter_context(patch.object(MODULE, "preserve_remote_trajectory_archive", return_value=archive))
                result = MODULE.run_remote(root / "task", args)
                download.assert_called_once()
                self.assertTrue(any(url.endswith("/trajectories") for url in requests))
                self.assertEqual(json.loads((archive / "remote-results.json").read_text())["oracle"]["reward"], 0)
                if not fail_download:
                    self.assertEqual(result, 3)

    def test_remote_submit_waits_while_owner_quota_is_full(self):
        quota = MODULE.RemoteClientError(429, "quota", "The per-user Harbor run quota is full.")
        created = (201, {"run_id": "hr_waited"}, {})
        calls, waits, now = [], [], [0.0]

        def request(*args, **kwargs):
            calls.append(kwargs.get("headers"))
            if len(calls) < 3:
                raise quota
            return created

        def sleep(seconds):
            waits.append(seconds)
            now[0] += seconds

        with patch.object(MODULE, "remote_json_request_with_retry", side_effect=request), \
             contextlib.redirect_stdout(io.StringIO()):
            result = MODULE.remote_submit_with_quota_wait(
                "POST", "https://example.test/v1/harbor/runs", "token",
                headers={"Idempotency-Key": "key-1"}, max_wait=600, sleep=sleep, clock=lambda: now[0],
            )
        self.assertEqual(result, created)
        self.assertEqual(waits, [60.0, 60.0])
        # Every resend reuses the same idempotency key, so no duplicate run is created.
        self.assertEqual(calls, [{"Idempotency-Key": "key-1"}] * 3)

    def test_remote_submit_gives_up_on_quota_after_wait_budget(self):
        quota = MODULE.RemoteClientError(429, "quota", "The per-user Harbor run quota is full.")
        waits, now = [], [0.0]

        def sleep(seconds):
            waits.append(seconds)
            now[0] += seconds

        with patch.object(MODULE, "remote_json_request_with_retry", side_effect=quota), \
             contextlib.redirect_stdout(io.StringIO()), self.assertRaises(MODULE.RemoteClientError):
            MODULE.remote_submit_with_quota_wait(
                "POST", "https://example.test/v1/harbor/runs", "token",
                max_wait=150, sleep=sleep, clock=lambda: now[0],
            )
        self.assertEqual(waits, [60.0, 60.0, 30.0])

    def test_remote_submit_does_not_wait_on_other_errors(self):
        for error in (
            MODULE.RemoteClientError(429, "rate_limited", "slow down"),
            MODULE.RemoteClientError(503, "unavailable", "down"),
        ):
            with self.subTest(code=error.code), \
                 patch.object(MODULE, "remote_json_request_with_retry", side_effect=error), \
                 self.assertRaises(MODULE.RemoteClientError):
                MODULE.remote_submit_with_quota_wait(
                    "POST", "https://example.test/v1/harbor/runs", "token",
                    max_wait=600, sleep=lambda _: self.fail("must not wait"), clock=lambda: 0.0,
                )

    def test_remote_quota_wait_reads_environment_override(self):
        with patch.dict(MODULE.os.environ, {MODULE.REMOTE_QUOTA_WAIT_SECONDS_ENV: "90"}):
            self.assertEqual(MODULE.remote_quota_wait_seconds(), 90.0)
        with patch.dict(MODULE.os.environ, {MODULE.REMOTE_QUOTA_WAIT_SECONDS_ENV: "bogus"}):
            self.assertEqual(MODULE.remote_quota_wait_seconds(), MODULE.REMOTE_QUOTA_WAIT_DEFAULT_SECONDS)

    def test_modal_scanner_allows_scientific_identifiers(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "README.md"
            path.write_text(
                "`modal_observations.csv` tests coupled-oscillator modal prediction.\n"
                "modal_response_covariance and modal_frequency_measurements are data fields.\n"
            )
            MODULE.remote_scan_file(path)

    def test_modal_scanner_rejects_api_and_proxy_tokens(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "README.md"
            for prefix in ("ak", "as", "wk", "ws"):
                with self.subTest(prefix=prefix):
                    path.write_text(f'Example: "{prefix}-AbCd0123456789EfGhIjKlMn"')
                    with self.assertRaises(MODULE.RemoteInputError):
                        MODULE.remote_scan_file(path)

    def test_modal_scanner_still_rejects_explicit_credential_assignments(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "README.md"
            for name in ("MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET"):
                with self.subTest(name=name):
                    path.write_text(f'{name}="modal_synthetic_legacy_value"')
                    with self.assertRaises(MODULE.RemoteInputError):
                        MODULE.remote_scan_file(path)

    def test_certifi_public_ca_is_allowed_but_disguised_keys_are_rejected(self):
        import ssl
        certificate = ssl.DER_cert_to_PEM_cert(ssl.create_default_context().get_ca_certs(binary_form=True)[0])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "certifi/cacert.pem"
            path.parent.mkdir()
            path.write_text("# public roots\n" + certificate)
            MODULE.remote_scan_file(path)
            for bad in ("-----BEGIN PRIVATE KEY-----\nsecret\n-----END PRIVATE KEY-----", certificate + "secret", "-----BEGIN CERTIFICATE-----\ninvalid\n-----END CERTIFICATE-----"):
                path.write_text(bad)
                with self.assertRaises(MODULE.RemoteInputError):
                    MODULE.remote_scan_file(path)

    def test_remote_runs_select_the_modal_v2_execution_policy(self):
        payload = MODULE.remote_execution_payload(
            SimpleNamespace(repeats=1, pass_threshold=1.0),
            [],
        )

        self.assertEqual(payload["execution_policy_id"], "scientific-offline-modal-v2")

    def test_remote_summary_preserves_client_and_service_run_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            results = {
                "run_id": "hr_service",
                "complete": True,
                "oracle": {"verdict": "PASS", "reward": 1},
                "trials": [],
            }
            MODULE.write_remote_results_summary(
                destination,
                "hr_service",
                "attempt-1-preflight",
                "task",
                "COMPLETE",
                results,
                (),
            )
            written = json.loads((destination / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(written["run_id"], "hr_service")
            self.assertEqual(written["client_run_id"], "attempt-1-preflight")

    def test_token_file_is_reread_after_rotation(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "runner-token"
            path.write_text("old-token\n", encoding="utf-8")
            provider = MODULE.RemoteTokenProvider(token_file=path)
            self.assertEqual(provider(), "old-token")
            path.write_text("new-token\n", encoding="utf-8")
            self.assertEqual(provider(), "new-token")

    def test_http_401_retries_with_rotated_token_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "runner-token"
            path.write_text("old-token\n", encoding="utf-8")
            provider = MODULE.RemoteTokenProvider(token_file=path)
            seen: list[str | None] = []

            def opener(request, *, timeout):
                del timeout
                seen.append(request.get_header("Authorization"))
                if len(seen) == 1:
                    path.write_text("new-token\n", encoding="utf-8")
                    raise urllib.error.HTTPError(
                        request.full_url,
                        401,
                        "expired",
                        {},
                        io.BytesIO(b'{"error":{"message":"expired"}}'),
                    )
                return Response()

            with patch("ddp_harbor_runner.urllib.request.urlopen", side_effect=opener):
                status, payload, _headers = MODULE.remote_json_request(
                    "GET", "https://workbench.example/v1/status", provider
                )
            self.assertEqual(status, 200)
            self.assertEqual(payload, {"state": "OK"})
            self.assertEqual(seen, ["Bearer old-token", "Bearer new-token"])


if __name__ == "__main__":
    unittest.main()
