# PrismCodecConfig.cmake — CMake package config for PRISM C/C++ Library
#
# Usage in your CMakeLists.txt:
#   list(APPEND CMAKE_PREFIX_PATH "/path/to/prism-cpp-1.1.0-<os>/cmake")
#   find_package(PrismCodec REQUIRED)
#   target_link_libraries(my_app PRIVATE Prism::PrismCodec)

get_filename_component(_PRISM_PREFIX "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
set(_PRISM_INCLUDE_DIR "${_PRISM_PREFIX}/include")
set(_PRISM_LIB_DIR "${_PRISM_PREFIX}/lib")

if(NOT TARGET Prism::PrismCodec)
    if(WIN32)
        if(EXISTS "${_PRISM_LIB_DIR}/prism_codec.dll.lib" AND EXISTS "${_PRISM_LIB_DIR}/prism_codec.dll")
            add_library(Prism::PrismCodec SHARED IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_IMPLIB "${_PRISM_LIB_DIR}/prism_codec.dll.lib"
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/prism_codec.dll"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
            )
        else()
            add_library(Prism::PrismCodec STATIC IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/prism_codec.lib"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
            )
        endif()
    elseif(APPLE)
        if(EXISTS "${_PRISM_LIB_DIR}/libprism_codec.dylib")
            add_library(Prism::PrismCodec SHARED IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/libprism_codec.dylib"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
            )
        else()
            add_library(Prism::PrismCodec STATIC IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/libprism_codec.a"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
            )
        endif()
    else()
        if(EXISTS "${_PRISM_LIB_DIR}/libprism_codec.so")
            add_library(Prism::PrismCodec SHARED IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/libprism_codec.so"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
            )
        else()
            add_library(Prism::PrismCodec STATIC IMPORTED)
            set_target_properties(Prism::PrismCodec PROPERTIES
                IMPORTED_LOCATION "${_PRISM_LIB_DIR}/libprism_codec.a"
                INTERFACE_INCLUDE_DIRECTORIES "${_PRISM_INCLUDE_DIR}"
                INTERFACE_LINK_LIBRARIES "pthread;dl;m"
            )
        endif()
    endif()
endif()

set(PrismCodec_FOUND TRUE)
