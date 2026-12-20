# Speed benchmark: verified Rattle binaries vs. Ruckig

Speed comparison of the five verified `x86-64` Rattle binaries (`velocity`, `position`, `scurve`,
`position_jerk`, `brake`) against the Ruckig C++ harness on native `x86-64` Linux. Raw per-run timings and
binary SHA-256 digests are recorded in [`benchmark-native.json`](benchmark-native.json).

## Headline: solver-only speed (native x86-64, in-process, no I/O)

- **Host:** AMD Ryzen 7 9850X3D (16 threads), WSL2 (`Linux 6.6.114.1-microsoft-standard-WSL2`, `x86_64`),
  Python 3.12 (`-n 20000 --seed 1 --runs 5 --reps 50`).
- **Ruckig harness:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), built statically with
  `g++ -std=c++17 -O2 -static` at Ruckig commit `4b30fdc917360740092b6a07baa263876d9ba15d` (sha256
  `43e7c0e4c971…`).
- **Verified Rattle binaries** (built from `rattle/`, static-pie `x86-64`, full hashes in
  [`benchmark-native.json`](benchmark-native.json)): `velocity` `c4cb3a3ead3a`, `position` `45b41aa9060d`,
  `scurve` `6a089bf9babf`, `position_jerk` `182ce3872a72`, `brake` `caf08c7ea197`.

| Phase | Cases | Calls/run | Rattle solver [ns/call] (min–max) | Ruckig solver [ns/call] (min–max) | Ratio (Rattle / Ruckig) |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 4,053,950 | 4.4 (4.3–4.4) | 35.1 (35.0–35.4) | 0.12× |
| Velocity (acc-limited) (both solved) | 53,915 | 2,695,750 | 4.3 (4.3–4.5) | 32.5 (32.2–32.6) | 0.13× |
| Position (acc-limited) | 20,063 | 1,003,150 | 8.5 (8.5–8.6) | 66.7 (66.2–67.4) | 0.13× |
| Velocity (jerk-limited) | 20,063 | 1,003,150 | 13.5 (13.1–13.7) | 70.5 (69.7–72.9) | 0.19× |
| Position (7-phase) | 20,090 | 1,004,500 | 31.1 (31.1–31.3) | 162.1 (161.8–163.3) | 0.19× |
| Braking (optimal stop) | 20,000 | 1,000,000 | 25.2 (25.0–25.3) | 71.8 (71.7–72.9) | 0.35× |

On native `x86-64`, with text I/O removed from the timed loop on both sides, the five verified closed-form
solvers take **4.3–31.1 ns/call** versus **32.5–162.1 ns/call** for `ruckig::Ruckig<1>::calculate`
(**0.12×–0.35×**, including **0.13×** on the 53,915 velocity cases both programs solve).

**Fairness caveat:** each Rattle binary solves one fixed 1-DoF problem class in closed form and returns a
compact profile struct, whereas Ruckig's `calculate` is a general solver (arbitrary initial/final states, many
DoF, synchronization) that populates a full `Trajectory<1>` object. These ratios therefore compare per-problem
speed on these five classes, not a claim that Rattle is a faster general-purpose Ruckig. Compiler flags also
matter: the table above was measured against Ruckig built with `-O2` (without `-DNDEBUG`), whereas a release
`-O3 -DNDEBUG` build (now used by [`jobs/bench_job.sh`](../jobs/bench_job.sh) and the reproducing command
below) is faster for Ruckig (~12–22% on arm64); the Rattle Bazel targets also do not set `o3 = True`, so
neither side in the table above was built at maximum optimization flags.

![Two-panel bar chart comparing verified Rattle binaries against Ruckig on native x86-64 across all five phases plus the velocity both-solved subset: top panel shows solver-only in-process time in ns/call; bottom panel shows text-I/O-dominated end-to-end CLI time in us/case with startup stacked](media/benchmark.png)

## Secondary: end-to-end CLI throughput and startup (text-I/O dominated)

End-to-end CLI runs spend **93%–99%** of their time in ASCII text parsing and printing rather than inside the
trajectory solver: compare **4–162 ns/call** above with **720–2,490 ns/case** below. These tables therefore
compare CLI text I/O, not solver compute. Empty-input startup is small and comparable on native `x86-64`
(**0.25–0.26 ms** for Rattle vs. **0.32–0.33 ms** for Ruckig, ~0.01 µs/case over 20,000 cases).

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 0.72 (0.72–0.73) | 2.47 (2.46–2.49) | 0.72 / 2.46 | 0.023 | 0.70 / 2.45 | 0.29× / 0.29× |
| Velocity (acc-limited) (both solved) | 53,915 | 0.78 (0.77–0.78) | 2.44 (2.43–2.46) | 0.77 / 2.43 | 0.024 | 0.75 / 2.41 | 0.32× / 0.32× |
| Position (acc-limited) | 20,063 | 0.80 (0.79–0.80) | 2.18 (2.16–2.21) | 0.78 / 2.17 | 0.035 | 0.76 / 2.15 | 0.36× / 0.36× |
| Velocity (jerk-limited) | 20,063 | 0.83 (0.83–0.85) | 2.32 (2.30–2.33) | 0.82 / 2.30 | 0.037 | 0.80 / 2.28 | 0.36× / 0.36× |
| Position (7-phase) | 20,090 | 0.89 (0.89–0.90) | 2.49 (2.48–2.50) | 0.88 / 2.47 | 0.038 | 0.85 / 2.45 | 0.36× / 0.35× |
| Braking (optimal stop) | 20,000 | 1.22 (1.22–1.26) | 2.42 (2.39–2.43) | 1.21 / 2.40 | 0.039 | 1.19 / 2.38 | 0.51× / 0.50× |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 0.26 (0.25–0.27) | 0.33 (0.31–0.42) | 62,878 / 18,201 | 67,906 / 13,173 | 53,915 |
| Position (acc-limited) | 0.26 (0.25–0.29) | 0.32 (0.31–0.33) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Velocity (jerk-limited) | 0.26 (0.25–0.28) | 0.32 (0.31–0.32) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Position (7-phase) | 0.26 (0.25–0.27) | 0.32 (0.31–0.35) | 20,090 / 0 | 20,090 / 0 | 20,090 |
| Braking (optimal stop) | 0.25 (0.25–0.27) | 0.32 (0.30–0.52) | 20,000 / 0 | 20,000 / 0 | 20,000 |

## Method

For every phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`, `brake`):

1. **Corpus generation:** Generate the phase's corpus with its existing generator (`tests/cases.py`,
   `tests/cases_duration.py`, `tests/pjerk.py`, `tests/brake.py`, `-n 20000 --seed 1`) into local `/tmp`.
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

- **Problem-class scope vs. general solver:** Each Rattle binary solves one fixed 1-DoF Phase 1 class in closed
  form, while Ruckig's `calculate` handles arbitrary initial/final states, multiple DoF, and time
  synchronization, and builds a full `Trajectory<1>` object (its `--time-solver` mode omits `at_time` sampling
  and `InputParameter` construction from the timed loop).
- **End-to-end CLI vs. `cat`:** Subtracting `cat` removes only `cat`'s own process start and raw byte I/O
  (~0.023–0.039 µs/case) — **not** each solver's own startup and **not** ASCII float parsing/formatting.
- **Unequal work on velocity:** On the full 81,079-case `velocity` corpus, Rattle rejects 18,201 infeasible
  `with_duration` cases and Ruckig errors on 13,173 cases above its 7,000 s limit. The 53,915-case
  `Velocity (acc-limited) (both solved)` row compares both solvers on the exact intersection both solve.

## Reproducing

**Getting the verified Rattle binaries:** build them on an `x86-64` Linux host via
[`jobs/bootstrap_job.sh`](../jobs/bootstrap_job.sh) and [`jobs/prove_job.sh`](../jobs/prove_job.sh) (or
locally with `docker compose run --rm rattle sh -c 'cd rattle && bazel build //...'` once Rattle is in
`build/rattle-src`, as documented in [`README.md`](../README.md)).

Native `x86-64` Linux run without Docker (building a static release `-O3 -DNDEBUG` `ruckig-harness` at the
pinned Ruckig commit and running `tools/benchmark.py --native`; the table above used `-O2` before the release
flag change):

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
  --plot docs/media/benchmark.png
```

Native `x86-64` Linux run with Docker (builds a release `-O3 -DNDEBUG` `ruckig-harness`, builds `py`, builds
fresh Rattle binaries into `build/bench-bins` when Rattle is present without touching `BIN_DIR`, writes
`build/benchmark-native.json`, `build/benchmark-native.md`, and updates `docs/media/benchmark.png`):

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
