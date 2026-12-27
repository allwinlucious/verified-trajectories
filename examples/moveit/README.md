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

- **Each segment** between two waypoints becomes one motion of all joints that arrives in the given speeds and accelerations, in the given duration or, if there is none so short, the next one possible.
- **The result has a point every 10 ms or less**, sampled from these motions, and all waypoints. So a controller that interpolates between the points closely follows the planned motion.
- **Where a segment has no motion within the limits**, or between waypoints in motion only one that takes over 1.1 times as long as asked for, as when a joint has to turn back and come again, its waypoint is passed 1.1 times slower,
  the segment gets that much more time, and it is planned again, up to 50 times slower. The waypoints around it are slowed down as well, each at most 1.1 times less than the next one. A warning says how many segments this
  changed, and the old and the new duration.
- **If there is still no motion**, the adapter reports `FAILURE` and leaves the trajectory as it was. A segment that the library refused is never passed on.
- **Between waypoints the joints leave the straight line**, and one can go past a waypoint and come back. Nothing here looks at collisions or position limits: hence `ValidateSolution` after it.

What is [proved](../../docs/library.md#what-is-proved) is each motion of the library. The adapter is only tested.

## The tests

```sh
examples/moveit/test.sh    # with the archive in build/release/; GitHub runs it on changes to the library, its packages or this folder
```

- MoveIt's own four tests of its jerk-limited smoothing, unchanged. CMake downloads their file at MoveIt's commit `93e077cf`, and [`moveit_names.cpp`](test/moveit_names.cpp) gives them this package's functions under MoveIt's names.
- [Random waypoints for the seven joints of a Panda arm](test/test_waypoints.cpp), through this adapter and MoveIt's own. For this adapter every point has to be within the limits, position, speed and acceleration must not jump
  from any point to the next, and every waypoint and the end have to be reached.

Ten trajectories of each kind, by MoveIt 2.12.4 on 2026-12-27:

| Waypoints | Jerk limit | Trajectories | Segments | Given | MoveIt's | Failed | Stretched | Too short | Adapter's | Failed | Stretched | Refused | Detours | MoveIt's / adapter's shorter |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed by MoveIt | 300 | 10 | 1142 | 113.5 s | 113.6 s | 0 | 11 | 672 | 118.2 s | 0 | 473 | 3 | 404 | 10 / 0 |
| on sines | 300 | 10 | 300 | 30.0 s | 30.0 s | 0 | 0 | 0 | 30.0 s | 0 | 0 | 0 | 0 | 10 / 0 |
| unrelated states | 300 | 10 | 90 | 50.6 s | 69.4 s | 0 | 10 | 80 | 275.6 s | 0 | 90 | 0 | 232 | 10 / 0 |
| timed by MoveIt | 30 | 10 | 1069 | 106.3 s | 108.8 s | 0 | 19 | 818 | 147.5 s | 0 | 1050 | 7 | 1220 | 10 / 0 |
| on sines | 30 | 10 | 300 | 30.0 s | 30.0 s | 0 | 0 | 0 | 30.0 s | 0 | 0 | 0 | 0 | 10 / 0 |
| unrelated states | 30 | 10 | 90 | 49.9 s | 70.5 s | 0 | 10 | 80 | 246.9 s | 0 | 90 | 0 | 234 | 10 / 0 |

- *Timed by MoveIt*: six random positions through `AddTimeOptimalParameterization`'s time parameterization. *On sines*: waypoints of a motion that keeps the limits. *Unrelated states*: random speeds, accelerations and durations that do not fit each other.
- **MoveIt's own smoothing gives the shorter trajectory every time.** It keeps the given durations but for the last segment and for those that it stretches. *Too short* counts its segments that are shorter than the least time in which
  the joints get from one waypoint's state to the next within the limits, as the library computes it.
- *Refused* and *detours* are the attempts at a segment that had no motion, or only one that was too long. Neither smoothing failed.
