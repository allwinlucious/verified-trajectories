/* include/motion.h from C99: outputs may be uninitialized, and a refused call leaves them as they were.
 * examples/library/run.sh builds and runs it. */
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

#include "motion.h"

#define CHECK(claim) \
    do { \
        if (!(claim)) { \
            fprintf(stderr, "line %d: %s\n", __LINE__, #claim); \
            return 1; \
        } \
    } while (0)

int main(void) {
    motion_input input = {MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30}};
    motion_trajectory move, kept;
    motion_state state;
    double seconds;

    CHECK(motion_plan(&input, &move) == MOTION_OK);
    CHECK(motion_duration(&move, &seconds) == MOTION_OK && seconds > 1.38 && seconds < 1.39);
    CHECK(motion_sample(&move, 2, &state) == MOTION_OK && state.p == 1 && state.v == 0 && state.a == 0);

    /* A refusal leaves the output as it was. */
    kept = move;
    input.control = 2;
    CHECK(motion_plan(&input, &move) == MOTION_INVALID_INPUT);
    input.control = MOTION_POSITION;
    input.limits.v_max = -1;
    CHECK(motion_plan(&input, &move) == MOTION_INVALID_INPUT);
    input.limits.v_max = 1e-3;
    input.target.p = 1e6;
    CHECK(motion_plan(&input, &move) == MOTION_TRAJECTORY_DURATION);
    CHECK(memcmp(&move, &kept, sizeof move) == 0);
    CHECK(motion_sample(&move, -1, &state) == MOTION_INVALID_INPUT && state.p == 1);

    CHECK(motion_plan(NULL, &move) == MOTION_INVALID_INPUT && motion_plan(&input, NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_sample(NULL, 0, &state) == MOTION_INVALID_INPUT && motion_sample(&move, 0, NULL) == MOTION_INVALID_INPUT);
    CHECK(motion_duration(NULL, &seconds) == MOTION_INVALID_INPUT && motion_duration(&move, NULL) == MOTION_INVALID_INPUT);
    CHECK(memcmp(&move, &kept, sizeof move) == 0);

    /* A limit that is infinite or zero. */
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {INFINITY, 1, INFINITY}};
    CHECK(motion_plan(&input, &move) == MOTION_OK && motion_duration(&move, &seconds) == MOTION_OK && seconds == 2);
    kept = move;
    input.limits.v_max = 0;
    CHECK(motion_plan(&input, &move) == MOTION_NO_MOTION);
    input.limits.v_max = 1;
    input.limits.a_max = INFINITY;
    CHECK(motion_plan(&input, &move) == MOTION_OK && motion_duration(&move, &seconds) == MOTION_OK && seconds == 1);
    CHECK(motion_sample(&move, 0.5, &state) == MOTION_OK && state.p == 0.5 && state.v == 1);
    kept = move;
    input.limits.v_max = INFINITY;
    CHECK(motion_plan(&input, &move) == MOTION_UNBOUNDED && memcmp(&move, &kept, sizeof move) == 0);
    input.target.p = 1e15;
    input.limits = (motion_limits){INFINITY, 9e8, 9e8};
    CHECK(motion_plan(&input, &move) == MOTION_LIMIT_RANGE && memcmp(&move, &kept, sizeof move) == 0);

    /* A loop that plans in every cycle, with one input struct: it starts with nothing held, and the rest is then kept. */
    motion_state on;
    motion_held held = {0}, was;
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {0, 1, 0}, {1, 1, INFINITY}};
    CHECK(motion_replan(&held, 0, 0.25, &input) == MOTION_OK);
    CHECK(motion_sample(&held.trajectory, 0.25, &input.current) == MOTION_OK);
    was = held;
    CHECK(motion_replan(&held, 1, 0.25, &input) == MOTION_KEPT && memcmp(&held, &was, sizeof held) == 0);
    /* Another cycle time, another count: the state is not on the motion there, so there is a new motion from it. */
    CHECK(motion_replan(&held, 1, 0.5, &input) == MOTION_OK);
    CHECK(motion_sample(&held.trajectory, 0, &on) == MOTION_OK && on.p == input.current.p && on.v == input.current.v);
    held = was;
    CHECK(motion_replan(&held, 2, 0.25, &input) == MOTION_OK);
    CHECK(motion_sample(&held.trajectory, 0, &on) == MOTION_OK && on.p == input.current.p && on.v == input.current.v);
    held = was;
    CHECK(motion_replan(&held, 1, 0, &input) == MOTION_INVALID_INPUT && memcmp(&held, &was, sizeof held) == 0);
    /* A limit lowered in that struct on the way, from 1 to 0.6 m/s at 0.5 m/s: a new motion that keeps to it. One that the
     * state is past already: the joint slows down to it at a_max, for 0.2 s, and keeps to it from then on. */
    held = (motion_held){0};
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 1, INFINITY}};
    CHECK(motion_replan(&held, 0, 0.001, &input) == MOTION_OK);
    CHECK(motion_sample(&held.trajectory, 500 * 0.001, &input.current) == MOTION_OK && input.current.v == 0.5);
    was = held;
    input.limits.v_max = 0.3;
    CHECK(motion_recovery(&held.trajectory, &seconds) == MOTION_OK && seconds == 0);
    CHECK(motion_replan(&held, 500, 0.001, &input) == MOTION_OK && held.input.limits.v_max == 0.3);
    CHECK(motion_recovery(&held.trajectory, &seconds) == MOTION_OK && seconds > 0.199999 && seconds < 0.200001);
    CHECK(motion_sample(&held.trajectory, 0, &on) == MOTION_OK && on.p == input.current.p && on.v == 0.5);
    CHECK(motion_sample(&held.trajectory, 0.1, &on) == MOTION_OK && on.v > 0.399999 && on.v < 0.400001 && on.a == -1);
    CHECK(motion_sample(&held.trajectory, 0.21, &on) == MOTION_OK && on.v <= 0.3 && on.v > 0.299999);
    CHECK(motion_sample(&held.trajectory, 60, &on) == MOTION_OK && on.p == 1 && on.v == 0);
    CHECK(motion_recovery(NULL, &seconds) == MOTION_INVALID_INPUT && motion_recovery(&held.trajectory, NULL) == MOTION_INVALID_INPUT);
    /* Words of a way back that are not one are refused. */
    held.trajectory.way[5] = UINT64_MAX;
    CHECK(motion_duration(&held.trajectory, &seconds) == MOTION_INVALID_INPUT);
    CHECK(motion_recovery(&held.trajectory, &seconds) == MOTION_INVALID_INPUT);
    held = was;
    input.limits.v_max = 0.6;
    CHECK(motion_replan(&held, 500, 0.001, &input) == MOTION_OK && held.input.limits.v_max == 0.6);
    CHECK(motion_sample(&held.trajectory, 0.5, &on) == MOTION_OK && on.v <= 0.6 && on.v > 0.59);

    /* Velocity control reads neither v_max nor target.p. */
    input.control = MOTION_VELOCITY;
    input.limits.v_max = NAN;
    input.target.p = NAN;
    input.target.v = 3;
    CHECK(motion_plan(&input, &move) == MOTION_OK);

    /* A target from which the speed limit was already broken is refused: 1 + 4*4/(2*30) > 1. */
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {5, 1, -4}, {1, 4, 30}};
    CHECK(motion_plan(&input, &move) == MOTION_INVALID_INPUT);
    /* At t = 0, a motion of duration 0 gives the current state. */
    input = (motion_input){MOTION_POSITION, {3, 0, 0}, {3, 0, 0}, {1, 4, 30}};
    CHECK(motion_plan(&input, &move) == MOTION_OK && motion_sample(&move, 0, &state) == MOTION_OK && state.p == 3);

    /* Several joints: one duration, each on its target. A refusal leaves the output as it was. */
    motion_axes joints = {2, 0, {{0, 1, {1, 4, 30}}, {2, 1.5, {1, 4, 30}}}};
    motion_trajectories moves, before;
    static const motion_trajectory unused;
    memset(&moves, 0xff, sizeof moves);
    CHECK(motion_plan_axes(&joints, &moves) == MOTION_OK);
    for (int i = 2; i < MOTION_MAX_AXES; i++) CHECK(memcmp(&moves.axes[i], &unused, sizeof unused) == 0);
    CHECK(motion_duration(&moves.axes[1], &seconds) == MOTION_OK && seconds > 1.38 && seconds < 1.39);
    CHECK(motion_sample(&moves.axes[0], 2, &state) == MOTION_OK && state.p == 1 && state.v == 0 && state.a == 0);
    CHECK(motion_sample(&moves.axes[1], 2, &state) == MOTION_OK && state.p == 1.5 && state.v == 0 && state.a == 0);
    before = moves;
    joints.count = 0;
    CHECK(motion_plan_axes(&joints, &moves) == MOTION_INVALID_INPUT);
    joints.count = MOTION_MAX_AXES + 1;
    CHECK(motion_plan_axes(&joints, &moves) == MOTION_INVALID_INPUT);
    joints.count = 2;
    joints.line = 2;
    CHECK(motion_plan_axes(&joints, &moves) == MOTION_INVALID_INPUT);
    CHECK(motion_plan_axes(NULL, &moves) == MOTION_INVALID_INPUT && motion_plan_axes(&joints, NULL) == MOTION_INVALID_INPUT);
    CHECK(memcmp(&moves, &before, sizeof moves) == 0);

    /* The jerk: 0, or the limit with its sign, and that of the phase which begins at the time. */
    double jerk = 7;
    input = (motion_input){MOTION_POSITION, {0, 0, 0}, {8, 0, 0}, {2, 1, 1}};
    CHECK(motion_plan(&input, &move) == MOTION_OK && motion_duration(&move, &seconds) == MOTION_OK && seconds == 7);
    CHECK(motion_jerk(&move, 0, &jerk) == MOTION_OK && jerk == 1);
    CHECK(motion_jerk(&move, 1, &jerk) == MOTION_OK && jerk == 0);
    CHECK(motion_jerk(&move, 2, &jerk) == MOTION_OK && jerk == -1);
    CHECK(motion_jerk(&move, -1, &jerk) == MOTION_INVALID_INPUT && jerk == -1);
    CHECK(motion_jerk(&move, 7, &jerk) == MOTION_OK && jerk == 0);
    CHECK(motion_jerk(NULL, 0, &jerk) == MOTION_INVALID_INPUT && motion_jerk(&move, 0, NULL) == MOTION_INVALID_INPUT);

    /* Reasons, into memory that was never written. */
    motion_reason reason;
    memset(&reason, 0xff, sizeof reason);
    CHECK(sizeof reason == 112 && offsetof(motion_reason, text) == 16);
    CHECK(motion_check(&input, &reason) == MOTION_OK && reason.rule == MOTION_RULE_NONE && reason.text[0] == 0);
    input.target.a = 1.5;
    input.limits.v_max = -3;
    memset(&reason, 0xff, sizeof reason);
    CHECK(motion_check(&input, &reason) == MOTION_OK && reason.rule == MOTION_RULE_SPEED_LIMIT && reason.value == -3);
    CHECK(reason.joint == 0 && strncmp(reason.text, "the speed limit v_max is not in [1e-6, 1e9), nor", 48) == 0);
    input.control = 2;
    CHECK(motion_check(&input, &reason) == MOTION_OK && reason.rule == MOTION_RULE_CONTROL && reason.value == 0);
    CHECK(motion_check(NULL, &reason) == MOTION_INVALID_INPUT && motion_check(&input, NULL) == MOTION_INVALID_INPUT);
    CHECK(reason.rule == MOTION_RULE_CONTROL);
    CHECK(motion_check_axes(&joints, &reason) == MOTION_OK && reason.rule == MOTION_RULE_LINE);
    joints.line = 1;
    joints.count = MOTION_MAX_AXES + 1;
    CHECK(motion_check_axes(&joints, &reason) == MOTION_OK && reason.rule == MOTION_RULE_JOINTS);
    joints.count = 2;
    CHECK(motion_check_axes(&joints, &reason) == MOTION_OK && reason.rule == MOTION_RULE_NONE);
    joints.axes[1].limits.j_max = INFINITY;
    CHECK(motion_check_axes(&joints, &reason) == MOTION_OK && reason.rule == MOTION_RULE_JERK_LIMIT);
    CHECK(reason.joint == 1 && reason.value == INFINITY);
    CHECK(motion_check_axes(NULL, &reason) == MOTION_INVALID_INPUT && motion_check_axes(&joints, NULL) == MOTION_INVALID_INPUT);

    /* Own times: one for each joint, then zeros. */
    motion_times times;
    memset(&times, 0xff, sizeof times);
    CHECK(motion_shortest_times(&joints, &times) == MOTION_INVALID_INPUT);
    joints.axes[1].limits.j_max = 30;
    CHECK(motion_shortest_times(&joints, &times) == MOTION_OK);
    CHECK(times.seconds[0] > 1.38 && times.seconds[0] < 1.39 && times.seconds[1] > 0 && times.seconds[1] < times.seconds[0]);
    for (int i = 2; i < MOTION_MAX_AXES; i++) CHECK(times.seconds[i] == 0);
    joints.axes[1].target = 1e9;
    CHECK(motion_shortest_times(&joints, &times) == MOTION_TRAJECTORY_DURATION && times.seconds[0] > 1.38);
    CHECK(motion_shortest_times(NULL, &times) == MOTION_INVALID_INPUT && motion_shortest_times(&joints, NULL) == MOTION_INVALID_INPUT);

    /* Joint modes: one joint by position, one by velocity, and one that is off and whose limits are not read. */
    motion_joints modes = {3, 0, 0, 0, {{MOTION_TIME, MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30}},
                               {MOTION_INDEPENDENT, MOTION_VELOCITY, {0, 0, 0}, {0, 2, 0}, {1, 4, 30}},
                               {MOTION_OFF, MOTION_POSITION, {5, 1, 2}, {NAN, NAN, NAN}, {-1, NAN, 0}}}};
    uint32_t at = 7;
    motion_moves joint_moves, joint_before;
    motion_move empty;
    memset(&empty, 0, sizeof empty);
    CHECK(sizeof empty == 392 && sizeof joint_moves == 8 + 32 * sizeof empty && sizeof modes == 24 + 32 * sizeof modes.joints[0]);
    memset(&joint_moves, 0xff, sizeof joint_moves);
    CHECK(motion_plan_joints(&modes, &joint_moves, NULL) == MOTION_OK);
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_OK && at == MOTION_NO_JOINT);
    for (int i = 3; i < MOTION_MAX_AXES; i++) CHECK(memcmp(&joint_moves.joints[i], &empty, sizeof empty) == 0);
    CHECK(motion_move_sample(&joint_moves.joints[0], 2, &state) == MOTION_OK && state.p == 1 && state.v == 0 && state.a == 0);
    CHECK(motion_move_sample(&joint_moves.joints[1], 2, &state) == MOTION_OK && state.v == 2 && state.a == 0);
    CHECK(motion_move_sample(&joint_moves.joints[2], 2, &state) == MOTION_OK && state.p == 11 && state.v == 5 && state.a == 2);
    /* The first two arrive together, in the shortest time, in whole cycles and not before 3 s. */
    modes.joints[1].mode = MOTION_TIME;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_OK && joint_moves.cycles == 0 && joint_moves.joints[1].shared == 1);
    modes.cycle = 0.25;
    modes.min_duration = 2.9;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_OK && joint_moves.cycles == 12);
    for (int i = 0; i < 2; i++) CHECK(motion_move_duration(&joint_moves.joints[i], &seconds) == MOTION_OK && seconds == 3);
    CHECK(motion_move_sample(&joint_moves.joints[1], 3, &state) == MOTION_OK && state.v == 2);
    CHECK(motion_move_duration(&empty, &seconds) == MOTION_INVALID_INPUT && motion_move_sample(&empty, 0, &state) == MOTION_INVALID_INPUT);
    CHECK(motion_move_duration(NULL, &seconds) == MOTION_INVALID_INPUT && motion_move_sample(NULL, 0, &state) == MOTION_INVALID_INPUT);
    CHECK(motion_move_duration(&joint_moves.joints[0], NULL) == MOTION_INVALID_INPUT && motion_move_sample(&joint_moves.joints[0], 0, NULL) == MOTION_INVALID_INPUT);
    empty.shared = 2;
    CHECK(motion_move_duration(&empty, &seconds) == MOTION_INVALID_INPUT && seconds == 3);
    modes.cycle = modes.min_duration = 0;
    /* Each error, and then the output is as it was. */
    joint_before = joint_moves;
    modes.joints[0].mode = modes.joints[1].mode = MOTION_LINE;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_NO_LINE && at <= 1);
    /* Two joints on a line that move: the second has -2 times the way and the speed of the first. */
    modes.joints[0] = (motion_joint){MOTION_LINE, MOTION_POSITION, {0, 0.25, 0}, {1, 0, 0}, {1, 4, 30}};
    modes.joints[1] = (motion_joint){MOTION_LINE, MOTION_POSITION, {3, -0.5, 0}, {1, 0, 0}, {1, 4, 30}};
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_OK && at == MOTION_NO_JOINT);
    motion_state other;
    CHECK(motion_move_sample(&joint_moves.joints[0], 0.75, &state) == MOTION_OK && state.p > 0.25 && state.p < 1);
    CHECK(motion_move_sample(&joint_moves.joints[1], 0.75, &other) == MOTION_OK);
    CHECK(other.p - 3 + 2 * state.p < 1e-14 && other.p - 3 + 2 * state.p > -1e-14);
    joint_moves = joint_before;
    modes.joints[1].current.v = 0.5;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_NO_LINE && at <= 1);
    modes.joints[0] = (motion_joint){MOTION_TIME, MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {1, 4, 30}};
    modes.joints[1] = (motion_joint){MOTION_INDEPENDENT, MOTION_POSITION, {0, 0, 0}, {0.5, 0, 4}, {1, 4, 30}};
    modes.joints[0].target.p = 100;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_SPEED_LIMIT && at == 1);
    modes.joints[1].mode = 6;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_INVALID_INPUT && at == 1);
    modes.joints[1].mode = MOTION_OFF;
    modes.joints[1].control = 2;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_INVALID_INPUT && at == 1);
    modes.joints[1].control = 0;
    modes.joints[2].current.v = NAN;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_INVALID_INPUT && at == 2);
    modes.count = 0;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_INVALID_INPUT && at == MOTION_NO_JOINT);
    modes.count = MOTION_MAX_AXES + 1;
    CHECK(motion_plan_joints(&modes, &joint_moves, &at) == MOTION_INVALID_INPUT);
    CHECK(motion_plan_joints(NULL, &joint_moves, NULL) == MOTION_INVALID_INPUT && motion_plan_joints(&modes, NULL, NULL) == MOTION_INVALID_INPUT);
    CHECK(memcmp(&joint_moves, &joint_before, sizeof joint_moves) == 0);
    return 0;
}
