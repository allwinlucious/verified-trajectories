cmake_minimum_required(VERSION 3.22)
project(motion_moveit_adapter CXX)

find_package(ament_cmake REQUIRED)
find_package(motion 0.2 REQUIRED)  # the packaged library: ../../docs/install.md
find_package(moveit_core REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)

add_library(motion_moveit_adapter SHARED src/adapter.cpp src/slowing.cpp src/smoothing.cpp)
target_compile_features(motion_moveit_adapter PUBLIC cxx_std_17)
target_compile_options(motion_moveit_adapter PRIVATE -Wall -Wextra -Wno-unused-parameter)
target_include_directories(motion_moveit_adapter PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include> $<INSTALL_INTERFACE:include/motion_moveit_adapter>)
target_link_libraries(motion_moveit_adapter
  PUBLIC moveit_core::moveit_robot_model moveit_core::moveit_robot_trajectory
  PRIVATE motion::motion moveit_core::moveit_planning_interface pluginlib::pluginlib rclcpp::rclcpp ${moveit_msgs_TARGETS})
# The installed plugin finds libmotion.so where it was unpacked.
set_target_properties(motion_moveit_adapter PROPERTIES INSTALL_RPATH_USE_LINK_PATH TRUE)

pluginlib_export_plugin_description_file(moveit_core adapters.xml)
install(TARGETS motion_moveit_adapter)
install(DIRECTORY include/ DESTINATION include/motion_moveit_adapter)

if(BUILD_TESTING)
  add_subdirectory(test)
endif()

ament_package()
