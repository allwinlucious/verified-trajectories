# The library from Python, C++ and Rust

Not a robot: short programs that call the [`motion` library](../../docs/library.md), and show that the three languages get the same numbers.

| What it shows | Python | C++ | Rust |
|---|---|---|---|
| One move of 1 m, sampled half a second in | [move.py](move.py) | [move.cpp](move.cpp) | [move.rs](move.rs) |
| A 1 kHz control loop for one joint that brakes on the way | [loop.py](loop.py) | [loop.cpp](loop.cpp) | [loop.rs](loop.rs) |
| The same for three joints | [joints.py](joints.py) | [joints.cpp](joints.cpp), [with motion.hpp](joints_hpp.cpp) | [joints.rs](joints.rs) |
| Why an input is refused, the jerk, how long each joint needs alone | [reasons.py](reasons.py) | | |

[joints_43.c](joints_43.c) runs one control loop for 43 joints in C, in memory for just these.

## Run it

On x86-64 Linux or emulated, [build the shared library](../../docs/library.md#build-it) once, then:

```sh
docker compose -f examples/docker-compose.yml run --rm library examples/library/run.sh
```

## How it works

[`run.sh`](run.sh) builds and runs each program in the three languages, and [`check_output.py`](check_output.py) compares what they print. It also checks the headers from C99, the structs that the Rust programs declare against the headers, and that the library refuses changed floating-point settings.

## What is only simulated

No robot and no motor: a control loop takes the state it has just computed as the state of the next cycle, where a real one would send it to a robot. What is proved of the library's answers is in [its documentation](../../docs/library.md).
