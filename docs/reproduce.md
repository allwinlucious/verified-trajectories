# Reproduce everything

Everything runs in Docker, on Linux or macOS. CI runs the Lean proofs, the checkers' own tests and Ruckig against
the specs. It also builds and proves every Rattle crate and the library on pull requests and pushes to `main`, with a
checksum-pinned prebuilt compiler ([`rattle.yml`](../.github/workflows/rattle.yml)), and checks the answers of the
built library and of every binary. The six binaries that `tests/check.py` judges get at least 2,000 cases there of each of nine kinds,
not the full case files. The proofs come first; then the wrong programs, the answers, the library and the packages are checked in jobs side
by side, and a last job, `rattle`, fails unless all of them passed. On a pull request, proofs whose inputs did not change come
from a cache ([what that rests on](trust.md#the-tools)).

## From an archive

Nothing here needs the history of the repository. One command makes an archive of the sources, and one unpacks it on two new systems, Debian and
Fedora, and runs there from the archive alone the README's demo and program, the tests, the library and its examples, the packages, the Lean proofs, the
crates of `rattle/` and the wrong programs that their contracts refuse:

```sh
mkdir -p build && git archive --prefix=verified-trajectories/ -o build/sources.tar.gz HEAD
tools/check_archive.sh build/sources.tar.gz
```

It belongs before every release, and takes about three hours for both on 15 processors, most of it for downloads and proofs.

## The Lean proofs

```sh
cd lean
docker compose run --rm lean lake exe cache get      # Mathlib's prebuilt cache, ~5 GB, once
docker compose run --rm lean scripts/check_packages.sh                # the packages match lake-manifest.json and packages.sha256
docker compose run --rm lean lake build
docker compose run --rm lean lake env lean scripts/CheckAxioms.lean   # the axioms of every declaration
docker compose run --rm lean scripts/test_check_axioms.sh             # that check refuses a sorry, an axiom, a stray file
docker compose run --rm lean lake env lean scripts/Statements.lean    # the statements are those of lean/statements.txt
docker compose run --rm lean scripts/replay.sh                        # the kernel accepts the compiled modules again
docker compose run --rm --no-deps comparator                         # two kernels accept the main theorems, as Promises.lean states them
```

If the download stands still, stop it and run it again: it goes on from where it was. After an update of this repository,
`docker compose build` makes the images anew; `run` alone goes on with old ones of the same name.

[What CI checks about the proofs](lean-gates.md) says what each of these guarantees, and what it does not.

On macOS, Docker's file sharing can run out of file handles when Lean checks modules in parallel. Building them one
at a time first avoids it:

```sh
docker compose run --rm lean sh -c 'for f in $(find Trajectories -name "*.lean" | sort); do lake build $(echo ${f%.lean} | tr / .); done'
```

## The tests

```sh
docker compose build py ruckig   # first: some versions of Compose print a build that `run` starts to the output, here into the files
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*.py'

# Ruckig against the spec
mkdir -p build
docker compose run --rm -T py python tests/cases.py velocity > build/cases.txt
docker compose run --rm -T ruckig < build/cases.txt > build/ruckig.txt
docker compose run --rm -T py python tests/check.py velocity build/cases.txt build/ruckig.txt --oracle
for p in position scurve; do
  docker compose run --rm -T py python tests/cases.py $p > build/cases_$p.txt
  docker compose run --rm -T ruckig < build/cases_$p.txt > build/ruckig_$p.txt
  docker compose run --rm -T py python tests/check.py $p build/cases_$p.txt build/ruckig_$p.txt --oracle
done
docker compose run --rm -T py python tests/cases.py position_jerk > build/cases_pjerk.txt
docker compose run --rm -T ruckig < build/cases_pjerk.txt > build/ruckig_pjerk.txt
docker compose run --rm -T py python tests/check.py position_jerk build/cases_pjerk.txt build/ruckig_pjerk.txt --oracle
docker compose run --rm -T py python tests/cases.py brake > build/cases_brake.txt
docker compose run --rm -T ruckig < build/cases_brake.txt > build/ruckig_brake.txt
docker compose run --rm -T py python tests/check.py brake build/cases_brake.txt build/ruckig_brake.txt --oracle --strict
```

The other problems (`velocity_state`, `position_state`, `position_jerk_state`, `position_jerk_general`, `sync`)
follow the same pattern; the exact commands are the steps of
[`spec-tests.yml`](../.github/workflows/spec-tests.yml).

The stress tests (`tests/stress*.py`) start programs themselves, so they need Ruckig's test program as a file. Without `--ruckig` they run too and
leave out the comparison. With the crates built ([below](#the-rattle-binaries)):

```sh
docker compose build ruckig
mkdir -p build/stress && id=$(docker create verified-trajectories-ruckig)
docker cp "$id:/usr/local/bin/ruckig-harness" build/stress/ && docker rm "$id"
docker compose run --rm rattle python3 tests/stress.py position_jerk_general \
  rattle/bazel-bin/position_jerk_general/position_jerk_general_cli --ruckig build/stress/ruckig-harness
```

Without the library and the programs, the first command of this section skips the tests that ask them. With both built, and Ruckig's program from the block above, this runs those tests:

```sh
docker compose run --rm rattle bash -c 'for p in rattle/bazel-bin/*/*_cli; do install -D -m 755 "$p" "build/bins/$(basename "$p" _cli)"; done'
docker compose -f examples/docker-compose.yml build demo   # it has a C compiler and numpy
docker compose -f examples/docker-compose.yml run --rm -T demo sh -c 'cd tests && python -m unittest \
  test_library_interface test_joint_modes_checker test_stress_replan test_found_rows test_text_programs'
```

`tests/stress_replan.py arrive` takes another program, [`loop.cpp`](../oracle/ruckig/loop.cpp); its first lines say how to build it.

## Figures

```sh
examples/run.sh front-page                                      # the two figures of docs/math.md on the fastest move, and the rail's
docker compose run --rm py python tools/benchmark.py front-page # the speed figure of docs/speed.md, from docs/benchmark-native.json
docker compose run --rm py python tools/benchmark.py animate
examples/blender/run.sh humanoid final 1800 128                 # the README's four loops, joined by examples/blender/join.py; needs Blender
examples/blender/run.sh arm final 1800 128
examples/blender/run.sh hand final 1800 128
examples/blender/run.sh delta final 1800 128
docker compose run --rm py python tools/benchmark.py ruckig     # from docs/ruckig-range.json
```

Each figure command writes a light and a dark version, which the docs embed for GitHub's light and dark pages.
The old numerical blend experiments were removed; they are in [the history](https://github.com/allwinlucious/verified-trajectories/tree/c1d8366f72b7392b9a30ed93074f2595d282c488).

## The Rattle binaries

Rattle runs on x86-64 Linux only. The quick way to get its compiler is the prebuilt one that CI downloads too, pinned by
SHA-256: [`tools/fetch_rattle.sh`](../tools/fetch_rattle.sh) puts it and Rattle's sources into `build/rattle-src`, and never replaces a compiler that is there. Building it yourself, which takes 3–6 hours and 32 GB
of memory, avoids trusting that download; [`jobs/bootstrap_job.sh`](../jobs/bootstrap_job.sh) does it on a remote
machine. With the compiler in `build/rattle-src/rattle/build/rattle`, the crates prove and build locally, also on Apple silicon under emulation
(the standard library once, about 15 minutes; then a crate in under a minute):

```sh
tools/fetch_rattle.sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //...'
```

The first command here is CI's check that no crate leaves out a proof. The others prove that the contracts refuse the wrong programs of
[`tests/attacks/`](../tests/attacks/README.md) and of `tests/cycle_refused.sh`:

```sh
docker compose run --rm rattle .github/rattle_proofs.sh
export BUILD_OPTIONS=--local_resources=memory=5000
docker compose run --rm -e BUILD_OPTIONS rattle tests/attacks/run.sh
docker compose run --rm -e BUILD_OPTIONS rattle tests/cycle_refused.sh
```

Several clones on one machine can share what they have built and proved, so that a new clone does not prove the standard
library again. This is off unless both parts are there: a folder outside the clones, and Bazel's options that use it.

```sh
export RATTLE_DISK_CACHE=$HOME/rattle-disk-cache   # the same for every clone; Docker mounts it as /disk-cache
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
  --disk_cache=/disk-cache //...'
```

Bazel takes a proof from there only if all of its inputs are the same, the compiler among them. Whoever can write to the
folder is trusted with every proof that comes from it, so nothing for a release is built with it: `tools/release.py` does not read
it unless its option `--disk-cache` says so.

The folder starts at about 10 GB and grows with every change that is built. Bazel's own limit for it
(`--experimental_disk_cache_gc_max_size`) works only in a server that stays idle for 5 minutes, and here the server ends with the
container. So delete now and then what no build has used for two weeks, while none runs. What is missing is proved again.

The command cleans the folder that `RATTLE_DISK_CACHE` names, and does nothing while that is not set. Set it, in any
shell, to the folder that your builds used: `export RATTLE_DISK_CACHE=$HOME/rattle-disk-cache` if that is the one above.

```sh
RATTLE_DISK_CACHE="${RATTLE_DISK_CACHE:?set it to the folder that your builds used}" \
  docker compose run --rm rattle find /disk-cache -type f -mtime +14 -delete
```

On a remote host, [`jobs/prove_job.sh`](../jobs/prove_job.sh) proves and builds [`rattle/`](../rattle/) and runs the binary on `cases.txt`. Check its output with
`tests/check.py velocity build/cases.txt results.txt --strict`.

[`tests/check_moving_axes_general.py`](../tests/check_moving_axes_general.py) makes the cases for `moving_axes_general` (`cases`), checks its answers and how often it needs exact numbers (`check`) and compares the common
durations with Ruckig's (`sync`, `against`). [`tests/check_fixed_duration_general.py`](../tests/check_fixed_duration_general.py) does the first two for `fixed_duration_general`. [`tests/check_moving_directional.py`](../tests/check_moving_directional.py) makes the cases for joints with a limit for each direction (`cases`), writes the requests for one joint and for equal limits that its check compares with (`joints`, `equal`), and checks the answers (`check`). The [workflow](../.github/workflows/rattle.yml) has the commands.

[`tests/check_library_limits.py`](../tests/check_library_limits.py) checks infinite and zero limits through the shared library: it plans
4,080 requests and compares each answer with an exact model of the [spec](../spec/motion.md#promise-a-missing-limit-is-no-limit), follows motions
through the control loop, and changes targets and limits on the way:

```sh
docker compose run --rm -e MOTION_LIBRARY=/work/build/libmotion.so py python tests/check_library_limits.py
```

## The measured figures

With the crates built, [`tools/readme_figures.sh`](../tools/readme_figures.sh) runs six of the fifteen binaries (not `position_jerk_directional`, `multi_axis`, `fixed_duration_general`, `fixed_duration_state`,
`moving_axes_general`, `durations`, `recovery`, `queries` or `unlimited`) on eight kinds of cases,
714,391 when the figures were last made, checks every answer strictly, the least durations included, and redraws the figure of the wiki's first page. It takes a few
minutes. The number of cases, the SHA-256 of each binary and the three moves of the figure are in
[`readme-figures.json`](readme-figures.json).

[`tools/ruckig_range.sh`](../tools/ruckig_range.sh) compares the same six binaries with Ruckig over their whole input
range ([results](ruckig-comparison.md)); [`tools/ruckig_replay.py`](../tools/ruckig_replay.py) then replays both
sides' end states exactly:

```sh
tools/ruckig_range.sh
docker compose -f examples/docker-compose.yml run --rm -T demo python tools/ruckig_replay.py
docker compose run --rm py python tools/benchmark.py ruckig
```

Speed is measured on native x86-64 Linux with [`jobs/bench_job.sh`](../jobs/bench_job.sh)
([results](speed.md)).
