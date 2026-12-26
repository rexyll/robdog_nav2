#include "robodog_livox_session/sample_association.hpp"

#include <limits>
#include <utility>

namespace robodog_livox_session {

CaptureAssociationResult SampleAssociationTracker::capture(
    std::uint32_t handle, SampleAssociation& output) {
  // Serialize snapshot acquisition with sequence assignment so the sequence
  // order also orders the metadata observations made by this tracker.
  std::lock_guard<std::mutex> lock(mutex_);
  MetadataSnapshot snapshot;
  if (!registry_.snapshot(handle, snapshot)) {
    return {false, AssociationError::MetadataUnavailable,
            "no metadata registry entry exists for this SDK handle"};
  }

  std::uint64_t& sequence = next_sequence_[handle];
  if (sequence == std::numeric_limits<std::uint64_t>::max()) {
    return {false, AssociationError::SequenceExhausted,
            "per-handle ingress sequence counter exhausted"};
  }
  ++sequence;

  SampleAssociation captured;
  captured.handle = handle;
  captured.metadata_request_generation = snapshot.request_generation;
  captured.ingress_sequence = sequence;
  captured.metadata_state = snapshot.state;
  captured.serial_number = snapshot.serial_number;
  captured.powerup_count = snapshot.powerup_count;
  captured.time_sync_type = snapshot.time_sync_type;
  captured.metadata_validated =
      snapshot.state == MetadataState::MetadataValidated;
  // Query metadata is not an ingress barrier. Keep this false for every state.
  captured.sample_admission_allowed = false;
  output = std::move(captured);
  return {true, AssociationError::None, {}};
}

}  // namespace robodog_livox_session
