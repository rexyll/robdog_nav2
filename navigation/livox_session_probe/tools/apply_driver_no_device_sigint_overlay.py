#!/usr/bin/env python3
"""Register a hardware-free ROS 2 Driver process SIGINT/shutdown integration test."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
MARKER = "ROBODOG_NO_DEVICE_SIGINT_CTEST"


def read_text(path: pathlib.Path) -> tuple[str, str]:
    raw = path.read_bytes()
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings: {path}")
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), "\r\n" if crlf else "\n"


def write_text(path: pathlib.Path, content: str, newline: str) -> None:
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    root = args.driver_root.resolve()
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"Refusing Driver HEAD {head}; required {PIN}")

    cmake = root / "CMakeLists.txt"
    test_source = pathlib.Path(__file__).resolve().parents[1] / (
        "tests/test_driver_no_device_sigint.py"
    )
    test_destination = root / "test/test_driver_no_device_sigint.py"
    if not test_source.is_file():
        raise RuntimeError(f"no-device SIGINT harness is missing: {test_source}")
    source, newline = read_text(cmake)
    registration = (
        '  rclcpp_components_register_node(${PROJECT_NAME}\n'
        '    PLUGIN "livox_ros::DriverNode"\n'
        '    EXECUTABLE ${PROJECT_NAME}_node\n'
        '  )'
    )
    if MARKER not in source:
        if source.count(registration) != 1:
            raise RuntimeError("cannot uniquely locate ROS 2 component executable registration")
        addition = registration + (
            "\n\n"
            "  # Exercise the actual component executable without initializing the Livox SDK.\n"
            "  if(BUILD_TESTING)\n"
            "    find_package(Python3 REQUIRED COMPONENTS Interpreter)\n"
            "    add_test(NAME livox_driver_no_device_sigint_shutdown\n"
            "      COMMAND ${Python3_EXECUTABLE}\n"
            "        ${CMAKE_CURRENT_SOURCE_DIR}/test/test_driver_no_device_sigint.py\n"
            "        $<TARGET_FILE:${PROJECT_NAME}_node>)\n"
            "    set_tests_properties(livox_driver_no_device_sigint_shutdown\n"
            "      PROPERTIES TIMEOUT 35)\n"
            "  endif()"
        )
        source = source.replace(registration, addition, 1)
        write_text(cmake, source, newline)
    elif source.count(MARKER) != 1:
        raise RuntimeError("no-device SIGINT CTest marker is not unique")

    source, _ = read_text(cmake)
    required = [
        "find_package(Python3 REQUIRED COMPONENTS Interpreter)",
        "livox_driver_no_device_sigint_shutdown",
        "test/test_driver_no_device_sigint.py",
        "$<TARGET_FILE:${PROJECT_NAME}_node>",
        "PROPERTIES TIMEOUT 35",
    ]
    missing = [item for item in required if item not in source]
    if missing:
        raise RuntimeError(f"CMake test registration is incomplete: {missing}")
    # Keep the marker in a CMake comment so repeat application can verify the edit.
    source, newline = read_text(cmake)
    marker_line = "# " + MARKER
    if marker_line not in source:
        source = source.replace(
            "  # Exercise the actual component executable without initializing the Livox SDK.",
            "  # " + MARKER + ": actual executable, lidar_type=0, no SDK Init.\n"
            "  # Exercise the actual component executable without initializing the Livox SDK.",
            1,
        )
        write_text(cmake, source, newline)

    test_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_source, test_destination)
    subprocess.run(
        ["python3", "-m", "py_compile", str(test_destination)], check=True
    )
    subprocess.run(
        ["git", "-C", str(root), "-c",
         "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
         "diff", "--check"],
        check=True,
    )
    print("Registered the actual ROS 2 Driver executable no-device SIGINT shutdown CTest.")
    print("The harness supplies lidar_type=0 and does not initialize or discover Livox devices.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
