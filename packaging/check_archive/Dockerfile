# A new user's machine for packaging/check_archive.sh: Docker, git and curl, an ordinary user, and nothing of this project.
ARG BASE=debian:13-slim
FROM ${BASE}
RUN if command -v dnf >/dev/null; then dnf install -y -q moby-engine docker-compose git curl tar gzip && dnf clean all; \
    else apt-get update && apt-get install -y --no-install-recommends docker.io docker-cli docker-compose docker-buildx git curl ca-certificates iptables \
        && rm -rf /var/lib/apt/lists/*; fi
RUN useradd -m -G docker user
CMD ["dockerd"]
