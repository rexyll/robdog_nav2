#!/usr/bin/env python3
"""Add atomic associated-sample publishers to the pinned ROS 2 Driver2."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
INTERFACE_MARKER = "ROBODOG_ASSOCIATED_SAMPLE_INTERFACES_V2"
MARKER = "ROBODOG_ASSOCIATED_SAMPLE_PUBLISHERS_V2"


def read_text(path: pathlib.Path) -> tuple[str, str]:
    raw = path.read_bytes()
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings: {path}")
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), "\r\n" if crlf else "\n"


def write_text(path: pathlib.Path, content: str, newline: str) -> None:
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def edit(path: pathlib.Path, old: str, new: str, label: str, count: int = 1) -> None:
    source, newline = read_text(path)
    if new in source:
        return
    found = source.count(old)
    if found != count:
        raise RuntimeError(f"{label}: expected {count} anchor(s), found {found} in {path}")
    write_text(path, source.replace(old, new, count), newline)


def require(path: pathlib.Path, needles: tuple[str, ...], label: str) -> str:
    source, _ = read_text(path)
    missing = [needle for needle in needles if needle not in source]
    if missing:
        raise RuntimeError(f"{label}: missing required anchors: {missing}")
    return source


def add_test_registration(cmake: pathlib.Path) -> None:
    source, newline = read_text(cmake)
    target = "ament_add_gtest(livox_ros_associated_sample_publishers_test"
    if target not in source:
        anchor = "    find_package(ament_lint_auto REQUIRED)"
        if source.count(anchor) != 1:
            raise RuntimeError("cannot uniquely locate BUILD_TESTING lint registration")
        block = (
            "    ament_add_gtest(livox_ros_associated_sample_publishers_test\n"
            "      test/test_livox_ros_associated_sample_publishers.cpp)\n"
            "    if(TARGET livox_ros_associated_sample_publishers_test)\n"
            "      add_dependencies(livox_ros_associated_sample_publishers_test ${LIVOX_INTERFACES})\n"
            "      target_link_libraries(livox_ros_associated_sample_publishers_test "
            "${PROJECT_NAME} \"${cpp_typesupport_target}\")\n"
            "      ament_target_dependencies(livox_ros_associated_sample_publishers_test "
            "rclcpp sensor_msgs std_msgs)\n"
            "    endif()\n"
        )
        source = source.replace(anchor, block + anchor, 1)
        write_text(cmake, source, newline)
    require(cmake, (
        target,
        "target_link_libraries(livox_ros_associated_sample_publishers_test",
        "ament_target_dependencies(livox_ros_associated_sample_publishers_test rclcpp sensor_msgs std_msgs)",
    ), "associated-sample publisher GTest registration")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    parser.add_argument("--repo-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    root = args.driver_root.resolve()
    repo = args.repo_root.resolve()

    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"Refusing Driver HEAD {head}; required {PIN}")

    cmake = root / "CMakeLists.txt"
    require(cmake, (
        INTERFACE_MARKER,
        '"msg/AssociatedCustomMsg.msg"',
        '"msg/AssociatedPointCloud2.msg"',
        '"msg/AssociatedImu.msg"',
    ), "associated-sample ROSIDL interface overlay")
    for name in ("associated_custom_msg.hpp", "associated_point_cloud2.hpp", "associated_imu.hpp"):
        require(root / "src/include/ros2_headers.h", (name,), "generated wrapper header include")

    test_source = repo / "navigation/livox_session_probe/tests/test_livox_ros_associated_sample_publishers.cpp"
    test_destination = root / "test/test_livox_ros_associated_sample_publishers.cpp"
    if not test_source.is_file():
        raise RuntimeError(f"associated-sample GTest source is missing: {test_source}")
    test_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_source, test_destination)
    subprocess.run(["ament_uncrustify", "--reformat", str(test_destination)], check=False)
    subprocess.run(["ament_uncrustify", str(test_destination)], check=True)

    lddc_h = root / "src/lddc.h"
    lddc_cpp = root / "src/lddc.cpp"
    edit(lddc_h,
         '#include "include/livox_ros_driver2.h"',
         '#include <map>\n\n#include "include/livox_ros_driver2.h"',
         "handle-keyed wrapper publisher map include")
    edit(lddc_h,
         "using SampleAssociationMsg = livox_ros_driver2::msg::SampleAssociation;\n#endif",
         "using SampleAssociationMsg = livox_ros_driver2::msg::SampleAssociation;\n"
         "using AssociatedCustomMsg = livox_ros_driver2::msg::AssociatedCustomMsg;\n"
         "using AssociatedPointCloud2Msg = livox_ros_driver2::msg::AssociatedPointCloud2;\n"
         "using AssociatedImuMsg = livox_ros_driver2::msg::AssociatedImu;\n#endif",
         "associated-sample ROS message aliases")

    association_getter = (
        "  PublisherPtr GetCurrentImuAssociationPublisher(\n"
        "      uint8_t index, uint32_t device_handle);"
    )
    associated_methods = association_getter + (
        "\n  PublisherPtr GetCurrentAssociatedCustomPublisher(uint32_t device_handle);\n"
        "  PublisherPtr GetCurrentAssociatedPointCloud2Publisher(uint32_t device_handle);\n"
        "  PublisherPtr GetCurrentAssociatedImuPublisher(uint32_t device_handle);\n"
        "  void PublishAssociatedCustom(const CustomMsg& data,\n"
        "      const robodog_livox_session::SampleAssociation& association,\n"
        "      uint32_t expected_handle);\n"
        "  void PublishAssociatedPointCloud2(const PointCloud2& data,\n"
        "      const robodog_livox_session::SampleAssociation& association,\n"
        "      uint32_t expected_handle);\n"
        "  void PublishAssociatedImu(const ImuMsg& data,\n"
        "      const robodog_livox_session::SampleAssociation& association,\n"
        "      uint32_t expected_handle);\n"
    )
    edit(lddc_h, association_getter, associated_methods,
         "associated-sample publisher declarations")

    member_anchor = (
        "  PublisherPtr private_imu_association_pub_[kMaxSourceLidar];\n"
        "  PublisherPtr global_imu_association_pub_;\n"
    )
    edit(lddc_h, member_anchor, member_anchor + (
        "  std::map<uint32_t, PublisherPtr> private_associated_custom_pub_;\n"
        "  PublisherPtr global_associated_custom_pub_;\n"
        "  std::map<uint32_t, PublisherPtr> private_associated_pointcloud2_pub_;\n"
        "  PublisherPtr global_associated_pointcloud2_pub_;\n"
        "  std::map<uint32_t, PublisherPtr> private_associated_imu_pub_;\n"
        "  PublisherPtr global_associated_imu_pub_;\n"
    ), "handle-keyed wrapper publisher storage")

    bridge_anchor = (
        "  static PublisherPtr GetCurrentImuAssociationPublisher(\n"
        "      Lddc& lddc, uint8_t index, uint32_t device_handle);\n"
    )
    edit(lddc_h, bridge_anchor, bridge_anchor + (
        "  __attribute__((visibility(\"default\")))\n"
        "  static PublisherPtr GetCurrentAssociatedCustomPublisher(\n"
        "      Lddc& lddc, uint32_t device_handle);\n"
        "  __attribute__((visibility(\"default\")))\n"
        "  static PublisherPtr GetCurrentAssociatedPointCloud2Publisher(\n"
        "      Lddc& lddc, uint32_t device_handle);\n"
        "  __attribute__((visibility(\"default\")))\n"
        "  static PublisherPtr GetCurrentAssociatedImuPublisher(\n"
        "      Lddc& lddc, uint32_t device_handle);\n"
    ), "exported wrapper publisher test bridge declarations")

    cpp_source, newline = read_text(lddc_cpp)
    if MARKER not in cpp_source:
        if cpp_source.count('#include "lddc.h"') != 1:
            raise RuntimeError("cannot uniquely locate lddc.cpp marker insertion")
        cpp_source = cpp_source.replace(
            '#include "lddc.h"', '#include "lddc.h"\n// ' + MARKER, 1)
        write_text(lddc_cpp, cpp_source, newline)

    edit(lddc_cpp,
         "  if (association.handle != expected_handle || association.ingress_sequence == 0 ||\n"
         "      association.sample_admission_allowed) {",
         "  if (expected_handle == 0 || association.handle != expected_handle ||\n"
         "      association.ingress_sequence == 0 || association.sample_admission_allowed) {",
         "association nonzero-handle validation")

    publisher_methods = r"""
#ifdef BUILDING_ROS2
PublisherPtr Lddc::GetCurrentAssociatedCustomPublisher(uint32_t device_handle) {
  if (!cur_node_ || device_handle == 0) return PublisherPtr(nullptr);
  const uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    const auto found = private_associated_custom_pub_.find(device_handle);
    if (found != private_associated_custom_pub_.end()) return found->second;
    const std::string topic_name = "livox/associated_custom_" +
        ReplacePeriodByUnderline(IpNumToString(device_handle));
    PublisherPtr publisher = cur_node_->create_publisher<AssociatedCustomMsg>(
        topic_name, queue_size * 2);
    private_associated_custom_pub_.emplace(device_handle, publisher);
    return publisher;
  }
  if (!global_associated_custom_pub_) {
    const std::string topic_name("livox/associated_custom");
    global_associated_custom_pub_ = cur_node_->create_publisher<AssociatedCustomMsg>(
        topic_name, queue_size * 8);
  }
  return global_associated_custom_pub_;
}

PublisherPtr Lddc::GetCurrentAssociatedPointCloud2Publisher(uint32_t device_handle) {
  if (!cur_node_ || device_handle == 0) return PublisherPtr(nullptr);
  const uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    const auto found = private_associated_pointcloud2_pub_.find(device_handle);
    if (found != private_associated_pointcloud2_pub_.end()) return found->second;
    const std::string topic_name = "livox/associated_pointcloud2_" +
        ReplacePeriodByUnderline(IpNumToString(device_handle));
    PublisherPtr publisher = cur_node_->create_publisher<AssociatedPointCloud2Msg>(
        topic_name, queue_size * 2);
    private_associated_pointcloud2_pub_.emplace(device_handle, publisher);
    return publisher;
  }
  if (!global_associated_pointcloud2_pub_) {
    const std::string topic_name("livox/associated_pointcloud2");
    global_associated_pointcloud2_pub_ =
        cur_node_->create_publisher<AssociatedPointCloud2Msg>(topic_name, queue_size * 8);
  }
  return global_associated_pointcloud2_pub_;
}

PublisherPtr Lddc::GetCurrentAssociatedImuPublisher(uint32_t device_handle) {
  if (!cur_node_ || device_handle == 0) return PublisherPtr(nullptr);
  const uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    const auto found = private_associated_imu_pub_.find(device_handle);
    if (found != private_associated_imu_pub_.end()) return found->second;
    const std::string topic_name = "livox/associated_imu_" +
        ReplacePeriodByUnderline(IpNumToString(device_handle));
    PublisherPtr publisher = cur_node_->create_publisher<AssociatedImuMsg>(
        topic_name, queue_size * 2);
    private_associated_imu_pub_.emplace(device_handle, publisher);
    return publisher;
  }
  if (!global_associated_imu_pub_) {
    const std::string topic_name("livox/associated_imu");
    global_associated_imu_pub_ = cur_node_->create_publisher<AssociatedImuMsg>(
        topic_name, queue_size * 8);
  }
  return global_associated_imu_pub_;
}

void Lddc::PublishAssociatedCustom(
    const CustomMsg& data,
    const robodog_livox_session::SampleAssociation& association,
    uint32_t expected_handle) {
  if (!ValidateSampleAssociation(association, expected_handle)) return;
  auto publisher = std::dynamic_pointer_cast<Publisher<AssociatedCustomMsg>>(
      GetCurrentAssociatedCustomPublisher(expected_handle));
  if (!publisher) return;
  AssociatedCustomMsg wrapper;
  wrapper.data = data;
  wrapper.association = MakeSampleAssociationMsg(association, data.header);
  publisher->publish(wrapper);
}

void Lddc::PublishAssociatedPointCloud2(
    const PointCloud2& data,
    const robodog_livox_session::SampleAssociation& association,
    uint32_t expected_handle) {
  if (!ValidateSampleAssociation(association, expected_handle)) return;
  auto publisher = std::dynamic_pointer_cast<Publisher<AssociatedPointCloud2Msg>>(
      GetCurrentAssociatedPointCloud2Publisher(expected_handle));
  if (!publisher) return;
  AssociatedPointCloud2Msg wrapper;
  wrapper.data = data;
  wrapper.association = MakeSampleAssociationMsg(association, data.header);
  publisher->publish(wrapper);
}

void Lddc::PublishAssociatedImu(
    const ImuMsg& data,
    const robodog_livox_session::SampleAssociation& association,
    uint32_t expected_handle) {
  if (!ValidateSampleAssociation(association, expected_handle)) return;
  auto publisher = std::dynamic_pointer_cast<Publisher<AssociatedImuMsg>>(
      GetCurrentAssociatedImuPublisher(expected_handle));
  if (!publisher) return;
  AssociatedImuMsg wrapper;
  wrapper.data = data;
  wrapper.association = MakeSampleAssociationMsg(association, data.header);
  publisher->publish(wrapper);
}
#endif

"""
    method_anchor = (
        "#endif\n\n#ifdef BUILDING_ROS1\n"
        "PublisherPtr Lddc::GetCurrentPublisher(uint8_t index) {"
    )
    edit(lddc_cpp, method_anchor, publisher_methods + method_anchor,
         "associated-sample publisher factory and publish methods")

    edit(lddc_cpp,
         "    PublishSampleAssociation(association, cloud.header, false, index);",
         "    PublishAssociatedPointCloud2(cloud, association, expected_handle);\n"
         "    PublishSampleAssociation(association, cloud.header, false, index);",
         "PointCloud2 associated wrapper publication")
    edit(lddc_cpp,
         "    PublishSampleAssociation(association, livox_msg.header, false, index);",
         "    PublishAssociatedCustom(livox_msg, association, expected_handle);\n"
         "    PublishSampleAssociation(association, livox_msg.header, false, index);",
         "CustomMsg associated wrapper publication")
    edit(lddc_cpp,
         "    PublishSampleAssociation(imu_data.association, imu_msg.header, true, index);",
         "    PublishAssociatedImu(imu_msg, imu_data.association, imu_data.handle);\n"
         "    PublishSampleAssociation(imu_data.association, imu_msg.header, true, index);",
         "IMU associated wrapper publication")

    bridge_anchor = (
        "PublisherPtr LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(\n"
        "    Lddc& lddc, uint8_t index, uint32_t device_handle) {\n"
        "  return lddc.GetCurrentImuAssociationPublisher(index, device_handle);\n"
        "}\n"
    )
    edit(lddc_cpp, bridge_anchor, bridge_anchor + (
        "PublisherPtr LddcRosPublishTestAccess::GetCurrentAssociatedCustomPublisher(\n"
        "    Lddc& lddc, uint32_t device_handle) {\n"
        "  return lddc.GetCurrentAssociatedCustomPublisher(device_handle);\n"
        "}\n"
        "PublisherPtr LddcRosPublishTestAccess::GetCurrentAssociatedPointCloud2Publisher(\n"
        "    Lddc& lddc, uint32_t device_handle) {\n"
        "  return lddc.GetCurrentAssociatedPointCloud2Publisher(device_handle);\n"
        "}\n"
        "PublisherPtr LddcRosPublishTestAccess::GetCurrentAssociatedImuPublisher(\n"
        "    Lddc& lddc, uint32_t device_handle) {\n"
        "  return lddc.GetCurrentAssociatedImuPublisher(device_handle);\n"
        "}\n"
    ), "associated-sample GTest bridge implementations")

    add_test_registration(cmake)

    require(lddc_h, (
        "using AssociatedCustomMsg = livox_ros_driver2::msg::AssociatedCustomMsg;",
        "using AssociatedPointCloud2Msg = livox_ros_driver2::msg::AssociatedPointCloud2;",
        "using AssociatedImuMsg = livox_ros_driver2::msg::AssociatedImu;",
        "private_associated_custom_pub_",
        "private_associated_pointcloud2_pub_",
        "private_associated_imu_pub_",
        "GetCurrentAssociatedCustomPublisher",
        "GetCurrentAssociatedPointCloud2Publisher",
        "GetCurrentAssociatedImuPublisher",
    ), "Lddc wrapper publisher declarations")
    require(lddc_cpp, (
        MARKER,
        "expected_handle == 0",
        'const std::string topic_name("livox/associated_custom");',
        'const std::string topic_name("livox/associated_pointcloud2");',
        'const std::string topic_name("livox/associated_imu");',
        '"livox/associated_custom_"',
        '"livox/associated_pointcloud2_"',
        '"livox/associated_imu_"',
        "wrapper.data = data;",
        "wrapper.association = MakeSampleAssociationMsg(association, data.header);",
        "PublishAssociatedPointCloud2(cloud, association, expected_handle);",
        "PublishAssociatedCustom(livox_msg, association, expected_handle);",
        "PublishAssociatedImu(imu_msg, imu_data.association, imu_data.handle);",
    ), "associated-sample wrapper publisher implementation")
    require(test_destination, (
        "PointCloud2WrapperIsOneSampleAndFailsClosed",
        "CustomMsgWrapperPreservesOriginalPayload",
        "ImuWrapperPreservesQueuedAssociation",
        "MultiTopicWrapperRoutingUsesSampleHandle",
    ), "associated-sample publisher GTests")

    subprocess.check_call([
        "git", "-C", str(root),
        "-c", "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
        "diff", "--check",
    ])
    print("Added atomic AssociatedCustomMsg, AssociatedPointCloud2 and AssociatedImu publishers.")
    print("Wrapper data is copied from the exact message used by the legacy publish path.")
    print("Multi-topic wrapper publisher caches are keyed by immutable SDK handle.")
    print("Invalid handle, zero sequence, inconsistent metadata and admission=true are rejected.")
    print("Legacy data and v1 companion topics remain available for compatibility.")
    print("No device interaction, admission enablement, Point-LIO change or Nav2 motion is involved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
