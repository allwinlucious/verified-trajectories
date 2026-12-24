/* The online loop and the protective stop of the motion library, for C and C++. One joint: call
 * motion_controller_update once per control cycle. The behaviour is specified in
 * spec/library-and-online-loop.md, whose section "The controller" says what is proved.
 *
 * The caller owns the memory of a controller. It is plain data: copy it to save it. The library
 * keeps nothing between calls. A pointer must be null or point to a whole struct of its type, and
 * the structs of one call must not overlap. */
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
} motion_output;

/* A controller for a cycle time in seconds, from 1e-6 to 1e3. */
uint32_t motion_controller_init(motion_controller *controller, double cycle);

/* One cycle. The first call plans from input->current. Pass the commanded state back as
 * input->current: while no other field changes either, the same motion is followed, and any change
 * plans again. On anything but MOTION_OK the controller and the output are left as they were. */
uint32_t motion_controller_update(motion_controller *controller, const motion_input *input, motion_output *out);

/* The protective stop: from the next update on, the axis brakes to rest from the last commanded
 * state under these limits, whatever input the updates get, until motion_controller_release. On
 * anything but MOTION_OK (no state commanded yet, limits out of range, a stop of more than
 * 7000 s) the controller is left as it was, and does not stop. */
uint32_t motion_controller_stop(motion_controller *controller, const motion_limits *limits);

/* Ends a protective stop: the next update plans from its input->current. */
uint32_t motion_controller_release(motion_controller *controller);

/* The fastest stop from a state, as a trajectory for motion_sample. */
uint32_t motion_stop(const motion_state *state, const motion_limits *limits, motion_trajectory *out);

#ifdef __cplusplus
}
#endif

#endif /* MOTION_CONTROLLER_H */
