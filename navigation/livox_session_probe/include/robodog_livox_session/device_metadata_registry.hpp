#pragma once

#include "robodog_livox_session/internal_info_parser.hpp"

#include <cstddef>
#include <cstdint>
#include <map>
#include <mutex>
#include <string>
#include <vector>

namespace robodog_livox_session {

// Livox-SDK2 v1.3.1 device type for MID-360. MID360s (35) uses a
// different internal-info key set and is intentionally not accepted here.
constexpr std::uint8_t kMid360DeviceType = 9;
constexpr std::size_t kMaxInternalInfoResponseBytes = 64U * 1024U;

enum class MetadataState {
  Unknown,
  QueryPending,
  MetadataValidated,
  Faulted
};

enum class RegistryError {
  None,
  InvalidDeviceType,
  GenerationExhausted,
  UnknownHandle,
  StaleCompletion,
  ResponseTooLarge,
  InvalidResponse,
  SerialMismatch
};

struct MetadataSnapshot {
  std::uint32_t handle{0};
  std::uint64_t request_generation{0};
  MetadataState state{MetadataState::Unknown};
  std::string expected_serial_number;
  std::string serial_number;
  std::uint32_t powerup_count{0};
  std::uint64_t local_time_now{0};
  std::uint64_t last_sync_time{0};
  std::uint64_t time_offset_bits{0};
  std::uint8_t time_sync_type{0};
  RegistryError last_error{RegistryError::None};
  std::string detail;

  // Deliberately always false in this component. Query metadata is not an
  // atomic fence for point-cloud/IMU ingress and cannot authorize samples.
  bool sample_admission_allowed{false};
};

struct OwnedResponseCopy {
  bool accepted{false};
  RegistryError error{RegistryError::None};
  std::string detail;
  std::vector<std::uint8_t> bytes;
};

// Call synchronously from the SDK callback. The returned vector owns its
// bytes and never aliases the SDK's borrowed response buffer.
OwnedResponseCopy copy_callback_response(const std::uint8_t* borrowed_data,
                                         std::size_t response_size);

struct BeginQueryResult {
  bool accepted{false};
  std::uint64_t request_generation{0};
  RegistryError error{RegistryError::None};
  std::string detail;
};

struct CompletionResult {
  bool accepted{false};
  RegistryError error{RegistryError::None};
  std::string detail;
};

// Thread-safe diagnostic metadata registry. A generation correlates an async
// query completion with the currently pending request for a handle; it is not
// a device reboot epoch or a cross-process session identifier.
class DeviceMetadataRegistry final {
 public:
  BeginQueryResult begin_mid360_query(std::uint32_t handle,
                                      const std::string& expected_serial_number,
                                      std::uint8_t device_type);

  // The caller must pass an owned copy of callback bytes. Never pass or retain
  // the SDK's borrowed callback pointer beyond the callback's dynamic extent.
  CompletionResult complete_mid360_query(std::uint32_t handle,
                                          std::uint64_t request_generation,
                                          const std::vector<std::uint8_t>& owned_response);

  CompletionResult fail_query(std::uint32_t handle,
                              std::uint64_t request_generation,
                              RegistryError error,
                              const std::string& detail);

  void fault_device(std::uint32_t handle, const std::string& detail);
  bool snapshot(std::uint32_t handle, MetadataSnapshot& output) const;

 private:
  struct Entry {
    MetadataSnapshot snapshot;
    std::uint8_t expected_device_type{0};
  };

  mutable std::mutex mutex_;
  std::map<std::uint32_t, Entry> entries_;
};

}  // namespace robodog_livox_session
