#include <motion_joints_controller.h>
int main(void) {
    motion_controller controller;
    return motion_controller_init(&controller, 0.001) != MOTION_OK;
}
