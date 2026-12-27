// What an error says.
#include <cstdio>
#include "motion.hpp"

int main() {
    motion::Input input{MOTION_POSITION, {0, 0, 0}, {1, 3, 0}, {2, 5, 10}};
    const auto refused = motion::plan(input);  // nothing is thrown: ask ok() and error()
    if (!refused.ok()) std::printf("%s\n", motion::text(refused.error()));
    const motion::Reason reason = motion::check(input);  // which rule the input breaks
    std::printf("rule %u: %s, %.1f\n", static_cast<unsigned>(reason.rule), reason.text, reason.value);
    try {
        motion::plan({MOTION_POSITION, {0, 0, 0}, {1, 0, 0}, {0, 5, 10}}).value();  // value() throws motion::Exception
    } catch (const motion::Exception &error) {
        std::printf("%s\n", error.what());
    }
    input.target.v = 2;  // arrive at the speed limit, not past it
    std::printf("check: %s, %.3f s\n", motion::check(input).rule == 0 ? "accepted" : "refused",
                motion::plan(input).value().duration().value());
}
