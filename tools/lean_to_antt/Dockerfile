# Lean-to-AnTT translator trial. linux/amd64 only: the translator and AnTT
# release builds are validated there, and the compute backends are amd64.
# Build (context is this folder):
#   docker build --platform linux/amd64 -t lean-to-antt:4.35.0 tools/lean_to_antt
# Run: see README.md. AnTT and the Lean project are mounted, not copied in,
# because the AnTT tree in build/rattle-src is not redistributed by this repo.
FROM --platform=linux/amd64 debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      bash ca-certificates curl git python3 build-essential time procps \
    && rm -rf /var/lib/apt/lists/*
ENV ELAN_HOME=/opt/elan PATH=/opt/elan/bin:/root/.cargo/bin:$PATH
RUN curl -sSfL -o /tmp/elan-init.sh https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
    && sh /tmp/elan-init.sh -y --no-modify-path --default-toolchain "leanprover/lean4:v4.35.0" \
    && rm /tmp/elan-init.sh && chmod -R a+rwX /opt/elan && lean --version
RUN curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none \
    && rustup --version
COPY lean_to_antt.sh /usr/local/bin/lean_to_antt.sh
ENV ANTT_SRC=/src/antt LEAN_DIR=/src/lean JOBS=1 TASK_MEMORY=6GiB
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lean_to_antt.sh"]
CMD ["/theorems.txt", "/work"]
