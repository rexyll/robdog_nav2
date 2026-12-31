#!/usr/bin/env python3
"""Install the atomic associated-sample ROSIDL interfaces into a pinned Driver2 checkout."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
MARKER = "ROBODOG_ASSOCIATED_SAMPLE_INTERFACES_V2"


def read_text(path: pathlib.Path) -> tuple[str, str]:
    raw = path.read_bytes()
    crlf, lf = raw.count(b"\\r\\n"), raw.count(b"\\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\\r" in raw.replace(b"\\r\\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings: {path}")
    return raw.replace(b"\\r\\n", b"\\n").decode("utf-8"), "\\r\\n" if crlf else "\\n"


def write_text(path: pathlib.Path, content: str, newline: str) -> None:
    path.write_bytes(content.replace("\\n", newline).encode("utf-8"))


def require(path: pathlib.Path, needles: tuple[str, ...], label: str) -> str:
    source, _ = read_text(path)
    missing = [needle for needle in needles if needle not in source]
    if missing:
        raise RuntimeError(f"{label}: missing required anchors: {missing}")
    return source


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    parser.add_argument("--repo-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    driver = args.driver_root.resolve()
    repo = args.repo_root.resolve()

    head = subprocess.check_output(
        ["git", "-C", str(driver), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"Refusing Driver HEAD {head}; required {PIN}")

    cmake = driver / "CMakeLists.txt"
    ros_headers = driver / "src/include/ros2_headers.h"
    association_msg = driver / "msg/SampleAssociation.msg"
    require(association_msg, (
        "uint64 ingress_sequence",
        "uint8 METADATA_UNKNOWN=0",
        "uint8 METADATA_QUERY_PENDING=1",
        "uint8 METADATA_VALIDATED=2",
        "uint8 METADATA_FAULTED=3",
        "bool sample_admission_allowed",
    ), "v1 SampleAssociation interface")
    require(driver / "msg/CustomMsg.msg", (
        "std_msgs/Header header",
        "CustomPoint[] points",
    ), "upstream CustomMsg interface")

    source_dir = repo / "navigation/livox_session_probe/ros2_msgs"
    names = (
        "AssociatedCustomMsg.msg",
        "AssociatedPointCloud2.msg",
        "AssociatedImu.msg",
    )
    for name in names:
        source = source_dir / name
        if not source.is_file():
            raise RuntimeError(f"associated-sample interface source is missing: {source}")
        destination = driver / "msg" / name
        expected = source.read_text(encoding="utf-8")
        if destination.exists() and destination.read_text(encoding="utf-8") != expected:
            raise RuntimeError(f"refusing to overwrite a different interface: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    cmake_source, newline = read_text(cmake)
    if MARKER not in cmake_source:
        find_std = "  find_package(std_msgs REQUIRED)\\n"
        if cmake_source.count(find_std) != 1:
            raise RuntimeError("cannot uniquely locate std_msgs dependency declaration")
        cmake_source = cmake_source.replace(
            find_std, find_std + "  find_package(sensor_msgs REQUIRED)\\n", 1
        )
        old = (
            '    "msg/SampleAssociation.msg"\\n'
            "    DEPENDENCIES builtin_interfaces std_msgs"
        )
        new = (
            '    "msg/SampleAssociation.msg"\\n'
            '    "msg/AssociatedCustomMsg.msg"\\n'
            '    "msg/AssociatedPointCloud2.msg"\\n'
            '    "msg/AssociatedImu.msg"\\n'
            "    DEPENDENCIES builtin_interfaces std_msgs sensor_msgs"
        )
        if cmake_source.count(old) != 1:
            raise RuntimeError("cannot uniquely locate ROSIDL SampleAssociation registration")
        cmake_source = cmake_source.replace(old, new, 1)
        cmake_source = cmake_source.replace(
            "  rosidl_generate_interfaces(${LIVOX_INTERFACES}",
            "  # " + MARKER + "\\n  rosidl_generate_interfaces(${LIVOX_INTERFACES}",
            1,
        )
        write_text(cmake, cmake_source, newline)
    elif cmake_source.count(MARKER) != 1:
        raise RuntimeError("associated-sample interface marker is not unique")

    header_source, newline = read_text(ros_headers)
    include_anchor = '#include "livox_ros_driver2/msg/sample_association.hpp"'
    if include_anchor not in header_source:
        raise RuntimeError("SampleAssociation generated header include is missing")
    additions = (
        include_anchor + "\\n"
        '#include "livox_ros_driver2/msg/associated_custom_msg.hpp"\\n'
        '#include "livox_ros_driver2/msg/associated_point_cloud2.hpp"\\n'
        '#include "livox_ros_driver2/msg/associated_imu.hpp"'
    )
    if "associated_custom_msg.hpp" not in header_source:
        header_source = header_source.replace(include_anchor, additions, 1)
        write_text(ros_headers, header_source, newline)

    cmake_source = require(cmake, (
        MARKER,
        '"msg/AssociatedCustomMsg.msg"',
        '"msg/AssociatedPointCloud2.msg"',
        '"msg/AssociatedImu.msg"',
        "DEPENDENCIES builtin_interfaces std_msgs sensor_msgs",
        "find_package(sensor_msgs REQUIRED)",
    ), "ROSIDL associated-sample registration")
    header_source = require(ros_headers, (
        "associated_custom_msg.hpp",
        "associated_point_cloud2.hpp",
        "associated_imu.hpp",
    ), "generated wrapper header includes")
    for name in names:
        text = (driver / "msg" / name).read_text(encoding="utf-8")
        if "SampleAssociation association" not in text:
            raise RuntimeError(f"{name} does not embed SampleAssociation")
    if cmake_source.count(MARKER) != 1:
        raise RuntimeError("CMake marker is not unique after verification")

    subprocess.check_call([
        "git", "-C", str(driver),
        "-c", "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
        "diff", "--check",
    ])
    print("Installed three atomic associated-sample ROSIDL interfaces.")
    print("Existing CustomMsg, PointCloud2, IMU and v1 companion interfaces are unchanged.")
    print("No publisher behavior or Point-LIO subscription was changed in this interface-only stage.")
    print("sample_admission_allowed remains false; no device or Nav2 motion is involved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
