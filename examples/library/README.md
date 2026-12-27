# The library from Python, C++ and Rust

Not a robot: short programs that call the [`motion` library](../../docs/library.md).

## One subject each

| | What it shows | Python | C++ |
|---|---|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/01-dark.png"><img src="../media/library/01-light.png" width="300" alt="The position rises in an S shape to 1 m in 1.48 s, while the velocity goes up to its limit of 1 m/s, stays there and comes back to 0."></picture> | 1. One joint to a position | [01_one_joint.py](01_one_joint.py) | [01_one_joint.cpp](01_one_joint.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/02-dark.png"><img src="../media/library/02-light.png" width="300" alt="The same position and velocity as dots, one for every 50th control cycle."></picture> | 2. The same, one state per control cycle | [02_control_loop.py](02_control_loop.py) | [02_control_loop.cpp](02_control_loop.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/03-dark.png"><img src="../media/library/03-light.png" width="300" alt="The position passes 0.36 m when the target changes from 1 m to 0.3 m, goes on to 0.6 m, turns back and ends at 0.3 m."></picture> | 3. A new target while the joint moves | [03_new_target.py](03_new_target.py) | [03_new_target.cpp](03_new_target.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/04-dark.png"><img src="../media/library/04-light.png" width="300" alt="The position of the second joint over that of the first: a curved path where each takes its own way, and the straight line."></picture> | 4. Several joints that arrive together, and on a straight line | [04_joints_together.py](04_joints_together.py) | [04_joints_together.cpp](04_joints_together.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/05-dark.png"><img src="../media/library/05-light.png" width="300" alt="The velocity rises to the target of 0.5 m/s in 0.45 s and stays there."></picture> | 5. Velocity control | [05_velocity.py](05_velocity.py) | [05_velocity.cpp](05_velocity.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/06-dark.png"><img src="../media/library/06-light.png" width="300" alt="The velocity falls from 1 m/s to 0 in 0.205 s after the stop, and the move goes on after the release."></picture> | 6. Stop | [06_stop.py](06_stop.py) | [06_stop.cpp](06_stop.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/07-dark.png"><img src="../media/library/07-light.png" width="300" alt="Two moves of 1 m: the fastest in 1.4833 s, and one that takes 2.5 s. A mark shows where a third, planned in whole cycles, arrives: after 371 cycles, 1.4840 s."></picture> | 7. A minimum duration and whole control cycles | [07_duration.py](07_duration.py) | [07_duration.cpp](07_duration.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/08-dark.png"><img src="../media/library/08-light.png" width="300" alt="Position, velocity, acceleration and jerk of three moves, with their limits: one that speeds up with 3 m/s² and brakes with 1 m/s², each its limit, one without a speed limit that reaches 1.52 m/s, and one that starts at 1.5 m/s and gets back within the limit of 1 m/s."></picture> | 8. Exactly the limits of the hardware: a limit per direction, no limit, a start outside the limits | [08_limits.py](08_limits.py) | [08_limits.cpp](08_limits.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/09-dark.png"><img src="../media/library/09-light.png" width="300" alt="The position rises to 0.24 m, turns, and ends at -0.5 m. It is at 0.1 m twice."></picture> | 9. Questions about a motion: how far it goes, when it is at a position | [09_questions.py](09_questions.py) | [09_questions.cpp](09_questions.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/10-dark.png"><img src="../media/library/10-light.png" width="300" alt="The velocity of an accepted move that arrives at 1.5 m/s, under the limit of 2 m/s, and the refused target of 3 m/s above it."></picture> | 10. What an error says | [10_errors.py](10_errors.py) | [10_errors.cpp](10_errors.cpp) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="../media/library/11-dark.png"><img src="../media/library/11-light.png" width="300" alt="The positions of three joints as dots, one for every 100th control cycle. All arrive after 1.28 s."></picture> | 11. Vectors of Eigen or of your own type |  | [11_vectors.cpp](11_vectors.cpp) |

[Download](../../docs/install.md#download) and [install](../../docs/install.md#install) the library, then run one from this folder, for Python with the environment active in which the wheel is installed. `M` is the unpacked archive; Eigen is only for the last one, here where Debian and Ubuntu put it:

```sh
python3 01_one_joint.py
g++ -std=c++17 -I"$M/include" -I/usr/include/eigen3 01_one_joint.cpp -L"$M/lib" -lmotion -Wl,-rpath,"$M/lib" -o app && ./app
```

[`numbers.txt`](numbers.txt) has what each prints, the same in Python and C++. The pictures are drawn by [`pictures.py`](pictures.py) from what the library returns to the examples.

## The same numbers in three languages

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

[`run.sh`](run.sh) builds and runs the numbered examples and compares what they print with `numbers.txt`. It builds and runs the programs in three languages too, and [`check_output.py`](check_output.py) compares their numbers with each other. It also checks the headers from C99, the structs that the Rust programs declare against the headers, and that the library refuses changed floating-point settings.

## What is only simulated

No robot and no motor: a control loop takes the state it has just computed as the state of the next cycle, where a real one would send it to a robot. What is proved of the library's answers is in [its documentation](../../docs/library.md).
