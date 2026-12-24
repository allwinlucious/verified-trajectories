// Times motion_plan and motion_sample of include/motion.h in one process. Used by tools/library_speed.py.
//     library_speed RUNS REPS < cases       a case: KIND CONTROL p v a  p v a  v_max a_max j_max
// Prints for each kind, in one row per run: KIND CASES plan_ns sample_ns, and once: KIND slowest_plan_ns
// (the slowest case, each case at its fastest of the runs, so that interruptions do not count).
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
#include "motion.h"

static double now() {
    return std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    const int runs = std::atoi(argv[1]), reps = std::atoi(argv[2]);
    std::map<std::string, std::vector<motion_input>> kinds;
    char kind[32];
    motion_input in;
    while (std::scanf("%31s %u %lf %lf %lf %lf %lf %lf %lf %lf %lf", kind, &in.control, &in.current.p, &in.current.v,
                      &in.current.a, &in.target.p, &in.target.v, &in.target.a, &in.limits.v_max, &in.limits.a_max,
                      &in.limits.j_max) == 11)
        kinds[kind].push_back(in);

    const int samples = 100;
    double sum = 0;
    for (auto &[name, cases] : kinds) {
        std::vector<motion_trajectory> plans(cases.size());
        std::vector<double> durations(cases.size()), best(cases.size(), 1e300);
        for (int run = -1; run < runs; ++run) {  // run -1 warms up
            double plan_ns = 0;
            for (size_t i = 0; i < cases.size(); ++i) {
                double start = now();
                for (int r = 0; r < reps; ++r)
                    if (motion_plan(&cases[i], &plans[i]) != MOTION_OK) return 1;
                double each = (now() - start) / reps;
                plan_ns += each;
                if (run >= 0) best[i] = std::min(best[i], each);
                if (motion_duration(&plans[i], &durations[i]) != MOTION_OK) return 1;
            }
            double start = now();
            for (size_t i = 0; i < cases.size(); ++i)
                for (int k = 0; k < samples; ++k) {
                    motion_state s;
                    if (motion_sample(&plans[i], durations[i] * k / samples, &s) != MOTION_OK) return 1;
                    sum += s.p + s.v + s.a;
                }
            double sample_ns = (now() - start) / (samples * cases.size());
            if (run >= 0) std::printf("%s %zu %.17g %.17g\n", name.c_str(), cases.size(), plan_ns / cases.size(), sample_ns);
        }
        std::printf("%s slowest %.17g\n", name.c_str(), *std::max_element(best.begin(), best.end()));
    }
    std::fprintf(stderr, "checksum %g\n", sum);
}
