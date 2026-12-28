#!/usr/bin/env python3
"""Apply diagnostic sample-association transport to a fresh pinned Livox ROS2 driver clone."""
from __future__ import annotations
import argparse, pathlib, re, shutil, subprocess, sys

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"

def read_source_text(path):
    """Read UTF-8 source with normalized LF internally and remember its disk EOL."""
    raw = path.read_bytes()
    crlf_count = raw.count(b"\r\n")
    lf_count = raw.count(b"\n")
    if crlf_count and crlf_count != lf_count:
        raise RuntimeError(f"mixed LF/CRLF line endings in {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings in {path}")
    newline = "\r\n" if crlf_count else "\n"
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), newline


def write_source_text(path, content, newline):
    """Write normalized text using the file's original line-ending convention."""
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def edit(path, old, new, label, count=1):
    s, newline = read_source_text(path)
    if new in s:
        return
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{label}: expected {count} matches, found {n} in {path}")
    write_source_text(path, s.replace(old, new), newline)

def normalize_livox_association_edits(driver_root: pathlib.Path) -> None:
    """Repair duplicate fragments left by earlier non-idempotent overlay runs."""
    header = driver_root / "src/lds.h"
    source = driver_root / "src/lds.cpp"

    # Keep one declaration, regardless of whether earlier runs left duplicate
    # BUILDING_ROS2 guards around it.
    text, newline = read_source_text(header)
    declaration = "  bool CaptureSampleAssociation(uint32_t handle, robodog_livox_session::SampleAssociation& output);"
    lines = text.splitlines(keepends=True)
    seen = False
    normalized = []
    for line in lines:
        if line.strip() == declaration.strip():
            if seen:
                continue
            seen = True
        normalized.append(line)
    write_source_text(header, "".join(normalized), newline)

    # A previous overlay run could insert the complete method more than once.
    # Match each function body by brace depth and retain only the first.
    text, newline = read_source_text(source)
    signature = "bool Lds::CaptureSampleAssociation("
    positions = []
    offset = 0
    while True:
        pos = text.find(signature, offset)
        if pos < 0:
            break
        brace = text.find("{", pos)
        if brace < 0:
            raise RuntimeError("CaptureSampleAssociation: missing function body")
        depth = 0
        end = None
        for index in range(brace, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None:
            raise RuntimeError("CaptureSampleAssociation: unterminated function body")
        positions.append((pos, end))
        offset = end
    for start, end in reversed(positions[1:]):
        text = text[:start] + text[end:]
    if positions:
        write_source_text(source, text, newline)

    # StorageImuData must capture exactly once per ingress. Remove repeated
    # association declaration/capture snippets inside that function only.
    text, newline = read_source_text(source)
    start = text.find("void Lds::StorageImuData(ImuData* imu_data) {")
    end = text.find("\nvoid Lds::StorageLvxPointData", start)
    if start < 0 or end < 0:
        raise RuntimeError("StorageImuData: function boundaries not found")
    region = text[start:end]
    snippet = (
        "  robodog_livox_session::SampleAssociation association;\n"
        "#ifdef BUILDING_ROS2\n"
        "  if (!CaptureSampleAssociation(imu_data->handle, association)) return;\n"
        "#else\n"
        "  association.handle = imu_data->handle;\n"
        "#endif\n"
        "  imu_data->association = association;"
    )
    if region.count(snippet) > 1:
        first = region.find(snippet)
        region = region[:first + len(snippet)] + region[first + len(snippet):].replace(snippet, "")
    # Fail closed unless the ingress captures and stores exactly one
    # association. This checks the local declaration, capture, and assignment
    # independently, including partially duplicated fragments.
    association_decl = "robodog_livox_session::SampleAssociation association;"
    association_capture = "CaptureSampleAssociation(imu_data->handle"
    association_assignment = "imu_data->association = association;"
    counts = (
        region.count(association_decl),
        region.count(association_capture),
        region.count(association_assignment),
    )
    if counts != (1, 1, 1):
        raise RuntimeError(
            "StorageImuData association block must occur exactly once; "
            f"declaration/capture/assignment counts={counts}"
        )
    write_source_text(source, text[:start] + region + text[end:], newline)

    header_text, _ = read_source_text(header)
    source_text, _ = read_source_text(source)
    if header_text.count(declaration) != 1:
        raise RuntimeError("Lds header must contain exactly one CaptureSampleAssociation declaration")
    if source_text.count(signature) != 1:
        raise RuntimeError("Lds source must contain exactly one CaptureSampleAssociation definition")


def preflight_pinned_driver(driver_root: pathlib.Path) -> None:
    """Validate critical pinned-source anchors and cleanliness before any writes."""
    status = subprocess.check_output(
        ["git", "-C", str(driver_root), "status", "--porcelain"], text=True
    )
    if status.strip():
        raise RuntimeError(
            "driver checkout is not clean; use a fresh checkout at the required pin"
        )

    checks = [
        ("src/comm/comm.h",
         '#include "lidar_imu_data_queue.h"\n', 1, "comm queue include"),
        ("src/comm/comm.h",
         "typedef struct {\n  LidarProtoType lidar_type;\n  uint32_t handle;\n  uint64_t base_time;\n  uint32_t points_num;\n  std::vector<PointXyzlt> points;\n} StoragePacket;", 1,
         "StoragePacket definition"),
        ("src/comm/lidar_imu_data_queue.h",
         "#include <cstdint>\n", 1, "IMU header include"),
        ("src/comm/lidar_imu_data_queue.h",
         "  float acc_z;         /**< Accelerometer Z axis, Unit:g */\n} ImuData;", 1,
         "ImuData definition"),
        ("src/comm/lidar_imu_data_queue.cpp",
         "  data.handle = imu_data->handle;\n", 1, "IMU handle copy"),
        ("src/comm/lidar_imu_data_queue.cpp",
         "  data.acc_z = imu_data->acc_z;\n", 1, "IMU payload copy"),
        ("src/comm/ldq.h",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time);",
         1, "point queue declaration"),
        ("src/comm/ldq.cpp",
         "  storage_packet->base_time = queue->storage_packet[rd_idx].base_time;\n"
         "  storage_packet->points_num = queue->storage_packet[rd_idx].points_num;\n",
         1, "point queue pop fields"),
        ("src/comm/ldq.cpp",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time) {",
         1, "point queue push signature"),
        ("src/comm/ldq.cpp",
         "  uint32_t wr_idx = queue->wr_idx & queue->mask;\n"
         "  PointPacket* lidar_point_data = reinterpret_cast<PointPacket*>(data);\n",
         1, "point queue push validation insertion point"),
        ("src/comm/ldq.cpp",
         "  queue->storage_packet[wr_idx].base_time = base_time;\n"
         "  queue->storage_packet[wr_idx].points_num = lidar_point_data->points_num;\n",
         1, "point queue push fields"),
        ("src/lds.h", '#include "comm/cache_index.h"\n', 1, "Lds header include edit anchor"),
        ("src/lds.h",
         "  void PushLidarData(PointPacket* lidar_data, const uint8_t index, const uint64_t base_time);",
         1, "Lds point push declaration"),
        ("src/lds.h", "  void RequestExit();\n", 1, "Lds request-exit declaration"),
        ("src/lds.h", "  volatile bool request_exit_;\n};", 1, "Lds member insertion point"),
        ("src/lds.cpp", "void Lds::RequestExit() {", 1, "Lds implementation insertion point"),
        ("src/lds.cpp",
         "  LidarDevice *p_lidar = &lidars_[index];\n"
         "  LidarImuDataQueue* imu_queue = &p_lidar->imu_data;\n"
         "  imu_queue->Push(imu_data);",
         1, "IMU ingress insertion point"),
        ("src/lds.cpp", "    PushLidarData(&lidar_point, index, base_time);", 2,
         "point ingress insertion points"),
        ("src/lds.cpp",
         "void Lds::PushLidarData(PointPacket* lidar_data, const uint8_t index, const uint64_t base_time) {",
         1, "Lds point push implementation"),
        ("src/lds.cpp",
         "  QueuePushAny(queue, (uint8_t *)lidar_data, base_time);", 1,
         "Lds queue push call"),
        ("CMakeLists.txt",
         "    src/livox_ros_driver2.cpp\n    src/lddc.cpp", 1,
         "ROS2 source list"),
        ("CMakeLists.txt",
         "  target_include_directories(" + chr(36) + "{PROJECT_NAME} PRIVATE " + chr(36) + "{livox_sdk_INCLUDE_DIRS})",
         1, "ROS2 target include list"),
        ("CMakeLists.txt",
         "    " + chr(36) + "{LIVOX_INTERFACES_INCLUDE_DIRECTORIES}   # for custom msgs\n    3rdparty",
         1, "ROS2 include directory insertion point"),
    ]

    failures = []
    for relative, needle, expected, label in checks:
        source = (driver_root / relative).read_text()
        actual = source.count(needle)
        if actual != expected:
            failures.append(f"{label}: expected {expected} matches, found {actual}")
    if failures:
        raise RuntimeError(
            "pinned driver source preflight failed before modifications: "
            + "; ".join(failures)
        )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--driver-root", required=True, type=pathlib.Path)
    ap.add_argument("--repo-root", required=True, type=pathlib.Path)
    a = ap.parse_args()
    d, repo = a.driver_root.resolve(), a.repo_root.resolve()
    head = subprocess.check_output(["git","-C",str(d),"rev-parse","HEAD"],text=True).strip()
    if head != PIN:
        raise RuntimeError(f"Refusing HEAD {head}; required {PIN}")
    preflight_pinned_driver(d)
    ov = repo / "navigation/livox_session_probe"
    core_h, core_c = ov/"include/robodog_livox_session", ov/"src"
    dst = d/"src/robodog_livox_session"
    inc = dst/"include/robodog_livox_session"
    inc.mkdir(parents=True, exist_ok=True)
    for n in ("internal_info_parser.hpp","device_metadata_registry.hpp","sample_association.hpp"):
        shutil.copy2(core_h/n, inc/n)
    for n in ("internal_info_parser.cpp","device_metadata_registry.cpp","sample_association.cpp"):
        shutil.copy2(core_c/n, dst/n)

    edit(inc/"device_metadata_registry.hpp",
         "class DeviceMetadataRegistry final {\n public:\n",
         "class DeviceMetadataRegistry final {\n public:\n"
         "  // Creates an Unknown diagnostic entry; it does not validate a stream epoch.\n"
         "  void observe_device(std::uint32_t handle);\n\n", "registry declaration")
    edit(dst/"device_metadata_registry.cpp",
         "BeginQueryResult DeviceMetadataRegistry::begin_mid360_query(\n",
         "void DeviceMetadataRegistry::observe_device(std::uint32_t handle) {\n"
         "  std::lock_guard<std::mutex> lock(mutex_);\n"
         "  Entry& entry = entries_[handle];\n"
         "  entry.snapshot.handle = handle;\n"
         "}\n\n"
         "BeginQueryResult DeviceMetadataRegistry::begin_mid360_query(\n",
         "registry implementation")

    edit(d/"src/comm/comm.h", '#include "lidar_imu_data_queue.h"\n',
         '#include "lidar_imu_data_queue.h"\n#include "robodog_livox_session/sample_association.hpp"\n',
         "comm include")
    edit(d/"src/comm/comm.h",
         "  uint32_t points_num;\n  std::vector<PointXyzlt> points;\n} StoragePacket;",
         "  uint32_t points_num;\n  std::vector<PointXyzlt> points;\n"
         "  robodog_livox_session::SampleAssociation association;\n} StoragePacket;",
         "StoragePacket")
    edit(d/"src/comm/lidar_imu_data_queue.h", "#include <cstdint>\n",
         '#include <cstdint>\n#include "robodog_livox_session/sample_association.hpp"\n',
         "IMU include")
    edit(d/"src/comm/lidar_imu_data_queue.h",
         "  float acc_z;         /**< Accelerometer Z axis, Unit:g */\n} ImuData;",
         "  float acc_z;         /**< Accelerometer Z axis, Unit:g */\n"
         "  robodog_livox_session::SampleAssociation association;\n} ImuData;",
         "ImuData")
    edit(d/"src/comm/lidar_imu_data_queue.cpp", "  data.handle = imu_data->handle;\n",
          "  data.handle = imu_data->handle;\n  data.slot = imu_data->slot;\n",
          "IMU queue slot copy")

    edit(d/"src/comm/lidar_imu_data_queue.cpp", "  data.acc_z = imu_data->acc_z;\n",
         "  data.acc_z = imu_data->acc_z;\n  data.association = imu_data->association;\n",
         "IMU queue copy")

    # Normalize adjacent duplicate association copies from earlier overlay runs.
    imu_queue_cpp = d/"src/comm/lidar_imu_data_queue.cpp"
    imu_queue_text, imu_queue_newline = read_source_text(imu_queue_cpp)
    imu_queue_lines = imu_queue_text.splitlines(keepends=True)
    association_copy_line = "  data.association = imu_data->association;"
    normalized_lines = []
    for line in imu_queue_lines:
        if (line.rstrip("\r\n") == association_copy_line and
                normalized_lines and
                normalized_lines[-1].rstrip("\r\n") == association_copy_line):
            continue
        normalized_lines.append(line)
    write_source_text(imu_queue_cpp, "".join(normalized_lines), imu_queue_newline)

    edit(d/"src/comm/ldq.h",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time);",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time,\n"
         "                      const robodog_livox_session::SampleAssociation& association);",
         "queue declaration")
    edit(d/"src/comm/ldq.cpp",
         "  storage_packet->base_time = queue->storage_packet[rd_idx].base_time;\n"
         "  storage_packet->points_num = queue->storage_packet[rd_idx].points_num;\n",
         "  storage_packet->base_time = queue->storage_packet[rd_idx].base_time;\n"
         "  storage_packet->handle = queue->storage_packet[rd_idx].handle;\n"
         "  storage_packet->lidar_type = queue->storage_packet[rd_idx].lidar_type;\n"
         "  storage_packet->association = queue->storage_packet[rd_idx].association;\n"
         "  storage_packet->points_num = queue->storage_packet[rd_idx].points_num;\n",
         "queue pop metadata copy")
    edit(d/"src/comm/ldq.cpp",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time) {",
         "uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time,\n"
         "                      const robodog_livox_session::SampleAssociation& association) {",
         "queue push signature")
    edit(d/"src/comm/ldq.cpp",
         "  uint32_t wr_idx = queue->wr_idx & queue->mask;\n"
         "  PointPacket* lidar_point_data = reinterpret_cast<PointPacket*>(data);\n",
         "  // Fail closed when callers bypass the Lds capacity/ingress checks.\n"
         "  // PointPacket contains a publish-interval aggregate, not one Ethernet packet.\n"
         "  if (queue == nullptr || queue->storage_packet == nullptr || data == nullptr) return 0;\n"
         "  PointPacket* lidar_point_data = reinterpret_cast<PointPacket*>(data);\n"
         "  if (QueueIsFull(queue) || lidar_point_data->points_num == 0 ||\n"
         "      lidar_point_data->points == nullptr ||\n"
         "      association.handle != lidar_point_data->handle ||\n"
         "      association.sample_admission_allowed) return 0;\n"
         "  uint32_t wr_idx = queue->wr_idx & queue->mask;\n",
         "queue push fail-closed validation");
    edit(d/"src/comm/ldq.cpp",
         "  queue->storage_packet[wr_idx].base_time = base_time;\n"
         "  queue->storage_packet[wr_idx].points_num = lidar_point_data->points_num;\n",
         "  queue->storage_packet[wr_idx].base_time = base_time;\n"
         "  queue->storage_packet[wr_idx].handle = lidar_point_data->handle;\n"
         "  queue->storage_packet[wr_idx].lidar_type = static_cast<LidarProtoType>(lidar_point_data->lidar_type);\n"
         "  queue->storage_packet[wr_idx].association = association;\n"
         "  queue->storage_packet[wr_idx].points_num = lidar_point_data->points_num;\n",
         "queue push metadata copy")

    lh=d/"src/lds.h"
    edit(lh, '#include "comm/cache_index.h"\n',
         '#include "comm/cache_index.h"\n#ifdef BUILDING_ROS2\n'
         '#include "robodog_livox_session/device_metadata_registry.hpp"\n#endif\n',
         "Lds include")
    edit(lh, "  void PushLidarData(PointPacket* lidar_data, const uint8_t index, const uint64_t base_time);",
         "  void PushLidarData(PointPacket* lidar_data, const uint8_t index, const uint64_t base_time,\n"
         "      const robodog_livox_session::SampleAssociation& association);",
         "Lds public push declaration")
    edit(lh, "  void RequestExit();\n",
         "  void RequestExit();\n#ifdef BUILDING_ROS2\n"
         "  bool CaptureSampleAssociation(uint32_t handle, robodog_livox_session::SampleAssociation& output);\n"
         "#endif\n", "capture declaration")
    edit(lh,
         "  volatile bool request_exit_;\n};",
         "  volatile bool request_exit_;\n"
         "#ifdef BUILDING_ROS2\n"
         "  robodog_livox_session::DeviceMetadataRegistry metadata_registry_;\n"
         "  robodog_livox_session::SampleAssociationTracker association_tracker_{metadata_registry_};\n"
         "#endif\n};", "Lds members")
    lc=d/"src/lds.cpp"
    edit(lc, "void Lds::RequestExit() {",
         "#ifdef BUILDING_ROS2\nbool Lds::CaptureSampleAssociation(\n"
         "    uint32_t handle, robodog_livox_session::SampleAssociation& output) {\n"
         "  metadata_registry_.observe_device(handle);\n"
         "  const auto result = association_tracker_.capture(handle, output);\n"
         "  return result.accepted && !output.sample_admission_allowed;\n"
         "}\n#endif\n\nvoid Lds::RequestExit() {", "capture implementation")
    edit(lc,
         "  LidarDevice *p_lidar = &lidars_[index];\n"
         "  LidarImuDataQueue* imu_queue = &p_lidar->imu_data;\n"
         "  imu_queue->Push(imu_data);",
         "  robodog_livox_session::SampleAssociation association;\n"
         "#ifdef BUILDING_ROS2\n"
         "  if (!CaptureSampleAssociation(imu_data->handle, association)) return;\n"
         "#else\n  association.handle = imu_data->handle;\n#endif\n"
         "  imu_data->association = association;\n\n"
         "  LidarDevice *p_lidar = &lidars_[index];\n"
         "  LidarImuDataQueue* imu_queue = &p_lidar->imu_data;\n"
         "  imu_queue->Push(imu_data);", "IMU ingress")
    old="    PushLidarData(&lidar_point, index, base_time);"
    new=("    robodog_livox_session::SampleAssociation association;\n"
         "#ifdef BUILDING_ROS2\n"
         "    if (!CaptureSampleAssociation(lidar_point.handle, association)) continue;\n"
         "#else\n    association.handle = lidar_point.handle;\n#endif\n"
         "    PushLidarData(&lidar_point, index, base_time, association);")
    edit(lc, old, new, "point ingress", count=2)
    edit(lc,
         "void Lds::PushLidarData(PointPacket* lidar_data, const uint8_t index, const uint64_t base_time) {",
         "void Lds::PushLidarData(PointPacket* lidar_data, const uint8_t index,\n"
         "                          const uint64_t base_time,\n"
         "                          const robodog_livox_session::SampleAssociation& association) {",
         "public push signature")
    edit(lc,
         "  QueuePushAny(queue, (uint8_t *)lidar_data, base_time);",
         "  QueuePushAny(queue, (uint8_t *)lidar_data, base_time, association);",
         "queue call")

    cm=d/"CMakeLists.txt"
    edit(cm, "    src/livox_ros_driver2.cpp\n    src/lddc.cpp",
         "    src/livox_ros_driver2.cpp\n"
         "    src/robodog_livox_session/internal_info_parser.cpp\n"
         "    src/robodog_livox_session/device_metadata_registry.cpp\n"
         "    src/robodog_livox_session/sample_association.cpp\n"
         "    src/lddc.cpp", "ROS2 sources")
    edit(cm, "  target_include_directories(" + chr(36) + "{PROJECT_NAME} PRIVATE " + chr(36) + "{livox_sdk_INCLUDE_DIRS})",
         "  target_compile_features(" + chr(36) + "{PROJECT_NAME} PUBLIC cxx_std_17)\n"
         "  target_include_directories(" + chr(36) + "{PROJECT_NAME} PRIVATE " + chr(36) + "{livox_sdk_INCLUDE_DIRS})",
         "ROS2 C++ standard")
    edit(cm, "    " + chr(36) + "{LIVOX_INTERFACES_INCLUDE_DIRECTORIES}   # for custom msgs\n    3rdparty",
         "    " + chr(36) + "{LIVOX_INTERFACES_INCLUDE_DIRECTORIES}   # for custom msgs\n"
         "    src/robodog_livox_session/include\n    3rdparty", "ROS2 includes")
    normalize_livox_association_edits(d)
    subprocess.run([
        "git", "-c",
        "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
        "-C", str(d), "diff", "--check"
    ], check=True)
    print("Association capture and queue propagation applied to isolated pinned driver.")
    print("Unknown metadata is diagnostic only; sample_admission_allowed remains false.")
    print("No ROS companion topic, SDK query callback, reboot epoch, or Point-LIO re-arm is added.")
    return 0

if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
