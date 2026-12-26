#include "robodog_livox_session/internal_info_parser.hpp"

#include <algorithm>
#include <sstream>
#include <utility>

namespace robodog_livox_session {
namespace {

std::uint16_t read_u16_le(const std::uint8_t* p) noexcept {
  return static_cast<std::uint16_t>(
      static_cast<std::uint16_t>(p[0]) |
      static_cast<std::uint16_t>(static_cast<std::uint16_t>(p[1]) << 8U));
}

std::uint32_t read_u32_le(const std::uint8_t* p) noexcept {
  return static_cast<std::uint32_t>(p[0]) |
         (static_cast<std::uint32_t>(p[1]) << 8U) |
         (static_cast<std::uint32_t>(p[2]) << 16U) |
         (static_cast<std::uint32_t>(p[3]) << 24U);
}

std::uint64_t read_u64_le(const std::uint8_t* p) noexcept {
  std::uint64_t value = 0;
  for (unsigned int i = 0; i < 8; ++i) {
    value |= static_cast<std::uint64_t>(p[i]) << (i * 8U);
  }
  return value;
}

ParseResult failure(ParseError error, const std::string& detail,
                    std::uint8_t ret_code = 0,
                    std::uint16_t parameter_count = 0) {
  ParseResult result;
  result.error = error;
  result.detail = detail;
  result.ret_code = ret_code;
  result.parameter_count = parameter_count;
  return result;
}

const Parameter* find_parameter(const std::vector<Parameter>& parameters,
                                std::uint16_t key) {
  const auto it = std::find_if(parameters.begin(), parameters.end(),
                               [key](const Parameter& parameter) {
                                 return parameter.key == key;
                               });
  return it == parameters.end() ? nullptr : &*it;
}

}  // namespace

ParseResult parse_internal_info_response(const std::uint8_t* data,
                                         std::size_t size) {
  constexpr std::size_t kResponseHeaderSize = 3;
  constexpr std::size_t kParameterHeaderSize = 4;

  if (data == nullptr) {
    return failure(ParseError::NullInput, "response pointer is null");
  }
  if (size < kResponseHeaderSize) {
    return failure(ParseError::TruncatedHeader, "response header requires 3 bytes");
  }

  const std::uint8_t ret_code = data[0];
  const std::uint16_t parameter_count = read_u16_le(data + 1);
  if (ret_code != 0) {
    return failure(ParseError::DeviceRejected,
                   "device returned non-zero ret_code", ret_code,
                   parameter_count);
  }

  if (static_cast<std::size_t>(parameter_count) >
      (size - kResponseHeaderSize) / kParameterHeaderSize) {
    return failure(ParseError::TruncatedParameterHeader,
                   "param_num exceeds the number of TLV headers that fit in the response",
                   ret_code, parameter_count);
  }

  std::vector<Parameter> parameters;
  parameters.reserve(parameter_count);
  std::size_t offset = kResponseHeaderSize;

  for (std::uint32_t i = 0; i < parameter_count; ++i) {
    if (offset > size || size - offset < kParameterHeaderSize) {
      return failure(ParseError::TruncatedParameterHeader,
                     "truncated TLV header at parameter " + std::to_string(i),
                     ret_code, parameter_count);
    }

    const std::uint16_t key = read_u16_le(data + offset);
    const std::uint16_t value_length = read_u16_le(data + offset + 2);
    offset += kParameterHeaderSize;

    if (std::any_of(parameters.begin(), parameters.end(),
                    [key](const Parameter& parameter) {
                      return parameter.key == key;
                    })) {
      return failure(ParseError::DuplicateKey,
                     "duplicate parameter key " + std::to_string(key),
                     ret_code, parameter_count);
    }
    if (offset > size || size - offset < value_length) {
      return failure(ParseError::TruncatedParameterValue,
                     "truncated value for key " + std::to_string(key),
                     ret_code, parameter_count);
    }

    Parameter parameter;
    parameter.key = key;
    parameter.value.assign(data + offset, data + offset + value_length);
    parameters.push_back(std::move(parameter));
    offset += value_length;
  }

  if (offset != size) {
    return failure(ParseError::TrailingBytes,
                   "response contains bytes beyond declared TLVs", ret_code,
                   parameter_count);
  }

  struct RequiredField {
    std::uint16_t key;
    std::size_t expected_length;
    const char* name;
  };
  constexpr RequiredField required[] = {
      {kKeySn, 16, "SN"},
      {kKeyPowerUpCnt, 4, "powerup_cnt"},
      {kKeyLocalTimeNow, 8, "local_time_now"},
      {kKeyLastSyncTime, 8, "last_sync_time"},
      {kKeyTimeOffset, 8, "time_offset"},
      {kKeyTimeSyncType, 1, "time_sync_type"},
  };

  for (const auto& field : required) {
    const auto* parameter = find_parameter(parameters, field.key);
    if (parameter == nullptr) {
      return failure(ParseError::MissingRequiredKey,
                     std::string("missing required key ") + field.name,
                     ret_code, parameter_count);
    }
    if (parameter->value.size() != field.expected_length) {
      std::ostringstream message;
      message << "key " << field.name << " requires "
              << field.expected_length << " bytes, received "
              << parameter->value.size();
      return failure(ParseError::IncorrectValueLength, message.str(),
                     ret_code, parameter_count);
    }
  }

  ParseResult result;
  result.ret_code = ret_code;
  result.parameter_count = parameter_count;
  result.info.parameters = std::move(parameters);

  const auto* sn = find_parameter(result.info.parameters, kKeySn);
  const auto sn_end = std::find(sn->value.begin(), sn->value.end(), 0);
  result.info.serial_number.assign(sn->value.begin(), sn_end);
  result.info.powerup_count =
      read_u32_le(find_parameter(result.info.parameters, kKeyPowerUpCnt)->value.data());
  result.info.local_time_now =
      read_u64_le(find_parameter(result.info.parameters, kKeyLocalTimeNow)->value.data());
  result.info.last_sync_time =
      read_u64_le(find_parameter(result.info.parameters, kKeyLastSyncTime)->value.data());
  result.info.time_offset_bits =
      read_u64_le(find_parameter(result.info.parameters, kKeyTimeOffset)->value.data());
  result.info.time_sync_type =
      find_parameter(result.info.parameters, kKeyTimeSyncType)->value[0];
  return result;
}

const char* to_string(ParseError error) noexcept {
  switch (error) {
    case ParseError::None: return "none";
    case ParseError::NullInput: return "null_input";
    case ParseError::TruncatedHeader: return "truncated_header";
    case ParseError::DeviceRejected: return "device_rejected";
    case ParseError::TruncatedParameterHeader: return "truncated_parameter_header";
    case ParseError::TruncatedParameterValue: return "truncated_parameter_value";
    case ParseError::DuplicateKey: return "duplicate_key";
    case ParseError::TrailingBytes: return "trailing_bytes";
    case ParseError::MissingRequiredKey: return "missing_required_key";
    case ParseError::IncorrectValueLength: return "incorrect_value_length";
  }
  return "unknown";
}

}  // namespace robodog_livox_session
