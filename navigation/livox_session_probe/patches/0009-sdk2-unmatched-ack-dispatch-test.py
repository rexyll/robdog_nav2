#!/usr/bin/env python3
"""Drop unmatched SDK2 dev_type ACKs before device-handler dispatch."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
GENERAL_REL = Path("sdk_core/command_handler/general_command_handler.cpp")
TEST_REL = Path("sdk_core/tests/command_handler_ack_dispatch_test.cpp")
GENERAL_BACKUP_SUFFIX = ".cmd_unmatched_ack.bak"
TEST_BACKUP_SUFFIX = ".cmd_unmatched_ack_test.bak"

OLD_ACK_BLOCK = """  if (packet.cmd_type == kCommandTypeAck) {
    const uint32_t seq = packet.seq_num;
    {
      std::lock_guard<std::mutex> lock(commands_mutex_);
      auto it = commands_.find(seq);
      if (it == commands_.end()) {
        LOG_ERROR("Handle cmd ack failed, can not find command, seq:{}", seq);
        return;
      }
      command = it->second.first;
      command.packet = packet;
      commands_.erase(it);
    }
  } else if (packet.cmd_type == kCommandTypeCmd) {"""

NEW_ACK_BLOCK = OLD_ACK_BLOCK  # Existing source already has the required fail-closed return.

TEST_CODE = r'''
int test_dev_type_unmatched_ack_isolated(const uint8_t* payload,
                                         uint32_t payload_size) {
  GeneralCommandHandler& general = GeneralCommandHandler::GetInstance();
  if (!general.Init("127.0.0.1", true, nullptr)) {
    return 150;
  }
  general.CreateCommandHandler(kLivoxLidarTypeMid360);

  const uint32_t handle = 0x0500007f;
  const uint16_t pending_sequence = 0x6D51;
  const uint16_t unmatched_sequence = 0x6D52;
  Capture capture;
  Command request;
  request.handle = handle;
  request.packet.seq_num = pending_sequence;
  request.packet.cmd_type = kCommandTypeCmd;
  request.cb = MakeCommandCallbackWithSize(capture_callback, &capture);
  if (!general.RegisterCommand(request)) {
    return 151;
  }

  CommPort comm_port;
  auto dispatch_ack = [&](uint16_t sequence) -> bool {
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
    if (comm_port.Pack(packet_bytes.data(), packet_bytes.size(),
                       &packet_size, response) != 0) {
      return false;
    }
    general.Handler(kLivoxLidarTypeMid360, handle, kMid360LidarCmdPort,
                    packet_bytes.data(), packet_size);
    return true;
  };

  if (!dispatch_ack(unmatched_sequence)) {
    return 152;
  }
  // An ACK with no pending sequence must not consume the live request.
  if (capture.calls.load() != 0) {
    return 153;
  }
  if (!dispatch_ack(pending_sequence)) {
    return 154;
  }
  if (capture.calls.load() != 1 ||
      capture.status != kLivoxLidarStatusSuccess ||
      capture.handle != handle || capture.size != payload_size ||
      capture.data == nullptr ||
      std::memcmp(capture.data, payload, payload_size) != 0) {
    return 155;
  }
  // A second ACK for the now-completed sequence must remain a no-op.
  if (!dispatch_ack(pending_sequence) || capture.calls.load() != 1) {
    return 156;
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

    general_path = root / GENERAL_REL
    test_path = root / TEST_REL
    require(general_path.is_file() and test_path.is_file(),
            "required GeneralCommandHandler or ACK test source is missing")
    general_backup = general_path.with_name(
        general_path.name + GENERAL_BACKUP_SUFFIX)
    test_backup = test_path.with_name(test_path.name + TEST_BACKUP_SUFFIX)
    require(not general_backup.exists(),
            "refusing to overwrite " + str(general_backup))
    require(not test_backup.exists(),
            "refusing to overwrite " + str(test_backup))

    general_source = general_path.read_bytes().decode("utf-8")
    test_source = test_path.read_bytes().decode("utf-8")
    require("int test_dev_type_ack_dispatch(" in test_source,
            "0007 dev_type ACK dispatch test is missing")
    require("int test_dev_type_unmatched_ack_isolated(" not in test_source,
            "unmatched ACK regression test already appears to be applied")
    require("using namespace livox::lidar;\n\nstruct ReentrantCapture {" in test_source,
            "0008 namespace-scope fix is missing")
    require(general_source.count(OLD_ACK_BLOCK) == 1,
            "expected dev_type ACK extraction block is not unique")
    require("if (it == commands_.end()) {\n        LOG_ERROR(\"Handle cmd ack failed, can not find command, seq:{}\", seq);\n        return;\n      }" in general_source,
            "dev_type ACK path does not contain the expected unmatched-sequence return")
    namespace_anchor = "}  // namespace\n\nint main()"
    require(test_source.count(namespace_anchor) == 1,
            "ACK test namespace insertion anchor is not unique")
    main_anchor = """  result = test_dev_type_ack_dispatch(payload, sizeof(payload));
  if (result != 0) {
    return result;
  }
"""
    require(test_source.count(main_anchor) == 1,
            "ACK test main-call anchor is not unique")

    test_updated = test_source.replace(
        namespace_anchor, TEST_CODE + namespace_anchor, 1)
    test_updated = test_updated.replace(
        main_anchor,
        main_anchor + """  result = test_dev_type_unmatched_ack_isolated(
      payload, sizeof(payload));
  if (result != 0) {
    return result;
  }
""", 1)

    # The production branch is already fail-closed in the audited 0004 source.
    # Keep it byte-identical and validate the exact return-before-dispatch shape.
    require(NEW_ACK_BLOCK == OLD_ACK_BLOCK,
            "internal ACK block expectation mismatch")
    require(test_updated.count("int test_dev_type_unmatched_ack_isolated(") == 1,
            "unmatched ACK test insertion failed")

    shutil.copy2(general_path, general_backup)
    shutil.copy2(test_path, test_backup)
    try:
        atomic_replace(test_path, test_updated)
    except Exception:
        shutil.copy2(test_backup, test_path)
        shutil.copy2(general_backup, general_path)
        raise

    print("UNMATCHED_ACK_TEST_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUPS=" + general_backup.name + "," + test_backup.name)
    print("PRODUCTION_CHECK=unmatched dev_type ACK returns before cmd_handler->Handle")
    print("ADDED_TEST=unmatched ACK preserves pending request; matching ACK completes once")
    print("NOTE=Production source was verified and left byte-identical; no build or test was run.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
