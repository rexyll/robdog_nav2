#!/usr/bin/env python3
"""Add bounded dev_type ACK-dispatch and callback-reentrancy regression coverage."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
TEST_REL = Path("sdk_core/tests/command_handler_ack_dispatch_test.cpp")
CMAKE_REL = Path("sdk_core/CMakeLists.txt")
TEST_BACKUP = ".cmd_reentrant_test.bak"
CMAKE_BACKUP = ".cmd_test_timeout.bak"

EXTRA_TESTS = r'''
struct ReentrantCapture {
  GeneralCommandHandler* general{nullptr};
  Capture nested_capture;
  std::atomic<uint32_t> calls{0};
  bool nested_registered{false};
  bool nested_completed{false};
};

void reentrant_callback(livox_status, uint32_t, const uint8_t*, uint32_t,
                        void* context) {
  auto* state = static_cast<ReentrantCapture*>(context);
  if (state->calls.fetch_add(1) != 0) {
    return;
  }

  Command nested;
  nested.packet.seq_num = 0x6B32;
  nested.packet.cmd_type = kCommandTypeCmd;
  nested.cb = MakeCommandCallbackWithSize(capture_callback,
                                           &state->nested_capture);
  state->nested_registered = state->general->RegisterCommand(nested);
  if (state->nested_registered) {
    state->nested_completed = state->general->CompleteCommand(
        nested.packet.seq_num, kLivoxLidarStatusSendFailed);
  }
}

int test_callback_reentrancy() {
  using namespace livox::lidar;
  GeneralCommandHandler& general = GeneralCommandHandler::GetInstance();
  if (!general.Init("127.0.0.1", true, nullptr)) {
    return 130;
  }

  ReentrantCapture state;
  state.general = &general;
  Command request;
  request.packet.seq_num = 0x6B31;
  request.packet.cmd_type = kCommandTypeCmd;
  request.cb = MakeCommandCallbackWithSize(reentrant_callback, &state);
  if (!general.RegisterCommand(request)) {
    return 131;
  }
  if (!general.CompleteCommand(request.packet.seq_num,
                               kLivoxLidarStatusSendFailed)) {
    return 132;
  }
  if (state.calls.load() != 1 || !state.nested_registered ||
      !state.nested_completed || state.nested_capture.calls.load() != 1 ||
      state.nested_capture.status != kLivoxLidarStatusSendFailed) {
    return 133;
  }
  return 0;
}

int test_dev_type_ack_dispatch(const uint8_t* payload,
                               uint32_t payload_size) {
  using namespace livox::lidar;
  GeneralCommandHandler& general = GeneralCommandHandler::GetInstance();
  if (!general.Init("127.0.0.1", true, nullptr)) {
    return 140;
  }
  // The host/view Init overload does not create device handlers.
  general.CreateCommandHandler(kLivoxLidarTypeMid360);

  const uint32_t handle = 0x0400007f;
  const uint16_t sequence = 0x6C41;
  Capture capture;
  Command request;
  request.handle = handle;
  request.packet.seq_num = sequence;
  request.packet.cmd_type = kCommandTypeCmd;
  request.cb = MakeCommandCallbackWithSize(capture_callback, &capture);
  if (!general.RegisterCommand(request)) {
    return 141;
  }

  CommPacket response{};
  response.protocol = kLidarSdk;
  response.version = 3;
  response.seq_num = sequence;
  response.cmd_id = kCommandIDLidarGetInternalInfo;
  response.cmd_type = kCommandTypeAck;
  response.sender_type = kLidarSend;
  response.data = const_cast<uint8_t*>(payload);
  response.data_len = static_cast<uint16_t>(payload_size);

  alignas(8) std::array<uint8_t, 128> packet_bytes{};
  uint32_t packet_size = 0;
  CommPort comm_port;
  if (comm_port.Pack(packet_bytes.data(), packet_bytes.size(),
                     &packet_size, response) != 0) {
    return 142;
  }

  general.Handler(kLivoxLidarTypeMid360, handle, kMid360LidarCmdPort,
                  packet_bytes.data(), packet_size);
  if (capture.calls.load() != 1 ||
      capture.status != kLivoxLidarStatusSuccess ||
      capture.handle != handle || capture.size != payload_size ||
      capture.data == nullptr ||
      std::memcmp(capture.data, payload, payload_size) != 0) {
    return 143;
  }
  return 0;
}

'''

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)

def atomic_replace(path: Path, content: str) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", newline="") as stream:
            stream.write(content)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sdk", nargs="?", default=str(
        Path.home() / "workspace/livox_sdk2_init_rollback_verify2_20261228/Livox-SDK2"))
    root = Path(parser.parse_args().sdk).expanduser().resolve()
    require(root.is_dir(), "SDK directory does not exist: " + str(root))
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(head == EXPECTED_HEAD,
            "unexpected SDK HEAD " + head + "; expected " + EXPECTED_HEAD)

    test_path = root / TEST_REL
    cmake_path = root / CMAKE_REL
    require(test_path.is_file() and cmake_path.is_file(),
            "required ACK test or sdk_core CMakeLists.txt is missing")
    test_backup = test_path.with_name(test_path.name + TEST_BACKUP)
    cmake_backup = cmake_path.with_name(cmake_path.name + CMAKE_BACKUP)
    require(not test_backup.exists(), "refusing to overwrite " + str(test_backup))
    require(not cmake_backup.exists(), "refusing to overwrite " + str(cmake_backup))

    test_source = test_path.read_bytes().decode("utf-8")
    cmake_source = cmake_path.read_bytes().decode("utf-8")
    require("int test_completion_races()" in test_source,
            "0006 completion-race test marker missing")
    require("int test_callback_reentrancy()" not in test_source,
            "0007 tests already appear to be applied")
    require("general.CreateCommandHandler(kLivoxLidarTypeMid360);" not in test_source,
            "dev_type test marker already exists")
    namespace_anchor = "}  // namespace\n\nint main()"
    require(test_source.count(namespace_anchor) == 1,
            "ACK test insertion anchor is not unique")
    main_anchor = """  result = test_completion_races();
  if (result != 0) {
    return result;
  }
"""
    require(test_source.count(main_anchor) == 1,
            "ACK test main-call anchor is not unique")
    test_updated = test_source.replace(namespace_anchor,
                                        EXTRA_TESTS + namespace_anchor, 1)
    test_updated = test_updated.replace(
        main_anchor,
        main_anchor + """  result = test_callback_reentrancy();
  if (result != 0) {
    return result;
  }
  result = test_dev_type_ack_dispatch(payload, sizeof(payload));
  if (result != 0) {
    return result;
  }
""", 1)

    cmake_anchor = """  add_test(NAME livox_sdk_command_handler_ack_test
          COMMAND livox_sdk_command_handler_ack_test)
"""
    require(cmake_source.count(cmake_anchor) == 1,
            "ACK CTest registration anchor is not unique")
    require("TIMEOUT 10" not in cmake_source,
            "ACK test timeout already appears to be configured")
    cmake_updated = cmake_source.replace(
        cmake_anchor,
        cmake_anchor + """  set_tests_properties(livox_sdk_command_handler_ack_test
          PROPERTIES TIMEOUT 10)
""", 1)

    # Back up both files before either replacement. Roll back both on write failure.
    shutil.copy2(test_path, test_backup)
    shutil.copy2(cmake_path, cmake_backup)
    try:
        atomic_replace(test_path, test_updated)
        atomic_replace(cmake_path, cmake_updated)
    except Exception:
        shutil.copy2(test_backup, test_path)
        shutil.copy2(cmake_backup, cmake_path)
        raise

    print("ACK_REENTRANCY_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUPS=command_handler_ack_dispatch_test.cpp" + TEST_BACKUP +
          ",CMakeLists.txt" + CMAKE_BACKUP)
    print("ADDED_TESTS=callback reentrancy; dev_type MID360 ACK dispatch")
    print("ACK_CTEST_TIMEOUT_SECONDS=10")
    print("NOTE=No build or test was run by this script.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
