# Rattle on a laptop: an x86-64 Linux image (runs under emulation on Apple silicon) with Bazel and a C toolchain.
# The Rattle sources (build/rattle-src) and compiler (build/rattle-bin/rattle) are mounted, not baked in.
FROM --platform=linux/amd64 ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ binutils git curl ca-certificates python3 \
      && rm -rf /var/lib/apt/lists/*
RUN curl -sSfL -o /usr/local/bin/bazel https://github.com/bazelbuild/bazelisk/releases/download/v1.25.0/bazelisk-linux-amd64 \
      && chmod +x /usr/local/bin/bazel
WORKDIR /work
