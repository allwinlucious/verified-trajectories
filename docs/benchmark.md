# Speed benchmark: verified Rattle binaries vs. Ruckig

> **Local emulated numbers.** The solver-only and end-to-end numbers below (and `docs/media/benchmark.png`)
> were collected on an Apple Silicon Mac (`Apple M5`, `Darwin arm64`) inside Docker: the four verified Rattle
> binaries on this branch (`velocity`, `position`, `scurve`, `position_jerk`) are `x86-64` Linux executables
> running under x86-64 emulation, while the Ruckig C++ harness ran natively on `aarch64`. Raw measurements and
> binary SHA-256 digests are in [`benchmark-local.json`](benchmark-local.json). Native `x86-64` solver-only
> numbers are pending a rebuild and rerun on an `x86-64` Linux host via [`jobs/bench_job.sh`](../jobs/bench_job.sh)
> (or `tools/benchmark.py --native`); update this page in the same commit as the regenerated figure.

## Headline: solver-only speed (in-process, no I/O)

- **Host:** `Apple M5` (`Darwin 25.6.0 arm64`), Docker Linux `aarch64` container (Rattle under `x86-64`
  emulation; Ruckig native `aarch64`), `-n 20000 --seed 1 --runs 5 --reps 50`.
- **Ruckig harness:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), built with
  `g++ -std=c++17 -O2` at Ruckig commit `4b30fdc917360740092b6a07baa263876d9ba15d` (sha256 `ff7f9b376fed…`).
- **Verified Rattle binaries** (built from this branch's `rattle/`, full hashes in
  [`benchmark-local.json`](benchmark-local.json)): `velocity` `c4cb3a3ead3a`, `position` `45b41aa9060d`,
  `scurve` `6a089bf9babf`, `position_jerk` `182ce3872a72` (`brake` is on `main` and skipped on this branch).

| Phase | Cases | Calls/run | Rattle solver [ns/call] (min–max) | Ruckig solver [ns/call] (min–max) | Ratio (Rattle / Ruckig) |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 4,053,950 | 5.2 (5.2–5.3) | 32.9 (32.6–33.0) | 0.16× |
| Velocity (acc-limited) (both solved) | 53,915 | 2,695,750 | 5.3 (5.3–5.5) | 32.1 (31.9–32.8) | 0.17× |
| Position (acc-limited) | 20,063 | 1,003,150 | 7.5 (7.4–7.7) | 60.1 (59.3–61.6) | 0.13× |
| Velocity (jerk-limited) | 20,063 | 1,003,150 | 16.3 (16.1–17.4) | 59.5 (58.6–60.7) | 0.27× |
| Position (7-phase) | 20,090 | 1,004,500 | 33.5 (33.4–36.0) | 125.6 (125.1–158.6) | 0.27× |

With text I/O removed from the timed loop on both sides, the four verified Phase 1 closed-form solvers take
**5.2–33.5 ns/call** even under `x86-64` emulation, compared with **32.1–125.6 ns/call** for native `aarch64`
`ruckig::Ruckig<1>::calculate` (**0.13×–0.27×**, including **0.17×** on the 53,915 velocity cases both
programs solve). Both sides solve the same cases (the `position` checksums over 10×2,063 calls agree to all
16 printed digits), though Ruckig is a general arbitrary-state solver that populates a `Trajectory<1>` object,
whereas these four verified functions compute the specialized Phase 1 closed-form profiles directly.

![Two-panel bar chart comparing verified Rattle binaries against Ruckig on local emulated Apple Silicon: top panel shows solver-only in-process time in ns/call; bottom panel shows text-I/O-dominated end-to-end CLI time in us/case with startup stacked](media/benchmark.png)

## Secondary: end-to-end CLI throughput (text-I/O dominated)

End-to-end CLI runs spend **95%–99%** of their time in ASCII text parsing, formatting, and (under emulation)
process startup rather than inside the trajectory solver: compare **5–126 ns/call** above with
**1,550–2,580 ns/case** below. These ratios therefore compare CLI text I/O and startup, not solver compute.

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 1.55 (1.54–1.57) | 2.58 (2.50–2.62) | 1.31 / 2.57 | 0.004 | 1.55 / 2.58 | 0.60× / 0.51× |
| Velocity (acc-limited) (both solved) | 53,915 | 1.77 (1.76–2.08) | 2.58 (2.56–3.07) | 1.41 / 2.57 | 0.006 | 1.77 / 2.57 | 0.69× / 0.55× |
| Position (acc-limited) | 20,063 | 2.49 (2.46–2.53) | 2.19 (2.14–2.21) | 1.49 / 2.17 | 0.013 | 2.47 / 2.18 | 1.14× / 0.69× |
| Velocity (jerk-limited) | 20,063 | 2.55 (2.46–2.56) | 2.34 (2.22–2.39) | 1.57 / 2.32 | 0.016 | 2.54 / 2.33 | 1.09× / 0.68× |
| Position (7-phase) | 20,090 | 2.58 (2.53–2.59) | 2.49 (2.47–2.51) | 1.64 / 2.46 | 0.013 | 2.56 / 2.47 | 1.04× / 0.67× |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 19.82 (18.59–20.68) | 0.51 (0.41–0.58) | 62,878 / 18,201 | 67,906 / 13,173 | 53,915 |
| Position (acc-limited) | 20.11 (19.65–21.33) | 0.52 (0.43–0.55) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Velocity (jerk-limited) | 19.83 (18.61–21.19) | 0.50 (0.39–0.55) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Position (7-phase) | 18.84 (18.60–19.95) | 0.44 (0.38–0.64) | 20,090 / 0 | 20,090 / 0 | 20,090 |

Under `x86-64` emulation on Apple Silicon, Rattle's empty-input startup is ~19–20 ms (vs. ~0.4–0.5 ms for
native Ruckig), which inflates end-to-end ratios (`0.60×–1.14×` at `-n 20000`: Rattle is slower end to end on
three of four phases); after subtracting empty-input startup it runs at `0.51×–0.69×` end to end.

*(A prior native `x86-64` end-to-end-only run on AMD Ryzen 7 9850X3D before `--time-solver` was added is
archived in [`benchmark-native.json`](benchmark-native.json): 0.70–1.25 µs/case Rattle vs. 2.18–2.49 µs/case
Ruckig end to end, with 0.26–0.27 ms vs. 0.31–0.32 ms startup. Those CLI numbers are likewise text-I/O
dominated and will be superseded once the rebuilt `--time-solver` binaries are run natively on `x86-64`.)*

## Native x86-64 results (pending rebuild and rerun)

_To be filled after rebuilding the binaries with `--time-solver` and running `jobs/bench_job.sh` (or
`python tools/benchmark.py --native ...`) on an `x86-64` Linux host; update this page in the same commit as
the regenerated `docs/media/benchmark.png` and `docs/benchmark-native.json`._

- **Host:** _TBD (CPU, kernel/OS, cores, Python / Docker)_
- **Ruckig commit:** _TBD_
- **Binary SHA-256s:** _TBD_

## Method

For every phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`;
`brake` when present):

1. **Corpus generation:** Generate the phase's corpus with its existing generator (`tests/cases.py`,
   `tests/cases_duration.py`, `tests/pjerk.py`, `tests/brake.py`, `-n 20000 --seed 1`) into local `/tmp`.
2. **Solver-only timing (`--time-solver REPS`, headline):** Both `oracle/ruckig/harness.cpp` and each Rattle
   crate's unverified `src/main.rt` I/O layer read every case into memory first (in Ruckig, pre-building
   `InputParameter<1>`), then time only the solver calls (`otg.calculate` vs. `motion::run_case`) with a
   monotonic clock (`std::chrono::steady_clock` vs. `std::time::Instant`) over `REPS` outer passes across the
   corpus (default `REPS = 50`, >1M calls/run). Each call's duration/status is summed into a printed checksum
   (and written to a `volatile` sink in C++) so the compiler cannot eliminate the calls; linear scaling with
   `REPS` was verified at `REPS = 10` vs. `REPS = 50` on Ruckig and all four Rattle binaries. Run 1 warm-up +
   **5 alternating runs**, verifying `cases` and `calls == cases * REPS` on every run.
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

- **Emulation asymmetry (current numbers):** On Apple Silicon, Rattle runs `x86-64` binaries under emulation
  while Ruckig runs natively on `aarch64`. This penalizes Rattle in both the solver-only loop and startup;
  native `x86-64` runs put both programs on the same ISA.
- **Scope of work per solver call:** Ruckig solves general arbitrary initial/final states and populates a
  full `Trajectory<1>` object on every `calculate` call (its `--time-solver` mode omits `at_time` sampling and
  `InputParameter` construction from the timed loop). Each Rattle crate solves its specialized Phase 1
  closed-form problem directly and returns its compact profile struct.
- **End-to-end CLI vs. `cat`:** Subtracting `cat` removes only `cat`'s own process start and raw byte I/O
  (~0.004–0.016 µs/case) — **not** each solver's own startup and **not** ASCII float parsing/formatting.
- **Unequal work on velocity:** On the full 81,079-case `velocity` corpus, Rattle rejects 18,201 infeasible
  `with_duration` cases and Ruckig errors on 13,173 cases above its 7,000 s limit. The 53,915-case
  `Velocity (acc-limited) (both solved)` row compares both solvers on the exact intersection both solve.

## Reproducing

Quick local run (`-n 2000`) in Docker from a fresh clone (using binaries in `build/` that support
`--time-solver`, or mount another directory with `-v /path/to/bins:/bins:ro`):

```bash
mkdir -p build && docker compose -p verified-trajectories build ruckig py
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \
  > build/ruckig-harness && chmod +x build/ruckig-harness
docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \
  --ruckig build/ruckig-harness --bin-dir build -n 2000
```

Native `x86-64` Linux run with Docker (builds `ruckig` and `py`, builds and installs Rattle binaries inside
the `rattle` container when present, writes `build/benchmark-native.json`, `build/benchmark-native.md`, and
updates `docs/media/benchmark.png`):

```bash
jobs/bench_job.sh
```

Native `x86-64` Linux run without Docker (building a static `ruckig-harness` directly at the pinned Ruckig
commit, then invoking `tools/benchmark.py --native`):

```bash
git clone -q https://github.com/pantor/ruckig /tmp/ruckig \
  && git -C /tmp/ruckig checkout -q 4b30fdc917360740092b6a07baa263876d9ba15d
g++ -std=c++17 -O2 -static -I /tmp/ruckig/include -o "$PWD/ruckig-harness" \
  oracle/ruckig/harness.cpp $(ls /tmp/ruckig/src/ruckig/*.cpp | grep -v cloud_client)
python tools/benchmark.py --native \
  --ruckig "$PWD/ruckig-harness" \
  --bin-dir "$PWD/bins" \
  -n 20000 --seed 1 --runs 5 --reps 50 \
  --json docs/benchmark-native.json \
  --plot docs/media/benchmark.png
```

See [`tools/benchmark.py`](../tools/benchmark.py) for all options (`--velocity`, `--position`, `--scurve`,
`--position-jerk`, `--brake`, `--runs`, `--reps`, `--native`, `--json`, `--plot`).
