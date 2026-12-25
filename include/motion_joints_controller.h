/* The control loop for several joints, for C and C++: one call per control cycle for up to 32 joints, each with a mode,
 * a control and limits of its own, and a protective stop of all of them. The behaviour is specified in
 * spec/many-axes-loop.md, whose section "What is proved" says what is proved.
 *
 * The caller owns the memory of a controller. It is plain data of about 13.6 kB: copy it to save it. The library keeps
 * nothing between calls. The rules for pointers are those at the top of motion_controller.h, and the library cannot check them:
 *   - A pointer is null, or points to a whole, aligned value of its type.
 *   - What a const pointer points to is initialized, also the entries past `count`, and so is the controller that is passed to
 *     update, stop and release. Only motion_joints_controller_init and the outputs (out, joint) take uninitialized
 *     memory. An init that is refused writes nothing, so check what it returns, or start from
 *     "motion_joints_controller c = {0};": update and stop refuse zeros.
 *   - The structs of one call do not overlap.
 *   - CALLS ON ONE CONTROLLER DO NOT OVERLAP IN TIME, from any threads. An update writes the whole controller back at its end,
 *     so a stop that another thread asks for during it would be lost. To stop from another thread, set an atomic flag there, and
 *     let the thread that calls update look at it before each update and call stop itself; or hold one lock around every call.
 * Initialized memory of any content is safe to pass: the call answers or refuses.
 *
 * `joint` may be null. Otherwise every call writes to it: after an error the place, from 0 on, of a joint that caused it, or
 * MOTION_NO_JOINT if the error is not about one joint, and after MOTION_OK MOTION_NO_JOINT. */
#ifndef MOTION_JOINTS_CONTROLLER_H
#define MOTION_JOINTS_CONTROLLER_H

#include "motion_controller.h"

#ifdef __cplusplus
extern "C" {
#endif

/* One joint's motion: the request that it was planned for, with the last commanded state as its current state, and
 * the cycles since then. */
typedef struct {
    motion_joint joint;
    motion_move motion;
    uint64_t count;
} motion_joint_held;

/* Only the functions below should write to it. The last commanded state of joint i is held[i].joint.current. */
typedef struct {
    double cycle;
    uint64_t mode, size; /* size: the number of joints in use */
    motion_joint_held held[MOTION_MAX_AXES];
} motion_joints_controller;

typedef struct {
    motion_output joints[MOTION_MAX_AXES]; /* one for each joint, in order, and zeros after them */
    uint32_t finished;                     /* 1 once every motion has ended, not counting joints that are off, else 0 */
    uint32_t new_calculation;              /* 1 if this call planned any joint, else 0 */
} motion_joints_output;

typedef struct {
    uint32_t count; /* as many as there are joints */
    motion_limits limits[MOTION_MAX_AXES];
} motion_joints_limits;

/* A controller for a cycle time in seconds, from 1e-6 to 1e3. */
uint32_t motion_joints_controller_init(motion_joints_controller *controller, double cycle);

/* One cycle. The first call plans every joint from its current state, as motion_plan_joints does, in the least time.
 * min_duration and cycle of the input have to be 0: the loop has no such settings and refuses others with
 * MOTION_INVALID_INPUT and no joint. Pass each commanded state
 * back as that joint's `current`. A joint whose fields are all as they were then keeps its motion, also while others are planned
 * again, so it arrives when that motion ends. The joints that arrive together are one group: if one of
 * them changes, all of the group is planned again, also while it moves, and arrives together at the new targets. On a line
 * that is MOTION_NO_LINE if no straight line leads there from the current states. With another `count` than in the last
 * update every joint is planned again. A call that plans a group in motion takes much longer than one that follows: about
 * 0.5 ms for 6 joints and 6 ms for 32 in one measurement, see rattle/joint_loop/NOTES.md.
 *
 * A group that has to arrive MOVING can arrive much later after a new plan on the way than the old motion would have: a
 * commanded state is rounded, and can miss by a hair the only motion that is as fast. This was so for 3% of single joints and
 * 1.8% of groups of three in 15,000 new plans each. With targets at rest none was more than 0.07 ms later. So change a joint only when it has a
 * new target.
 *
 * A joint that is MOTION_OFF counts as finished from its first cycle on, also while it goes on moving. So a loop that ends when
 * `finished` is 1 leaves it moving: stop it first if it is to stand.
 *
 * On anything but MOTION_OK the controller and the output are left as they were, so the old request can be passed again and the
 * motions go on. MOTION_SPEED_LIMIT can also name a joint that did not change: a new motion of another joint lasts so long that
 * this one, which has a target acceleration, would pass v_max before.
 *
 * During a protective stop the input is not read, so it may be null or hold any values: the stop goes on. Otherwise a null
 * input is MOTION_INVALID_INPUT. A null out always is. */
uint32_t motion_joints_controller_update(motion_joints_controller *MOTION_RESTRICT controller,
                                         const motion_joints *MOTION_RESTRICT input,
                                         motion_joints_output *MOTION_RESTRICT out, uint32_t *MOTION_RESTRICT joint);

/* The protective stop: from the next update on, every joint brakes to rest from its last commanded state under its
 * own limits, whatever input the updates get, until motion_joints_controller_release. Joints that are MOTION_OFF stop too.
 * Each stops as fast as it can by itself, so they do not come to rest together, and joints on a line leave it. The limits
 * are as for motion_controller_stop, one entry for each joint.
 *
 * On anything but MOTION_OK (no state commanded yet, another number of limits than joints, limits out of range, an acceleration
 * past a_max, a stop of more than 7000 s) the controller is left as it was, and NO JOINT STOPS: check what it returns. */
uint32_t motion_joints_controller_stop(motion_joints_controller *MOTION_RESTRICT controller,
                                       const motion_joints_limits *MOTION_RESTRICT limits,
                                       uint32_t *MOTION_RESTRICT joint);

/* Ends a protective stop: the next update plans every joint from the current states of its input. */
uint32_t motion_joints_controller_release(motion_joints_controller *controller);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_JOINTS_CONTROLLER_H */
