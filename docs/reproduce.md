# Reproduce everything

Everything runs in Docker, on Linux or macOS. CI runs the Lean proofs, the checkers' own tests and Ruckig against
the specs. It also builds and proves every Rattle crate and the library on pull requests and pushes to `main`, with a
checksum-pinned prebuilt compiler ([`rattle.yml`](../.github/workflows/rattle.yml)), and checks the answers of the
built library and of every binary. The eight binaries that `tests/check.py` judges get at least 2,000 cases there of each of nine kinds,
not the full case files.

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
docker compose run --rm -T py python tests/check.py brake build/cases_brake.txt build/ruckig_brake.txt --oracle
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

`tests/stress_replan.py arrive` takes another program, [`loop.cpp`](../oracle/ruckig/loop.cpp); its first lines say how to build it.

## Figures

```sh
examples/run.sh front-page                                      # the two figures of docs/math.md on the fastest move, and the rail's
docker compose run --rm py python tools/benchmark.py front-page # the speed figure of docs/benchmark.md, from docs/benchmark-native.json
docker compose run --rm py python tools/benchmark.py animate
examples/blender/run.sh humanoid final 1800 128                 # the README's two loops; needs Blender
examples/blender/run.sh arm final 1800 128
docker compose run --rm py python tools/benchmark.py ruckig     # from docs/ruckig-range.json
```

Each figure command writes a light and a dark version, which the docs embed for GitHub's light and dark pages.
The old numerical blend experiments were removed; they are in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`.

## The Rattle binaries

Rattle runs on x86-64 Linux only. The quick way to get its compiler is the prebuilt one that CI downloads too, pinned by
SHA-256: [`tools/fetch_rattle.sh`](../tools/fetch_rattle.sh) puts it and Rattle's sources into `build/rattle-src`, and never replaces a compiler that is there. Building it yourself, which takes 3–6 hours and 32 GB
of memory, avoids trusting that download; [`jobs/bootstrap_job.sh`](../jobs/bootstrap_job.sh) does it on a remote
machine. With the compiler in `build/rattle-src/rattle/build/rattle`, the crates prove and build locally, also on Apple silicon under emulation
(the standard library once, about 15 minutes; then a crate in under a minute):

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //...'
```

On a remote host, [`jobs/prove_job.sh`](../jobs/prove_job.sh) proves and builds [`rattle/`](../rattle/) and runs the binary on `cases.txt`. Check its output with
`tests/check.py velocity build/cases.txt results.txt --strict`.

[`tests/check_moving_axes_general.py`](../tests/check_moving_axes_general.py) makes the cases for `moving_axes_general` (`cases`), checks its answers and how often it needs exact numbers (`check`) and compares the common
durations with Ruckig's (`sync`, `against`). [`tests/check_fixed_duration_general.py`](../tests/check_fixed_duration_general.py) does the first two for `fixed_duration_general`. The [workflow](../.github/workflows/rattle.yml) has the commands.

[`tests/check_library_limits.py`](../tests/check_library_limits.py) checks infinite and zero limits through the shared library: it plans
4,080 requests and compares each answer with an exact model of the [spec](../spec/unlimited-and-zero-limits.md), follows motions
through the control loop, and changes targets and limits on the way:

```sh
docker compose run --rm -e MOTION_LIBRARY=/work/build/libmotion.so py python tests/check_library_limits.py
```

## The measured figures

With the crates built, [`tools/readme_figures.sh`](../tools/readme_figures.sh) runs seven of the seventeen binaries (not `position_jerk_general`, `position_jerk_directional`, `multi_axis`, `fixed_duration_general`, `fixed_duration_state`,
`moving_axes_general`, `durations`, `recovery`, `queries` or `unlimited`) on eight kinds of cases,
714,391 when the figures were last made, checks every answer strictly, compares every fastest duration with the exact optimum, and redraws the figures of
the wiki. It takes a few minutes. The measurements, with the SHA-256 of each binary, are in
[`readme-figures.json`](readme-figures.json).

[`tools/ruckig_range.sh`](../tools/ruckig_range.sh) compares the same seven binaries with Ruckig over their whole input
range ([results](ruckig-comparison.md)); [`tools/ruckig_replay.py`](../tools/ruckig_replay.py) then replays both
sides' end states exactly:

```sh
tools/ruckig_range.sh
docker compose -f examples/docker-compose.yml run --rm -T demo python tools/ruckig_replay.py
docker compose run --rm py python tools/benchmark.py ruckig
```

Speed is measured on native x86-64 Linux with [`jobs/bench_job.sh`](../jobs/bench_job.sh)
([results](benchmark.md)).
