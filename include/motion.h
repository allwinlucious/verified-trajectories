/* The C interface of the motion library: one joint or several, planned and sampled. It can be included
 * from C (C89 with <stdint.h>, or later) and C++. The behaviour is specified in spec/motion.md, which says
 * for each promise what is proved and what is not.
 *
 * The library computes with the structs that are passed to it and keeps nothing between
 * calls. The library cannot check these rules for its pointers, and breaking one is undefined:
 *   - A pointer is null or points to a whole, aligned value of its type. Null is refused, except where a function says
 *     that the pointer may be null.
 *   - An array is passed as a pointer and the number of values that it points to, which are whole and aligned. With the number 0 the
 *     pointer may be null. A NULL ARRAY WITH ANOTHER NUMBER IS NOT REFUSED: it is undefined.
 *   - What a const pointer points to is initialized. An output need not be.
 *   - The outputs of a call do not overlap its input or each other.
 *
 * Any thread may call it (calls on one controller must not overlap, see motion_controller.h), but
 * not a signal handler: one that interrupts another call can
 * crash. A thread's first call maps an 8 MiB stack, and the process dies if there is no
 * memory for it.
 *
 * Every function first checks the floating-point settings of the thread that calls it, and refuses with
 * MOTION_FLOAT_SETTINGS if they are not the default ones. */
#ifndef MOTION_H
#define MOTION_H

#include <stddef.h>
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
/* The library found no answer within the 7000 s cap. The request keeps the input rules apart from a start that permits recovery.
 * For an untimed joint on its own or a stop the cap applies separately to recovery and the main motion.
 * A group waiting for recovery or a joint with a timing has 7000 s for both parts together.
 * It can miss a motion. Conversely, an answer within the allowed error can be short even if reaching the exact target
 * would take longer than 7000 s. For a stop or a change of speed as defined in spec/motion.md, this error means every
 * such motion takes longer than 7000 s for the part that failed. For one position move from rest to rest with zero tolerance, distinct positions
 * of magnitude at most 2^996 and all three limits given and equal in both directions, this error means every motion takes at least
 * 7000*(1 - 2^-43) s. A stop from an acceleration within finite limits is never missed. */
#define MOTION_TRAJECTORY_DURATION 2
/* motion_plan_joints and motion_joints_controller.h only: several joints have to stay on a line, and one is not on
 * it, or no motion there is within the limits of all. */
#define MOTION_NO_LINE 3
/* The same two only: a joint that has ended would pass its speed limit before the last one ends. */
#define MOTION_SPEED_LIMIT 4
/* Only motion_replan: go on with the motion that is held. */
#define MOTION_KEPT 5
/* Only for a joint with a limit that is INFINITY or 0 (motion_limits); not from motion_plan_axes. */
#define MOTION_NO_MOTION 6 /* a limit is 0, and no motion of any duration keeps to the limits */
/* Neither the acceleration nor the jerk is limited, and no speed limit gives a shortest time: v_max is INFINITY too, or the
 * control is MOTION_VELOCITY, which reads none. */
#define MOTION_UNBOUNDED 7
/* The request keeps every rule, and no motion was found that needs only numbers below 1e9 where there is no limit; or what a limit of 0 keeps as it is, a speed or an
 * acceleration, is not from 1e-6 to below 1e9 in size. */
#define MOTION_LIMIT_RANGE 8
/* From every function: this thread rounds other than to nearest, or flushes subnormal numbers to zero (flush-to-zero, denormals-are-zero),
 * so nothing that is stated about the answers would hold. Loading code that was built with -ffast-math can do that. The library never changes
 * the settings: restore them with fesetenv(FE_DFL_ENV) or _mm_setcsr, and call again. Nothing was written, except MOTION_NO_JOINT to an
 * output `joint`. It does not depend on the arguments. A motion or a controller is as good as before. */
#define MOTION_FLOAT_SETTINGS 9

typedef struct {
    double p, v, a;
} motion_state;

/* Limits in [1e-6, 1e9). MOTION_VELOCITY does not read v_max. For one joint each may instead be INFINITY, for no
 * limit, or 0, for what must never change: v_max = 0 is a joint that must not move, a_max = 0 one that keeps its speed.
 * In MOTION_POSITION with finite v_max and both a_max and j_max INFINITY, a joint at rest within tolerance of a target at rest stays there.
 * Otherwise the speed jumps and the motion goes at v_max to the target. A sample at a jump
 * gives the speed after it, at t = 0 already that of the motion and from the end on the target's, and the acceleration is 0.
 * If current.v is past v_max the joint is first brought back, as from any state outside the limits: a hold at
 * the largest number below 1e9 as acceleration, about 1e-9 s for each m/s past it.
 * Other finite values are refused, also from 1e9 on. With j_max = INFINITY target.a must be 0 and current.a is not used, except for a joint with MOTION_LINE
 * beside others: pass the acceleration that it has. Where the speeds of the group are near 0 and neither the targets nor the ways tell how fast it moves
 * for each other one, its acceleration does. Without it the call can be refused with MOTION_NO_LINE, or the ratio can be off. The exception is a joint that is
 * exactly at its target, at rest: it stands and does not count, whatever its acceleration is.
 * motion_axis takes neither INFINITY nor 0.
 *
 * v_min and a_min are the limits in the negative direction. 0 means the same as the other direction, -v_max or -a_max, so {1, 3, 20} has equal
 * limits. In C a variable that is filled in field by field needs these two set as well; from C++14 on they start as 0.
 * Otherwise they are negative, from -1e-6 to above -1e9, and v_max, a_max and j_max are in [1e-6, 1e9) too: neither INFINITY nor 0.
 * MOTION_VELOCITY does not read v_min. With one that is read different from the other direction:
 *   - a current state past the allowed excess gets a way back. MOTION_POSITION requires
 *     2 j_max (v_max - v_min) >= max(a_max squared, a_min squared), using -v_max for a v_min set to zero.
 *   - after any recovery a passes its limits by at most 2e-12 of the larger of the two, and in MOTION_POSITION, until the motion ends, v its limits by 2e-11;
 *   - motion_plan_joints and both controllers take it together with other joints, on a line too, with a minimum duration and with whole cycles.
 *     Planning them takes several times as long as with equal limits: docs/library.md, "Limits for each direction".
 *     A line shared with such a joint has no way back. MOTION_NO_LINE if any joint on it or the line itself starts outside its limits.
 *     motion_plan_axes does not take them: MOTION_INVALID_INPUT. On a line, a joint without v_max or a_max next to one whose limits differ can be MOTION_LIMIT_RANGE. */
typedef struct motion_limits {
    double v_max, a_max, j_max;
#if defined(__cplusplus) && __cplusplus >= 201402L
    double v_min = 0, a_min = 0;
#else
    double v_min, a_min;
#endif
} motion_limits;

/* Every value that is read must be finite, except the limits, which may be INFINITY as motion_limits says.
 * In position control tolerance is an extra distance allowed at the end of each move, in the unit of p.
 * It must be between 0 and 1e9 inclusive. Initialize the whole request to get 0 by default.
 * MOTION_VELOCITY does not read target.p or tolerance.
 * |target.a| must be at most a_max and, in position control, |target.v| at most v_max; with v_min and a_min, target.a and target.v must be between
 * the two limits, and so must each speed below. In position control
 * with a jerk limit, the speed at which the acceleration could be 0 before the target must be within v_max too:
 *     |v - a |a| / (2 j_max)| <= v_max   for the target
 * Anything else is MOTION_INVALID_INPUT.
 *
 * The current state is within the limits if, up to a relative 1e-12, |a| <= a_max and, in position control, |v| <= v_max and,
 * with a jerk limit, |v + a |a| / (2 j_max)| <= v_max: it can stop without passing v_max. From a state outside them motion_plan,
 * motion_replan, motion_stop and motion_plan_joints first bring the joint back, see motion_recovery. motion_stop does so only with a finite j_max and from an acceleration outside
 * its limits, above or below, by more than that 1e-12, with the acceleration limit on that side. Not every such start has a motion: the way back may take more than 7000 s, for example. With a limit of 0 a state outside the limits is MOTION_NO_MOTION instead.
 *
 * If the current state and the target are both in motion, a rounded current state can miss a limit by a hair and need a
 * long detour. Where that saves at least 2^-10 of the time, the plan may raise v_max, a_max and j_max by up to 1024 units in the last
 * place each, the same number for all, and to less than 1e9. Speed, acceleration and jerk then pass the limits by at most a relative
 * 1e-12 in all. INFINITY stays INFINITY. A detour can be left all the same. Nothing is raised
 *   - for a current state that passes a limit by more than about 2.3e-13 (relative), the speeds above included. One outside the limits
 *     gets back within the limits as given, and the motion from there on can be raised,
 *   - in position control with a finite v_max above 999999999: give INFINITY there if no speed limit is meant,
 *   - for one joint with a limit of 0. In a group that limit stays 0, and the other limits are still raised.
 * In every cycle use motion_replan or a controller, not motion_plan: each plan uses up some of that room. */
typedef struct motion_input {
    uint32_t control;
    motion_state current, target;
    motion_limits limits;
#if defined(__cplusplus) && __cplusplus >= 201402L
    double tolerance = (0);
#else
    double tolerance;
#endif
} motion_input;

/* A planned motion. Plain data to copy and keep; only motion_plan, motion_plan_axes
 * and motion_replan should fill it in. Words that are not a trajectory (an infinity
 * or a NaN among them, a row that does not exist, a flip other than 0 or 1, a jerk that is not
 * positive, a phase of negative length) are refused by motion_sample, motion_duration, motion_jerk and motion_recovery with
 * MOTION_INVALID_INPUT, and so are words of a way back that are none, such as a negative time, or one that is not 0 where there is no
 * way back. They are refused at every time t, whichever part of the motion it is in. */
typedef struct {
    uint32_t row, flip;
    uint64_t words[13];
    uint32_t lead, down; /* the way back into the limits before that motion; all 0 if there is none */
    uint64_t way[6];
} motion_trajectory;

/* Plans a motion from input->current to input->target under input->limits. It is proved that what motion_sample returns for
 * the answered motion stays within the limits and ends on the target, within stated bounds:
 * "Promise: within the limits" and "the least time, on the target" in spec/motion.md. The speed limit is one of them in
 * MOTION_POSITION only: MOTION_VELOCITY does not read v_max.
 *
 * From a current state outside the limits the joint first gets back within them, and then takes the fastest motion from there.
 * Where position limits differ, a speed range too narrow for the return is MOTION_INVALID_INPUT (see motion_limits).
 * In general the way back is not the shortest of all: it is compared with ways that take the excess of the acceleration away at the full
 * jerk. "Promise: the way back is the shortest of its kind" in spec/motion.md has the exact condition. The two parts together need not be the
 * shortest either. A start that is so far outside that a rounding step of binary64 is
 * large against the limits is MOTION_INVALID_INPUT, although motion_check then names only one of the rules 17 to 19.
 * A caller who wants no such motion asks motion_check: the rules 17 to 19 say that the current state is outside.
 *
 * To follow a plan, keep it and sample it at growing times. A loop that calls motion_plan in every cycle
 * from its rounded sample may never reach a target that moves: the least time jumps, and a state a
 * rounding error away can need a detour. Such a loop calls motion_replan instead.
 *
 * The least time jumps at some targets, so that a rounding error can cost a detour. The answer is compared with every motion that ends within
 * half of what an end may miss, so a short motion that ends that near is not passed over for a detour. In position control
 * the error includes tolerance and a share of v_max times the duration, so give the speed limit that the joint has, or INFINITY for none, and no large number in place of one. With a jerk limit and tolerance 0, from rest to
 * rest only a motion to exactly the target counts: "Promise: the least time, on the target" in spec/motion.md. The limits may be raised by a hair to save a detour.
 * What is proved and tested of this is in "What is missing" in docs/library.md. */
uint32_t motion_plan(const motion_input *MOTION_RESTRICT input, motion_trajectory *MOTION_RESTRICT out);

/* A motion that is followed and the input it was planned for. Only motion_replan should write to it.
 * Each joint needs its own, with its own count. */
typedef struct {
    motion_input input;
    motion_trajectory trajectory;
} motion_held;

/* Plans in every cycle, for a loop that must arrive:
 *     motion_held held = {0};              // nothing is held yet
 *     uint64_t count = 0;                  // the cycles commanded of the motion held
 *     // in every cycle, with the last commanded state in input.current:
 *     uint32_t code = motion_replan(&held, count, cycle, &input);
 *     if (code == MOTION_OK) count = 1; else if (code == MOTION_KEPT) count++; else ...
 *     if (motion_sample(&held.trajectory, (double)count * cycle, &input.current) != MOTION_OK) ...  // no state
 *     // else command input.current
 * The answer is one of:
 *   MOTION_KEPT  go on with the motion held: *held is as it was.
 *   MOTION_OK    follow a new motion from its first cycle on: *held is that motion, with *input.
 * Each joint has its own motion_held and its own count. Joints that share one replace each other's motion:
 * every call then plans afresh, and one joint can be sent the state of another.
 *
 * It keeps the rest of the motion held only when all of this holds:
 *   *input has the control, target, tolerance and limits that the motion was planned for, as numbers and in every
 *     field that is read. So a changed target, tolerance or limit always gives a new motion, or an error;
 *   the current state is what motion_sample gives for the motion held at (double)count * cycle, the
 *     product rounded to nearest, and count is at most 2^53. A state that differs at all from the
 *     commanded one, such as a measured one, is a new state;
 *   no motion that motion_plan gives for *input is strictly shorter than that rest.
 * Else it answers as motion_plan does, from the current state. So a wrong count or another cycle time
 * leads to a new motion and not to a jump. `input` must not point into *held.
 *
 * After an error *held is as it was: it still belongs to the last input that was answered. Do not sample at the
 * old count again: that commands the same position in every cycle, a dead stop from any speed. Either go on
 * with the motion held, under the limits it was planned for: count++, then sample. Or stop: plan the stop
 * from the last commanded state with motion_stop (motion_controller.h) and follow that.
 *
 * `cycle` is the nominal period of the loop, from 1e-6 to 1e3 s, and has to be the same in every call: do not
 * pass a measured one. Each change of it gives a new motion from a rounded state, which near a target
 * that moves can be a detour, so the loop can fail to arrive.
 *
 * It is proved that a kept rest stays within the limits of *input, with the room that motion_plan has, if only
 * motion_replan wrote *held (MOTION_VELOCITY does not read v_max). It is also proved that a loop which passes the
 * commanded state back and changes nothing else, and in which motion_sample answers in every cycle, has less time
 * left after every cycle, by at least `cycle`, and so its motion ends. motion_sample gives no state if one is too
 * large for a double. With positive tolerance the joint continues from the position reached.
 * A sample after the end can be past target.p. The theorem is `arrives`: in
 * rattle/motion/proofs/Arrives.antt for motions without a way back into the limits, and in
 * rattle/outside/proofs/Arrives.antt for all, the way back counted in the time left. The end is met by
 * count * cycle, exactly. Where the rounded product is less, the state commanded there can still be a rounding
 * error of time before the end; the next is not. */
uint32_t motion_replan(motion_held *MOTION_RESTRICT held, uint64_t count, double cycle,
                       const motion_input *MOTION_RESTRICT input);

/* The position, velocity and acceleration at the time t >= 0, each rounded toward zero.
 * After the end of the motion, for t > 0, the target acceleration is held; if it is 0, so is the
 * target velocity. A motion of duration 0 still gives the current state at t = 0.
 * Without a jerk limit the acceleration jumps: at a switch it is that of the phase which begins there, and at t = 0 that of
 * the first one. */
uint32_t motion_sample(const motion_trajectory *MOTION_RESTRICT trajectory, double t,
                       motion_state *MOTION_RESTRICT out);

/* The duration of the motion in seconds, rounded toward zero. That of a motion with a way back is rounded up, so that
 * motion_recovery never exceeds it. */
uint32_t motion_duration(const motion_trajectory *MOTION_RESTRICT trajectory,
                         double *MOTION_RESTRICT seconds);

/* The time until which the motion may be past a limit, rounded up: 0 if it began within the limits. Until then the jerk limit
 * holds, and from then on, a sample at this very number included, every limit does. It is part of the
 * duration: never more than what motion_duration gives. */
uint32_t motion_recovery(const motion_trajectory *MOTION_RESTRICT trajectory, double *MOTION_RESTRICT seconds);

/* The jerk from the time t >= 0 on, exactly: 0, or the trajectory's jerk with its sign. At a switch it is that of the
 * phase which begins there, and from the end of the motion on it is 0. Without a jerk limit the acceleration jumps
 * at the switches, and the jerk is 0 at every time. Where the acceleration or the speed jumps the jerk would be infinite:
 * this is the jerk right after the jump, 0 without a jerk limit. A motion that takes no time has the jerk 0. On the way back
 * into the limits it is j_max with its sign, and 0 while the joint only waits for its speed to come down. */
uint32_t motion_jerk(const motion_trajectory *MOTION_RESTRICT trajectory, double t, double *MOTION_RESTRICT jerk);

/* Why an input is MOTION_INVALID_INPUT: motion_reason.rule. The rules are checked in the order written here. "Past a limit" is by
 * more than motion_input allows. Duration alone breaks none of them,
 * nor does an input that gets MOTION_NO_MOTION, MOTION_UNBOUNDED or MOTION_LIMIT_RANGE. */
#define MOTION_RULE_NONE 0 /* the input is accepted */
#define MOTION_RULE_CONTROL 1 /* control is neither MOTION_POSITION nor MOTION_VELOCITY */
#define MOTION_RULE_LINE 2 /* `line` of several joints is neither 0 nor 1 */
#define MOTION_RULE_JOINTS 3 /* there are no joints */
#define MOTION_RULE_SPEED_LIMIT 4 /* v_max is not in [1e-6, 1e9), nor, for one joint, 0 or INFINITY; or v_min is not a limit for this function */
#define MOTION_RULE_ACCELERATION_LIMIT 5 /* the same of a_max */
#define MOTION_RULE_JERK_LIMIT 6 /* the same of j_max */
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
#define MOTION_RULE_TOLERANCE 21 /* tolerance must be between 0 and 1e9 inclusive */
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
 * null pointer is MOTION_INVALID_INPUT, and only changed settings are MOTION_FLOAT_SETTINGS. The rules 17 to 19 say that the current state is outside the limits. motion_plan then recovers
 * first, and refuses the input as invalid only if differing position limits fail the width test in motion_limits, the target breaks rule 20 too, a number on the way is too large for a double, or the start is
 * so far outside that a rounding step is large against the limits. With equal limits that can be so from about 4e8 on for the product of two
 * factors: that of the acceleration past its limit, and that of the speed past v_max. The speed is the one that has to come down, so
 * with a jerk limit the one that the joint reaches while its acceleration is taken away, |v + a |a| / (2 j_max)|, also where current.v
 * is 0. A factor counts as 1 where the limit holds, and in MOTION_POSITION with a jerk limit that of the acceleration is against the
 * smaller of a_max and 2 sqrt(j_max v_max). In MOTION_VELOCITY only the acceleration counts.
 * For every other
 * input it is proved that rule is not 0 exactly when motion_plan returns MOTION_INVALID_INPUT. For a joint that motion_plan_joints names with MOTION_INVALID_INPUT and that is
 * not MOTION_OFF, ask about its control, current, target and limits. Rule 0 for such a joint means that motion_plan takes it
 * alone, but not joints that arrive together: a limit of 0 keeps its acceleration at a size that is not 0 and below 1e-6, or its speed or
 * acceleration at 1e9 or more. */
uint32_t motion_check(const motion_input *MOTION_RESTRICT input, motion_reason *MOTION_RESTRICT reason);

/* Several joints, as many as there are. Each is at rest at `start` and comes to rest at `target`, all in one duration up to
 * rounding. Every limit has to be in [1e-6, 1e9), also for motion_check_axes and motion_shortest_times: a motion_trajectory has room
 * only for a motion from rest to rest under all three limits. motion_plan_joints takes infinite and zero limits. */
typedef struct {
    double start, target;
    motion_limits limits;
} motion_axis;

/* Plans the joints together: the planner answers under a proved contract. `line` is 1 if the joints stay on
 * the straight line between start and target, and 0 for each its own way. `out` gets one trajectory for each joint, in order, to read with
 * motion_sample and motion_duration, and out_count has to be count. A joint that has almost nothing to move may stay still, and then its
 * duration is 0. No joints are MOTION_INVALID_INPUT. */
uint32_t motion_plan_axes(const motion_axis *MOTION_RESTRICT axes, size_t count, uint32_t line,
                          motion_trajectory *MOTION_RESTRICT out, size_t out_count);

/* As motion_check, for motion_plan_axes: the first joint that breaks a rule, and the first that it breaks. */
uint32_t motion_check_axes(const motion_axis *MOTION_RESTRICT axes, size_t count, uint32_t line, motion_reason *MOTION_RESTRICT reason);

/* The time that each joint would need alone, under its own limits, rounded toward zero; times_count has to be count.
 * The largest is the common duration of motion_plan_axes with line = 0, up to rounding. It refuses as invalid
 * what motion_plan_axes does, and returns MOTION_TRAJECTORY_DURATION if no answer within 7000 s was found for some joint alone. */
uint32_t motion_shortest_times(const motion_axis *MOTION_RESTRICT axes, size_t count, double *MOTION_RESTRICT times, size_t times_count);

/* Joint modes: several joints in one call, each controlled by position or by velocity and each with its own mode, from any
 * state of motion to any other. All start at the same instant. Chapter 5 of spec/motion.md says what
 * each mode promises.
 *
 * The joints with MOTION_TIME or MOTION_LINE, and those with MOTION_TIME_IF_NECESSARY that have to arrive moving, are
 * one group. A joint that is at rest at its target already stays there and is not part of it. The group arrives together in the
 * least time in which it can, up to a relative 2^-38 and 2^-40 s: for 4 s that is 15.5 ps. A longer time is found instead where a shorter one is missed, which is rare
 * (chapter 12 of spec/motion.md). A group of one joint takes its own fastest motion. Several joints with MOTION_LINE that
 * start or arrive moving need states on one line: the same control, and speeds, accelerations and ways in one ratio, up to
 * rounding. Otherwise the call is refused with MOTION_NO_LINE. Limits may be INFINITY or 0 in a
 * group too. A limit of 0 can leave a joint one duration only: the group takes it, or gets MOTION_TRAJECTORY_DURATION without a joint
 * if another one cannot. The speed of a joint with neither a_max nor j_max jumps, as in motion_plan, but not on a line. Position control
 * without any limit is MOTION_UNBOUNDED in a group, also in the target state. A joint without a jerk limit in a group
 * may miss the position of its target by tolerance plus 2^-48 * v_max * T, by 2^-49 of how far both positions are from 0 if it starts or ends in motion,
 * and by the rounding 8 * 2^-53 * s * T, where s is its greatest speed on the way and T the duration. MOTION_LIMIT_RANGE is
 * also for a group that might be faster with 1e9 or more where there is no limit, and whose other joints do not need the time by
 * themselves. Joints on a line get it, without the name of a joint, also if they might need that much to have a motion there,
 * or if none of them has an acceleration or a jerk limit.
 *
 * Two modes differ only in who waits for a joint that has to arrive moving, one with a target speed or acceleration that is not
 * zero. With MOTION_MOVING_TOGETHER on every joint, the joints that arrive moving arrive together, and the others each as
 * soon as they can. With MOTION_ALL_IF_MOVING on every joint, all arrive together as soon as one of them arrives moving, and
 * each as soon as it can if none does. A joint that is MOTION_OFF or MOTION_INDEPENDENT neither waits nor is waited for.
 *
 * A joint whose current state is outside its limits first gets back within them by itself, as in motion_plan. Then the group arrives together, in the least common time that is left to all of them: chapter 4
 * of spec/motion.md says what is least. min_duration and cycle are about the whole motion, the way back included.
 * Several joints on a line get back together and stay on it, unless such a limit of any of them differs by direction (motion_limits says which error that is): all with the same recovery, under the limits that
 * hold for all of them. One of them
 * leads, and the others move at their ratios to it. So until motion_recovery ends, a joint with a j_max of INFINITY has the acceleration of the one that leads times
 * its ratio, which can pass its own a_max, also if it starts within its limits. Their states have to be on one line, as for a start within the limits, or the call is refused with MOTION_NO_LINE and the
 * joint is named. If the group waits for a way back, a joint of it with a v_max or an a_max of INFINITY is refused with MOTION_LIMIT_RANGE,
 * as in every group, only where it might need 1e9 or more to be faster. */
#define MOTION_TIME 0 /* arrives together with the group, in the least time in which all can */
#define MOTION_TIME_IF_NECESSARY 1 /* waits at a target at rest; as MOTION_TIME if it has to arrive moving */
#define MOTION_MOVING_TOGETHER MOTION_TIME_IF_NECESSARY /* another name for it: only those that arrive moving arrive together */
#define MOTION_LINE 2 /* the group stays on the straight line between start and target, or the call is refused */
#define MOTION_INDEPENDENT 3 /* the joint's own fastest motion */
#define MOTION_OFF 4 /* not planned: goes on at current.a; target and limits are not used, but have to be initialized */
#define MOTION_ALL_IF_MOVING 5 /* as MOTION_TIME if some joint of the list arrives moving, and else as MOTION_INDEPENDENT */

#define MOTION_NO_JOINT UINT32_MAX /* what motion_plan_joints writes to `joint` when it names none */

typedef struct motion_joint {
    uint32_t mode, control;
    motion_state current, target;
    motion_limits limits;
#if defined(__cplusplus) && __cplusplus >= 201402L
    double tolerance = (0);
#else
    double tolerance;
#endif
} motion_joint;

/* The two settings are about the group, and are not read if there is none. 0 is no setting. With one, the group arrives at
 * the first time that is possible, not before min_duration and, with a cycle, after a whole number of control cycles. */
typedef struct {
    double min_duration; /* seconds */
    double cycle; /* the length of a control cycle in seconds */
} motion_joints_settings;

/* The motion of one of several joints, to read with the two functions below. Plain data to copy and keep; only
 * motion_plan_joints should fill it in. */
typedef struct {
    uint32_t shared, spare;
    uint64_t words[41];
    uint32_t lead, down;
    uint64_t way[6];
} motion_move;

/* `out` gets one motion for each joint, in order, and out_count has to be count. `settings` may be null, for no setting.
 *
 * `cycles` may be null. Otherwise it gets the number of control cycles in which the group arrives; 0 without the setting or a group, and also
 * for a group that is at its targets at once. The duration is cycles * cycle rounded up to a double, so it can be one rounding step more
 * than that product in C. Count the cycles, and read the last state at the duration:
 *     for (uint64_t k = 1; k <= cycles; k++)
 *         motion_moves_sample(out, count, k < cycles ? k * cycle : duration, states, count);
 * A loop "while (k * cycle < duration)" runs one cycle more for about half of all numbers.
 *
 * It is proved that each planned joint in MOTION_POSITION keeps to v_max, within a relative 2e-12, from the end
 * of its way back until the last joint has ended, also after its own end. For a joint of a group that end itself is left out of this proof: there
 * the joint is in the state in which its way back ends, for which it is proved apart that it is within the limits.
 *
 * Where some joint starts in motion and some target is in motion, the limits of all joints of the group may be raised to save a detour, all by the
 * same number of units in the last place, as motion_plan raises those of one. That includes a joint of the group that itself starts or arrives
 * at rest. Only a joint that starts more than about 2.3e-13 past a limit or, in position control, has a finite v_max above 999999999 keeps
 * its limits, and the others are raised all the same. A limit of 0 stays 0, and the other limits of its joint are raised. Speed and
 * acceleration then pass the limits by at most a relative 1e-12 in all, or 2e-12 for a joint with MOTION_LINE, for one that starts more than
 * about 2.3e-13 past a limit, and for one that goes on as it is because a limit is 0 or, in MOTION_VELOCITY, a_max and j_max are INFINITY.
 *
 * Do not call this in every cycle from the rounded states of the last plan: joints whose targets are in motion may then never arrive.
 * Keep the plan and sample it, or use the controller of motion_joints_controller.h.
 *
 * Between the start and the end of the motion of a moving group, both left out, the acceleration of a joint changes no faster than j_max
 * allows, or than j_max allows within a relative 1e-12 if the limits were raised. That is proved.
 *
 * `joint` may be null. Otherwise every call writes to it: after an error the place in `joints`, from 0 on, of a joint
 * that caused it, or MOTION_NO_JOINT if the error is not about one joint (the number of joints or of places in `out`, a setting, or a group
 * that has no motion together although each joint has one alone), and after MOTION_OK MOTION_NO_JOINT. If the mode or the control of a joint
 * does not exist, the first such joint is named, also if a setting is wrong too. */
uint32_t motion_plan_joints(const motion_joint *MOTION_RESTRICT joints, size_t count,
                            const motion_joints_settings *MOTION_RESTRICT settings, motion_move *MOTION_RESTRICT out, size_t out_count,
                            uint64_t *MOTION_RESTRICT cycles, uint32_t *MOTION_RESTRICT joint);

/* As motion_sample, motion_duration and motion_recovery, for one of several joints. All joints of a moving group have the same duration, as
 * the same double: the common time, also of a joint that began outside its limits. */
uint32_t motion_move_sample(const motion_move *MOTION_RESTRICT move, double t, motion_state *MOTION_RESTRICT out);
uint32_t motion_move_duration(const motion_move *MOTION_RESTRICT move, double *MOTION_RESTRICT seconds);
uint32_t motion_move_recovery(const motion_move *MOTION_RESTRICT move, double *MOTION_RESTRICT seconds);

/* The states of all joints of a plan at the time t, in order: for each joint the state and the errors of motion_move_sample. For
 * several joints in motion this mostly takes less time than one call for each. Without joints, or with an out_count that is not count, the answer is MOTION_INVALID_INPUT and nothing is written. If a
 * joint has an error, the call returns that of the first such joint: the joints before it have their states, and the other places are as
 * they were. */
uint32_t motion_moves_sample(const motion_move *MOTION_RESTRICT moves, size_t count, double t, motion_state *MOTION_RESTRICT out, size_t out_count);

/* The jerk from the time t >= 0 on, as motion_jerk, for one of several joints. In a moving group it is rounded toward zero:
 * there it is a mix of two motions, scaled on a line, and changes where either of them switches. On the way back into the limits it is that
 * of motion_jerk. */
uint32_t motion_move_jerk(const motion_move *MOTION_RESTRICT move, double t, double *MOTION_RESTRICT jerk);

/* When the first joint of a plan ends and when the last one does, in seconds, and which joints those are (the smallest place where several end
 * at the same exact time). */
typedef struct {
    double first, last;
    uint64_t first_joint, last_joint;
} motion_span;

/* The duration of a whole plan is `last`: from then on all of its joints have ended. `first` is less where they arrive
 * separately: with MOTION_INDEPENDENT or MOTION_TIME_IF_NECESSARY, and for a joint that is off or at its target already, which ends at 0.
 * The joints of a group of motion_plan_joints have the same duration, as the same double. Those of motion_plan_axes arrive together too, but
 * their durations can differ by rounding: do not ask first == last to learn whether joints arrived together. The motions are compared
 * exactly, and both times are what motion_move_duration gives for that joint. That number is rounded up for a joint with a way back and
 * toward zero for one without, so first can be one rounding step more than last where the two ends are that close.
 * MOTION_INVALID_INPUT for a null `out`, no motions, and words that are not a motion. */
uint32_t motion_moves_duration(const motion_move *MOTION_RESTRICT moves, size_t count, motion_span *MOTION_RESTRICT out);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_H */
