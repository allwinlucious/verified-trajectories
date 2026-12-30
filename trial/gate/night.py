"""What build/night/results.txt says so far: for each row, kind and number of joints the requests and the counts."""
import collections, re, sys
total, worst = collections.defaultdict(collections.Counter), {}
for line in open(sys.argv[1] if len(sys.argv) > 1 else "build/night/results.txt"):
    if m := re.match(r"(\w+) (\d+) \| (?!   #)(\D+?)\s+(\d) (.*)", line):
        row, _, kind, n, rest = m.groups()
        for part in rest.split(" | "):
            if p := re.match(r"(.*?) (\d+)(?: \((.*)\))?$", part.strip()):
                total[row, kind, n][p[1]] += int(p[2])
                if p[3]:
                    worst[row, kind, n, p[1]] = max(worst.get((row, kind, n, p[1]), 0), float(p[3]))
for key in sorted(total):
    print(f"{key[0]:9} {key[1]:32} {key[2]}", " | ".join(f"{k} {v}" + (f" ({worst[(*key, k)]:.2g})" if (*key, k) in worst else "") for k, v in sorted(total[key].items())))
