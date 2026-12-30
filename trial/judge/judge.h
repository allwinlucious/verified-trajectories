#pragma once
#include <cstddef>
struct Given { double p0, v0, a0, pf, vf, af, V, A, J, low, down; };
// t1, t2: the way back into the limits, and pos, v, a the state after it as the trial rounded it. p, z, w: the peaks and the speed of the furthest and
// the least far motion, each in its own direction; share: of the furthest one.
struct Answer { double t1, t2, pos, v, a, p[2], z[2], w[2], share; };
