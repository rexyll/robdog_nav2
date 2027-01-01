#!/usr/bin/env python3
"""Add checked CommPort::Pack handling to the already-applied SDK2 0004 lifecycle patch.

The script is deliberately limited to the three device command-handler .cpp files.
It requires the expected SDK HEAD and 0004 markers, creates distinct backups, and
refuses to overwrite existing backups or apply twice.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
FILES = {
    "sdk_core/command_handler/hap_command_handler.cpp": "HapCommandHandler",
    "sdk_core/command_handler/mid360_command_handler.cpp": "Mid360CommandHandler",
    "sdk_core/command_handler/mid360s_command_handler.cpp": "Mid360sCommandHandler",
}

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
            if ch == "\\n":
                line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 1
        elif in_string:
            if escaped:
                escaped = False
            elif ch == "\\\\":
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
    _, brace, end = function_body(source, signature)
    body = source[brace + 1:end]
    new_body = transform(body)
    require(new_body != body, "no change made in function: " + signature)
    return source[:brace + 1] + new_body + source[end:]

def patch_send_body(body: str, label: str) -> str:
    registration = """  if (!GeneralCommandHandler::GetInstance().RegisterCommand(command)) {
    return kLivoxLidarStatusSendFailed;
  }"""
    require(body.count(registration) == 1,
            "expected exactly one 0004 registration block in " + label)
    body = body.replace(registration, "", 1)

    old_pack = """  std::vector<uint8_t> buf(kMaxCommandBufferSize + 1);
  int size = 0;
  comm_port_->Pack(buf.data(), kMaxCommandBufferSize, (uint32_t *)&size, command.packet);"""
    require(body.count(old_pack) == 1,
            "expected exactly one unchecked Pack call in " + label)
    new_pack = """  std::vector<uint8_t> buf(kMaxCommandBufferSize + 1);
  uint32_t packed_size = 0;
  if (!GeneralCommandHandler::GetInstance().RegisterCommand(command)) {
    return kLivoxLidarStatusSendFailed;
  }
  const int32_t pack_status = comm_port_->Pack(
      buf.data(), kMaxCommandBufferSize, &packed_size, command.packet);
  if (pack_status != 0) {
    LOG_ERROR("Pack command failed, cmd_id:{}, seq:{}, status:{}",
        command.packet.cmd_id, command.packet.seq_num, pack_status);
    GeneralCommandHandler::GetInstance().CompleteCommand(
        command.packet.seq_num, kLivoxLidarStatusSendFailed);
    return kLivoxLidarStatusSendFailed;
  }
  const int size = static_cast<int>(packed_size);"""
    body = body.replace(old_pack, new_pack, 1)
    require("comm_port_->Pack(buf.data()" not in body,
            "unchecked Pack call remains in " + label)
    require(body.count("RegisterCommand(command)") == 1,
            "registration count changed unexpectedly in " + label)
    require("CompleteCommand(\n        command.packet.seq_num, kLivoxLidarStatusSendFailed)" in body,
            "Pack failure completion missing in " + label)
    return body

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

    updated = {}
    for rel, cls in FILES.items():
        path = root / rel
        require(path.is_file(), "missing required source: " + rel)
        source = path.read_bytes().decode("utf-8")
        require("RegisterCommand(command)" in source,
                "0004 lifecycle patch marker missing: " + rel)
        require(".cmd_lifecycle.bak" in [p.name for p in path.parent.glob(path.name + ".cmd_lifecycle.bak")],
                "0004 backup missing for " + rel)
        signatures = (
            "livox_status " + cls + "::SendCommand(const Command &command, const uint16_t lidar_cmd_port)",
            "livox_status " + cls + "::SendCommand(const Command &command)",
            "livox_status " + cls + "::SendLoggerCommand(const Command &command)",
        )
        for signature in signatures:
            source = replace_function_body(
                source, signature,
                lambda body, label=signature: patch_send_body(body, label))
        require(source.count("Pack command failed") == 3,
                "expected three checked Pack paths in " + rel)
        updated[rel] = source

    for rel in FILES:
        backup = root / (rel + ".cmd_lifecycle_pack.bak")
        require(not backup.exists(),
                "backup already exists; refusing overwrite: " + str(backup))

    # Back up all targets before changing any of them.
    for rel in FILES:
        shutil.copy2(root / rel, root / (rel + ".cmd_lifecycle_pack.bak"))
    try:
        for rel, source in updated.items():
            target = root / rel
            fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", dir=str(target.parent))
            try:
                with os.fdopen(fd, "w", newline="") as stream:
                    stream.write(source)
                os.replace(temp_name, target)
            finally:
                if os.path.exists(temp_name):
                    os.unlink(temp_name)
    except Exception:
        for rel in FILES:
            backup = root / (rel + ".cmd_lifecycle_pack.bak")
            if backup.exists():
                shutil.copy2(backup, root / rel)
        raise

    print("PACK_FAILURE_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUPS=3 adjacent *.cmd_lifecycle_pack.bak files")
    print("PATCHED_SEND_METHODS=9")
    print("NOTE=No build or test was run by this script.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
