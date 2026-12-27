// Questions about a motion: how far it goes, when it is at a position, and when it turns.
#include <cstdio>
#include <motion.hpp>

int main() {
    // the joint moves away from its target at first, so it has to turn back
    const motion::Input input{MOTION_POSITION, {0, 1, 0}, {-0.5, 0, 0}, {1, 3, 20}};  // control, current, target, limits
    const motion::Trajectory move = motion::plan(input).value();

    const motion::Range range = move.extrema().value();  // over all times, not only sampled ones
    std::printf("from %.4f m (at %.4f s) to %.4f m (at %.4f s)\n", range.least, range.least_at, range.greatest, range.greatest_at);
    std::printf("turns at %.4f s\n", move.first_time_at_speed(0).value().time);
    const motion::Instant first = move.first_time_at(0.1).value(), again = move.first_time_at(0.1, range.greatest_at).value();
    std::printf("at 0.1 m: %.4f s, and again %.4f s\n", first.time, again.time);
    std::printf("at 0.3 m: %s\n", move.first_time_at(0.3).value().found ? "yes" : "never");
}
