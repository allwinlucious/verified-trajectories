# The compilers for examples/library/run.sh and tests/interfaces/motion_hpp.sh. x86-64 Linux, as the library is.
FROM --platform=linux/amd64 ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends g++ rustc python3 \
        clang libeigen3-dev \
    && rm -rf /var/lib/apt/lists/*
