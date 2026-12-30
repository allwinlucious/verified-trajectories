#!/bin/bash
# reach.sh CASES: whether a joint has a motion in the library's own time that ends within 3/4 of the row, by this program in 113 bits; for the "longer" cases of a file of judge
set -euo pipefail
cd "$(dirname "$0")/../.."; mkdir -p build/judge/q3
sed -E 's/\bdouble\b/Real/g; s/std::(fabs|sqrt|cbrt|ceil|fmax|fmin|copysign|nextafter)\b/wide::\1/g; s/#pragma once/#pragma once\n#include "wide.hpp"/' trial/gate/one.hpp > build/judge/q3/one.hpp
sed 's/0x1p-60/0x1p-90/; s/16 \* U/0x1p-60/' -i build/judge/q3/one.hpp
cat > build/judge/q3/reach.cpp <<'C'
#include <cstdio>
#include "one.hpp"
int main() {
    char what[200]; double t, x[11];
    while (scanf(" %199[^|]| %la", what, &t) == 2) {
        for (double &y : x) if (scanf("%la", &y) != 1) return 1;
        const gate::Ask q{x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], 1 / (Real)x[8], x[9], x[10], 0}; const auto o = gate::read(q, false, ROUNDED); const Real T = t;
        bool can = T * (1 + 0x1p-50) >= o.first && !(T > o.from && T < o.to); Real most = 1e9; for (int g = 0; g < 2; ++g) { const Real v = gate::over(o, gate::furthest(o.side[g], T), T); most = wide::fmin(most, v / o.may(T)); can &= v >= 0; }
        printf("%s: %s (time over the first %.3g, way over %.3g of what counts)\n", what, can ? "YES, a breach" : "no", (double)((T - o.first) / T), (double)most);
    }
}
C
python3 -I - "$1" > build/judge/q3/in.txt <<'P'
import sys
lines = open(sys.argv[1]).read().splitlines()
for i, line in enumerate(lines):
    a = line.split(" | ")
    if len(a) > 3 and ("LONGER" in a[1] or "longer" in a[1]) and line[0] == "1": print(a[0], a[1], "|", float(a[3].split()[1]).hex(), lines[i + 1])
P
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools bash -c 'cd build/judge/q3; for r in false true; do g++ -std=gnu++17 -O2 -DAIM=0.75 -DROUNDED=$r -I. -I../quad reach.cpp -o reach -lquadmath; echo "positions added: $r"; ./reach < in.txt; done'
