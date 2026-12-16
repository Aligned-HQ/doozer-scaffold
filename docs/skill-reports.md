# Skill reports

This page supplements the fixer, review, and verification steps in the
[main authoring guide](../README.md).

Each skill wrapper overwrites its Markdown result in `skill-reports/`. The
shared `skill-status.md` file is overwritten at the start and end of every run;
the current skill is marked `Run` while active and `Pass` or `Fail` when it
finishes. The final checker reads these reports and requires passing
task-fixer, task-review, trajectory-review, and final-audit results in order. The task-fixer
report retains the final handoff rather than the agent's intermediate tool
transcript. Inspect the task-review scorecard, the trajectory verdict and
the final contract audit before upload. Packaging copies only these files.

- `task-fixer.md`
- `task-review.md`
- `trajectory-review.md`
- `final-audit.md`

## Private review evidence

When importing a synth-pipeline task, keep the matching supporting files from
the original run's `skill-reports/` in the gitignored `.review-evidence/`
directory at the repository root. The reviewer also reads them in their
original location. Keep them out of `task/` and `trajectories/`.

```bash
mkdir -p .review-evidence
for file in data-provenance.md verifier-probes.md task-design-preflight.json docker-validation.md; do
    if [ -f "$SOURCE_REPORTS/$file" ]; then
        cp "$SOURCE_REPORTS/$file" .review-evidence/
    fi
done
```

Set `SOURCE_REPORTS` to the local source report directory before copying.
Check that the evidence matches this task revision. Record any differences.
For a new task, document sources and any reasons for using synthetic data
in `.review-evidence/data-provenance.md`. Include only actual probe results.

## Review identity

All four wrappers use Codex `gpt-6.3-astra` with medium reasoning for submission.
An explicit Claude run provides a local preview. Each Codex report records
the requested settings, rubric digest and task digest. The fixer records its
output task. Later reviews reject task changes during a run. Verification and
packaging compare the reviewed task against the current task from task-review
onward. If you edit the task, rerun the affected reviews in order.

The task digest covers sorted relative file paths and file contents. It ignores
top-level runner logs and output, Python caches and macOS Finder metadata.
A change to private evidence alone requires a fresh review even though the task
digest does not cover it.

## Approved rules

Before starting or resuming a campaign, Harbor downloads a release from
`gs://workbench-688ed-doozer-review-rules/releases/` over HTTPS. Anyone
with the URL can read it without a Google login. Keep this bucket exclusively
for public review rules. Never put task data, reports or credentials there.

Each release contains the four skill instructions, the Doozer review context,
the task-fixer dependency
helper and `task_implementation.toml`. The runner verifies the SHA-256 pinned
in `scripts/review_rules.py` before parsing the response. It restores missing
or modified files, including both CLI mirrors. A failed download or integrity
check stops the campaign. Quick trials, smoke tests and dry runs skip the
campaign download.

To restore the approved files without launching a campaign, run

```bash
./harbor_runner.py --sync-review-rules
```

Skill wrappers verify the installed release before each review. They fetch
it if needed and fail the review if the files have changed by the end.
Verification and packaging check the local files and each report's
`Rules SHA-256` against the release pin. Rerun all four wrappers after a
release change. The four Markdown reports remain the only exported review
files.

The checks depend on a trusted copy of the runner and verification scripts.
A reported hash records which release the wrapper used. It cannot authenticate
a report supplied by someone who controls the scripts. For independent
assurance, rerun the reviews in a trusted environment.

## Publishing a release

Maintainers update both skill mirrors together and review the six source
files listed in `scripts/review_rules.py`. If updating the upstream rubric,
also update the source revision and rubric hash in `scripts/test_review_rules.py`.
Build and inspect the proposed public bundle outside the repository.

```bash
release_dir=$(mktemp -d)
python3 -I scripts/review_rules.py build > "$release_dir/rules.json"
python3 -m json.tool "$release_dir/rules.json" | less
digest=$(shasum -a 256 "$release_dir/rules.json" | cut -d' ' -f1)
echo "$digest"
```

After review, set `RELEASE` to that digest, run `make test` and publish
using a maintainer account. Use a new object for each release. The generation
precondition prevents overwriting a previous release.

```bash
gcloud storage cp "$release_dir/rules.json" \
  "gs://workbench-688ed-doozer-review-rules/releases/$digest.json" \
  --project=workbench-688ed --if-generation-match=0 \
  --content-type=application/json --cache-control=public,max-age=31536000,immutable
./harbor_runner.py --sync-review-rules
```

Distribute the updated pin and mirrors together after the download succeeds.
Existing scaffold versions stay pinned to their own release.
