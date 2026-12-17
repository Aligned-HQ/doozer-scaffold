# Runtime image for the agent. Do not copy solution/, tests/test_outputs.py,
# hidden truth, or expected outputs into this image.
#
# This is the ONLY image the Gemini Data Collection (Nexus) sandbox runs. It
# ignores [verifier].environment_mode and executes the agent and the verifier in
# one container, so the verifier's own dependencies have to be installed here
# too. Without them tests/test.sh dies on "No module named pytest" and the task
# is rejected before a single check runs.
FROM --platform=linux/amd64 python:3.12-slim
# Harbor checks python3 with PATH=/usr/bin:/bin.
RUN ln -sf /usr/local/bin/python3 /usr/bin/python3

ENV WORKSPACE_DIR=/workspace \
    DATA_DIR=/workspace/data \
    OUTPUT_DIR=/workspace/output \
    SOLUTION_DIR=/solution \
    TESTS_DIR=/tests \
    LOG_DIR=/logs/verifier

# Harbor sandbox providers inspect WORKDIR before Docker expands ENV values.
# Keep this literal so remote exec calls use the real container directory.
WORKDIR /workspace

# The starter solution uses only the Python standard library, so the Oracle
# image has no package-install or network bootstrap step. When a finished task
# needs third-party runtime packages, vendor its Linux/amd64 wheels under this
# build context and install them with --no-index --find-links.
#
# wheels/ carries the verifier's dependencies (pytest and the CTRF reporter).
# Keep it in step with tests/wheels/: the sandbox is air-gapped, so anything
# test.sh imports must be baked in at build time. Installing under /opt rather
# than /tmp is deliberate — the runtime overlays /tmp with an empty tmpfs and
# would erase anything left there during the build.
COPY wheels/ /opt/wheels/

RUN python -m pip install --no-cache-dir --no-index \
        --find-links=/opt/wheels \
        -r /opt/wheels/requirements.txt \
    && rm -rf /opt/wheels

COPY data/ ${DATA_DIR}/

# The agent runs as the unprivileged user below; the verifier then runs as root
# in the same container. The agent may write only /workspace (not its data/),
# /solution (the sandbox writes the solution there as this user) and
# /logs/agent. /, /logs, /logs/verifier, /logs/artifacts and /tests stay
# root:root 0755, and /workspace/data stays root-owned and read-only so the
# inputs are still the shipped ones at grading time. /workspace itself is
# root:agent 1775: the agent can add files there, but the sticky bit stops it
# moving data/ aside and replacing it. An
# agent-owned /logs lets the solver pre-write reward.json, and an agent-owned
# /tests lets it plant a conftest.py that pytest loads as root. Never chmod 777
# a directory. Keep this block after every COPY into these paths.
RUN useradd --create-home --home-dir /opt/agent --shell /bin/bash agent \
    && mkdir -p ${WORKSPACE_DIR} ${DATA_DIR} ${OUTPUT_DIR} ${SOLUTION_DIR} \
        ${TESTS_DIR} /logs/agent /logs/artifacts ${LOG_DIR} \
    && chown root:root / /logs ${LOG_DIR} /logs/artifacts ${TESTS_DIR} \
    && chmod 0755 / /logs ${LOG_DIR} /logs/artifacts ${TESTS_DIR} \
    && chown -R agent:agent ${WORKSPACE_DIR} ${SOLUTION_DIR} /logs/agent \
    && chown root:agent ${WORKSPACE_DIR} \
    && chmod 1775 ${WORKSPACE_DIR} \
    && chown -R root:root ${DATA_DIR} \
    && chmod -R u=rwX,go=rX ${DATA_DIR} \
    && chmod 0755 ${OUTPUT_DIR} ${SOLUTION_DIR} /logs/agent

ENV HOME=/opt/agent
USER agent
