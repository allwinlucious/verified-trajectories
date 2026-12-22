// Runs Ruckig's public API on the cases of tests/cases.py, for comparison with the spec.
//
// stdin, one case per line:   id kind v0 vf a_max a_min t_f       (kind: fastest | with_duration)
//                              id position D v_max a_max 0 0      (rest to rest)
//                              id position D v_max a_max j_max 0  (rest to rest, jerk-limited)
//                              id pstate D v0 vf v_max a_max [t_f] (position from any state, accel-limited)
//                              id pjstate D v0 vf v_max a_max j_max (position control, zero boundary accelerations)
//                              id pjgeneral D v0 a0 vf af v_max a_max j_max
//                              id jerk v0 vf a_max j_max 0         (velocity control, jerk-limited)
//                              id brake v0 a0 a_max j_max 0        (stop to rest from (v0, a0))
//                              id vstate v0 a0 vf af a_max j_max   (velocity control from (v0, a0) to (vf, af))
//                              id sync n (D v0 a0 vf af v_max a_max j_max) per axis (time-synchronized, many DoF)
// stdout, one result per line: id result duration a v_end
//                              id result duration v_mid p_end     (position, pjstate, pjgeneral)
//                              id result duration v_end p_end     (pstate)
//                              id result duration a_peak v_end    (jerk)
//                              id result duration a_end v_end     (brake, vstate)
//                              id result duration (p_end v_end a_end) per axis (sync)
//
// With `--time-solver REPS`, reads all cases into memory first, then times only `otg.calculate`
// repeated REPS times per case with steady_clock and prints:
//   solver_time cases=<N> calls=<N*REPS> seconds=<S> checksum=<C>
//
// Ruckig is used as any user would: velocity control interface, one DoF, max_jerk left at its default
// (infinity), which gives acceleration-limited profiles. For with_duration, t_f is the minimum_duration.
// `a` is the acceleration at the profile's midpoint, `v_end` the velocity at its end.
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include <ruckig/ruckig.hpp>

static bool parse_input(std::istringstream& in, const std::string& kind, ruckig::InputParameter<1>& input) {
    if (kind == "position" || kind == "pstate" || kind == "pjstate" || kind == "pjgeneral") {
        double d, v0 = 0.0, vf = 0.0, a0 = 0.0, af = 0.0, v_max, a_max;
        if (!(in >> d)) return false;
        if (kind == "pjgeneral") {
            if (!(in >> v0 >> a0 >> vf >> af)) return false;
        } else if (kind != "position" && !(in >> v0 >> vf)) return false;
        if (!(in >> v_max >> a_max)) return false;
        input.control_interface = ruckig::ControlInterface::Position;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {a0};
        input.target_position = {d};
        input.target_velocity = {vf};
        input.target_acceleration = {af};
        input.max_velocity = {v_max};
        input.max_acceleration = {a_max};
        if (kind == "pstate") {
            double min_dur;
            if (in >> min_dur && min_dur > 0.0) input.minimum_duration = min_dur;
        } else {
            double j_max, unused;
            if (!(in >> j_max)) return false;
            if (kind == "position" && !(in >> unused)) return false;
            if (kind != "position" || j_max > 0) input.max_jerk = {j_max};
        }
        return true;
    }
    if (kind == "vstate") {
        double v0, a0, vf, af, a_max, j_max;
        if (!(in >> v0 >> a0 >> vf >> af >> a_max >> j_max)) return false;
        input.control_interface = ruckig::ControlInterface::Velocity;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {a0};
        input.target_velocity = {vf};
        input.target_acceleration = {af};
        input.max_velocity = {1e300};
        input.max_acceleration = {a_max};
        input.max_jerk = {j_max};
        return true;
    }
    double v0, vf, a_max, a_min, t_f;
    if (!(in >> v0 >> vf >> a_max >> a_min >> t_f)) return false;
    if (kind == "brake") {
        input.control_interface = ruckig::ControlInterface::Velocity;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {vf};  // the fourth column is a0 for this kind
        input.target_velocity = {0.0};
        input.target_acceleration = {0.0};
        input.max_velocity = {1e300};
        input.max_acceleration = {a_max};
        input.max_jerk = {a_min};  // the fifth column is j_max
    } else if (kind == "jerk") {
        input.control_interface = ruckig::ControlInterface::Velocity;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {0.0};
        input.target_velocity = {vf};
        input.target_acceleration = {0.0};
        input.max_velocity = {1e300};
        input.max_acceleration = {a_max};
        input.max_jerk = {a_min};  // the fifth column is j_max for this kind
    } else {
        input.control_interface = ruckig::ControlInterface::Velocity;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {0.0};
        input.target_velocity = {vf};
        input.target_acceleration = {0.0};
        input.max_velocity = {1e300};
        input.max_acceleration = {a_max};
        input.min_acceleration = std::array<double, 1>{a_min};
        if (kind == "with_duration") input.minimum_duration = t_f;
    }
    return true;
}

static int run_time_solver(long long reps) {
    std::vector<ruckig::InputParameter<1>> inputs;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream in(line);
        std::string id, kind;
        if (!(in >> id >> kind)) continue;
        ruckig::InputParameter<1> input;
        if (!parse_input(in, kind, input)) continue;
        inputs.push_back(input);
    }

    ruckig::Ruckig<1> otg;
    ruckig::Trajectory<1> trajectory;
    double checksum = 0.0;
    volatile double sink = 0.0;
    const auto t0 = std::chrono::steady_clock::now();
    for (long long rep = 0; rep < reps; ++rep) {
        for (const auto& input : inputs) {
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            checksum += (result >= 0) ? trajectory.get_duration() : static_cast<double>(result);
        }
        sink = checksum;
    }
    const auto t1 = std::chrono::steady_clock::now();
    const double seconds = std::chrono::duration<double>(t1 - t0).count();
    const unsigned long long calls =
        static_cast<unsigned long long>(inputs.size()) * static_cast<unsigned long long>(reps);
    std::printf("solver_time cases=%zu calls=%llu seconds=%.9f checksum=%.17g\n",
                inputs.size(), calls, seconds, static_cast<double>(sink));
    return 0;
}

int main(int argc, char** argv) {
    if (argc == 3 && std::string(argv[1]) == "--time-solver") {
        char* end = nullptr;
        const long long reps = std::strtoll(argv[2], &end, 10);
        if (!end || *end != '\0' || reps <= 0) {
            std::fprintf(stderr, "invalid --time-solver reps: %s\n", argv[2]);
            return 2;
        }
        return run_time_solver(reps);
    }
    if (argc != 1) {
        std::fprintf(stderr, "usage: %s [--time-solver REPS]\n", argv[0]);
        return 2;
    }

    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream in(line);
        std::string id, kind;
        if (!(in >> id >> kind)) continue;

        if (kind == "sync") {
            size_t dofs;
            if (!(in >> dofs) || dofs == 0) continue;
            std::vector<double> d(dofs), v0(dofs), a0(dofs), vf(dofs), af(dofs),
                v_max(dofs), a_max(dofs), j_max(dofs);
            bool ok = true;
            for (size_t i = 0; i < dofs; ++i) {
                ok = ok && (in >> d[i] >> v0[i] >> a0[i] >> vf[i] >> af[i]
                               >> v_max[i] >> a_max[i] >> j_max[i]);
            }
            if (!ok) continue;
            ruckig::Ruckig<ruckig::DynamicDOFs> otg(dofs);
            ruckig::InputParameter<ruckig::DynamicDOFs> input(dofs);
            ruckig::Trajectory<ruckig::DynamicDOFs> trajectory(dofs);
            input.control_interface = ruckig::ControlInterface::Position;
            input.current_position.assign(dofs, 0.0);
            input.current_velocity = v0;
            input.current_acceleration = a0;
            input.target_position = d;
            input.target_velocity = vf;
            input.target_acceleration = af;
            input.max_velocity = v_max;
            input.max_acceleration = a_max;
            input.max_jerk = j_max;
            // Default (time) synchronization, as a user gets it.
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            const double duration = (result >= 0) ? trajectory.get_duration() : 0.0;
            std::vector<double> p_end(dofs), v_end(dofs), a_end(dofs);
            if (result >= 0) trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g", id.c_str(), result, duration);
            for (size_t i = 0; i < dofs; ++i) {
                std::printf(" %.17g %.17g %.17g", p_end[i], v_end[i], a_end[i]);
            }
            std::printf("\n");
            continue;
        }

        if (kind == "modes") {
            size_t dofs = 0;
            std::string control, sync, mask;
            if (!(in >> dofs >> control >> sync >> mask)) continue;
            if (dofs == 0) {
                std::printf("%s -100 0 unreported\n", id.c_str());
                continue;
            }
            if (mask == "-") mask = std::string(dofs, '1');
            if (mask.size() != dofs) continue;
            auto read_num = [&](double& out) -> bool {
                std::string tok;
                if (!(in >> tok)) return false;
                char* endp = nullptr;
                out = std::strtod(tok.c_str(), &endp);
                return endp && *endp == '\0';
            };
            std::vector<double> p0(dofs), v0(dofs), a0(dofs), pf(dofs), vf(dofs),
                af(dofs), v_max(dofs), a_max(dofs), j_max(dofs);
            bool ok = true;
            for (size_t i = 0; i < dofs; ++i) {
                ok = ok && read_num(p0[i]) && read_num(v0[i]) && read_num(a0[i])
                         && read_num(pf[i]) && read_num(vf[i]) && read_num(af[i])
                         && read_num(v_max[i]) && read_num(a_max[i]) && read_num(j_max[i]);
            }
            if (!ok) continue;
            ruckig::Ruckig<ruckig::DynamicDOFs> otg(dofs);
            ruckig::InputParameter<ruckig::DynamicDOFs> input(dofs);
            ruckig::Trajectory<ruckig::DynamicDOFs> trajectory(dofs);
            if (control == "velocity") {
                input.control_interface = ruckig::ControlInterface::Velocity;
            } else {
                input.control_interface = ruckig::ControlInterface::Position;
            }
            if (sync == "TimeIfNecessary") {
                input.synchronization = ruckig::Synchronization::TimeIfNecessary;
            } else if (sync == "Phase") {
                input.synchronization = ruckig::Synchronization::Phase;
            } else if (sync == "None") {
                input.synchronization = ruckig::Synchronization::None;
            } else {
                input.synchronization = ruckig::Synchronization::Time;
            }
            input.enabled.assign(dofs, true);
            for (size_t i = 0; i < dofs; ++i) input.enabled[i] = (mask[i] == '1');
            input.current_position = p0;
            input.current_velocity = v0;
            input.current_acceleration = a0;
            input.target_position = pf;
            input.target_velocity = vf;
            input.target_acceleration = af;
            input.max_velocity = v_max;
            input.max_acceleration = a_max;
            input.max_jerk = j_max;
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            const double duration = (result >= 0) ? trajectory.get_duration() : 0.0;
            std::printf("%s %d %.17g unreported", id.c_str(), result, duration);
            if (result >= 0) {
                std::vector<double> p(dofs), v(dofs), a(dofs);
                trajectory.at_time(duration, p, v, a);
                for (size_t i = 0; i < dofs; ++i) {
                    std::printf(" %.17g %.17g %.17g", p[i], v[i], a[i]);
                }
                std::vector<double> pz(dofs), vz(dofs), az(dofs);
                trajectory.at_time(0.0, pz, vz, az);
                if (duration > 0.0) {
                    std::vector<double> pm(dofs), vm(dofs), am(dofs);
                    const double tm = duration / 2.0;
                    trajectory.at_time(tm, pm, vm, am);
                    std::printf(" extra 2 0");
                    for (size_t i = 0; i < dofs; ++i) {
                        std::printf(" %.17g %.17g %.17g", pz[i], vz[i], az[i]);
                    }
                    std::printf(" %.17g", tm);
                    for (size_t i = 0; i < dofs; ++i) {
                        std::printf(" %.17g %.17g %.17g", pm[i], vm[i], am[i]);
                    }
                } else {
                    std::printf(" extra 1 0");
                    for (size_t i = 0; i < dofs; ++i) {
                        std::printf(" %.17g %.17g %.17g", pz[i], vz[i], az[i]);
                    }
                }
            }
            std::printf("\n");
            continue;
        }

        ruckig::Ruckig<1> otg;
        ruckig::InputParameter<1> input;
        if (!parse_input(in, kind, input)) continue;
        ruckig::Trajectory<1> trajectory;
        int result = static_cast<int>(otg.calculate(input, trajectory));
        if ((kind == "pjstate" || kind == "pjgeneral") && result < 0) {
            std::printf("%s %d 0 0 0\n", id.c_str(), result);
            continue;
        }
        double duration = trajectory.get_duration();
        std::array<double, 1> p, v, a, p_end, v_end, a_end;
        if (kind == "brake" || kind == "vstate") {
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a_end[0], v_end[0]);
        } else if (kind == "pstate") {
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, v_end[0], p_end[0]);
        } else if (kind == "position" || kind == "pjstate" || kind == "pjgeneral") {
            trajectory.at_time(duration / 2, p, v, a);
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, v[0], p_end[0]);
        } else {
            trajectory.at_time(duration / 2, p, v, a);
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a[0], v_end[0]);
        }
    }
}
