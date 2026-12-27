# Rattle on a laptop: an x86-64 Linux image (runs under emulation on Apple silicon) with Bazel and a C toolchain.
# The Rattle sources (build/rattle-src) and compiler (build/rattle-bin/rattle) are mounted, not baked in.
FROM --platform=linux/amd64 ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ binutils git curl ca-certificates python3 \
      && rm -rf /var/lib/apt/lists/*
# The version in rattle/.bazelversion, with the sum that .github/actions/rattle-setup/action.yml has too.
RUN curl -sSfL --retry 3 -o /usr/local/bin/bazel https://releases.bazel.build/9.3.1/release/bazel-9.3.1-linux-x86_64 \
      && echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  /usr/local/bin/bazel" | sha256sum -c - \
      && chmod +x /usr/local/bin/bazel
WORKDIR /work
