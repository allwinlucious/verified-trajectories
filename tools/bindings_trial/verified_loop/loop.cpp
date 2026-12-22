// The foreign half of the verified loop trial: two C-ABI functions called by
// the proved Rattle main. Kept stateless/thread-safe so the no-clause axiom
// (returns, does not exit, touches no pointers) is true for any call order.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>

struct State {
    double start;
    double target;
};

namespace {

// Keep in sync with STEPS in src/main.rt.
constexpr uint32_t kSteps = 1000000;

constexpr State kCases[8] = {
    {0.0, 10.0},
    {10.0, 0.0},
    {-10.0, 10.0},
    {10.0, -10.0},
    {1.0e6, -1.0e6},
    {-1.0e6, 1.0e6},
    {-123.5, 45.25},
    {45.25, -123.5},
};

}  // namespace

extern "C" State read_state(uint32_t step) {
    // Test hook for the runtime negative cases: feed a value outside the
    // solver's domain (or a NaN) and verify that Rattle rejects it before
    // solving.
    static const char bad = [] {
        const char *value = std::getenv("VERIFIED_LOOP_BAD_INPUT");
        return value != nullptr ? value[0] : '\0';
    }();
    if (bad == '1') {
        return State{2.0e6, 0.0};
    }
    if (bad == 'n') {
        return State{std::numeric_limits<double>::quiet_NaN(), 0.0};
    }
    return kCases[step & 7u];
}

extern "C" void send_result(uint32_t step, double a, double t) {
    // Called for every step; print a few to show the rising, falling and last
    // steps without making stdio overhead the benchmark.
    if (step == 0 || step == 3 || step + 1 == kSteps) {
        std::printf("step=%u a=%.17g t=%.17g\n", step, a, t);
    }
}
