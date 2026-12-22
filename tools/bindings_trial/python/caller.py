"""Minimal Python caller and fallback benchmark for the Rattle velocity trial.

Run inside the x86-64 `rattle` container:
    python3 tools/bindings_trial/python/caller.py --lib <joined.so> --velocity <verified binary>
"""

import argparse
import ctypes
import math
import subprocess
import time


class Profile(ctypes.Structure):
    _fields_ = [("a", ctypes.c_double), ("t", ctypes.c_double)]


def load(path):
    lib = ctypes.CDLL(path)
    lib.velocity_fastest.argtypes = [ctypes.c_double] * 4
    lib.velocity_fastest.restype = Profile
    lib.velocity_with_duration.argtypes = [ctypes.c_double] * 5 + [ctypes.POINTER(Profile)]
    lib.velocity_with_duration.restype = ctypes.c_bool
    return lib


def check(lib):
    p = lib.velocity_fastest(0.0, 10.0, 2.0, -2.0)
    assert (p.a, p.t) == (2.0, 5.0), (p.a, p.t)
    q = Profile()
    assert lib.velocity_with_duration(5.0, 0.0, 10.0, 2.0, -2.0, ctypes.byref(q))
    assert (q.a, q.t) == (2.0, 5.0), (q.a, q.t)
    assert not lib.velocity_with_duration(1.0, 0.0, 10.0, 2.0, -2.0, ctypes.byref(q))


def bench_direct(lib, calls):
    f = lib.velocity_fastest
    start = time.perf_counter()
    checksum = 0.0
    for _ in range(calls):
        p = f(0.0, 10.0, 2.0, -2.0)
        checksum += p.t
    elapsed = time.perf_counter() - start
    return elapsed * 1e9 / calls, checksum


def bench_ctypes_overhead(calls):
    """ctypes overhead itself: a plain libc call with double argument and result."""
    libc = ctypes.CDLL(None)
    fabs = libc.fabs
    fabs.argtypes = [ctypes.c_double]
    fabs.restype = ctypes.c_double
    start = time.perf_counter()
    checksum = 0.0
    for _ in range(calls):
        checksum += fabs(-1.0)
    elapsed = time.perf_counter() - start
    return elapsed * 1e9 / calls, checksum


def bench_spawn(binary, calls=20):
    line = b"1 fastest 0 10 2 -2 0\n"
    expected = subprocess.check_output([binary], input=line)
    fields = expected.split()
    if fields[:2] != [b"1", b"ok"] or tuple(map(float, fields[2:])) != (5.0, 2.0, 10.0):
        raise SystemExit(f"unexpected velocity profile or endpoint: {expected!r}")
    start = time.perf_counter()
    for _ in range(calls):
        answer = subprocess.check_output([binary], input=line)
        if answer != expected:
            raise SystemExit(f"unexpected velocity response: {answer!r}")
    elapsed = time.perf_counter() - start
    return elapsed * 1e6 / calls


def bench_pipe(binary, calls=2000):
    proc = subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    assert proc.stdin is not None and proc.stdout is not None
    line = b"1 fastest 0 10 2 -2 0\n"
    start = time.perf_counter()
    checksum = 0.0
    for _ in range(calls):
        proc.stdin.write(line)
        proc.stdin.flush()
        answer = proc.stdout.readline()
        fields = answer.split()
        assert fields[0] == b"1" and fields[1] == b"ok", answer
        checksum += float(fields[2])
    elapsed = time.perf_counter() - start
    proc.stdin.close()
    proc.wait()
    assert proc.returncode == 0
    if checksum != 5.0 * calls:
        raise SystemExit(f"unexpected streaming checksum: {checksum}")
    return elapsed * 1e9 / calls, checksum


def bench_solver(binary, cases=1000, reps=1000):
    """The verified binary's own timed solver loop (no text I/O inside the timed region)."""
    line = b"1 fastest 0 10 2 -2 0\n"
    out = subprocess.run(
        [binary, "--time-solver", str(reps)],
        input=line * cases,
        stdout=subprocess.PIPE,
        check=True,
    )
    words = out.stdout.decode().split()
    calls = cases * reps
    if len(words) != 5 or words[0] != "solver_time":
        raise SystemExit(f"unexpected solver output: {out.stdout!r}")
    try:
        stats = dict(word.split("=", 1) for word in words[1:])
        seconds = float(stats["seconds"])
        reported = int(stats["cases"]), int(stats["calls"]), float(stats["checksum"])
    except (KeyError, ValueError) as exc:
        raise SystemExit(f"malformed solver timing: {out.stdout!r}") from exc
    if reported != (cases, calls, 5.0 * calls) or not 0 <= seconds < math.inf:
        raise SystemExit(f"inconsistent solver timing: {out.stdout!r}")
    return seconds * 1e9 / calls


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lib", required=True)
    parser.add_argument("--velocity", required=True)
    parser.add_argument("--calls", type=int, default=200000)
    args = parser.parse_args()

    lib = load(args.lib)
    check(lib)

    ns_direct, checksum = bench_direct(lib, args.calls)
    print(f"python_ctypes calls={args.calls} ns_per_call={ns_direct:.3f} checksum={checksum:.1f}")

    ns_overhead, _ = bench_ctypes_overhead(args.calls)
    print(f"python_ctypes_libc_fabs calls={args.calls} ns_per_call={ns_overhead:.3f}")

    us_spawn = bench_spawn(args.velocity)
    print(f"python_pipe_spawn_per_call us_per_call={us_spawn:.3f}")

    ns_pipe, pipe_checksum = bench_pipe(args.velocity)
    print(f"python_pipe_streaming ns_per_call={ns_pipe:.3f} checksum={pipe_checksum:.1f}")

    ns_solver = bench_solver(args.velocity)
    print(f"verified_binary_time_solver ns_per_call={ns_solver:.3f}")


if __name__ == "__main__":
    main()
