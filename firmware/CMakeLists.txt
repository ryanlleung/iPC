cmake_minimum_required(VERSION 3.19)

if (${TOOLCHAIN_LANGUAGE} MATCHES "MikroC")
    project(ipc LANGUAGES MikroC)
else()
    project(ipc LANGUAGES C ASM)
endif()

include(mikroeUtils)

# Build Debug. A Release build blanks the display: MikroE's prebuilt Release
# mikroSDK libraries (lib_ssd1963.a) were compiled with a non-volatile GPIO
# register struct, so ssd1963_write_command loses its WR low and the SSD1963
# never latches a command (confirmed by disassembly). LVGL, the pixel
# loop (lib/board/display_px.c), the screen toolkit (lib/uikit/) and the
# screens/ui*.c screens are compiled at -O2 below while the SDK libraries stay Debug. lib/board/display_lvgl.c
# must stay at -O0: it expands the static inline write_command/frame_start
# from the SDK lvgl_common.h, which hit the same non-volatile GPIO struct
# (at -O2 nothing reaches the panel). The hardware drivers stay
# at -O0 too: some bit-bang or count delay loops (clicks.c, extflash.c,
# eth_hw.c), so their timing does not change.
include(${CMAKE_CURRENT_SOURCE_DIR}/lib/board/1ms_timer/TimerHeaderConfig.cmake)
set(LVGL_VERSION "9.4.0" CACHE STRING "" FORCE)
set(PROJECT_TYPE "lvgl_designer" CACHE STRING "" FORCE)

add_executable(ipc
    # The project: NECTO's own files, the build options and the main loop.
    lib/board/1ms_Timer.h
    resource.mres
    main_screen.mscr
    main_screen.c
    main_screen.h
    ipc_config.h
    lib_config.h
    main.c
    # lib/: the libraries shared between controllers (lib/README.md).
    lib/board/display_lvgl.h
    lib/board/display_lvgl.c
    lib/board/display_px.h
    lib/board/display_px.c
    lib/board/lv_port_indev.h
    lib/board/lv_port_indev.c
    lib/board/tick.h
    lib/board/tick.c
    lib/board/extflash.h
    lib/board/extflash.c
    lib/board/rtclock.h
    lib/board/rtclock.c
    lib/board/sysinfo.h
    lib/board/sysinfo.c
    lib/board/fixed.h
    lib/board/fixed.c
    lib/net/eth_hw.h
    lib/net/eth_hw.c
    lib/net/ethlink.h
    lib/net/ethlink.c
    lib/net/link.h
    lib/net/link.c
    lib/net/netaddr.h
    lib/net/netaddr.c
    lib/net/textport.h
    lib/net/textport.c
    lib/net/modbus.h
    lib/net/modbus.c
    lib/store/store.h
    lib/store/store.c
    lib/hours/hours.h
    lib/hours/hours.c
    lib/events/events.h
    lib/events/events.c
    lib/trend/trend.h
    lib/trend/trend.c
    lib/uikit/uikit.h
    lib/uikit/uikit.c
    lib/uikit/ui_popup.c
    lib/uikit/ui_font_12.c
    lib/uikit/ui_font_16.c
    lib/uikit/ui_font_26.c
    lib/uikit/ui_font_40.c
    # clicks/: the Click boards and the limit switch input.
    clicks/clicks.h
    clicks/clicks.c
    clicks/stepper3.h
    clicks/stepper3.c
    clicks/limit.h
    clicks/limit.c
    clicks/baro.h
    clicks/baro.c
    # app/: the valve, the control loop, the settings and the remote commands.
    app/valve.h
    app/valve.c
    app/valvepos.h
    app/valvepos.c
    app/ctrl.h
    app/ctrl.c
    app/cal.h
    app/cal.c
    app/sense.h
    app/sense.c
    app/trendlog.h
    app/trendlog.c
    app/cfg.h
    app/cfg.c
    app/remote.h
    app/remote.c
    app/mbmap.c
    # screens/: the touch screens.
    screens/ui.h
    screens/ui.c
    screens/ui_home.c
    screens/ui_valve.c
    screens/ui_settings.c
    screens/ui_trend.c
    screens/motor_screen.h
    screens/motor_screen.c
    screens/ui_img_logo.c
)

set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS resource.mres)
############################ ipc GENERATED CODE START ###########################
############################ ipc GENERATED CODE END ###########################

find_package(MikroC.Core REQUIRED)
find_package_me(MikroSDK.LVGL.Common REQUIRED)
find_package_me(MikroSDK.GraphicLibrary REQUIRED)
find_package_me(MikroSDK.USB.Tiny REQUIRED)
find_package_me(MikroSDK.Ethernet.CycloneTCP REQUIRED)

lvgl_designer_generator(ipc resource.mres main_screen.mscr)

target_link_libraries(ipc
    PUBLIC
        MikroC.Core
        MikroSDK.LVGL.Common
        MikroSDK.GraphicLibrary
        MikroSDK.USB.Tiny
        MikroSDK.Ethernet.CycloneTCP
        lvgl
)

target_compile_definitions(ipc PUBLIC
    ${tim_list}
)

target_include_directories(ipc
    PUBLIC
        .
        lib/board
        lib/net
        lib/store
        lib/hours
        lib/events
        lib/trend
        lib/uikit
        clicks
        app
        screens
)

if((${MCU_FLASH} LESS 184320) OR (${MCU_RAM} LESS 24576)) ## 180KB Flash / 24KB RAM recommended.
    message(FATAL_ERROR ": ${MCU_NAME} does not have recommended memory for this example.")
endif()

if(COMPILER_REVISION)
    if(${COMPILER_REVISION} VERSION_GREATER_EQUAL "1.0")
        if(${TOOLCHAIN_LANGUAGE} STREQUAL "GNU")
            if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/.meproject)
                fetch_startup_name(${CMAKE_CURRENT_SOURCE_DIR}/.meproject startupName)
                if(startupName)
                    add_startup_all_targets(. ${CMAKE_CURRENT_SOURCE_DIR} ${startupName})
                endif()
                fetch_linker_name(${CMAKE_CURRENT_SOURCE_DIR}/.meproject linkerName)
                if(linkerName)
                    add_ld_all_targets(. ${CMAKE_CURRENT_SOURCE_DIR} ${linkerName})
                endif()
            endif()
        endif()
    endif()
endif()
add_subdirectory(lvgl_940)

set_source_files_properties(lib/board/display_px.c lib/uikit/uikit.c lib/uikit/ui_popup.c
    screens/ui.c screens/ui_home.c screens/ui_valve.c screens/ui_settings.c screens/ui_trend.c
    PROPERTIES COMPILE_OPTIONS "-O2")
get_target_property(_lvgl_real lvgl ALIASED_TARGET)
if(NOT _lvgl_real)
    set(_lvgl_real lvgl)
endif()
target_compile_options(${_lvgl_real} PRIVATE -O2)
