cmake_minimum_required(VERSION 3.22)
project(pycompose_gpu C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

# Android 15/16 16KB page alignment
set(CMAKE_SHARED_LINKER_FLAGS "${CMAKE_SHARED_LINKER_FLAGS} -Wl,-z,max-page-size=16384")

# Standalone Android OpenGL ES 2.0 + ANativeWindow JNI library (zero SDL2 dependency)
add_library(pycompose_gpu SHARED
    src/pycompose_android_jni.c
)

target_link_libraries(pycompose_gpu
    log
    android
    EGL
    GLESv2
    m
)
