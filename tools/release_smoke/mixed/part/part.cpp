#include <motion.hpp>
motion::Result<motion::Trajectory> part(const motion::Input &input) { return motion::plan(input); }
