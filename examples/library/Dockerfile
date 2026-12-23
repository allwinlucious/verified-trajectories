# The compilers for examples/library/run.sh. x86-64 Linux, as the library is.
FROM --platform=linux/amd64 ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends g++ rustc python3 \
    && rm -rf /var/lib/apt/lists/*
