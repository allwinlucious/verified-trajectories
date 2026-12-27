/* Questions about a planned motion: its least and greatest position, when it is first at a position or has a speed, and
 * its phases. The rules for pointers and threads are those of motion.h. The answers are specified, and what is proved is said, in
 * spec/motion.md, chapter 8.
 *
 * The motion is the one of the exact phases, at every real time from 0 to its end. Every number is one exact number,
 * rounded once in the direction given here, so its error is less than one unit in the last place.
 *
 * A motion that begins with a way back into the limits (motion_recovery is more than 0) is refused by all of them with
 * MOTION_INVALID_INPUT: they are answered for a motion within its limits only. */
#ifndef MOTION_QUERIES_H
#define MOTION_QUERIES_H

#include "motion.h"

#ifdef __cplusplus
extern "C" {
#endif

/* least is rounded down and greatest up: the motion is between the two at every instant. Beyond the finite numbers they
 * are -INFINITY and INFINITY. least_at and greatest_at are the first times there, rounded down. */
typedef struct {
    double least, least_at, greatest, greatest_at;
} motion_range;

/* The least and the greatest position of the motion between its start and its end. The target that motion_sample gives
 * from the end on is not part of it: in position control the phases end near it, not always on it. A motion that takes no
 * time, as that of a joint that is off, has its start alone, although motion_sample goes on from there. MOTION_INVALID_INPUT
 * is only for words that are not a motion, for times too large for a double, and for a motion with a way back. No other motion that the
 * library planned is refused. */
uint32_t motion_extrema(const motion_trajectory *MOTION_RESTRICT trajectory, motion_range *MOTION_RESTRICT out);

/* found is 1 and time holds the time, or found is 0 and time is 0. */
typedef struct {
    uint32_t found;
    double time;
} motion_instant;

/* The first time from `after` on at which the motion is at `position`, rounded down: at that time the motion may not be there
 * yet, but it is before the next double. That there is no such time is an answer, not an error: MOTION_OK with
 * found = 0. If `position` is the target of position control and the motion ends as near to it as its solver promises,
 * the end counts as being there. That is proved for the motions that take time: for every one of motion_plan_axes, for one of motion_plan from
 * rest to rest if target.p - current.p is exactly a double (without a jerk limit also 0 or at least 2^-74 in size) and no limit is INFINITY or 0, and without
 * a jerk limit for every one that has one speed from its start to its end, as where the speed jumps. For the other planned
 * motions it is tested only, except next to a jump of the least time. MOTION_INVALID_INPUT is for words that are not a motion, a position that is not finite, a time `after` that is negative or not finite, and a first time too large for a double. */
uint32_t motion_first_time_at(const motion_trajectory *MOTION_RESTRICT trajectory, double position, double after,
                              motion_instant *MOTION_RESTRICT out);

/* The first time from `after` on at which the motion has the speed `speed`, with its sign, in the same way. The speed 0 asks
 * where the motion stands or turns back. Without a limit on the acceleration and the jerk the speed jumps at the start and at the end: the
 * speeds that a jump passes over, and that of the state before the motion, are never found. A motion that takes no time has only the speed that
 * motion_sample gives at 0, and the target speed. The end counts as having the target speed, which motion_sample gives there.
 * A joint that follows another one on a line starts with the speed of that one times its ratio, which can differ from its current.v by a hair.
 * So for the speed current.v the answer can be later than 0, or found = 0. */
uint32_t motion_first_time_at_speed(const motion_trajectory *MOTION_RESTRICT trajectory, double speed, double after,
                                    motion_instant *MOTION_RESTRICT out);

/* The same for a joint among several, from motion_plan_joints: for one with a trajectory of its own the answers are those of
 * the functions above. A joint that moves in a group is at its target at the end, as motion_move_sample says, so in position
 * control `position` equal to that target is always found at the end if not before. The end is that of this joint, not of
 * the last one. MOTION_INVALID_INPUT is also for a `shared` that is neither 0 nor 1. No motion without a way back that motion_plan_joints gave
 * is refused, but the zeros after the last joint are. */
uint32_t motion_move_extrema(const motion_move *MOTION_RESTRICT move, motion_range *MOTION_RESTRICT out);
uint32_t motion_move_first_time_at(const motion_move *MOTION_RESTRICT move, double position, double after,
                                   motion_instant *MOTION_RESTRICT out);
uint32_t motion_move_first_time_at_speed(const motion_move *MOTION_RESTRICT move, double speed, double after,
                                         motion_instant *MOTION_RESTRICT out);

/* A piece of a motion on which the jerk is constant: when it starts, how long it takes, its jerk, and the state at its start.
 * With the exact numbers the motion is p + v u + a u^2 / 2 + jerk u^3 / 6 at the time start + u, for 0 <= u <= length. Each number
 * here is the exact one rounded toward zero, or an infinity with its sign beyond the finite numbers, so motion_sample stays
 * the way to get a state. Without a jerk limit the acceleration jumps between phases, and the jerk is 0 on each. Where
 * the speed jumps too, the motion is one phase with its own speed, not that of the state before it. */
typedef struct {
    double start, length, jerk, p, v, a;
} motion_phase;

/* The first `count` phases are those of the motion, in their order, and zeros follow. */
typedef struct {
    uint64_t count;
    motion_phase phases[18];
} motion_phase_list;

/* The phases that take time: at most 7, none for a motion that takes no time. MOTION_INVALID_INPUT is only for a null pointer and
 * for words that are not a motion, and a motion with a way back. */
uint32_t motion_phases(const motion_trajectory *MOTION_RESTRICT trajectory, motion_phase_list *MOTION_RESTRICT out);

/* The same for a joint among several: at most 18. One that moves in a group follows a mix of two motions, and a phase ends where
 * either of them switches, so two neighbors can have the same jerk. */
uint32_t motion_move_phases(const motion_move *MOTION_RESTRICT move, motion_phase_list *MOTION_RESTRICT out);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_QUERIES_H */
