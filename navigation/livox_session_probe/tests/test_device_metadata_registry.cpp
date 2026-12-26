#include "robodog_livox_session/device_metadata_registry.hpp"

#include <cstdint>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace robodog_livox_session;
using Bytes = std::vector<std::uint8_t>;

void require(bool condition, const std::string& message) {
  if (!condition) throw std::runtime_error(message);
}

void append_u16(Bytes& out, std::uint16_t value) {
  out.push_back(static_cast<std::uint8_t>(value & 0xFFU));
  out.push_back(static_cast<std::uint8_t>((value >> 8U) & 0xFFU));
}

void append_tlv(Bytes& out, std::uint16_t key, const Bytes& value) {
  append_u16(out, key);
  append_u16(out, static_cast<std::uint16_t>(value.size()));
  out.insert(out.end(), value.begin(), value.end());
}

Bytes make_valid_response() {
  Bytes out{0, 6, 0};
  const std::string sn = "LIVOXSN123456789";
  append_tlv(out, kKeySn, Bytes(sn.begin(), sn.end()));
  append_tlv(out, kKeyPowerUpCnt, {0x78, 0x56, 0x34, 0x12});
  append_tlv(out, kKeyLocalTimeNow, {1, 2, 3, 4, 5, 6, 7, 8});
  append_tlv(out, kKeyLastSyncTime, {8, 7, 6, 5, 4, 3, 2, 1});
  append_tlv(out, kKeyTimeOffset, {0xFF, 0xEE, 0xDD, 0xCC, 0xBB, 0xAA, 0x99, 0x88});
  append_tlv(out, kKeyTimeSyncType, {2});
  return out;
}

void test_callback_copy_owns_borrowed_bytes() {
  auto callback_buffer = make_valid_response();
  const auto copied = copy_callback_response(callback_buffer.data(),
                                              callback_buffer.size());
  require(copied.accepted && copied.bytes == callback_buffer,
          "callback response was not copied");
  callback_buffer.assign(callback_buffer.size(), 0xEE);
  require(copied.bytes == make_valid_response(),
          "owned response changed after borrowed buffer mutation");
}

void test_callback_copy_rejects_null_empty_and_oversize() {
  require(copy_callback_response(nullptr, 3).error == RegistryError::InvalidResponse,
          "null callback pointer accepted");
  const Bytes empty;
  require(copy_callback_response(empty.data(), 0).error == RegistryError::InvalidResponse,
          "empty callback response accepted");
  Bytes huge(kMaxInternalInfoResponseBytes + 1, 0);
  require(copy_callback_response(huge.data(), huge.size()).error ==
              RegistryError::ResponseTooLarge,
          "oversized callback response accepted");
}

void test_valid_metadata_is_not_sample_admission() {
  DeviceMetadataRegistry registry;
  const auto begin = registry.begin_mid360_query(17, "LIVOXSN123456789",
                                                  kMid360DeviceType);
  require(begin.accepted && begin.request_generation == 1,
          "MID-360 query did not enter pending state");

  MetadataSnapshot pending;
  require(registry.snapshot(17, pending), "pending snapshot missing");
  require(pending.state == MetadataState::QueryPending,
          "device not marked query pending");
  require(!pending.sample_admission_allowed,
          "pending query incorrectly admits samples");

  const auto owned = copy_callback_response(
      make_valid_response().data(), make_valid_response().size());
  // The temporary expression above is intentionally not used as callback
  // storage: construct a stable owned vector for the completion path.
  const auto response = make_valid_response();
  const auto result = registry.complete_mid360_query(17, begin.request_generation,
                                                       response);
  require(result.accepted, "valid metadata query rejected: " + result.detail);

  MetadataSnapshot validated;
  require(registry.snapshot(17, validated), "validated snapshot missing");
  require(validated.state == MetadataState::MetadataValidated,
          "metadata state not validated");
  require(validated.serial_number == "LIVOXSN123456789",
          "serial number not retained");
  require(validated.powerup_count == 0x12345678U,
          "powerup counter not retained");
  require(validated.time_sync_type == 2, "time sync type not retained");
  require(!validated.sample_admission_allowed,
          "metadata query incorrectly authorized sample admission");
  (void)owned;
}

void test_stale_completion_cannot_overwrite_new_query() {
  DeviceMetadataRegistry registry;
  const auto first = registry.begin_mid360_query(23, "LIVOXSN123456789",
                                                  kMid360DeviceType);
  const auto second = registry.begin_mid360_query(23, "LIVOXSN123456789",
                                                   kMid360DeviceType);
  require(first.accepted && second.accepted &&
              second.request_generation == first.request_generation + 1,
          "query generations did not advance");

  const auto response = make_valid_response();
  const auto stale = registry.complete_mid360_query(23, first.request_generation,
                                                      response);
  require(!stale.accepted && stale.error == RegistryError::StaleCompletion,
          "stale completion was accepted");

  MetadataSnapshot snapshot;
  require(registry.snapshot(23, snapshot), "snapshot missing");
  require(snapshot.state == MetadataState::QueryPending &&
              snapshot.request_generation == second.request_generation,
          "stale completion changed current query state");
}

void test_serial_mismatch_faults_device() {
  DeviceMetadataRegistry registry;
  const auto begin = registry.begin_mid360_query(29, "EXPECTED-SERIAL",
                                                  kMid360DeviceType);
  const auto response = make_valid_response();
  const auto result = registry.complete_mid360_query(29, begin.request_generation,
                                                       response);
  require(!result.accepted && result.error == RegistryError::SerialMismatch,
          "serial mismatch accepted");

  MetadataSnapshot snapshot;
  require(registry.snapshot(29, snapshot), "snapshot missing");
  require(snapshot.state == MetadataState::Faulted &&
              snapshot.serial_number.empty() &&
              !snapshot.sample_admission_allowed,
          "serial mismatch did not fail closed");
}

void test_invalid_response_and_query_failure_fault_device() {
  DeviceMetadataRegistry registry;
  const auto begin = registry.begin_mid360_query(31, "LIVOXSN123456789",
                                                  kMid360DeviceType);
  const Bytes malformed{0, 0, 0};
  const auto result = registry.complete_mid360_query(31, begin.request_generation,
                                                       malformed);
  require(!result.accepted && result.error == RegistryError::InvalidResponse,
          "malformed response accepted");

  MetadataSnapshot snapshot;
  require(registry.snapshot(31, snapshot) &&
              snapshot.state == MetadataState::Faulted,
          "malformed response did not fault device");

  const auto retry = registry.begin_mid360_query(31, "LIVOXSN123456789",
                                                  kMid360DeviceType);
  require(retry.accepted, "retry query did not start");
  const auto failed = registry.fail_query(31, retry.request_generation,
                                          RegistryError::InvalidResponse,
                                          "synthetic timeout");
  require(failed.accepted, "matching query failure not applied");
  require(registry.snapshot(31, snapshot) &&
              snapshot.state == MetadataState::Faulted &&
              snapshot.detail == "synthetic timeout",
          "query failure did not preserve fail-closed state");
}

void test_wrong_device_type_rejected() {
  DeviceMetadataRegistry registry;
  const auto begin = registry.begin_mid360_query(37, "LIVOXSN123456789", 35);
  require(!begin.accepted && begin.error == RegistryError::InvalidDeviceType,
          "MID360s device type incorrectly accepted by MID-360 parser");
  MetadataSnapshot snapshot;
  require(registry.snapshot(37, snapshot) &&
              snapshot.state == MetadataState::Faulted,
          "wrong device type did not fault registry entry");
}

int main() {
  try {
    test_callback_copy_owns_borrowed_bytes();
    test_callback_copy_rejects_null_empty_and_oversize();
    test_valid_metadata_is_not_sample_admission();
    test_stale_completion_cannot_overwrite_new_query();
    test_serial_mismatch_faults_device();
    test_invalid_response_and_query_failure_fault_device();
    test_wrong_device_type_rejected();
    std::cout << "7 Livox device metadata registry test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
