from glob import glob

from setuptools import find_packages, setup

package_name = "robot_arm_modbus_bridge"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml", "README.md"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*")),
        ("share/" + package_name + "/streamlit", ["streamlit_app.py"]),
    ],
    install_requires=["setuptools", "PyYAML>=6"],
    tests_require=["pytest"],
    zip_safe=True,
    maintainer="Robot Arm Developer",
    maintainer_email="robot@example.com",
    description="ROS 2 Modbus RTU bridge for the existing robot arm SCADA.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "modbus_bridge = robot_arm_modbus_bridge.modbus_bridge:main",
        ],
    },
)
