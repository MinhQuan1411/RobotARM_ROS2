cmake_minimum_required(VERSION 3.8)
project(robot_arm_description_v4)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY config launch meshes rviz urdf
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
