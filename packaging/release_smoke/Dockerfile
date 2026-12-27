# A clean machine for packaging/release_smoke.sh: compilers, CMake, pkg-config and Python, and nothing of this project.
ARG BASE=ubuntu:24.04
FROM ${BASE}
RUN if command -v dnf >/dev/null; then dnf install -y -q gcc gcc-c++ cmake make pkgconf-pkg-config rust python3 && dnf clean all; \
    else apt-get update && apt-get install -y --no-install-recommends gcc g++ cmake make pkg-config rustc python3-venv \
        && rm -rf /var/lib/apt/lists/*; fi
