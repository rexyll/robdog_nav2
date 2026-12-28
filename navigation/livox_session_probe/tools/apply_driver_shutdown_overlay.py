#!/usr/bin/env python3
"""Add shutdown-aware polling and failed-start cleanup to the pinned Livox ROS2 driver."""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"


def read_text(path: pathlib.Path):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings: {path}")
    newline = "\r\n" if crlf else "\n"
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), newline


def write_text(path: pathlib.Path, content: str, newline: str):
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def require(driver: pathlib.Path, relative: str, anchor: str, expected: int = 1):
    source, _ = read_text(driver / relative)
    count = source.count(anchor)
    if count != expected:
        raise RuntimeError(
            f"preflight {relative}: expected {expected} match(es), found {count}: {anchor!r}"
        )


def edit(path: pathlib.Path, old: str, new: str, label: str, expected: int = 1):
    source, newline = read_text(path)
    if new in source:
        return
    count = source.count(old)
    if count != expected:
        raise RuntimeError(
            f"{label}: expected {expected} anchors, found {count} in {path}"
        )
    write_text(path, source.replace(old, new), newline)


def preflight(driver: pathlib.Path):
    head = subprocess.check_output(
        ["git", "-C", str(driver), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"driver HEAD {head}; required {PIN}")

    base_lds, _ = read_text(driver / "src/lds.cpp")
    query_source, _ = read_text(driver / "src/lds_lidar.cpp")
    if "CaptureSampleAssociation" not in base_lds:
        raise RuntimeError("base sample-association overlay is required")
    if "MetadataQueryWorker" not in query_source:
        raise RuntimeError("second-stage SDK discovery/query overlay is required")

    checks = (
        ("src/comm/semaphore.h",
         "  void Signal();\n  void Wait();\n  int GetCount() {\n    return count_;\n  }", 1),
        ("src/comm/semaphore.h", "  volatile int count_;", 1),
        ("src/comm/semaphore.cpp",
         "void Semaphore::Wait() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  cv_.wait(lock, [=] { return count_ > 0; });\n  --count_;\n}", 1),
        ("src/lds.h",
         "  void CleanRequestExit() { request_exit_ = false; }\n  bool IsRequestExit() { return request_exit_; }", 1),
        ("src/lds.h", "  volatile bool request_exit_;", 1),
        ("src/lds.cpp",
         "void Lds::RequestExit() {\n  request_exit_ = true;\n}", 1),
        ("src/lddc.cpp", "  lds_->pcd_semaphore_.Wait();", 1),
        ("src/lddc.cpp", "  lds_->imu_semaphore_.Wait();", 1),
        ("src/lds_lidar.h", "  volatile bool is_initialized_;", 1),
        ("src/lds_lidar.cpp", "  if (!LivoxLidarSdkInit(path_.c_str())) {", 1),
        ("src/lds_lidar.cpp",
         "  if (!is_initialized_) {\n    printf(\"LiDAR data source is not exit\");\n    return -1;\n  }\n\n#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif", 1),
        ("src/lds_lidar.cpp",
         "#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif\n  if (lidar_summary_info_.lidar_type & kLivoxLidarType) {\n    LivoxLidarSdkUninit();\n    printf(\"Livox Lidar SDK Deinit completely!\\n\");\n  }\n#ifdef BUILDING_ROS2\n  // SDK Patch 0002 drains IO callbacks before returning from Uninit.\n  metadata_query_contexts_.clear();\n  queried_handles_.clear();\n#endif\n  is_initialized_ = false;", 1),
    )
    for relative, anchor, expected in checks:
        require(driver, relative, anchor, expected)

    query_h, _ = read_text(driver / "src/lds_lidar.h")
    if "bool sdk_initialized_" in query_h:
        raise RuntimeError("shutdown overlay already applied; use the current unmodified stage-2 checkout")
    sem_h, _ = read_text(driver / "src/comm/semaphore.h")
    if "void Close()" in sem_h or "bool Wait()" in sem_h:
        raise RuntimeError("shutdown semaphore overlay already applied")


def apply(driver: pathlib.Path):
    sem_h = driver / "src/comm/semaphore.h"
    edit(
        sem_h,
        "  void Signal();\n  void Wait();\n  int GetCount() {\n    return count_;\n  }",
        "  void Signal();\n  bool Wait();\n  void Close();\n  int GetCount();",
        "Semaphore public close/wait API",
    )
    edit(
        sem_h,
        "  volatile int count_;",
        "  int count_;\n  bool closed_{false};",
        "Semaphore close state",
    )

    sem_cpp = driver / "src/comm/semaphore.cpp"
    edit(
        sem_cpp,
        "void Semaphore::Signal() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  ++count_;\n  cv_.notify_one();\n}\n\n"
        "void Semaphore::Wait() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  cv_.wait(lock, [=] { return count_ > 0; });\n  --count_;\n}",
        "void Semaphore::Signal() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  if (closed_) return;\n  ++count_;\n  cv_.notify_one();\n}\n\n"
        "bool Semaphore::Wait() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  cv_.wait(lock, [this] { return closed_ || count_ > 0; });\n  if (closed_) return false;\n  --count_;\n  return true;\n}\n\n"
        "void Semaphore::Close() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  closed_ = true;\n  cv_.notify_all();\n}\n\n"
        "int Semaphore::GetCount() {\n  std::unique_lock<std::mutex> lock(mutex_);\n  return count_;\n}",
        "Semaphore close/wakeup implementation",
    )

    lds_h = driver / "src/lds.h"
    edit(lds_h, "#include <map>", "#include <map>\n#include <atomic>",
         "Lds atomic include")
    edit(
        lds_h,
        "  void CleanRequestExit() { request_exit_ = false; }\n  bool IsRequestExit() { return request_exit_; }",
        "  void CleanRequestExit() { request_exit_.store(false, std::memory_order_release); }\n"
        "  bool IsRequestExit() { return request_exit_.load(std::memory_order_acquire); }",
        "Lds atomic exit accessors",
    )
    edit(lds_h, "  volatile bool request_exit_;", "  std::atomic<bool> request_exit_;",
         "Lds atomic exit state")

    lds_cpp = driver / "src/lds.cpp"
    edit(
        lds_cpp,
        "void Lds::RequestExit() {\n  request_exit_ = true;\n}",
        "void Lds::RequestExit() {\n"
        "  request_exit_.store(true, std::memory_order_release);\n"
        "  pcd_semaphore_.Close();\n"
        "  imu_semaphore_.Close();\n"
        "}",
        "Lds request-exit wake both pollers",
    )

    lddc_cpp = driver / "src/lddc.cpp"
    edit(
        lddc_cpp,
        "  lds_->pcd_semaphore_.Wait();",
        "  if (!lds_->pcd_semaphore_.Wait() || lds_->IsRequestExit()) return;",
        "point poll shutdown-aware wait",
    )
    edit(
        lddc_cpp,
        "  lds_->imu_semaphore_.Wait();",
        "  if (!lds_->imu_semaphore_.Wait() || lds_->IsRequestExit()) return;",
        "IMU poll shutdown-aware wait",
    )

    lidar_h = driver / "src/lds_lidar.h"
    edit(
        lidar_h,
        "  volatile bool is_initialized_;",
        "  volatile bool is_initialized_;\n  bool sdk_initialized_{false};",
        "track successful SDK initialization separately",
    )

    lidar_cpp = driver / "src/lds_lidar.cpp"
    edit(
        lidar_cpp,
        "  // fill in lidar devices\n",
        "  sdk_initialized_ = true;\n\n  // fill in lidar devices\n",
        "record successful SDK Init before later setup can fail",
    )
    edit(
        lidar_cpp,
        "    LivoxLidarSdkUninit();\n    metadata_query_contexts_.clear();",
        "    LivoxLidarSdkUninit();\n    sdk_initialized_ = false;\n    metadata_query_contexts_.clear();",
        "reset SDK state on metadata worker start failure",
        expected=2,
    )
    edit(
        lidar_cpp,
        "  if (!is_initialized_) {\n    printf(\"LiDAR data source is not exit\");\n    return -1;\n  }\n\n#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif",
        "#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif\n"
        "  if (!is_initialized_ && !sdk_initialized_) {\n"
        "    printf(\"LiDAR data source is not initialized\\n\");\n"
        "    return -1;\n"
        "  }",
        "DeInit cleanup after early driver-start failure",
    )
    edit(
        lidar_cpp,
        "#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif\n"
        "  if (lidar_summary_info_.lidar_type & kLivoxLidarType) {\n"
        "    LivoxLidarSdkUninit();\n"
        "    printf(\"Livox Lidar SDK Deinit completely!\\n\");\n"
        "  }\n"
        "#ifdef BUILDING_ROS2\n"
        "  // SDK Patch 0002 drains IO callbacks before returning from Uninit.\n"
        "  metadata_query_contexts_.clear();\n"
        "  queried_handles_.clear();\n"
        "#endif\n"
        "  is_initialized_ = false;",
        "#ifdef BUILDING_ROS2\n  StopMetadataQueryWorker();\n#endif\n"
        "  if (!is_initialized_ && !sdk_initialized_) {\n"
        "    printf(\"LiDAR data source is not initialized\\n\");\n"
        "    return -1;\n"
        "  }\n"
        "  if (sdk_initialized_ && (lidar_summary_info_.lidar_type & kLivoxLidarType)) {\n"
        "    LivoxLidarSdkUninit();\n"
        "    printf(\"Livox Lidar SDK Deinit completely!\\n\");\n"
        "    sdk_initialized_ = false;\n"
        "  }\n"
        "#ifdef BUILDING_ROS2\n"
        "  // SDK Patch 0002 drains IO callbacks before returning from Uninit.\n"
        "  metadata_query_contexts_.clear();\n"
        "  queried_handles_.clear();\n"
        "#endif\n"
        "  is_initialized_ = false;",
        "DeInit lifecycle handles partial driver setup after successful SDK Init",
    )

    subprocess.run(
        ["git", "-c",
         "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
         "-C", str(driver), "diff", "--check"],
        check=True,
    )
    print("Added terminal semaphore close/wakeup to the pinned driver pollers.")
    print("Lds::RequestExit now releases point-cloud and IMU waiters.")
    print("DeInit now handles a later driver-start failure after successful SDK Init.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    driver = args.driver_root.resolve()
    preflight(driver)
    apply(driver)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
