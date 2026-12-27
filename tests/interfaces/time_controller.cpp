// Times the calls of include/motion_controller.h, natively on x86-64 Linux:
//     g++ -O2 -std=c++17 -Iinclude tests/interfaces/time_controller.cpp -Lbuild -lmotion -o build/time_controller
//     LD_LIBRARY_PATH=build build/time_controller
// For each kind of motion it prints the median and the 99th percentile over the calls, in ns.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <vector>
#include "motion_controller.h"

using Clock = std::chrono::steady_clock;

struct Case { const char *name; motion_input input; };

template <class F> void report(const char *kind, const char *call, int count, F f) {
    std::vector<double> ns;
    for (int i = 0; i < count; i++) {
        auto start = Clock::now();
        uint32_t code = f(i);
        auto end = Clock::now();
        if (code != MOTION_OK) { std::printf("%s, %s: code %u\n", kind, call, code); std::exit(1); }
        ns.push_back(std::chrono::duration<double, std::nano>(end - start).count());
    }
    std::sort(ns.begin(), ns.end());
    std::printf("| %s | %s | %.0f | %.0f |\n", kind, call, ns[ns.size() / 2], ns[ns.size() * 99 / 100]);
}

int main() {
    const double inf = INFINITY;
    const motion_limits jerk = {1, 2, 30}, free = {1, 2, inf};
    const Case cases[] = {
        {"velocity, no jerk limit", {MOTION_VELOCITY, {0, 0.1, 0}, {0, 0.9, 0}, free}},
        {"velocity, from rest in acceleration", {MOTION_VELOCITY, {0, 0.1, 0}, {0, 0.9, 0}, jerk}},
        {"velocity, any state", {MOTION_VELOCITY, {0, 0.1, 0.5}, {0, 0.9, 0.2}, jerk}},
        {"position, rest to rest, no jerk limit", {MOTION_POSITION, {0, 0, 0}, {1.5, 0, 0}, free}},
        {"position, moving, no jerk limit", {MOTION_POSITION, {0, 0.3, 0}, {1.5, 0.2, 0}, free}},
        {"position, rest to rest", {MOTION_POSITION, {0, 0, 0}, {1.5, 0, 0}, jerk}},
        {"position, moving", {MOTION_POSITION, {0, 0.3, 0}, {1.5, 0.2, 0}, jerk}},
        {"position, any state", {MOTION_POSITION, {0, 0.3, 0.5}, {1.5, 0.2, 0.3}, jerk}},
    };
    std::printf("| Motion | Call | median ns | 99 %% ns |\n|---|---|---|---|\n");
    for (const Case &c : cases) {
        motion_controller base, controller;
        motion_output out;
        motion_controller_init(&base, 1e-3);
        report(c.name, "update that plans", 2000, [&](int) {
            controller = base;
            return motion_controller_update(&controller, &c.input, &out);
        });
        controller = base;
        motion_input input = c.input;
        motion_controller_update(&controller, &input, &out);
        report(c.name, "update that follows", 20000, [&](int i) {
            if (i % 400 == 0) {  // the first 0.4 s, again and again
                controller = base;
                input = c.input;
                motion_controller_update(&controller, &input, &out);
            }
            input.current = out.state;
            return motion_controller_update(&controller, &input, &out);
        });
        motion_controller moving = controller;
        report(c.name, "stop", 5000, [&](int) {
            controller = moving;
            return motion_controller_stop(&controller, &c.input.limits);
        });
    }
}
