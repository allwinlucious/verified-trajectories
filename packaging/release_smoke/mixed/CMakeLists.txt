# C at the top, which finds the package and links it before there is any C++.
cmake_minimum_required(VERSION 3.16)
project(top LANGUAGES C)
find_package(motion 0.1 REQUIRED)
add_executable(app app.c)
target_link_libraries(app PRIVATE motion::motion)
add_subdirectory(part)
