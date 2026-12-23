#include <chrono>
#include <cstdint>
#include <cstdio>

struct Profile {
    double a;
    double t;
};

extern "C" Profile velocity_fastest(double v0, double vf, double a_max, double a_min);
extern "C" bool velocity_with_duration(double t_f, double v0, double vf, double a_max, double a_min,
                                       Profile *out);

int main() {
    Profile p = velocity_fastest(0.0, 10.0, 2.0, -2.0);
    if (p.a != 2.0 || p.t != 5.0) return 1;

    Profile q{};
    if (!velocity_with_duration(5.0, 0.0, 10.0, 2.0, -2.0, &q) || q.a != 2.0 || q.t != 5.0) return 2;
    if (velocity_with_duration(1.0, 0.0, 10.0, 2.0, -2.0, &q)) return 3;

    constexpr uint64_t calls = 1000000;
    auto start = std::chrono::steady_clock::now();
    double checksum = 0.0;
    for (uint64_t i = 0; i < calls; i++) {
        Profile r = velocity_fastest(0.0, 10.0, 2.0, -2.0);
        checksum += r.t;
    }
    auto end = std::chrono::steady_clock::now();
    double ns_per_call = std::chrono::duration<double, std::nano>(end - start).count() / calls;
    volatile double sink = checksum;
    (void)sink;

    std::printf("cpp_direct calls=%llu ns_per_call=%.3f checksum=%.1f\n",
                (unsigned long long)calls, ns_per_call, checksum);
    return 0;
}
