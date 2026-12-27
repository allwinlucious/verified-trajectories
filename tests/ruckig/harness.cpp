// Runs Ruckig's public API on the cases of tests/checks/cases.py, for comparison with the spec.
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
//                              id vdir v0 a0 vf af a_min a_max j_max  (the same with acceleration limits per direction)
//                              id sync n (D v0 a0 vf af v_max a_max j_max) per axis (time-synchronized, many DoF)
//                              id minimum n t_min (as sync)        (the same with a minimum_duration)
//                              id cycles n t_min cycle (as sync)   (and Discrete durations of this cycle time)
//                              id anyposition p0 pf v0 a0 vf af v_max a_max j_max  (a limit may be 0 or inf)
//                              id anyvelocity v0 a0 vf af a_max j_max
//                              id joints n (mode control p0 v0 a0 pf vf af v_max a_max j_max) per axis  (mode:
//                                0 Time, 1 TimeIfNecessary, 2 Phase, 3 None, 4 switched off; control: 1 velocity)
//                              id recovery v0 a0 v_min v_max a_min a_max j_max [pf [window]]  (a state outside the
//                                limits; window: sample most densely up to twice this time)
//                              id pjdirectional D v0 a0 vf af v_min v_max a_min a_max j_max [t_min]  (position
//                                control between two states, with limits per direction; t_min: a minimum_duration)
// stdout, one result per line: id result duration a v_end
//                              id result duration v_mid p_end     (position, pjstate, pjgeneral)
//                              id result duration v_end p_end     (pstate)
//                              id result duration a_peak v_end    (jerk)
//                              id result duration a_end v_end     (brake, vstate, vdir)
//                              id result duration p_end v_end a_end   (anyposition, anyvelocity)
//                              id result duration (p_end v_end a_end) per axis (sync, minimum, cycles)
//                              id result duration (p v a) per axis, at 0, 1/5 .. 4/5 of the duration and 0.5 s after
//                                its end  (joints)
//                              id result duration p_end v_end a_end v_lo v_hi a_lo a_hi  (pjdirectional: the end
//                                state, and the least and greatest velocity and acceleration of 2000 samples)
//                              id result duration t_limits t_within a_out v_out j_out  (recovery: from when v
//                                and a stay inside, from when the settled speed does too, and until then the
//                                excess over the bounds of a way back in spec/motion.md, chapter 4, and
//                                over the jerk limit, the last as a change of acceleration)
//
// With `--time-solver REPS`, reads all cases into memory first, then times only `otg.calculate`
// repeated REPS times per case with steady_clock and prints:
//   solver_time cases=<N> calls=<N*REPS> seconds=<S> checksum=<C>
//
// Ruckig is used as any user would: velocity control interface, one DoF, max_jerk left at its default
// (infinity), which gives acceleration-limited profiles. For with_duration, t_f is the minimum_duration.
// `a` is the acceleration at the profile's midpoint, `v_end` the velocity at its end.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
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
    if (kind == "vdir") {
        double v0, a0, vf, af, a_min, a_max, j_max;
        if (!(in >> v0 >> a0 >> vf >> af >> a_min >> a_max >> j_max)) return false;
        input.control_interface = ruckig::ControlInterface::Velocity;
        input.current_position = {0.0};
        input.current_velocity = {v0};
        input.current_acceleration = {a0};
        input.target_velocity = {vf};
        input.target_acceleration = {af};
        input.max_velocity = {1e300};
        input.max_acceleration = {a_max};
        input.min_acceleration = std::array<double, 1> {a_min};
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

        if (kind == "sync" || kind == "minimum" || kind == "cycles") {
            size_t dofs;
            if (!(in >> dofs) || dofs == 0) continue;
            double least = 0.0, cycle = 0.001;
            if (kind != "sync" && !(in >> least)) continue;
            if (kind == "cycles" && !(in >> cycle)) continue;
            std::vector<double> d(dofs), v0(dofs), a0(dofs), vf(dofs), af(dofs),
                v_max(dofs), a_max(dofs), j_max(dofs);
            bool ok = true;
            for (size_t i = 0; i < dofs; ++i) {
                std::string jerk;                  // "inf" too: no jerk limit
                ok = ok && (in >> d[i] >> v0[i] >> a0[i] >> vf[i] >> af[i]
                               >> v_max[i] >> a_max[i] >> jerk);
                j_max[i] = std::strtod(jerk.c_str(), nullptr);
            }
            if (!ok) continue;
            ruckig::Ruckig<ruckig::DynamicDOFs> otg(dofs, cycle);
            ruckig::InputParameter<ruckig::DynamicDOFs> input(dofs);
            ruckig::Trajectory<ruckig::DynamicDOFs> trajectory(dofs);
            if (kind != "sync") input.minimum_duration = least;
            if (kind == "cycles") input.duration_discretization = ruckig::DurationDiscretization::Discrete;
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

        if (kind == "anyposition" || kind == "anyvelocity") {
            // As a user leaves a limit out, or sets it to 0. operator>> does not read "inf".
            const bool position = kind == "anyposition";
            std::vector<double> x;
            for (std::string token; in >> token;) x.push_back(std::strtod(token.c_str(), nullptr));
            if (x.size() != (position ? 9u : 6u)) continue;
            if (!position) x.insert(x.begin(), {0.0, 0.0}), x.insert(x.begin() + 6, INFINITY);
            ruckig::Ruckig<1> otg;
            ruckig::InputParameter<1> input;
            ruckig::Trajectory<1> trajectory;
            input.control_interface = position ? ruckig::ControlInterface::Position : ruckig::ControlInterface::Velocity;
            input.current_position = {x[0]};
            input.target_position = {x[1]};
            input.current_velocity = {x[2]};
            input.current_acceleration = {x[3]};
            input.target_velocity = {x[4]};
            input.target_acceleration = {x[5]};
            input.max_velocity = {x[6]};
            input.max_acceleration = {x[7]};
            input.max_jerk = {x[8]};
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            const double duration = result >= 0 ? trajectory.get_duration() : 0.0;
            std::array<double, 1> p{}, v{}, a{};
            if (result >= 0) trajectory.at_time(duration, p, v, a);
            std::printf("%s %d %.17g %.17g %.17g %.17g\n", id.c_str(), result, duration, p[0], v[0], a[0]);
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

        if (kind == "pjdirectional") {
            // Position control between two states, with a minimum velocity and a minimum acceleration of their
            // own. Reports the end state and the least and greatest velocity and acceleration of 2000 samples.
            double d, v0, a0, vf, af, v_min, v_max, a_min, a_max, j_max;
            if (!(in >> d >> v0 >> a0 >> vf >> af >> v_min >> v_max >> a_min >> a_max >> j_max)) continue;
            double t_min = 0.0;
            const bool timed = static_cast<bool>(in >> t_min);
            ruckig::Ruckig<1> otg;
            ruckig::InputParameter<1> input;
            ruckig::Trajectory<1> trajectory;
            input.control_interface = ruckig::ControlInterface::Position;
            input.current_position = {0.0};
            input.current_velocity = {v0};
            input.current_acceleration = {a0};
            input.target_position = {d};
            input.target_velocity = {vf};
            input.target_acceleration = {af};
            input.max_velocity = {v_max};
            input.min_velocity = std::array<double, 1>{v_min};
            input.max_acceleration = {a_max};
            input.min_acceleration = std::array<double, 1>{a_min};
            input.max_jerk = {j_max};
            if (timed) input.minimum_duration = t_min;
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            if (result < 0) {
                std::printf("%s %d 0 0 0 0 0 0 0 0\n", id.c_str(), result);
                continue;
            }
            const double duration = trajectory.get_duration();
            std::array<double, 1> p, v, a;
            double v_lo = v0, v_hi = v0, a_lo = a0, a_hi = a0;
            const int samples = 2000;
            for (int i = 0; i <= samples; ++i) {
                trajectory.at_time(duration * i / samples, p, v, a);
                v_lo = std::min(v_lo, v[0]);
                v_hi = std::max(v_hi, v[0]);
                a_lo = std::min(a_lo, a[0]);
                a_hi = std::max(a_hi, a[0]);
            }
            std::printf("%s %d %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n", id.c_str(), result, duration,
                        p[0], v[0], a[0], v_lo, v_hi, a_lo, a_hi);
            continue;
        }

        if (kind == "joints") {
            // One synchronization and one control for each DoF, or a DoF that is switched off (mode 4).
            size_t dofs = 0;
            if (!(in >> dofs) || dofs == 0) continue;
            ruckig::Ruckig<ruckig::DynamicDOFs> otg(dofs);
            ruckig::InputParameter<ruckig::DynamicDOFs> input(dofs);
            ruckig::Trajectory<ruckig::DynamicDOFs> trajectory(dofs);
            std::vector<ruckig::Synchronization> modes(dofs);
            std::vector<ruckig::ControlInterface> controls(dofs);
            bool ok = true;
            for (size_t i = 0; i < dofs; ++i) {
                int mode, control;
                double x[9];
                if (!(in >> mode >> control)) ok = false;
                for (double& value : x) {
                    std::string word;  // it can be inf, which >> does not read as a number
                    if (!(in >> word)) ok = false;
                    value = std::strtod(word.c_str(), nullptr);
                }
                if (!ok) break;
                const ruckig::Synchronization known[] = {ruckig::Synchronization::Time,
                    ruckig::Synchronization::TimeIfNecessary, ruckig::Synchronization::Phase,
                    ruckig::Synchronization::None, ruckig::Synchronization::None};
                modes[i] = known[mode];
                controls[i] = control == 1 ? ruckig::ControlInterface::Velocity : ruckig::ControlInterface::Position;
                input.enabled[i] = mode != 4;
                input.current_position[i] = x[0];
                input.current_velocity[i] = x[1];
                input.current_acceleration[i] = x[2];
                input.target_position[i] = x[3];
                input.target_velocity[i] = x[4];
                input.target_acceleration[i] = x[5];
                input.max_velocity[i] = x[6];
                input.max_acceleration[i] = x[7];
                input.max_jerk[i] = x[8];
            }
            if (!ok) continue;
            input.per_dof_synchronization = modes;
            input.per_dof_control_interface = controls;
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            const double duration = result >= 0 ? trajectory.get_duration() : 0.0;
            std::printf("%s %d %.17g", id.c_str(), result, duration);
            std::vector<double> p(dofs), v(dofs), a(dofs);
            for (int k = 0; result >= 0 && k < 6; ++k) {
                trajectory.at_time(k < 5 ? duration * k / 5 : duration + 0.5, p, v, a);
                for (size_t i = 0; i < dofs; ++i) std::printf(" %.17g %.17g %.17g", p[i], v[i], a[i]);
            }
            std::printf("\n");
            continue;
        }

        if (kind == "recovery") {
            // A state that may be outside the limits, in position control with min and max limits. The target
            // is at rest at the position pf. Reports from when the trajectory stays within the limits. `window`
            // only says where to sample most densely; Ruckig does not see it.
            double v0, a0, v_min, v_max, a_min, a_max, j_max, pf = 0.0, window = 0.0;
            if (!(in >> v0 >> a0 >> v_min >> v_max >> a_min >> a_max >> j_max)) continue;
            if (in >> pf) in >> window;
            ruckig::Ruckig<1> otg;
            ruckig::InputParameter<1> input;
            ruckig::Trajectory<1> trajectory;
            input.control_interface = ruckig::ControlInterface::Position;
            input.current_position = {0.0};
            input.current_velocity = {v0};
            input.current_acceleration = {a0};
            input.target_position = {pf};
            input.target_velocity = {0.0};
            input.target_acceleration = {0.0};
            input.max_velocity = {v_max};
            input.min_velocity = std::array<double, 1>{v_min};
            input.max_acceleration = {a_max};
            input.min_acceleration = std::array<double, 1>{a_min};
            input.max_jerk = {j_max};
            const int result = static_cast<int>(otg.calculate(input, trajectory));
            if (result < 0) {
                std::printf("%s %d 0 0 0 0 0 0\n", id.c_str(), result);
                continue;
            }
            const double duration = trajectory.get_duration();
            const double slack = 1e-9;
            auto state = [&](double t, double& v, double& a) {
                std::array<double, 1> p_t, v_t, a_t;
                trajectory.at_time(t, p_t, v_t, a_t);
                v = v_t[0];
                a = a_t[0];
            };
            // Velocity and acceleration inside their limits; with `settle`, also the speed the state settles at.
            auto inside = [&](double t, bool settle) {
                double v, a;
                state(t, v, a);
                const double tv = slack * (v_max - v_min), ta = slack * (a_max - a_min);
                if (v > v_max + tv || v < v_min - tv || a > a_max + ta || a < a_min - ta) return false;
                const double w = v + a * std::fabs(a) / (2.0 * j_max);
                return !settle || (w <= v_max + tv && w >= v_min - tv);
            };
            // Where to look, in increasing order: 20000 equal steps over the trajectory; steps that grow by
            // 0.1 % from 1 ns, so that a stretch outside the limits is seen unless it is shorter than a
            // thousandth of its time since the start; and 20000 equal steps over twice the window.
            std::vector<double> grid;
            for (int i = 0; i <= 20000; ++i) grid.push_back(duration * i / 20000);
            for (double t = 1e-9; t < duration; t *= 1.001) grid.push_back(t);
            if (window > 0.0) {
                const double end = std::min(duration, 2.0 * window);
                for (int i = 1; i < 20000; ++i) grid.push_back(end * i / 20000);
            }
            std::sort(grid.begin(), grid.end());
            grid.erase(std::unique(grid.begin(), grid.end()), grid.end());
            // The end of the last stretch outside: the last such point of the grid, then bisection.
            auto from_when = [&](bool settle) {
                std::size_t last = grid.size();
                for (std::size_t i = 0; i < grid.size(); ++i) {
                    if (!inside(grid[i], settle)) last = i;
                }
                if (last == grid.size()) return 0.0;
                if (last + 1 == grid.size()) return duration;
                double out = grid[last], in_t = grid[last + 1];
                for (int i = 0; i < 60; ++i) {
                    const double mid = 0.5 * (out + in_t);
                    (inside(mid, settle) ? in_t : out) = mid;
                }
                return in_t;
            };
            const double t_limits = from_when(false), t_within = from_when(true);
            // Until then: how far the acceleration and the velocity go past the recovery bounds 2 and 3, and how
            // far the acceleration changes by more than the jerk limit allows between two points (condition 1).
            // The start counts: the trajectory has to begin at (v0, a0).
            std::vector<double> early;
            for (int i = 0; i <= 20000; ++i) early.push_back(t_within * i / 20000);
            for (double t : grid) {
                if (t < t_within) early.push_back(t);
            }
            std::sort(early.begin(), early.end());
            double a_out = 0.0, v_out = 0.0, j_out = 0.0;
            const double up = std::max(a0, 0.0), dn = std::max(-a0, 0.0);
            const double v_hi = std::max(v_max, v0 + up * up / (2.0 * j_max));
            const double v_lo = std::min(v_min, v0 - dn * dn / (2.0 * j_max));
            double t_before = 0.0, a_before = a0;
            for (std::size_t i = 0; i < early.size(); ++i) {
                const double t = early[i];
                double v, a;
                state(t, v, a);
                if (i == 0) {
                    a_out = std::fabs(a - a0);
                    v_out = std::fabs(v - v0);
                }
                a_out = std::max({a_out, a - std::max(a_max, a0 - j_max * t), std::min(a_min, a0 + j_max * t) - a});
                v_out = std::max({v_out, v - v_hi, v_lo - v});
                j_out = std::max(j_out, std::fabs(a - a_before) - j_max * (t - t_before));
                t_before = t;
                a_before = a;
            }
            std::printf("%s %d %.17g %.17g %.17g %.17g %.17g %.17g\n", id.c_str(), result, duration, t_limits,
                        t_within, a_out, v_out, j_out);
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
        if (kind == "brake" || kind == "vstate" || kind == "vdir") {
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
