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

enum { JOINTS = 3, PLACES = 4 }; /* one place more than joints */
static motion_joint input[JOINTS], wrong[JOINTS];
static motion_joints_settings settings, others;
static struct {
    motion_joints_head head;
    motion_joint_place places[PLACES];
} c, before;
static struct {
    motion_output joints[JOINTS];
    motion_joints_flags flags;
} out, kept;
static motion_limits stop[JOINTS], bad[JOINTS];
static uint32_t at;

static uint32_t update(const motion_joint *joints, size_t count, const motion_joints_settings *with) {
    return motion_joints_controller_update(&c.head, c.places, PLACES, joints, count, with, out.joints, JOINTS, &out.flags, &at);
}

static uint32_t brake(const motion_limits *limits, size_t count) {
    return motion_joints_controller_stop(&c.head, c.places, PLACES, limits, count, &at);
}

/* What an error leaves as it was: all but the room for the next cycle. */
static int same_memory(void) {
    int i;
    for (i = 0; i < PLACES; i++) {
        if (memcmp(&c.places[i].now, &before.places[i].now, sizeof c.places[i].now) != 0) return 0;
    }
    return memcmp(&c.head, &before.head, sizeof c.head) == 0 && memcmp(&out, &kept, sizeof out) == 0;
}

static void pass_back(void) {
    uint32_t i;
    for (i = 0; i < JOINTS; i++) {
        input[i].current = out.joints[i].state;
    }
}

int main(void) {
    const motion_limits limits = {1, 4, 30, 0, 0};
    uint32_t i;
    int cycle, arrived = 0;

    for (i = 0; i < 3; i++) {
        input[i].mode = i < 2 ? MOTION_TIME : MOTION_INDEPENDENT;
        input[i].control = MOTION_POSITION;
        input[i].target.p = i == 0 ? 0.8 : -0.3;
        input[i].limits = stop[i] = limits;
    }

    /* A controller of zeros is refused until init has made it one. */
    CHECK(update(input, JOINTS, &settings) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(brake(stop, JOINTS) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_init(NULL, c.places, PLACES, 0.001) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_init(&c.head, c.places, PLACES, 0) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_init(&c.head, NULL, 0, 0.001) == MOTION_INVALID_INPUT); /* no places */
    CHECK(same_memory());
    CHECK(motion_joints_controller_init(&c.head, c.places, PLACES, 0.001) == MOTION_OK);
    CHECK(motion_joints_controller_stop(&c.head, c.places, PLACES, stop, JOINTS, NULL) == MOTION_INVALID_INPUT); /* nothing is commanded yet */

    /* The third joint is planned in every cycle, and the first two once: they arrive. */
    for (cycle = 1; cycle <= 1400; cycle++) {
        input[2].target.p = cycle / 8192.0;
        CHECK(update(input, JOINTS, &settings) == MOTION_OK && at == MOTION_NO_JOINT);
        CHECK(out.flags.new_calculation == 1 && out.joints[2].new_calculation == 1);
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
    CHECK(arrived > 0 && input[0].current.p == 0.8 && input[1].current.p == -0.3);

    /* On its way again, a wrong request is refused, and names the joint; nothing changes. */
    input[0].target.p = 0;
    input[1].target.p = 0.4;
    for (cycle = 1; cycle <= 300; cycle++) {
        CHECK(motion_joints_controller_update(&c.head, c.places, PLACES, input, JOINTS, NULL, out.joints, JOINTS, &out.flags, NULL) == MOTION_OK);
        pass_back();
    }
    CHECK(fabs(out.joints[0].state.v) > 0.5);
    before = c;
    kept = out;
    memcpy(wrong, input, sizeof wrong);
    wrong[2].limits.a_max = -1;
    CHECK(update(wrong, JOINTS, NULL) == MOTION_INVALID_INPUT && at == 2);
    memcpy(wrong, input, sizeof wrong);
    wrong[1].mode = 6;
    CHECK(update(wrong, JOINTS, NULL) == MOTION_INVALID_INPUT && at == 1);
    /* No joints, more of them than places, and another number of answers than joints. */
    CHECK(update(input, 0, NULL) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(update(NULL, 0, NULL) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c.head, c.places, 2, input, JOINTS, NULL, out.joints, JOINTS, &out.flags, &at) == MOTION_INVALID_INPUT
          && at == MOTION_NO_JOINT);
    CHECK(update(input, 2, NULL) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c.head, NULL, 0, input, JOINTS, NULL, out.joints, JOINTS, &out.flags, &at) == MOTION_INVALID_INPUT
          && at == MOTION_NO_JOINT);
    /* The minimum duration is not negative, and whole cycles are the loop's own. */
    others.min_duration = -5;
    CHECK(update(input, JOINTS, &others) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    others.min_duration = 0;
    others.cycle = 0.004;
    CHECK(update(input, JOINTS, &others) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c.head, c.places, PLACES, input, JOINTS, NULL, NULL, 0, &out.flags, &at) == MOTION_INVALID_INPUT
          && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(&c.head, c.places, PLACES, input, JOINTS, NULL, out.joints, JOINTS, NULL, &at) == MOTION_INVALID_INPUT
          && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_update(NULL, c.places, PLACES, input, JOINTS, NULL, out.joints, JOINTS, &out.flags, &at) == MOTION_INVALID_INPUT
          && at == MOTION_NO_JOINT);

    /* So is a stop with a limit out of range, or for another number of joints. */
    memcpy(bad, stop, sizeof bad);
    bad[1].v_max = NAN;
    CHECK(brake(bad, JOINTS) == MOTION_INVALID_INPUT && at == 1);
    CHECK(brake(stop, 2) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(brake(NULL, 0) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(motion_joints_controller_stop(&c.head, c.places, 2, stop, JOINTS, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    CHECK(same_memory());

    /* A new target for one of the group in motion plans the two again, and not the third. */
    input[0].target.p = 0.1;
    CHECK(update(input, JOINTS, &settings) == MOTION_OK && at == MOTION_NO_JOINT);
    CHECK(out.joints[0].new_calculation && out.joints[1].new_calculation && !out.joints[2].new_calculation);
    CHECK(c.places[0].now.motion.shared == 1 && c.places[1].now.motion.shared == 1);
    pass_back();
    CHECK(update(input, JOINTS, &settings) == MOTION_OK && !out.flags.new_calculation);

    /* Memory that no call wrote is refused, also if only the part of a motion that is not used differs. */
    before = c;
    c.places[0].now.motion.words[0] = 1;
    CHECK(update(input, JOINTS, &settings) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    c = before;

    /* Then all of them stop, with no request or a senseless one. */
    CHECK(brake(stop, JOINTS) == MOTION_OK && at == MOTION_NO_JOINT);
    memset(wrong, 0xFF, sizeof wrong);
    memset(&others, 0xFF, sizeof others);
    /* The stop goes on for the joints that there were, and needs a place for the answer of each. */
    CHECK(motion_joints_controller_update(&c.head, c.places, PLACES, NULL, 0, NULL, out.joints, 2, &out.flags, &at) == MOTION_INVALID_INPUT);
    for (cycle = 1; cycle <= 1000; cycle++) {
        CHECK((cycle % 2 ? update(NULL, 0, NULL) : update(wrong, JOINTS, &others)) == MOTION_OK && !out.flags.new_calculation);
        for (i = 0; i < 3; i++) {
            CHECK(fabs(out.joints[i].state.v) <= limits.v_max && fabs(out.joints[i].state.a) <= limits.a_max);
        }
        if (failures) {
            return 1;
        }
    }
    CHECK(out.flags.finished);
    for (i = 0; i < 3; i++) {
        CHECK(out.joints[i].state.v == 0 && out.joints[i].state.a == 0);
    }

    /* Released, it reads its input again, and plans the group from rest. */
    CHECK(motion_joints_controller_release(NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_release(&c.head) == MOTION_OK);
    CHECK(update(NULL, 0, NULL) == MOTION_INVALID_INPUT);
    pass_back();
    CHECK(update(input, JOINTS, &settings) == MOTION_OK && out.flags.new_calculation);
    CHECK(out.joints[0].new_calculation && out.joints[1].new_calculation && out.joints[2].new_calculation);

    /* A minimum in whole cycles, for the group and for the joint by itself: all of them arrive in cycle 2000. */
    CHECK(motion_joints_controller_init(&c.head, c.places, PLACES, 0.001) == MOTION_OK);
    settings.min_duration = 1.9995;
    settings.cycle = 0.001;
    for (i = 0; i < 3; i++) {
        input[i].current = (motion_state){0, 0, 0};
        input[i].target.p = 0.5;
    }
    for (cycle = 1; cycle <= 2002; cycle++) {
        CHECK(update(input, JOINTS, &settings) == MOTION_OK && out.flags.new_calculation == (cycle == 1));
        for (i = 0; i < 3; i++) {
            CHECK(out.joints[i].finished == (cycle >= 2000));
        }
        pass_back();
    }

    /* All wait if one arrives moving; and the cycle time changes on the way. */
    settings.min_duration = settings.cycle = 0;
    for (i = 0; i < 3; i++) {
        input[i].mode = MOTION_ALL_IF_MOVING;
        input[i].target.p = 1 + 0.25 * i;
    }
    input[1].target.v = 0.25;
    CHECK(update(input, JOINTS, &settings) == MOTION_OK && out.flags.new_calculation);
    CHECK(motion_joints_controller_set_cycle(&c.head, c.places, PLACES, 0) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_set_cycle(NULL, c.places, PLACES, 0.002) == MOTION_INVALID_INPUT);
    CHECK(motion_joints_controller_set_cycle(&c.head, c.places, PLACES, 0.002) == MOTION_OK);
    for (cycle = 1; cycle <= 1500; cycle++) {
        pass_back();
        CHECK(update(input, JOINTS, &settings) == MOTION_OK && !out.flags.new_calculation);
        CHECK(out.joints[0].finished == out.joints[1].finished && out.joints[1].finished == out.joints[2].finished);
    }
    CHECK(out.flags.finished);
    return failures != 0;
}
