#!/usr/bin/env python3
"""Measure wall-clock cost per control-loop step of the verified loop binary.

Runs inside the x86-64 rattle container (never on the host). The valid run
executes `steps` iterations; the VERIFIED_LOOP_BAD_INPUT=1 run stops at the
first iteration (read_state + validation), so its median estimates process
startup and can be subtracted for a startup-adjusted per-step figure.
"""
import argparse
import os
import statistics
import subprocess
import time


def timed(binary, env_extra, runs):
    env = dict(os.environ)
    env.update(env_extra)
    samples = []
    last = None
    for _ in range(runs):
        start = time.perf_counter()
        last = subprocess.run([binary], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        samples.append(time.perf_counter() - start)
    return samples, last


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--runs", type=int, default=7)
    args = parser.parse_args()

    good, good_last = timed(args.binary, {}, args.runs)
    bad, bad_last = timed(args.binary, {"VERIFIED_LOOP_BAD_INPUT": "1"}, args.runs)

    if good_last.returncode != 0:
        raise SystemExit(f"valid run exited {good_last.returncode}: {good_last.stderr!r}")
    if bad_last.returncode != 1:
        raise SystemExit(f"bad-input run exited {bad_last.returncode}, expected 1")
    if bad_last.stdout:
        raise SystemExit("bad-input run sent a result; it should stop before solving")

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
    print(good_last.stdout.decode(), end="")


if __name__ == "__main__":
    main()
