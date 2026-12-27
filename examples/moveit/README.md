# The library in MoveIt 2

A planning response adapter that smooths MoveIt's trajectories with the [packaged library](../../docs/install.md), so that they keep a jerk limit too. It takes
the place of `AddRuckigTrajectorySmoothing`; MoveIt itself stays as it is. Tested with MoveIt 2.12.4 for ROS 2 Jazzy, on x86-64 only, as the library.
The [license](../../LICENSE) is that of the library.

## Install

[Get the archive](../../docs/install.md#make-the-files) `motion-0.1.0-linux-x86_64.tar.gz`, and copy this folder into the `src` of your workspace. Then, in the workspace:

```sh
sudo tar -xzf motion-0.1.0-linux-x86_64.tar.gz -C /opt
colcon build --packages-select motion_moveit_adapter \
    --cmake-args -DBUILD_TESTING=OFF -DCMAKE_PREFIX_PATH=/opt/motion-0.1.0-linux-x86_64
source install/setup.bash
```

The plugin looks for the library where it was unpacked, so leave it there.

## Choose the adapter

In the file of your planning pipeline, such as `ompl_planning.yaml`, after the time parameterization, whose waypoints it needs, and before the check for collisions:

```yaml
response_adapters:
  - default_planning_response_adapters/AddTimeOptimalParameterization
  - motion_moveit_adapter/JerkLimitedSmoothing
  - default_planning_response_adapters/ValidateSolution
  - default_planning_response_adapters/DisplayMotionPath
```

The limits are those of the robot model, `joint_limits.yaml` included (`has_jerk_limits`, `max_jerk`), those of speed and acceleration times the request's scaling factors.
Where there is none it is 5 rad/s, 10 rad/s² and 1000 rad/s³, as in MoveIt's own smoothing.

## What it does

- **Each segment** between two waypoints becomes one motion of all joints that arrives in the given speeds and accelerations, in the given duration or, if there is none so short, the next one possible. That can be a long one, where a joint
  has to turn back and come again.
- **The result has a point every 10 ms or less**, sampled from these motions, and all waypoints. So a controller that interpolates between the points closely follows the planned motion.
- **Where a segment has no motion within the limits**, the waypoints at its ends are passed slower, in steps of 1.1 times up to 50 times, and the segment is planned again. The same is done where it makes the whole trajectory shorter than the long
  motion does. The waypoints around them get slower as well, each at most one step less than the next one. The least time asked for a segment grows by the mean of its two ends. The search takes the best that it comes by, not the best there is.
- **The first and the last waypoint are never slowed down:** the trajectory ends in the given state, also one in motion, but for a speed or acceleration that is past its limit by rounding (next line), which ends at the limit.
- **A waypoint past a limit** of speed or acceleration is slowed down until it is within. Up to a share of 10⁻⁶ over the limit counts as rounding and is cut to it without a word, at the last waypoint too. If the last waypoint is further past a limit, that is an error.
- **A warning** says how many segments take longer than given, by more than 10⁻⁹ s, and how many waypoints are passed slower, with the old and the new duration.
- **If there is still no motion**, the adapter reports `FAILURE` and leaves the trajectory as it was. A segment that the library refused is never passed on. A segment that is given more than 7000 s, the longest motion of the library, is such an error too.
- **Between waypoints the joints leave the straight line**, and one can go past a waypoint and come back. Nothing here looks at collisions or position limits: hence `ValidateSolution` after it.

What is [proved](../../docs/library.md#what-is-proved) is each motion of the library. The adapter is only tested.

## The tests

```sh
examples/moveit/test.sh    # with the archive in build/release/; GitHub runs it on changes to the library, its packages or this folder
```

- MoveIt's own four tests of its jerk-limited smoothing, unchanged. CMake downloads their file at MoveIt's commit `93e077cf`, and [`moveit_names.cpp`](test/moveit_names.cpp) gives them this package's functions under MoveIt's names.
- [Random waypoints for the seven joints of a Panda arm](test/test_waypoints.cpp), through this adapter and MoveIt's own. For this adapter every point has to be within the limits, position, speed and acceleration must not jump
  from any point to the next, and every waypoint has to be passed with the given speed and acceleration, or with the slowdown that is reported.

Ten trajectories of each kind, by MoveIt 2.12.4 on 2026-12-27. *Timed by MoveIt* are six random positions through the time parameterization, *on sines* are waypoints of a motion that keeps the limits, and *unrelated states* have
random speeds, accelerations and durations that do not fit each other.

| Waypoints | Jerk limit | Segments | Given | MoveIt's | Adapter's | Its method with Ruckig | Shorter | Failed | Waypoints slowed | Segments longer than given | Refused |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed by MoveIt | 300 | 1142 | 113.47 s | 113.60 s | 117.98 s | 118.91 s | 10 / 0 | 0 / 0 / 0 | 370 | 806 | 5 |
| on sines | 300 | 300 | 30.00 s | 29.97 s | 30.00 s | 30.00 s | 10 / 0 | 0 / 0 / 0 | 0 | 0 | 0 |
| unrelated states | 300 | 90 | 50.59 s | 69.44 s | 141.74 s | 141.74 s | 10 / 0 | 0 / 0 / 0 | 80 | 90 | 0 |
| timed by MoveIt | 30 | 1069 | 106.32 s | 108.79 s | 148.93 s | 148.93 s | 10 / 0 | 0 / 0 / 0 | 1033 | 1069 | 84 |
| on sines | 30 | 300 | 30.00 s | 29.99 s | 30.00 s | 30.00 s | 10 / 0 | 0 / 0 / 0 | 0 | 0 | 0 |
| unrelated states | 30 | 90 | 49.95 s | 70.52 s | 144.74 s | 144.74 s | 10 / 0 | 0 / 0 / 0 | 80 | 90 | 0 |

*Shorter* counts the trajectories that are shorter by MoveIt's smoothing and by the adapter, *failed* those of MoveIt's smoothing, of the adapter and of its method with Ruckig. *Refused* counts the questions to which the library had no motion.

- **MoveIt's own smoothing gives the shorter trajectory for all 60.** On sines the difference is only in the last segment.
- **The reason is the method, not the solver.** With Ruckig in the place of this library the method gives the same durations, up to 1 % for one kind. MoveIt's smoothing keeps the given durations of all segments but the last one and those that
  it stretches, also where the solver's motion takes longer. The adapter gives each segment the time that its motion takes.

How many segments of MoveIt's result are shorter than the least time from the state at one waypoint to that at the next within the limits, judged by both solvers
with the states exactly as MoveIt's result has them. Many are past a limit by their rounding, so that the solvers refuse them. Those are counted apart, and judged again with the states cut to the limits:

| Waypoints | Jerk limit | Segments | Too short for Ruckig | Refused by Ruckig | Of these too short if cut | Too short for this library | Refused by this library | Of these too short if cut |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| timed by MoveIt | 300 | 1142 | 374 | 483 | 401 | 359 | 483 | 313 |
| on sines | 300 | 300 | 0 | 0 | 0 | 0 | 0 | 0 |
| unrelated states | 300 | 90 | 80 | 0 | 0 | 80 | 0 | 0 |
| timed by MoveIt | 30 | 1069 | 470 | 481 | 439 | 449 | 481 | 354 |
| on sines | 30 | 300 | 0 | 0 | 0 | 0 | 0 | 0 |
| unrelated states | 30 | 90 | 80 | 0 | 0 | 80 | 0 | 0 |
