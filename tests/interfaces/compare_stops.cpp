// Runs the same stops through two builds of the shared library and compares every byte of the answers:
//     g++ -O2 -std=c++17 -Iinclude tests/interfaces/compare_stops.cpp -ldl -o build/compare_stops
//     build/compare_stops OLD.so NEW.so [STOPS] [SEED]
// The limits run from 1e-7 to 1e9, one in six without a jerk limit. The states are within the limits, outside them, small
// against them, on the acceleration limit or just past it, and without acceleration (0.0 and -0.0). In one stop of twenty
// one number is an arbitrary bit pattern.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <random>
#include "motion_controller.h"

using Stop = decltype(&motion_stop);

static Stop load(const char *path) {
    void *h = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!h) { std::puts(dlerror()); std::exit(2); }
    return reinterpret_cast<Stop>(dlsym(h, "motion_stop"));
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    const Stop a = load(argv[1]), b = load(argv[2]);
    const long stops = argc > 3 ? std::atol(argv[3]) : 1000000;
    std::mt19937_64 rng(argc > 4 ? std::atol(argv[4]) : 1);
    auto real = [&](double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(rng); };
    auto power = [&](double lo, double hi) { return std::pow(10.0, real(lo, hi)); };
    long different = 0, status[8] = {}, rows[8] = {};
    for (long n = 0; n < stops; n++) {
        motion_state s;
        motion_limits l;
        l.v_max = power(-7, 9.1);
        l.a_max = power(-7, 9.1);
        l.j_max = rng() % 6 ? power(-7, 9.1) : INFINITY;
        const double part = rng() % 2 ? 1.0 : rng() % 2 ? 1.5 : power(-15, 0);
        s.p = real(-1, 1) * power(-3, 6);
        s.v = real(-1, 1) * l.v_max * part;
        if (rng() % 4) {
            const double past = rng() % 3 ? 1.0 : 1.0000001;
            s.a = (rng() % 8 ? real(-1, 1) : rng() % 2 ? 1.0 : -1.0) * l.a_max * past * part;
        } else {
            s.a = rng() % 2 ? 0.0 : -0.0;
        }
        if (rng() % 20 == 0) {
            double *const numbers[6] = {&s.p, &s.v, &s.a, &l.v_max, &l.a_max, &l.j_max};
            const std::uint64_t word = rng();
            std::memcpy(numbers[rng() % 6], &word, sizeof word);
        }
        motion_trajectory x, y;
        std::memset(&x, 7, sizeof x);
        std::memset(&y, 7, sizeof y);
        const auto p = a(&s, &l, &x), q = b(&s, &l, &y);
        status[p & 7]++;
        if (!p) rows[x.row & 7]++;
        if (p != q || std::memcmp(&x, &y, sizeof x)) different++;
    }
    std::printf("%ld stops, %ld different\nstatus", stops, different);
    for (long k : status) std::printf(" %ld", k);
    std::printf("\nrows");
    for (long k : rows) std::printf(" %ld", k);
    std::puts("");
    return different != 0;
}
