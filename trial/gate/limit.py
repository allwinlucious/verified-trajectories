"""Every request of a kind of check_fast.py that the search shuts at the known time, as input of trace: limit.py KIND COUNT SEED."""
import random, sys
sys.path.insert(0, "tests/checks")
kind, count, seed = sys.argv[1], int(sys.argv[2]), sys.argv[3]
sys.argv = sys.argv[:1]
import check_fast as c
rng = random.Random(f"{seed} {kind} 1")
for _ in range(count):
    (x,), time = c.around(rng, kind, True, 1)
    print(float(time).hex(), *[y.hex() for y in x], x[6].hex(), x[7].hex())
