cmake_minimum_required(VERSION 3.16)
project(polynest_auditor CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(nlohmann_json REQUIRED)

add_executable(polynest_auditor
    src/main.cpp
    src/geometry.cpp
)

target_include_directories(polynest_auditor PRIVATE src)
target_link_libraries(polynest_auditor PRIVATE nlohmann_json::nlohmann_json)
