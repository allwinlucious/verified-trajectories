#!/usr/bin/env bash
# Runs inside the clean container of packaging/release_smoke.sh: installs as docs/install.md says.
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

# Each header is C from C89 on, by itself, as well as C++.
for header in motion motion_controller motion_joints_controller motion_queries; do
    for standard in c89 c11; do
        printf '#include <%s.h>\n' "$header" |
            gcc -std=$standard -Wall -Werror -pedantic -fsyntax-only -I"$prefix/include" -x c -
    done
done

python3 -m venv venv
venv/bin/pip install --quiet --no-index "/release/$wheel"
venv/bin/python /smoke/check.py "$prefix" "$version"

venv/bin/python /examples/reasons.py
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

# motion.hpp: the same line as from C, however the package is found, from any folder it is in. The archive is moved to
# show that no path is written into it.
expected=$(./cpp)
same() { [ "$1" = "$expected" ] || fail "$2 prints $1, not $expected"; }
project() { cmake -S project -B "$1" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$2" "${@:3}"; }

cp -r /smoke/project project
cp /examples/joints_hpp.cpp project
cat > project/version.c <<'END'
#include <motion_joints_controller.h>
#include <stdio.h>
int main(void) {
    motion_controller controller;
    return motion_controller_init(&controller, 0.001) != MOTION_OK || puts(MOTION_VERSION) < 0;
}
END
mkdir -p "/srv/some where"
mv "$prefix" "/srv/some where/motion"
moved="/srv/some where/motion"
project build "$moved" > log && cmake --build build >> log || { cat log; fail "the CMake project does not build"; }
same "$(build/cpp)" "the CMake project"
[ "$(build/c)" = "$version" ] || fail "the C program of the CMake project does not print $version"
# An installed program asks for libmotion.so by its name, not by the path at build time.
readelf -d build/cpp | grep -q 'NEEDED.*\[libmotion.so\]' || fail "the program names the library by its path"

# A project in C links the package, and then a part of it in C++14 does: that part gets C++17, the C program needs none.
cmake -S /smoke/mixed -B mixed -DCMAKE_PREFIX_PATH="$moved" > log 2>&1 && cmake --build mixed >> log 2>&1 && mixed/app ||
    { cat log; fail "a C project with a C++ part does not build"; }

sed -i 's/LANGUAGES C CXX/LANGUAGES C/; /cpp/d; /STANDARD/d' project/CMakeLists.txt
project only_c "$moved" > log && cmake --build only_c >> log || { cat log; fail "a project in C alone does not build"; }
for asked in 0.0 0.2 1.0 "${version%.*}.$((${version##*.} + 1))"; do
    sed -i "s/find_package(motion [0-9.]*/find_package(motion $asked/" project/CMakeLists.txt
    ! project "other-$asked" "$moved" > log 2>&1 || fail "find_package(motion $asked) takes version $version"
    grep -q "$version" log || { cat log; fail "find_package(motion $asked) fails for another reason"; }
done
sed -i "s/find_package(motion [0-9.]*/find_package(motion/" project/CMakeLists.txt
! project arm "$moved" -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64 > log 2>&1 || fail "found for ARM"
grep -q 'x86-64 Linux, not Linux on aarch64' log || { cat log; fail "the refusal for ARM does not say why"; }

mv "$moved" /srv/motion
export PKG_CONFIG_PATH=/srv/motion/lib/pkgconfig
[ "$(pkg-config --modversion motion)" = "$version" ] || fail "pkg-config does not say version $version"
g++ -std=c++17 -Wall -Wextra -Wpedantic -Werror /examples/joints_hpp.cpp $(pkg-config --cflags --libs motion) \
    -Wl,-rpath,"$(pkg-config --variable=libdir motion)" -o found
same "$(./found)" "the program built with pkg-config"
echo "motion.hpp: the same through CMake and pkg-config"
