# Using the library

[`rattle/motion`](../rattle/motion/) is one library over the proved solvers. For one joint, `plan` a motion, then
`sample` it at any time. For several joints from rest to rest, see [below](#several-joints). It picks the solver that fits the input. A state is (position, velocity, acceleration).
Leave out `j_max` for no jerk limit, or pass `control="velocity"` to reach a target velocity instead. Inputs with no
answer raise `motion.InvalidInput` or `motion.TrajectoryDuration` (in C, a status code).

## Install it

[Installing the library](install.md) covers the packaged shared library, header and Python wheel, which need no
Rattle, and their platform limits.

## Build it

Build the shared library once, on x86-64 Linux or emulated. It needs the Rattle compiler
([reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It)).

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
    //motion //ffi:motion_ffi //ffi:motion_shared && install -D -m 755 bazel-bin/ffi/motion_shared ../build/libmotion.so'
```

## Call it

The same move in [Python](../examples/library/move.py), [C++](../examples/library/move.cpp) and
[Rust](../examples/library/move.rs). This builds and runs all three and checks that they print the same numbers,
as CI does:

```sh
docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
```

- **Python:** the package in [`python/motion/`](../python/motion/__init__.py). It loads `MOTION_LIBRARY`, or
  `build/libmotion.so`. For your own script:
  `docker compose run --rm -e PYTHONPATH=python rattle python3 your_script.py`.
- **C and C++:** include [`include/motion.h`](../include/motion.h) and link the shared library.
- **Rust:** the same C interface, with its structs and functions declared by hand, as the example does. Code written
  in Rattle depends on `//motion` instead.

## Several joints

`motion.plan_axes` (in C, `motion_plan_axes`) moves up to 32 joints from rest to rest, all in one duration up to
rounding, and returns one trajectory for each joint:

```python
joints = motion.plan_axes(start=[0, 0.5], target=[1, -0.2], v_max=[2, 2], a_max=[5, 5], j_max=[50, 50])
states = [joint.sample(0.1) for joint in joints]
```

Each joint takes its own way; `line=True` keeps them on the straight line between start and target. Every `j_max` has
to be finite. A joint that has almost nothing to move (at most `1.1e-8 + 2⁻⁴⁸` of the longest distance) may stay
still until it is set on its target; its own `duration` is then 0, so take the largest one.

## What is proved

For every motion that `plan` returns (the `safe` contract of
[`plan`](../rattle/motion/src/plan.rt), spelled out in [`specs.Safe`](../rattle/motion/specs/Lib.antt)), for every time
and for what `sample` returns, rounding included:

- `|a| ≤ a_max` and, in position control, `|v| ≤ v_max`, both with `2·10⁻¹²` of relative room. The velocity bound
  holds until the motion ends; after that the target acceleration is held, so a non-zero `af` carries the velocity on.
- With a jerk limit, the exact acceleration changes no faster than `j_max` until the motion ends.
- The motion ends on the target within the tolerance of the solver that answered. From then on, for `t > 0`, `sample`
  returns the target acceleration; if that is zero, the target velocity; and at rest, in position control, the
  target position.

`plan` answers as the solver for that input does, under that solver's proved contract. So the motion is also proved to be
the fastest, within [that solver's bound](verified-code.md#how-close-to-the-least-time), with one exception. If the
starting state is slightly past `v_max` or `a_max` (by at most `10⁻¹²` relative), `plan` raises that limit before
solving (`Relaxed`, and `Settled` for the settled speed under a jerk limit, in
[`specs`](../rattle/motion/specs/Lib.antt)), so optimality is proved under the raised limit, not the caller's original
one.
`sample` returns the exact state of the planned phases, rounded toward zero. Not covered: there is no control loop yet,
no position limit, and the jerk limit is not stated for the differences of rounded samples. The tests check the limits
and the end state at about a hundred times of each motion they plan, and a test is not a proof. The
[spec](../spec/library-and-online-loop.md#the-first-version) lists what differs from the full library design.

For several joints, [`specs.Axes.Planned`](../rattle/motion/specs/Axes.antt) says the same of every joint, for every
time and sample: `|v|` and `|a|` within their limits with `5·2⁻⁵³` of relative room, the jerk limit, the end on the
target within `1.2e-8 + 2⁻⁴⁷ D` for the longest distance `D`, and the target held from then on. The profiles are those
of [`multi_axis`](../rattle/multi_axis/NOTES.md#what-is-proved), with its proof of the least time, for the distances
`target - start` rounded to binary64. That proof is about these rounded distances, not the exact ones. The C function's
contract, [`AxesCall`](../rattle/ffi/specs/Axes.antt), says that it gives this answer for the first `count` joints,
and zeros after them.

## What no proof covers

Using the library adds things that you have to trust on top of the [proofs](../README.md#what-you-have-to-trust):

- the step that joins the proved crates into `libmotion.so` (`rattle_join`)
- the hand-written [header](../include/motion.h) and [Python wrapper](../python/motion/__init__.py), and the Rust
  declarations that a Rust caller writes
- the pointers and structs that a caller passes in: the contracts of the [C functions](../rattle/ffi/src/lib.rt) say that
  each gives the library's answer, but take it as given that the pointers keep to the rules at the top of the header
- a program's proof verdict: `motion` and `ffi` are libraries whose theorems are checked, and no program's verdict
  covers them
- the caller's floating-point environment, which must stay the default one (round to nearest, subnormals kept, no
  traps), and a processor with fused multiply-add ([platform limits](install.md#platform-limits))

The whole list is in [What you have to trust](trust.md).
