# A project of someone who has only the archive: C++ and C with motion::motion. inside.sh copies the sources here.
cmake_minimum_required(VERSION 3.16)
project(uses_motion LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 14)  # the target asks for C++17
find_package(motion 0.1 REQUIRED)
add_executable(cpp joints_hpp.cpp)
add_executable(c version.c)
target_link_libraries(cpp PRIVATE motion::motion)
target_link_libraries(c PRIVATE motion::motion)
