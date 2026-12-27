# find_package(motion) for the archive of packaging/release.py: the target motion::motion, from whatever folder this file is in.
cmake_policy(VERSION 3.10...3.31)

if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux" OR NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|amd64|AMD64)$")
  set(motion_FOUND FALSE)
  set(motion_NOT_FOUND_MESSAGE "libmotion.so is for x86-64 Linux, not ${CMAKE_SYSTEM_NAME} on ${CMAKE_SYSTEM_PROCESSOR}")
  return()
endif()

if(NOT TARGET motion::motion)
  get_filename_component(_motion_prefix "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
  add_library(motion::motion SHARED IMPORTED)
  set_target_properties(motion::motion PROPERTIES
    IMPORTED_LOCATION "${_motion_prefix}/lib/libmotion.so"
    IMPORTED_NO_SONAME TRUE  # it has none: a program then asks for libmotion.so, not for this path
    INTERFACE_INCLUDE_DIRECTORIES "${_motion_prefix}/include"
    # motion.hpp needs C++17. A folder without a C++ compiler does not know the feature, so each user of the target is asked.
    INTERFACE_COMPILE_FEATURES "$<$<BOOL:$<CXX_COMPILER_ID>>:cxx_std_17>")
  unset(_motion_prefix)
endif()
