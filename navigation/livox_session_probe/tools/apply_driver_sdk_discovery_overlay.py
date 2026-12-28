#!/usr/bin/env python3
"""Add the patched SDK2 discovery/query lifecycle to a base-overlaid pinned driver."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"


def read_source_text(path: pathlib.Path):
    raw = path.read_bytes()
    crlf_count = raw.count(b"\r\n")
    lf_count = raw.count(b"\n")
    if crlf_count and crlf_count != lf_count:
        raise RuntimeError(f"mixed LF/CRLF line endings in {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings in {path}")
    newline = "\r\n" if crlf_count else "\n"
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), newline


def write_source_text(path: pathlib.Path, content: str, newline: str):
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def edit(path: pathlib.Path, old: str, new: str, label: str):
    source, newline = read_source_text(path)
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"{label}: expected one source anchor, found {count} in {path}"
        )
    write_source_text(path, source.replace(old, new), newline)


def check_preconditions(driver: pathlib.Path):
    head = subprocess.check_output(
        ["git", "-C", str(driver), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"refusing driver HEAD {head}; required {PIN}")

    status = subprocess.check_output(
        ["git", "-C", str(driver), "status", "--porcelain"], text=True
    )
    required_modified = {
        "CMakeLists.txt",
        "src/comm/comm.h",
        "src/comm/ldq.cpp",
        "src/comm/ldq.h",
        "src/comm/lidar_imu_data_queue.cpp",
        "src/comm/lidar_imu_data_queue.h",
        "src/lds.cpp",
        "src/lds.h",
    }
    status_paths = {line[3:] for line in status.splitlines() if len(line) >= 4}
    missing = sorted(required_modified - status_paths)
    if missing:
        raise RuntimeError(
            "base association overlay must be applied first; missing modified "
            + ", ".join(missing)
        )

    required_files = (
        "src/robodog_livox_session/internal_info_parser.cpp",
        "src/robodog_livox_session/device_metadata_registry.cpp",
        "src/robodog_livox_session/sample_association.cpp",
        "src/robodog_livox_session/include/robodog_livox_session/sample_association.hpp",
        "src/lds_lidar.cpp",
        "src/lds_lidar.h",
    )
    for relative in required_files:
        if not (driver / relative).is_file():
            raise RuntimeError(f"base overlay file missing: {relative}")

    anchors = (
        ("src/lds.h",
         '#include "robodog_livox_session/device_metadata_registry.hpp"'),
        ("src/lds.h",
         "  bool CaptureSampleAssociation(uint32_t handle, robodog_livox_session::SampleAssociation& output);"),
        ("src/lds.cpp",
         "  return result.accepted && !output.sample_admission_allowed;\n}\n#endif\n\nvoid Lds::RequestExit() {"),
        ("src/lds_lidar.h", '#include "livox_lidar_def.h"'),
        ("src/lds_lidar.h", "  LdsLidar(double publish_freq);"),
        ("src/lds_lidar.h",
         "  char broadcast_code_whitelist_[kMaxLidarCount][kBroadcastCodeSize];"),
        ("src/lds_lidar.cpp", "#include <thread>"),
        ("src/lds_lidar.cpp",
         "LdsLidar::~LdsLidar() {}\n\nvoid LdsLidar::ResetLdsLidar(void) { ResetLds(kSourceRawLidar); }"),
        ("src/lds_lidar.cpp",
         "  // SDK initialization\n  if (!LivoxLidarSdkInit(path_.c_str())) {"),
        ("src/lds_lidar.cpp",
         '    std::cout << "Failed to init livox lidar sdk." << std::endl;\n    return false;'),
        ("src/lds_lidar.cpp", "  // fill in lidar devices\n"),
        ("src/lds_lidar.cpp",
         "  SetLivoxLidarInfoChangeCallback(LivoxLidarCallback::LidarInfoChangeCallback, g_lds_ldiar);"),
        ("src/lds_lidar.cpp",
         '  if (lidar_summary_info_.lidar_type & kLivoxLidarType) {\n    LivoxLidarSdkUninit();\n    printf("Livox Lidar SDK Deinit completely!\\n");\n  }\n\n  return 0;'),
    )
    for relative, needle in anchors:
        source, _ = read_source_text(driver / relative)
        if source.count(needle) != 1:
            raise RuntimeError(
                f"unexpected pinned/base-overlay anchor count in {relative}: {needle!r}"
            )

    for relative in ("src/lds_lidar.cpp", "src/lds_lidar.h"):
        source, _ = read_source_text(driver / relative)
        if ("OnDeviceDiscovered" in source or "MetadataQueryWorker" in source
                or "discovery_queue_" in source):
            raise RuntimeError(
                f"discovery/query overlay already appears in {relative}; use a fresh clone"
            )


def add_overlay(driver: pathlib.Path, repo: pathlib.Path):
    helper_source = (
        repo / "navigation/livox_session_probe/include/robodog_livox_session/"
        "device_discovery_queue.hpp"
    )
    helper_target = (
        driver / "src/robodog_livox_session/include/robodog_livox_session/"
        "device_discovery_queue.hpp"
    )
    helper_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(helper_source, helper_target)

    lds_header = driver / "src/lds.h"
    edit(
        lds_header,
        '#include "robodog_livox_session/device_metadata_registry.hpp"\n',
        '#include "robodog_livox_session/device_metadata_registry.hpp"\n'
        "#include <string>\n#include <vector>\n",
        "Lds query-wrapper includes",
    )
    edit(
        lds_header,
        "  bool CaptureSampleAssociation(uint32_t handle, robodog_livox_session::SampleAssociation& output);\n",
        "  bool CaptureSampleAssociation(uint32_t handle, robodog_livox_session::SampleAssociation& output);\n"
        "  robodog_livox_session::BeginQueryResult BeginMetadataQuery(uint32_t handle, const std::string& expected_serial_number, uint8_t device_type);\n"
        "  robodog_livox_session::CompletionResult CompleteMetadataQuery(uint32_t handle, uint64_t generation, const std::vector<uint8_t>& owned_response);\n"
        "  robodog_livox_session::CompletionResult FailMetadataQuery(uint32_t handle, uint64_t generation, robodog_livox_session::RegistryError error, const std::string& detail);\n",
        "Lds metadata-registry wrapper declarations",
    )
    edit(
        driver / "src/lds.cpp",
        "  return result.accepted && !output.sample_admission_allowed;\n"
        "}\n#endif\n\nvoid Lds::RequestExit() {",
        "  return result.accepted && !output.sample_admission_allowed;\n"
        "}\n"
        "robodog_livox_session::BeginQueryResult Lds::BeginMetadataQuery(\n"
        "    uint32_t handle, const std::string& expected_serial_number, uint8_t device_type) {\n"
        "  return metadata_registry_.begin_mid360_query(handle, expected_serial_number, device_type);\n"
        "}\n"
        "robodog_livox_session::CompletionResult Lds::CompleteMetadataQuery(\n"
        "    uint32_t handle, uint64_t generation, const std::vector<uint8_t>& owned_response) {\n"
        "  return metadata_registry_.complete_mid360_query(handle, generation, owned_response);\n"
        "}\n"
        "robodog_livox_session::CompletionResult Lds::FailMetadataQuery(\n"
        "    uint32_t handle, uint64_t generation, robodog_livox_session::RegistryError error,\n"
        "    const std::string& detail) {\n"
        "  return metadata_registry_.fail_query(handle, generation, error, detail);\n"
        "}\n"
        "#endif\n\nvoid Lds::RequestExit() {",
        "Lds metadata-registry wrapper definitions",
    )

    lds_lidar_header = driver / "src/lds_lidar.h"
    edit(
        lds_lidar_header,
        '#include "livox_lidar_def.h"\n',
        '#include "livox_lidar_def.h"\n'
        "#ifdef BUILDING_ROS2\n"
        "#include <cstdint>\n#include <set>\n#include <string>\n#include <thread>\n"
        '#include "robodog_livox_session/device_discovery_queue.hpp"\n'
        "#endif\n",
        "LdsLidar discovery includes",
    )
    edit(
        lds_lidar_header,
        "  LdsLidar(double publish_freq);\n",
        "  LdsLidar(double publish_freq);\n"
        "#ifdef BUILDING_ROS2\n"
        "  struct MetadataQueryContext {\n"
        "    LdsLidar* owner{nullptr};\n"
        "    uint32_t handle{0};\n"
        "    uint64_t request_generation{0};\n"
        "  };\n"
        "  static void OnDeviceDiscovered(uint32_t handle, const LivoxLidarInfo* info, void* client_data);\n"
        "  static void OnInternalInfo(livox_status status, uint32_t handle, const uint8_t* response_data, uint32_t response_size, void* client_data);\n"
        "  void MetadataQueryWorker();\n"
        "  void QueryDiscoveredDevice(const robodog_livox_session::DeviceDiscoveryRecord& record);\n"
        "  void StopMetadataQueryWorker();\n"
        "#endif\n",
        "LdsLidar query worker declarations",
    )
    edit(
        lds_lidar_header,
        "  char broadcast_code_whitelist_[kMaxLidarCount][kBroadcastCodeSize];\n",
        "  char broadcast_code_whitelist_[kMaxLidarCount][kBroadcastCodeSize];\n"
        "#ifdef BUILDING_ROS2\n"
        "  robodog_livox_session::BoundedDeviceDiscoveryQueue discovery_queue_;\n"
        "  std::thread metadata_query_worker_;\n"
        "  std::vector<std::unique_ptr<MetadataQueryContext>> metadata_query_contexts_;\n"
        "  std::set<uint32_t> queried_handles_;\n"
        "#endif\n",
        "LdsLidar query worker state",
    )

    source = driver / "src/lds_lidar.cpp"
    edit(
        source,
        "#include <thread>\n",
        "#include <thread>\n"
        "#ifdef BUILDING_ROS2\n"
        "#include <algorithm>\n#include <cstring>\n#include <exception>\n#include <iostream>\n#include <utility>\n"
        "#endif\n",
        "LdsLidar query worker standard includes",
    )

    worker_implementation = r'''
#ifdef BUILDING_ROS2
void LdsLidar::OnDeviceDiscovered(uint32_t handle, const LivoxLidarInfo* info,
                                  void* client_data) {
  auto* self = static_cast<LdsLidar*>(client_data);
  if (self == nullptr || info == nullptr) return;

  try {
    robodog_livox_session::DeviceDiscoveryRecord record{};
    record.handle = handle;
    record.device_type = info->dev_type;
    std::memcpy(record.serial_number.data(), info->sn,
                record.serial_number.size());
    // Keep this detection-I/O callback bounded: no query, parsing, logging,
    // allocation, borrowed-pointer retention, or blocking wait.
    (void)self->discovery_queue_.try_push(record);
  } catch (...) {
    // Never let a C++ exception cross the SDK's C callback boundary.
  }
}

void LdsLidar::OnInternalInfo(livox_status status, uint32_t handle,
                              const uint8_t* response_data,
                              uint32_t response_size, void* client_data) {
  auto* context = static_cast<MetadataQueryContext*>(client_data);
  if (context == nullptr || context->owner == nullptr) return;
  LdsLidar* self = context->owner;

  try {
    if (status != kLivoxLidarStatusSuccess || handle != context->handle) {
      self->FailMetadataQuery(
          context->handle, context->request_generation,
          robodog_livox_session::RegistryError::InvalidResponse,
          "SDK internal-info callback failed or returned a mismatched handle");
      return;
    }

    const auto owned = robodog_livox_session::copy_callback_response(
        response_data, response_size);
    if (!owned.accepted) {
      self->FailMetadataQuery(context->handle, context->request_generation,
                              owned.error, owned.detail);
      return;
    }

    self->CompleteMetadataQuery(
        context->handle, context->request_generation, owned.bytes);
  } catch (const std::exception& error) {
    try {
      self->FailMetadataQuery(
          context->handle, context->request_generation,
          robodog_livox_session::RegistryError::InvalidResponse,
          std::string("exception in SDK metadata callback: ") + error.what());
    } catch (...) {
      // Do not allow an exception to cross the SDK callback boundary.
    }
  } catch (...) {
    try {
      self->FailMetadataQuery(
          context->handle, context->request_generation,
          robodog_livox_session::RegistryError::InvalidResponse,
          "unknown exception in SDK metadata callback");
    } catch (...) {
      // Do not allow an exception to cross the SDK callback boundary.
    }
  }
}

void LdsLidar::MetadataQueryWorker() {
  robodog_livox_session::DeviceDiscoveryRecord record{};
  while (discovery_queue_.wait_pop(record)) {
    try {
      QueryDiscoveredDevice(record);
    } catch (const std::exception& error) {
      std::cout << "Livox metadata worker failed for handle " << record.handle
                << ": " << error.what() << std::endl;
    } catch (...) {
      std::cout << "Livox metadata worker failed for handle " << record.handle
                << " with unknown exception" << std::endl;
    }
  }
}

void LdsLidar::QueryDiscoveredDevice(
    const robodog_livox_session::DeviceDiscoveryRecord& record) {
  // This initial adapter performs one query attempt per handle, without retry.
  if (!queried_handles_.insert(record.handle).second) return;

  const auto serial_end = std::find(
      record.serial_number.begin(), record.serial_number.end(),
      static_cast<std::uint8_t>(0));
  const std::string expected_serial(
      reinterpret_cast<const char*>(record.serial_number.data()),
      static_cast<std::size_t>(serial_end - record.serial_number.begin()));

  const auto begin = BeginMetadataQuery(
      record.handle, expected_serial, record.device_type);
  if (!begin.accepted) {
    std::cout << "Livox metadata query not started for handle "
              << record.handle << ": " << begin.detail << std::endl;
    return;
  }

  try {
    auto context = std::make_unique<MetadataQueryContext>();
    context->owner = this;
    context->handle = record.handle;
    context->request_generation = begin.request_generation;
    MetadataQueryContext* callback_context = context.get();

    // Keep pointee addresses stable until SDK Uninit has drained all callbacks.
    metadata_query_contexts_.push_back(std::move(context));

    const livox_status request_status = QueryLivoxLidarInternalInfoWithSize(
        record.handle, &LdsLidar::OnInternalInfo, callback_context);
    if (request_status != kLivoxLidarStatusSuccess) {
      FailMetadataQuery(
          record.handle, begin.request_generation,
          robodog_livox_session::RegistryError::InvalidResponse,
          "SDK rejected the size-aware internal-info query request");
    }
  } catch (const std::exception& error) {
    FailMetadataQuery(
        record.handle, begin.request_generation,
        robodog_livox_session::RegistryError::InvalidResponse,
        std::string("unable to create SDK query context: ") + error.what());
  } catch (...) {
    FailMetadataQuery(
        record.handle, begin.request_generation,
        robodog_livox_session::RegistryError::InvalidResponse,
        "unable to create SDK query context");
  }
}

void LdsLidar::StopMetadataQueryWorker() {
  const std::size_t discarded = discovery_queue_.close_and_discard();
  if (metadata_query_worker_.joinable()) metadata_query_worker_.join();
  const std::uint64_t overflows = discovery_queue_.overflow_count();
  if (discarded != 0 || overflows != 0) {
    std::cout << "Livox discovery queue shutdown: discarded=" << discarded
              << " overflowed=" << overflows << std::endl;
  }
}
#endif
'''
    edit(
        source,
        "LdsLidar::~LdsLidar() {}\n\nvoid LdsLidar::ResetLdsLidar(void) { ResetLds(kSourceRawLidar); }",
        "LdsLidar::~LdsLidar() {}\n\n"
        + worker_implementation
        + "\nvoid LdsLidar::ResetLdsLidar(void) { ResetLds(kSourceRawLidar); }",
        "LdsLidar discovery/query worker implementations",
    )

    edit(
        source,
        "  // SDK initialization\n  if (!LivoxLidarSdkInit(path_.c_str())) {",
        "#ifdef BUILDING_ROS2\n"
        "  // Discovery callbacks may occur during Init, so buffer before SDK start.\n"
        "  discovery_queue_.open();\n"
        "  metadata_query_contexts_.clear();\n"
        "  queried_handles_.clear();\n"
        "  SetLivoxLidarDeviceDiscoveredCallback(&LdsLidar::OnDeviceDiscovered, this);\n"
        "#endif\n"
        "  // SDK initialization\n  if (!LivoxLidarSdkInit(path_.c_str())) {",
        "register discovery callback before SDK Init",
    )
    edit(
        source,
        '    std::cout << "Failed to init livox lidar sdk." << std::endl;\n'
        "    return false;",
        '    std::cout << "Failed to init livox lidar sdk." << std::endl;\n'
        "#ifdef BUILDING_ROS2\n"
        "    StopMetadataQueryWorker();\n"
        "    metadata_query_contexts_.clear();\n"
        "#endif\n"
        "    return false;",
        "close discovery queue on SDK Init failure",
    )
    edit(
        source,
        "  // fill in lidar devices\n",
        "#ifdef BUILDING_ROS2\n"
        "  try {\n"
        "    metadata_query_worker_ = std::thread(&LdsLidar::MetadataQueryWorker, this);\n"
        "  } catch (const std::exception& error) {\n"
        "    std::cout << \"Failed to start Livox metadata query worker: \"\n"
        "              << error.what() << std::endl;\n"
        "    StopMetadataQueryWorker();\n"
        "    LivoxLidarSdkUninit();\n"
        "    metadata_query_contexts_.clear();\n"
        "    return false;\n"
        "  } catch (...) {\n"
        "    std::cout << \"Failed to start Livox metadata query worker.\"\n"
        "              << std::endl;\n"
        "    StopMetadataQueryWorker();\n"
        "    LivoxLidarSdkUninit();\n"
        "    metadata_query_contexts_.clear();\n"
        "    return false;\n"
        "  }\n"
        "#endif\n"
        "  // fill in lidar devices\n",
        "start metadata worker only after SDK Init",
    )
    edit(
        source,
        "  if (lidar_summary_info_.lidar_type & kLivoxLidarType) {\n"
        "    LivoxLidarSdkUninit();\n"
        '    printf("Livox Lidar SDK Deinit completely!\\n");\n'
        "  }\n\n"
        "  return 0;",
        "#ifdef BUILDING_ROS2\n"
        "  StopMetadataQueryWorker();\n"
        "#endif\n"
        "  if (lidar_summary_info_.lidar_type & kLivoxLidarType) {\n"
        "    LivoxLidarSdkUninit();\n"
        '    printf("Livox Lidar SDK Deinit completely!\\n");\n'
        "  }\n"
        "#ifdef BUILDING_ROS2\n"
        "  // SDK Patch 0002 drains IO callbacks before returning from Uninit.\n"
        "  metadata_query_contexts_.clear();\n"
        "  queried_handles_.clear();\n"
        "#endif\n"
        "  is_initialized_ = false;\n"
        "  return 0;",
        "join query worker before SDK Uninit and retain contexts through drain",
    )

    subprocess.run(
        [
            "git", "-c",
            "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
            "-C", str(driver), "diff", "--check",
        ],
        check=True,
    )
    print("Patched SDK discovery/query lifecycle added to the base-overlaid pinned driver.")
    print("Discovery callback copies only handle/device type/fixed 16-byte SN to a bounded queue.")
    print("Metadata queries start after SDK Init; callback contexts remain until SDK Uninit returns.")
    print("sample_admission_allowed remains false; no reboot epoch or Point-LIO re-arm is added.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    parser.add_argument("--repo-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    driver = args.driver_root.resolve()
    repo = args.repo_root.resolve()
    check_preconditions(driver)
    add_overlay(driver, repo)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
