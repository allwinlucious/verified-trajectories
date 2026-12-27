// Ruckig in a control loop, through its public API only, for tests/random/stress_replan.py.
//
//   docker build --target build -t ruckig-build tests/ruckig
//   docker run --rm -v "$PWD":/work -w /ruckig/src/ruckig ruckig-build sh -c \
//     'g++ -std=c++17 -O2 -static -I /ruckig/include -o /work/build/ruckig-loop /work/tests/ruckig/loop.cpp $(ls *.cpp | grep -v cloud_client)'
//
// usage: ruckig-loop (calculate|update) CYCLE LAPS < moves
// a move: control p0 v0 a0 pf vf af v_max a_max j_max     (control: position | velocity)
//
// calculate  plans again in every cycle, from the state that at_time gives one cycle into the last plan
// update     the documented online loop: update(), then pass_to_input()
//
// A move: "arrives" once a plan ends within the next cycle, "never" after LAPS times the first duration and 100
// cycles. After a refusal the last plan is followed for another cycle. Output: end, cycles, first duration, refusals.
#include <cmath>
#include <cstdio>
#include <iostream>
#include <string>

#include <ruckig/ruckig.hpp>

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    const bool online = std::string(argv[1]) == "update";
    const double cycle = std::stod(argv[2]), laps = std::stod(argv[3]);
    std::string control, jerk;
    double p0, v0, a0, pf, vf, af, v, a;
    while (std::cin >> control >> p0 >> v0 >> a0 >> pf >> vf >> af >> v >> a >> jerk) {
        ruckig::Ruckig<1> otg {cycle};
        ruckig::InputParameter<1> in;
        ruckig::OutputParameter<1> out;
        if (control == "velocity") in.control_interface = ruckig::ControlInterface::Velocity;
        in.current_position = {p0};
        in.current_velocity = {v0};
        in.current_acceleration = {a0};
        in.target_position = {pf};
        in.target_velocity = {vf};
        in.target_acceleration = {af};
        in.max_velocity = {v};
        in.max_acceleration = {a};
        if (jerk != "inf") in.max_jerk = {std::stod(jerk)};
        const char* end = "arrives";
        long cycles = 0, refused = 0;
        ruckig::Trajectory<1> plan;
        const int start = int(otg.calculate(in, plan));
        const double first = start < 0 ? 0 : plan.get_duration();
        const double most = laps * first / cycle + 100;
        if (start < 0) end = "refused";
        else if (online) {
            while (true) {
                const auto result = otg.update(in, out);
                cycles++;
                if (result == ruckig::Result::Finished) break;
                if (result != ruckig::Result::Working) { end = "refused"; break; }
                out.pass_to_input(in);
                if (cycles > most) { end = "never"; break; }
            }
        } else {
            for (double ahead = 1; plan.get_duration() > ahead * cycle;) {
                std::array<double, 1> p, u, b;
                plan.at_time(ahead * cycle, p, u, b);
                in.current_position = p;
                in.current_velocity = u;
                in.current_acceleration = b;
                ruckig::Trajectory<1> next;
                cycles++;
                if (int(otg.calculate(in, next)) < 0) { refused++; ahead++; } else { plan = next; ahead = 1; }
                if (cycles > most) { end = "never"; break; }
            }
        }
        std::printf("%s %ld %.17g %ld\n", end, cycles, first, refused);
    }
}
