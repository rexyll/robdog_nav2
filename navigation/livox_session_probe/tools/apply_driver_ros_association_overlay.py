#!/usr/bin/env python3
"""Add ROS 2 companion SampleAssociation topics to a pinned, base-overlaid Livox Driver2 checkout."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
MARKER = "ROBO_DOG_SAMPLE_ASSOCIATION_ROS_OVERLAY"


def read_text(path: pathlib.Path):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"bare CR line ending: {path}")
    newline = "\r\n" if crlf else "\n"
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), newline


def write_text(path: pathlib.Path, value: str, newline: str):
    path.write_bytes(value.replace("\n", newline).encode("utf-8"))


def edit(path: pathlib.Path, old: str, new: str, label: str, count: int = 1):
    source, newline = read_text(path)
    if new in source:
        return
    found = source.count(old)
    if found != count:
        raise RuntimeError(
            f"{label}: expected {count} anchor(s), found {found} in {path}"
        )
    write_text(path, source.replace(old, new), newline)


def require(path: pathlib.Path, needles, label: str):
    source, _ = read_text(path)
    missing = [needle for needle in needles if needle not in source]
    if missing:
        raise RuntimeError(f"{label}: missing required source anchors: {missing}")


def repair_ros2_package_manifest(root: pathlib.Path):
    """Place package-format-3 dependency tags before member_of_group/export."""
    manifest = root / "package_ROS2.xml"
    member = "  <member_of_group>rosidl_interface_packages</member_of_group>\n"
    relocated = (
        "  <depend>apr</depend>\n\n"
        "  <test_depend>ament_cmake_gtest</test_depend>\n\n"
        "  <member_of_group>rosidl_interface_packages</member_of_group>\n\n"
        "  <export>"
    )
    source, newline = read_text(manifest)
    if source.count(member) > 1:
        raise RuntimeError("package_ROS2.xml has duplicate member_of_group elements")
    # Preserve the already-canonical block on repeat runs. Removing only the
    # member line would leave extra blank lines and destroy the insertion anchor.
    if relocated not in source:
        if member in source:
            source = source.replace(member, "", 1)
        anchor = "  <depend>apr</depend>\n\n  <export>"
        if source.count(anchor) != 1:
            raise RuntimeError("cannot locate package_ROS2.xml dependency/export boundary")
        source = source.replace(anchor, relocated, 1)
    write_text(manifest, source, newline)
    package = ET.parse(manifest).getroot()
    children = list(package)
    groups = [i for i, child in enumerate(children) if child.tag == "member_of_group"]
    exports = [i for i, child in enumerate(children) if child.tag == "export"]
    dependency_tags = {"buildtool_depend", "build_depend", "build_export_depend",
                       "exec_depend", "depend", "test_depend", "doc_depend",
                       "conflict_depend", "replace_depend", "group_depend"}
    dependencies = [i for i, child in enumerate(children) if child.tag in dependency_tags]
    if (len(groups) != 1 or len(exports) != 1 or
            max(dependencies, default=-1) >= groups[0] or groups[0] >= exports[0]):
        raise RuntimeError("package_ROS2.xml dependency/member_of_group/export order is invalid")


def apply_project_owned_source_hygiene(root: pathlib.Path):
    """Apply the ROS Jazzy copyright template and formatter to owned C++ files."""
    relative_paths = [
        "src/robodog_livox_session/device_metadata_registry.cpp",
        "src/robodog_livox_session/internal_info_parser.cpp",
        "src/robodog_livox_session/sample_association.cpp",
        "src/robodog_livox_session/include/robodog_livox_session/device_discovery_queue.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/device_metadata_registry.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/internal_info_parser.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/sample_association.hpp",
        "test/test_livox_ros_association_publishers.cpp",
    ]
    paths = [root / relative for relative in relative_paths]
    for path in paths:
        if not path.is_file():
            raise RuntimeError(f"expected project-owned source file is missing: {path}")

    # Jazzy's ament_copyright predates SPDX-only license recognition. Use its
    # canonical MIT template instead of emitting an SPDX-only marker it reports
    # as license=<unknown>. The project-owned source declares MIT explicitly.
    subprocess.run(
        ["ament_copyright", "--add-missing",
         "RobDog Navigation Project contributors", "mit",
         *[str(path) for path in paths]],
        check=True,
    )
    # ament_uncrustify --reformat returns non-zero when it reports that
    # files needed formatting, even though it has rewritten them. Treat that
    # status as diagnostic and make the subsequent check-mode run authoritative.
    subprocess.run(
        ["ament_uncrustify", "--reformat", *[str(path) for path in paths]],
        check=False,
    )
    subprocess.run(
        ["ament_uncrustify", *[str(path) for path in paths]],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    root = args.driver_root.resolve()

    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"Refusing Driver HEAD {head}; required {PIN}")

    test_source = pathlib.Path(__file__).resolve().parents[1] / "tests/test_livox_ros_association_publishers.cpp"
    test_destination = root / "test/test_livox_ros_association_publishers.cpp"
    if not test_source.is_file():
        raise RuntimeError(f"publisher-path test source is missing: {test_source}")
    test_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_source, test_destination)

    repair_ros2_package_manifest(root)
    apply_project_owned_source_hygiene(root)

    # This overlay is deliberately composable: it must follow the base
    # sample-association overlay, which adds immutable association records to
    # StoragePacket and ImuData and preserves them through both queues.
    require(root / "src/comm/comm.h", [
        "robodog_livox_session/sample_association.hpp",
        "robodog_livox_session::SampleAssociation association;",
    ], "base point association overlay")
    require(root / "src/comm/lidar_imu_data_queue.h", [
        "robodog_livox_session/sample_association.hpp",
        "robodog_livox_session::SampleAssociation association;",
    ], "base IMU association overlay")
    require(root / "src/comm/lidar_imu_data_queue.cpp", [
        "data.association = imu_data->association;",
    ], "base IMU queue propagation")
    require(root / "src/comm/ldq.cpp", [
        "queue->storage_packet[wr_idx].association = association;",
        "storage_packet->association = queue->storage_packet[rd_idx].association;",
    ], "base point queue push/pop propagation")
    require(root / "src/lds.cpp", [
        "CaptureSampleAssociation(imu_data->handle, association)",
        "CaptureSampleAssociation(lidar_point.handle, association)",
    ], "base ingress capture")

    cmake = root / "CMakeLists.txt"
    # Jazzy/Humble expose generated headers through the linked typesupport target.
    # The legacy include-directory variable is only populated by the non-Jazzy branch;
    # initialize it so the unconditional target_include_directories() below never
    # receives a NOTFOUND value on Jazzy.
    edit(cmake,
         '    target_link_libraries(${PROJECT_NAME} "${cpp_typesupport_target}")',
         '    target_link_libraries(${PROJECT_NAME} "${cpp_typesupport_target}")\n    set(LIVOX_INTERFACES_INCLUDE_DIRECTORIES "")',
         "Jazzy/Humble generated interface include directory")

    edit(cmake,
         '    "msg/CustomMsg.msg"\n    DEPENDENCIES builtin_interfaces std_msgs',
         '    "msg/CustomMsg.msg"\n    "msg/SampleAssociation.msg"\n    DEPENDENCIES builtin_interfaces std_msgs',
         "ROS 2 interface registration")

    msg = root / "msg/SampleAssociation.msg"
    if not msg.exists():
        msg.write_text(
            "# Diagnostic association for one published point-cloud packet or IMU sample.\n"
            "# Header is copied from the exact associated data message.\n"
            "std_msgs/Header header\n"
            "\n"
            "# SDK-local handle; not a serial number or reboot epoch.\n"
            "uint32 handle\n"
            "# Correlates an asynchronous metadata query only.\n"
            "uint64 metadata_request_generation\n"
            "# Process-local ingress ordering key shared by point-cloud and IMU.\n"
            "uint64 ingress_sequence\n"
            "\n"
            "# Stable wire values. Do not serialize the C++ enum ordinal implicitly.\n"
            "uint8 METADATA_UNKNOWN=0\n"
            "uint8 METADATA_QUERY_PENDING=1\n"
            "uint8 METADATA_VALIDATED=2\n"
            "uint8 METADATA_FAULTED=3\n"
            "uint8 metadata_state\n"
            "\n"
            "# Immutable diagnostic snapshot captured at sample ingress.\n"
            "string serial_number\n"
            "uint32 powerup_count\n"
            "uint8 time_sync_type\n"
            "bool metadata_validated\n"
            "# Reserved fail-closed invariant; always false in this component.\n"
            "bool sample_admission_allowed\n",
            encoding="utf-8",
        )
    else:
        require(msg, [
            "uint8 METADATA_UNKNOWN=0",
            "uint8 METADATA_QUERY_PENDING=1",
            "uint8 METADATA_VALIDATED=2",
            "uint8 METADATA_FAULTED=3",
            "uint64 ingress_sequence",
            "bool sample_admission_allowed",
        ], "existing SampleAssociation.msg")

    ros_headers = root / "src/include/ros2_headers.h"
    edit(ros_headers,
         '#include "livox_ros_driver2/msg/custom_msg.hpp"',
         '#include "livox_ros_driver2/msg/custom_msg.hpp"\n'
         '#include "livox_ros_driver2/msg/sample_association.hpp"',
         "generated ROS message include")

    lddc_h = root / "src/lddc.h"
    # Upgrade both a fresh upstream header and verify19's already-applied
    # legacy fixture-friend edit. Friendship is not inherited by TEST_F classes,
    # so the test access shim itself must be the friend.
    lddc_header, lddc_header_eol = read_text(lddc_h)
    legacy_friend = (
        "class Lddc final {\n"
        "  friend class LddcRosPublishTest;\n"
        " public:"
    )
    shim_friend = (
        "class Lddc final {\n"
        "  friend class LddcRosPublishTestAccess;\n"
        " public:"
    )
    upstream_class = "class Lddc final {\n public:"
    if shim_friend not in lddc_header:
        if legacy_friend in lddc_header:
            lddc_header = lddc_header.replace(legacy_friend, shim_friend, 1)
        elif upstream_class in lddc_header:
            lddc_header = lddc_header.replace(upstream_class, shim_friend, 1)
        else:
            raise RuntimeError("cannot locate Lddc class/friend insertion anchor")
        write_text(lddc_h, lddc_header, lddc_header_eol)
    edit(lddc_h,
         "using ImuMsg = sensor_msgs::msg::Imu;\n#endif",
         "using ImuMsg = sensor_msgs::msg::Imu;\n"
         "using SampleAssociationMsg = livox_ros_driver2::msg::SampleAssociation;\n#endif",
         "ROS 2 association message alias")
    edit(lddc_h,
         "void PublishPointcloud2Data(const uint8_t index, uint64_t timestamp, const PointCloud2& cloud);",
         "void PublishPointcloud2Data(const uint8_t index, uint64_t timestamp, const PointCloud2& cloud, uint32_t expected_handle,\n"
         "      const robodog_livox_session::SampleAssociation& association);",
         "PointCloud2 publish signature")
    edit(lddc_h,
         "void PublishCustomPointData(const CustomMsg& livox_msg, const uint8_t index);",
         "void PublishCustomPointData(const CustomMsg& livox_msg, const uint8_t index, uint32_t expected_handle,\n"
         "      const robodog_livox_session::SampleAssociation& association);",
         "CustomMsg publish signature")
    edit(lddc_h,
         "  PublisherPtr CreatePublisher(uint8_t msg_type, std::string &topic_name, uint32_t queue_size);\n#endif",
         "  PublisherPtr CreatePublisher(uint8_t msg_type, std::string &topic_name, uint32_t queue_size);\n"
         "  PublisherPtr CreateAssociationPublisher(std::string &topic_name, uint32_t queue_size);\n"
         "  PublisherPtr GetCurrentLidarAssociationPublisher(uint8_t index);\n"
         "  PublisherPtr GetCurrentImuAssociationPublisher(uint8_t index);\n"
         "  bool ValidateSampleAssociation(\n"
         "      const robodog_livox_session::SampleAssociation& association,\n"
         "      uint32_t expected_handle) const;\n"
         "  SampleAssociationMsg MakeSampleAssociationMsg(\n"
         "      const robodog_livox_session::SampleAssociation& association,\n"
         "      const std_msgs::msg::Header& header) const;\n"
         "  void PublishSampleAssociation(\n"
         "      const robodog_livox_session::SampleAssociation& association,\n"
         "      const std_msgs::msg::Header& header, bool imu, uint8_t index);\n#endif",
         "ROS 2 association publisher declarations")
    edit(lddc_h,
         "  PublisherPtr private_imu_pub_[kMaxSourceLidar];\n  PublisherPtr global_imu_pub_;\n#endif",
         "  PublisherPtr private_imu_pub_[kMaxSourceLidar];\n"
         "  PublisherPtr global_imu_pub_;\n"
         "  PublisherPtr private_lidar_association_pub_[kMaxSourceLidar];\n"
         "  PublisherPtr global_lidar_association_pub_;\n"
         "  PublisherPtr private_imu_association_pub_[kMaxSourceLidar];\n"
         "  PublisherPtr global_imu_association_pub_;\n#endif",
         "ROS 2 association publisher storage")

    edit(lddc_h,
         "  void SetRosNode(livox_ros::DriverNode *node) { cur_node_ = node; }",
         "#ifdef BUILDING_ROS2\n  void SetRosNode(rclcpp::Node *node) { cur_node_ = node; }\n#else\n"
         "  void SetRosNode(livox_ros::DriverNode *node) { cur_node_ = node; }\n#endif",
         "ROS 2 plain-node test seam")
    edit(lddc_h,
         "  livox_ros::DriverNode *cur_node_;",
         "#ifdef BUILDING_ROS2\n  rclcpp::Node *cur_node_;\n#else\n  livox_ros::DriverNode *cur_node_;\n#endif",
         "ROS 2 node pointer type")
    edit(lddc_h,
         "#endif\n};\n\n}  // namespace livox_ros",
         "#endif\n};\n\n#ifdef BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE\n"
         "class LddcRosPublishTestAccess final {\n public:\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static PublisherPtr GetCurrentPublisher(Lddc& lddc, uint8_t index);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static PublisherPtr GetCurrentLidarAssociationPublisher(Lddc& lddc, uint8_t index);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static PublisherPtr GetCurrentImuPublisher(Lddc& lddc, uint8_t index);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static PublisherPtr GetCurrentImuAssociationPublisher(Lddc& lddc, uint8_t index);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static void PublishPointcloud2Data(\n"
         "      Lddc& lddc, uint8_t index, uint64_t timestamp, const PointCloud2& cloud,\n"
         "      uint32_t expected_handle,\n"
         "      const robodog_livox_session::SampleAssociation& association);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static void PublishCustomPointData(\n"
         "      Lddc& lddc, const CustomMsg& message, uint8_t index,\n"
         "      uint32_t expected_handle,\n"
         "      const robodog_livox_session::SampleAssociation& association);\n"
         "  __attribute__((visibility(\"default\")))\n"
         "  static void PublishImuData(Lddc& lddc, LidarImuDataQueue& queue, uint8_t index);\n"
         "};\n#endif\n\n}  // namespace livox_ros",
         "exported ROS association test bridge declarations")


    lddc_cpp = root / "src/lddc.cpp"
    # The formatter may canonicalize this include block after the first run.
    # On repeat runs, use the overlay marker plus required headers as the
    # idempotency contract instead of depending on byte-for-byte include order.
    lddc_source, _ = read_text(lddc_cpp)
    if MARKER in lddc_source:
        require(lddc_cpp, [
            "#include <memory>",
            "#include <string>",
            "#include <utility>",
            "#include <vector>",
            '#include "comm/comm.h"',
            '#include "comm/ldq.h"',
            '#include "driver_node.h"',
            '#include "include/ros_headers.h"',
            '#include "lds_lidar.h"',
        ], "ROS 2 association include dependencies on repeat")
    else:
        edit(lddc_cpp,
             '#include "lddc.h"\n#include "comm/ldq.h"\n#include "comm/comm.h"\n\n'
             "#include <inttypes.h>\n#include <iostream>\n#include <iomanip>\n"
             "#include <math.h>\n#include <stdint.h>\n\n"
             '#include "include/ros_headers.h"\n\n'
             '#include "driver_node.h"\n#include "lds_lidar.h"\n',
             '#include "lddc.h"\n\n'
             "#include <inttypes.h>\n#include <math.h>\n#include <stdint.h>\n\n"
             "#include <iomanip>\n#include <iostream>\n#include <memory>\n"
             "#include <string>\n#include <utility>\n#include <vector>\n\n"
             '#include "comm/comm.h"\n#include "comm/ldq.h"\n'
             '#include "driver_node.h"\n#include "include/ros_headers.h"\n'
             '#include "lds_lidar.h"\n',
             "ROS 2 association include order and direct standard-library dependencies")
    edit(lddc_cpp,
         "      frame_id_(frame_id) {\n  publish_period_ns_ = kNsPerSecond / publish_frq_;\n  lds_ = nullptr;\n#if 0",
         "      frame_id_(frame_id) {\n  publish_period_ns_ = kNsPerSecond / publish_frq_;\n  lds_ = nullptr;\n  cur_node_ = nullptr;\n#if 0",
         "ROS 2 Lddc node initialization")
    edit(lddc_cpp,
         "PublishPointcloud2Data(index, timestamp, cloud);",
         "PublishPointcloud2Data(index, timestamp, cloud, pkg.handle, pkg.association);",
         "PointCloud2 association propagation")
    edit(lddc_cpp,
         "PublishCustomPointData(livox_msg, index);",
         "PublishCustomPointData(livox_msg, index, pkg.handle, pkg.association);",
         "CustomMsg association propagation")
    edit(lddc_cpp,
         "void Lddc::PublishPointcloud2Data(const uint8_t index, const uint64_t timestamp, const PointCloud2& cloud) {",
         "void Lddc::PublishPointcloud2Data(const uint8_t index, const uint64_t timestamp, const PointCloud2& cloud, uint32_t expected_handle,\n"
         "    const robodog_livox_session::SampleAssociation& association) {",
         "PointCloud2 publish implementation signature")
    pointcloud2_old = (
        "Publisher<PointCloud2>::SharedPtr publisher_ptr =\n"
        "    std::dynamic_pointer_cast<Publisher<PointCloud2>>(GetCurrentPublisher(index));\n"
        "#endif\n\n"
        "  if (kOutputToRos == output_type_) {\n"
        "    publisher_ptr->publish(cloud);\n"
        "  } else {"
    )
    pointcloud2_new = (
        "Publisher<PointCloud2>::SharedPtr publisher_ptr =\n"
        "    std::dynamic_pointer_cast<Publisher<PointCloud2>>(GetCurrentPublisher(index));\n"
        "#endif\n\n"
        "  if (kOutputToRos == output_type_) {\n#ifdef BUILDING_ROS2\n"
        "    auto association_publisher = std::dynamic_pointer_cast<Publisher<SampleAssociationMsg>>(\n"
        "        GetCurrentLidarAssociationPublisher(index));\n"
        "    if (!publisher_ptr || !association_publisher ||\n"
        "        !ValidateSampleAssociation(association, expected_handle)) {\n"
        "      DRIVER_WARN(*cur_node_, \"Drop PointCloud2 sample with invalid association\");\n"
        "      return;\n    }\n#endif\n"
        "    publisher_ptr->publish(cloud);\n#ifdef BUILDING_ROS2\n"
        "    PublishSampleAssociation(association, cloud.header, false, index);\n#endif\n"
        "  } else {"
    )
    edit(lddc_cpp, pointcloud2_old, pointcloud2_new,
         "PointCloud2 fail-closed companion publication")

    edit(lddc_cpp,
         "void Lddc::PublishCustomPointData(const CustomMsg& livox_msg, const uint8_t index) {",
         "void Lddc::PublishCustomPointData(const CustomMsg& livox_msg, const uint8_t index, uint32_t expected_handle,\n"
         "    const robodog_livox_session::SampleAssociation& association) {",
         "CustomMsg publish implementation signature")
    custom_old = (
        "Publisher<CustomMsg>::SharedPtr publisher_ptr = std::dynamic_pointer_cast<Publisher<CustomMsg>>(GetCurrentPublisher(index));\n"
        "#endif\n\n"
        "  if (kOutputToRos == output_type_) {\n"
        "    publisher_ptr->publish(livox_msg);\n"
        "  } else {"
    )
    custom_new = (
        "Publisher<CustomMsg>::SharedPtr publisher_ptr = std::dynamic_pointer_cast<Publisher<CustomMsg>>(GetCurrentPublisher(index));\n"
        "#endif\n\n"
        "  if (kOutputToRos == output_type_) {\n#ifdef BUILDING_ROS2\n"
        "    auto association_publisher = std::dynamic_pointer_cast<Publisher<SampleAssociationMsg>>(\n"
        "        GetCurrentLidarAssociationPublisher(index));\n"
        "    if (!publisher_ptr || !association_publisher ||\n"
        "        !ValidateSampleAssociation(association, expected_handle)) {\n"
        "      DRIVER_WARN(*cur_node_, \"Drop CustomMsg sample with invalid association\");\n"
        "      return;\n    }\n#endif\n"
        "    publisher_ptr->publish(livox_msg);\n#ifdef BUILDING_ROS2\n"
        "    PublishSampleAssociation(association, livox_msg.header, false, index);\n#endif\n"
        "  } else {"
    )
    edit(lddc_cpp, custom_old, custom_new,
         "CustomMsg fail-closed companion publication")

    edit(lddc_cpp,
         "  if (kOutputToRos == output_type_) {\n    publisher_ptr->publish(imu_msg);\n  } else {",
         "  if (kOutputToRos == output_type_) {\n#ifdef BUILDING_ROS2\n"
         "    auto association_publisher = std::dynamic_pointer_cast<Publisher<SampleAssociationMsg>>(\n"
         "        GetCurrentImuAssociationPublisher(index));\n"
         "    if (!publisher_ptr || !association_publisher ||\n"
         "        !ValidateSampleAssociation(imu_data.association, imu_data.handle)) {\n"
         "      DRIVER_WARN(*cur_node_, \"Drop IMU sample with invalid association\");\n"
         "      return;\n    }\n#else\n"
         "    if (!publisher_ptr) return;\n#endif\n"
         "    publisher_ptr->publish(imu_msg);\n#ifdef BUILDING_ROS2\n"
         "    PublishSampleAssociation(imu_data.association, imu_msg.header, true, index);\n#endif\n"
         "  } else {",
         "IMU ROS-only fail-closed companion publication")

    # Add the stable wire mapping and publisher construction immediately after
    # the existing ROS 2 data-publisher factory.
    anchor = "#endif\n\n#ifdef BUILDING_ROS1\nPublisherPtr Lddc::GetCurrentPublisher(uint8_t index) {"
    insert = """#endif

#ifdef BUILDING_ROS2
bool Lddc::ValidateSampleAssociation(
    const robodog_livox_session::SampleAssociation& association,
    uint32_t expected_handle) const {
  using robodog_livox_session::MetadataState;
  if (association.handle != expected_handle || association.ingress_sequence == 0 ||
      association.sample_admission_allowed) {
    return false;
  }
  switch (association.metadata_state) {
    case MetadataState::Unknown:
    case MetadataState::Faulted:
      return !association.metadata_validated;
    case MetadataState::QueryPending:
      return !association.metadata_validated &&
             association.metadata_request_generation != 0;
    case MetadataState::MetadataValidated:
      return association.metadata_validated &&
             association.metadata_request_generation != 0;
    default:
      return false;
  }
}

SampleAssociationMsg Lddc::MakeSampleAssociationMsg(
    const robodog_livox_session::SampleAssociation& association,
    const std_msgs::msg::Header& header) const {
  SampleAssociationMsg message;
  message.header = header;
  message.handle = association.handle;
  message.metadata_request_generation = association.metadata_request_generation;
  message.ingress_sequence = association.ingress_sequence;
  switch (association.metadata_state) {
    case robodog_livox_session::MetadataState::Unknown:
      message.metadata_state = SampleAssociationMsg::METADATA_UNKNOWN;
      break;
    case robodog_livox_session::MetadataState::QueryPending:
      message.metadata_state = SampleAssociationMsg::METADATA_QUERY_PENDING;
      break;
    case robodog_livox_session::MetadataState::MetadataValidated:
      message.metadata_state = SampleAssociationMsg::METADATA_VALIDATED;
      break;
    case robodog_livox_session::MetadataState::Faulted:
      message.metadata_state = SampleAssociationMsg::METADATA_FAULTED;
      break;
    default:
      message.metadata_state = SampleAssociationMsg::METADATA_FAULTED;
      message.metadata_validated = false;
      message.sample_admission_allowed = false;
      return message;
  }
  message.serial_number = association.serial_number;
  message.powerup_count = association.powerup_count;
  message.time_sync_type = association.time_sync_type;
  message.metadata_validated = association.metadata_validated;
  message.sample_admission_allowed = false;
  return message;
}

PublisherPtr Lddc::CreateAssociationPublisher(
    std::string &topic_name, uint32_t queue_size) {
  DRIVER_INFO(*cur_node_, "%s publish diagnostic SampleAssociation", topic_name.c_str());
  return cur_node_->create_publisher<SampleAssociationMsg>(topic_name, queue_size);
}

void Lddc::PublishSampleAssociation(
    const robodog_livox_session::SampleAssociation& association,
    const std_msgs::msg::Header& header, bool imu, uint8_t index) {
  if (!ValidateSampleAssociation(association, association.handle)) return;
  PublisherPtr base = imu ? GetCurrentImuAssociationPublisher(index)
                          : GetCurrentLidarAssociationPublisher(index);
  auto publisher = std::dynamic_pointer_cast<Publisher<SampleAssociationMsg>>(base);
  if (!publisher) {
    DRIVER_WARN(*cur_node_, "No SampleAssociation publisher for source index %u", index);
    return;
  }
  publisher->publish(MakeSampleAssociationMsg(association, header));
}

PublisherPtr Lddc::GetCurrentLidarAssociationPublisher(uint8_t index) {
  uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    if (!private_lidar_association_pub_[index]) {
      char name_str[64];
      memset(name_str, 0, sizeof(name_str));
      std::string ip_string = IpNumToString(lds_->lidars_[index].handle);
      snprintf(name_str, sizeof(name_str), "livox/lidar_%s_association",
          ReplacePeriodByUnderline(ip_string).c_str());
      std::string topic_name(name_str);
      queue_size *= 2;
      private_lidar_association_pub_[index] =
          CreateAssociationPublisher(topic_name, queue_size);
    }
    return private_lidar_association_pub_[index];
  }
  if (!global_lidar_association_pub_) {
    std::string topic_name("livox/lidar_association");
    queue_size *= 8;
    global_lidar_association_pub_ =
        CreateAssociationPublisher(topic_name, queue_size);
  }
  return global_lidar_association_pub_;
}

PublisherPtr Lddc::GetCurrentImuAssociationPublisher(uint8_t index) {
  uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    if (!private_imu_association_pub_[index]) {
      char name_str[64];
      memset(name_str, 0, sizeof(name_str));
      std::string ip_string = IpNumToString(lds_->lidars_[index].handle);
      snprintf(name_str, sizeof(name_str), "livox/imu_%s_association",
          ReplacePeriodByUnderline(ip_string).c_str());
      std::string topic_name(name_str);
      queue_size *= 2;
      private_imu_association_pub_[index] =
          CreateAssociationPublisher(topic_name, queue_size);
    }
    return private_imu_association_pub_[index];
  }
  if (!global_imu_association_pub_) {
    std::string topic_name("livox/imu_association");
    queue_size *= 8;
    global_imu_association_pub_ =
        CreateAssociationPublisher(topic_name, queue_size);
  }
  return global_imu_association_pub_;
}
#endif

#ifdef BUILDING_ROS1
PublisherPtr Lddc::GetCurrentPublisher(uint8_t index) {"""
    edit(lddc_cpp, anchor, insert, "ROS 2 association publisher implementations")
    edit(lddc_cpp,
         "#endif\n\nvoid Lddc::CreateBagFile(const std::string &file_name) {",
         "#endif\n\n#if defined(BUILDING_ROS2) && defined(BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE)\n"
         "PublisherPtr LddcRosPublishTestAccess::GetCurrentPublisher(\n"
         "    Lddc& lddc, uint8_t index) {\n"
         "  return lddc.GetCurrentPublisher(index);\n}\n"
         "PublisherPtr LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(\n"
         "    Lddc& lddc, uint8_t index) {\n"
         "  return lddc.GetCurrentLidarAssociationPublisher(index);\n}\n"
         "PublisherPtr LddcRosPublishTestAccess::GetCurrentImuPublisher(\n"
         "    Lddc& lddc, uint8_t index) {\n"
         "  return lddc.GetCurrentImuPublisher(index);\n}\n"
         "PublisherPtr LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(\n"
         "    Lddc& lddc, uint8_t index) {\n"
         "  return lddc.GetCurrentImuAssociationPublisher(index);\n}\n"
         "void LddcRosPublishTestAccess::PublishPointcloud2Data(\n"
         "    Lddc& lddc, uint8_t index, uint64_t timestamp, const PointCloud2& cloud,\n"
         "    uint32_t expected_handle,\n"
         "    const robodog_livox_session::SampleAssociation& association) {\n"
         "  lddc.PublishPointcloud2Data(index, timestamp, cloud, expected_handle, association);\n"
         "}\n"
         "void LddcRosPublishTestAccess::PublishCustomPointData(\n"
         "    Lddc& lddc, const CustomMsg& message, uint8_t index,\n"
         "    uint32_t expected_handle,\n"
         "    const robodog_livox_session::SampleAssociation& association) {\n"
         "  lddc.PublishCustomPointData(message, index, expected_handle, association);\n"
         "}\n"
         "void LddcRosPublishTestAccess::PublishImuData(\n"
         "    Lddc& lddc, LidarImuDataQueue& queue, uint8_t index) {\n"
         "  lddc.PublishImuData(queue, index);\n"
         "}\n"
         "#endif\n\nvoid Lddc::CreateBagFile(const std::string &file_name) {",
         "exported ROS association test bridge implementations")


    test_cmake_anchor = "  if(BUILD_TESTING)\n    find_package(ament_lint_auto REQUIRED)"

    test_cmake_block = (
        "  if(BUILD_TESTING)\n"
        "    find_package(ament_cmake_gtest REQUIRED)\n"
        "    ament_add_gtest(livox_ros_association_publishers_test\n"
        "      test/test_livox_ros_association_publishers.cpp)\n"
        "    if(TARGET livox_ros_association_publishers_test)\n"
        "      add_dependencies(livox_ros_association_publishers_test ${LIVOX_INTERFACES})\n"
        "      target_link_libraries(livox_ros_association_publishers_test ${PROJECT_NAME} \"${cpp_typesupport_target}\")\n"
        "      ament_target_dependencies(livox_ros_association_publishers_test rclcpp sensor_msgs std_msgs)\n"
        "    endif()\n"
        "    find_package(ament_lint_auto REQUIRED)"
    )
    cmake_source, cmake_eol = read_text(cmake)
    if "ament_add_gtest(livox_ros_association_publishers_test" not in cmake_source:
        if cmake_source.count(test_cmake_anchor) != 1:
            raise RuntimeError("BUILD_TESTING gtest insertion anchor is not unique")
        cmake_source = cmake_source.replace(test_cmake_anchor, test_cmake_block, 1)
        write_text(cmake, cmake_source, cmake_eol)
    # Install the bridge definition before checking the complete CMake
    # contract. The previous order checked this anchor before inserting it,
    # causing a fresh first run to fail and leaving repeat runs incomplete.
    edit(cmake,
         "    find_package(ament_cmake_gtest REQUIRED)\n    ament_add_gtest(livox_ros_association_publishers_test",
         "    find_package(ament_cmake_gtest REQUIRED)\n"
         "    target_compile_definitions(${PROJECT_NAME} PUBLIC BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE=1)\n"
         "    ament_add_gtest(livox_ros_association_publishers_test",
         "ROS association test bridge compile definition")

    require(cmake, [
        "ament_add_gtest(livox_ros_association_publishers_test",
        "target_compile_definitions(${PROJECT_NAME} PUBLIC BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE=1)",
        'target_link_libraries(livox_ros_association_publishers_test ${PROJECT_NAME} "${cpp_typesupport_target}")',
    ], "ROS association publisher GTest CMake registration")

    # The association record is captured at ingress and copied by the IMU
    # queue. Verify that no accidental recapture or timestamp-based join was
    # introduced into the ROS publication path.
    require(lddc_h, [
        "SampleAssociationMsg",
        "ValidateSampleAssociation",
        "private_lidar_association_pub_",
        "private_imu_association_pub_",
    ], "Lddc declarations")
    require(lddc_h, [
        "friend class LddcRosPublishTestAccess;",
        "rclcpp::Node *cur_node_;",
        "SampleAssociationMsg",
        "ValidateSampleAssociation",
        "private_lidar_association_pub_",
        "private_imu_association_pub_",
    ], "Lddc ROS 2 declarations")
    require(lddc_h, [
        "class LddcRosPublishTestAccess final",
        "visibility(\"default\")",
        "static void PublishImuData(Lddc& lddc, LidarImuDataQueue& queue",
    ], "exported publisher test bridge declarations")
    require(lddc_cpp, [
        "LddcRosPublishTestAccess::GetCurrentPublisher",
        "LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher",
        "LddcRosPublishTestAccess::GetCurrentImuPublisher",
        "LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher",
        "LddcRosPublishTestAccess::PublishPointcloud2Data",
        "LddcRosPublishTestAccess::PublishCustomPointData",
        "LddcRosPublishTestAccess::PublishImuData",
        "PublishSampleAssociation(association, cloud.header, false, index)",
        "PublishSampleAssociation(association, livox_msg.header, false, index)",
        "PublishSampleAssociation(imu_data.association, imu_msg.header, true, index)",
        "if (kOutputToRos == output_type_) {\n#ifdef BUILDING_ROS2\n    auto association_publisher",
        "association.ingress_sequence == 0",
        "association.sample_admission_allowed",
        "SampleAssociationMsg::METADATA_UNKNOWN",
        "SampleAssociationMsg::METADATA_QUERY_PENDING",
        "SampleAssociationMsg::METADATA_VALIDATED",
        "SampleAssociationMsg::METADATA_FAULTED",
        '"livox/lidar_association"',
        '"livox/imu_association"',
        '"livox/lidar_%s_association"',
        '"livox/imu_%s_association"',
    ], "ROS 2 association implementation")

    package_root = ET.parse(root / "package_ROS2.xml").getroot()
    if package_root.attrib.get("format") != "3":
        raise RuntimeError("ROS 2 package manifest must use package format 3")
    if "member_of_group" not in [child.tag for child in list(package_root)]:
        raise RuntimeError("ROS 2 package manifest lost rosidl_interface_packages membership")
    for relative in (
        "src/robodog_livox_session/device_metadata_registry.cpp",
        "src/robodog_livox_session/internal_info_parser.cpp",
        "src/robodog_livox_session/sample_association.cpp",
        "src/robodog_livox_session/include/robodog_livox_session/device_discovery_queue.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/device_metadata_registry.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/internal_info_parser.hpp",
        "src/robodog_livox_session/include/robodog_livox_session/sample_association.hpp",
    ):
        text, _ = read_text(root / relative)
        if ("Copyright 2026 RobDog Navigation Project contributors" not in text or
                "Permission is hereby granted, free of charge" not in text or
                "THE SOFTWARE IS PROVIDED \"AS IS\"" not in text):
            raise RuntimeError(f"missing project-owned MIT copyright/license text: {relative}")
    # Stamp the source overlay for a cheap, explicit post-apply check.
    source, newline = read_text(lddc_cpp)
    if MARKER not in source:
        source = source.replace(
            "#include \"lddc.h\"",
            "#include \"lddc.h\"\n// " + MARKER,
            1,
        )
        write_text(lddc_cpp, source, newline)

    subprocess.check_call([
        "git", "-C", str(root),
        "-c", "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
        "diff", "--check",
    ])
    print("Applied ROS 2 SampleAssociation companion interface/publishers.")
    print("ROS 1 code paths and existing data topics/messages remain unchanged.")
    print("Admission remains permanently closed; this is diagnostic transport only.")


if __name__ == "__main__":
    main()
