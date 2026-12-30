"""The lines of times.sh as a table."""
import re, sys
found = {}
for line in sys.stdin:
    if m := re.match(r"(\S+) (\d .*?)\s+library ([\d.e+-]+) trial ([\d.e+-]+) us", line):
        found.setdefault(m[2].strip(), {"library": float(m[3])})[m[1]] = float(m[4])
for kind, times in found.items():
    print(f"{kind:22}", " ".join(f"{k} {v:.3f}" for k, v in times.items()), f" gain {times['library'] / times[list(times)[-1]]:.1f}")
