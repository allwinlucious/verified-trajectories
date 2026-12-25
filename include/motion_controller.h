/* The online loop and the protective stop of the motion library, for C and C++. One joint: call
 * motion_controller_update once per control cycle. The behaviour is specified in
 * spec/library-and-online-loop.md, whose section "The controller" says what is proved.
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
 *   - CALLS ON ONE CONTROLLER DO NOT OVERLAP IN TIME, from any threads. An update writes the whole
 *     controller back at its end, so a stop that another thread asks for during it would be lost. To
 *     stop from another thread, set an atomic flag there, and let the thread that calls update look
 *     at it before each update and call motion_controller_stop itself; or hold one lock around every
 *     call.
 * Initialized memory of any content is safe to pass: the call answers or refuses. */
#ifndef MOTION_CONTROLLER_H
#define MOTION_CONTROLLER_H

#include "motion.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Only the functions below should write to it. */
typedef struct {
    double cycle;
    uint64_t count;
    uint32_t mode, control;
    motion_state current, target;
    motion_limits limits;
    motion_trajectory trajectory;
} motion_controller;

typedef struct {
    motion_state state;       /* the state to command now */
    double time;              /* seconds since the motion was planned */
    uint32_t finished;        /* 1 once the motion has ended, else 0 */
    uint32_t new_calculation; /* 1 if this call planned, else 0 */
    double jerk;              /* the jerk of the motion from the time of this state on; 0 once the motion has ended */
} motion_output;

/* A controller for a cycle time in seconds, from 1e-6 to 1e3. */
uint32_t motion_controller_init(motion_controller *controller, double cycle);

/* One cycle. The first call plans from input->current. Pass the commanded state back as
 * input->current: while no other field changes either, the same motion is followed, and any change
 * plans again. On anything but MOTION_OK the controller and the output are left as they were.
 * During a protective stop the input is not read, so it may be null or hold any values: the stop goes
 * on. Otherwise a null input is MOTION_INVALID_INPUT. A null out always is. */
uint32_t motion_controller_update(motion_controller *MOTION_RESTRICT controller,
                                  const motion_input *MOTION_RESTRICT input,
                                  motion_output *MOTION_RESTRICT out);

/* The protective stop: from the next update on, the axis brakes to rest from the last commanded
 * state under these limits, whatever input the updates get, until motion_controller_release. All
 * three limits are read, and each is in [1e-6, 1e9), or INFINITY for no limit, or 0, as in
 * motion_limits. The stop may pass v_max, also a v_max of 0.
 * On anything but MOTION_OK the controller is left as it was, and DOES NOT STOP: check what it
 * returns. The causes:
 * - MOTION_INVALID_INPUT: no state commanded yet, a limit out of range, an acceleration past a_max.
 * - MOTION_TRAJECTORY_DURATION: a stop of more than 7000 s.
 * - MOTION_NO_MOTION: a_max or j_max is 0, and the axis cannot come to rest with it.
 * - MOTION_UNBOUNDED: the axis moves, and a_max and j_max are both INFINITY, so no stop is the fastest.
 * - MOTION_LIMIT_RANGE: without a_max the stop might need an acceleration of 1e9 or more. */
uint32_t motion_controller_stop(motion_controller *MOTION_RESTRICT controller,
                                const motion_limits *MOTION_RESTRICT limits);

/* Ends a protective stop: the next update plans from its input->current. */
uint32_t motion_controller_release(motion_controller *controller);

/* The fastest stop from a state, as a trajectory for motion_sample. The limits are as for
 * motion_controller_stop. */
uint32_t motion_stop(const motion_state *MOTION_RESTRICT state, const motion_limits *MOTION_RESTRICT limits,
                     motion_trajectory *MOTION_RESTRICT out);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_CONTROLLER_H */
