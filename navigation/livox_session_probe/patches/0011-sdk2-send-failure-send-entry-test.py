#!/usr/bin/env python3
"""Add deterministic SDK2 send-failure coverage for all nine command send entries."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".cmd_send_failure_test.bak"

FILES = [
    "sdk_core/command_handler/command_handler.h",
    "sdk_core/command_handler/hap_command_handler.cpp",
    "sdk_core/command_handler/mid360_command_handler.cpp",
    "sdk_core/command_handler/mid360s_command_handler.cpp",
    "sdk_core/tests/command_handler_ack_dispatch_test.cpp",
]

SUCCESS_PROTOCOL = r'''
class SuccessfulPackProtocol final : public livox::lidar::Protocol {
 public:
  bool ParsePacket(uint8_t*, uint32_t,
                   livox::lidar::CommPacket*) override {
    return false;
  }
  int32_t Pack(uint8_t*, uint32_t, uint32_t* packet_size,
               const livox::lidar::CommPacket&) override {
    ++pack_calls;
    *packet_size = 0;
    return 0;
  }
  uint32_t GetPreambleLen() override { return 0; }
  uint32_t GetPacketWrapperLen() override { return 0; }
  uint32_t GetPacketLen(uint8_t*) override { return 0; }
  bool CheckPreamble(uint8_t*, uint32_t) override { return false; }

  uint32_t pack_calls{0};
};

'''

SEND_FAILURE_TESTS = r'''
template <typename Handler, typename Send>
int test_send_failure_entry(uint32_t sequence, int error_code,
                            bool expect_logger, Send send) {
  using namespace livox::lidar;
  auto* protocol = new SuccessfulPackProtocol();
  std::unique_ptr<CommPort> comm_port(new CommPort(protocol));
  auto handler = PackFailureTestAccess::Create<Handler>(
      nullptr, std::move(comm_port));

  std::atomic<uint32_t> send_calls{0};
  std::atomic<bool> logger_path{false};
  PackFailureTestAccess::SetSendOverride(
      *handler, [&](bool is_logger) {
        logger_path.store(is_logger, std::memory_order_relaxed);
        send_calls.fetch_add(1, std::memory_order_release);
        return -1;
      });

  Capture capture;
  Command command{};
  command.handle = 0x7200007f;
  command.packet.seq_num = sequence;
  command.packet.cmd_type = kCommandTypeCmd;
  command.packet.cmd_id = kCommandIDLidarGetInternalInfo;
  command.lidar_ip = "127.0.0.1";
  command.cb = MakeCommandCallbackWithSize(capture_callback, &capture);

  const livox_status status = send(*handler, command);
  if (status != kLivoxLidarStatusSendFailed) return error_code;
  if (protocol->pack_calls != 1) return error_code + 1;
  if (send_calls.load(std::memory_order_acquire) != 1 ||
      logger_path.load(std::memory_order_relaxed) != expect_logger) {
    return error_code + 2;
  }
  if (capture.calls.load() != 1 ||
      capture.status != kLivoxLidarStatusSendFailed ||
      capture.handle != command.handle) return error_code + 3;
  if (GeneralCommandHandler::GetInstance().CompleteCommand(
          sequence, kLivoxLidarStatusSuccess)) return error_code + 4;
  if (capture.calls.load() != 1) return error_code + 5;
  return 0;
}

int test_all_device_send_failure_entries() {
  using namespace livox::lidar;
  int result = test_send_failure_entry<HapCommandHandler>(
      0x7201, 220, false, [](HapCommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_send_failure_entry<HapCommandHandler>(
      0x7202, 226, false, [](HapCommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  result = test_send_failure_entry<HapCommandHandler>(
      0x7203, 232, true, [](HapCommandHandler& h, const Command& c) {
        return h.SendLoggerCommand(c);
      });
  if (result != 0) return result;

  result = test_send_failure_entry<Mid360CommandHandler>(
      0x7204, 238, false, [](Mid360CommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_send_failure_entry<Mid360CommandHandler>(
      0x7205, 244, false, [](Mid360CommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  result = test_send_failure_entry<Mid360CommandHandler>(
      0x7206, 250, true, [](Mid360CommandHandler& h, const Command& c) {
        return h.SendLoggerCommand(c);
      });
  if (result != 0) return result;

  result = test_send_failure_entry<Mid360sCommandHandler>(
      0x7207, 256, false, [](Mid360sCommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_send_failure_entry<Mid360sCommandHandler>(
      0x7208, 262, false, [](Mid360sCommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  return test_send_failure_entry<Mid360sCommandHandler>(
      0x7209, 268, true, [](Mid360sCommandHandler& h, const Command& c) {
        return h.SendLoggerCommand(c);
      });
}

'''

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def replace_once(source: str, old: str, new: str, label: str) -> str:
    require(source.count(old) == 1, label + " anchor is not unique")
    return source.replace(old, new, 1)


def atomic_replace(path: Path, content: str) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", newline="") as stream:
            stream.write(content)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def update_file(rel: str, source: str) -> str:
    if rel.endswith("command_handler.h"):
        source = replace_once(
            source, "#include <mutex>\n",
            "#include <mutex>\n#include <functional>\n#include <utility>\n",
            rel + " functional include")
        source = replace_once(
            source, "class CommandHandler {\n",
            "struct PackFailureTestAccess;\n\nclass CommandHandler {\n"
            "  friend struct PackFailureTestAccess;\n",
            rel + " test access friendship")
        old = " protected:\n  DeviceManager* device_manager_;\n"
        new = r''' protected:
  using SendResultOverrideForTesting = std::function<int(bool)>;

  void SetSendResultOverrideForTesting(
      SendResultOverrideForTesting send_override) {
    send_result_override_for_testing_ = std::move(send_override);
  }

  int SendCommandToDevice(
      const uint8_t dev_type, const uint32_t handle,
      const std::vector<uint8_t>& buf, const int16_t size,
      const struct sockaddr* addr, socklen_t addrlen) {
    if (send_result_override_for_testing_) {
      return send_result_override_for_testing_(false);
    }
    return device_manager_->SendCommand(
        dev_type, handle, buf, size, addr, addrlen);
  }

  int SendLoggerCommandToDevice(
      const uint8_t dev_type, const uint32_t handle,
      const std::vector<uint8_t>& buf, const int16_t size,
      const struct sockaddr* addr, socklen_t addrlen) {
    if (send_result_override_for_testing_) {
      return send_result_override_for_testing_(true);
    }
    return device_manager_->SendLoggerCommand(
        dev_type, handle, buf, size, addr, addrlen);
  }

  DeviceManager* device_manager_;
  SendResultOverrideForTesting send_result_override_for_testing_;
'''
        source = replace_once(source, old, new, rel + " send adapter")
    elif rel.endswith("_command_handler.cpp"):
        normal_count = source.count("device_manager_->SendCommand(")
        logger_count = source.count("device_manager_->SendLoggerCommand(")
        require(normal_count == 2,
                rel + " expected exactly two ordinary send calls, found " + str(normal_count))
        require(logger_count == 1,
                rel + " expected exactly one logger send call, found " + str(logger_count))
        source = source.replace("device_manager_->SendCommand(", "SendCommandToDevice(")
        source = source.replace("device_manager_->SendLoggerCommand(",
                                "SendLoggerCommandToDevice(")
    elif rel.endswith("command_handler_ack_dispatch_test.cpp"):
        if "#include <functional>\n" not in source:
            source = replace_once(source, "#include <thread>\n",
                                  "#include <thread>\n#include <functional>\n",
                                  rel + " functional include")
        source = replace_once(
            source,
            "  static livox_status Send(Mid360sCommandHandler& handler,\n"
            "                           const Command& command, uint16_t port) {\n"
            "    return handler.SendCommand(command, port);\n"
            "  }\n",
            "  static livox_status Send(Mid360sCommandHandler& handler,\n"
            "                           const Command& command, uint16_t port) {\n"
            "    return handler.SendCommand(command, port);\n"
            "  }\n"
            "  template <typename Handler>\n"
            "  static void SetSendOverride(Handler& handler,\n"
            "                              std::function<int(bool)> send_override) {\n"
            "    handler.SetSendResultOverrideForTesting(std::move(send_override));\n"
            "  }\n",
            rel + " test access setter")
        source = replace_once(source, "struct Capture {\n",
                              SUCCESS_PROTOCOL + "struct Capture {\n",
                              rel + " successful pack protocol")
        source = replace_once(
            source, "template <typename Handler>\nint test_device_handler(",
            SEND_FAILURE_TESTS + "template <typename Handler>\nint test_device_handler(",
            rel + " send failure tests")
        anchor = (
            "  result = test_all_device_pack_failure_entries();\n"
            "  if (result != 0) {\n"
            "    return result;\n"
            "  }\n")
        source = replace_once(
            source, anchor,
            anchor +
            "  result = test_all_device_send_failure_entries();\n"
            "  if (result != 0) {\n"
            "    return result;\n"
            "  }\n",
            rel + " main test registration")
    return source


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

    originals: dict[str, str] = {}
    updated: dict[str, str] = {}
    backups: dict[str, Path] = {}
    for rel in FILES:
        path = root / rel
        require(path.is_file(), "required file is missing: " + rel)
        backup = path.with_name(path.name + BACKUP_SUFFIX)
        require(not backup.exists(), "refusing to overwrite backup: " + str(backup))
        original = path.read_bytes().decode("utf-8")
        originals[rel] = original
        updated[rel] = update_file(rel, original)
        backups[rel] = backup

    test = updated["sdk_core/tests/command_handler_ack_dispatch_test.cpp"]
    require(test.count("test_all_device_send_failure_entries") == 2,
            "send-failure test must have exactly one definition and one call")
    require(test.count("int test_send_failure_entry(") == 1,
            "send-failure helper insertion failed")
    require(test.count("SuccessfulPackProtocol") == 2,
            "successful Pack protocol insertion failed")
    for rel in FILES:
        require(updated[rel] != originals[rel], "no change generated for " + rel)

    created_backups: list[Path] = []
    replaced: list[Path] = []
    try:
        for rel in FILES:
            shutil.copy2(root / rel, backups[rel])
            created_backups.append(backups[rel])
        for rel in FILES:
            path = root / rel
            atomic_replace(path, updated[rel])
            replaced.append(path)
    except Exception:
        for path in replaced:
            rel = path.relative_to(root).as_posix()
            shutil.copy2(backups[rel], path)
        raise

    print("SEND_FAILURE_TEST_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("FILES_UPDATED=" + str(len(FILES)))
    for rel in FILES:
        print("UPDATED=" + rel)
        print("BACKUP=" + str(backups[rel].relative_to(root)))
    print("TEST_COVERAGE=3 handlers x (private port SendCommand, public SendCommand, SendLoggerCommand) = 9 entries")
    print("ASSERTIONS=Pack success once; injected send called once with correct channel; SendFailed returned; callback once; pending entry removed")
    print("PRODUCTION_SEND_PATH=unchanged when no test override is installed")
    print("NOTE=No build or test was run.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
