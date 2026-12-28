#!/usr/bin/env python3
"""Unify Livox SDK2 spdlog headers/runtime ABI and isolate its logger lifecycle."""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

PIN = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
MARKER = "ROBODOG_SPDLOG_ABI_OVERLAY"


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


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    return source.replace(old, new, 1)


def preflight(sdk: pathlib.Path) -> bool:
    head = subprocess.check_output(
        ["git", "-C", str(sdk), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"SDK HEAD {head}; required {PIN}")

    api, _ = read_text(sdk / "include/livox_lidar_api.h")
    io_header, _ = read_text(sdk / "sdk_core/base/io_thread.h")
    discovery, _ = read_text(sdk / "sdk_core/command_handler/general_command_handler.h")
    vendor, _ = read_text(sdk / "3rdparty/spdlog/spdlog/version.h")
    if "QueryLivoxLidarInternalInfoWithSize" not in api:
        raise RuntimeError("SDK patch 0001 is required")
    if "StopAndJoin" not in io_header:
        raise RuntimeError("SDK patch 0002 is required")
    if "SetLivoxLidarDeviceDiscoveredCallback" not in discovery:
        raise RuntimeError("SDK patch 0003 is required")
    for version_line in (
        "#define SPDLOG_VER_MAJOR 1",
        "#define SPDLOG_VER_MINOR 3",
        "#define SPDLOG_VER_PATCH 1",
    ):
        if version_line not in vendor:
            raise RuntimeError("expected bundled spdlog 1.3.1 source was not found")

    cmake, _ = read_text(sdk / "sdk_core/CMakeLists.txt")
    logging, _ = read_text(sdk / "sdk_core/base/logging.cpp")
    cmake_done, logging_done = MARKER in cmake, MARKER in logging
    if cmake_done and logging_done:
        return True
    if cmake_done or logging_done:
        raise RuntimeError("partial overlay detected; use a fresh SDK checkout")
    if "../3rdparty/spdlog" not in cmake:
        raise RuntimeError("bundled spdlog include anchor not found")
    for anchor in (
        'if (spdlog::get("console") != nullptr) {',
        "spdlog::register_logger(logger);",
        "spdlog::drop_all();",
    ):
        if logging.count(anchor) != 1:
            raise RuntimeError(f"unexpected logging.cpp anchor: {anchor!r}")
    if "LIVOX_SDK_BUILD_TESTS" not in cmake or \
       "livox_sdk_command_handler_ack_test" not in cmake:
        raise RuntimeError("SDK patches 0001/0002 test CMake anchors are missing")
    return False


def apply(sdk: pathlib.Path) -> None:
    cmake_path = sdk / "sdk_core/CMakeLists.txt"
    cmake, newline = read_text(cmake_path)
    cmake = replace_once(
        cmake,
        "cmake_minimum_required(VERSION 3.0)\n",
        "cmake_minimum_required(VERSION 3.0)\n\n"
        "if(UNIX)\n"
        f"  # {MARKER}: SDK headers and runtime library must share one ABI.\n"
        "  find_package(spdlog CONFIG REQUIRED)\n"
        "endif()\n",
        "system spdlog package discovery",
    )
    cmake = cmake.replace("        ../3rdparty/spdlog \n", "")
    cmake = cmake.replace(" ../3rdparty/spdlog", "")
    if "../3rdparty/spdlog" in cmake:
        raise RuntimeError("vendored spdlog include path remains")

    cmake = replace_once(
        cmake,
        "target_sources(\${SDK_LIBRARY_SHARED}\n"
        "        PRIVATE\n"
        "        \${LIVOX_SOURCES}\n"
        "        )\n",
        "target_sources(\${SDK_LIBRARY_SHARED}\n"
        "        PRIVATE\n"
        "        \${LIVOX_SOURCES}\n"
        "        )\n\n"
        "if(UNIX)\n"
        "  target_link_libraries(\${SDK_LIBRARY_STATIC} PUBLIC spdlog::spdlog)\n"
        "  target_link_libraries(\${SDK_LIBRARY_SHARED} PRIVATE spdlog::spdlog)\n"
        "endif()\n",
        "SDK library system spdlog linkage",
    )

    ack = (
        "  add_test(NAME livox_sdk_command_handler_ack_test\n"
        "          COMMAND livox_sdk_command_handler_ack_test)"
    )
    cmake = replace_once(
        cmake, ack,
        ack + "\n\n"
        "  if(UNIX)\n"
        "    add_executable(livox_sdk_logger_abi_test\n"
        "            tests/sdk_logger_abi_test.cpp\n"
        "            base/logging.cpp)\n"
        "    target_include_directories(livox_sdk_logger_abi_test PRIVATE\n"
        "            . ../include)\n"
        "    target_link_libraries(livox_sdk_logger_abi_test PRIVATE spdlog::spdlog)\n"
        "    add_test(NAME livox_sdk_logger_abi_test\n"
        "            COMMAND livox_sdk_logger_abi_test)\n"
        "  endif()",
        "logger ABI regression CTest",
    )

    cmake = cmake.rstrip() + "\n\n" \
        "if(UNIX)\n" \
        "  # Make SDK-internal test translation units use the same system headers.\n" \
        "  foreach(_robodog_sdk_test_target\n" \
        "          livox_sdk_protocol_bounds_test\n" \
        "          livox_sdk_command_handler_ack_test\n" \
        "          livox_sdk_io_thread_shutdown_test\n" \
        "          livox_sdk_wakeup_init_failure_test\n" \
        "          livox_sdk_poll_wakeup_init_failure_test\n" \
        "          livox_sdk_select_wakeup_init_failure_test)\n" \
        "    if(TARGET \${_robodog_sdk_test_target})\n" \
        "      target_link_libraries(\${_robodog_sdk_test_target} PRIVATE spdlog::spdlog)\n" \
        "    endif()\n" \
        "  endforeach()\n" \
        "endif()\n"
    write_text(cmake_path, cmake, newline)

    logging_path = sdk / "sdk_core/base/logging.cpp"
    logging, newline = read_text(logging_path)
    logging = replace_once(
        logging,
        "std::shared_ptr<spdlog::logger> logger = NULL;\n",
        f"// {MARKER}: private logger compiled against the process spdlog ABI.\n"
        "std::shared_ptr<spdlog::logger> logger = NULL;\n",
        "logger ABI marker",
    )
    logging = replace_once(
        logging,
        "void InitLogger() {\n\n"
        '  if (spdlog::get("console") != nullptr) {\n'
        '    logger = spdlog::get("console");\n'
        "    return;\n"
        "  }\n",
        "void InitLogger() {\n"
        "  if (logger) {\n"
        "    return;\n"
        "  }\n",
        "private logger initialization",
    )
    logging = replace_once(
        logging,
        '  logger = std::make_shared<spdlog::logger>("console", begin(sinkList), end(sinkList));\n'
        "  spdlog::register_logger(logger);\n",
        '  logger = std::make_shared<spdlog::logger>(\n'
        '      "livox_sdk2_internal", begin(sinkList), end(sinkList));\n',
        "private logger construction",
    )
    logging = replace_once(
        logging,
        "void UninitLogger() {\n"
        "  spdlog::drop_all();\n"
        "}",
        "void UninitLogger() {\n"
        "  if (!logger) {\n"
        "    return;\n"
        "  }\n"
        "  logger->flush();\n"
        "  logger.reset();\n"
        "}",
        "private logger teardown",
    )
    write_text(logging_path, logging, newline)

    test_path = sdk / "sdk_core/tests/sdk_logger_abi_test.cpp"
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_source = r'''#include "base/logging.h"
#include "spdlog/sinks/null_sink.h"
#include <iostream>
#include <memory>

int main() {
  is_console_log_enable = false;
  is_save_log_file = false;
  const auto original_default = spdlog::default_logger();
  auto application_logger = std::make_shared<spdlog::logger>(
      "application_test", std::make_shared<spdlog::sinks::null_sink_mt>());
  spdlog::set_default_logger(application_logger);

  InitLogger();
  if (!logger || logger->name() != "livox_sdk2_internal") return 1;
  if (spdlog::get("livox_sdk2_internal")) return 2;
  if (spdlog::default_logger() != application_logger) return 3;

  UninitLogger();
  if (logger) return 4;
  if (spdlog::default_logger() != application_logger) return 5;

  InitLogger();
  if (!logger) return 6;
  UninitLogger();
  if (logger) return 7;

  spdlog::set_default_logger(original_default);
  std::cout << "SDK private logger lifecycle and registry isolation passed\n";
  return 0;
}
'''
    test_path.write_text(test_source, encoding="utf-8", newline="")

    print("Applied system-spdlog ABI and private-logger overlay.")
    print("The SDK no longer uses bundled spdlog 1.3.1 headers on Unix.")
    print("Both SDK library variants link to the system spdlog package.")
    print("UninitLogger now flushes/resets only the SDK-owned private logger.")
    print("LIVOX_SDK_BUILD_TESTS=ON adds sdk_logger_abi_test.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    sdk = args.sdk_root.resolve()
    if preflight(sdk):
        print("SDK spdlog ABI overlay already applied; no changes made.")
        return 0
    apply(sdk)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
