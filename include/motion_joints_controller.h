/* The control loop for several joints, for C and C++: one call per control cycle for any number of joints, each with a mode,
 * a control and limits of its own, and a protective stop of all of them. The behaviour is specified in
 * spec/motion.md, chapters 6 and 7, which say what is proved.
 *
 * The caller owns the memory of a controller: a head, and an array with one place for each joint. Both are plain data; to save a
 * controller copy both. Give each call the head and all of its places. There may be more places than joints. The library keeps
 * nothing between calls. A cycle that goes on along its motions asks for no memory; one that plans does.
 *
 * The rules for pointers are those at the top of motion.h, and the library cannot check them:
 *   - A pointer is null, or points to a whole, aligned value of its type.
 *   - An array is a pointer and the number of values that it points to. With the number 0 the pointer may be null. A NULL ARRAY WITH
 *     ANOTHER NUMBER IS NOT REFUSED: it is undefined.
 *   - What a const pointer points to is initialized, and so are the head and the places that are passed to update, stop, release and
 *     set_cycle. Only motion_joints_controller_init and the outputs (out, flags, joint) take uninitialized
 *     memory. An init that is refused writes nothing, so check what it returns, or start from zeros: update and stop refuse them.
 *   - The arrays and the structs of one call do not overlap.
 *   - CALLS ON ONE CONTROLLER DO NOT OVERLAP IN TIME, from any threads. An update writes the head and the places back,
 *     so a stop that another thread asks for during it would be lost. To stop from another thread, set an atomic flag there, and
 *     let the thread that calls update look at it before each update and call stop itself; or hold one lock around every call.
 * Initialized memory of any content is safe to pass: the call answers or refuses.
 *
 * `joint` may be null. Otherwise every call writes to it: after an error the place, from 0 on, of a joint that caused it, or
 * MOTION_NO_JOINT if the error is not about one joint, and after MOTION_OK MOTION_NO_JOINT. */
#ifndef MOTION_JOINTS_CONTROLLER_H
#define MOTION_JOINTS_CONTROLLER_H

#include <stddef.h>

#include "motion_controller.h"

#ifdef __cplusplus
extern "C" {
#endif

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

typedef struct {
    uint32_t finished;        /* 1 once every motion has ended, not counting joints that are off, else 0 */
    uint32_t new_calculation; /* 1 if this call planned any joint, else 0 */
} motion_joints_flags;

/* A controller for a cycle time in seconds, from 1e-6 to 1e3, and for as many joints as it has places, at least one. */
uint32_t motion_joints_controller_init(motion_joints_head *MOTION_RESTRICT head, motion_joint_place *MOTION_RESTRICT places,
                                       size_t place_count, double cycle);

/* One cycle. `joints` has one entry for each joint, at most as many as there are places. `out` gets one answer for each joint, in order,
 * and out_count has to be `count`. `settings` may be null, for no setting. The first call plans every joint from its current state, as motion_plan_joints does, but with min_duration
 * and cycle of `settings` for EVERY JOINT THAT HAS TO MOVE, not only for the group: one that waits for no other
 * (MOTION_INDEPENDENT, or MOTION_TIME_IF_NECESSARY with a target at rest) keeps to both by itself. Its limits are then those of a group
 * of one, see motion_controller_update_timed. A joint that is at rest at its target has arrived in the first cycle whatever they are, and
 * one that is MOTION_OFF does not read them. min_duration counts for each joint from the cycle in which that joint is planned. A
 * min_duration that is negative or not finite is MOTION_INVALID_INPUT without a joint, also if no joint would use it.
 * Only a mode or a control that does not exist comes before it: that is MOTION_INVALID_INPUT with the first such joint.
 * `cycle` has to be 0 or the controller's own cycle time, for durations in whole control cycles; others are MOTION_INVALID_INPUT without a
 * joint, also if a mode or a control does not exist. The state of the first cycle in which such a joint reports `finished` is then its target (in velocity control the target's
 * velocity and acceleration), unless the cycle time is changed on the way.
 * Another value of min_duration or cycle plans every joint again. Pass each commanded state
 * back as that joint's `current`. A joint whose fields are all as they were then keeps its motion, also while others are planned
 * again, so it arrives when that motion ends. The joints that arrive together are one group: if one of
 * them changes, all of the group is planned again, also while it moves, and arrives together at the new targets. On a line
 * that is MOTION_NO_LINE if no straight line leads there from the current states. With another `count` than in the last
 * update every joint is planned again. A call that plans a group in motion takes much longer than one that follows.
 *
 * A limit may be lowered below the present speed or acceleration of a joint, and a first state may be outside the limits: the joint
 * then gets back within them first, as in motion_plan_joints. Joints on a line get back along it, together, and the request can change again on the way.
 * There is no way back where a limit that is read differs by direction, nor along a line with such a joint on it: the update is refused.
 * Pass a joint on a line that has no jerk limit with its commanded acceleration too. If it is exactly at its target, at rest, it stands and does not
 * count: the others go on along the line without it. The state commanded is past a limit only before motion_move_recovery of places[i].now.motion.
 *
 * A group that has to arrive MOVING: change a joint only when it has a new target. A commanded state is rounded, and can miss by a hair the only
 * motion that is as fast. The limits are then raised by at most a relative 2^-42 to save the detour, but each new plan on the way uses up
 * some of that room, and a joint that starts more than about 2.3e-13 past a limit is not raised. A joint that is passed back unchanged needs none of it.
 *
 * A joint that is MOTION_OFF counts as finished from its first cycle on, also while it goes on moving. So a loop that ends when
 * `finished` is 1 leaves it moving: stop it first if it is to stand.
 *
 * On anything but MOTION_OK the head, `now` of every place, `out` and `flags` are left as they were, so the old request can be passed again and the
 * motions go on. MOTION_SPEED_LIMIT can also name a joint that did not change: a new motion of another joint lasts so long that
 * this one, which has a target acceleration, would pass v_max before.
 *
 * During a protective stop `joints` and `settings` are not read, so they may be null, with the count 0, or hold any values: the stop goes
 * on. Then out_count has to be head->size, the number of joints that stop. Otherwise no joints are MOTION_INVALID_INPUT. A null
 * `flags` always is. */
uint32_t motion_joints_controller_update(motion_joints_head *MOTION_RESTRICT head, motion_joint_place *MOTION_RESTRICT places,
                                         size_t place_count, const motion_joint *MOTION_RESTRICT joints, size_t count,
                                         const motion_joints_settings *MOTION_RESTRICT settings,
                                         motion_output *MOTION_RESTRICT out, size_t out_count,
                                         motion_joints_flags *MOTION_RESTRICT flags, uint32_t *MOTION_RESTRICT joint);

/* Another cycle time, from 1e-6 to 1e3, from the next update on. Nothing is planned again: each joint goes on along its motion,
 * one new cycle further, and a stop goes on too. If the `cycle` of the settings asks for whole cycles, set it to the new cycle time as
 * well: the motion is kept, and can now end between two cycles. The times add up exactly, however often the cycle time changes, and `time` in
 * the output never goes down by it. The cycles of a motion are counted on: after 2^53 of them an update is MOTION_INVALID_INPUT with this
 * joint. So is this call if a joint's motion has gone on for 2^56 s or more, and, once the cycle time has changed, an
 * update in which one would get there. On anything but MOTION_OK the head and every `now` are left as they were. */
uint32_t motion_joints_controller_set_cycle(motion_joints_head *MOTION_RESTRICT head, motion_joint_place *MOTION_RESTRICT places,
                                            size_t place_count, double cycle);

/* The protective stop: from the next update on, every joint brakes to rest from its last commanded state under its
 * own limits, whatever input the updates get, until motion_joints_controller_release. With a finite j_max, an acceleration outside its
 * limits is first brought back within them, or refused where a_min differs from -a_max: then no joint stops. Joints that are MOTION_OFF stop too.
 * Each stops as fast as it can by itself, so they do not come to rest together, and joints on a line leave it. The limits
 * are as for motion_controller_stop, one entry for each of the head->size joints.
 *
 * On anything but MOTION_OK the head and every `now` are left as they were, and NO JOINT STOPS: check what it returns. The causes are those of
 * motion_controller_stop for one of the joints, and `joint` names the first that cannot stop, and another number of limits than joints
 * (MOTION_INVALID_INPUT). So one joint that cannot stop under its limits, for example a moving one with a_max = 0, keeps all
 * others from stopping. */
uint32_t motion_joints_controller_stop(motion_joints_head *MOTION_RESTRICT head, motion_joint_place *MOTION_RESTRICT places,
                                       size_t place_count, const motion_limits *MOTION_RESTRICT limits, size_t limit_count,
                                       uint32_t *MOTION_RESTRICT joint);

/* Ends a protective stop: the next update plans every joint from the current states of its input. */
uint32_t motion_joints_controller_release(motion_joints_head *head);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_JOINTS_CONTROLLER_H */
