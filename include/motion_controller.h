/* The online loop and the protective stop of the motion library, for C and C++. One joint: call
 * motion_controller_update once per control cycle. The behaviour is specified in
 * spec/motion.md, chapters 6 and 7, which say what is proved.
 *
 * The caller owns the memory of a controller. It is plain data: copy it to save it. The library
 * keeps nothing between calls. The rules for pointers are those at the top of motion.h, and the
 * library cannot check them; breaking one is undefined:
 *   - A pointer is null, or points to a whole, aligned value of its type.
 *   - What a const pointer points to is initialized, and so is the controller that is passed to
 *     motion_controller_update, _stop and _release. Only motion_controller_init and an output (out)
 *     take uninitialized memory. A motion_controller_init that is refused writes nothing, so check
 *     what it returns, or start from "motion_controller c = {0};": update and stop refuse zeros.
 *   - The structs of one call do not overlap.
 *   - CALLS ON ONE CONTROLLER DO NOT OVERLAP IN TIME, from any threads. An update writes the
 *     controller back at its end, so a stop that another thread asks for during it would be lost. To
 *     stop from another thread, set an atomic flag there, and let the thread that calls update look
 *     at it before each update and call motion_controller_stop itself; or hold one lock around every
 *     call.
 * Initialized memory of any content is safe to pass: the call answers or refuses.
 *
 * THE SIZE OF motion_controller BELONGS TO THE VERSION OF THE LIBRARY, and no call can check it. Compile with the header that came with the
 * library in use: with a smaller struct from another version the library writes past its end. So the library has motion_controller_init
 * under a name that changes with the struct, and a program with another struct does not find it. A program that does not use this header
 * calls that name. */
#ifndef MOTION_CONTROLLER_H
#define MOTION_CONTROLLER_H

#include "motion.h"

#ifdef __cplusplus
extern "C" {
#endif

/* When a motion may end. {0, 0} asks for the least time. */
typedef struct {
    double min_duration;   /* seconds from the first cycle of the request, 0 to 7000: a joint that has to move ends then or later */
    uint64_t whole_cycles; /* 1: it ends exactly at the end of a control cycle; 0: anywhere */
} motion_timing;

typedef struct {
    motion_state state;       /* the state to command now */
    double time;              /* seconds since the motion was planned, rounded to nearest; never goes down on one motion */
    uint32_t finished;        /* 1 once the motion has ended, else 0 */
    uint32_t new_calculation; /* 1 if this call planned, else 0 */
    double jerk;              /* the jerk of the motion from the time of this state on; 0 once the motion has ended. Exact, but rounded
                               * toward zero for a motion planned with a timing, or one that a joint shares with its group */
} motion_output;

/* One joint's motion: the request that it was planned for, with the last commanded state as its current state, and
 * the cycles since then. Once the cycle time has changed, `passed` is the time since then. */
typedef struct {
    motion_joint joint;
    motion_move motion;
    uint64_t count, passed_low, passed_high;
} motion_joint_held;

/* Only the functions below should write to a head and to places. The last commanded state of joint i is
 * places[i].now.joint.current. */
typedef struct {
    double cycle;
    uint64_t mode, size; /* size: the number of joints in use */
    double least;        /* the timing of the last update that planned, for every joint: min_duration, and whether in whole cycles */
    uint64_t whole;
} motion_joints_head;

typedef struct {
    motion_joint_held now;
    motion_joint_held next; /* this and `answer` are room for the cycle that is being computed: they mean nothing between two calls */
    motion_output answer;
} motion_joint_place;

/* The controller of one joint: that of several, with one place. Only the functions below should write to it. */
typedef struct {
    motion_joints_head head;
    motion_joint_place place[1];
} motion_controller;

/* A controller for a cycle time in seconds, from 1e-6 to 1e3. */
#define motion_controller_init motion_controller_init_0_2
uint32_t motion_controller_init(motion_controller *controller, double cycle);

/* One cycle. The first call plans from input->current. Pass the commanded state back as
 * input->current: while no other field changes either, the same motion is followed, and any change
 * plans again. From a state outside the limits, or with a limit lowered below the present speed, the joint first gets back within
 * them, as in motion_plan, where that is possible. On anything but MOTION_OK the controller and the
 * output are left as they were.
 * During a protective stop the input is not read, so it may be null or hold any values: the stop goes
 * on. Otherwise a null input is MOTION_INVALID_INPUT. A null out always is. */
uint32_t motion_controller_update(motion_controller *MOTION_RESTRICT controller,
                                  const motion_input *MOTION_RESTRICT input,
                                  motion_output *MOTION_RESTRICT out);

/* motion_controller_update with a timing: the motion is the fastest one that ends when the timing allows. The timing is part of
 * the request: it counts from the cycle in which the request is new, and while the request stays the same the motion is kept.
 * Another timing plans again from the current state, and min_duration then counts from there, as it does for a new target and
 * after a release. The way back of a joint that starts outside its limits is part of the motion: min_duration and the whole cycles count it. With whole_cycles the state of the first cycle that reports `finished` is the target itself (in velocity
 * control its velocity and acceleration: target.p is not read there), unless the cycle time is changed on the way.
 *
 * A joint that is at rest at its target already has arrived: it reports `finished` in the first cycle, whatever the timing, also with a
 * min_duration above 7000. Any other joint is planned as a group of one in motion_plan_joints, so the limits are those of a group:
 * INFINITY and 0 are allowed. With neither an acceleration nor a jerk limit it is MOTION_UNBOUNDED without a v_max, and in
 * velocity control unless it has the target velocity already. A limit of 0 can leave one duration only: if the timing does not allow
 * that one, it is MOTION_TRAJECTORY_DURATION, and if there is none, MOTION_NO_MOTION. A joint that starts outside its limits, with any limit
 * of 0, is MOTION_NO_MOTION. In MOTION_VELOCITY v_max is not read, so it does not count there.
 *
 * A min_duration that is negative or not finite, or a whole_cycles that is not 0
 * or 1, is MOTION_INVALID_INPUT. MOTION_TRAJECTORY_DURATION: no duration from min_duration to 7000 s is possible, which can be so for
 * an axis that has to arrive moving. On both the controller is left as it was, so the old motion can go on. A null timing asks
 * for the least time, and gives what motion_controller_update gives. During a protective stop the timing is not read either. */
uint32_t motion_controller_update_timed(motion_controller *MOTION_RESTRICT controller,
                                        const motion_input *MOTION_RESTRICT input,
                                        const motion_timing *MOTION_RESTRICT timing,
                                        motion_output *MOTION_RESTRICT out);

/* Another cycle time, from 1e-6 to 1e3, from the next update on. Nothing is planned again: that update commands the state one new
 * cycle after the last one, on the same motion, and a stop goes on too. A motion with whole_cycles was
 * planned for the old cycle time and can now end between two cycles. The times add up exactly, however often the cycle time changes, and
 * `time` in the output never goes down by it. The cycles of a motion are counted on: after 2^53 of them an update is MOTION_INVALID_INPUT.
 * So is this call for a motion that has gone on for 2^56 s or more, and, once the cycle time has changed, an update that would get there.
 * On anything but MOTION_OK the controller is left as it was. */
uint32_t motion_controller_set_cycle(motion_controller *controller, double cycle);

/* The protective stop: from the next update on, the axis brakes to rest from the last commanded
 * state under these limits, whatever input the updates get, until motion_controller_release. All
 * limits are read, and each is in [1e-6, 1e9), or INFINITY for no limit, or 0, as in
 * motion_limits. The stop may pass v_max, also a v_max of 0. An acceleration outside its limits
 * first gets back within them, as in motion_plan, where that is possible.
 * Where v_min or a_min differs from the other direction, none is INFINITY or 0, and the stop keeps v_min and v_max from every state from which
 * that is possible. Where a_min differs, an acceleration past a limit by more than a relative 1e-12 of the larger of the two
 * is MOTION_INVALID_INPUT.
 * On anything but MOTION_OK the controller is left as it was, and DOES NOT STOP: check what it
 * returns. The causes:
 * - MOTION_INVALID_INPUT: no state commanded yet, a limit out of range, or, with a finite j_max, an
 *   acceleration so far past a_max that motion_plan refuses it, or, where a_min differs, past a limit as above.
 * - MOTION_TRAJECTORY_DURATION: a stop of more than 7000 s.
 * - MOTION_NO_MOTION: a_max or j_max is 0, and the axis cannot come to rest with it.
 * - MOTION_UNBOUNDED: the axis moves, and a_max and j_max are both INFINITY, so no stop is the fastest.
 * - MOTION_LIMIT_RANGE: without a_max the acceleration is more than 1e9 now, or would reach 1e9 on the shortest stop.
 * - MOTION_FLOAT_SETTINGS: whatever the state, see motion.h. Restore the settings and call it again. */
uint32_t motion_controller_stop(motion_controller *MOTION_RESTRICT controller,
                                const motion_limits *MOTION_RESTRICT limits);

/* Ends a protective stop: the next update plans from its input->current. */
uint32_t motion_controller_release(motion_controller *controller);

/* The fastest stop from a state, as a trajectory for motion_sample. The limits are as for
 * motion_controller_stop. An acceleration outside its limits first gets back within them, as in
 * motion_plan, where that is possible. */
uint32_t motion_stop(const motion_state *MOTION_RESTRICT state, const motion_limits *MOTION_RESTRICT limits,
                     motion_trajectory *MOTION_RESTRICT out);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_CONTROLLER_H */
