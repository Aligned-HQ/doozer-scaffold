#!/usr/bin/env bash
# Verifier entrypoint. Runs as root ([verifier].user) in the container the agent
# just used, so nothing the agent controls may reach this interpreter: not its
# PYTHONPATH, its HOME or user site (/opt/agent/.local .pth hooks), a module in
# /workspace that shadows pytest, or a reward file it wrote ahead of grading.
set -uo pipefail
# Pin PATH first: an inherited PATH could put an agent-owned python3, find or
# tee (for example under /opt/agent/.local/bin or an agent-owned venv) ahead
# of the root-owned system tools.
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

TESTS_DIR=/tests
LOG_DIR="${LOG_DIR:-/logs/verifier}"
CTRF_PATH="${LOG_DIR}/ctrf.json"
PYTEST_LOG="${LOG_DIR}/pytest.log"
REWARD_PATH="${LOG_DIR}/reward.txt"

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
# rm -rf: a reward "file" planted as a directory survives rm -f, and tee
# would follow a symlinked log.
rm -rf "${LOG_DIR}/reward.txt" "${LOG_DIR}/reward.json" "${PYTEST_LOG}" "${CTRF_PATH}"

if ! cd "${TESTS_DIR}"; then
    echo "0" > "${REWARD_PATH}"
    exit 1
fi
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTEST_ADDOPTS PYTEST_PLUGINS
export HOME=/root
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1

# The agent owns the output directory. A symbolic link there (or the directory
# itself replaced by one) could point at a private fixture that appears only
# at grading time, so graded outputs must be regular files.
OUTPUT_DIR="${OUTPUT_DIR:-/workspace/output}"
if [ -L "${OUTPUT_DIR}" ] || [ -n "$(find -P "${OUTPUT_DIR}" -type l -print -quit 2>/dev/null)" ]; then
    echo "agent output contains a symbolic link; refusing to grade" >&2
    echo "0" > "${REWARD_PATH}"
    exit 1
fi

# -I: ignore PYTHON* variables and the user site, and keep the working
# directory off sys.path.
if python3 -I -m pytest --help 2>/dev/null | grep -q -- "--ctrf"; then
    python3 -I -m pytest -p no:cacheprovider --ctrf "${CTRF_PATH}" \
        "${TESTS_DIR}/test_outputs.py" -rA 2>&1 | tee "${PYTEST_LOG}"
else
    python3 -I -m pytest -p no:cacheprovider \
        "${TESTS_DIR}/test_outputs.py" -rA 2>&1 | tee "${PYTEST_LOG}"
fi
status=${PIPESTATUS[0]}

if [ "${status}" -eq 0 ]; then
    echo "1" > "${REWARD_PATH}"
else
    echo "0" > "${REWARD_PATH}"
fi

exit "${status}"
