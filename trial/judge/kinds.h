// The kinds of requests of the table of times, and those that were traps before.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <random>
#include <string>
#include <vector>
#include "motion.h"
struct Lib { decltype(&motion_plan) plan; decltype(&motion_duration) duration; decltype(&motion_sample) sample; decltype(&motion_plan_joints) joints; decltype(&motion_move_duration) move_duration; decltype(&motion_move_sample) move_sample; };
template <size_t N> struct Row {
    using Joints = std::array<motion_joint, N>;
    std::vector<Lib> &libs;
    std::mt19937_64 random;
    Lib &here;
    Row(std::vector<Lib> &l, uint64_t seed) : libs(l), random(seed), here(l[0]) {}

    double draw(double low, double high) { return low + (high - low) * ((random() >> 11) * 0x1p-53); }
    double sign() { return random() & 1 ? 1 : -1; }
    static double reach(const motion_joint &q) {
        return std::fabs(q.current.v + (std::isinf(q.limits.j_max) ? 0 : q.current.a * std::fabs(q.current.a) / (2 * q.limits.j_max)));
    }

    motion_joint joint(bool moving, bool through, bool jerk) {
        motion_joint q{};
        q.mode = MOTION_TIME, q.control = MOTION_POSITION;
        q.limits.v_max = draw(0.5, 3), q.limits.a_max = draw(1, 10), q.limits.j_max = jerk ? draw(10, 100) : INFINITY;
        q.current.p = draw(-3, 3), q.target.p = draw(-3, 3);
        if (moving) do {
            q.current.v = draw(-.8, .8) * q.limits.v_max;
            q.current.a = jerk ? draw(-.8, .8) * q.limits.a_max : 0;
        } while (reach(q) > .99 * q.limits.v_max);
        if (through) q.target.v = draw(-.8, .8) * q.limits.v_max;
        return q;
    }

    // Outside in the speed (0), the acceleration (1) or both (2).
    void push_out(motion_joint &q, int way, bool jerk) {
        const double past = 1 + std::pow(10, draw(-6, 0));
        if (way != 1) q.current.v = sign() * q.limits.v_max * past;
        if (way == 0) q.current.a = 0;
        if (way == 1) q.current.v = draw(-.3, .3) * q.limits.v_max;
        if (way && jerk) q.current.a = sign() * q.limits.a_max * (way == 1 ? past : 1 + std::pow(10, draw(-6, 0)));
    }

    double lasts(const motion_joint &q) {
        motion_input in{q.control, q.current, q.target, q.limits};
        motion_trajectory t;
        double s;
        return here.plan(&in, &t) == MOTION_OK && here.duration(&t, &s) == MOTION_OK ? s : -1;
    }

    motion_joint tie(bool jerk) {
        for (;;) {
            motion_joint q = joint(true, true, jerk);
            motion_input in{MOTION_VELOCITY, q.current, q.target, q.limits};
            motion_trajectory t;
            double s;
            motion_state e;
            if (here.plan(&in, &t) != MOTION_OK || here.duration(&t, &s) != MOTION_OK || here.sample(&t, s, &e) != MOTION_OK) continue;
            motion_joint low = q, high = q;
            low.target.p = e.p - 1e-6, high.target.p = e.p + 1e-6;
            const double a = lasts(low), b = lasts(high);
            if (a < 0 || b < 0 || std::fabs(a - b) < .01 * std::max(a, b)) continue;
            const double off = random() % 4 ? sign() * std::pow(10, draw(-16, -9)) : 0;
            q.target.p = e.p + off;
            return q;
        }
    }

    // Moves all joints to a place on their motion.
    bool on_the_way(Joints &j) {
        std::array<motion_move, N> plan;
        motion_input in{j[0].control, j[0].current, j[0].target, j[0].limits};
        motion_trajectory one;
        double all = 0, s;
        if (N == 1) {
            if (here.plan(&in, &one) != MOTION_OK || here.duration(&one, &all) != MOTION_OK) return false;
        } else {
            if (here.joints(j.data(), N, nullptr, plan.data(), N, nullptr, nullptr) != MOTION_OK) return false;
            for (auto &m : plan) { if (here.move_duration(&m, &s) != MOTION_OK) return false; all = std::max(all, s); }
        }
        const double t = all * draw(0, 1);
        for (size_t k = 0; k < N; ++k) {
            motion_state e;
            if ((N == 1 ? here.sample(&one, t, &e) : here.move_sample(&plan[k], t, &e)) != MOTION_OK) return false;
            if (std::isinf(j[k].limits.j_max)) e.a = 0;
            j[k].current = e;
        }
        return true;
    }

    Joints request(const std::string &kind, bool jerk) {
        for (;;) {
            Joints j;
            const bool rest = kind == "rest" || kind == "sampled" || kind == "aimed" || kind == "onward";
            for (auto &q : j) q = kind == "ties" ? tie(jerk) : joint(!rest, kind == "through" || kind == "onward" || kind == "tie", jerk);
            if (kind == "tie") j[random() % N] = tie(jerk);
            if (kind == "sampled" || kind == "aimed" || kind == "onward") if (!on_the_way(j)) continue;
            if (kind == "aimed") for (auto &q : j) q.target.p = draw(-3, 3);
            if (kind == "speed") push_out(j[random() % N], 0, jerk);
            if (kind == "accel") push_out(j[random() % N], 1, jerk);
            if (kind == "both") push_out(j[random() % N], 2, jerk);
            if (kind == "all") for (auto &q : j) push_out(q, jerk ? random() % 3 : 0, jerk);
            if (kind == "halved") for (auto &q : j) q.limits.v_max /= 2, q.limits.a_max /= 2;
            if (kind == "slowed") for (auto &q : j) q.limits.v_max /= 8;
            if (kind == "mixed") for (auto &q : j) if (random() & 1) q.limits.j_max = INFINITY, q.current.a = 0;
            return j;
        }
    }

};
