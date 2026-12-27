# Lean 4 for checking the proofs in this folder, `leanchecker` included. linux/arm64 and linux/amd64.
# The base image and the toolchain are fixed by their SHA-256, the Debian packages by the SHA-256 of the
# archive's three release files, which hold the hashes of all else. `bubblewrap` is the sandbox of `lake comparator`.
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c
RUN set -eu; date=20261221T120000Z; archive=http://snapshot.debian.org/archive; \
    lists=/var/lib/apt/lists/snapshot.debian.org_archive; \
    rm /etc/apt/sources.list.d/debian.sources; \
    { echo "deb $archive/debian/$date bookworm main"; echo "deb $archive/debian/$date bookworm-updates main"; \
      echo "deb $archive/debian-security/$date bookworm-security main"; } > /etc/apt/sources.list; \
    apt="apt-get -o Acquire::Check-Valid-Until=false -o Acquire::Retries=5"; \
    $apt update; \
    { echo "77737fa4b34f2693e982cc9ee35736816c35a7778fc2d326cc1bbf5b301fe1aa  ${lists}_debian_${date}_dists_bookworm_InRelease"; \
      echo "b6348e12619611a60b7e8ea988d10658aeda8dd5b0be88b68b26e5f7e2d3373c  ${lists}_debian_${date}_dists_bookworm-updates_InRelease"; \
      echo "b5e68d5597542ac2044d597865d04fd0b713390346354afaeea252c2d916bf92  ${lists}_debian-security_${date}_dists_bookworm-security_InRelease"; \
    } | sha256sum -c; \
    $apt install -y --no-install-recommends bubblewrap ca-certificates curl git zstd; \
    rm -rf /var/lib/apt/lists/*
COPY lean-toolchain /tmp/lean-toolchain
# The version and the hashes change together; so do those in .github/actions/lean-setup/action.yml.
RUN set -eu; version=4.35.0; \
    test "$(cat /tmp/lean-toolchain)" = "leanprover/lean4:v$version"; \
    case "$(uname -m)" in \
      x86_64) name=lean-$version-linux; hash=7289597a44543246c9227b8cae501767e095ce17f6d448b95fc4a8dc97268f6d ;; \
      aarch64) name=lean-$version-linux_aarch64; hash=c8f0f8a3920e839718b1343e6781fd80a3e9b1024fbcd7078eb30f54e806b028 ;; \
      *) echo "no Lean toolchain for $(uname -m)"; exit 1 ;; \
    esac; \
    curl -sSfL --retry 3 -o /tmp/lean.tar.zst https://github.com/leanprover/lean4/releases/download/v$version/$name.tar.zst; \
    echo "$hash  /tmp/lean.tar.zst" | sha256sum -c; \
    mkdir /opt/lean; tar --zstd -xf /tmp/lean.tar.zst -C /opt/lean --strip-components=1; \
    rm /tmp/lean.tar.zst /tmp/lean-toolchain
ENV PATH=/opt/lean/bin:$PATH
RUN lean --version && lake --version && test -x /opt/lean/bin/leanchecker
# The sandbox of `lake comparator` covers the folder /run/user, and passes no environment on to git, which refuses
# packages that another user downloaded.
RUN mkdir -p /run/user && git config --system safe.directory '*'
WORKDIR /work
