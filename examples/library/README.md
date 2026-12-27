# The library from Python, C++ and Rust

Not a robot: short programs that call the [`motion` library](../../docs/library.md).

## Short examples

One subject each. Python and C++ print the same numbers, except for the words of the errors.

| | What it shows | Python | C++ | Prints | The motion |
|---|---|---|---|---|---|
| 01 | One joint to a position | [py](01_position.py) | [C++](01_position.cpp) | [out](output/01_position.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/01_position-dark.svg"><img src="media/01_position-light.svg" width="260" alt="One joint to a position: the motion"></picture> |
| 02 | The same, one state per control cycle | [py](02_cycle.py) | [C++](02_cycle.cpp) | [out](output/02_cycle.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/02_cycle-dark.svg"><img src="media/02_cycle-light.svg" width="260" alt="The same, one state per control cycle: the motion"></picture> |
| 03 | A new target while the joint moves | [py](03_new_target.py) | [C++](03_new_target.cpp) | [out](output/03_new_target.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/03_new_target-dark.svg"><img src="media/03_new_target-light.svg" width="260" alt="A new target while the joint moves: the motion"></picture> |
| 04 | Several joints that arrive together, and on a straight line | [py](04_together.py) | [C++](04_together.cpp) | [out](output/04_together.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/04_together-dark.svg"><img src="media/04_together-light.svg" width="260" alt="Several joints that arrive together, and on a straight line: the motion"></picture> |
| 05 | Velocity control | [py](05_velocity.py) | [C++](05_velocity.cpp) | [out](output/05_velocity.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/05_velocity-dark.svg"><img src="media/05_velocity-light.svg" width="260" alt="Velocity control: the motion"></picture> |
| 06 | Stop | [py](06_stop.py) | [C++](06_stop.cpp) | [out](output/06_stop.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/06_stop-dark.svg"><img src="media/06_stop-light.svg" width="260" alt="Stop: the motion"></picture> |
| 07 | A minimum duration and whole control cycles | [py](07_duration.py) | [C++](07_duration.cpp) | [out](output/07_duration.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/07_duration-dark.svg"><img src="media/07_duration-light.svg" width="260" alt="A minimum duration and whole control cycles: the motion"></picture> |
| 08 | A limit per direction, no jerk limit, a start outside the limits | [py](08_limits.py) | [C++](08_limits.cpp) | [out](output/08_limits.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/08_limits-dark.svg"><img src="media/08_limits-light.svg" width="260" alt="A limit per direction, no jerk limit, a start outside the limits: the motion"></picture> |
| 09 | How far a motion goes, when it is at a position | [py](09_questions.py) | [C++](09_questions.cpp) | [out](output/09_questions.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/09_questions-dark.svg"><img src="media/09_questions-light.svg" width="260" alt="How far a motion goes, when it is at a position: the motion"></picture> |
| 10 | What an error says | [py](10_errors.py) | [C++](10_errors.cpp) | [out](output/10_errors.txt), [C++](output/10_errors.cpp.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/10_errors-dark.svg"><img src="media/10_errors-light.svg" width="260" alt="What an error says: the motion"></picture> |
| 11 | Vectors of Eigen or of your own type (C++) |  | [C++](11_vectors.cpp) | [out](output/11_vectors.txt) | <picture><source media="(prefers-color-scheme: dark)" srcset="media/11_vectors-dark.svg"><img src="media/11_vectors-light.svg" width="260" alt="Vectors of Eigen or of your own type (C++): the motion"></picture> |

To run one with the [installed packages](../../docs/install.md):

```sh
python3 01_position.py
g++ -std=c++17 01_position.cpp -lmotion && ./a.out   # 11_vectors.cpp needs Eigen too: -I/usr/include/eigen3
```

From a checkout with the [library built](../../docs/library.md#build-it), at the root of the repository:

```sh
PYTHONPATH=python python3 examples/library/01_position.py
g++ -std=c++17 -Iinclude examples/library/01_position.cpp -Lbuild -lmotion -Wl,-rpath,$PWD/build && ./a.out
```

The pictures are drawn by [`draw.py`](draw.py) from what the library returns to the examples.

## Longer programs, in Python, C++ and Rust

These show that the three languages get the same numbers.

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

[`run.sh`](run.sh) builds and runs every program. It compares what the short examples print with [`output/`](output/), and [`check_output.py`](check_output.py) compares the three languages of the longer ones. It also checks the headers from C99, the structs that the Rust programs declare against the headers, and that the library refuses changed floating-point settings.

## What is only simulated

No robot and no motor: a control loop takes the state it has just computed as the state of the next cycle, where a real one would send it to a robot. What is proved of the library's answers is in [its documentation](../../docs/library.md).
