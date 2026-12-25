#!/usr/bin/env bash
# Runs inside the clean container of tools/release_smoke.sh: installs as docs/install.md says.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd /tmp

fail() { echo "smoke test: $*" >&2; exit 1; }

version=$(cat /VERSION)
tarball=motion-$version-linux-x86_64.tar.gz
wheel=verified_trajectories_motion-$version-py3-none-manylinux_2_34_x86_64.whl
# The two files and their sums, each listed, and nothing else.
[ "$(LC_ALL=C ls -A /release)" = "$(printf '%s\n' SHA256SUMS "$tarball" "$wheel")" ] ||
    fail "expected SHA256SUMS, $tarball and $wheel, found: $(ls -A /release)"
[ "$(awk '{print $2}' /release/SHA256SUMS)" = "$(printf '%s\n' "$tarball" "$wheel")" ] ||
    fail "SHA256SUMS does not list both files"
(cd /release && sha256sum -c SHA256SUMS)

tar -xzf "/release/$tarball" -C /opt
prefix=/opt/motion-$version-linux-x86_64
grep -qxF "#define MOTION_VERSION \"$version\"" "$prefix/include/motion.h" || fail "motion.h is not version $version"

# The header is C as well as C++.
printf '#include <motion_joints_controller.h>\n' |
    gcc -std=c11 -Wall -Werror -pedantic -fsyntax-only -I"$prefix/include" -x c -

python3 -m venv venv
venv/bin/pip install --quiet --no-index "/release/$wheel"
venv/bin/python /smoke/check.py "$prefix" "$version"

for name in move loop joints; do
    g++ -std=c++17 -Wall -Werror -I"$prefix/include" "/examples/$name.cpp" \
        -L"$prefix/lib" -lmotion -Wl,-rpath,"$prefix/lib" -o cpp
    rustc --edition 2021 -D warnings "/examples/$name.rs" -L "$prefix/lib" \
        -C link-arg=-Wl,-rpath,"$prefix/lib" -o rust
    python=$(venv/bin/python "/examples/$name.py")
    cpp=$(./cpp)
    rust=$(./rust)
    venv/bin/python /examples/check_output.py "$name" "$python" "$cpp" "$rust"
done
