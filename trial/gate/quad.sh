#!/bin/bash
# quad.sh: this trial in 113 bits, build/judge/gateq.so, to tell a rounding from an error of the method
set -euo pipefail
cd "$(dirname "$0")/../.."; d=build/judge/q4; mkdir -p $d; cp build/judge/q2/wide.hpp $d/
sed -E 's/\bdouble\b/Real/g; s/std::(fabs|sqrt|cbrt|ceil|fmax|fmin|copysign|nextafter)\b/wide::\1/g; s/#pragma once/#pragma once\n#include "wide.hpp"/' trial/gate/one.hpp > $d/one.hpp
sed -E 's/const double T/const Real T/; s/1 \/ g\[i\].J/1 \/ (Real)g[i].J/; s/a\.([A-Za-z]+)\[k\] = ([^,;]+)/a.\1[k] = (double)(\2)/g; s/a\.(share|v|a|pos) = ([^,;]+)/a.\1 = (double)(\2)/g; s/out\[i\]\.(t1|t2) = ([^,;]+)/out[i].\1 = (double)(\2)/g; s/return T;/return (double)T;/' trial/gate/shim.cpp > $d/shim.cpp
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools g++ -std=gnu++17 -O2 -I$d -Itrial/judge -Iinclude -shared -fPIC $d/shim.cpp -o build/judge/gateq.so -lquadmath
