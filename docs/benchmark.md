# Speed benchmark: verified Rattle binaries vs. Ruckig

End-to-end speed comparison of the five verified `x86-64` Rattle binaries (`velocity`, `position`, `scurve`,
`position_jerk`, `brake`) against the Ruckig C++ harness on native `x86-64` Linux. Raw timings, per-run
measurements, and binary SHA-256 digests are recorded in [`benchmark-native.json`](benchmark-native.json).

## Results (native x86-64)

- **Host:** AMD Ryzen 7 9850X3D (16 threads), WSL2 (`Linux 6.6.114.1-microsoft-standard-WSL2`, `x86_64`),
  Python 3.12 (`-n 20000 --seed 1 --runs 5`).
- **Ruckig harness:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), built statically with
  `g++ -std=c++17 -O2 -static` at Ruckig commit `4b30fdc917360740092b6a07baa263876d9ba15d` (sha256
  `2fa9f9f59826…`).
- **Verified Rattle binaries** (static-pie `x86-64`, full hashes in
  [`benchmark-native.json`](benchmark-native.json)): `velocity` `bc48be979c80`, `position` `f4188d47b975`,
  `scurve` `96eec67f5ac2`, `position_jerk` `cacbae93c6bf`, `brake` `c28f637ce88c`.

| Phase | Cases | Rattle end-to-end [µs/case] (min–max) | Ruckig end-to-end [µs/case] (min–max) | Minus startup (Rattle / Ruckig) | Pass-through `cat` [µs/case] | Est. minus `cat` (Rattle / Ruckig) | Ratio (end-to-end / minus startup) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 0.70 (0.70–0.72) | 2.49 (2.43–2.49) | 0.70 / 2.48 | 0.023 | 0.68 / 2.47 | 0.28× / 0.28× |
| Velocity (acc-limited) (both solved) | 53,915 | 0.77 (0.76–0.78) | 2.44 (2.40–2.47) | 0.76 / 2.43 | 0.026 | 0.74 / 2.41 | 0.31× / 0.31× |
| Position (acc-limited) | 20,063 | 0.80 (0.79–0.80) | 2.18 (2.13–2.19) | 0.79 / 2.16 | 0.036 | 0.77 / 2.14 | 0.37× / 0.37× |
| Velocity (jerk-limited) | 20,063 | 0.80 (0.80–0.81) | 2.32 (2.29–2.32) | 0.79 / 2.30 | 0.038 | 0.76 / 2.28 | 0.35× / 0.34× |
| Position (7-phase) | 20,090 | 0.90 (0.89–0.94) | 2.48 (2.44–2.50) | 0.88 / 2.46 | 0.042 | 0.85 / 2.44 | 0.36× / 0.36× |
| Braking (optimal stop) | 20,000 | 1.25 (1.23–1.26) | 2.42 (2.39–2.46) | 1.23 / 2.40 | 0.043 | 1.20 / 2.38 | 0.51× / 0.51× |

| Phase | Rattle startup [ms] (min–max) | Ruckig startup [ms] (min–max) | Rattle ok / rejected | Ruckig ok / rejected | Both solve |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 0.27 (0.26–0.27) | 0.32 (0.31–0.35) | 62,878 / 18,201 | 67,906 / 13,173 | 53,915 |
| Position (acc-limited) | 0.26 (0.26–0.29) | 0.32 (0.31–0.32) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Velocity (jerk-limited) | 0.26 (0.25–0.33) | 0.31 (0.30–0.32) | 20,063 / 0 | 20,063 / 0 | 20,063 |
| Position (7-phase) | 0.26 (0.25–0.27) | 0.31 (0.31–0.32) | 20,090 / 0 | 20,090 / 0 | 20,090 |
| Braking (optimal stop) | 0.27 (0.27–0.29) | 0.32 (0.32–0.34) | 20,000 / 0 | 20,000 / 0 | 20,000 |

![Grouped bar chart comparing median time per case of verified Rattle binaries against Ruckig on native x86-64 across five phases plus the velocity both-solved subset, with min-max whiskers](media/benchmark.png)

On native `x86-64`, all five verified Rattle binaries finish the end-to-end CLI workload in **0.70–1.25 µs/case**
versus **2.18–2.49 µs/case** for the Ruckig harness (**0.28×–0.51×**, i.e., **1.9×–3.5× faster** end to end,
and **0.31×** / **3.2× faster** on the 53,915 velocity cases both programs solve). Empty-input startup is
comparable and small for both (**0.26–0.27 ms** for Rattle vs. **0.31–0.32 ms** for Ruckig, about
0.01 µs/case across 20,000 cases), so end-to-end and startup-subtracted ratios are virtually identical.

*Note on emulated Apple Silicon runs:* When the same `x86-64` binaries are run under emulation on Apple Silicon
(Docker Linux `aarch64` container on Apple M5) against a native `aarch64` Ruckig build, Rattle incurs ~19–23 ms
of emulation startup per process (vs. ~0.5–0.7 ms for native Ruckig), which inflates small-corpus end-to-end
ratios (`-n 2000`); after subtracting empty-input startup, Rattle still runs at 0.51×–0.93× of native Ruckig
across the five phases.

## Method

For every phase that has a verified Rattle binary (`velocity`, `position`, `scurve`, `position_jerk`, `brake`):

1. **Corpus generation:** Generate the phase's corpus with its existing generator (`tests/cases.py`,
   `tests/cases_duration.py`, `tests/pjerk.py`, `tests/brake.py`, `-n 20000 --seed 1`) into a case file in
   local `/tmp`.
2. **Startup on empty input:** Run one untimed warm-up pass and **5 alternating runs** of each solver on a
   0-byte input file, verifying exit code 0 and 0 output rows. Report each program's median startup [ms] and
   min–max spread on its own, and subtract `startup_median / cases` from end-to-end per-case time.
3. **End-to-end corpus timing:** Run one untimed warm-up pass and **5 alternating runs** of the verified
   binary, the Ruckig harness, and a plain `cat` pass-through on the exact same case file with stdin and stdout
   redirected to files. Fail immediately if any run exits non-zero or prints a different number of rows than
   input cases.
4. **Unequal-work check and both-solved subset:** Parse every output row's status (`ok`/`none` for Rattle;
   integer result `>= 0` vs. `< 0` for Ruckig), fail if either program solves 0 cases, print each program's
   ok and rejected counts, and whenever either program rejects any case, time a second run on only the
   intersection of cases both programs solve.
5. **Traceability:** Record the SHA-256 of the Ruckig harness and every verified binary in the JSON output
   (`--json`).

## What is measured — and what is not

- **Measured (end-to-end CLI throughput):** Both programs read ASCII floating-point inputs from stdin, solve
  each case, and format ASCII floating-point outputs to stdout (`std::istringstream` + `std::printf` in the
  C++ harness; Rust `split_whitespace` / `parse::<f64>()` + `println!` in Rattle). Subtracting `cat` removes
  only `cat`'s own start and raw byte I/O (~0.023–0.043 µs/case), **not** decimal string parsing or formatting
  (which are a large share of a 1–2 µs/case runtime).
- **Not measured (in-process single-call latency):** This benchmark does not isolate an in-process C/Rust
  function call without text I/O, so the numbers above should not be read as pure solver compute time.
- **Different work per solved case:** Ruckig is a general arbitrary-state solver, and
  [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp) constructs `ruckig::Ruckig<1>`, builds the full
  `Trajectory<1>`, and samples `trajectory.at_time` at midpoint and end for every case. The Rattle binaries
  evaluate closed-form 1-DoF Phase 1 formulas directly and print the diagnostic end state.
- **Unequal work on the full velocity corpus:** On the full 81,079-case `velocity` corpus, Rattle rejects
  18,201 infeasible `with_duration` requests (`none`) while Ruckig returns an error code on 13,173 cases
  (mostly above its 7,000 s duration limit). The `Velocity (acc-limited) (both solved)` row (53,915 cases)
  restricts both programs to the exact intersection where both produce a trajectory; all other four phases had
  0 rejections from either program.

## Reproducing

Native `x86-64` Linux run without Docker (the command used for the results above, with prebuilt binaries and
Python 3.12+):

```bash
python tools/benchmark.py --native \
  --ruckig "$PWD/ruckig-harness" \
  --bin-dir "$PWD/bins" \
  -n 20000 --seed 1 --runs 5 \
  --json docs/benchmark-native.json \
  --plot docs/media/benchmark.png
```

Native `x86-64` Linux run with Docker (builds `ruckig` and `py`, builds and installs Rattle binaries inside
the `rattle` container when present, writes `build/benchmark-native.json`, `build/benchmark-native.md`, and
updates `docs/media/benchmark.png`):

```bash
jobs/bench_job.sh
```

Quick local run (`-n 2000`) in Docker from a fresh clone, using prebuilt binaries in `build/` (or mount
another directory with `-v /path/to/bins:/bins:ro`):

```bash
mkdir -p build && docker compose -p verified-trajectories build ruckig py
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness \
  > build/ruckig-harness && chmod +x build/ruckig-harness
docker compose -p verified-trajectories run --rm -T py python tools/benchmark.py \
  --ruckig build/ruckig-harness --bin-dir build -n 2000
```

See [`tools/benchmark.py`](../tools/benchmark.py) for all options (`--velocity`, `--position`, `--scurve`,
`--position-jerk`, `--brake`, `--runs`, `--native`, `--json`, `--plot`).
