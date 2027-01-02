# Motion 0.1.0

This first release plans a move from a joint’s current position, speed and acceleration to a target position or speed.
Set limits on speed and acceleration and, optionally, jerk. Joints can move independently, finish together or follow
a straight line in joint space. You can sample the motion, ask for its extrema or first crossing of a position or speed,
change the target during a control loop, or request a protective stop.

## Install

The binaries require x86-64-v3 Linux and glibc 2.34 or newer. Use the default floating-point settings.
Follow the [install guide](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/install.md) to check the downloads against `SHA256SUMS`.
Unpack the archive for C, C++17 or Rust through the C interface. For Python 3.9 or newer, install the wheel
with pip 20.3 or newer in a virtual environment. The [examples](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/examples/library/README.md) start with a single move.
The [license](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/LICENSE) allows noncommercial use. [Commercial use](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/COMMERCIAL.md) requires a paid license.

## Guarantees

For a successful plan the proofs cover the limits, arrival and least time under the [specification](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/spec/motion.md),
including its tolerances and the conditions on competing motions. A return from outside the limits and the move
that follows have separate guarantees. Their sum need not be shortest. A sample gives the exact state of the
stored motion with each component rounded once toward zero.

Tests check the language bindings, detection of changed floating-point settings and how often the planner
finds an answer. In general a refusal leaves open whether a move exists. The [proof boundary](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/trust.md)
also matters for the compiler and binary. There is no guaranteed time per call.

## Speed

With a jerk limit, seven joints moving to rest took 1.49 µs at the median against Ruckig’s 2.94 µs.
The following are examples where Motion took longer, in median microseconds per call.

| Call with a jerk limit unless stated | Motion | Ruckig |
|---|---:|---:|
| Two joints moving to rest | 0.72 | 0.57 |
| Two joints from rest to rest, limits per direction | 0.94 | 0.45 |
| Two joints from rest to rest, no jerk limit | 0.22 | 0.14 |
| One joint starting outside its limits | 0.51 | 0.09 |
| Replan one joint | 0.37 | 0.13 |
| Follow seven joints for one cycle | 0.38 | 0.081 |
| Sample seven joints | 0.25 | 0.03 |
| Stop one joint | 0.12 | 0.05 |
| Position extrema on a stored motion | 23.83 | 0.03 |
| First time at a position | 10.77 | 0.07 |

The [measurements](https://github.com/allwinlucious/verified-trajectories/blob/v0.1.0/docs/performance.md) give the machine, inputs and slowest calls. Query times exclude planning.

## Limits of this release

- There are no intermediate waypoints, obstacle checks or position limits.
- With different limits per direction, the magnitude of each applicable limit, including jerk, must lie in `[10⁻⁶, 10⁹)`.
