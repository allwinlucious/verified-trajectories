# Using the library

[`rattle/motion`](../rattle/motion/) is one library over the proved solvers, for one joint: `plan` a motion, then
`sample` it at any time. It picks the solver that fits the input. A state is (position, velocity, acceleration).
Leave out `j_max` for no jerk limit, or pass `control="velocity"` to reach a target velocity instead. Inputs with no
answer raise `motion.InvalidInput` or `motion.TrajectoryDuration` (in C, a status code).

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

## What is proved

**No theorem says that the sampled motion stays within the limits or ends on the target.** What is proved: `plan`
answers as the solver for that input does, under that solver's proved contract, and `sample` returns the exact state
of the planned phases, rounded toward zero. The tests check the limits and the end state at about a hundred times of
each motion they plan, and a test is not a proof. The [spec](../spec/library-and-online-loop.md#the-first-version)
lists what differs from the full library design. There is no control loop yet.

## What no proof covers

Using the library adds things that you have to trust on top of the [proofs](../README.md#what-you-have-to-trust):

- the step that joins the proved crates into `libmotion.so` (`rattle_join`)
- the hand-written [header](../include/motion.h) and [Python wrapper](../python/motion/__init__.py), and the Rust
  declarations that a Rust caller writes
- the pointers and structs that a caller passes in
- the reading of each solver's phases that `sample` relies on (above)
