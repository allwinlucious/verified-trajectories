find_package(ament_cmake_gtest REQUIRED)
find_package(moveit_ros_planning REQUIRED)
find_package(ruckig REQUIRED)

# MoveIt's own test of its jerk-limited smoothing, unchanged. moveit_names.cpp gives it the functions of this package under MoveIt's names;
# MoveIt's library with its own ones is not linked.
file(DOWNLOAD
  https://raw.githubusercontent.com/moveit/moveit2/93e077cf/moveit_core/trajectory_processing/test/test_ruckig_traj_smoothing.cpp
  ${CMAKE_CURRENT_BINARY_DIR}/test_ruckig_traj_smoothing.cpp
  EXPECTED_HASH SHA256=6f6a0da5d38963e200364d0a7755cb32dea0f2c3a8af335735abe294a7ef3dcd)
ament_add_gtest(moveit_own_tests ${CMAKE_CURRENT_BINARY_DIR}/test_ruckig_traj_smoothing.cpp moveit_names.cpp)
target_link_libraries(moveit_own_tests motion_moveit_adapter moveit_core::moveit_test_utils)

ament_add_gtest(test_waypoints test_waypoints.cpp TIMEOUT 300)
target_include_directories(test_waypoints PRIVATE ../src)  # slowing.hpp, to ask another solver
target_link_libraries(test_waypoints motion_moveit_adapter motion::motion moveit_core::moveit_planning_interface moveit_core::moveit_test_utils
  moveit_core::moveit_trajectory_processing pluginlib::pluginlib ruckig::ruckig)
