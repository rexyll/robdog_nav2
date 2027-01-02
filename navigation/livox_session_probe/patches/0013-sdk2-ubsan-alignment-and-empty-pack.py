#!/usr/bin/env python3
"""Fix SDK2 UBSan alignment faults without changing packed wire layouts.

Applies on top of the pinned SDK2 worktree after patch 0012. The script:
- narrows define.h packing to wire-format structures only;
- restores natural alignment for runtime C++ objects;
- removes an unused packed LogInfo declaration;
- handles zero-length and invalid-null Pack payloads safely;
- adds compile-time wire-layout and runtime-alignment assertions.

It creates unique adjacent backups and never overwrites existing files/backups.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".0013_ubsan_alignment.bak"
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

def transform_define(source: str) -> str:
    # This header must no longer impose packing on runtime C++ objects.
    source = replace_once(
        source,
        "#pragma pack(1)\n\nconst uint16_t KDefaultTimeOut",
        "// Runtime config and state declarations retain natural alignment.\n\nconst uint16_t KDefaultTimeOut",
        "// Runtime config and state declarations retain natural alignment.",
        "define.h global pack")

    # Wire discovery record.
    source = replace_once(
        source,
        "typedef struct {\n  uint8_t ret_code;\n  uint8_t dev_type;\n  char sn[16];\n  uint8_t lidar_ip[4];\n  uint16_t cmd_port;\n} DetectionData;",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t ret_code;\n  uint8_t dev_type;\n  char sn[16];\n  uint8_t lidar_ip[4];\n  uint16_t cmd_port;\n} DetectionData;\n#pragma pack(pop)",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t ret_code;",
        "define.h DetectionData pack")

    # Wire IP key/value records.
    source = replace_once(
        source,
        "typedef struct {\n  uint8_t lidar_ipaddr[4];\n  uint8_t lidar_subnet_mask[4];\n  uint8_t lidar_gateway[4];\n} LivoxLidarIpInfoValue;\n\ntypedef struct {\n  uint8_t host_ip[4];\n  uint16_t host_port;\n  uint16_t lidar_port;\n} HostIpInfoValue;",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t lidar_ipaddr[4];\n  uint8_t lidar_subnet_mask[4];\n  uint8_t lidar_gateway[4];\n} LivoxLidarIpInfoValue;\n\ntypedef struct {\n  uint8_t host_ip[4];\n  uint16_t host_port;\n  uint16_t lidar_port;\n} HostIpInfoValue;\n#pragma pack(pop)",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t lidar_ipaddr[4];",
        "define.h IP wire records pack")

    source = replace_once(
        source,
        "typedef struct {\n  uint8_t log_type;\n  uint8_t enable;\n} EnableDeviceLoggerRequest;",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t log_type;\n  uint8_t enable;\n} EnableDeviceLoggerRequest;\n#pragma pack(pop)",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t log_type;\n  uint8_t enable;",
        "define.h EnableDeviceLoggerRequest pack")

    source = replace_once(
        source,
        "typedef struct {\n  uint8_t log_type;         // 0\n  uint8_t file_index;       // file index\n  uint8_t file_num;\n  uint8_t flag;\n  uint32_t timestamp;\n  uint16_t rsvd;\n  uint32_t trans_index;\n  uint16_t data_length;     // log data length \n  uint8_t  data[1];         //data of log  \n} DeviceLoggerFilePushRequest;\n\ntypedef struct {\n  uint8_t ret_code;         // 0\n  uint8_t log_type;         // file index\n  uint8_t file_index;      // 0 for cfg, 1 for log\n  uint32_t trans_index;     //sequence of trans file\n} DeviceLoggerFilePushReponse;",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t log_type;         // 0\n  uint8_t file_index;       // file index\n  uint8_t file_num;\n  uint8_t flag;\n  uint32_t timestamp;\n  uint16_t rsvd;\n  uint32_t trans_index;\n  uint16_t data_length;     // log data length \n  uint8_t  data[1];         //data of log  \n} DeviceLoggerFilePushRequest;\n\ntypedef struct {\n  uint8_t ret_code;         // 0\n  uint8_t log_type;         // file index\n  uint8_t file_index;      // 0 for cfg, 1 for log\n  uint32_t trans_index;     //sequence of trans file\n} DeviceLoggerFilePushReponse;\n#pragma pack(pop)",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t log_type;         // 0",
        "define.h logger wire records pack")

    # Firmware, file-header, debug-cloud and RMC protocol records share
    # one tightly-scoped packed region. Callback typedefs remain naturally aligned.
    source = replace_once(
        source,
        "typedef struct {\n  uint8_t firmware_type;    /**< firmware type. */",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t firmware_type;    /**< firmware type. */",
        "#pragma pack(push, 1)\ntypedef struct {\n  uint8_t firmware_type;",
        "define.h firmware wire pack begin")
    source = replace_once(
        source,
        "  uint64_t ns;\n} LivoxLidarRmcSyncTimeRequest;\n\ntypedef void(*LivoxLidarStartUpgradeCallback)",
        "  uint64_t ns;\n} LivoxLidarRmcSyncTimeRequest;\n#pragma pack(pop)\n\ntypedef void(*LivoxLidarStartUpgradeCallback)",
        "} LivoxLidarRmcSyncTimeRequest;\n#pragma pack(pop)",
        "define.h firmware wire pack end")

    source = replace_once(
        source,
        "\n\n#pragma pack()\n\n} // namespace lidar",
        "\n\n// Packing is scoped to wire-format records above.\n\n} // namespace lidar",
        "// Packing is scoped to wire-format records above.",
        "define.h trailing global pack reset")

    if "#include <cstddef>" not in source:
        source = replace_once(
            source, "#include <atomic>\n",
            "#include <atomic>\n#include <cstddef>\n",
            "#include <cstddef>", "define.h offsetof include")

    assertions = """
// The following assertions pin protocol byte layouts while allowing runtime
// configuration/state objects above to use their natural C++ alignment.
static_assert(sizeof(DetectionData) == 24, "DetectionData wire size changed");
static_assert(offsetof(DetectionData, cmd_port) == 22, "DetectionData wire offset changed");
static_assert(sizeof(LivoxLidarIpInfoValue) == 12, "LivoxLidarIpInfoValue wire size changed");
static_assert(sizeof(HostIpInfoValue) == 8, "HostIpInfoValue wire size changed");
static_assert(sizeof(EnableDeviceLoggerRequest) == 2, "EnableDeviceLoggerRequest wire size changed");
static_assert(sizeof(DeviceLoggerFilePushRequest) == 17, "DeviceLoggerFilePushRequest wire size changed");
static_assert(offsetof(DeviceLoggerFilePushRequest, data) == 16, "DeviceLoggerFilePushRequest data offset changed");
static_assert(sizeof(DeviceLoggerFilePushReponse) == 7, "DeviceLoggerFilePushReponse wire size changed");
static_assert(offsetof(DeviceLoggerFilePushReponse, trans_index) == 3, "DeviceLoggerFilePushReponse offset changed");
static_assert(sizeof(LivoxLidarStartUpgradeRequest) == 7, "StartUpgradeRequest wire size changed");
static_assert(offsetof(LivoxLidarStartUpgradeRequest, firmware_length) == 2, "StartUpgradeRequest offset changed");
static_assert(sizeof(LivoxLidarStartUpgradeRequestV3) == 51, "StartUpgradeRequestV3 wire size changed");
static_assert(offsetof(LivoxLidarStartUpgradeRequestV3, firmware_buildtime) == 11, "StartUpgradeRequestV3 offset changed");
static_assert(sizeof(LivoxLidarStartUpgradeResponse) == 1, "StartUpgradeResponse wire size changed");
static_assert(sizeof(LivoxLidarXferFirmwareResquest) == 13, "XferFirmwareRequest wire size changed");
static_assert(offsetof(LivoxLidarXferFirmwareResquest, data) == 12, "XferFirmwareRequest data offset changed");
static_assert(sizeof(LivoxLidarXferFirmwareResponse) == 9, "XferFirmwareResponse wire size changed");
static_assert(sizeof(LivoxLidarCompleteXferFirmwareResquest) == 3, "CompleteXferFirmwareRequest wire size changed");
static_assert(sizeof(LivoxLidarCompleteXferFirmwareResponse) == 1, "CompleteXferFirmwareResponse wire size changed");
static_assert(sizeof(LivoxLidarGetUpgradeProgressResponse) == 2, "GetUpgradeProgressResponse wire size changed");
static_assert(sizeof(LivoxLidarRequestFirmwareInfoResponse) == 4, "RequestFirmwareInfoResponse wire size changed");
static_assert(offsetof(LivoxLidarRequestFirmwareInfoResponse, info) == 3, "RequestFirmwareInfoResponse info offset changed");
static_assert(sizeof(LivoxLidarDebugPointCloudFileHeader) == 128, "DebugPointCloudFileHeader wire size changed");
static_assert(offsetof(LivoxLidarDebugPointCloudFileHeader, crc16) == 126, "DebugPointCloudFileHeader CRC offset changed");
static_assert(sizeof(LivoxLidarDebugPointCloudRequest) == 9, "DebugPointCloudRequest wire size changed");
static_assert(offsetof(LivoxLidarDebugPointCloudRequest, host_port) == 5, "DebugPointCloudRequest host port offset changed");
static_assert(sizeof(LivoxLidarRmcSyncTimeRequest) == 9, "RmcSyncTimeRequest wire size changed");
static_assert(offsetof(LivoxLidarRmcSyncTimeRequest, ns) == 1, "RmcSyncTimeRequest ns offset changed");

// These types contain runtime C++ members and must not inherit wire packing.
static_assert(alignof(LivoxLidarCfg) >= alignof(std::string), "LivoxLidarCfg lost natural string alignment");
static_assert(alignof(LivoxLidarCfg) >= alignof(std::vector<uint16_t>), "LivoxLidarCfg lost natural vector alignment");
static_assert(alignof(LivoxLidarLoggerCfg) >= alignof(std::string), "LivoxLidarLoggerCfg lost natural string alignment");
static_assert(alignof(ViewDevice) >= alignof(std::atomic<bool>), "ViewDevice lost natural atomic alignment");
static_assert(alignof(ViewLidarIpInfo) >= alignof(std::string), "ViewLidarIpInfo lost natural string alignment");
static_assert(alignof(LidarDeviceInfo) >= alignof(std::string), "LidarDeviceInfo lost natural string alignment");

"""
    if "DetectionData wire size changed" not in source:
        source = replace_once(
            source,
            "typedef void(*LivoxLidarRequestFirmwareInfoCallback)(livox_status status,\n    uint32_t handle, LivoxLidarRequestFirmwareInfoResponse* response, void* client_data);\n",
            "typedef void(*LivoxLidarRequestFirmwareInfoCallback)(livox_status status,\n    uint32_t handle, LivoxLidarRequestFirmwareInfoResponse* response, void* client_data);\n\n" + assertions,
            "DetectionData wire size changed",
            "define.h layout assertions")
    return source

def transform_logger(source: str) -> str:
    source = replace_once(
        source, "namespace lidar {\n\n#pragma pack(1)\n\ntypedef enum {",
        "namespace lidar {\n\n// LogInfo is runtime state, not a packed protocol record.\n\ntypedef enum {",
        "// LogInfo is runtime state, not a packed protocol record.",
        "logger_manager.h LogInfo pack begin")
    source = replace_once(
        source, "};\n\n#pragma pack()\n\nclass LoggerManager {",
        "};\n\n// End naturally aligned runtime LogInfo declaration.\n\nclass LoggerManager {",
        "// End naturally aligned runtime LogInfo declaration",
        "logger_manager.h LogInfo pack end")
    return source

def transform_ack_test(source: str) -> str:
    if '#include "comm/sdk_protocol.h"' not in source:
        source = replace_once(
            source,
            '#include "device_manager.h"\\n',
            '#include "device_manager.h"\\n#include "comm/sdk_protocol.h"\\n',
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
            "int main() {\\n  const int pack_validation_result = test_sdk_protocol_pack_payload_validation();\\n  if (pack_validation_result != 0) return pack_validation_result;\\n",
            "const int pack_validation_result = test_sdk_protocol_pack_payload_validation();",
            "ACK test Pack payload regression invocation")
    return source

def transform_protocol(source: str) -> str:
    source = replace_once(
        source,
        "  if (kLidarSdk != i_packet.protocol) {\n    return -1;\n  }\n\n  SdkPacket *sdk_packet = (SdkPacket *)o_buf;",
        "  if (kLidarSdk != i_packet.protocol) {\n    return -1;\n  }\n  if (i_packet.data_len > 0 && i_packet.data == nullptr) {\n    return -1;\n  }\n\n  SdkPacket *sdk_packet = (SdkPacket *)o_buf;",
        "if (i_packet.data_len > 0 && i_packet.data == nullptr)",
        "sdk_protocol.cpp null payload validation")
    source = replace_once(
        source,
        "  memcpy(sdk_packet->data, i_packet.data, i_packet.data_len);",
        "  if (i_packet.data_len > 0) {\n    memcpy(sdk_packet->data, i_packet.data, i_packet.data_len);\n  }",
        "if (i_packet.data_len > 0) {\n    memcpy(sdk_packet->data",
        "sdk_protocol.cpp zero-length memcpy")
    return source

def atomic_write(path: Path, data: bytes) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".0013.", dir=str(path.parent))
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
        "sdk_core/comm/define.h": transform_define,
        "sdk_core/logger_handler/logger_manager.h": transform_logger,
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
    # Validate all transformations before creating any backup or changing files.
    for rel in changed:
        path = ROOT / rel
        backup = backups[rel]
        try:
            with backup.open("xb") as stream:
                stream.write(originals[rel])
        except FileExistsError:
            fail("backup appeared during application: " + str(backup))
    written: list[str] = []
    try:
        for rel in changed:
            atomic_write(ROOT / rel, updated[rel])
            written.append(rel)
    except Exception:
        # Restore only files changed by this invocation, from its exclusive backups.
        for rel in written:
            atomic_write(ROOT / rel, originals[rel])
        raise

    print("PATCH_0013_APPLIED=1")
    print("SDK_ROOT=" + str(ROOT))
    print("SDK_HEAD=" + head)
    for rel in changed:
        print("UPDATED=" + rel)
        print("BACKUP=" + str(backups[rel]))
    print("WIRE_LAYOUT_ASSERTIONS=28")
    print("RUNTIME_ALIGNMENT_ASSERTIONS=6")
    print("PACK_ZERO_LENGTH_MEMCPY=GUARDED")
    print("PACK_NONZERO_NULL_PAYLOAD=REJECTED")
    print("PACK_PAYLOAD_REGRESSION_TEST=zero-length/null, nonzero/null, nonzero/valid + CRC")
    print("NOTE=Application only; no build or test was run.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
