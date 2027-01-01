#!/usr/bin/env python3
"""Add deterministic SDK2 Pack-failure coverage for all device send entries."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".cmd_pack_failure_test.bak"

FILES = [
    "sdk_core/comm/comm_port.h",
    "sdk_core/comm/comm_port.cpp",
    "sdk_core/command_handler/hap_command_handler.h",
    "sdk_core/command_handler/hap_command_handler.cpp",
    "sdk_core/command_handler/mid360_command_handler.h",
    "sdk_core/command_handler/mid360_command_handler.cpp",
    "sdk_core/command_handler/mid360s_command_handler.h",
    "sdk_core/command_handler/mid360s_command_handler.cpp",
    "sdk_core/tests/command_handler_ack_dispatch_test.cpp",
]

TEST_ACCESS = r'''
namespace livox {
namespace lidar {

struct PackFailureTestAccess {
  template <typename Handler>
  static std::unique_ptr<Handler> Create(
      DeviceManager* device_manager, std::unique_ptr<CommPort> comm_port) {
    return std::unique_ptr<Handler>(
        new Handler(device_manager, std::move(comm_port)));
  }

  static livox_status Send(HapCommandHandler& handler,
                           const Command& command, uint16_t port) {
    return handler.SendCommand(command, port);
  }
  static livox_status Send(Mid360CommandHandler& handler,
                           const Command& command, uint16_t port) {
    return handler.SendCommand(command, port);
  }
  static livox_status Send(Mid360sCommandHandler& handler,
                           const Command& command, uint16_t port) {
    return handler.SendCommand(command, port);
  }
};

}  // namespace lidar
}  // namespace livox

'''

FAILING_PROTOCOL = r'''
class FailingPackProtocol final : public livox::lidar::Protocol {
 public:
  bool ParsePacket(uint8_t*, uint32_t,
                   livox::lidar::CommPacket*) override {
    return false;
  }
  int32_t Pack(uint8_t*, uint32_t, uint32_t*,
               const livox::lidar::CommPacket&) override {
    ++pack_calls;
    return -1;
  }
  uint32_t GetPreambleLen() override { return 0; }
  uint32_t GetPacketWrapperLen() override { return 0; }
  uint32_t GetPacketLen(uint8_t*) override { return 0; }
  bool CheckPreamble(uint8_t*, uint32_t) override { return false; }

  uint32_t pack_calls{0};
};

'''

PACK_FAILURE_TESTS = r'''
template <typename Handler, typename Send>
int test_pack_failure_entry(uint32_t sequence, int error_code, Send send) {
  using namespace livox::lidar;
  auto* protocol = new FailingPackProtocol();
  std::unique_ptr<CommPort> comm_port(new CommPort(protocol));
  auto handler = PackFailureTestAccess::Create<Handler>(
      nullptr, std::move(comm_port));

  Capture capture;
  Command command{};
  command.handle = 0x7100007f;
  command.packet.seq_num = sequence;
  command.packet.cmd_type = kCommandTypeCmd;
  command.packet.cmd_id = kCommandIDLidarGetInternalInfo;
  command.cb = MakeCommandCallbackWithSize(capture_callback, &capture);

  const livox_status status = send(*handler, command);
  if (status != kLivoxLidarStatusSendFailed) return error_code;
  if (protocol->pack_calls != 1) return error_code + 1;
  if (capture.calls.load() != 1 ||
      capture.status != kLivoxLidarStatusSendFailed ||
      capture.handle != command.handle) return error_code + 2;
  if (GeneralCommandHandler::GetInstance().CompleteCommand(
          sequence, kLivoxLidarStatusSendFailed)) return error_code + 3;
  if (capture.calls.load() != 1) return error_code + 4;
  return 0;
}

int test_all_device_pack_failure_entries() {
  using namespace livox::lidar;
  int result = test_pack_failure_entry<HapCommandHandler>(
      0x7101, 160, [](HapCommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<HapCommandHandler>(
      0x7102, 166, [](HapCommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<HapCommandHandler>(
      0x7103, 172, [](HapCommandHandler& h, const Command& c) {
        return h.SendLoggerCommand(c);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<Mid360CommandHandler>(
      0x7104, 178, [](Mid360CommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<Mid360CommandHandler>(
      0x7105, 184, [](Mid360CommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<Mid360CommandHandler>(
      0x7106, 190, [](Mid360CommandHandler& h, const Command& c) {
        return h.SendLoggerCommand(c);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<Mid360sCommandHandler>(
      0x7107, 196, [](Mid360sCommandHandler& h, const Command& c) {
        return PackFailureTestAccess::Send(h, c, 56000);
      });
  if (result != 0) return result;
  result = test_pack_failure_entry<Mid360sCommandHandler>(
      0x7108, 202, [](Mid360sCommandHandler& h, const Command& c) {
        return h.SendCommand(c);
      });
  if (result != 0) return result;
  return test_pack_failure_entry<Mid360sCommandHandler>(
      0x7109, 208, [](Mid360sCommandHandler& h, const Command& c) {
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


def update_file(root: Path, rel: str, source: str) -> str:
    if rel == "sdk_core/comm/comm_port.h":
        source = replace_once(
            source,
            "  CommPort();\n",
            "  CommPort();\n  // Takes ownership of protocol; intended for deterministic tests.\n"
            "  explicit CommPort(Protocol* protocol);\n",
            rel + " constructor")
    elif rel == "sdk_core/comm/comm_port.cpp":
        source = replace_once(
            source,
            "CommPort::CommPort() {\n  protocol_ = new SdkProtocol();\n}\n",
            "CommPort::CommPort() {\n  protocol_ = new SdkProtocol();\n}\n\n"
            "CommPort::CommPort(Protocol* protocol) : protocol_(protocol) {}\n",
            rel + " constructor")
    elif rel.endswith("_command_handler.h"):
        cls = {
            "sdk_core/command_handler/hap_command_handler.h": "HapCommandHandler",
            "sdk_core/command_handler/mid360_command_handler.h": "Mid360CommandHandler",
            "sdk_core/command_handler/mid360s_command_handler.h": "Mid360sCommandHandler",
        }[rel]
        source = replace_once(
            source,
            "namespace lidar {  \n\nclass " + cls,
            "namespace lidar {\n\nstruct PackFailureTestAccess;\n\nclass " + cls,
            rel + " namespace")
        source = replace_once(
            source,
            " private:\n  void SetCustomLidar",
            " private:\n  friend struct PackFailureTestAccess;\n"
            "  " + cls + "(DeviceManager* device_manager,\n"
            "                    std::unique_ptr<CommPort> comm_port);\n"
            "  void SetCustomLidar",
            rel + " private section")
    elif rel.endswith("_command_handler.cpp"):
        cls = {
            "sdk_core/command_handler/hap_command_handler.cpp": "HapCommandHandler",
            "sdk_core/command_handler/mid360_command_handler.cpp": "Mid360CommandHandler",
            "sdk_core/command_handler/mid360s_command_handler.cpp": "Mid360sCommandHandler",
        }[rel]
        # The local SDK tree may contain repeated handler-header includes
        # from prior instrumentation. Insert the standard header after the
        # first real include directive instead of requiring a unique anchor.
        require("#include <utility>" not in source,
                rel + " already includes <utility>; refusing duplicate injection")
        first_include = source.find("#include ")
        require(first_include >= 0, rel + " has no include directive")
        first_include_end = source.find("\n", first_include)
        require(first_include_end >= 0, rel + " first include line is unterminated")
        source = (source[:first_include_end + 1] +
                  "#include <utility>\n" +
                  source[first_include_end + 1:])
        # Match the production constructor structurally: local SDK trees may
        # have harmless whitespace changes and an empty multi-line body.
        ctor_pattern = (
            re.escape(cls + "::" + cls) +
            r"\\(DeviceManager\\*\\s+device_manager\\)\\s*"
            r":\\s*CommandHandler\\(device_manager\\)\\s*,\\s*"
            r"comm_port_\\(new\\s+CommPort\\)\\s*,\\s*"
            r"is_view_\\(false\\)\\s*\\{\\s*\\}"
        )
        injected = "\\n\\n" + cls + "::" + cls + "(\\n" \\
            "    DeviceManager* device_manager, std::unique_ptr<CommPort> comm_port)\\n" \\
            "    : CommandHandler(device_manager),\\n" \\
            "      comm_port_(std::move(comm_port)),\\n" \\
            "      is_view_(false) {}\\n"
        source, ctor_count = re.subn(
            ctor_pattern, lambda match: match.group(0) + injected,
            source, count=1)
        require(ctor_count == 1, rel + " production constructor anchor is not unique")
    elif rel.endswith("command_handler_ack_dispatch_test.cpp"):
        source = replace_once(
            source,
            "#include <thread>\n",
            "#include <thread>\n#include <memory>\n#include <utility>\n",
            rel + " includes")
        source = replace_once(
            source,
            "namespace {\n\nstruct Capture {",
            TEST_ACCESS + "namespace {\n\nstruct Capture {",
            rel + " test access")
        source = replace_once(
            source,
            "struct Capture {",
            FAILING_PROTOCOL + "\nstruct Capture {",
            rel + " failing protocol")
        callback_anchor = "  ++capture->calls;\n}\n\n"
        source = replace_once(
            source, callback_anchor,
            callback_anchor + PACK_FAILURE_TESTS + "\n",
            rel + " pack failure test functions")
        source = replace_once(
            source,
            "}  // namespace\n\nint main()",
            "  // end anonymous namespace\n}  // namespace\n\nint main()",
            rel + " namespace anchor")
        source = replace_once(
            source,
            "  result = test_pending_lifecycle();\n  if (result != 0) {\n    return result;\n  }\n",
            "  result = test_pending_lifecycle();\n  if (result != 0) {\n    return result;\n  }\n"
            "  result = test_all_device_pack_failure_entries();\n"
            "  if (result != 0) {\n    return result;\n  }\n",
            rel + " main call")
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
        updated[rel] = update_file(root, rel, original)
        backups[rel] = backup

    test = updated["sdk_core/tests/command_handler_ack_dispatch_test.cpp"]
    require(test.count("test_all_device_pack_failure_entries") == 2,
            "Pack-failure test insertion did not produce one definition and one call")
    require(test.count("int test_pack_failure_entry(") == 1,
            "Pack-failure test helper insertion failed")
    for rel in FILES:
        require(updated[rel] != originals[rel], "no change generated for " + rel)

    created_backups: list[Path] = []
    replaced: list[Path] = []
    try:
        for rel in FILES:
            path = root / rel
            shutil.copy2(path, backups[rel])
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

    print("PACK_FAILURE_TEST_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("FILES_UPDATED=" + str(len(FILES)))
    for rel in FILES:
        print("UPDATED=" + rel)
        print("BACKUP=" + str(backups[rel].relative_to(root)))
    print("TEST_COVERAGE=3 handlers x (private port SendCommand, public SendCommand, SendLoggerCommand) = 9 entries")
    print("ASSERTIONS=Pack called once; SendFailed returned; callback exactly once; pending entry removed")
    print("DEVICE_MANAGER=nullptr sentinel ensures Pack-failure path cannot reach DeviceManager send")
    print("PRODUCTION_SEND_CONTROL_FLOW=unchanged")
    print("NOTE=No build or test was run.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
