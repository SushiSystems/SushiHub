# CMakeLists.txt
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.

cmake_minimum_required(VERSION 3.29)

# Locate sushicore's CMake module folder when configured outside CMakeDriver.
set(_sushihub_has_sushibuild FALSE)
foreach(_dir IN LISTS CMAKE_MODULE_PATH)
    if(EXISTS "${_dir}/SushiBuild.cmake")
        set(_sushihub_has_sushibuild TRUE)
        break()
    endif()
endforeach()
if(NOT _sushihub_has_sushibuild)
    find_package(Python 3.11 QUIET COMPONENTS Interpreter)
    if(Python_Interpreter_FOUND)
        execute_process(
            COMMAND "${Python_EXECUTABLE}" -c
                    "import sushicore.cmake_modules as m; print(m.K_CMAKE_MODULES.as_posix())"
            OUTPUT_VARIABLE _sushicore_cmake_dir
            RESULT_VARIABLE _sushicore_cmake_rc
            OUTPUT_STRIP_TRAILING_WHITESPACE)
        if(_sushicore_cmake_rc EQUAL 0 AND EXISTS "${_sushicore_cmake_dir}/SushiBuild.cmake")
            list(APPEND CMAKE_MODULE_PATH "${_sushicore_cmake_dir}")
        endif()
    endif()
endif()

# Resolve the workspace vcpkg root before SushiToolchain probes VCPKG_ROOT.
if(NOT DEFINED CMAKE_TOOLCHAIN_FILE AND NOT DEFINED VCPKG_ROOT AND NOT DEFINED ENV{VCPKG_ROOT})
    if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/../dependencies/vcpkg/scripts/buildsystems/vcpkg.cmake")
        set(VCPKG_ROOT "${CMAKE_CURRENT_LIST_DIR}/../dependencies/vcpkg" CACHE PATH "vcpkg root")
    endif()
endif()

include(SushiBuild)
sushi_vcpkg_disable_applocal()
sushi_toolchain_bootstrap()

project(sushihub_gui VERSION 0.2.0 LANGUAGES CXX)

sushi_build_policy()
sushi_pin_abi()
sushi_sanitizers(sushihub_gui)
link_libraries(sushihub_gui_sanitizers)

option(SUSHIHUB_GUI_BUILD_TESTS "Build the GoogleTest suites." ON)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(sushihub_gui_warnings INTERFACE)
if(MSVC)
    target_compile_options(sushihub_gui_warnings INTERFACE /W4 /permissive-)
else()
    target_compile_options(sushihub_gui_warnings INTERFACE -Wall -Wextra -Wpedantic)
endif()

add_subdirectory(src)

if(SUSHIHUB_GUI_BUILD_TESTS)
    enable_testing()
    add_subdirectory(tests)
endif()

sushi_vcpkg_deploy_runtime(ROOT "${CMAKE_CURRENT_LIST_DIR}")
