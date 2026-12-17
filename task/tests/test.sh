#!/usr/bin/env bash
# Verifier entrypoint. Runs as root ([verifier].user) in the container the agent
# just used, so nothing the agent controls may reach this interpreter: not its
# PYTHONPATH, its HOME or user site (/opt/agent/.local .pth hooks), a module in
# /workspace that shadows pytest, or a reward file it wrote ahead of grading.
set -uo pipefail

TESTS_DIR=/tests
LOG_DIR="${LOG_DIR:-/logs/verifier}"
CTRF_PATH="${LOG_DIR}/ctrf.json"
PYTEST_LOG="${LOG_DIR}/pytest.log"
REWARD_PATH="${LOG_DIR}/reward.txt"

mkdir -p "${LOG_DIR}"
rm -f "${LOG_DIR}/reward.txt" "${LOG_DIR}/reward.json"

if ! cd "${TESTS_DIR}"; then
    echo "0" > "${REWARD_PATH}"
    exit 1
fi
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTEST_ADDOPTS PYTEST_PLUGINS
export HOME=/root
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1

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
