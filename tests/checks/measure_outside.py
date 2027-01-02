"""Replay the starts outside the limits from the paired measurement.

    g++ -std=c++17 -O3 -DWITHOUT_RUCKIG -Iinclude tools/library_speed.cpp -Lbuild -lmotion -o build/library_speed
    MOTION_LIBRARY=... LD_LIBRARY_PATH=... python3 tests/checks/measure_outside.py build/library_speed
"""
import json
import subprocess
import sys
from collections import Counter

import check_library_limits as limits
import check_outside as equal
from check_library_limits import motion, require


def read(words):
    p, v, a, end, hi, up, jerk, lo, down = map(float, words)
    return motion.Joint((p, v, a), (end, 0., 0.), hi, up, jerk, v_min=lo or None, a_min=down or None)


def check(line, n):
    status, *words = line.split()
    joints = [read(words[i:i+9]) for i in range(0, len(words), 9)]
    require(len(joints) == n, "wrong size", n)
    narrow = any(q.v_min and not limits.wide_enough(q._asdict()) for q in joints)
    require(int(status) == 0, "unexpected refusal", status, joints)
    own = []
    for q in joints:
        c = q._asdict()
        del c["mode"]
        one = motion.plan(**c)
        if q.v_min:
            limits.check_position_return(c, one)
        else:
            back, _ = equal.least((q.control, *q[:5]))
            require(abs(one.recovery - back) <= 1e-9 * back + 1e-12, "wrong return time", q)
        own.append(one)
    plan = motion.plan_joints(joints) if n > 1 else own
    # Every target is at rest. Each independent motion can wait there until the last arrives.
    time = max(one.duration for one in own)
    for q, one, got in zip(joints, own, plan):
        require(abs(time - got.duration) <= 2**-38 * time + 2**-40, "another duration", q, time, got.duration)
        require(abs(got.recovery - one.recovery) <= 1e-12 * (1 + time), "another way back", q)
        require(got.sample(0)[:2] == q.current[:2], "another start", q)
        end = got.sample(got.duration)
        require(all(abs(a-b) <= 1e-9 * (1 + abs(b)) for a, b in zip(end, q.target)), "wrong target", q, end)
        for k in range(17):
            t = got.recovery + (got.duration - got.recovery) * k / 16
            limits.within(q._asdict(), got.sample(t))
    return narrow


if __name__ == "__main__":
    for kind, jerk in (("outside", "jerk"), ("outside", "nojerk"), ("returning", "jerk")):
        for n in (1, 7):
            args = [sys.argv[1], "starts", kind, str(n), "moving", jerk, "0", "2000", "1"]
            rows = subprocess.check_output(args, text=True).splitlines()
            tally = Counter(check(row, n) for row in rows)
            expected = {1: 249, 7: 1278}[n] if kind == "returning" else 0
            require(len(rows) == 2000 and tally[True] == expected, "different sample", kind, jerk, n, tally)
            print(json.dumps(dict(kind=kind, limits=jerk, joints=n, answered=len(rows), narrow=tally[True])), flush=True)
