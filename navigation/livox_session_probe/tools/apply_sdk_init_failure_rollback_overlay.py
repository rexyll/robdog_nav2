#!/usr/bin/env python3
"""Harden SDK rollback when an IOThread has been created but not started."""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

PIN = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
MARKER = "ROBODOG_SAFE_JOIN_PARTIAL_INIT"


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
    general_h, _ = read_text(sdk / "sdk_core/command_handler/general_command_handler.h")
    sdk_api, _ = read_text(sdk / "sdk_core/livox_lidar_sdk.cpp")
    cmake, _ = read_text(sdk / "sdk_core/CMakeLists.txt")
    join_source, _ = read_text(sdk / "sdk_core/base/thread_base.cpp")

    if "QueryLivoxLidarInternalInfoWithSize" not in api:
        raise RuntimeError("SDK patch 0001 is required")
    if "SetLivoxLidarDeviceDiscoveredCallback" not in api or \
       "SetLivoxLidarDeviceDiscoveredCallback" not in general_h:
        raise RuntimeError("SDK patch 0003 is required")
    if "StopAndJoin" not in sdk_api and "StopAndJoin" not in \
       read_text(sdk / "sdk_core/base/io_thread.h")[0]:
        raise RuntimeError("SDK patch 0002 is required")
    if "ROBODOG_SPDLOG_ABI_OVERLAY" not in cmake:
        raise RuntimeError("the spdlog ABI overlay must be applied first")
    if "CleanupSdkAfterInitFailure" not in sdk_api:
        raise RuntimeError("SDK patch 0002 failed-init cleanup is required")

    done = MARKER in join_source
    if done:
        required_tests = (
            "livox_sdk_init_failure_rollback_test",
            "livox_sdk_io_thread_unstarted_join_test",
            "add_test(NAME livox_sdk_select_wakeup_init_failure_test",
        )
        missing = [item for item in required_tests if item not in cmake]
        if missing:
            raise RuntimeError(
                "partial-init overlay marker exists but CTest registrations are missing: "
                + ", ".join(missing)
            )
        return True
    if "void ThreadBase::Join() {" not in join_source:
        raise RuntimeError("ThreadBase::Join implementation anchor not found")
    if "livox_sdk_init_failure_rollback_test" in cmake or \
       "livox_sdk_io_thread_unstarted_join_test" in cmake:
        raise RuntimeError("partial-init CTests already exist; use a fresh SDK checkout")
    required = (
        "    add_test(NAME livox_sdk_select_wakeup_init_failure_test\n"
        "            COMMAND livox_sdk_select_wakeup_init_failure_test)\n"
        "  endif()\n"
        "endif()"
    )
    if cmake.count(required) != 1:
        raise RuntimeError("unexpected SDK CTest CMake insertion anchor")
    return False


def apply(sdk: pathlib.Path) -> None:
    join_path = sdk / "sdk_core/base/thread_base.cpp"
    source, newline = read_text(join_path)
    old = (
        "void ThreadBase::Join() {\n"
        "  quit_ = true;\n"
        "  if (!thread_) {\n"
        "    return;\n"
        "  }\n"
        "  if (thread_->joinable()) {\n"
        "    thread_->join();\n"
        "  }\n"
        "  thread_.reset();\n"
        "}"
    )
    new = (
        f"// {MARKER}: preserve Patch 0002 null-safe cleanup for a missing worker.\n"
        "void ThreadBase::Join() {\n"
        "  quit_ = true;\n"
        "  if (!thread_) {\n"
        "    return;\n"
        "  }\n"
        "  if (thread_->joinable()) {\n"
        "    thread_->join();\n"
        "  }\n"
        "  thread_.reset();\n"
        "}"
    )
    source = replace_once(source, old, new, "null-safe ThreadBase::Join")
    write_text(join_path, source, newline)

    cmake_path = sdk / "sdk_core/CMakeLists.txt"
    cmake, newline = read_text(cmake_path)
    anchor = (
        "    add_test(NAME livox_sdk_select_wakeup_init_failure_test\n"
        "            COMMAND livox_sdk_select_wakeup_init_failure_test)\n"
        "  endif()\n"
        "endif()"
    )
    tests = (
        "    add_executable(livox_sdk_io_thread_unstarted_join_test\n"
        "            tests/io_thread_unstarted_join_test.cpp)\n"
        "    target_include_directories(livox_sdk_io_thread_unstarted_join_test PRIVATE\n"
        "            . ../include)\n"
        "    target_link_libraries(livox_sdk_io_thread_unstarted_join_test PRIVATE\n"
        "            ${SDK_LIBRARY_SHARED})\n"
        "    add_test(NAME livox_sdk_io_thread_unstarted_join_test\n"
        "            COMMAND livox_sdk_io_thread_unstarted_join_test)\n\n"
        "    add_executable(livox_sdk_init_failure_rollback_test\n"
        "            tests/sdk_init_failure_rollback_test.cpp)\n"
        "    target_include_directories(livox_sdk_init_failure_rollback_test PRIVATE\n"
        "            ../include)\n"
        "    target_link_libraries(livox_sdk_init_failure_rollback_test PRIVATE\n"
        "            ${SDK_LIBRARY_SHARED})\n"
        "    add_test(NAME livox_sdk_init_failure_rollback_test\n"
        "            COMMAND livox_sdk_init_failure_rollback_test)\n"
        "    set_tests_properties(livox_sdk_init_failure_rollback_test PROPERTIES\n"
        "            TIMEOUT 15 SKIP_RETURN_CODE 77)\n"
    )
    insertion = tests + "  endif()\\nendif()"
    # Keep the select wakeup test registration that forms the insertion anchor.
    cmake = replace_once(
        cmake, anchor,
        anchor.replace("  endif()\\nendif()", insertion),
        "partial-init CTest targets",
    )
    write_text(cmake_path, cmake, newline)

    io_test = sdk / "sdk_core/tests/io_thread_unstarted_join_test.cpp"
    io_test.write_text(
        r'''#include "base/io_thread.h"

#include <iostream>

int main() {
  // DeviceManager cleanup may see an allocated IOThread whose Init failed
  // before Start() created the underlying std::thread.
  livox::lidar::IOThread never_initialized;
  never_initialized.StopAndJoin();
  never_initialized.StopAndJoin();

  // Also cover a successful poll-loop Init which was never started.
  livox::lidar::IOThread initialized_but_not_started;
  if (!initialized_but_not_started.Init(true, false)) {
    initialized_but_not_started.StopAndJoin();
    std::cerr << "IOThread Init failed unexpectedly\n";
    return 1;
  }
  initialized_but_not_started.StopAndJoin();
  initialized_but_not_started.StopAndJoin();

  std::cout << "IOThread no-worker and initialized-unstarted cleanup passed\n";
  return 0;
}
''',
        encoding="utf-8",
        newline="",
    )

    init_test = sdk / "sdk_core/tests/sdk_init_failure_rollback_test.cpp"
    init_test.write_text(
        r'''#include "livox_lidar_api.h"

#include <arpa/inet.h>
#include <ifaddrs.h>
#include <netinet/in.h>

#include <array>
#include <iostream>
#include <string>

namespace {

bool is_local_address(const in_addr& candidate, ifaddrs* interfaces) {
  for (ifaddrs* item = interfaces; item != nullptr; item = item->ifa_next) {
    if (item->ifa_addr == nullptr || item->ifa_addr->sa_family != AF_INET) {
      continue;
    }
    const auto* address = reinterpret_cast<const sockaddr_in*>(item->ifa_addr);
    if (address->sin_addr.s_addr == candidate.s_addr) {
      return true;
    }
  }
  return false;
}

std::string choose_unassigned_test_address() {
  ifaddrs* interfaces = nullptr;
  if (getifaddrs(&interfaces) != 0) {
    return {};
  }

  const std::array<const char*, 4> candidates = {
      "203.0.113.254", "198.51.100.254",
      "192.0.2.254", "198.18.255.254"};
  std::string selected;
  for (const char* candidate_text : candidates) {
    in_addr candidate{};
    if (inet_pton(AF_INET, candidate_text, &candidate) != 1) {
      continue;
    }
    if (!is_local_address(candidate, interfaces)) {
      selected = candidate_text;
      break;
    }
  }
  freeifaddrs(interfaces);
  return selected;
}

}  // namespace

int main() {
  const std::string invalid_host = choose_unassigned_test_address();
  if (invalid_host.empty()) {
    std::cerr << "SKIP: unable to identify an unassigned IPv4 test address\n";
    return 77;
  }

  // The view-mode Init creates SDK I/O workers and its broadcast socket
  // before it attempts to bind this unassigned host address. This forces a
  // partial DeviceManager Init failure after resources have been created.
  for (int attempt = 0; attempt < 2; ++attempt) {
    if (LivoxLidarSdkInit(nullptr, invalid_host.c_str(), nullptr)) {
      LivoxLidarSdkUninit();
      std::cerr << "SDK unexpectedly initialized on an unassigned host IP\n";
      return 1;
    }
  }

  std::cout << "SDK partial Init rollback and repeated-failure cleanup passed\n";
  return 0;
}
''',
        encoding="utf-8",
        newline="",
    )

    subprocess.run(
        [
            "git", "-c",
            "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
            "-C", str(sdk), "diff", "--check",
        ],
        check=True,
    )
    print("Applied null-safe SDK worker Join for partial initialization rollback.")
    print("Added IOThread no-worker/unstarted cleanup regression test.")
    print("Added SDK Init failure rollback test using an unassigned IPv4 host address.")
    print("The Init-failure test repeats the failing Init twice in one process.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    sdk = args.sdk_root.resolve()
    if preflight(sdk):
        print("SDK partial-init rollback overlay already applied; no changes made.")
        return 0
    apply(sdk)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
