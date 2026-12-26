#include "robodog_livox_session/device_metadata_registry.hpp"

#include <limits>
#include <utility>

namespace robodog_livox_session {
namespace {

CompletionResult rejected(RegistryError error, const std::string& detail) {
  return CompletionResult{false, error, detail};
}

void clear_validated_metadata(MetadataSnapshot& snapshot) {
  snapshot.serial_number.clear();
  snapshot.powerup_count = 0;
  snapshot.local_time_now = 0;
  snapshot.last_sync_time = 0;
  snapshot.time_offset_bits = 0;
  snapshot.time_sync_type = 0;
}

}  // namespace

OwnedResponseCopy copy_callback_response(const std::uint8_t* borrowed_data,
                                         std::size_t response_size) {
  if (borrowed_data == nullptr || response_size == 0) {
    return {false, RegistryError::InvalidResponse,
            "SDK callback supplied a null or empty response", {}};
  }
  if (response_size > kMaxInternalInfoResponseBytes) {
    return {false, RegistryError::ResponseTooLarge,
            "SDK callback response exceeds configured maximum size", {}};
  }

  OwnedResponseCopy result;
  result.bytes.assign(borrowed_data, borrowed_data + response_size);
  result.accepted = true;
  return result;
}

BeginQueryResult DeviceMetadataRegistry::begin_mid360_query(
    std::uint32_t handle, const std::string& expected_serial_number,
    std::uint8_t device_type) {
  std::lock_guard<std::mutex> lock(mutex_);
  Entry& entry = entries_[handle];

  if (device_type != kMid360DeviceType) {
    entry.snapshot.handle = handle;
    entry.snapshot.state = MetadataState::Faulted;
    entry.snapshot.last_error = RegistryError::InvalidDeviceType;
    entry.snapshot.detail =
        "this parser supports MID-360 device type 9 only";
    entry.expected_device_type = device_type;
    clear_validated_metadata(entry.snapshot);
    return {false, entry.snapshot.request_generation,
            RegistryError::InvalidDeviceType, entry.snapshot.detail};
  }

  if (expected_serial_number.empty()) {
    entry.snapshot.handle = handle;
    entry.snapshot.state = MetadataState::Faulted;
    entry.snapshot.last_error = RegistryError::SerialMismatch;
    entry.snapshot.detail = "expected serial number is empty";
    entry.expected_device_type = device_type;
    clear_validated_metadata(entry.snapshot);
    return {false, entry.snapshot.request_generation,
            RegistryError::SerialMismatch, entry.snapshot.detail};
  }

  if (entry.snapshot.request_generation ==
      std::numeric_limits<std::uint64_t>::max()) {
    entry.snapshot.handle = handle;
    entry.snapshot.state = MetadataState::Faulted;
    entry.snapshot.last_error = RegistryError::GenerationExhausted;
    entry.snapshot.detail = "query generation counter exhausted";
    clear_validated_metadata(entry.snapshot);
    return {false, entry.snapshot.request_generation,
            RegistryError::GenerationExhausted, entry.snapshot.detail};
  }

  ++entry.snapshot.request_generation;
  entry.snapshot.handle = handle;
  entry.snapshot.state = MetadataState::QueryPending;
  entry.snapshot.expected_serial_number = expected_serial_number;
  entry.snapshot.last_error = RegistryError::None;
  entry.snapshot.detail.clear();
  entry.expected_device_type = device_type;
  clear_validated_metadata(entry.snapshot);

  return {true, entry.snapshot.request_generation, RegistryError::None, {}};
}

CompletionResult DeviceMetadataRegistry::complete_mid360_query(
    std::uint32_t handle, std::uint64_t request_generation,
    const std::vector<std::uint8_t>& owned_response) {
  const bool response_too_large =
      owned_response.size() > kMaxInternalInfoResponseBytes;
  ParseResult parsed;
  if (!response_too_large) {
    parsed = parse_internal_info_response(owned_response.data(),
                                          owned_response.size());
  }

  std::lock_guard<std::mutex> lock(mutex_);
  const auto it = entries_.find(handle);
  if (it == entries_.end()) {
    return rejected(RegistryError::UnknownHandle,
                    "query completion has no matching device entry");
  }

  MetadataSnapshot& snapshot = it->second.snapshot;
  if (snapshot.state != MetadataState::QueryPending ||
      snapshot.request_generation != request_generation) {
    return rejected(RegistryError::StaleCompletion,
                    "query completion does not match the pending generation");
  }

  if (response_too_large) {
    snapshot.state = MetadataState::Faulted;
    snapshot.last_error = RegistryError::ResponseTooLarge;
    snapshot.detail = "internal-info response exceeds configured maximum size";
    clear_validated_metadata(snapshot);
    return rejected(snapshot.last_error, snapshot.detail);
  }

  if (!parsed) {
    snapshot.state = MetadataState::Faulted;
    snapshot.last_error = RegistryError::InvalidResponse;
    snapshot.detail = std::string("internal-info response rejected: ") +
                      to_string(parsed.error) + ": " + parsed.detail;
    clear_validated_metadata(snapshot);
    return rejected(snapshot.last_error, snapshot.detail);
  }

  if (parsed.info.serial_number != snapshot.expected_serial_number) {
    snapshot.state = MetadataState::Faulted;
    snapshot.last_error = RegistryError::SerialMismatch;
    snapshot.detail = "response serial number does not match discovered device";
    clear_validated_metadata(snapshot);
    return rejected(snapshot.last_error, snapshot.detail);
  }

  snapshot.serial_number = parsed.info.serial_number;
  snapshot.powerup_count = parsed.info.powerup_count;
  snapshot.local_time_now = parsed.info.local_time_now;
  snapshot.last_sync_time = parsed.info.last_sync_time;
  snapshot.time_offset_bits = parsed.info.time_offset_bits;
  snapshot.time_sync_type = parsed.info.time_sync_type;
  snapshot.state = MetadataState::MetadataValidated;
  snapshot.last_error = RegistryError::None;
  snapshot.detail.clear();

  // A valid query proves only that metadata was received and parsed. It does
  // not prove that queued/in-flight point and IMU samples belong to this
  // response's device epoch.
  snapshot.sample_admission_allowed = false;
  return {true, RegistryError::None, {}};
}

CompletionResult DeviceMetadataRegistry::fail_query(
    std::uint32_t handle, std::uint64_t request_generation,
    RegistryError error, const std::string& detail) {
  std::lock_guard<std::mutex> lock(mutex_);
  const auto it = entries_.find(handle);
  if (it == entries_.end()) {
    return rejected(RegistryError::UnknownHandle,
                    "query failure has no matching device entry");
  }

  MetadataSnapshot& snapshot = it->second.snapshot;
  if (snapshot.state != MetadataState::QueryPending ||
      snapshot.request_generation != request_generation) {
    return rejected(RegistryError::StaleCompletion,
                    "query failure does not match the pending generation");
  }

  snapshot.state = MetadataState::Faulted;
  snapshot.last_error = error == RegistryError::None
                            ? RegistryError::InvalidResponse
                            : error;
  snapshot.detail = detail;
  clear_validated_metadata(snapshot);
  return {true, snapshot.last_error, snapshot.detail};
}

void DeviceMetadataRegistry::fault_device(std::uint32_t handle,
                                          const std::string& detail) {
  std::lock_guard<std::mutex> lock(mutex_);
  Entry& entry = entries_[handle];
  entry.snapshot.handle = handle;
  entry.snapshot.state = MetadataState::Faulted;
  entry.snapshot.last_error = RegistryError::InvalidResponse;
  entry.snapshot.detail = detail;
  clear_validated_metadata(entry.snapshot);
}

bool DeviceMetadataRegistry::snapshot(std::uint32_t handle,
                                      MetadataSnapshot& output) const {
  std::lock_guard<std::mutex> lock(mutex_);
  const auto it = entries_.find(handle);
  if (it == entries_.end()) {
    return false;
  }
  output = it->second.snapshot;
  return true;
}

}  // namespace robodog_livox_session
