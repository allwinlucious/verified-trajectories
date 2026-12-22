// The total callbacks must return even if stdout is blocked.

#include <atomic>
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

const char bad = [] {
    const char *value = std::getenv("VERIFIED_LOOP_BAD_INPUT");
    return value != nullptr ? value[0] : '\0';
}();

// The axiom allows concurrent calls, even though this loop has one thread.
static_assert(std::atomic<double>::is_always_lock_free && std::atomic<bool>::is_always_lock_free);
struct Sample {
    uint32_t step;
    std::atomic<double> a{0}, t{0};
    std::atomic<bool> seen{false};
};
Sample samples[] = {{0}, {3}, {kSteps - 1}};

struct Reporter {
    ~Reporter() {
        for (const auto &sample : samples) {
            if (sample.seen) {
                std::printf("step=%u a=%.17g t=%.17g\n", sample.step, sample.a.load(), sample.t.load());
            }
        }
    }
} reporter;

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
    if (bad == '1') {
        return State{2.0e6, 0.0};
    }
    if (bad == 'n') {
        return State{std::numeric_limits<double>::quiet_NaN(), 0.0};
    }
    return kCases[step & 7u];
}

extern "C" void send_result(uint32_t step, double a, double t) {
    for (auto &sample : samples) {
        if (step == sample.step) {
            sample.a = a;
            sample.t = t;
            sample.seen = true;
            return;
        }
    }
}
