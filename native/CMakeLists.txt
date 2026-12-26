cmake_minimum_required(VERSION 3.22)
project(pycompose_native C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

# Android 15/16 16KB page alignment
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")

if(NOT DEFINED SDL2_PREBUILT_DIR)
  message(FATAL_ERROR "Set -DSDL2_PREBUILT_DIR=/path/to/jniLibs/arm64-v8a")
endif()

add_library(pycompose_native SHARED
    src/pycompose_native.c
    src/pycompose_android_jni.c
)

target_include_directories(pycompose_native PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
    ${SDL2_INCLUDE_DIR}
)

target_link_libraries(pycompose_native
    ${SDL2_PREBUILT_DIR}/libSDL2.so
    ${SDL2_PREBUILT_DIR}/libSDL2_image.so
    ${SDL2_PREBUILT_DIR}/libSDL2_ttf.so
    ${SDL2_PREBUILT_DIR}/libSDL2_mixer.so
    log
    android
    GLESv3
    EGL
    m
)

# Clean standalone Android GPU + ANativeWindow JNI library (zero SDL2 JNI_OnLoad dependency)
add_library(pycompose_gpu SHARED
    src/pycompose_android_jni.c
)
target_include_directories(pycompose_gpu PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)
target_link_libraries(pycompose_gpu
    log
    android
    EGL
    GLESv3
    GLESv2
    m
)
