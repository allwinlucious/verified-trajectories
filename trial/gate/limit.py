"""The requests of known.py for one joint with their known times, as input of trace: limit.py KIND COUNT SEED."""
import random, sys
sys.path.insert(0, "tests/checks")
kind, count, seed = sys.argv[1], int(sys.argv[2]), sys.argv[3]
sys.argv = sys.argv[:1]
import check_fast as c
rng, planner = random.Random(f"{seed} {kind} 1"), c.Planner("build/t/f_u4.so")
for _ in range(count):
    (x,), time = c.restarted(planner, rng, True, 1, "far" in kind) if kind.startswith("restarted") else c.around(rng, kind, True, 1)
    c.planned(planner, [x])
    if time:
        print(float(time).hex(), *[y.hex() for y in x], x[6].hex(), x[7].hex())
