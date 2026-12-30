#!/usr/bin/env python3
"""Add handle-explicit per-device ROS 2 association publisher routing."""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
BASE_MARKER = "ROBO_DOG_SAMPLE_ASSOCIATION_ROS_OVERLAY"
MARKER = "ROBO_DOG_MULTI_TOPIC_ASSOCIATION_OVERLAY"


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
        raise RuntimeError(f"{label}: missing required anchors: {missing}")


def require_declarations(path: pathlib.Path, names, label: str):
    """Require handle-explicit declarations while tolerating C++ line wrapping."""
    source, _ = read_text(path)
    missing = []
    for name in names:
        pattern = (
            rf"\\b{re.escape(name)}\\s*\\(\\s*uint8_t\\s+index,"
            rf"\\s*uint32_t\\s+device_handle\\s*\\)"
        )
        if not re.search(pattern, source):
            missing.append(name)
    if missing:
        raise RuntimeError(
            f"{label}: missing handle-explicit declarations: {missing}"
        )


def edit_function(
    path: pathlib.Path, signature: str, old: str, new: str, label: str
):
    """Replace one anchor only inside the named function body."""
    source, newline = read_text(path)
    if source.count(signature) != 1:
        raise RuntimeError(
            f"{label}: expected one function signature, found "
            f"{source.count(signature)} in {path}"
        )
    start = source.index(signature)
    body_start = source.index("{", start) + 1
    end = source.find("\n}\n", body_start)
    if end < 0:
        raise RuntimeError(f"{label}: cannot find function body end in {path}")
    body = source[body_start:end]
    if new in body:
        return
    found = body.count(old)
    if found != 1:
        raise RuntimeError(
            f"{label}: expected one anchor in function body, found {found} in {path}"
        )
    body = body.replace(old, new, 1)
    write_text(path, source[:body_start] + body + source[end:], newline)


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

    lddc_h = root / "src/lddc.h"
    lddc_cpp = root / "src/lddc.cpp"
    test_source = pathlib.Path(__file__).resolve().parents[1] / (
        "tests/test_livox_ros_association_publishers.cpp"
    )
    test_destination = root / "test/test_livox_ros_association_publishers.cpp"
    if not test_source.is_file():
        raise RuntimeError(f"publisher-path test source is missing: {test_source}")
    if not lddc_h.is_file() or not lddc_cpp.is_file():
        raise RuntimeError("Driver ROS2 publisher source files are missing")

    source, newline = read_text(lddc_cpp)
    if BASE_MARKER not in source:
        raise RuntimeError("ROS association overlay must be applied before this overlay")

    if MARKER not in source:
        # The queue sample already carries the SDK handle. Resolve the ROS topic
        # from that immutable sample field rather than requiring an Lds instance.
        edit(
            lddc_h,
            "  PublisherPtr CreateAssociationPublisher(std::string &topic_name, uint32_t queue_size);",
            "  PublisherPtr CreateAssociationPublisher(std::string &topic_name, uint32_t queue_size);\n"
            "  PublisherPtr GetCurrentPublisherForHandle(\n"
            "      uint8_t index, uint32_t device_handle);\n"
            "  PublisherPtr GetCurrentImuPublisherForHandle(\n"
            "      uint8_t index, uint32_t device_handle);",
            "handle-explicit data publisher declarations",
        )
        edit(
            lddc_h,
            "  PublisherPtr GetCurrentLidarAssociationPublisher(uint8_t index);",
            "  PublisherPtr GetCurrentLidarAssociationPublisher(\n"
            "      uint8_t index, uint32_t device_handle);",
            "handle-explicit lidar association declaration",
        )
        edit(
            lddc_h,
            "  PublisherPtr GetCurrentImuAssociationPublisher(uint8_t index);",
            "  PublisherPtr GetCurrentImuAssociationPublisher(\n"
            "      uint8_t index, uint32_t device_handle);",
            "handle-explicit IMU association declaration",
        )

        edit(
            lddc_h,
            "static PublisherPtr GetCurrentPublisher(Lddc& lddc, uint8_t index);",
            "static PublisherPtr GetCurrentPublisher(\n"
            "    Lddc& lddc, uint8_t index, uint32_t device_handle);",
            "test bridge data publisher declaration",
        )
        edit(
            lddc_h,
            "static PublisherPtr GetCurrentLidarAssociationPublisher(Lddc& lddc, uint8_t index);",
            "static PublisherPtr GetCurrentLidarAssociationPublisher(\n"
            "    Lddc& lddc, uint8_t index, uint32_t device_handle);",
            "test bridge lidar association declaration",
        )
        edit(
            lddc_h,
            "static PublisherPtr GetCurrentImuPublisher(Lddc& lddc, uint8_t index);",
            "static PublisherPtr GetCurrentImuPublisher(\n"
            "    Lddc& lddc, uint8_t index, uint32_t device_handle);",
            "test bridge IMU publisher declaration",
        )
        edit(
            lddc_h,
            "static PublisherPtr GetCurrentImuAssociationPublisher(Lddc& lddc, uint8_t index);",
            "static PublisherPtr GetCurrentImuAssociationPublisher(\n"
            "    Lddc& lddc, uint8_t index, uint32_t device_handle);",
            "test bridge IMU association declaration",
        )

        edit(
            lddc_cpp,
            "std::dynamic_pointer_cast<Publisher<PointCloud2>>(GetCurrentPublisher(index));",
            "std::dynamic_pointer_cast<Publisher<PointCloud2>>(\n"
            "        GetCurrentPublisherForHandle(index, expected_handle));",
            "PointCloud2 handle-based publisher lookup",
        )
        edit(
            lddc_cpp,
            "std::dynamic_pointer_cast<Publisher<CustomMsg>>(GetCurrentPublisher(index));",
            "std::dynamic_pointer_cast<Publisher<CustomMsg>>(\n"
            "        GetCurrentPublisherForHandle(index, expected_handle));",
            "CustomMsg handle-based publisher lookup",
        )
        edit(
            lddc_cpp,
            "GetCurrentLidarAssociationPublisher(index));",
            "GetCurrentLidarAssociationPublisher(index, expected_handle));",
            "point-cloud association handle lookup",
            count=2,
        )
        edit(
            lddc_cpp,
            "Publisher<ImuMsg>::SharedPtr publisher_ptr = std::dynamic_pointer_cast<Publisher<ImuMsg>>(GetCurrentImuPublisher(index));",
            "Publisher<ImuMsg>::SharedPtr publisher_ptr =\n"
            "      std::dynamic_pointer_cast<Publisher<ImuMsg>>(\n"
            "          GetCurrentImuPublisherForHandle(index, imu_data.handle));",
            "IMU handle-based publisher lookup",
        )
        edit(
            lddc_cpp,
            "GetCurrentImuAssociationPublisher(index));",
            "GetCurrentImuAssociationPublisher(index, imu_data.handle));",
            "IMU association handle lookup",
        )
        edit(
            lddc_cpp,
            "PublisherPtr base = imu ? GetCurrentImuAssociationPublisher(index)\n"
            "                          : GetCurrentLidarAssociationPublisher(index);",
            "PublisherPtr base = imu\n"
            "                          ? GetCurrentImuAssociationPublisher(index, association.handle)\n"
            "                          : GetCurrentLidarAssociationPublisher(index, association.handle);",
            "association companion lookup",
        )

        helper_methods = """PublisherPtr Lddc::GetCurrentPublisherForHandle(
    uint8_t index, uint32_t device_handle) {
  if (index >= kMaxSourceLidar) return PublisherPtr(nullptr);
  uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    if (!private_pub_[index]) {
      std::string topic_name = "livox/lidar_" +
          ReplacePeriodByUnderline(IpNumToString(device_handle));
      queue_size *= 2;
      private_pub_[index] = CreatePublisher(
          transfer_format_, topic_name, queue_size);
    }
    return private_pub_[index];
  }
  if (!global_pub_) {
    std::string topic_name("livox/lidar");
    queue_size *= 8;
    global_pub_ = CreatePublisher(transfer_format_, topic_name, queue_size);
  }
  return global_pub_;
}

PublisherPtr Lddc::GetCurrentImuPublisherForHandle(
    uint8_t index, uint32_t device_handle) {
  if (index >= kMaxSourceLidar) return PublisherPtr(nullptr);
  uint32_t queue_size = kMinEthPacketQueueSize;
  if (use_multi_topic_) {
    if (!private_imu_pub_[index]) {
      std::string topic_name = "livox/imu_" +
          ReplacePeriodByUnderline(IpNumToString(device_handle));
      queue_size *= 2;
      private_imu_pub_[index] = CreatePublisher(
          kLivoxImuMsg, topic_name, queue_size);
    }
    return private_imu_pub_[index];
  }
  if (!global_imu_pub_) {
    std::string topic_name("livox/imu");
    queue_size *= 8;
    global_imu_pub_ = CreatePublisher(kLivoxImuMsg, topic_name, queue_size);
  }
  return global_imu_pub_;
}

"""
        edit(
            lddc_cpp,
            "PublisherPtr Lddc::CreateAssociationPublisher(",
            helper_methods + "PublisherPtr Lddc::CreateAssociationPublisher(",
            "insert handle-based data publisher implementations",
        )
        edit(
            lddc_cpp,
            "PublisherPtr Lddc::GetCurrentLidarAssociationPublisher(uint8_t index) {",
            "PublisherPtr Lddc::GetCurrentLidarAssociationPublisher(\n"
            "    uint8_t index, uint32_t device_handle) {",
            "lidar association publisher signature",
        )
        edit(
            lddc_cpp,
            "PublisherPtr Lddc::GetCurrentImuAssociationPublisher(uint8_t index) {",
            "PublisherPtr Lddc::GetCurrentImuAssociationPublisher(\n"
            "    uint8_t index, uint32_t device_handle) {",
            "IMU association publisher signature",
        )
        edit_function(
            lddc_cpp,
            "PublisherPtr Lddc::GetCurrentLidarAssociationPublisher(",
            "std::string ip_string = IpNumToString(lds_->lidars_[index].handle);",
            "std::string ip_string = IpNumToString(device_handle);",
            "lidar association publisher handle source",
        )
        edit_function(
            lddc_cpp,
            "PublisherPtr Lddc::GetCurrentImuAssociationPublisher(",
            "std::string ip_string = IpNumToString(lds_->lidars_[index].handle);",
            "std::string ip_string = IpNumToString(device_handle);",
            "IMU association publisher handle source",
        )
        edit(
            lddc_cpp,
            "  uint32_t queue_size = kMinEthPacketQueueSize;\n"
            "  if (use_multi_topic_) {\n"
            "    if (!private_lidar_association_pub_[index]) {",
            "  if (index >= kMaxSourceLidar) return PublisherPtr(nullptr);\n"
            "  uint32_t queue_size = kMinEthPacketQueueSize;\n"
            "  if (use_multi_topic_) {\n"
            "    if (!private_lidar_association_pub_[index]) {",
            "lidar association publisher index bounds",
        )
        edit(
            lddc_cpp,
            "  uint32_t queue_size = kMinEthPacketQueueSize;\n"
            "  if (use_multi_topic_) {\n"
            "    if (!private_imu_association_pub_[index]) {",
            "  if (index >= kMaxSourceLidar) return PublisherPtr(nullptr);\n"
            "  uint32_t queue_size = kMinEthPacketQueueSize;\n"
            "  if (use_multi_topic_) {\n"
            "    if (!private_imu_association_pub_[index]) {",
            "IMU association publisher index bounds",
        )

        # The four bridge methods have identical argument lines.
        edit(
            lddc_cpp,
            "    Lddc& lddc, uint8_t index) {",
            "    Lddc& lddc, uint8_t index, uint32_t device_handle) {",
            "test bridge explicit handle arguments",
            count=4,
        )
        edit(
            lddc_cpp,
            "return lddc.GetCurrentPublisher(index);",
            "return lddc.GetCurrentPublisherForHandle(index, device_handle);",
            "test bridge data publisher target",
        )
        edit(
            lddc_cpp,
            "return lddc.GetCurrentLidarAssociationPublisher(index);",
            "return lddc.GetCurrentLidarAssociationPublisher(index, device_handle);",
            "test bridge lidar association target",
        )
        edit(
            lddc_cpp,
            "return lddc.GetCurrentImuPublisher(index);",
            "return lddc.GetCurrentImuPublisherForHandle(index, device_handle);",
            "test bridge IMU publisher target",
        )
        edit(
            lddc_cpp,
            "return lddc.GetCurrentImuAssociationPublisher(index);",
            "return lddc.GetCurrentImuAssociationPublisher(index, device_handle);",
            "test bridge IMU association target",
        )

        source, newline = read_text(lddc_cpp)
        if source.count(BASE_MARKER) != 1:
            raise RuntimeError("base association overlay marker is not unique")
        source = source.replace(
            BASE_MARKER, BASE_MARKER + "\n// " + MARKER, 1
        )
        write_text(lddc_cpp, source, newline)

    # Always refresh the test source so repeat application is deterministic.
    test_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_source, test_destination)
    subprocess.run(
        ["ament_uncrustify", "--reformat", str(test_destination)],
        check=False,
    )
    subprocess.run(
        ["ament_uncrustify", str(test_destination)],
        check=True,
    )

    require_declarations(lddc_h, [
        "GetCurrentPublisherForHandle",
        "GetCurrentImuPublisherForHandle",
        "GetCurrentLidarAssociationPublisher",
        "GetCurrentImuAssociationPublisher",
    ], "handle-explicit Lddc declarations")
    require(lddc_cpp, [
        MARKER,
        "GetCurrentPublisherForHandle(index, expected_handle)",
        "GetCurrentImuPublisherForHandle(index, imu_data.handle)",
        "GetCurrentLidarAssociationPublisher(index, expected_handle)",
        "GetCurrentImuAssociationPublisher(index, imu_data.handle)",
        "GetCurrentImuAssociationPublisher(index, association.handle)",
        "GetCurrentLidarAssociationPublisher(index, association.handle)",
        "IpNumToString(device_handle)",
    ], "handle-explicit publisher implementation")
    require(test_destination, [
        "MultiTopicPublishersAreIsolatedPerDevice",
        "192.168.10.11",
        "192.168.10.12",
        "GetCurrentPublisher(lddc, 0, handle_a)",
        "GetCurrentPublisher(lddc, 1, handle_b)",
    ], "multi-topic publisher GTest")

    subprocess.check_call([
        "git", "-C", str(root),
        "-c", "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
        "diff", "--check",
    ])
    print("Applied handle-explicit multi-topic SampleAssociation publisher routing.")
    print("Point-cloud and IMU companion topics derive from the queued sample handle.")
    print("No Lds instance or physical sensor is required by the synthetic GTest.")
    print("sample_admission_allowed remains false; Point-LIO OutputGate remains Closed.")


if __name__ == "__main__":
    main()
