# CMakeLists.txt
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.

find_package(GTest CONFIG REQUIRED)

set(SUSHIHUB_GUI_FIXTURE_DIR "${CMAKE_CURRENT_LIST_DIR}/fixtures")

set(SUSHIHUB_GUI_TEST_SOURCES
    bridge_test.cpp
    event_test.cpp
    catalogue_test.cpp
    model_test.cpp
    install_facts_test.cpp)

add_executable(sushihub_gui_tests ${SUSHIHUB_GUI_TEST_SOURCES})
target_include_directories(sushihub_gui_tests PRIVATE "${CMAKE_CURRENT_LIST_DIR}")
target_link_libraries(sushihub_gui_tests
    PRIVATE sushihub_gui_bridge sushihub_gui_contract sushihub_gui_model
            GTest::gtest GTest::gtest_main sushihub_gui_warnings)
target_compile_definitions(sushihub_gui_tests
    PRIVATE SUSHIHUB_GUI_FIXTURE_DIR="${SUSHIHUB_GUI_FIXTURE_DIR}")

sushi_check_test_sizes(sushihub_gui_tests SOURCES ${SUSHIHUB_GUI_TEST_SOURCES})
sushi_precompile_headers(sushihub_gui_tests EXTRA <gtest/gtest.h>)
sushi_unity_tests(sushihub_gui_tests)

# Register one CTest entry per size prefix instead of invoking gtest_discover_tests per file.
add_test(NAME sushihub_gui_tests.small
    COMMAND sushihub_gui_tests --gtest_filter=Small_*:*/Small_*)
set_tests_properties(sushihub_gui_tests.small PROPERTIES LABELS small TIMEOUT 60)

add_test(NAME sushihub_gui_tests.medium
    COMMAND sushihub_gui_tests --gtest_filter=Medium_*:*/Medium_*)
set_tests_properties(sushihub_gui_tests.medium PROPERTIES LABELS medium TIMEOUT 300)

add_test(NAME sushihub_gui_tests.large
    COMMAND sushihub_gui_tests --gtest_filter=Large_*:*/Large_*)
set_tests_properties(sushihub_gui_tests.large PROPERTIES LABELS large TIMEOUT 900)
