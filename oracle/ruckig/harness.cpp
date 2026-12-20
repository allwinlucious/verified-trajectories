// Runs Ruckig's public API on the cases of tests/cases.py, for comparison with the spec.
//
// stdin, one case per line:   id kind v0 vf a_max a_min t_f       (kind: fastest | with_duration)
//                              id position D v_max a_max 0 0      (rest to rest)
//                              id position D v_max a_max j_max 0  (rest to rest, jerk-limited)
//                              id pstate D v0 vf v_max a_max      (position from any state, accel-limited)
//                              id jerk v0 vf a_max j_max 0         (velocity control, jerk-limited)
//                              id brake v0 a0 a_max j_max 0        (stop to rest from (v0, a0))
//                              id vstate v0 a0 vf af a_max j_max   (velocity control from (v0, a0) to (vf, af))
// stdout, one result per line: id result duration a v_end
//                              id result duration v_peak p_end    (position)
//                              id result duration v_end p_end     (pstate)
//                              id result duration a_peak v_end    (jerk)
//                              id result duration a_end v_end     (brake, vstate)
//
// Ruckig is used as any user would: velocity control interface, one DoF, max_jerk left at its default
// (infinity), which gives acceleration-limited profiles. For with_duration, t_f is the minimum_duration.
// `a` is the acceleration at the profile's midpoint, `v_end` the velocity at its end.
#include <cstdio>
#include <iostream>
#include <sstream>
#include <string>

#include <ruckig/ruckig.hpp>

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream in(line);
        std::string id, kind;
        in >> id >> kind;

        ruckig::Ruckig<1> otg;
        ruckig::InputParameter<1> input;
        ruckig::Trajectory<1> trajectory;
        if (kind == "vstate") {
            double v0, a0, vf, af, a_max, j_max;
            in >> v0 >> a0 >> vf >> af >> a_max >> j_max;
            input.control_interface = ruckig::ControlInterface::Velocity;
            input.current_position = {0.0};
            input.current_velocity = {v0};
            input.current_acceleration = {a0};
            input.target_velocity = {vf};
            input.target_acceleration = {af};
            input.max_velocity = {1e300};
            input.max_acceleration = {a_max};
            input.max_jerk = {j_max};
            int result = static_cast<int>(otg.calculate(input, trajectory));
            double duration = trajectory.get_duration();
            std::array<double, 1> p_end, v_end, a_end;
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a_end[0], v_end[0]);
            continue;
        }
        double v0, vf, a_max, a_min, t_f;
        in >> v0 >> vf >> a_max >> a_min >> t_f;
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
            int result = static_cast<int>(otg.calculate(input, trajectory));
            double duration = trajectory.get_duration();
            std::array<double, 1> p, v, a, p_end, v_end, a_end;
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a_end[0], v_end[0]);
            continue;
        }
        if (kind == "jerk") {
            input.control_interface = ruckig::ControlInterface::Velocity;
            input.current_position = {0.0};
            input.current_velocity = {v0};
            input.current_acceleration = {0.0};
            input.target_velocity = {vf};
            input.target_acceleration = {0.0};
            input.max_velocity = {1e300};
            input.max_acceleration = {a_max};
            input.max_jerk = {a_min};  // the fifth column is j_max for this kind
            int result = static_cast<int>(otg.calculate(input, trajectory));
            double duration = trajectory.get_duration();
            std::array<double, 1> p, v, a, p_end, v_end, a_end;
            trajectory.at_time(duration / 2, p, v, a);
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a[0], v_end[0]);
            continue;
        }
        if (kind == "pstate") {
            const double D = v0, v_init = vf, v_target = a_max, v_max = a_min, acc = t_f;
            input.control_interface = ruckig::ControlInterface::Position;
            input.current_position = {0.0};
            input.current_velocity = {v_init};
            input.current_acceleration = {0.0};
            input.target_position = {D};
            input.target_velocity = {v_target};
            input.target_acceleration = {0.0};
            input.max_velocity = {v_max};
            input.max_acceleration = {acc};
            double min_dur = 0.0;
            if (in >> min_dur && min_dur > 0.0) input.minimum_duration = min_dur;
            int result = static_cast<int>(otg.calculate(input, trajectory));
            double duration = trajectory.get_duration();
            std::array<double, 1> p_end, v_end, a_end;
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, v_end[0], p_end[0]);
            continue;
        }
        if (kind == "position") {
            const double D = v0, v_max = vf, acc = a_max;
            input.current_position = {0.0};
            input.current_velocity = {0.0};
            input.current_acceleration = {0.0};
            input.target_position = {D};
            input.target_velocity = {0.0};
            input.target_acceleration = {0.0};
            input.max_velocity = {v_max};
            input.max_acceleration = {acc};
            if (a_min > 0) input.max_jerk = {a_min};  // the fifth column is j_max (0: no jerk limit)
            int result = static_cast<int>(otg.calculate(input, trajectory));
            double duration = trajectory.get_duration();
            std::array<double, 1> p, v, a, p_end, v_end, a_end;
            trajectory.at_time(duration / 2, p, v, a);
            trajectory.at_time(duration, p_end, v_end, a_end);
            std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, v[0], p_end[0]);
            continue;
        }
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

        int result = static_cast<int>(otg.calculate(input, trajectory));
        double duration = trajectory.get_duration();
        std::array<double, 1> p, v, a, p_end, v_end, a_end;
        trajectory.at_time(duration / 2, p, v, a);
        trajectory.at_time(duration, p_end, v_end, a_end);
        std::printf("%s %d %.17g %.17g %.17g\n", id.c_str(), result, duration, a[0], v_end[0]);
    }
}
