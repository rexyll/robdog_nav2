#!/usr/bin/env python3
"""Apply the Livox SDK2 v1.3.1 command-lifecycle fix to a verified source tree.

This is intentionally fail-closed: it checks the expected SDK revision and all
source anchors before writing anything. It creates byte-for-byte backups next
to each changed file and never runs git clean/reset or changes unrelated files.
"""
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

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)

def function_body(source: str, signature: str):
    start = source.find(signature)
    require(start >= 0, "missing function: " + signature)
    brace = source.find("{", start)
    require(brace >= 0, "missing function body: " + signature)
    depth = 0
    in_string = None
    escaped = False
    line_comment = False
    block_comment = False
    i = brace
    while i < len(source):
        ch = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if ch == "\n":
                line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 1
        elif in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
        elif ch == "/" and nxt == "/":
            line_comment = True
            i += 1
        elif ch == "/" and nxt == "*":
            block_comment = True
            i += 1
        elif ch in ("'", '"'):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return start, brace, i
        i += 1
    raise RuntimeError("unterminated function: " + signature)

def replace_function_body(source: str, signature: str, transform):
    start, brace, end = function_body(source, signature)
    body = source[brace + 1:end]
    new_body = transform(body)
    require(new_body != body, "no change made in function: " + signature)
    return source[:brace + 1] + new_body + source[end:]

def transform_send_method(body: str, label: str) -> str:
    ack = """  if (command.packet.cmd_type == kCommandTypeAck) {
    return kLivoxLidarStatusFailure;
  }"""
    if "RegisterCommand(command)" not in body:
        if "AddCommand(command)" in body:
            body = body.replace(
                "GeneralCommandHandler::GetInstance().AddCommand(command);",
                """if (!GeneralCommandHandler::GetInstance().RegisterCommand(command)) {
    return kLivoxLidarStatusSendFailed;
  }""",
                1)
        else:
            require(ack in body, "missing ACK guard in " + label)
            body = body.replace(
                ack,
                ack + """

  if (!GeneralCommandHandler::GetInstance().RegisterCommand(command)) {
    return kLivoxLidarStatusSendFailed;
  }""",
                1)
    else:
        require("AddCommand(command)" not in body, "mixed pending registration in " + label)

    failure = re.compile(
        r"\s*if\s*\(command\.cb\)\s*\{\s*"
        r"\(\*command\.cb\)\(kLivoxLidarStatusSendFailed,\s*command\.handle,\s*nullptr\);\s*"
        r"\}",
        re.MULTILINE)
    body, count = failure.subn(
        "\n    GeneralCommandHandler::GetInstance().CompleteCommand("
        "command.packet.seq_num, kLivoxLidarStatusSendFailed);",
        body)
    require(count == 1, "expected exactly one inline send-failure callback in " + label +
            ", found " + str(count))
    return body

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sdk", nargs="?", default=str(
        Path.home() / "workspace/livox_sdk2_init_rollback_verify2_20261228/Livox-SDK2"))
    args = parser.parse_args()
    root = Path(args.sdk).expanduser().resolve()
    require(root.is_dir(), "SDK directory does not exist: " + str(root))
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(head == EXPECTED_HEAD,
            "unexpected SDK HEAD " + head + "; expected " + EXPECTED_HEAD)

    rels = [
        "sdk_core/command_handler/general_command_handler.h",
        "sdk_core/command_handler/general_command_handler.cpp",
        "sdk_core/command_handler/hap_command_handler.cpp",
        "sdk_core/command_handler/mid360_command_handler.cpp",
        "sdk_core/command_handler/mid360s_command_handler.cpp",
        "sdk_core/tests/command_handler_ack_dispatch_test.cpp",
    ]
    original = {}
    for rel in rels:
        path = root / rel
        require(path.is_file(), "missing required source: " + rel)
        original[rel] = path.read_bytes().decode("utf-8")

    h = original[rels[0]]
    cpp = original[rels[1]]
    test = original[rels[5]]
    require("bool RegisterCommand(const Command& command);" not in h,
            "GeneralCommandHandler already appears patched")
    require("commands_accepting_" not in h, "lifecycle field already exists")

    # Header: expose the single pending-map owner to all device send paths.
    old = "  void CommandsHandle(TimePoint now);\n  void AddCommand(const Command& command);"
    new = ("  void CommandsHandle(TimePoint now);\n"
           "  bool RegisterCommand(const Command& command);\n"
           "  bool CompleteCommand(uint32_t seq, livox_status status);\n"
           "  void AddCommand(const Command& command);")
    require(old in h, "General header API insertion anchor not found")
    h = h.replace(old, new, 1)
    old = "  bool is_view_;\n"
    new = "  bool is_view_;\n  bool commands_accepting_;\n"
    require(old in h, "General header member anchor not found")
    h = h.replace(old, new, 1)

    # General implementation: lifecycle state, pending registration and completion.
    old = '      detection_host_ip_(""), \n      is_view_(false) {'
    new = ('      detection_host_ip_(""), \n'
           '      is_view_(false),\n'
           '      commands_accepting_(false) {')
    require(old in cpp, "constructor initializer anchor not found")
    cpp = cpp.replace(old, new, 1)

    init_sig = "bool GeneralCommandHandler::Init(const std::string& host_ip, const bool is_view, DeviceManager* device_manager)"
    cpp = replace_function_body(cpp, init_sig, lambda b: b.replace(
        "  return true;",
        "  {\n    std::lock_guard<std::mutex> lock(commands_mutex_);\n"
        "    commands_accepting_ = true;\n  }\n  return true;", 1))
    init_custom_sig = "bool GeneralCommandHandler::Init(std::shared_ptr<std::vector<LivoxLidarCfg>>& custom_lidars_cfg_ptr, DeviceManager* device_manager)"
    cpp = replace_function_body(cpp, init_custom_sig, lambda b: b.replace(
        "  return true;",
        "  {\n    std::lock_guard<std::mutex> lock(commands_mutex_);\n"
        "    commands_accepting_ = true;\n  }\n  return true;", 1))

    destroy_sig = "void GeneralCommandHandler::Destory()"
    def fix_destroy(body: str) -> str:
        bad = """  {
    std::mutex commands_mutex_;
    std::map<uint32_t, std::pair<Command, TimePoint> > commands_;
  }"""
        require(bad in body, "Destroy shadowing block not found")
        return body.replace(bad, """  {
    std::lock_guard<std::mutex> lock(commands_mutex_);
    commands_.clear();
    commands_accepting_ = false;
  }""", 1)
    cpp = replace_function_body(cpp, destroy_sig, fix_destroy)

    old_add = """void GeneralCommandHandler::AddCommand(const Command& command) {
  if (command.packet.cmd_type == kCommandTypeAck) {
    return;
  }
  
  std::lock_guard<std::mutex> lock(commands_mutex_);
  commands_[command.packet.seq_num] = std::make_pair(command, std::chrono::steady_clock::now() + std::chrono::milliseconds(command.time_out));
  Command &cmd = commands_[command.packet.seq_num].first;
  if (cmd.packet.data != NULL) {
    cmd.packet.data = NULL;
    cmd.packet.data_len = 0;
  }
}"""
    new_add = """bool GeneralCommandHandler::RegisterCommand(const Command& command) {
  if (command.packet.cmd_type == kCommandTypeAck) {
    return false;
  }

  Command stored = command;
  stored.packet.data = nullptr;
  stored.packet.data_len = 0;

  std::lock_guard<std::mutex> lock(commands_mutex_);
  if (!commands_accepting_) {
    return false;
  }
  const TimePoint deadline = std::chrono::steady_clock::now() +
      std::chrono::milliseconds(command.time_out);
  return commands_.emplace(command.packet.seq_num,
      std::make_pair(stored, deadline)).second;
}

bool GeneralCommandHandler::CompleteCommand(uint32_t seq, livox_status status) {
  Command command;
  {
    std::lock_guard<std::mutex> lock(commands_mutex_);
    auto it = commands_.find(seq);
    if (it == commands_.end()) {
      return false;
    }
    command = it->second.first;
    commands_.erase(it);
  }

  DispatchCommandCallbackWithSize(command.cb, status, command.handle, nullptr, 0);
  return true;
}

void GeneralCommandHandler::AddCommand(const Command& command) {
  if (!RegisterCommand(command)) {
    LOG_ERROR("Add command rejected, seq:{}, command_id:{}",
        command.packet.seq_num, command.packet.cmd_id);
  }
}"""
    require(old_add in cpp, "AddCommand implementation anchor not found")
    cpp = cpp.replace(old_add, new_add, 1)

    # Both Init paths reopen registration; Destroy closes it and clears the real member map.
    # Ensure timeout callbacks use the size-aware compatibility dispatcher.
    old_timeout = "      (*timeout_command.cb)(kLivoxLidarStatusTimeout, timeout_command.handle, timeout_command.packet.data);"
    new_timeout = ("      DispatchCommandCallbackWithSize(timeout_command.cb, "
                   "kLivoxLidarStatusTimeout, timeout_command.handle, "
                   "timeout_command.packet.data, 0);")
    require(old_timeout in cpp, "timeout callback anchor not found")
    cpp = cpp.replace(old_timeout, new_timeout, 1)

    # A device-specific ACK must remove the pending item under lock, then dispatch unlocked.
    ack_sig = "void GeneralCommandHandler::Handler(const uint8_t dev_type, const uint32_t handle, const uint16_t lidar_port,"
    def fix_dev_ack(body: str) -> str:
        old = """  Command command;
  if (packet.cmd_type == kCommandTypeAck) {
    uint16_t seq = packet.seq_num;
    std::lock_guard<std::mutex> lock(commands_mutex_);
    if (commands_.find(seq) != commands_.end()) {
      command = commands_[seq].first;
      command.packet = packet;
      commands_.erase(seq);
    }
  } else if (packet.cmd_type == kCommandTypeCmd) {"""
        new = """  Command command;
  if (packet.cmd_type == kCommandTypeAck) {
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
        require(old in body, "device-type ACK dispatch block not found")
        return body.replace(old, new, 1)
    cpp = replace_function_body(cpp, ack_sig, fix_dev_ack)

    # Public General send APIs propagate the actual device-handler status. The device
    # send functions themselves own registration, including private port paths.
    for sig in (
        "livox_status GeneralCommandHandler::SendCommand(uint32_t handle,",
        "livox_status GeneralCommandHandler::SendLoggerCommand(uint32_t handle,"):
        def propagate(body: str) -> str:
            old = ("  cmd_handler->SendCommand(command);\n"
                   "  AddCommand(command);\n"
                   "  return kLivoxLidarStatusSuccess;")
            old_logger = ("  cmd_handler->SendLoggerCommand(command);\n"
                          "  AddCommand(command);\n"
                          "  return kLivoxLidarStatusSuccess;")
            if old in body:
                return body.replace(old, "  return cmd_handler->SendCommand(command);", 1)
            if old_logger in body:
                return body.replace(old_logger, "  return cmd_handler->SendLoggerCommand(command);", 1)
            raise RuntimeError("General send return anchor not found: " + sig)
        cpp = replace_function_body(cpp, sig, propagate)

    # Device send methods: register before I/O, never callback inline on send failure.
    device_sources = {}
    for rel, cls in (
        (rels[2], "HapCommandHandler"),
        (rels[3], "Mid360CommandHandler"),
        (rels[4], "Mid360sCommandHandler"),
    ):
        src = original[rel]
        signatures = [
            "livox_status " + cls + "::SendCommand(const Command &command, const uint16_t lidar_cmd_port)",
            "livox_status " + cls + "::SendCommand(const Command &command)",
            "livox_status " + cls + "::SendLoggerCommand(const Command &command)",
        ]
        for sig in signatures:
            src = replace_function_body(
                src, sig, lambda body, label=sig: transform_send_method(body, label))
        device_sources[rel] = src

    # Extend the existing ACK regression test with collision, one-shot completion,
    # Destroy close/re-init, while retaining its existing device callback coverage.
    require("std::atomic<uint32_t> calls" not in test, "ACK test already appears patched")
    test = test.replace("#include <array>\n", "#include <array>\n#include <atomic>\n", 1)
    test = test.replace("#include <cstring>\n", "#include <cstring>\n", 1)
    test = test.replace("  uint32_t calls{0};", "  std::atomic<uint32_t> calls{0};", 1)
    test = test.replace("success.calls !=", "success.calls.load() !=", 1)
    test = test.replace("timeout.calls !=", "timeout.calls.load() !=", 1)

    insert_before = "}  // namespace\n\nint main()"
    lifecycle_test = r"""
int test_pending_lifecycle() {
  using namespace livox::lidar;
  GeneralCommandHandler& general = GeneralCommandHandler::GetInstance();

  const uint32_t handle = 0x0200007f;
  const uint32_t sequence = 0x5A31;
  Capture original_capture;
  Capture duplicate_capture;

  Command original;
  original.handle = handle;
  original.packet.seq_num = sequence;
  original.packet.cmd_type = kCommandTypeCmd;
  original.cb = MakeCommandCallbackWithSize(capture_callback, &original_capture);
  if (!general.RegisterCommand(original)) {
    return 90;
  }

  Command duplicate = original;
  duplicate.cb = MakeCommandCallbackWithSize(capture_callback, &duplicate_capture);
  if (general.RegisterCommand(duplicate)) {
    return 91;
  }

  if (!general.CompleteCommand(sequence, kLivoxLidarStatusSendFailed)) {
    return 92;
  }
  if (general.CompleteCommand(sequence, kLivoxLidarStatusSendFailed)) {
    return 93;
  }
  if (original_capture.calls.load() != 1 ||
      original_capture.status != kLivoxLidarStatusSendFailed ||
      duplicate_capture.calls.load() != 0) {
    return 94;
  }

  Command pending;
  pending.handle = handle;
  pending.packet.seq_num = sequence + 1;
  pending.packet.cmd_type = kCommandTypeCmd;
  pending.cb = MakeCommandCallbackWithSize(capture_callback, &original_capture);
  if (!general.RegisterCommand(pending)) {
    return 95;
  }

  general.Destory();
  if (general.RegisterCommand(pending)) {
    return 96;
  }
  if (!general.Init("127.0.0.1", true, nullptr)) {
    return 97;
  }
  if (!general.RegisterCommand(pending)) {
    return 98;
  }
  if (!general.CompleteCommand(sequence + 1, kLivoxLidarStatusSendFailed)) {
    return 99;
  }
  return 0;
}

"""
    require(insert_before in test, "ACK test insertion point not found")
    test = test.replace(insert_before, lifecycle_test + insert_before, 1)
    old_main = """  result = test_device_handler<HapCommandHandler>(
      11, payload, sizeof(payload), 60, 61);"""
    new_main = """  result = test_pending_lifecycle();
  if (result != 0) {
    return result;
  }
  result = test_device_handler<HapCommandHandler>(
      11, payload, sizeof(payload), 60, 61);"""
    require(old_main in test, "ACK test main insertion point not found")
    test = test.replace(old_main, new_main, 1)

    updated = {
        rels[0]: h,
        rels[1]: cpp,
        rels[2]: device_sources[rels[2]],
        rels[3]: device_sources[rels[3]],
        rels[4]: device_sources[rels[4]],
        rels[5]: test,
    }
    for rel, content in updated.items():
        require(content != original[rel], "no generated change for " + rel)
        require(not (root / (rel + ".cmd_lifecycle.bak")).exists(),
                "backup already exists; refusing overwrite: " + rel)

    # All validation has completed. Back up every target before the first write.
    for rel in rels:
        shutil.copy2(root / rel, root / (rel + ".cmd_lifecycle.bak"))
    try:
        for rel, content in updated.items():
            target = root / rel
            fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", dir=str(target.parent))
            try:
                with os.fdopen(fd, "w", newline="") as stream:
                    stream.write(content)
                os.replace(temp_name, target)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
    except Exception:
        for rel in rels:
            backup = root / (rel + ".cmd_lifecycle.bak")
            if backup.exists():
                shutil.copy2(backup, root / rel)
        raise

    print("PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUPS=6 adjacent *.cmd_lifecycle.bak files")
    print("CHANGED_FILES:")
    for rel in rels:
        print("  " + rel)
    print("NOTE=No build or test was run by this script.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
