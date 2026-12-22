#!/usr/bin/env python3
"""Measure wall-clock cost per control-loop step of the verified loop binary.

Runs inside the x86-64 rattle container (never on the host). The valid run
executes 1,000,000 iterations. The VERIFIED_LOOP_BAD_INPUT=1 run stops at the
first iteration (read_state + validation), so its median estimates process
startup and can be subtracted for a startup-adjusted per-step figure.
"""
import argparse
import os
import statistics
import subprocess
import time

STEPS = 1_000_000


def timed(binary, runs, bad_input=False):
    env = dict(os.environ)
    if bad_input:
        env["VERIFIED_LOOP_BAD_INPUT"] = "1"
    expected = 1 if bad_input else 0
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        last = subprocess.run([binary], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        elapsed = time.perf_counter() - start
        if last.returncode != expected:
            raise SystemExit(f"run exited {last.returncode}, expected {expected}: {last.stderr!r}")
        if bad_input and last.stdout:
            raise SystemExit("bad-input run sent a result; it should stop before solving")
        if not bad_input:
            final = last.stdout.rstrip().rpartition(b"\n")[2]
            if not final.startswith(f"step={STEPS - 1} ".encode()):
                raise SystemExit(f"expected final step {STEPS - 1}, got {final!r}")
        samples.append(elapsed)
    return samples, last.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--steps", type=int, choices=[STEPS], required=True)
    parser.add_argument("--runs", type=int, default=7)
    args = parser.parse_args()

    good, output = timed(args.binary, args.runs)
    bad, _ = timed(args.binary, args.runs, bad_input=True)

    good_med = statistics.median(good)
    bad_med = statistics.median(bad)
    per_step = good_med / args.steps
    adjusted = (good_med - bad_med) / (args.steps - 1)

    print(f"valid_runs={args.runs} steps={args.steps}")
    print(f"valid_seconds median={good_med:.9f} min={min(good):.9f} max={max(good):.9f}")
    print(f"bad_input_seconds median={bad_med:.9f} min={min(bad):.9f} max={max(bad):.9f}")
    print(f"per_step_ns_including_startup={per_step * 1e9:.3f}")
    print(f"per_step_ns_startup_adjusted={adjusted * 1e9:.3f}")
    print("valid_output:")
    print(output.decode(), end="")


if __name__ == "__main__":
    main()
