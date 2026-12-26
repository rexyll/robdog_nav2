#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace robodog_livox_session {

constexpr std::uint16_t kKeySn = 0x8000;
constexpr std::uint16_t kKeyPowerUpCnt = 0x8008;
constexpr std::uint16_t kKeyLocalTimeNow = 0x8009;
constexpr std::uint16_t kKeyLastSyncTime = 0x800A;
constexpr std::uint16_t kKeyTimeOffset = 0x800B;
constexpr std::uint16_t kKeyTimeSyncType = 0x800C;

struct Parameter {
  std::uint16_t key{0};
  std::vector<std::uint8_t> value;
};

enum class ParseError {
  None, NullInput, TruncatedHeader, DeviceRejected,
  TruncatedParameterHeader, TruncatedParameterValue, DuplicateKey,
  TrailingBytes, MissingRequiredKey, IncorrectValueLength
};

struct InternalInfo {
  std::string serial_number;
  std::uint32_t powerup_count{0};
  std::uint64_t local_time_now{0};
  std::uint64_t last_sync_time{0};
  // Preserve exact wire bits; do not depend on host alignment or byte order.
  std::uint64_t time_offset_bits{0};
  std::uint8_t time_sync_type{0};
  std::vector<Parameter> parameters;
};

struct ParseResult {
  ParseError error{ParseError::None};
  std::string detail;
  std::uint8_t ret_code{0};
  std::uint16_t parameter_count{0};
  InternalInfo info;
  explicit operator bool() const noexcept { return error == ParseError::None; }
};

// Parses the complete packed callback response: ret_code (1 byte),
// param_num (uint16 little-endian), then exactly param_num TLVs.
// Each TLV is key (uint16 LE), length (uint16 LE), and value bytes.
// size MUST be the actual response length from a transport boundary that
// knows it. The Livox SDK query callback itself does not expose that length;
// never infer it from param_num or the response pointer.
ParseResult parse_internal_info_response(const std::uint8_t* data,
                                         std::size_t size);
const char* to_string(ParseError error) noexcept;

}  // namespace robodog_livox_session
