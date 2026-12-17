---
name: task-fixer
description: Prepare a Harbor task folder to run its Oracle by repairing metadata,
  offline Docker configuration, required build-support files, executable
  entrypoints, and canonical paths without editing the instruction, solution, or
  verifier logic. Use when a task needs to be made Oracle-ready or its
  environment and metadata need to be repaired.
---

# Task Fixer

Prepare one Harbor task to run its Oracle. The Oracle-ready state means that the
task metadata, build contexts, runtime image configuration, local inputs, and
paths are internally consistent. It does not mean that the Oracle has passed;
the Oracle is run by the task runner after this skill finishes.

## Scope

The task-fixer may edit only task metadata and environment/build-support files:

- `task.toml` and task-local Docker/build metadata;
- `environment/Dockerfile` and support files used by that Dockerfile;
- an existing task-local `README.md` when factual reviewer notes need repair;
  the file is optional and must not be created solely for scaffold compliance;
- `tests/data/` and, only when explicitly requested for local two-image testing,
  an existing `tests/Dockerfile`; the verifier implementation remains read-only;
- task-local runtime input data that must be vendored for an offline build.

Read `instruction.md`, the solution directory, and the verifier directory to
discover their contracts and dependencies, but never edit them. In particular,
never edit `instruction.md`, `solution/solve.py` (or any other solution file),
`tests/test.sh`, verifier Python files, test thresholds, fixtures, or expected
outputs. The content of existing solution and verifier entrypoints is
read-only, but changing the executable bit on an existing required shell
entrypoint is allowed. The one content exception is the isolation and
reward-reset preamble of `tests/test.sh` described in "Isolate the verifier
entrypoint" below: apply it, and change nothing else in that file. Do not create
placeholder solution or test implementations. If a required repair would need scientific or verifier content
changed, report the blocker for the task author.

## Select the runtime

For expert-run Doozer tasks, use the Harbor/Modal contract in this section.
The Google Nexus submission service is a separate runtime.
Do not apply Nexus-only image selection rules to Harbor/Modal.

**Harbor image selection.** Remove `[environment].docker_image` for this pipeline.
Harbor must build `environment/Dockerfile`, the same Dockerfile that the automated Docker stage validates.
An image override bypasses that Dockerfile and can omit dependencies and verifier directories.
Keep `LOG_DIR` metadata literal: `/logs/verifier`.
Validate imports with `PATH=/usr/bin:/bin` and no network.

## Deployment constraints

The expert runs the Oracle through Harbor/Modal before any later submission.
Nexus-specific restrictions apply only to that later submission.
Preserve the scientific contract across both runtimes.

**Task name namespace.** `[task].name` must use the `org/name` form, for
example `independent/lpxh-screen-triage`.
Harbor validates the extracted directory and parsed metadata before it recognizes a task.
Invalid metadata or a missing verifier entrypoint can make Harbor treat the directory as a dataset.
For `ValueError: Either datasets or tasks must be provided.`, inspect the executor's discovery report.
Do not assume that the namespace caused this error.
Preserve an existing namespaced identity.
If top-level `source` is present, it must be a string, not an array or table.
Preserve every provenance reference when correcting this metadata type.
Do not erase provenance or change task science to satisfy the parser.

**Network.** Set `[environment].network_mode = "no-network"` for both the
Oracle and agent trials. All scientific source records, model assets, Python
libraries, and code needed at runtime must be vendored. If the instruction,
solution, or verifier requires an HTTP call or download, report the missing
data to the task author; do not pretend that a metadata edit repairs it. No
step in the submitted task may fetch or install a package from the network.
Use a Debian-based Linux/amd64 final runtime stage for sealed Harbor tasks. Multi-stage builds are supported. Workbench
adds agent CLIs in its private image-build layer and limits agent egress to
model provider hosts. Do not install these CLIs, add provider hosts, or change
the task network mode in the submitted task.

**One container.** The sandbox runs a single container and ignores
`[verifier].environment_mode`; it never builds `tests/Dockerfile`. Everything
`tests/test.sh` imports or invokes must be installed in the runtime image, and
nothing may depend on a builder stage in `tests/Dockerfile`. Docker Compose,
multi-service topologies, and multi-step evaluation are unsupported.

**Layout the sandbox expects.** The submitted archive is extracted with
`environment/` → `/app/`, `tests/` → `/tests/`, and `solution/` → `/solution/`;
`/app/verify` is symlinked to `/tests/`. `solution/solve.sh` runs with the
working directory set to `/app` and must be executable, as must
`tests/test.sh`. The extractor searches at most two levels deep, so keep
nesting shallow. Because extraction is additive to the image, anything the task
reads through `WORKSPACE_DIR`/`DATA_DIR` must already be baked into the image —
do not assume the archive provides it.

**Fail → pass transition.** Validation runs `tests/test.sh` on the unmodified
environment, where it must fail, then runs `solution/solve.sh`, after which it
must pass. A verifier that passes before the solution is applied fails
validation as trivially solvable. A verifier that cannot fail — because it
skips when outputs are missing, defaults to a passing reward, or asserts
nothing — is the same defect.

**Idempotent verifier.** `test.sh` may be executed several times. It must reset
or tolerate any state it creates so repeated runs give the same verdict.

**Reward signal.** `test.sh` must write the reward before it exits.
The coordinator's Harbor/Modal runtime collects `/logs/verifier/reward.txt`.
Do not assume `/logs/tests` is symlinked there; that alias is specific to the
Google submission sandbox. For a script using `LOG_DIR`, set
`[verifier.env].LOG_DIR = "/logs/verifier"` as needed. The directory must exist
at execution time, even if a runtime mount replaces the image's log directory.
`test.sh` must delete any existing `reward.txt` and `reward.json` before grading,
so a file the agent wrote earlier is never collected.
Priority is `reward.txt` (contains `1`), then `reward.json`
(field `reward >= 1.0`), then the exit code. Prefer `reward.txt`.

**Locked-down directories.** The agent runs as `agent` before the root
verifier runs in the same container, so the agent must not be able to write any
path the verifier trusts. In the final runtime stage, after every `COPY` into
these paths and immediately before `USER agent`, set:

| Path | Owner | Mode |
|---|---|---|
| `/` | `root:root` | `0755` |
| `/logs`, `/logs/verifier`, `/logs/artifacts` | `root:root` | `0755` |
| `/logs/agent` | `agent:agent` | `0755` |
| `/tests` | `root:root` | `0755` |
| `/workspace` (the directory itself) | `root:agent` | `1775` (group-writable, sticky) |
| `/workspace/data` (recursive) | `root:root` | directories `0755`, files `0644` |
| `/workspace/output`, other `/workspace` subdirectories, `/solution` (recursive) | `agent:agent` | `0755` on `/workspace/output` and `/solution` |

```dockerfile
RUN mkdir -p /workspace/data /workspace/output /solution /tests \
        /logs/agent /logs/verifier /logs/artifacts \
    && chown root:root / /logs /logs/verifier /logs/artifacts /tests \
    && chmod 0755 / /logs /logs/verifier /logs/artifacts /tests \
    && chown -R agent:agent /workspace /solution /logs/agent \
    && chown root:agent /workspace \
    && chmod 1775 /workspace \
    && chown -R root:root /workspace/data \
    && chmod -R u=rwX,go=rX /workspace/data \
    && chmod 0755 /workspace/output /solution /logs/agent
```

Repair these defects whenever you find them: `chown -R agent ... /logs` (the
solver can pre-write `reward.json`), an agent-owned `/logs/verifier` or `/tests`
(the solver can plant a `conftest.py`), `chmod 777` or `a+w` on `/` or any
system directory, any recursive `chmod -R 777`, an agent-writable
`/workspace/data`, an agent-owned or world-writable `/workspace` (the solver
could rewrite the inputs, or `mv` `data/` aside and replace it, before grading), and
`/workspace` or `/solution` ownership or modes that differ from the table. Every task gets the same layout.

**Isolate the verifier entrypoint.** `tests/test.sh` runs as root after the
agent controlled `/workspace`, `/opt/agent`, and its environment. A user-site
`.pth` hook under `/opt/agent/.local`, an inherited `PYTHONPATH`, or a
`/workspace/pytest.py` can replace pytest or the verifier's imports. Before it
runs pytest, `test.sh` must:

1. `export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin`
   before calling any tool, so an agent-owned `python3`, `find`, or `tee` on an
   inherited `PATH` never runs as root;
2. freeze every process whose real or effective UID (from `/proc/PID/status`)
   is `agent`'s, except PID 1, with `SIGSTOP`, and write reward `0` and exit
   if any is still running after the last pass or there is no `agent` account.
   Freeze only when `test.sh` runs as root (a non-root run would stop itself),
   so a
   background job cannot change the output or logs during grading. Stop, do not
   kill: Harbor's keepalive may run as `agent`, and a stopped keepalive does
   not end the container;
3. `mkdir -p` the log directory and `rm -rf` its `reward.txt`, `reward.json`,
   and `pytest.log` (a planted directory survives `rm -f`, and the root `tee`
   would follow a symlinked log);
4. `cd /tests`, writing reward `0` and exiting non-zero if that fails;
5. `unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTEST_ADDOPTS PYTEST_PLUGINS`;
6. `export HOME=/root PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1`;
7. refuse to grade, writing reward `0`, if the output directory is a symbolic
   link or contains one. The agent owns `/workspace/output`, so a link there
   to a fixture that appears at grading time (for example
   `/tests/data/expected.json`) would let the root verifier compare the answer
   key with itself;
8. invoke pytest as `python3 -I -m pytest` (also for any `--help` plugin probe),
   never as a bare `pytest` or a plain `python3 -m pytest`.

```bash
# Pin PATH first: an inherited PATH could put an agent-owned python3, find or
# tee (for example under /opt/agent/.local/bin or an agent-owned venv) ahead
# of the root-owned system tools.
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
TESTS_DIR=/tests
LOG_DIR="${LOG_DIR:-/logs/verifier}"
# Freeze every process the agent left running. SIGSTOP cannot be caught, so a
# background job cannot change the output or logs during grading. Match the
# real or effective UID from /proc/PID/status: the /proc/PID owner can read
# root for a process that made itself non-dumpable. PID 1 is skipped, and a
# stopped keepalive does not end the container. If anything agent-owned is
# still running after the last pass, or there is no agent account to isolate,
# refuse to grade. Freezing needs root; run as any other user it would stop
# this script, and such a run is not isolated from the agent anyway.
if [ "$(id -u)" != 0 ]; then
    echo "test.sh is not running as root; skipping the agent-process freeze" >&2
elif ! AGENT_UID=$(id -u agent 2>/dev/null); then
    echo "no agent account to isolate; refusing to grade" >&2
    mkdir -p "${LOG_DIR}"
    rm -rf "${LOG_DIR}/reward.txt" "${LOG_DIR}/reward.json"
    echo "0" > "${LOG_DIR}/reward.txt"
    exit 1
else
    all_stopped=0
    for _ in $(seq 1 30); do
        all_stopped=1
        for proc in /proc/[0-9]*; do
            pid=${proc#/proc/}
            [ "${pid}" = 1 ] && continue
            uids=$(awk '/^Uid:/ {print $2, $3; exit}' "${proc}/status" 2>/dev/null)
            case " ${uids} " in *" ${AGENT_UID} "*) ;; *) continue ;; esac
            state=$(awk '/^State:/ {print $2; exit}' "${proc}/status" 2>/dev/null)
            case "${state}" in T|t|Z|X|"") continue ;; esac
            kill -STOP "${pid}" 2>/dev/null || true
            all_stopped=0
        done
        [ "${all_stopped}" = 1 ] && break
        sleep 0.1
    done
    if [ "${all_stopped}" != 1 ]; then
        echo "agent processes are still running; refusing to grade" >&2
        mkdir -p "${LOG_DIR}"
        rm -rf "${LOG_DIR}/reward.txt" "${LOG_DIR}/reward.json"
        echo "0" > "${LOG_DIR}/reward.txt"
        exit 1
    fi
fi
mkdir -p "${LOG_DIR}"
rm -rf "${LOG_DIR}/reward.txt" "${LOG_DIR}/reward.json" "${LOG_DIR}/pytest.log"
if ! cd "${TESTS_DIR}"; then echo "0" > "${LOG_DIR}/reward.txt"; exit 1; fi
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTEST_ADDOPTS PYTEST_PLUGINS
export HOME=/root PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
REWARD_PATH="${LOG_DIR}/reward.txt"
OUTPUT_DIR="${OUTPUT_DIR:-/workspace/output}"
if [ -L "${OUTPUT_DIR}" ] || [ -n "$(find -P "${OUTPUT_DIR}" -type l -print -quit 2>/dev/null)" ]; then
    echo "agent output contains a symbolic link; refusing to grade" >&2
    echo "0" > "${REWARD_PATH}"
    exit 1
fi
python3 -I -m pytest -p no:cacheprovider "${TESTS_DIR}/test_outputs.py" -rA ...
```

This is the only content edit allowed in `tests/test.sh`. Keep the existing
test files, pytest arguments, log paths, and reward logic.

**Check the verifier for working-directory dependence first.** `cd /tests` and
`python3 -I` change the working directory and drop it from `sys.path`. Before
you apply the preamble, read `tests/test.sh` and every verifier Python file for
relative file paths (for example `open("output/result.json")`,
`Path("data/...")`, `pd.read_csv("expected.csv")`, or `os.getcwd()`) and for
imports of modules that are not under `/tests` or installed in the image. If you
find any, do not apply the preamble: you may not edit verifier logic, and the
preamble would make the reference score 0. Report each file and line as an
author blocker saying the verifier must use absolute paths built from
`OUTPUT_DIR`, `TESTS_DIR`, or `Path(__file__).parent`.

The preamble hides `PYTHONPATH`, `PYTHONUSERBASE`, and every user site, so a
verifier that worked only because of them now fails. Before you apply it, find
where the image installs pytest and each verifier import. Move any install that
uses `--user`, `--target`, a `PYTHONPATH`-only directory, or only a virtualenv
(even one put on `PATH` with `ENV`; Harbor may run `test.sh` with a minimal
`PATH`) into the final image's system site-packages
(`python3 -m pip install --no-cache-dir --no-index --find-links=... ` as root).
This is a Dockerfile edit, so it is in scope. Then confirm
`env -i PATH=/usr/bin:/bin HOME=/root python3 -I -c 'import pytest, <verifier modules>'`
succeeds in the built image as root, or report the check as pending for the Docker stage. If the verifier
imports a helper from `/workspace` or another agent-writable path, report it as
a blocker for the author; do not move the helper yourself.

**No runtime installs.** Pre-validation scans the archive for install commands
and rejects the task before it runs if `test.sh` or `solve.sh` contain
`pip install`, `apt-get install`, `curl ... | sh`, or similar. Every dependency
must be baked into the image at build time.

**Never stage anything under `/tmp` at build time.** The sandbox overlays
`/tmp` with a clean, empty tmpfs at startup, erasing whatever the image put
there. Put wheelhouses, caches, and vendored dependencies under `/opt/` or
`/app/` instead. This is one of the most common causes of "tests failed after
applying golden solution".

**Portable archive extraction.** Modal does not support local `ADD` sources,
including tar archives, although Docker accepts them. Use `COPY` to place an
archive under `/opt/`, then use `RUN mkdir -p ... && tar -xzf ... -C ... && rm ...`
to extract it and remove the archive. Do not replace vendored bytes or fetch
packages from the network. The runtime Dockerfile must not use `ADD`.

**Image.** Build and inspect single-platform `linux/amd64` images. Manifest
lists and multi-architecture indexes fail the pull with `MANIFEST_UNKNOWN`; the
submitted image must be pinned by SHA256 digest, not a tag such as `:latest`.
Keep the final image no larger than 2 GB (`2,000,000,000` bytes). Custom
`ENTRYPOINT`/`CMD` directives are ignored by the validation pipeline.

**Nexus-only ignored `task.toml` parameters.** Do not spend repairs on, or claim
correctness from, values the sandbox discards: `verifier.timeout_sec` (a fixed
1-hour system timeout applies), `environment.cpus`, `environment.gpu*`,
`environment.tpu*`, `environment.healthcheck*`, `environment.mcp_servers*`, and
`verifier.environment_mode`. `verifier.env` and `environment.env` are honored,
but a template without a default such as `${VAR_NAME}` is rejected; use
`${VAR_NAME:-default}`.

**Archive hygiene.** macOS resource-fork files (`._*`) in the archive cause a
`UnicodeDecodeError` during ingestion. Keep them, `.DS_Store`, caches, and
credentials out of the task.

Do not modify Harbor, the runner, or an agent bootstrap to work around these
constraints. An agent-installation limitation is outside this Oracle-only skill
and must be reported separately.

## Docker access and offline dependency bundles

This skill cannot grant itself access to a host Docker daemon. When it is run
through `scripts/run-task-fixer.sh` with Codex, the wrapper's default
`--docker-access auto` mode uses Codex's `danger-full-access` sandbox so the
skill can reach an already configured local Docker socket or context. An
author can make that explicit with:

```bash
./scripts/run-task-fixer.sh task --docker-access on
```

Use `--docker-access off` for a static-only run. Full access is a broad local
permission and is intended only for a trusted task checkout. It does not fix
the daemon, change socket permissions, or authorize an unapproved remote
context. When Docker access is enabled but still denied, inspect the
configured contexts and report the exact host error while completing all
static repairs.

When the mode is `off`, do not invoke Docker commands. Treat the run as the
static half of the fixer. If all static checks and allowed repairs pass but the
image checks cannot run because this external Docker capability is absent,
return `INCONCLUSIVE`, not `FAIL`. The pipeline's following automated Docker
validation stage builds the image in Cloud Build before task review continues.
Return `FAIL` for a task-side defect or a verified image defect.

Do not put binary packages in this Markdown skill file. The mirrored helper
`scripts/vendor_offline_dependencies.py` is the reusable vendoring mechanism.
Run it on the approved authoring machine or package mirror, not inside a task
container, so the image carries every library and no build or run step depends
on a package index. First derive the
actual imports and versions from the existing task and keep runtime and
verifier wheelhouses separate when their dependencies differ. For the common
Python 3.12 dependencies in this scaffold, examples are:

```bash
python3 .agents/skills/task-fixer/scripts/vendor_offline_dependencies.py \
  --task task --out task/environment/wheels \
  numpy==1.26.4 pandas==2.2.2

python3 .agents/skills/task-fixer/scripts/vendor_offline_dependencies.py \
  --task task --out task/tests/wheels \
  pytest==8.4.1
```

The helper downloads transitive binary wheels for Linux/amd64, writes a
pinned `requirements.txt`, and records hashes in
`wheelhouse-manifest.json`. Verify the bundle without contacting an index:

```bash
python3 .agents/skills/task-fixer/scripts/vendor_offline_dependencies.py \
  --task task --out task/environment/wheels --verify
```

Use an approved local index or pip configuration for the authoring-time
download. In each Dockerfile, copy the appropriate wheelhouse and install it
with `python -m pip install --no-cache-dir --no-index --find-links=/opt/wheels -r /opt/wheels/requirements.txt`; never put the install in `tests/test.sh` or
runtime execution. Prefer a builder stage when the wheelhouse is large so it
does not remain in the final image, then rebuild and measure the image.
Always include the wheelhouse in the task submission and rerun the helper's
`--verify` mode plus the strict scaffold checks after changing it.

If an approved wheel directory already exists on the authoring host, use it
without an index:

```bash
python3 .agents/skills/task-fixer/scripts/vendor_offline_dependencies.py \
  --task task --out task/environment/wheels \
  --find-links /approved/linux-amd64-wheels --no-index \
  numpy==1.26.4 pandas==2.2.2
```

## Required inputs and allowed changes

For the scaffold's submission layout, the target is the `task/` directory inside
the enclosing task folder supplied by the wrapper. It is a fixed outer wrapper,
not the task's logical name. Confirm the task root before editing and work only
inside it. A normal task contains:

- `task.toml`;
- `instruction.md`;
- `environment/Dockerfile`;
- the solution entrypoint and implementation named by the task (commonly
  `solution/solve.sh` and `solution/solve.py`);
- a substantive `solution/process.md` as required by `instruction_minimality`.
  Report a missing workflow to the author. Never write it for them;
- `tests/test.sh`, the verifier files it references, and any required test data;

The exact solution language and optional data files may vary. Repair missing
build-support files when their contents can be derived from the existing task:

- Do not create `task/README.md` solely to satisfy a layout check. If an
  existing task-local README is present, keep any reviewer notes factual and
  derived from the task metadata, data provenance, dependencies, and observed
  workflow. Do not put reviewer notes in `instruction.md`, and do not fill the
  README with generic TODOs or invented scientific claims.
- Do not create `tests/Dockerfile` for submission compliance. The submission
  sandbox runs the verifier in the runtime image. If an existing
  `tests/Dockerfile` is intentionally maintained for local two-image testing,
  keep it consistent with the actual test imports, referenced files, canonical
  variables, and approved local wheelhouse; it is optional and never the only
  place a verifier dependency may be installed.
- Create required `environment/data/` or `tests/data/` directories. Use a
  `.gitkeep` only for an intentionally empty directory; copy actual referenced
  fixtures when the verifier needs them. Never fabricate reference data.
- Set the executable bit on existing `solution/solve.sh`, `tests/test.sh`, and
  other existing task entrypoint shell scripts when required. Do not rewrite
  their contents.

If a required scientific input, solution/verifier implementation, or dependency
cannot be derived or supplied from approved local resources, return `FAIL` with
the exact missing path and remedy instead of inventing it.

Keep the filesystem path and the Harbor identity separate:

- Keep the inner directory named `task/`; the submission package depends on
  that exact path within the enclosing task folder. The report's `Target` field
  is the fixed alias `task` for this skill.
- Read and, when an in-scope metadata repair is needed, edit the logical name
  in `[task].name` in `<enclosing>/task/task.toml`. The namespace rule applies to that
  value, not to the directory basename.
- If an author supplied a task-specific enclosing directory name, do not rename
  it as a metadata fix. The wrapper writes the handoff to the enclosing
  folder's `skill-reports/` directory.

During the audit, record both the target path and `[task].name`. Normalize the
latter only when required by the deployment policy; never change the former to
satisfy a rubric phrase such as "meaningful task name."

## Workflow

1. **Audit the task read-only.**

   Read `task.toml`, `instruction.md`, the solution entrypoint and imports, the
   verifier entrypoint and imports, and every Dockerfile. Inventory:

   - the `[task].name` value and whether it carries an `org/` namespace;
   - the Harbor environment mode, runtime user, timeouts, resource settings, and
     declared artifacts;
   - input files and CLIs/packages needed by the solution and verifier;
   - output paths and environment variables used by the existing code;
   - executable lookup behavior under Harbor/Modal: whether the existing
     entrypoints invoke bare `python`, `python3`, `pytest`, or other CLIs, and
     whether dependencies are available only through a virtualenv or a
     Dockerfile `PATH` setting;
   - Docker build contexts, `COPY` sources, entrypoints, and required users;
   - network calls, host-specific paths, and files referenced but not present.

   This is a consistency audit only. Do not rewrite scientific logic or resolve
   a contract mismatch by changing the prompt or tests.

2. **Normalize task metadata.**

   Edit `task.toml` only as needed to make it valid and Oracle-compatible:

   - give `[task].name` a namespace when it lacks one, for example
     `name = "independent/lpxh-screen-triage"` instead of
     `name = "lpxh-screen-triage"`. Exactly one slash, lowercase, no spaces, and
     the original name preserved as the second segment. This is a task identity
     requirement, not a diagnosis for every discovery failure;
   - follow `task_toml_schema` in the repository's `task_implementation.toml`.
     For Doozer, set `[metadata].category` to `physical-sciences/materials-science`.
     Keep specific, relevant tags. The legacy classification terms in
     `category_and_tags` describe the scientific area. Never add metadata
     keys named `domain`, `field` or `subfield`. Preserve any provenance
     when moving information out of unsupported fields.
   - set `[environment].network_mode = "no-network"`, the default for the Oracle
     and agent trials. Check that every required scientific input is vendored;
     report any runtime HTTP call to the author for a scientific repair;
   - do not rely on `environment_mode`: the submission sandbox ignores it and
     runs one container, so the verifier's dependencies belong in the runtime
     image. An optional `tests/Dockerfile` may support local two-image runs, but
     it is never built at submission time and must not be the only place a
     verifier dependency is installed;
   - declare the files the existing solution produces and the verifier consumes
     in Harbor's supported artifact form, normally
     `artifacts = ["/workspace/output/<file>"]`;
   - keep any `env` value self-contained: `${VAR:-default}` is resolved at
     compile time, while a bare `${VAR}` is rejected;
   - remove host-specific paths such as `/Users/...` and `/Volumes/...` from
     metadata; use task/container paths instead;
   - set `[agent].timeout_sec = 3600`, `[agent].user = "agent"`, and
     `[verifier].user = "root"` explicitly. Merge these values into the existing
     sections and preserve their other settings;
   - compare CPU, GPU, memory and worker requirements against the declared
     resources under `resource_configuration`. Report mismatches to the author.
     Never invent resource settings or change the required agent timeout
     to compensate for a task that cannot run within the budget;
   - never author the scientific metadata. `difficulty_explanation`,
     `solution_explanation`, `verification_explanation`, the task description,
     and the expert time estimate are the author's own words. Report a missing
     or weak one as a blocker instead of writing it;
   - retain intentional task values and report any value that cannot be inferred
     from the current task rather than inventing a scientific requirement.

   Do not change output names, schemas, tolerances, or required parameters just
   to make the metadata agree with a broken solution or verifier. Report that
   mismatch for the author to resolve.

3. **Correct the Docker environment.**

   Edit only Docker/build configuration and its support files. Make the runtime
   image capable of running the existing solution and Oracle without modifying
   the solution or verifier:

   - use paths relative to each Dockerfile's build context; for example,
     `environment/Dockerfile` should use `COPY data/ ...`, not
     `COPY environment/data/ ...`;
   - define and use canonical variables such as `WORKSPACE_DIR=/workspace`,
     `DATA_DIR=/workspace/data`, `OUTPUT_DIR=/workspace/output`,
     `SOLUTION_DIR=/solution`, `TESTS_DIR=/tests`, and
     `LOG_DIR=/logs/verifier` where the existing task contract needs them;
   - create the `agent` account with a writable home at `/opt/agent` in the final
     image and set `ENV HOME=/opt/agent`. Use `useradd --create-home --home-dir
     /opt/agent --shell /bin/bash agent`, or update the account if it already
     exists. Do not write a literal `/home/...` path in task files: the static
     host-path scan rejects it. Give
     `agent` read access to task inputs and write access to the required
     workspace and output directories, using exactly the "Locked-down
     directories" layout: `/`, `/logs`, `/logs/verifier`, `/logs/artifacts`,
     and `/tests` are `root:root` `0755`, `/workspace/data` is root-owned and
     read-only, `/workspace` itself is `root:agent` `1775`; only `/logs/agent`,
     `/workspace/output`, and `/solution` are owned by `agent`. Never `chown` all of `/logs` to `agent`
     and never `chmod 777` a directory;
   - install dependencies and prepare permissions as root, then end the final
     runtime stage of `environment/Dockerfile` with `USER agent`. Keep
     `[agent].user = "agent"` and `[verifier].user = "root"` in `task.toml`;
   - make every `FROM` line explicit: `FROM --platform=linux/amd64 ...`;
   - make bare `python3` resolve under `PATH=/usr/bin:/bin`. The official
     `python:*` images install it only under `/usr/local/bin`; on those bases
     add `RUN ln -sf /usr/local/bin/python3 /usr/bin/python3` to the final stage;
   - install the verifier's dependencies in the runtime image too. The
     submission sandbox runs the agent and the verifier in one container, so a
     package that exists only in the optional local verifier image passes locally and then
     fails on submission with `No module named pytest`;
   - never leave wheelhouses, caches, or vendored dependencies under `/tmp`.
     The sandbox replaces `/tmp` with an empty tmpfs at startup, so anything
     staged there at build time is gone before the task runs. Use `/opt/` or
     `/app/`;
   - do not depend on `ENTRYPOINT` or `CMD`; the validation pipeline controls
     container execution and ignores them;
   - classify every package install as Oracle/runtime, verifier, or
     agent-bootstrap-only. Remove bootstrap-only `apt-get` blocks when they are
     not needed by the Oracle; do not retain online `curl`, apt, or package
     setup merely for future agent installation;
   - repair required dependencies without network access when possible: first
     use the bundled `scripts/vendor_offline_dependencies.py` to populate a
     task-local wheelhouse from the approved authoring-time package source, then
     use `pip install --no-cache-dir --no-index --find-links=...`; otherwise use an approved
     local base image or approved local `.deb` bundle installed with `dpkg`
     for system libraries. Pin Python dependencies to exact versions and
     vendor their wheels under `environment/` per `deterministic_reproducible`.
     Copy only the needed bundle into the build context and remove caches
     afterward. Do not add `pip install`, `apt-get`, or other downloads to
     `tests/test.sh` or runtime execution. If the helper cannot obtain a wheel
     for a required package, report the package, target Python/platform, and
     exact approved-source remedy;
   - do not rely solely on Dockerfile `ENV PATH=...` or `VIRTUAL_ENV` for
     dependencies. Harbor/Modal can invoke a script with a minimal `env` map;
     in that case a bare `python3` or `pytest` may resolve to the base system
     interpreter instead of a copied virtualenv. When the existing solution or
     verifier entrypoint uses bare commands (and cannot be edited under this
     skill), install its required packages into the final image's default
     system interpreter from the vendored wheelhouse, for example with a
     final-stage `python -m pip install --no-cache-dir --no-index
     --find-links=/opt/wheels -r /opt/wheels/requirements.txt`, then remove
     the wheelhouse. A virtualenv may remain as an optimization, but it must
     not be the only place the packages exist unless the existing entrypoint
     explicitly selects it;
   - if no approved base or local package bundle can satisfy a required import
     or CLI, leave the task policy unchanged and report the dependency blocker;
   - copy every existing runtime input under `environment/data/` into the image,
     and explicitly copy verifier files and verifier data in separate mode;
   - use `bash /solution/solve.sh` when an executable bit cannot be relied on,
     but do not edit the script itself;
   - avoid absolute host paths, build-time downloads, run-time package
     installs, and hidden answer files. A run-time HTTP call to a scientific
     database or tool is part of the task contract, not a defect.

   If a path in the existing solution, instruction, or verifier is incompatible
   with the canonical container layout and cannot be corrected in metadata or a
   Dockerfile, report it as a blocker. Do not edit the file that contains it.

4. **Vendor only required local inputs.**

   Copy inputs or approved offline packages into task-local data directories when
   they are referenced by the existing task and their source is available. Keep
   runtime inputs in `environment/data/` and verifier-only data in `tests/data/`.
   Do not add reference answers, hidden solution files, caches, credentials, or
   unrelated repository content. If a referenced input is unavailable, report
   its exact expected path instead of fabricating it.

5. **Repair strict scaffold prerequisites.**

   Locate the enclosing task folder and run the repository's static validator
   against that folder when available, for example
   `python3 <repo>/scripts/validate_scaffold.py --root <enclosing-folder>
   --strict`. Fix every in-scope error before treating the task as blocked:

   - do not create `task/README.md` solely to satisfy scaffold compliance; it is
     optional reviewer context;
   - create or repair `tests/data/` from existing verifier files and referenced
     fixtures; repair an existing `tests/Dockerfile` only when an explicit local
     two-image test requires it;
   - set executable bits on existing solution/verifier shell entrypoints;
   - add `FROM --platform=linux/amd64` to every Dockerfile stage and correct
     context-relative `COPY` paths;
   - remove networked dependency setup when it is replaceable by an approved
     local base or dependency bundle.

   Run the strict validator again after these repairs. A missing implementation,
   missing scientific input, unavailable approved dependency, or error that
   would require changing instruction/solution/test contents remains a blocker.
   Do not create empty files merely to silence a validator.

6. **Check Oracle prerequisites without running the task.**

   Validate the TOML, the `org/name` form of `[task].name`, required file set,
   Dockerfile context paths, `COPY` targets,
   environment-variable wiring, entrypoints, user permissions, artifact paths,
   and offline/network settings. When Docker and approved cached dependencies are
   available, build the affected images with:

   ```bash
   docker build --network none --platform linux/amd64 -t <temporary-runtime-tag> environment
   ```

   If an optional local two-image configuration is explicitly being tested and
   `tests/Dockerfile` exists, build it with `--network none` and inspect it as a separate,
   non-submission check.

   If the invocation's Docker access mode is `off`, skip all Docker commands and
   record the image checks as externally unverified. Otherwise, before declaring
   the image checks impossible, inspect `docker context show`,
   `docker context ls`, `docker info`, and `DOCKER_HOST`. If another already
   configured client-approved context is reachable, use it explicitly with
   `docker --context <name> ...`. Do not chmod a Docker socket, expose the
   socket to the task, use an unapproved remote daemon, or weaken the task
   policy. If no approved daemon is reachable, continue all static repairs and
   report the exact access error; mark the architecture and image-size checks
   `UNVERIFIED` rather than claiming the task or Dockerfile is at fault. A
   static-only run with otherwise passing checks must use `INCONCLUSIVE` for
   this external gap so an automated Docker-capable stage can take over.

   Do not build a separate verifier image for the default shared-container path.
   If an optional local two-image configuration is explicitly being tested and
   `tests/Dockerfile` exists, inspect that image with
   `docker image inspect --format '{{.Size}}'` and fail the size gate if it
   exceeds `2000000000` bytes. A file-presence check inside a temporary
   container is allowed; do not execute `solution/solve.py`, the solution
   entrypoint, `tests/test.sh`, pytest, the Oracle, Harbor, or any agent
   trajectory from this skill.

   Also run a dependency-only smoke check in each affected image with
   `--network none` and a scrubbed environment, so the check does not inherit
   the image's `PATH` by accident. For example:

   ```bash
   docker run --rm --network none --entrypoint /usr/bin/env <image> \
     -i PATH=/usr/bin:/bin DEBIAN_FRONTEND=noninteractive /bin/sh -c \
     'command -v python3 && python3 -c "import <runtime-packages>"'
   ```

   If an optional local verifier image is being tested, also check `command -v pytest` (or every
   other CLI named by `tests/test.sh`) and import its required modules. The
   check must succeed using the interpreter selected by bare commands under
   the scrubbed environment; do not treat a normal-`PATH` virtualenv check as
   sufficient. If no separate image is used, perform these dependency checks
   in the runtime image. If a prior Oracle attempt exists, read its `agent/oracle.txt`,
   verifier stdout, exit code, and trial log before interpreting artifact
   errors. A best-effort download failure such as `path does not exist` is
   usually downstream of the producer or verifier failing; repair that primary
   failure rather than adding placeholder outputs or changing artifact names.

   Use `--network none` for any permitted container check. The task runs with
   `network_mode = "no-network"`; import and file-presence checks prove the
   libraries and assets are vendored. Remove temporary containers and images in a trap/cleanup path,
   including after interruption. If Docker or a vendored library is unavailable,
   report the check as unverified rather than installing it or claiming success.

7. **Audit the fail → pass transition statically.**

   Submission validation requires `tests/test.sh` to fail on the unmodified
   environment and to pass after `solution/solve.sh` runs. Running either script
   is out of scope for this skill, so check the conditions that make the
   transition possible by reading them:

   - the verifier must fail when the outputs do not exist yet. Flag a verifier
     that skips on missing files, catches its own assertion errors, writes a
     default passing reward, or asserts nothing substantive — that is a vacuous
     pass and fails validation as trivially solvable;
   - `test.sh` must write the reward on both branches to the active runtime's
     collection path (`/logs/verifier/reward.txt` for Harbor/Modal) before exiting;
   - `test.sh` must be safe to run more than once: any file, database, or
     service state it creates has to be reset or handled on re-entry;
   - neither `test.sh` nor `solve.sh` may contain an install command;
   - `solve.sh` must tolerate `/app` as its working directory and must be
     executable, as must `test.sh`;
   - `test.sh` must pin `PATH`, freeze agent processes (failing closed), `rm -rf` stale `reward.txt`/`reward.json`/`pytest.log`, `cd /tests`, clear
     `PYTHONPATH`, set `HOME=/root` and `PYTHONNOUSERSITE=1`, and run
     `python3 -I -m pytest`, and refuse to grade a symlinked output. Apply the
     preamble if it is missing and the verifier uses only absolute paths (see
     "Isolate the verifier entrypoint"), and make sure pytest and every verifier import
     are in the system site-packages, so `python3 -I` can import them;
   - the final image must match the "Locked-down directories" table. Fix the
     Dockerfile when it does not.

   Report any of these as a blocker rather than editing the verifier or the
   solution. The executable proof belongs to the project smoke test, which runs
   the solution and the verifier in one container.

## Failure handling

Return `FAIL` only after attempting the in-scope repairs. Fail when a required
implementation or scientific input is missing, metadata remains invalid — for
example a `[task].name` that still has no `org/` namespace — a
Docker build context or path remains broken, a required library cannot be
vendored, a run-time install remains, an image is not `linux/amd64`,
an image exceeds 2 GB, or a mismatch can only be fixed by editing instruction,
solution, or verifier content. Include the exact file and a concise remedy for
the author. A denied Docker socket is an external validation blocker: continue
static repairs and mark image architecture/size evidence `UNVERIFIED`. Return
`INCONCLUSIVE` when the static checks pass but an external Docker capability
prevented the image checks; this is a handoff to the automated Docker
validation stage, not a task defect.

Return `PASS` only when all in-scope repairs are complete and the Oracle
prerequisites were verified. A PASS means “ready to attempt the Oracle,” not
“the Oracle passed.”

## Output

Return only a concise final Markdown handoff beginning with `**Status:** PASS`
when the Oracle prerequisites are ready, `**Status:** INCONCLUSIVE` when only
the external Docker validation is pending, or `**Status:** FAIL` when the task
is blocked by a task-side defect. Do not include planning,
tool transcripts, duplicated status sections, or token-usage text. Summarize
files changed, checks run, and remaining blockers. When run through
`scripts/run-task-fixer.sh`, the wrapper saves only this final handoff in
`<enclosing>/skill-reports/task-fixer.md` with `Target | task`.

## Guardrails

- Never edit `instruction.md`, any file under `solution/`, or any verifier/test
  implementation. This includes `solve.py`, `solve.sh`, `tests/test.sh`, test
  Python files, thresholds, fixtures, and expected outputs. The single exception
  is the isolation and reward-reset preamble of `tests/test.sh`.
- Never leave `/logs`, `/logs/verifier`, `/tests`, or `/` writable by `agent`,
  and never leave a `777` directory in the image.
- File mode changes on existing required shell entrypoints are allowed; never
  change their contents. Editing an existing reviewer `README.md`, Dockerfiles,
  data directories, `.gitkeep`, and approved vendored dependency files is allowed
  only when the contents are derived from the task and genuinely required. Do
  not add a README solely to satisfy scaffold compliance.
- Never alter the scientific problem, output schema, tolerances, or verifier
  assertions to manufacture Oracle success.
- Never create placeholder solution/test implementations or fake scientific
  data merely to satisfy a required-file check.
- Keep all edits inside the one target task and limited to metadata, reviewer
  notes, Docker/build configuration, file modes, and required local input or
  dependency data.
- Do not introduce a network dependency, secrets, hidden answer data,
  task-local agent skills, caches, or unrelated files. Report existing runtime
  HTTP access as an authoring blocker unless all needed records are vendored.
- Do not leave online apt, pip, curl, or package bootstrap commands when an
  approved offline base or local bundle can replace them. `network_mode` is
  `"no-network"` by policy; vendor missing libraries and data.
- Never stage build artifacts under `/tmp`, and never leave a verifier
  dependency installed only in the optional local `tests/Dockerfile`.
- Never write the author's scientific metadata: the task description, the three
  explanation fields, and the expert time estimate stay in the author's voice.
- Clean up every temporary container and image created during validation.
- Cite every changed path and every unverified check in the final handoff.
