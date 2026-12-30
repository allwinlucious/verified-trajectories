// Runs the same control loops through two builds of the shared library and compares every byte that they return and store:
//     g++ -O2 -std=c++17 -Iinclude tests/interfaces/compare_loops.cpp -ldl -o build/compare_loops
//     build/compare_loops OLD.so NEW.so [LOOPS] [SEED]
// The loops are of random motions of every kind, small moves under limits near 1e9 included, and of controllers whose stored
// words were changed. Each runs past the end of its motion, with cycle times that are and are not powers of two.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <random>
#include "motion_controller.h"

struct Library {
    decltype(&motion_controller_init) init;
    decltype(&motion_controller_update) update;
    decltype(&motion_controller_stop) stop;
    decltype(&motion_duration) duration;
    explicit Library(const char *path) {
        void *h = dlopen(path, RTLD_NOW | RTLD_LOCAL);
        if (!h) { std::puts(dlerror()); std::exit(2); }
        init = reinterpret_cast<decltype(init)>(dlsym(h, "motion_controller_init_0_2"));
        update = reinterpret_cast<decltype(update)>(dlsym(h, "motion_controller_update"));
        stop = reinterpret_cast<decltype(stop)>(dlsym(h, "motion_controller_stop"));
        duration = reinterpret_cast<decltype(duration)>(dlsym(h, "motion_duration"));
    }
};

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    const Library a(argv[1]), b(argv[2]);
    const long loops = argc > 3 ? std::atol(argv[3]) : 20000;
    std::mt19937_64 rng(argc > 4 ? std::atol(argv[4]) : 1);
    auto real = [&](double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(rng); };
    auto sign = [&] { return rng() % 2 ? 1.0 : -1.0; };
    long cycles = 0, answered = 0, finished = 0, different = 0, planned = 0, stops = 0, changed = 0;
    for (long n = 0; n < loops; n++) {
        motion_input in{};
        in.control = rng() % 3 ? MOTION_POSITION : MOTION_VELOCITY;
        const int size = rng() % 4;  // ordinary, small moves under huge limits, wide, rest to rest
        auto limit = [&] { return size == 1 ? real(9e8, 9.9e8) : std::pow(10, size == 2 ? real(-6, 8.9) : real(-1, 2)); };
        in.limits = {limit(), limit(), rng() % 4 ? limit() : INFINITY};
        const double length = size == 1 ? std::pow(10, real(-300, -3)) : std::pow(10, real(-3, 2));
        in.current.p = sign() * real(0, 1) * length;
        in.target.p = sign() * real(0, 1) * length;
        if (size != 3) {
            const double v = size == 1 ? length : in.limits.v_max, c = size == 1 ? length : in.limits.a_max;
            if (rng() % 2) in.current.v = sign() * real(0, 0.9) * v;
            if (rng() % 2) in.target.v = sign() * real(0, 0.9) * v;
            if (std::isfinite(in.limits.j_max) && rng() % 2) in.current.a = sign() * real(0, 0.3) * c;
            if (std::isfinite(in.limits.j_max) && rng() % 2) in.target.a = sign() * real(0, 0.3) * c;
        }
        motion_controller ca, cb;
        std::memset(&ca, 0, sizeof ca);
        double cycle = rng() % 2 ? 0.001 : 0.0009765625;
        if (a.init(&ca, cycle) != MOTION_OK) return 2;
        cb = ca;
        motion_output oa{}, ob{};
        auto step = [&] {
            const uint32_t x = a.update(&ca, &in, &oa), y = b.update(&cb, &in, &ob);
            cycles++;
            const bool same = x == y && !std::memcmp(&ca, &cb, sizeof ca) && !std::memcmp(&oa, &ob, sizeof oa);
            if (!same && different++ < 5) std::printf("loop %ld differs: codes %u %u\n", n, x, y);
            answered += x == MOTION_OK;
            finished += x == MOTION_OK && oa.finished;
            return same && x == MOTION_OK;
        };
        if (!step()) continue;
        planned++;
        // A cycle time that spreads about 40 cycles over the motion, exactly divided now and then.
        double duration = 0;
        if (a.duration(&ca.trajectory, &duration) != MOTION_OK || !(duration > 0)) duration = 1e-3;
        cycle = std::fmin(1e3, std::fmax(1e-6, duration / (rng() % 2 ? 40 : real(20, 40))));
        if (rng() % 2) cycle = std::exp2(std::round(std::log2(cycle)));
        ca.cycle = cb.cycle = cycle;
        if (rng() % 8 == 0) {  // words that no plan made
            auto *bytes = reinterpret_cast<uint64_t *>(&ca.trajectory);
            const size_t words = sizeof ca.trajectory / 8;
            bytes[1 + rng() % (words - 1)] ^= 1ull << rng() % 63;
            cb = ca;
            changed++;
        }
        for (int k = 0; k < 45; k++) {
            in.current = oa.state;
            if (k == 20 && rng() % 8 == 0) {
                stops += a.stop(&ca, &in.limits) == MOTION_OK;
                b.stop(&cb, &in.limits);
            }
            if (!step()) break;
        }
    }
    std::printf("%ld loops, %ld planned, %ld with changed words, %ld stops, %ld cycles, %ld answered, %ld after the end, %ld different\n",
                loops, planned, changed, stops, cycles, answered, finished, different);
    return different != 0;
}
