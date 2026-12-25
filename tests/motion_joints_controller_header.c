/* include/motion_joints_controller.h from C99: two joints that arrive together while a third follows a moving target, refusals
 * that name the joint and leave everything as it was, and a stop of all joints. examples/library/run.sh builds and runs it. */
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "motion_joints_controller.h"

static int failures = 0;

#define CHECK(claim) \
    do { \
        if (!(claim)) { \
            fprintf(stderr, "line %d: %s\n", __LINE__, #claim); \
            failures++; \
        } \
    } while (0)

static motion_joints input, wrong;
static motion_joints_controller c, before;
static motion_joints_output out, kept;
static motion_joints_limits stop, bad;

static void pass_back(void) {
    uint32_t i;
    for (i = 0; i < input.count; i++) {
        input.joints[i].current = out.joints[i].state;
    }
}

int main(void) {
    const motion_limits limits = {1, 4, 30};
    uint32_t at, i;
    int cycle, arrived = 0;

    input.count = stop.count = 3;
    for (i = 0; i < 3; i++) {
        input.joints[i].mode = i < 2 ? MOTION_TIME : MOTION_INDEPENDENT;
        input.joints[i].control = MOTION_POSITION;
        input.joints[i].target.p = i == 0 ? 0.8 : -0.3;
        input.joints[i].limits = stop.limits[i] = limits;
    }

    /* A controller of zeros is refused until init has made it one. */
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_stop(&c, &stop, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_init(NULL, 0.001) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_init(&c, 0) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_init(&c, 0.001) == MOTION_OK);
    CHECK(motion_joints_controller_stop(&c, &stop, NULL) == MOTION_INVALID_INPUT); /* nothing is commanded yet */

    /* The third joint is planned in every cycle, and the first two once: they arrive. */
    for (cycle = 1; cycle <= 1400; cycle++) {
        input.joints[2].target.p = cycle / 8192.0;
        CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && at == MOTION_NO_JOINT);
        CHECK(out.new_calculation == 1 && out.joints[2].new_calculation == 1);
        CHECK(out.joints[0].new_calculation == (cycle == 1) && out.joints[1].new_calculation == (cycle == 1));
        CHECK(out.joints[0].finished == out.joints[1].finished);
        if (!arrived && out.joints[0].finished) {
            arrived = cycle;
        }
        pass_back();
        if (failures) {
            return 1;
        }
    }
    CHECK(arrived > 0 && input.joints[0].current.p == 0.8 && input.joints[1].current.p == -0.3);

    /* On its way again, a wrong request is refused, and names the joint; nothing changes. */
    input.joints[0].target.p = 0;
    input.joints[1].target.p = 0.4;
    for (cycle = 1; cycle <= 300; cycle++) {
        CHECK(motion_joints_controller_update(&c, &input, &out, NULL) == MOTION_OK);
        pass_back();
    }
    CHECK(fabs(out.joints[0].state.v) > 0.5);
    before = c;
    kept = out;
    wrong = input;
    wrong.joints[2].limits.a_max = -1;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == 2);
    wrong = input;
    wrong.joints[1].mode = 6;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == 1);
    wrong = input;
    wrong.count = 33;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    wrong.count = 0;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    /* The minimum duration is not negative, and whole cycles are the loop's own. */
    wrong = input;
    wrong.min_duration = -5;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    wrong.min_duration = 0;
    wrong.cycle = 0.004;
    CHECK(motion_joints_controller_update(&c, &wrong, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c, NULL, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c, &input, NULL, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(NULL, &input, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);

    /* So is a stop with a limit out of range, or for another number of joints. */
    bad = stop;
    bad.limits[1].v_max = NAN;
    CHECK(motion_joints_controller_stop(&c, &bad, &at) == MOTION_INVALID_INPUT && at == 1);
    bad = stop;
    bad.count = 2;
    CHECK(motion_joints_controller_stop(&c, &bad, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    bad.count = 33;
    CHECK(motion_joints_controller_stop(&c, &bad, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_stop(&c, NULL, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(memcmp(&c, &before, sizeof c) == 0 && memcmp(&out, &kept, sizeof out) == 0);

    /* A new target for one of the group in motion plans the two again, and not the third. */
    input.joints[0].target.p = 0.1;
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && at == MOTION_NO_JOINT);
    CHECK(out.joints[0].new_calculation && out.joints[1].new_calculation && !out.joints[2].new_calculation);
    CHECK(c.held[0].motion.shared == 1 && c.held[1].motion.shared == 1);
    pass_back();
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && !out.new_calculation);

    /* Memory that no call wrote is refused, also if only the part of a motion that is not used differs. */
    before = c;
    c.held[0].motion.words[0] = 1;
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    c = before;

    /* Then all of them stop, with no request or a senseless one. */
    CHECK(motion_joints_controller_stop(&c, &stop, &at) == MOTION_OK && at == MOTION_NO_JOINT);
    memset(&wrong, 0xFF, sizeof wrong);
    for (cycle = 1; cycle <= 1000; cycle++) {
        CHECK(motion_joints_controller_update(&c, cycle % 2 ? NULL : &wrong, &out, NULL) == MOTION_OK && !out.new_calculation);
        for (i = 0; i < 3; i++) {
            CHECK(fabs(out.joints[i].state.v) <= limits.v_max && fabs(out.joints[i].state.a) <= limits.a_max);
        }
        if (failures) {
            return 1;
        }
    }
    CHECK(out.finished);
    for (i = 0; i < 3; i++) {
        CHECK(out.joints[i].state.v == 0 && out.joints[i].state.a == 0);
    }

    /* Released, it reads its input again, and plans the group from rest. */
    CHECK(motion_joints_controller_release(NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_release(&c) == MOTION_OK);
    CHECK(motion_joints_controller_update(&c, NULL, &out, NULL) == MOTION_INVALID_INPUT);
    pass_back();
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && out.new_calculation);
    CHECK(out.joints[0].new_calculation && out.joints[1].new_calculation && out.joints[2].new_calculation);

    /* A minimum in whole cycles, for the group and for the joint by itself: all of them arrive in cycle 2000. */
    CHECK(motion_joints_controller_init(&c, 0.001) == MOTION_OK);
    input.min_duration = 1.9995;
    input.cycle = 0.001;
    for (i = 0; i < 3; i++) {
        input.joints[i].current = (motion_state){0, 0, 0};
        input.joints[i].target.p = 0.5;
    }
    for (cycle = 1; cycle <= 2002; cycle++) {
        CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && out.new_calculation == (cycle == 1));
        for (i = 0; i < 3; i++) {
            CHECK(out.joints[i].finished == (cycle >= 2000));
        }
        pass_back();
    }

    /* All wait if one arrives moving; and the cycle time changes on the way. */
    input.min_duration = input.cycle = 0;
    for (i = 0; i < 3; i++) {
        input.joints[i].mode = MOTION_ALL_IF_MOVING;
        input.joints[i].target.p = 1 + 0.25 * i;
    }
    input.joints[1].target.v = 0.25;
    CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && out.new_calculation);
    CHECK(motion_joints_controller_set_cycle(&c, 0) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_set_cycle(NULL, 0.002) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_set_cycle(&c, 0.002) == MOTION_OK);
    for (cycle = 1; cycle <= 1500; cycle++) {
        pass_back();
        CHECK(motion_joints_controller_update(&c, &input, &out, &at) == MOTION_OK && !out.new_calculation);
        CHECK(out.joints[0].finished == out.joints[1].finished && out.joints[1].finished == out.joints[2].finished);
    }
    CHECK(out.finished);
    return failures != 0;
}
