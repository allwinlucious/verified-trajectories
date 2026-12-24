# A clean machine for tools/release_smoke.sh: compilers and Python, and nothing of this project.
ARG BASE=ubuntu:24.04
FROM ${BASE}
RUN if command -v dnf >/dev/null; then dnf install -y -q gcc gcc-c++ rust python3 && dnf clean all; \
    else apt-get update && apt-get install -y --no-install-recommends gcc g++ rustc python3-venv \
        && rm -rf /var/lib/apt/lists/*; fi
