"""What the search says of the times that are known to do: why.py KIND JOINTS COUNT SEED."""
import collections, random, subprocess, sys
sys.path.insert(0, "tests/checks")
kind, n, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
sys.argv = sys.argv[:1]
import check_fast as c
rng, asked = random.Random(f"{seed} {kind} {n}"), []
for _ in range(count):
    joints, time = c.around(rng, kind, True, n)
    asked.append(f"{float(time).hex()} {n}\n" + "".join(" ".join(y.hex() for y in x) + "\n" for x in joints))
said = subprocess.run(["build/judge/gatewhy"], input="".join(asked), capture_output=True, text=True).stdout.splitlines()
bad = [(a, s) for a, s in zip(asked, said) if s.strip()]
print(f"{kind} {n}: {len(bad)} of {count} shut,", collections.Counter(tuple(w for w in ("SOON", "GAP", "WAY") if w in s) for _, s in bad))
for a, s in bad[:6]:
    print("  ", s[:260], "\n     ", " ".join("%.5g" % float.fromhex(w) for w in a.split("\n")[1].split()))
