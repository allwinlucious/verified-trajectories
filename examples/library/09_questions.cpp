// Questions about a motion that first goes the wrong way: how far does it go, and when is it at a position?
#include <cstdio>
#include "motion.hpp"

int main() {
    const auto move = motion::plan({MOTION_POSITION, {0, 1, 0}, {-0.1, 0, 0}, {1, 2, 10}}).value();
    const motion::Range range = move.extrema().value();
    std::printf("between %.3f m and %.3f m, which it reaches after %.3f s\n", range.least, range.greatest, range.greatest_at);
    const motion::Instant first = move.first_time_at(0.2).value();  // found is 0 if it is never there
    const motion::Instant again = move.first_time_at(0.2, range.greatest_at).value();
    std::printf("at 0.2 m after %.3f s and after %.3f s\n", first.time, again.time);
    std::printf("at 1 m: %s\n", move.first_time_at(1).value().found ? "reached" : "never");
}
