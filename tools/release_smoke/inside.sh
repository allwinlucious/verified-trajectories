#!/usr/bin/env bash
# Runs inside the clean container of tools/release_smoke.sh: installs as docs/install.md says.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd /tmp

(cd /release && sha256sum -c SHA256SUMS)
tar -xzf /release/motion-*-linux-x86_64.tar.gz -C /opt
prefix=$(echo /opt/motion-*-linux-x86_64)
version=$(sed -n 's/^#define MOTION_VERSION "\(.*\)"$/\1/p' "$prefix/include/motion.h")
test "$prefix" = "/opt/motion-$version-linux-x86_64"
test -s "$prefix/LICENSE" && test -s "$prefix/licenses/rattle/LICENSE"

# The header is C as well as C++.
printf '#include <motion.h>\n' | gcc -std=c11 -Wall -Werror -pedantic -fsyntax-only -I"$prefix/include" -x c -
g++ -std=c++17 -Wall -Werror -I"$prefix/include" /examples/move.cpp \
    -L"$prefix/lib" -lmotion -Wl,-rpath,"$prefix/lib" -o cpp
rustc --edition 2021 -D warnings /examples/move.rs -L "$prefix/lib" -C link-arg=-Wl,-rpath,"$prefix/lib" -o rust

python3 -m venv venv
venv/bin/pip install --quiet --no-index /release/*.whl
# The package is the installed one, with its own library.
venv/bin/python -c "import motion; assert motion.__version__ == '$version'; assert motion.__file__.startswith('/tmp/venv/')"

python=$(venv/bin/python /examples/move.py)
cpp=$(./cpp)
rust=$(./rust)
venv/bin/python /examples/check_output.py "$python" "$cpp" "$rust"
