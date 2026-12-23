# Speed benchmark: verified Rattle binaries vs. Ruckig

Speed comparison of the five verified `x86-64` Rattle binaries (`velocity`, `position`, `scurve`,
`position_jerk`, `brake`) against the Ruckig C++ harness on native `x86-64` Linux. Raw per-run timings and
binary SHA-256 digests are recorded in [`benchmark-native.json`](benchmark-native.json).

The `scurve` and `position_jerk` solvers changed after these runs (2026-12-20), when their optimality proofs were
added, and both again on 2026-12-23 for the wider input range. Their rows describe the earlier builds,
whose digests are in the JSON. The three `_state` binaries came later
and are not benchmarked.

## Headline: solver-only speed (native x86-64, in-process, no I/O)

- **Host:** AMD Ryzen 7 9850X3D (16 threads), WSL2 (`Linux 6.6.114.1-microsoft-standard-WSL2`, `x86_64`),
  Python 3.12 (`-n 20000 --seed 1 --runs 5 --reps 50`).
- **Ruckig harness:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), built statically with
  `g++ -std=c++17 -O3 -DNDEBUG -static` at Ruckig commit `4b30fdc917360740092b6a07baa263876d9ba15d` (sha256
  `480087d46c41…`).
- **Verified Rattle binaries** (built from `rattle/`, static-pie `x86-64`, full hashes in
  [`benchmark-native.json`](benchmark-native.json)): `velocity` `c4cb3a3ead3a`, `position` `45b41aa9060d`,
  `scurve` `6a089bf9babf`, `position_jerk` `182ce3872a72`, `brake` `caf08c7ea197`.

| Phase | Cases | Calls/run | Rattle solver [ns/call] (min–max) | Ruckig solver [ns/call] (min–max) | Ratio (Rattle / Ruckig) |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 4,053,950 | 4.4 (4.4–4.4) | 31.7 (31.5–31.9) | 0.14× |
| Velocity (acc-limited) (both solved) | 53,915 | 2,695,750 | 4.3 (4.3–4.3) | 28.7 (28.7–29.1) | 0.15× |
| Position (acc-limited) | 20,063 | 1,003,150 | 8.5 (8.5–8.6) | 55.7 (54.4–56.1) | 0.15× |
| Velocity (jerk-limited) | 20,063 | 1,003,150 | 13.5 (13.0–13.5) | 58.3 (57.7–58.8) | 0.23× |
| Position (7-phase) | 20,090 | 1,004,500 | 31.0 (30.8–31.3) | 142.6 (142.0–143.4) | 0.22× |
| Braking (optimal stop) | 20,000 | 1,000,000 | 25.5 (25.5–25.6) | 60.7 (59.7–60.7) | 0.42× |

On native `x86-64`, with text I/O removed from the timed loop on both sides, the five verified closed-form
solvers take **4.3–31.0 ns/call** versus **28.7–142.6 ns/call** for `ruckig::Ruckig<1>::calculate`
(**0.14×–0.42×**, including **0.15×** on the 53,915 velocity cases both programs solve).

**Fairness caveat:** each Rattle binary solves one fixed 1-DoF problem class in closed form and returns a
compact profile struct, whereas Ruckig's `calculate` is a general solver (arbitrary initial/final states, many
DoF, synchronization) that populates a full `Trajectory<1>` object. These ratios therefore compare per-problem
speed on these five classes, not a claim that Rattle is a faster general-purpose Ruckig. Compiler flags: the
Ruckig harness here is built as a release build (`-O3 -DNDEBUG`, whereas `oracle/ruckig/Dockerfile` stays at
`-O2` for the spec tests); the Rattle Bazel targets do not set `o3 = True`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/benchmark-dark.png">
  <img src="media/benchmark-light.png" alt="Two-panel bar chart comparing verified Rattle binaries against Ruckig on native x86-64 across all five phases plus the velocity both-solved subset: top panel shows solver-only in-process time in ns/call; bottom panel shows text-I/O-dominated end-to-end CLI time in us/case with startup stacked">
</picture>

## Secondary: end-to-end CLI throughput and startup (text-I/O dominated)

End-to-end CLI runs spend **94%–99%** of their time in ASCII text parsing and printing rather than inside the
trajectory solver: compare **4–143 ns/call** above with **720–2,470 ns/case** below. These tables therefore
compare CLI text I/O, not solver compute. Empty-input startup is small and comparable on native `x86-64`
(**0.26–0.28 ms** for Rattle vs. **0.31–0.33 ms** for Ruckig, ~0.01 µs/case over 20,000 cases).

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 0.72 (0.71–0.73) | 2.47 (2.43–2.47) | 0.72 / 2.46 | 0.023 | 0.70 / 2.45 | 0.29× / 0.29× |
| Velocity (acc-limited) (both solved) | 53,915 | 0.77 (0.77–0.80) | 2.44 (2.42–2.46) | 0.77 / 2.43 | 0.025 | 0.75 / 2.41 | 0.32× / 0.32× |
| Position (acc-limited) | 20,063 | 0.79 (0.79–0.80) | 2.15 (2.15–2.16) | 0.78 / 2.14 | 0.036 | 0.76 / 2.12 | 0.37× / 0.37× |
| Velocity (jerk-limited) | 20,063 | 0.82 (0.82–0.85) | 2.31 (2.29–2.32) | 0.81 / 2.30 | 0.038 | 0.79 / 2.27 | 0.36× / 0.35× |
| Position (7-phase) | 20,090 | 0.89 (0.89–0.92) | 2.47 (2.44–2.48) | 0.88 / 2.45 | 0.038 | 0.86 / 2.43 | 0.36× / 0.36× |
| Braking (optimal stop) | 20,000 | 1.22 (1.22–1.24) | 2.39 (2.36–2.40) | 1.21 / 2.37 | 0.040 | 1.18 / 2.35 | 0.51× / 0.51× |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 0.27 (0.26–0.31) | 0.33 (0.32–0.36) | 62,878 / 18,201 | 67,906 / 13,173 | 53,915 |
| Position (acc-limited) | 0.27 (0.26–0.27) | 0.32 (0.30–0.34) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Velocity (jerk-limited) | 0.26 (0.25–0.27) | 0.32 (0.31–0.36) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Position (7-phase) | 0.28 (0.25–0.40) | 0.31 (0.30–0.51) | 20,090 / 0 | 20,090 / 0 | 20,090 |
| Braking (optimal stop) | 0.26 (0.25–0.28) | 0.31 (0.31–0.35) | 20,000 / 0 | 20,000 / 0 | 20,000 |

## Method

For every phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`, `brake`):

1. **Corpus generation:** Generate the phase's corpus with its existing generator (the `velocity`, `position`, `scurve`, `position_jerk` and `brake` programs of `tests/cases.py`, `-n 20000 --seed 1`) into local `/tmp`.
2. **Solver-only timing (`--time-solver REPS`, headline):** Both `oracle/ruckig/harness.cpp` and each Rattle
   crate's unverified `src/main.rt` I/O layer read every case into memory first (in Ruckig, pre-building
   `InputParameter<1>`), then time only the solver calls (`otg.calculate` vs. `motion::run_case` /
   `motion::stop`) with a monotonic clock (`std::chrono::steady_clock` vs. `std::time::Instant`) over `REPS`
   outer passes across the corpus (default `REPS = 50`, >=1M calls/run). Each call's duration/status is summed
   into a printed checksum (and written to a `volatile` sink in C++) so the compiler cannot eliminate the
   calls; linear scaling with `REPS` was verified at `REPS = 10` vs. `REPS = 50` on Ruckig and all five Rattle
   binaries. Run 1 warm-up + **5 alternating runs**, verifying `cases` and `calls == cases * REPS` on every
   run.
3. **Startup on empty input:** Run 1 warm-up + **5 alternating runs** on a 0-byte file, verifying exit 0 and
   0 output rows. Report median startup [ms] and min–max spread on its own, and subtract `startup / cases` for
   `Minus startup` (printing `n/a` when startup exceeds total time and the difference clamps to 0).
4. **End-to-end CLI timing (secondary):** Run 1 warm-up + **5 alternating runs** of Rattle, Ruckig, and `cat`
   on the exact same case file with stdin/stdout redirected to files, checking exit code and row count on
   every run.
5. **Unequal-work check and both-solved subset:** Parse `ok`/`none` (Rattle) and `result >= 0`/`< 0` (Ruckig),
   fail if either solves 0 cases, print ok/rejected counts, and whenever either rejects any case, run a second
   benchmark (both solver-only and end-to-end) on only the cases both programs solve.
6. **Traceability:** Record the SHA-256 of `ruckig-harness` and every verified binary in the output JSON.

## Caveats

- **Problem-class scope vs. general solver:** Each Rattle binary solves one fixed 1-DoF problem class in closed
  form, while Ruckig's `calculate` handles arbitrary initial/final states, multiple DoF, and time
  synchronization, and builds a full `Trajectory<1>` object (its `--time-solver` mode omits `at_time` sampling
  and `InputParameter` construction from the timed loop).
- **End-to-end CLI vs. `cat`:** Subtracting `cat` removes only `cat`'s own process start and raw byte I/O
  (~0.023–0.040 µs/case) — **not** each solver's own startup and **not** ASCII float parsing/formatting.
- **Unequal work on velocity:** On the full 81,079-case `velocity` corpus, Rattle rejects 18,201 infeasible
  `with_duration` cases and Ruckig errors on 13,173 cases above its 7,000 s limit. The 53,915-case
  `Velocity (acc-limited) (both solved)` row compares both solvers on the exact intersection both solve.

## Reproducing

**Getting the verified Rattle binaries:** build them on an `x86-64` Linux host via
[`jobs/bootstrap_job.sh`](../jobs/bootstrap_job.sh) and [`jobs/prove_job.sh`](../jobs/prove_job.sh) (or
locally with `docker compose run --rm rattle sh -c 'cd rattle && bazel build //...'` once Rattle is in
`build/rattle-src`, as documented in [Reproduce everything](reproduce.md)).

Native `x86-64` Linux run without Docker (the command used for the results above, building a static release
`-O3 -DNDEBUG` `ruckig-harness` at the pinned Ruckig commit and running `tools/benchmark.py --native`):

```bash
git clone -q https://github.com/pantor/ruckig /tmp/ruckig \
  && git -C /tmp/ruckig checkout -q 4b30fdc917360740092b6a07baa263876d9ba15d
g++ -std=c++17 -O3 -DNDEBUG -static -I /tmp/ruckig/include -o "$PWD/ruckig-harness" \
  oracle/ruckig/harness.cpp $(ls /tmp/ruckig/src/ruckig/*.cpp | grep -v cloud_client)
python tools/benchmark.py --native \
  --ruckig "$PWD/ruckig-harness" \
  --bin-dir "$PWD/bins" \
  -n 20000 --seed 1 --runs 5 --reps 50 \
  --json docs/benchmark-native.json \
  --plot docs/media/benchmark-light.png
```

Native `x86-64` Linux run with Docker (builds a release `-O3 -DNDEBUG` `ruckig-harness`, builds `py`, builds
fresh Rattle binaries into `build/bench-bins` when Rattle is present without touching `BIN_DIR`, writes
`build/benchmark-native.json`, `build/benchmark-native.md`, and updates `docs/media/benchmark-light.png` and
`docs/media/benchmark-dark.png`):

```bash
jobs/bench_job.sh
```

Quick local run (`-n 2000`) in Docker from a fresh clone (using binaries in `build/` that support
`--time-solver`, or mount another directory with `-v /path/to/bins:/bins:ro`):

```bash
mkdir -p build && docker compose -p verified-trajectories build ruckig py
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \
  > build/ruckig-harness && chmod +x build/ruckig-harness
docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \
  --ruckig build/ruckig-harness --bin-dir build -n 2000
```

See [`tools/benchmark.py`](../tools/benchmark.py) for all options (`--velocity`, `--position`, `--scurve`,
`--position-jerk`, `--brake`, `--runs`, `--reps`, `--native`, `--json`, `--plot`).
