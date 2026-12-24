# Lean 4 for checking the proofs in this folder, `leanchecker` included. linux/arm64 and linux/amd64.
# The base image and the toolchain are fixed by their SHA-256; apt checks its packages' signatures.
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git zstd \
    && rm -rf /var/lib/apt/lists/*
COPY lean-toolchain /tmp/lean-toolchain
# The version and the hashes change together; so do those in .github/workflows/lean.yml.
RUN set -eu; version=4.35.0; \
    test "$(cat /tmp/lean-toolchain)" = "leanprover/lean4:v$version"; \
    case "$(uname -m)" in \
      x86_64) name=lean-$version-linux; hash=7289597a44543246c9227b8cae501767e095ce17f6d448b95fc4a8dc97268f6d ;; \
      aarch64) name=lean-$version-linux_aarch64; hash=c8f0f8a3920e839718b1343e6781fd80a3e9b1024fbcd7078eb30f54e806b028 ;; \
      *) echo "no Lean toolchain for $(uname -m)"; exit 1 ;; \
    esac; \
    curl -sSfL -o /tmp/lean.tar.zst https://github.com/leanprover/lean4/releases/download/v$version/$name.tar.zst; \
    echo "$hash  /tmp/lean.tar.zst" | sha256sum -c; \
    mkdir /opt/lean; zstd -dc /tmp/lean.tar.zst | tar -xf - -C /opt/lean --strip-components=1; \
    rm /tmp/lean.tar.zst /tmp/lean-toolchain
ENV PATH=/opt/lean/bin:$PATH
RUN lean --version && leanchecker --help >/dev/null 2>&1 || test -x /opt/lean/bin/leanchecker
WORKDIR /work
