# Speed benchmark: verified Rattle binaries vs. Ruckig

> **Emulated local numbers.** The filled numbers and figure below were collected on an Apple Silicon Mac
> (`Apple M5`, `Darwin arm64`) inside Docker: the verified Rattle binaries are `x86-64` Linux executables
> running under x86-64 emulation, while the Ruckig C++ harness ran natively on `aarch64`. The
> [native x86-64 section](#native-x86-64-results-pending-rerun) is ready for a native Linux rerun using
> [`jobs/bench_job.sh`](../jobs/bench_job.sh) or `tools/benchmark.py --native`; update this page in the same
> commit as `docs/media/benchmark.png`.

## Method

For every phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`,
`brake`):

1. **Corpus generation:** Generate the phase's corpus with its existing generator (`tests/cases.py`,
   `tests/cases_duration.py`, `tests/pjerk.py`, `tests/brake.py`, `-n 20000 --seed 1`) into a case file in
   container-local `/tmp`.
2. **Startup on empty input:** Run one untimed warm-up pass and **5 alternating runs** of each solver on a
   0-byte input file, verifying exit code 0 and 0 output rows. Report each program's median startup [ms] and
   min–max spread on its own, and subtract `startup_median / cases` from end-to-end per-case time.
3. **End-to-end corpus timing:** Run one untimed warm-up pass and **5 alternating runs** of the verified
   binary, the Ruckig harness ([`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), Ruckig commit
   `4b30fdc917360740092b6a07baa263876d9ba15d`, built with `g++ -std=c++17 -O2`), and a plain `cat`
   pass-through on the exact same case file with stdin and stdout redirected to files. Fail immediately if
   any run exits non-zero or prints a different number of rows than input cases.
4. **Unequal-work check and both-solved subset:** Parse every output row's status (`ok`/`none` for Rattle;
   integer result `>= 0` vs. `< 0` for Ruckig), fail if either program solves 0 cases, print each program's
   ok and rejected counts, and whenever either program rejects any case, time a second run on only the
   intersection of cases both programs solve.
5. **Traceability:** Record the SHA-256 of the Ruckig harness and every verified binary in the JSON output
   (`--json`).

## Native x86-64 results (pending rerun)

_To be filled after running `jobs/bench_job.sh` (or `python tools/benchmark.py --native ...`) on an x86-64
Linux host and committing the regenerated `docs/media/benchmark.png` together with this section._

- **Host:** _TBD (CPU, kernel/OS, cores, Python / Docker)_
- **Ruckig commit:** _TBD_
- **Binary SHA-256s:** _TBD (from `benchmark-native.json`)_

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Velocity (acc-limited) (both solved) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Position (acc-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Velocity (jerk-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Position (7-phase) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Braking (optimal stop) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Position (acc-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Velocity (jerk-limited) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Position (7-phase) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |
| Braking (optimal stop) | _TBD_ | _TBD_ | _TBD_ | _TBD_ | _TBD_ |

## Local emulated results

- **Host:** `Apple M5` (`Darwin 25.6.0 arm64`), Docker Linux `aarch64` container with x86-64 emulation for
  Rattle and native `aarch64` for Ruckig (`-n 20000 --seed 1 --runs 5`).
- **Ruckig commit:** `4b30fdc917360740092b6a07baa263876d9ba15d` (`ruckig-harness` sha256 `6e7cc19df4fb…`).
- **Rattle binary sha256 prefixes:** `velocity` `bc48be979c80`, `position` `f4188d47b975`, `scurve`
  `96eec67f5ac2`, `position_jerk` `cacbae93c6bf`, `brake` `c28f637ce88c`.

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 1.61 (1.58–1.91) | 2.70 (2.58–2.91) | 1.38 / 2.69 | 0.005 | 1.60 / 2.70 | 0.60× / 0.51× |
| Velocity (acc-limited) (both solved) | 53,915 | 1.77 (1.76–1.82) | 2.64 (2.60–2.71) | 1.42 / 2.63 | 0.008 | 1.76 / 2.63 | 0.67× / 0.54× |
| Position (acc-limited) | 20,063 | 2.53 (2.52–2.65) | 2.21 (2.17–2.27) | 1.54 / 2.18 | 0.017 | 2.51 / 2.19 | 1.14× / 0.70× |
| Velocity (jerk-limited) | 20,063 | 2.62 (2.55–2.79) | 2.46 (2.35–2.50) | 1.58 / 2.43 | 0.018 | 2.60 / 2.44 | 1.06× / 0.65× |
| Position (7-phase) | 20,090 | 2.96 (2.78–3.42) | 2.77 (2.65–3.10) | 1.89 / 2.74 | 0.021 | 2.94 / 2.75 | 1.07× / 0.69× |
| Braking (optimal stop) | 20,000 | 3.66 (3.44–4.56) | 2.76 (2.70–3.10) | 2.53 / 2.72 | 0.021 | 3.64 / 2.73 | 1.33× / 0.93× |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 18.85 (18.55–19.69) | 0.47 (0.41–0.49) | 62,878 / 18,201 | 67,906 / 13,173 | 53,915 |
| Position (acc-limited) | 19.88 (19.20–23.87) | 0.51 (0.49–1.13) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Velocity (jerk-limited) | 20.88 (20.38–21.08) | 0.57 (0.54–0.65) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Position (7-phase) | 21.49 (20.89–23.37) | 0.59 (0.53–0.94) | 20,090 / 0 | 20,090 / 0 | 20,090 |
| Braking (optimal stop) | 22.55 (21.09–25.37) | 0.74 (0.59–1.03) | 20,000 / 0 | 20,000 / 0 | 20,000 |

Once empty-input startup (~19–23 ms for emulated Rattle vs. 0.5–0.7 ms for native Ruckig) is separated out,
Rattle's per-case time is 0.51×–0.93× of Ruckig across all five phases (including 0.54× on the 53,915
velocity cases both programs solve), even under x86-64 emulation.

![Grouped bar chart comparing median time per case of verified Rattle binaries against Ruckig across five phases plus the velocity both-solved subset, with solid per-case minus startup bars, pale startup caps, and min-max whiskers](media/benchmark.png)

## Caveats

- **Emulation asymmetry and startup:** On Apple Silicon, Rattle binaries are static-pie `x86-64` executables
  emulated on `arm64`, whereas `ruckig-harness` runs natively on `arm64`. Under emulation, Rattle takes
  ~19–23 ms just to start on empty input (vs. ~0.5–0.7 ms for Ruckig), adding ~0.9–1.1 µs/case at 20,000
  cases and ~9–11 µs/case at 2,000 cases. End-to-end ratios therefore depend strongly on corpus size
  (e.g., `-n 2000` shows higher end-to-end ratios than `-n 20000`), which is why empty-input startup is
  timed separately and subtracted in the `Minus startup` column.
- **What `cat` does and does not remove:** Subtracting `cat` removes only `cat`'s own process start and raw
  byte I/O (~0.005–0.021 µs/case) — **not** each solver's own startup, and **not** ASCII float parsing or
  formatting (`std::istringstream` + `std::printf` in C++ vs. `split_whitespace` / `parse::<f64>()` +
  `println!` in Rattle). Both `Est. minus cat` and `Minus startup` therefore remain estimates of CLI
  throughput rather than isolated in-process function-call latency.
- **Unequal work on the full velocity corpus:** In `velocity`, Rattle rejects 18,201 infeasible
  `with_duration` requests (`none`) while Ruckig returns an error code on 13,173 cases (mostly above its
  7,000 s duration limit). The second run (`Velocity (acc-limited) (both solved)`, 53,915 cases) restricts
  both programs to the exact intersection where both return a valid trajectory; all other four phases had 0
  rejections from either program.
- **Scope of work per solved case:** Ruckig is a general arbitrary-state solver and its harness also
  evaluates `trajectory.at_time` at midpoint and end. The Rattle binaries evaluate closed-form 1-DoF Phase 1
  formulas directly and print the diagnostic end state.

## Reproducing

Quick local run (`-n 2000`) from a fresh clone, using prebuilt binaries in `build/` (or mount another
directory with `-v /path/to/bins:/bins:ro`):

```bash
mkdir -p build && docker compose -p verified-trajectories build ruckig py
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \
  > build/ruckig-harness && chmod +x build/ruckig-harness
docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \
  --ruckig build/ruckig-harness --bin-dir build -n 2000
```

Native x86-64 Linux run with Docker (builds `ruckig` and `py`, builds and installs Rattle binaries inside
the `rattle` container when present, writes `build/benchmark-native.json`, `build/benchmark-native.md`, and
updates `docs/media/benchmark.png`):

```bash
jobs/bench_job.sh
```

Native x86-64 Linux run without Docker (using prebuilt binaries and Python 3.12+; relative or absolute paths
are resolved automatically):

```bash
python tools/benchmark.py --native \
  --ruckig /abs/path/to/ruckig-harness \
  --bin-dir /abs/path/to/bins \
  -n 20000 --seed 1 --runs 5 \
  --json build/benchmark-native.json \
  --plot docs/media/benchmark.png
```

See [`tools/benchmark.py`](../tools/benchmark.py) for all options (`--velocity`, `--position`, `--scurve`,
`--position-jerk`, `--brake`, `--runs`, `--native`, `--json`, `--plot`).
