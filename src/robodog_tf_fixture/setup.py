from glob import glob
from setuptools import find_packages, setup

package_name = "robodog_tf_fixture"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="RobDog Nav2 maintainers",
    maintainer_email="maintainers@example.invalid",
    description="Synthetic TF fixture; never use as live robot localization or odometry.",
    license="UNSPECIFIED",
    entry_points={
        "console_scripts": [
            "mock_map_odom_tf = robodog_tf_fixture.mock_tf:main_map_odom",
            "mock_odom_base_tf = robodog_tf_fixture.mock_tf:main_odom_base",
        ],
    },
)
