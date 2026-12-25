/* The C interface of the motion library: one joint or several, planned and sampled. It can be included
 * from C (C89 with <stdint.h>, or later) and C++. The behaviour is specified in spec/library-and-online-loop.md,
 * whose section "The first version" says what is proved and what is not.
 *
 * The library computes with the structs that are passed to it and keeps nothing between
 * calls. The library cannot check these rules for its pointers, and breaking one is undefined:
 *   - A pointer is null or points to a whole, aligned value of its type. Null is refused, except where a function says
 *     that the pointer may be null.
 *   - What a const pointer points to is initialized. An output need not be.
 *   - The outputs of a call do not overlap its input or each other.
 *
 * Any thread may call it, but not a signal handler: one that interrupts another call can
 * crash. A thread's first call maps an 8 MiB stack, and the process dies if there is no
 * memory for it. */
#ifndef MOTION_H
#define MOTION_H

#include <stdint.h>

#define MOTION_VERSION "0.1.0"

/* restrict is a keyword of C since C99. GCC and Clang take __restrict in C89 too; for other C89 compilers
 * nothing is said to the compiler, and the rule that the pointers must not overlap stays. */
#ifdef __cplusplus
#define MOTION_RESTRICT __restrict
#elif defined(__STDC_VERSION__) && __STDC_VERSION__ >= 199901L
#define MOTION_RESTRICT restrict
#elif defined(__GNUC__)
#define MOTION_RESTRICT __restrict
#else
#define MOTION_RESTRICT
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* motion_input.control */
#define MOTION_POSITION 0 /* reach target.p, target.v and target.a */
#define MOTION_VELOCITY 1 /* reach target.v and target.a; the position is not controlled */

/* What the functions return. On anything but MOTION_OK the output is left as it was. */
#define MOTION_OK 0
#define MOTION_INVALID_INPUT 1
/* The fastest motion takes more than 7000 s, under the limits that the solver was given: these, or
 * for a current state past one, that limit raised by about a relative 1e-12. Under a jerk limit,
 * with no acceleration at either end and a speed at one of them, also a motion that takes 7000 s to
 * within rounding (a relative 2^-52). */
#define MOTION_TRAJECTORY_DURATION 2
/* motion_plan_joints only: several joints are to arrive together, and the library cannot plan that yet for
 * their states. It does not say that there is no motion. */
#define MOTION_COMMON_DURATION 3
/* motion_plan_joints only: a joint that has ended would pass its speed limit before the last one ends. */
#define MOTION_SPEED_LIMIT 4

typedef struct {
    double p, v, a;
} motion_state;

/* Positive limits, in [1e-6, 1e9). MOTION_VELOCITY does not read v_max. j_max = INFINITY means
 * no jerk limit, and then target.a must be 0 and current.a is not used. */
typedef struct {
    double v_max, a_max, j_max;
} motion_limits;

/* Every value that is read must be finite, except j_max. MOTION_VELOCITY does not read target.p.
 * |target.a| must be at most a_max and, in position control, |target.v| at most v_max. The
 * current state may pass a limit by a relative 1e-12. In position control with a jerk limit,
 * the speeds at which the acceleration can be 0 must be within v_max too:
 *     |v + a |a| / (2 j_max)| <= v_max   for the current state (the same 1e-12 is allowed)
 *     |v - a |a| / (2 j_max)| <= v_max   for the target
 * Anything else is MOTION_INVALID_INPUT. */
typedef struct {
    uint32_t control;
    motion_state current, target;
    motion_limits limits;
} motion_input;

/* A planned motion. Plain data to copy and keep; only motion_plan, motion_plan_axes and
 * motion_plan_joints should fill it in. Words that are not a trajectory (an infinity or a NaN among them, a row that does not
 * exist, a flip other than 0 or 1, a jerk that is not positive) are refused by motion_sample and
 * motion_duration with MOTION_INVALID_INPUT. */
typedef struct {
    uint32_t row, flip;
    uint64_t words[13];
} motion_trajectory;

/* Plans a motion from input->current to input->target under input->limits: the solver for the
 * input answers, under its proved contract. It is proved that what motion_sample returns for
 * the answered motion stays within the limits and ends on the target, within stated bounds:
 * "The first version" in spec/library-and-online-loop.md. The speed limit is one of them in
 * MOTION_POSITION only: MOTION_VELOCITY does not read v_max.
 *
 * To follow a plan, keep it and sample it at growing times. Planning again in every cycle
 * from a rounded sample may never reach a target that moves: the least time jumps, and a
 * state a rounding error away can need a detour. */
uint32_t motion_plan(const motion_input *MOTION_RESTRICT input, motion_trajectory *MOTION_RESTRICT out);

/* The position, velocity and acceleration at the time t >= 0, each rounded toward zero.
 * After the end of the motion, for t > 0, the target acceleration is held; if it is 0, so is the
 * target velocity. A motion of duration 0 still gives the current state at t = 0. */
uint32_t motion_sample(const motion_trajectory *MOTION_RESTRICT trajectory, double t,
                       motion_state *MOTION_RESTRICT out);

/* The duration of the motion in seconds, rounded toward zero. */
uint32_t motion_duration(const motion_trajectory *MOTION_RESTRICT trajectory,
                         double *MOTION_RESTRICT seconds);

/* Several joints. Each is at rest at `start` and comes to rest at `target`, all in one duration up to
 * rounding. j_max has to be finite. */
#define MOTION_MAX_AXES 32

typedef struct {
    double start, target;
    motion_limits limits;
} motion_axis;

typedef struct {
    uint32_t count; /* 1 to MOTION_MAX_AXES */
    uint32_t line; /* 1: the joints stay on the straight line between start and target; 0: each its own way */
    motion_axis axes[MOTION_MAX_AXES];
} motion_axes;

typedef struct {
    motion_trajectory axes[MOTION_MAX_AXES];
} motion_trajectories;

/* Plans the joints together: the solver of rattle/multi_axis answers, under its proved contract. The first
 * `count` trajectories are one for each joint, to read with motion_sample and motion_duration; the others are
 * zero. A joint that has almost nothing to move may stay still, and then its duration is 0. */
uint32_t motion_plan_axes(const motion_axes *MOTION_RESTRICT input, motion_trajectories *MOTION_RESTRICT out);

/* Joint modes: several joints in one call, each controlled by position or by velocity and each with its own mode.
 * All start at the same instant. "The first version" in spec/many-axes-modes.md says what each mode promises.
 *
 * The joints with MOTION_TIME or MOTION_LINE, and those with MOTION_TIME_IF_NECESSARY that have to arrive moving, are
 * one group. A joint that is at rest at its target already stays there and is not part of it. A group of one joint
 * takes its own fastest motion. A larger one is planned if every joint goes from rest to rest in MOTION_POSITION with
 * a finite j_max, and if they are all MOTION_LINE or none is; any other is refused with MOTION_COMMON_DURATION. */
#define MOTION_TIME 0 /* arrives together with the group, in the least time in which all can */
#define MOTION_TIME_IF_NECESSARY 1 /* waits at a target at rest; as MOTION_TIME if it has to arrive moving */
#define MOTION_LINE 2 /* the group stays on the straight line between start and target, or the call is refused */
#define MOTION_INDEPENDENT 3 /* the joint's own fastest motion */
#define MOTION_OFF 4 /* not planned: goes on at current.a; target and limits are not used, but have to be initialized */

#define MOTION_NO_JOINT UINT32_MAX /* what motion_plan_joints writes to `joint` when it names none */

typedef struct {
    uint32_t mode, control;
    motion_state current, target;
    motion_limits limits;
} motion_joint;

typedef struct {
    uint32_t count; /* 1 to MOTION_MAX_AXES */
    motion_joint joints[MOTION_MAX_AXES];
} motion_joints;

/* The first `count` trajectories are one for each joint, in order, to read with motion_sample and
 * motion_duration; the others are zero. It is proved that each planned joint in MOTION_POSITION keeps to v_max,
 * within a relative 2e-12, until the last joint has ended, also after its own end.
 *
 * `joint` may be null. Otherwise every call writes to it: after an error the place in `joints`, from 0 on, of a joint
 * that caused it, or MOTION_NO_JOINT if the error is not about one joint (the count, a null pointer, or a group that has no
 * motion together although each joint has one alone), and after MOTION_OK MOTION_NO_JOINT. */
uint32_t motion_plan_joints(const motion_joints *MOTION_RESTRICT input, motion_trajectories *MOTION_RESTRICT out,
                            uint32_t *MOTION_RESTRICT joint);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_H */
