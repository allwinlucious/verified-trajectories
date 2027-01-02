# Installing the library (0.1.0)

A library that plans and samples the motion of one joint, or of any number of joints together. Using the packaged form needs no Rattle, Bazel or Lean.
For a published version, [download the files](#download) from its [release page](https://github.com/allwinlucious/verified-trajectories/releases/tag/v0.1.0). You can also [make them yourself](#make-the-files).
No package index has the library.

| File | What is in it |
|---|---|
| `motion-0.1.0-linux-x86_64.tar.gz` | `lib/libmotion.so`, the C headers and `motion.hpp` in `include/`, the files for [CMake and pkg-config](#cmake-and-pkg-config), this guide, the licenses |
| `verified_trajectories_motion-0.1.0-py3-none-manylinux_2_34_x86_64.whl` | the Python package `motion` with the library inside, the licenses |
| `SHA256SUMS` | the SHA-256 of the two files |

## Platform limits

- **x86-64 Linux only.** There is no macOS, Windows or ARM build. x86-64 emulation (Docker on an Apple silicon Mac)
  is used to develop and test it, and is not a supported target.
- **The processor must be x86-64-v3** (AVX2, FMA, BMI2: Intel Haswell or AMD Excavator, and later, though not every
  low-end model). Nothing checks this: on an older processor the program dies on an illegal instruction.
- **glibc 2.34 or newer** (RHEL 9, Ubuntu 22.04, Debian 12). No musl, so no Alpine.
- **For the wheel, Python 3.9 and pip 20.3, or newer.** An older pip refuses the file as not made for the platform. It is the pip inside the environment that counts.
- **The floating-point settings of the calling thread must be the default ones:** round to nearest, subnormals kept. Linking
  with `-ffast-math` or `-Ofast` can switch on flush-to-zero for the whole process. Every call checks this first, and under other settings it changes nothing
  and returns `MOTION_FLOAT_SETTINGS` ([what to do](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/library.md#changed-floating-point-settings)). Unmasked exceptions are not
  checked: they end the program with a signal.
- Call it from any thread, but not from a signal handler, and do not `longjmp` or unwind through a call. Calls on
  [one controller](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/library.md#once-per-control-cycle) must not overlap. After a `fork` in a program with several threads, do not call it in the child. (These are
  [Rattle's rules for foreign callers](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/abi/ffi/README.md).)
- **Headers and library have to be of the same version.** After an update compile C and C++ programs again, and compare the structs that a Rust
  program declares by hand with the headers. The size of `motion_controller` changes between versions, and no call can notice a struct that is too small.
- No bound on the time or memory of a call is proved, so it makes no real-time promise.

## License

Free for noncommercial use under
[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0), in the file `LICENSE`.
**Commercial use needs a paid license** (`COMMERCIAL.md`). Whoever gets a copy from you must get the license and its
`Required Notice:` line too. `libmotion.so` also contains code of Rattle's runtime and standard library, under
Apache-2.0 and the licenses of what that code adapts: see `licenses/rattle/`, which has the licenses and notices of
Rattle's repository, laid out as they are there; `rattle/NOTICE` in it is about that library. There is no warranty.

## Download

The archive is for C, C++ and Rust, the wheel for Python. Download both in an empty directory.

```sh
from=https://github.com/allwinlucious/verified-trajectories/releases/download/v0.1.0
curl -fLO "$from/motion-0.1.0-linux-x86_64.tar.gz"
curl -fLO "$from/verified_trajectories_motion-0.1.0-py3-none-manylinux_2_34_x86_64.whl"
curl -fLO "$from/SHA256SUMS"
sha256sum -c SHA256SUMS
```

The last command has to say `OK` after each filename. It finds a missing or damaged download. It does not show who made the file, since the sums come from the same page.

## Install

Use a writable directory. Copy [joints_43.c](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/examples/library/joints_43.c), [move.cpp](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/examples/library/move.cpp) and [move.rs](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/examples/library/move.rs) from the matching source archive into it to try these commands.

```sh
tar -xzf motion-0.1.0-linux-x86_64.tar.gz
M=$PWD/motion-0.1.0-linux-x86_64
cc -std=c11 -I"$M/include" joints_43.c -L"$M/lib" -lmotion -Wl,-rpath,"$M/lib" -o joints_43
./joints_43
g++ -std=c++17 -I"$M/include" move.cpp -L"$M/lib" -lmotion -Wl,-rpath,"$M/lib" -o app
./app
```

### CMake and pkg-config

The unpacked directory can move as a whole. Save this as `CMakeLists.txt` alongside `move.cpp`.

```cmake
cmake_minimum_required(VERSION 3.16)
project(first LANGUAGES CXX)
add_executable(app move.cpp)
find_package(motion 0.1 REQUIRED)
target_link_libraries(app PRIVATE motion::motion)
```

```sh
cmake -S . -B out -DCMAKE_PREFIX_PATH="$M"
cmake --build out
./out/app
```

The package asks for C++17 in a project with C++, and works in one with C alone. A version fits if its first two numbers are the ones asked
for and it is not older than that: 0.1.0 does not fit `find_package(motion 0.1.5)`. With pkg-config, which leaves the run path to you:

```sh
export PKG_CONFIG_PATH="$M/lib/pkgconfig"
g++ -std=c++17 move.cpp $(pkg-config --cflags --libs motion) -Wl,-rpath,"$(pkg-config --variable=libdir motion)" -o app
./app
```

This command needs a folder without spaces in its path; CMake does not mind them.

### Rust and Python

Rust has no crate. Declare the C functions and structs as
[the example](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/examples/library/move.rs) does, then:

```sh
rustc --edition 2021 move.rs -L "$M/lib" -C link-arg=-Wl,-rpath,"$M/lib" -o app
./app
```

Python, from the file (do not ask an index for it by name):

```sh
python3 -m venv venv
. venv/bin/activate
venv/bin/pip install --no-index ./verified_trajectories_motion-0.1.0-py3-none-manylinux_2_34_x86_64.whl
```

`python3` finds the library while the environment is active: run `. venv/bin/activate` again in each new shell.
If pip is too old, upgrade it in the environment with network access before installing the wheel.

## First move

A state is position, velocity and acceleration. Position is in any unit, time in seconds. A motion is planned once
and then sampled at any time.

```python
import motion

move = motion.plan(current=(0, 0, 0), target=(1, 0, 0), v_max=1, a_max=3, j_max=20)
print(move.duration)
print(move.sample(0.5))
```

[Using the library](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/library.md) has [all functions](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/library.md#the-functions) of Python, C++ and C, the control loop, the
protective stop and joints together. The headers in `include/` say what each C function does.

## What is proved

The proofs cover every motion that the library plans: it keeps its limits, ends on its target and takes the least time, each under the conditions
that the specification states ([one joint](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md#3-one-joint), [a start outside the limits](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind),
[several joints](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md#5-several-joints)) and within [its tolerances](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md#11-all-tolerances).
For directional limits, recovery caps acceleration in a narrow speed range. From outside the limits the whole motion need not
be the shortest. In the same place [a list](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md#12-what-is-not-proved) says what is tested or assumed only.
No proof covers the step that compiles and joins the proved code into `libmotion.so`, the headers, the Python wrapper, your own declarations, or the packaging script:
[what you have to trust](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/trust.md).

## Make the files

In a checkout of the repository or an unpacked archive of it, on x86-64 Linux or emulated, with git, curl and Docker, and about 8 GB of free memory.
The first command downloads Rattle's sources and compiler, pinned by SHA-256, into `build/rattle-src`. The second has Bazel build
the library from the checkout, checking its proofs, and packages only that; it trusts the Rattle sources and compiler that it finds in `build/rattle-src`. The files go into `build/release/` with `SHA256SUMS`: 6 to 10 minutes
on 16 processors, each time, since no earlier proof is used. The third installs the files in clean containers without network and runs examples in C, C++, Rust and Python.
The second needs the network the first time, when Docker builds its image and Bazel downloads the build rules that it uses, with the sums in `rattle/MODULE.bazel.lock`. The third needs it for the images of its containers.
The files belong to root, as the container's user; reading and copying them needs no rights.

```sh
tools/fetch_rattle.sh
docker compose run --rm rattle python3 packaging/release.py
packaging/release_smoke.sh
```

CI tries both on each pull request and after each merge, with the proofs that the run has at hand, on a pull request mostly ones that a run on main made ([`--disk-cache`](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/trust.md#the-tools)), and publishes nothing.
