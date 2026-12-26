#pragma once

#include "robodog_livox_session/device_metadata_registry.hpp"

#include <cstdint>
#include <map>
#include <mutex>
#include <string>

namespace robodog_livox_session {

// Per-sample diagnostic association copied at the driver's ingress/storage
// boundary. This is deliberately NOT a reboot epoch or trusted stream token.
struct SampleAssociation {
  std::uint32_t handle{0};
  std::uint64_t metadata_request_generation{0};
  std::uint64_t ingress_sequence{0};
  MetadataState metadata_state{MetadataState::Unknown};
  std::string serial_number;
  std::uint32_t powerup_count{0};
  std::uint8_t time_sync_type{0};
  bool metadata_validated{false};
  bool sample_admission_allowed{false};
};

enum class AssociationError {
  None,
  MetadataUnavailable,
  SequenceExhausted
};

struct CaptureAssociationResult {
  bool accepted{false};
  AssociationError error{AssociationError::None};
  std::string detail;
};

// Assigns a monotonically increasing process-local sequence per SDK handle
// and copies one internally consistent metadata snapshot onto each sample.
// Point-cloud and IMU callers must invoke this at their respective ingress
// storage callbacks, before entering their independent queues.
//
// The sequence only identifies local callback order. It cannot distinguish
// stale UDP/DDS data delivered after a reboot, and never authorizes admission.
class SampleAssociationTracker final {
 public:
  explicit SampleAssociationTracker(const DeviceMetadataRegistry& registry)
      : registry_(registry) {}

  CaptureAssociationResult capture(std::uint32_t handle,
                                   SampleAssociation& output);

 private:
  const DeviceMetadataRegistry& registry_;
  std::mutex mutex_;
  std::map<std::uint32_t, std::uint64_t> next_sequence_;
};

}  // namespace robodog_livox_session
