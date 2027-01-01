/* 43 joints, as of a humanoid with two hands, in one control loop, over memory for just these. */
#include <stdio.h>

#include "motion_joints_controller.h"

#define JOINTS 43

static motion_joints_head head;
static motion_joint_place places[JOINTS];
static motion_joint joints[JOINTS];
static motion_output out[JOINTS];

int main(void) {
    motion_joints_flags flags = {0, 0};
    uint32_t joint = MOTION_NO_JOINT, code;
    int i, cycles = 0;
    for (i = 0; i < JOINTS; i++) {
        motion_joint one = {MOTION_TIME, MOTION_POSITION, {0, 0, 0}, {0, 0, 0}, {1, 4, 30, 0, 0}, 0};
        one.target.p = 0.02 * (i + 1);
        joints[i] = one;
    }
    if (motion_joints_controller_init(&head, places, JOINTS, 0.001) != MOTION_OK) return 1;
    do {
        code = motion_joints_controller_update(&head, places, JOINTS, joints, JOINTS, NULL, out, JOINTS, &flags, &joint);
        if (code != MOTION_OK) {
            printf("error %u at joint %u\n", code, joint);
            return 1;
        }
        for (i = 0; i < JOINTS; i++) joints[i].current = out[i].state;
        cycles++;
    } while (!flags.finished);
    printf("%d joints arrive after %d cycles; the last one at %.6f\n", JOINTS, cycles, out[JOINTS - 1].state.p);
    return 0;
}
