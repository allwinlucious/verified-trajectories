// Times the calls of a control cycle through the C library, in one process:
//     cycle_speed RUNS [CALLS [warm]] < cases
// The cases are those of tests/checks/check_cycle_cost.py. Read here: `follow` and `brake` (a controller that plans
// once and then follows for the given number of cycles; only the updates that follow are timed; a `brake`
// times the protective stop as `stop` and the same number of updates after the stop as `after`), `sample`
// (a planned motion sampled from its start to twice its duration, and as `move` the motions that three such joints
// share when they are to arrive together, the second and third half and a third of the way), `words` (motion_sample on
// words that motion_plan need not have made) and `share` (as `move_words`, a shared motion of arbitrary words). Every call is made RUNS times, in RUNS passes over all cases.
// One row per part:   PART CALLS usual_ns p99_ns worst_ns worst_seen_ns
// `usual`, `p99` and `worst` are over the calls, each call at its fastest pass, so that an interruption by the
// machine does not count; `worst_seen` is the slowest single call of all passes. With CALLS, that file gets
// one row per call, `PART INDEX CASE ns`, in the order of the calls: two libraries that give the same bits
// make the same calls, so their rows can be compared call by call (CALLS `-`: no file). With `warm`, every
// timed call comes right after the same call, made untimed on a copy of its controller: what is timed then has
// its code and its data in the caches, which the rare calls of a real loop do not.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include "motion.h"
#include "motion_controller.h"

static double now() {  // the raw clock, which WSL does not adjust
    timespec t;
    clock_gettime(CLOCK_MONOTONIC_RAW, &t);
    return 1e9 * t.tv_sec + t.tv_nsec;
}

static uint64_t word(const std::vector<std::string> &f, size_t i) { return std::strtoull(f.at(i).c_str(), nullptr, 10); }

static double number(const std::vector<std::string> &f, size_t i) {
    const uint64_t w = word(f, i);
    double x;
    std::memcpy(&x, &w, sizeof x);
    return x;
}

static motion_state state(const std::vector<std::string> &f, size_t i) {
    return motion_state{number(f, i), number(f, i + 1), number(f, i + 2)};
}

// Ten fields from i: the control (0 position, 1 velocity), the current state, the target and the limits.
static motion_input input(const std::vector<std::string> &f, size_t i) {
    motion_input in;
    std::memset(&in, 0, sizeof in);
    in.control = word(f, i) == 0 ? MOTION_POSITION : MOTION_VELOCITY;
    in.current = state(f, i + 1);
    in.target = state(f, i + 4);
    in.limits = motion_limits{number(f, i + 7), number(f, i + 8), number(f, i + 9)};
    return in;
}

struct Part {
    std::vector<double> best;  // of each call, its fastest pass
    std::vector<const std::string *> who;  // the case of each call
    double worst_seen = 0;
    size_t at = 0;             // the next call of this pass
    void add(double ns, const std::string &name) {
        if (at == best.size()) { best.push_back(ns); who.push_back(&name); }
        else if (ns < best[at]) best[at] = ns;
        if (ns > worst_seen) worst_seen = ns;
        at += 1;
    }
};

int main(int argc, char **argv) {
    if (argc < 2 || argc > 4 || (argc == 4 && std::string(argv[3]) != "warm")) return 2;
    const bool warm = argc == 4;
    const bool listed = argc >= 3 && std::string(argv[2]) != "-";
    const int runs = std::atoi(argv[1]);
    std::vector<std::vector<std::string>> cases;
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        std::vector<std::string> fields;
        std::string field;
        while (in >> field) fields.push_back(field);
        if (fields.size() >= 2 && fields[0][0] != '#') cases.push_back(fields);
    }
    std::map<std::string, Part> parts;
    double sum = 0;
    for (int run = 0; run < runs; run++) {
        for (auto &entry : parts) entry.second.at = 0;
        for (const auto &f : cases) {
            const std::string &kind = f[1];
            if (kind == "follow" || kind == "brake") {
                motion_controller c;
                motion_input in = input(f, 3);
                motion_output out;
                const uint64_t steps = word(f, 13);
                if (motion_controller_init(&c, number(f, 2)) != MOTION_OK) continue;
                if (motion_controller_update(&c, &in, &out) != MOTION_OK) continue;
                in.current = out.state;
                for (uint64_t i = 0; i < steps; i++) {
                    if (warm) {
                        motion_controller again = c;
                        motion_output unused;
                        motion_controller_update(&again, &in, &unused);
                    }
                    const double t0 = now();
                    const uint32_t code = motion_controller_update(&c, &in, &out);
                    const double t1 = now();
                    if (code != MOTION_OK) break;
                    if (!out.new_calculation) parts["follow"].add(t1 - t0, f[0]);
                    in.current = out.state;
                    sum += out.state.p;
                }
                if (kind == "brake") {
                    const motion_limits within{number(f, 14), number(f, 15), number(f, 16)};
                    if (warm) {
                        motion_controller again = c;
                        motion_controller_stop(&again, &within);
                    }
                    const double begin = now();
                    const uint32_t status = motion_controller_stop(&c, &within);
                    const double end = now();
                    if (status != MOTION_OK) continue;
                    parts["stop"].add(end - begin, f[0]);
                    for (uint64_t i = 0; i < steps; i++) {
                        if (warm) {
                            motion_controller again = c;
                            motion_output unused;
                            motion_controller_update(&again, &in, &unused);
                        }
                        const double t0 = now();
                        const uint32_t code = motion_controller_update(&c, &in, &out);
                        const double t1 = now();
                        if (code != MOTION_OK) break;
                        parts["after"].add(t1 - t0, f[0]);
                        sum += out.state.p;
                    }
                }
            } else if (kind == "sample") {
                const motion_input in = input(f, 2);
                const uint64_t samples = word(f, 12);
                motion_trajectory tr;
                double total;
                if (motion_plan(&in, &tr) != MOTION_OK) continue;
                if (warm) motion_duration(&tr, &total);
                const double d0 = now();
                const uint32_t code = motion_duration(&tr, &total);
                const double d1 = now();
                if (code != MOTION_OK) continue;
                parts["duration"].add(d1 - d0, f[0]);
                for (uint64_t i = 0; i < samples; i++) {
                    motion_state at;
                    const double t = 2.0 * total * double(i) / double(samples);
                    if (warm) motion_sample(&tr, t, &at);
                    const double t0 = now();
                    const uint32_t sampled = motion_sample(&tr, t, &at);
                    const double t1 = now();
                    parts["sample"].add(t1 - t0, f[0]);
                    if (sampled == MOTION_OK) sum += at.p;
                }
                // The same request for three joints that arrive together. They share a motion if they move at an end.
                motion_joint group[3];
                motion_move moves[3];
                for (int k = 0; k < 3; k++) {
                    motion_joint &joint = group[k];
                    joint = motion_joint{MOTION_TIME, in.control, in.current, in.target, in.limits};
                    joint.target.p = in.current.p + (in.target.p - in.current.p) / (k + 1);
                    joint.target.v = in.current.v + (in.target.v - in.current.v) / (k + 1);
                }
                if (motion_plan_joints(group, 3, nullptr, moves, 3, nullptr, nullptr) != MOTION_OK) continue;
                for (int k = 0; k < 3; k++) {
                    if (moves[k].shared != 1 || motion_move_duration(&moves[k], &total) != MOTION_OK) continue;
                    for (uint64_t i = 0; i < samples; i++) {
                        motion_state at;
                        const double t = 2.0 * total * double(i) / double(samples);
                        if (warm) motion_move_sample(&moves[k], t, &at);
                        const double t0 = now();
                        const uint32_t sampled = motion_move_sample(&moves[k], t, &at);
                        const double t1 = now();
                        parts["move"].add(t1 - t0, f[0]);
                        if (sampled == MOTION_OK) sum += at.p;
                    }
                }
            } else if (kind == "share") {
                motion_move move;
                std::memset(&move, 0, sizeof move);
                move.shared = 1;
                move.words[14] = word(f, 2) | word(f, 3) << 32;  // after the 14 words of a motion of its own
                for (size_t i = 0; i < 26; i++) move.words[15 + i] = word(f, 4 + i);
                const double t = double(word(f, 30)) * number(f, 31);
                for (uint64_t i = 0; i < word(f, 32); i++) {
                    motion_state at;
                    if (warm) motion_move_sample(&move, t, &at);
                    const double t0 = now();
                    const uint32_t sampled = motion_move_sample(&move, t, &at);
                    const double t1 = now();
                    parts["move_words"].add(t1 - t0, f[0]);
                    if (sampled == MOTION_OK) sum += at.p;
                }
            } else if (kind == "words") {
                motion_trajectory tr;
                tr.row = uint32_t(word(f, 2));
                tr.flip = uint32_t(word(f, 3));
                for (size_t i = 0; i < 13; i++) tr.words[i] = word(f, 4 + i);
                const double t = number(f, 17);
                const uint64_t repeats = word(f, 20);
                for (uint64_t i = 0; i < repeats; i++) {
                    motion_state at;
                    if (warm) motion_sample(&tr, t, &at);
                    const double t0 = now();
                    const uint32_t sampled = motion_sample(&tr, t, &at);
                    const double t1 = now();
                    parts["sample_words"].add(t1 - t0, f[0]);
                    if (sampled == MOTION_OK) sum += at.p;
                }
            }
        }
    }
    if (listed) {
        std::FILE *calls = std::fopen(argv[2], "w");
        if (!calls) return 2;
        for (const auto &entry : parts)
            for (size_t i = 0; i < entry.second.best.size(); i++)
                std::fprintf(calls, "%s %zu %s %.0f\n", entry.first.c_str(), i, entry.second.who[i]->c_str(),
                             entry.second.best[i]);
        if (std::fclose(calls) != 0) return 2;
    }
    for (auto &entry : parts) {
        std::vector<double> &best = entry.second.best;
        if (best.empty()) continue;
        std::sort(best.begin(), best.end());
        std::printf("%s %zu %.0f %.0f %.0f %.0f\n", entry.first.c_str(), best.size(), best[best.size() / 2],
                    best[best.size() - 1 - best.size() / 100], best.back(), entry.second.worst_seen);
    }
    std::fprintf(stderr, "%g\n", sum);  // keeps the calls from being removed
    return 0;
}
