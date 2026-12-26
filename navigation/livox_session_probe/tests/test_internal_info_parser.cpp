#include "robodog_livox_session/internal_info_parser.hpp"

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

Bytes make_valid_response(bool include_unknown = true) {
  Bytes out{0, 0, 0};
  std::uint16_t count = 6;
  if (include_unknown) ++count;
  out[1] = static_cast<std::uint8_t>(count & 0xFFU);
  out[2] = static_cast<std::uint8_t>(count >> 8U);

  const std::string sn = "LIVOXSN123456789";  // exactly 16 bytes
  append_tlv(out, kKeySn, Bytes(sn.begin(), sn.end()));
  append_tlv(out, kKeyPowerUpCnt, {0x78, 0x56, 0x34, 0x12});
  append_tlv(out, kKeyLocalTimeNow,
             {1, 2, 3, 4, 5, 6, 7, 8});
  append_tlv(out, kKeyLastSyncTime,
             {8, 7, 6, 5, 4, 3, 2, 1});
  append_tlv(out, kKeyTimeOffset,
             {0xFF, 0xEE, 0xDD, 0xCC, 0xBB, 0xAA, 0x99, 0x88});
  append_tlv(out, kKeyTimeSyncType, {2});
  if (include_unknown) append_tlv(out, 0x8123, {0xAA, 0xBB, 0xCC});
  return out;
}

ParseResult parse(const Bytes& bytes) {
  return parse_internal_info_response(bytes.data(), bytes.size());
}

void test_valid_response_and_unknown_key() {
  const auto bytes = make_valid_response();
  const auto result = parse(bytes);
  require(static_cast<bool>(result), "valid response rejected: " + result.detail);
  require(result.info.serial_number == "LIVOXSN123456789", "SN decode mismatch");
  require(result.info.powerup_count == 0x12345678U, "powerup count endian mismatch");
  require(result.info.local_time_now == 0x0807060504030201ULL,
          "local time endian mismatch");
  require(result.info.last_sync_time == 0x0102030405060708ULL,
          "last sync endian mismatch");
  require(result.info.time_offset_bits == 0x8899AABBCCDDEEFFULL,
          "time offset wire bits mismatch");
  require(result.info.time_sync_type == 2, "time sync type mismatch");
  require(result.info.parameters.size() == 7, "raw parameter preservation mismatch");
  require(result.info.parameters.back().key == 0x8123 &&
          result.info.parameters.back().value == Bytes({0xAA, 0xBB, 0xCC}),
          "unknown key was not preserved");
}

void test_null_and_truncated_response_header() {
  require(parse_internal_info_response(nullptr, 3).error == ParseError::NullInput,
          "null pointer accepted");
  const Bytes short_header{0, 0};
  require(parse(short_header).error == ParseError::TruncatedHeader,
          "short response header accepted");
}

void test_device_rejection() {
  auto bytes = make_valid_response();
  bytes[0] = 7;
  const auto result = parse(bytes);
  require(result.error == ParseError::DeviceRejected && result.ret_code == 7,
          "non-zero ret_code accepted");
}

void test_declared_count_is_bounded_before_allocation() {
  const Bytes bytes{0, 0xFF, 0xFF};
  require(parse(bytes).error == ParseError::TruncatedParameterHeader,
          "unbounded param_num accepted");
}

void test_truncated_tlv_header() {
  const Bytes bytes{0, 1, 0, 0x00, 0x80};
  require(parse(bytes).error == ParseError::TruncatedParameterHeader,
          "truncated TLV header accepted");
}

void test_truncated_tlv_value() {
  const Bytes bytes{0, 1, 0, 0x08, 0x80, 4, 0, 0x01, 0x02};
  require(parse(bytes).error == ParseError::TruncatedParameterValue,
          "truncated TLV value accepted");
}

void test_duplicate_key_rejected() {
  Bytes bytes{0, 2, 0};
  append_tlv(bytes, 0x9000, {1});
  append_tlv(bytes, 0x9000, {2});
  require(parse(bytes).error == ParseError::DuplicateKey,
          "duplicate key accepted");
}

void test_trailing_bytes_rejected() {
  auto bytes = make_valid_response();
  bytes.push_back(0xEE);
  require(parse(bytes).error == ParseError::TrailingBytes,
          "trailing bytes accepted");
}

void test_missing_required_key_rejected() {
  Bytes bytes{0, 1, 0};
  append_tlv(bytes, 0x8123, {1});
  require(parse(bytes).error == ParseError::MissingRequiredKey,
          "missing required key accepted");
}

void test_incorrect_required_lengths_rejected() {
  auto bytes = make_valid_response(false);
  // First TLV is SN. Its length field begins at response offset 5.
  bytes[5] = 15;
  bytes[6] = 0;
  bytes.erase(bytes.begin() + 3 + 4 + 15);
  require(parse(bytes).error == ParseError::IncorrectValueLength,
          "incorrect SN length accepted");
}

int main() {
  try {
    test_valid_response_and_unknown_key();
    test_null_and_truncated_response_header();
    test_device_rejection();
    test_declared_count_is_bounded_before_allocation();
    test_truncated_tlv_header();
    test_truncated_tlv_value();
    test_duplicate_key_rejected();
    test_trailing_bytes_rejected();
    test_missing_required_key_rejected();
    test_incorrect_required_lengths_rejected();
    std::cout << "10 Livox internal-info parser test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
