cmake_minimum_required(VERSION 3.18)
project(zedboard_systemc_vp LANGUAGES CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# ----------------------------------------------------------------------------
# 1. Discover Existing SystemC Installation
#    Priority:
#      a) -DSYSTEMC_HOME=... or $ENV{SYSTEMC_HOME}
#      b) /opt/systemc-2.3.4 (Accellera SystemC 2.3.4 pre-installed in WSL)
#      c) SystemC 3.0.2 / distro package (/usr/include, /usr/lib/x86_64-linux-gnu)
# ----------------------------------------------------------------------------
if(NOT DEFINED SYSTEMC_HOME AND DEFINED ENV{SYSTEMC_HOME})
    set(SYSTEMC_HOME "$ENV{SYSTEMC_HOME}" CACHE PATH "SystemC installation prefix")
elseif(NOT DEFINED SYSTEMC_HOME AND EXISTS "/opt/systemc-2.3.4/include/systemc.h")
    set(SYSTEMC_HOME "/opt/systemc-2.3.4" CACHE PATH "SystemC installation prefix")
else()
    set(SYSTEMC_HOME "" CACHE PATH "SystemC installation prefix (empty = system default)")
endif()

if(SYSTEMC_HOME)
    find_path(SYSTEMC_INCLUDE_DIR
        NAMES systemc systemc.h
        PATHS "${SYSTEMC_HOME}/include"
        NO_DEFAULT_PATH
        REQUIRED)
    find_library(SYSTEMC_LIBRARY
        NAMES systemc
        PATHS "${SYSTEMC_HOME}/lib64" "${SYSTEMC_HOME}/lib" "${SYSTEMC_HOME}/lib/x86_64-linux-gnu" "${SYSTEMC_HOME}/lib-linux64"
        NO_DEFAULT_PATH
        REQUIRED)
else()
    find_path(SYSTEMC_INCLUDE_DIR NAMES systemc systemc.h REQUIRED)
    find_library(SYSTEMC_LIBRARY NAMES systemc REQUIRED)
endif()

find_package(Threads REQUIRED)

add_library(SystemC::systemc UNKNOWN IMPORTED GLOBAL)
set_target_properties(SystemC::systemc PROPERTIES
    IMPORTED_LOCATION "${SYSTEMC_LIBRARY}"
    INTERFACE_INCLUDE_DIRECTORIES "${SYSTEMC_INCLUDE_DIR}"
    INTERFACE_LINK_LIBRARIES Threads::Threads)

get_filename_component(_systemc_libdir "${SYSTEMC_LIBRARY}" DIRECTORY)
set(CMAKE_BUILD_RPATH "${_systemc_libdir}")
set(CMAKE_INSTALL_RPATH "${_systemc_libdir}")

message(STATUS "[ZedBoard-VP] Using SystemC headers : ${SYSTEMC_INCLUDE_DIR}")
message(STATUS "[ZedBoard-VP] Using SystemC library : ${SYSTEMC_LIBRARY}")

# ----------------------------------------------------------------------------
# 2. Optional Cycle-Accurate Verilator --sc RTL Co-Simulation Engine
# ----------------------------------------------------------------------------
option(ZB_VP_ENABLE_VERILATOR_COSIM "Enable cycle-accurate Verilator --sc RTL co-simulation of zedboard_npu_subsys.sv" ON)

set(VERILATED_SOURCES "")
set(VERILATED_INCLUDES "")

if(ZB_VP_ENABLE_VERILATOR_COSIM)
    find_program(VERILATOR_BIN verilator)
    find_path(VERILATOR_ROOT_INCLUDE verilated.h
        HINTS /usr/share/verilator/include $ENV{VERILATOR_ROOT}/include)

    if(VERILATOR_BIN AND VERILATOR_ROOT_INCLUDE)
        set(VERILATED_DIR "${CMAKE_CURRENT_BINARY_DIR}/verilated_subsys")
        file(MAKE_DIRECTORY "${VERILATED_DIR}")
        get_filename_component(REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../../.." ABSOLUTE)
        file(GLOB ZB_RTL_SV "${REPO_ROOT}/fpga/zedboard/rtl/*.sv")
        list(SORT ZB_RTL_SV)

        message(STATUS "[ZedBoard-VP] Running Verilator --sc on zedboard_npu_subsys.sv + 132 SVAs...")
        execute_process(
            COMMAND "${VERILATOR_BIN}"
                --sc --assert
                -Wno-fatal -Wno-lint -Wno-style
                --top-module zedboard_npu_subsys
                --Mdir "${VERILATED_DIR}"
                ${ZB_RTL_SV}
                "${REPO_ROOT}/p4/assertions/npu_assertions.sv"
            RESULT_VARIABLE _verilator_rc
        )
        if(NOT _verilator_rc EQUAL 0)
            message(FATAL_ERROR "Verilator --sc elaboration failed with exit code ${_verilator_rc}")
        endif()

        file(GLOB VERILATED_GEN_CPP "${VERILATED_DIR}/*.cpp")
        set(VERILATED_SOURCES
            ${VERILATED_GEN_CPP}
            "${VERILATOR_ROOT_INCLUDE}/verilated.cpp"
            "${VERILATOR_ROOT_INCLUDE}/verilated_threads.cpp"
        )
        set(VERILATED_INCLUDES
            "${VERILATED_DIR}"
            "${VERILATOR_ROOT_INCLUDE}"
        )
    else()
        message(WARNING "[ZedBoard-VP] Verilator not found; building TLM-2.0 engine only.")
        set(ZB_VP_ENABLE_VERILATOR_COSIM OFF)
    endif()
endif()

# ----------------------------------------------------------------------------
# 3. ZedBoard SystemC Virtual Platform Executable (zedboard_vp)
# ----------------------------------------------------------------------------
add_executable(zedboard_vp
    src/zynq_ps_peripherals.cpp
    src/zedboard_npu_tlm.cpp
    src/zedboard_npu_rtl_cosim.cpp
    src/vp_main.cpp
    ${VERILATED_SOURCES}
)

target_include_directories(zedboard_vp PRIVATE
    include
    ../../sw
)

if(VERILATED_INCLUDES)
    target_include_directories(zedboard_vp SYSTEM PRIVATE ${VERILATED_INCLUDES})
endif()

if(ZB_VP_ENABLE_VERILATOR_COSIM)
    target_compile_definitions(zedboard_vp PRIVATE ZB_VP_ENABLE_VERILATOR_COSIM=1)
endif()

target_link_libraries(zedboard_vp PRIVATE SystemC::systemc Threads::Threads)
target_compile_options(zedboard_vp PRIVATE -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -Wno-sign-compare -Wno-unused-variable)

# ----------------------------------------------------------------------------
# 4. Robustness self-test harness (sw/zedboard_selftest_app.c on the RTL co-sim)
# ----------------------------------------------------------------------------
if(ZB_VP_ENABLE_VERILATOR_COSIM)
    add_executable(zedboard_vp_selftest
        src/zynq_ps_peripherals.cpp
        src/zedboard_npu_rtl_cosim.cpp
        src/vp_selftest_main.cpp
        ${VERILATED_SOURCES}
    )
    target_include_directories(zedboard_vp_selftest PRIVATE include ../../sw)
    target_include_directories(zedboard_vp_selftest SYSTEM PRIVATE ${VERILATED_INCLUDES})
    target_compile_definitions(zedboard_vp_selftest PRIVATE ZB_VP_ENABLE_VERILATOR_COSIM=1)
    target_link_libraries(zedboard_vp_selftest PRIVATE SystemC::systemc Threads::Threads)
    target_compile_options(zedboard_vp_selftest PRIVATE -Wall -Wextra -Wno-unused-function -Wno-unused-parameter -Wno-sign-compare -Wno-unused-variable)
endif()
