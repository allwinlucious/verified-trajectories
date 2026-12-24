/* The C interface of the motion library: one joint or several, planned and sampled. It can be included
 * from C (C99 or later) and C++. The behaviour is specified in spec/library-and-online-loop.md,
 * whose section "The first version" says what is proved and what is not.
 *
 * The library computes with the structs that are passed to it and keeps nothing between
 * calls. The library cannot check these rules for its pointers, and breaking one is undefined:
 *   - A pointer is null, which is refused, or points to a whole, aligned value of its type.
 *   - What a const pointer points to is initialized. An output need not be.
 *   - The output of a call does not overlap its input.
 *
 * Any thread may call it, but not a signal handler: one that interrupts another call can
 * crash. A thread's first call maps an 8 MiB stack, and the process dies if there is no
 * memory for it. */
#ifndef MOTION_H
#define MOTION_H

#include <stdint.h>

#define MOTION_VERSION "0.1.0"

#ifdef __cplusplus
#define MOTION_RESTRICT __restrict
#else
#define MOTION_RESTRICT restrict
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

/* A planned motion. Plain data to copy and keep; only motion_plan and motion_plan_axes should
 * fill it in. Words that are not a trajectory (an infinity or a NaN among them, a row that does not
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

/* The jerk from the time t >= 0 on, exactly: 0, or the trajectory's jerk with its sign. At a switch it is that of the
 * phase which begins there, and from the end of the motion on it is 0. Without a jerk limit the acceleration jumps
 * at the switches, and the jerk is 0 at every time. A motion that takes no time has the jerk 0. */
uint32_t motion_jerk(const motion_trajectory *MOTION_RESTRICT trajectory, double t, double *MOTION_RESTRICT jerk);

/* Why an input is MOTION_INVALID_INPUT: motion_reason.rule. The rules are checked in this order. "Past a limit" is by
 * more than motion_input allows. A motion longer than 7000 s breaks none of them. */
#define MOTION_RULE_NONE 0 /* the input is accepted */
#define MOTION_RULE_CONTROL 1 /* control is neither MOTION_POSITION nor MOTION_VELOCITY */
#define MOTION_RULE_LINE 2 /* motion_axes.line is neither 0 nor 1 */
#define MOTION_RULE_JOINTS 3 /* motion_axes.count is not from 1 to 32 */
#define MOTION_RULE_SPEED_LIMIT 4 /* v_max is not in [1e-6, 1e9) */
#define MOTION_RULE_ACCELERATION_LIMIT 5 /* a_max is not in [1e-6, 1e9) */
#define MOTION_RULE_JERK_LIMIT 6 /* j_max is not in [1e-6, 1e9) and, for one joint, not +INFINITY either */
#define MOTION_RULE_CURRENT_POSITION 7 /* not finite; the start of a joint */
#define MOTION_RULE_CURRENT_VELOCITY 8 /* not finite */
#define MOTION_RULE_CURRENT_ACCELERATION 9 /* not finite */
#define MOTION_RULE_TARGET_POSITION 10 /* not finite */
#define MOTION_RULE_TARGET_VELOCITY 11 /* not finite */
#define MOTION_RULE_TARGET_ACCELERATION 12 /* not finite */
#define MOTION_RULE_DISTANCE 13 /* target - start is too large for a double */
#define MOTION_RULE_TARGET_NOT_HELD 14 /* no jerk limit, and target.a is not 0: the target cannot be held */
#define MOTION_RULE_TARGET_PAST_SPEED 15 /* |target.v| is past v_max */
#define MOTION_RULE_TARGET_PAST_ACCELERATION 16 /* |target.a| is past a_max */
#define MOTION_RULE_CURRENT_PAST_SPEED 17 /* |current.v| is past v_max */
#define MOTION_RULE_CURRENT_PAST_ACCELERATION 18 /* |current.a| is past a_max */
#define MOTION_RULE_NO_STOP 19 /* removing current.a at j_max takes the speed past v_max */
#define MOTION_RULE_TARGET_UNREACHABLE 20 /* building up target.a at j_max needs a speed past v_max */

typedef struct {
    uint32_t rule; /* MOTION_RULE_... */
    uint32_t joint; /* counted from 0; 0 for one joint */
    double value; /* the value that the rule is about; 0 for the rules 0 to 3 */
    char text[96]; /* the rule in words, ending with a 0; empty for MOTION_RULE_NONE */
} motion_reason;

/* The first rule that the input breaks. It returns MOTION_OK and fills in the reason, also when there is none; only a
 * null pointer is MOTION_INVALID_INPUT. It is proved that rule is not 0 exactly when motion_plan returns
 * MOTION_INVALID_INPUT for this input. */
uint32_t motion_check(const motion_input *MOTION_RESTRICT input, motion_reason *MOTION_RESTRICT reason);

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

/* As motion_check, for motion_plan_axes: the first joint that breaks a rule, and the first that it breaks. */
uint32_t motion_check_axes(const motion_axes *MOTION_RESTRICT input, motion_reason *MOTION_RESTRICT reason);

typedef struct {
    double seconds[MOTION_MAX_AXES];
} motion_times;

/* The time that each joint would need alone, under its own limits, rounded toward zero; the places after the last joint
 * are 0. The largest is the common duration of motion_plan_axes with line = 0, up to rounding. It refuses as invalid
 * what motion_plan_axes does, and returns MOTION_TRAJECTORY_DURATION if some joint alone needs more than 7000 s. */
uint32_t motion_shortest_times(const motion_axes *MOTION_RESTRICT input, motion_times *MOTION_RESTRICT times);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_H */
