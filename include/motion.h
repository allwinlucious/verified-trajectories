/* The C interface of the motion library: one joint, planned and sampled. It can be included
 * from C and C++. The behaviour is specified in spec/library-and-online-loop.md, whose section
 * "The first version" says what is proved and what is not.
 *
 * The library computes with the structs that are passed to it and keeps nothing between
 * calls. A pointer must be null or point to a whole struct of its type. */
#ifndef MOTION_H
#define MOTION_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* motion_input.control */
#define MOTION_POSITION 0 /* reach target.p, target.v and target.a */
#define MOTION_VELOCITY 1 /* reach target.v and target.a; the position is not controlled */

/* What the functions return. On anything but MOTION_OK the output is left as it was. */
#define MOTION_OK 0
#define MOTION_INVALID_INPUT 1
/* The fastest motion takes more than 7000 s. Between moving states under a jerk limit, with no
 * acceleration at either end, also one that takes 7000 s to within rounding (a relative 2^-52). */
#define MOTION_TRAJECTORY_DURATION 2

typedef struct {
    double p, v, a;
} motion_state;

/* Positive limits, in [1e-6, 1e9). j_max = INFINITY means no jerk limit, and then
 * target.a must be 0 and current.a is not used. */
typedef struct {
    double v_max, a_max, j_max;
} motion_limits;

typedef struct {
    uint32_t control;
    motion_state current, target;
    motion_limits limits;
} motion_input;

/* A planned motion. Plain data to copy and keep; only motion_plan should fill it in. Words that
 * are not a trajectory (an infinity or a NaN among them, a row that does not exist, a jerk that is
 * not positive) are refused by motion_sample and motion_duration with MOTION_INVALID_INPUT. */
typedef struct {
    uint32_t row, flip;
    uint64_t words[13];
} motion_trajectory;

/* Plans a motion from input->current to input->target under input->limits: the solver for the
 * input answers, under its proved contract. It is proved that what motion_sample returns for
 * the answered motion stays within the limits and ends on the target, within stated bounds:
 * "The first version" in spec/library-and-online-loop.md. */
uint32_t motion_plan(const motion_input *input, motion_trajectory *out);

/* The position, velocity and acceleration at the time t >= 0, each rounded toward zero.
 * After the end of the motion the target velocity and acceleration are held. */
uint32_t motion_sample(const motion_trajectory *trajectory, double t, motion_state *out);

/* The duration of the motion in seconds, rounded toward zero. */
uint32_t motion_duration(const motion_trajectory *trajectory, double *seconds);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_H */
