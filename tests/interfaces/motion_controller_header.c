/* include/motion_controller.h from C99: the loop, refusals that leave everything as it was, and a protective stop
 * that brakes whatever the input. examples/library/run.sh builds and runs it. */
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

#include "motion_controller.h"

static int failures = 0;

#define CHECK(claim) \
    do { \
        if (!(claim)) { \
            fprintf(stderr, "line %d: %s\n", __LINE__, #claim); \
            failures++; \
        } \
    } while (0)

int main(void) {
    const motion_limits limits = {1, 4, 30, 0, 0};
    motion_input input = {MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30, 0, 0}, 0};
    motion_controller c, before;
    motion_output out, kept;
    motion_trajectory stop;
    motion_state state;
    int cycle;

    /* A controller of zeros is refused until motion_controller_init has made it one. */
    motion_controller zeros = {0};
    CHECK(motion_controller_update(&zeros, &input, &out) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_stop(&zeros, &limits) == MOTION_INVALID_INPUT);

    CHECK(motion_controller_init(NULL, 0.001) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_init(&c, 0.001) == MOTION_OK);
    CHECK(motion_controller_stop(&c, &limits) == MOTION_INVALID_INPUT); /* nothing is commanded yet */

    /* The loop: only the first call plans. */
    for (cycle = 1; cycle <= 300; cycle++) {
        CHECK(motion_controller_update(&c, &input, &out) == MOTION_OK);
        CHECK(out.new_calculation == (cycle == 1) && !out.finished);
        input.current = out.state;
    }
    CHECK(out.state.v > 0.5);

    /* Without a stop, a request that is missing or has no meaning is refused, and nothing changes. */
    before = c;
    kept = out;
    CHECK(motion_controller_update(&c, NULL, &out) == MOTION_INVALID_INPUT);
    input.control = 2;
    CHECK(motion_controller_update(&c, &input, &out) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_update(&c, &input, NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_update(NULL, &input, &out) == MOTION_INVALID_INPUT);

    /* So are the limits of a stop that are out of range, v_max like the others. */
    {
        const double wrong[] = {NAN, -1, -INFINITY, 1e-7, 1e9};
        size_t i;
        state = c.place[0].now.joint.current;
        for (i = 0; i < sizeof wrong / sizeof *wrong; i++) {
            motion_limits bad = limits;
            bad.v_max = wrong[i];
            CHECK(motion_controller_stop(&c, &bad) == MOTION_INVALID_INPUT);
            CHECK(motion_stop(&state, &bad, &stop) == MOTION_INVALID_INPUT);
            bad.v_max = 1;
            bad.a_max = wrong[i];
            CHECK(motion_controller_stop(&c, &bad) == MOTION_INVALID_INPUT);
            bad.a_max = 4;
            bad.j_max = wrong[i];
            CHECK(motion_controller_stop(&c, &bad) == MOTION_INVALID_INPUT);
        }
        {   /* A limit of 0 is no such error, but a moving joint cannot stop with one on the acceleration. */
            motion_limits none = limits;
            none.a_max = 0;
            CHECK(motion_controller_stop(&c, &none) == MOTION_NO_MOTION);
            CHECK(motion_stop(&state, &none, &stop) == MOTION_NO_MOTION);
        }
    }
    CHECK(motion_controller_stop(&c, NULL) == MOTION_INVALID_INPUT);
    CHECK(memcmp(&c, &before, sizeof c) == 0 && memcmp(&out, &kept, sizeof out) == 0);

    /* A stop goes on with no request, one without a meaning, and one full of NaN. */
    CHECK(motion_controller_stop(&c, &limits) == MOTION_OK);
    CHECK(motion_stop(&state, &limits, &stop) == MOTION_OK);
    input.current.p = input.target.p = input.limits.a_max = NAN;
    for (cycle = 1; cycle <= 2000; cycle++) {
        input.control = cycle % 3 ? 2 + (uint32_t)cycle : MOTION_POSITION;
        CHECK(motion_controller_update(&c, cycle % 2 ? NULL : &input, &out) == MOTION_OK);
        CHECK(!out.new_calculation && fabs(out.state.v) <= limits.v_max && fabs(out.state.a) <= limits.a_max);
        if (failures) {
            return 1;
        }
    }
    CHECK(out.finished && out.state.v == 0 && out.state.a == 0);
    /* It has nowhere to put the state without an output, so it waits. */
    before = c;
    CHECK(motion_controller_update(&c, NULL, NULL) == MOTION_INVALID_INPUT);
    CHECK(memcmp(&c, &before, sizeof c) == 0);

    /* The cycle time can change during a stop; one out of range is refused. */
    CHECK(motion_controller_set_cycle(&c, 0.002) == MOTION_OK && c.head.cycle == 0.002);
    before = c;
    CHECK(motion_controller_set_cycle(&c, 0) == MOTION_INVALID_INPUT && motion_controller_set_cycle(&c, NAN) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_set_cycle(NULL, 0.001) == MOTION_INVALID_INPUT && memcmp(&c, &before, sizeof c) == 0);

    /* Released, it reads its input again. */
    CHECK(motion_controller_release(&c) == MOTION_OK && motion_controller_release(NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_controller_update(&c, NULL, &out) == MOTION_INVALID_INPUT);
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30, 0, 0}, 0};
    input.current = out.state;
    CHECK(motion_controller_update(&c, &input, &out) == MOTION_OK && out.new_calculation);

    /* A timing: 1999.5 cycles of 1 ms at least, in whole cycles, so 2000. */
    {
        motion_timing timing = {1.9995, 1}, wrong = {-1, 0};
        CHECK(motion_controller_init(&c, 0.001) == MOTION_OK);
        input.current = (motion_state){0, 0, 0};
        for (cycle = 1; cycle <= 2003; cycle++) {
            CHECK(motion_controller_update_timed(&c, &input, &timing, &out) == MOTION_OK);
            CHECK(out.new_calculation == (cycle == 1) && out.finished == (cycle >= 2000));
            input.current = out.state;
        }
        CHECK(out.state.p == 1 && out.state.v == 0 && out.state.a == 0);
        before = c;
        CHECK(motion_controller_update_timed(&c, &input, &wrong, &out) == MOTION_INVALID_INPUT);
        wrong = (motion_timing){0, 2};
        CHECK(motion_controller_update_timed(&c, &input, &wrong, &out) == MOTION_INVALID_INPUT);
        wrong = (motion_timing){7001, 0};
        input.target.p = 2;
        CHECK(motion_controller_update_timed(&c, &input, &wrong, &out) == MOTION_TRAJECTORY_DURATION);
        CHECK(memcmp(&c, &before, sizeof c) == 0);
        /* Without a timing it is another request. */
        input.target.p = 0;
        CHECK(motion_controller_update_timed(&c, &input, NULL, &out) == MOTION_OK && out.new_calculation);
        /* Another cycle time goes on along the motion. */
        input.current = out.state;
        CHECK(motion_controller_set_cycle(&c, 0.25) == MOTION_OK);
        CHECK(motion_controller_update(&c, &input, &out) == MOTION_OK && !out.new_calculation && fabs(out.time - 0.251) < 1e-15);
    }
    return failures != 0;
}
