"""Writes a state of the trial with 113-bit numbers in place of plain floats: trial/judge/quad.py STATE FOLDER. The shim beside it has the same plain interface."""
import re
import sys
from pathlib import Path

here, state, folder = Path(__file__).parent, sys.argv[1], Path(sys.argv[2])
folder.mkdir(parents=True, exist_ok=True)
ONE = "fabs sqrt cbrt ceil floor round rint".split()
for name in ("one", "bang"):
    text = re.sub(r"\bdouble\b", "Real", (here / state / f"{name}.hpp").read_text())
    text = re.sub(r"std::(fabs|fmax|fmin|sqrt|cbrt|ceil|floor|copysign|nextafter|round|nearbyint|rint|fma|abs|max|min)\b", r"wide::\1", text)
    (folder / f"{name}.hpp").write_text(text.replace("#pragma once", '#pragma once\n#include "wide.hpp"', 1))
text = (here / "shim.cpp").read_text().replace("    double share[16];", "    Real share[16];").replace("double T = ", "Real T = ")
text = text.replace("1 / g[i].J : 0", "1 / (Real)g[i].J : (Real)0").replace("out[i].t1 = out[i].t2 = 0", "out[i].t1 = 0, out[i].t2 = 0")
text = re.sub(r"(out\[i\]\.\w+(?:\[k\])?) = ([^,;]+)", r"\1 = (double)(\2)", text).replace("return T;", "return (double)T;")
(folder / "shim.cpp").write_text(text)
(folder / "wide.hpp").write_text("#pragma once\n#include <quadmath.h>\ntypedef __float128 Real;\nnamespace wide {\n"
    + "".join(f"inline Real {f}(Real x) {{ return {f}q(x); }}\n" for f in ONE)
    + "inline Real nearbyint(Real x) { return rintq(x); }\ninline Real fma(Real x, Real y, Real z) { return fmaq(x, y, z); }\n"
    + "".join(f"inline Real {f}(Real x, Real y) {{ return {g}q(x, y); }}\n" for f, g in (("fmax", "fmax"), ("fmin", "fmin"), ("max", "fmax"), ("min", "fmin"), ("copysign", "copysign")))
    + "inline Real nextafter(Real x, Real y) { return x + (y > x ? 1 : -1) * fabsq(x) * 0x1p-53Q; }\n}\n")
