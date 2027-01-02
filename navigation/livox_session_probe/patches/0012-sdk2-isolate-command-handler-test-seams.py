#!/usr/bin/env python3
"""Isolate SDK2 command-handler regression seams in a dedicated test-only library."""
from __future__ import annotations
import os, subprocess, sys, tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".0012_test_seam_isolation.bak"
ROOT = Path(os.environ.get("LIVOX_SDK_ROOT", Path.cwd())).resolve()
if not (ROOT / "sdk_core" / "CMakeLists.txt").is_file():
    raise SystemExit("ERROR: run from the Livox-SDK2 root or set LIVOX_SDK_ROOT")
CHANGES: dict[str, tuple[Path, bytes, bytes]] = {}

def fail(message: str) -> None:
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)

def replace_once(text: str, old: str, new: str, marker: str, path: str) -> str:
    count = text.count(old)
    if count == 1:
        return text.replace(old, new, 1)
    if count == 0 and marker in text:
        return text
    fail(f"{path}: expected one source anchor or an applied marker; found {count}")

def transform(path: str, edits: list[tuple[str, str, str]]) -> None:
    p = ROOT / path
    if not p.is_file():
        fail(f"missing source file: {path}")
    original = p.read_bytes()
    try:
        text = original.decode("utf-8")
    except UnicodeDecodeError:
        fail(f"not UTF-8 text: {path}")
    updated = text
    for old, new, marker in edits:
        updated = replace_once(updated, old, new, marker, path)
    if updated != text:
        CHANGES[path] = (p, original, updated.encode("utf-8"))

transform("sdk_core/command_handler/command_handler.h", [
    ("#include <functional>\n#include <utility>\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n#include <functional>\n#include <utility>\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n#include <functional>"),
    ("struct PackFailureTestAccess;\n\nclass CommandHandler {\n  friend struct PackFailureTestAccess;\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\nstruct PackFailureTestAccess;\n#endif\n\nclass CommandHandler {\n#ifdef LIVOX_SDK_TEST_SEAMS\n  friend struct PackFailureTestAccess;\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\nstruct PackFailureTestAccess;"),
    ("  using SendResultOverrideForTesting = std::function<int(bool)>;\n\n  void SetSendResultOverrideForTesting(\n      SendResultOverrideForTesting send_override) {\n    send_result_override_for_testing_ = std::move(send_override);\n  }\n\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n  using SendResultOverrideForTesting = std::function<int(bool)>;\n\n  void SetSendResultOverrideForTesting(\n      SendResultOverrideForTesting send_override) {\n    send_result_override_for_testing_ = std::move(send_override);\n  }\n#endif\n\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n  using SendResultOverrideForTesting"),
    ("    if (send_result_override_for_testing_) {\n      return send_result_override_for_testing_(false);\n    }\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n    if (send_result_override_for_testing_) {\n      return send_result_override_for_testing_(false);\n    }\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n    if (send_result_override_for_testing_)"),
    ("    if (send_result_override_for_testing_) {\n      return send_result_override_for_testing_(true);\n    }\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n    if (send_result_override_for_testing_) {\n      return send_result_override_for_testing_(true);\n    }\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n    if (send_result_override_for_testing_)"),
    ("  DeviceManager* device_manager_;\n  SendResultOverrideForTesting send_result_override_for_testing_;\n",
     "  DeviceManager* device_manager_;\n#ifdef LIVOX_SDK_TEST_SEAMS\n  SendResultOverrideForTesting send_result_override_for_testing_;\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n  SendResultOverrideForTesting send_result_override_for_testing_;"),
])

transform("sdk_core/comm/comm_port.h", [
    ("  // Takes ownership of protocol; intended for deterministic tests.\n  explicit CommPort(Protocol* protocol);\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n  // Takes ownership of protocol; intended for deterministic tests.\n  explicit CommPort(Protocol* protocol);\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\n  // Takes ownership of protocol"),
])
transform("sdk_core/comm/comm_port.cpp", [
    ("CommPort::CommPort(Protocol* protocol) : protocol_(protocol) {}\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\nCommPort::CommPort(Protocol* protocol) : protocol_(protocol) {}\n#endif\n",
     "#ifdef LIVOX_SDK_TEST_SEAMS\nCommPort::CommPort(Protocol* protocol)"),
])

for stem, cls in (
    ("hap_command_handler", "HapCommandHandler"),
    ("mid360_command_handler", "Mid360CommandHandler"),
    ("mid360s_command_handler", "Mid360sCommandHandler"),
):
    h = f"sdk_core/command_handler/{stem}.h"
    cpp = f"sdk_core/command_handler/{stem}.cpp"
    transform(h, [
        ("struct PackFailureTestAccess;\n\n",
         "#ifdef LIVOX_SDK_TEST_SEAMS\nstruct PackFailureTestAccess;\n#endif\n\n",
         "#ifdef LIVOX_SDK_TEST_SEAMS\nstruct PackFailureTestAccess;"),
        (f"  friend struct PackFailureTestAccess;\n  {cls}(DeviceManager* device_manager,\n                    std::unique_ptr<CommPort> comm_port);\n",
         f"#ifdef LIVOX_SDK_TEST_SEAMS\n  friend struct PackFailureTestAccess;\n  {cls}(DeviceManager* device_manager,\n                    std::unique_ptr<CommPort> comm_port);\n#endif\n",
         f"#ifdef LIVOX_SDK_TEST_SEAMS\n  friend struct PackFailureTestAccess;\n  {cls}("),
    ])
    ctor = (f"{cls}::{cls}(\n"
            "    DeviceManager* device_manager, std::unique_ptr<CommPort> comm_port)\n"
            "    : CommandHandler(device_manager),\n"
            "      comm_port_(std::move(comm_port)),\n"
            "      is_view_(false) {}\n")
    transform(cpp, [
        (ctor, "#ifdef LIVOX_SDK_TEST_SEAMS\n" + ctor + "#endif\n",
         f"#ifdef LIVOX_SDK_TEST_SEAMS\n{cls}::{cls}("),
    ])

transform("sdk_core/tests/command_handler_ack_dispatch_test.cpp", [
    ('#include "device_manager.h"\n\n',
     '#include "device_manager.h"\n\n#ifndef LIVOX_SDK_TEST_SEAMS\n#error "command_handler_ack_dispatch_test requires LIVOX_SDK_TEST_SEAMS"\n#endif\n\n',
     '#ifndef LIVOX_SDK_TEST_SEAMS\n#error "command_handler_ack_dispatch_test requires LIVOX_SDK_TEST_SEAMS"'),
])

transform("sdk_core/CMakeLists.txt", [
    ('option(LIVOX_SDK_BUILD_TESTS "Build Livox SDK regression tests" OFF)\n\nif(LIVOX_SDK_BUILD_TESTS)\n',
     '''option(LIVOX_SDK_BUILD_TESTS "Build Livox SDK regression tests" OFF)

if(LIVOX_SDK_BUILD_TESTS)
  add_library(livox_lidar_sdk_test STATIC ${LIVOX_SOURCES})
  target_include_directories(livox_lidar_sdk_test
          PUBLIC ${LIVOX_PUBLIC_INCLUDE_DIR}
          PRIVATE ${LIVOX_PRIVATE_INCLUDE_DIR})
  target_compile_options(livox_lidar_sdk_test
          PRIVATE $<$<CXX_COMPILER_ID:GNU>:-Wall>
          PRIVATE $<$<CXX_COMPILER_ID:AppleClang>:-Wno-unknown-pragmas -Wall -Werror -Wno-c++11-long-long>
          PRIVATE $<$<CXX_COMPILER_ID:Clang>:-Wno-unknown-pragmas -Wall -Werror -Wno-c++11-long-long>)
  target_compile_definitions(livox_lidar_sdk_test PRIVATE LIVOX_SDK_TEST_SEAMS)
  if(UNIX)
    target_link_libraries(livox_lidar_sdk_test PUBLIC spdlog::spdlog)
  endif()
''',
     "add_library(livox_lidar_sdk_test STATIC ${LIVOX_SOURCES})"),
    ('  target_link_libraries(livox_sdk_command_handler_ack_test PRIVATE\n          ${SDK_LIBRARY_SHARED})\n',
     '  target_compile_definitions(livox_sdk_command_handler_ack_test\n          PRIVATE LIVOX_SDK_TEST_SEAMS)\n  target_link_libraries(livox_sdk_command_handler_ack_test PRIVATE\n          livox_lidar_sdk_test)\n',
     '          livox_lidar_sdk_test)'),
])

if not CHANGES:
    print("ALREADY_APPLIED: all isolation edits present")
    raise SystemExit(0)

head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
if head != EXPECTED_HEAD:
    fail(f"SDK HEAD mismatch: expected {EXPECTED_HEAD}, got {head}")

for path, (p, original, _updated) in CHANGES.items():
    backup = Path(str(p) + BACKUP_SUFFIX)
    if backup.exists():
        if backup.read_bytes() != original:
            fail(f"backup exists but differs from pre-edit source: {backup}")
    else:
        try:
            with backup.open("xb") as stream:
                stream.write(original)
        except FileExistsError:
            if backup.read_bytes() != original:
                fail(f"conflicting backup: {backup}")

for path, (p, _original, updated) in CHANGES.items():
    fd, temp_name = tempfile.mkstemp(prefix=p.name + ".0012.", dir=str(p.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, p.stat().st_mode)
        os.replace(temp_name, p)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    print(f"UPDATED: {path}")

print(f"UPDATED_FILES={len(CHANGES)}")
print("BACKUP_SUFFIX=" + BACKUP_SUFFIX)
print("TEST_LIBRARY=livox_lidar_sdk_test (static, test macro only)")
print("PRODUCTION_LIBRARIES=unchanged targets, no test macro")
print("Patch application is not a build/test pass.")
