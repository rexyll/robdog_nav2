#!/usr/bin/env python3
"""Guard SDK2 zero-length memcpy and reject non-empty null payloads.

Applies after patch 0013 on the pinned SDK2 worktree. Adds deterministic
regression coverage to the existing ACK-dispatch test executable.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".0014_empty_pack_payload.bak"
ROOT = Path(os.environ.get(
    "LIVOX_SDK_ROOT",
    Path.home() / "workspace/livox_sdk2_init_rollback_verify2_20261228/Livox-SDK2"
)).expanduser().resolve()

def fail(message: str) -> None:
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)

def replace_once(source: str, old: str, new: str, marker: str, label: str) -> str:
    count = source.count(old)
    if count == 1:
        return source.replace(old, new, 1)
    if count == 0 and marker in source:
        return source
    fail(f"{label}: expected one anchor or applied marker; found {count}")

def transform_protocol(source: str) -> str:
    source = replace_once(
        source,
        "  if (kLidarSdk != i_packet.protocol) {\n    return -1;\n  }\n\n  SdkPacket *sdk_packet = (SdkPacket *)o_buf;",
        "  if (kLidarSdk != i_packet.protocol) {\n    return -1;\n  }\n"
        "  if (i_packet.data_len > 0 && i_packet.data == nullptr) {\n    return -1;\n  }\n\n"
        "  SdkPacket *sdk_packet = (SdkPacket *)o_buf;",
        "if (i_packet.data_len > 0 && i_packet.data == nullptr)",
        "sdk_protocol.cpp non-empty null payload validation")
    source = replace_once(
        source,
        "  memcpy(sdk_packet->data, i_packet.data, i_packet.data_len);",
        "  if (i_packet.data_len > 0) {\n"
        "    memcpy(sdk_packet->data, i_packet.data, i_packet.data_len);\n"
        "  }",
        "if (i_packet.data_len > 0) {\n    memcpy(sdk_packet->data",
        "sdk_protocol.cpp zero-length memcpy guard")
    return source

def transform_ack_test(source: str) -> str:
    if '#include "comm/sdk_protocol.h"' not in source:
        source = replace_once(
            source,
            '#include "device_manager.h"\n',
            '#include "device_manager.h"\n#include "comm/sdk_protocol.h"\n',
            '#include "comm/sdk_protocol.h"',
            "ACK test SDK protocol include")

    test_code = """
int test_sdk_protocol_pack_payload_validation() {
  using namespace livox::lidar;
  SdkProtocol protocol;
  uint8_t buffer[64] = {};
  uint32_t packed_size = 0;

  CommPacket packet{};
  packet.protocol = kLidarSdk;
  packet.data = nullptr;
  packet.data_len = 0;
  if (protocol.Pack(buffer, sizeof(buffer), &packed_size, packet) != 0) {
    return 280;
  }
  if (packed_size != protocol.GetPacketWrapperLen()) {
    return 281;
  }

  packed_size = 0x1234;
  packet.data_len = 1;
  if (protocol.Pack(buffer, sizeof(buffer), &packed_size, packet) == 0) {
    return 282;
  }
  if (packed_size != 0x1234) {
    return 283;
  }

  uint8_t payload[3] = {0x11, 0x22, 0x33};
  packet.data = payload;
  packet.data_len = sizeof(payload);
  if (protocol.Pack(buffer, sizeof(buffer), &packed_size, packet) != 0) {
    return 284;
  }
  if (packed_size != protocol.GetPacketWrapperLen() + sizeof(payload)) {
    return 285;
  }
  if (!protocol.CheckPreamble(buffer, packed_size)) {
    return 286;
  }
  return 0;
}

"""
    if "test_sdk_protocol_pack_payload_validation" not in source:
        source = replace_once(
            source, "int main()",
            test_code + "int main()",
            "int test_sdk_protocol_pack_payload_validation()",
            "ACK test Pack payload regression function")
        source = replace_once(
            source, "int main() {",
            "int main() {\n"
            "  const int pack_validation_result = test_sdk_protocol_pack_payload_validation();\n"
            "  if (pack_validation_result != 0) return pack_validation_result;\n",
            "const int pack_validation_result = test_sdk_protocol_pack_payload_validation();",
            "ACK test Pack payload regression invocation")
    return source

def atomic_write(path: Path, data: bytes) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".0014.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, path.stat().st_mode)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def main() -> int:
    if not (ROOT / "sdk_core" / "CMakeLists.txt").is_file():
        fail("SDK root not found: " + str(ROOT))
    head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    if head != EXPECTED_HEAD:
        fail(f"SDK HEAD mismatch: expected {EXPECTED_HEAD}, got {head}")

    transforms = {
        "sdk_core/comm/sdk_protocol.cpp": transform_protocol,
        "sdk_core/tests/command_handler_ack_dispatch_test.cpp": transform_ack_test,
    }
    originals: dict[str, bytes] = {}
    updated: dict[str, bytes] = {}
    backups: dict[str, Path] = {}
    for rel, transform in transforms.items():
        path = ROOT / rel
        if not path.is_file():
            fail("missing source: " + rel)
        original = path.read_bytes()
        try:
            text = original.decode("utf-8")
        except UnicodeDecodeError:
            fail("source is not UTF-8: " + rel)
        new_text = transform(text)
        originals[rel] = original
        updated[rel] = new_text.encode("utf-8")
        backups[rel] = Path(str(path) + BACKUP_SUFFIX)

    changed = [rel for rel in transforms if updated[rel] != originals[rel]]
    if not changed:
        print("ALREADY_APPLIED=1")
        return 0
    for rel in changed:
        if backups[rel].exists():
            fail("refusing to overwrite existing backup: " + str(backups[rel]))
    for rel in changed:
        try:
            with backups[rel].open("xb") as stream:
                stream.write(originals[rel])
        except FileExistsError:
            fail("backup appeared during application: " + str(backups[rel]))

    written: list[str] = []
    try:
        for rel in changed:
            atomic_write(ROOT / rel, updated[rel])
            written.append(rel)
    except Exception:
        for rel in written:
            atomic_write(ROOT / rel, originals[rel])
        raise

    print("PATCH_0014_EMPTY_PACK_APPLIED=1")
    print("SDK_ROOT=" + str(ROOT))
    print("SDK_HEAD=" + head)
    for rel in changed:
        print("UPDATED=" + rel)
        print("BACKUP=" + str(backups[rel]))
    print("REGRESSION_CASES=zero-length/null; nonzero/null; nonzero/valid+CRC")
    print("NOTE=Application only; no build or test was run.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
