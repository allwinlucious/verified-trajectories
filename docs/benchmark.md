# Speed benchmark: verified Rattle binaries vs. Ruckig

> **Emulated local numbers.** The measurements below were collected on an Apple Silicon Mac (`Apple M5`,
> `Darwin arm64`) inside Docker: the verified Rattle binaries are `x86-64` Linux executables running under
> x86-64 emulation, while the Ruckig C++ harness ran natively on `aarch64`. Use
> [`jobs/bench_job.sh`](../jobs/bench_job.sh) on an x86-64 Linux host with Docker to replace these with native
> x86-64 numbers (`--native`).

## Method

For each phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`;
`brake` is picked up automatically once its binary exists):

1. Generate the phase's corpus using its existing generator (`tests/cases.py`, `tests/cases_duration.py`,
   `tests/pjerk.py`, `-n 20000 --seed 1`) into a case file in container-local `/tmp`.
2. Run one untimed warm-up pass, then **5 timed runs per program, alternating** the verified binary and the
   Ruckig harness ([`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), Ruckig commit
   `4b30fdc917360740092b6a07baa263876d9ba15d`, built with `g++ -std=c++17 -O2`) on the exact same case file,
   with stdin and stdout redirected to files.
3. Also time a plain `cat` pass-through of the same case file in each round, and report each program's median
   time per case minus `cat`'s median as an **estimate** with raw file I/O subtracted.
4. After every run, check exit status and fail immediately if either program's output row count differs from
   the number of input cases.

## Results (local emulated run)

Host: `Apple M5` (`Darwin 25.6.0 arm64`), Docker Linux `aarch64` container with x86-64 binary emulation for
Rattle. Five alternating runs per phase (`-n 20000 --seed 1`).

| Phase | Cases | Rattle median [µs/case] (min–max) | Ruckig median [µs/case] (min–max) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (Rattle / Ruckig) |
|---|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 1.57 (1.56–1.77) | 2.64 (2.61–2.69) | 0.005 | 1.57 / 2.63 | 0.60× |
| Position (acc-limited) | 20,063 | 2.59 (2.53–2.67) | 2.29 (2.26–2.36) | 0.019 | 2.57 / 2.27 | 1.13× |
| Velocity (jerk-limited) | 20,063 | 2.57 (2.56–2.64) | 2.38 (2.30–2.40) | 0.017 | 2.55 / 2.36 | 1.08× |
| Position (7-phase) | 20,090 | 2.68 (2.65–2.77) | 2.56 (2.45–2.69) | 0.017 | 2.66 / 2.54 | 1.05× |

Even under x86-64 emulation against native `aarch64` Ruckig, all four verified binaries run in the same
1.6–2.7 µs/case end-to-end ballpark as Ruckig (0.60×–1.13×).

![Grouped bar chart comparing median end-to-end time per case of verified Rattle binaries against Ruckig across four phases, with min-max whiskers](media/benchmark.png)

## Caveats

- **Emulation asymmetry (current table and figure):** Rattle binaries are static-pie `x86-64` executables
  emulated on `arm64`, whereas `ruckig-harness` runs natively on `arm64`. Native `x86-64` numbers from
  `jobs/bench_job.sh` will put both programs on the same architecture.
- **End-to-end I/O and text conversion:** Both programs parse ASCII floating-point numbers from stdin and
  format ASCII output (`std::istringstream` + `std::printf` in the C++ harness; Rust `split_whitespace` /
  `parse::<f64>()` + `println!` in Rattle). Subtracting `cat` only removes raw byte I/O and process-spawn
  overhead (~0.005–0.019 µs/case), **not** decimal parsing and formatting, which are a large share of a
  2 µs/case runtime. The subtracted column is therefore an estimate, and this benchmark measures CLI
  throughput rather than isolated in-process function-call latency.
- **Scope of work per case:** Ruckig is a general arbitrary-state solver and its harness also evaluates
  `trajectory.at_time` at midpoint and end (while returning early on velocity cases above its 7,000 s limit).
  The Rattle binaries evaluate closed-form 1-DoF Phase 1 formulas directly and print the diagnostic end state.
- **Process startup amortization:** Each run launches a fresh process. Fixed startup cost is spread across
  81,079 cases for velocity versus ~20,063–20,090 cases for the other three phases.

## Reproducing

Quick local run (`-n 2000`) from the repository root, using prebuilt binaries in `build/` (or mount another
directory with `-v /path/to/bins:/bins:ro`):

```bash
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \
  > build/ruckig-harness && chmod +x build/ruckig-harness
docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \
  --ruckig build/ruckig-harness --bin-dir build -n 2000
```

Native x86-64 Linux run (builds `ruckig` and `py`, uses `build/*-bin` or builds Rattle if present, writes
`build/benchmark-native.json`, `build/benchmark-native.md`, and updates `docs/media/benchmark.png`):

```bash
jobs/bench_job.sh
```

See [`tools/benchmark.py`](../tools/benchmark.py) for all options (`--velocity`, `--position`, `--scurve`,
`--position-jerk`, `--brake`, `--runs`, `--native`, `--json`, `--plot`).
