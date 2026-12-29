# Livox per-sample ROS association contract (design)

## Status and scope

This document defines the ROS 2 companion-message contract for the diagnostic
per-sample association already captured by the pinned Driver overlay. It is a
design contract, not an implementation or hardware-validation claim.

Target upstream Driver:
- Repository: `Livox-SDK/livox_ros_driver2`
- Exact commit: `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`
- ROS edition: ROS 2 (Jazzy build path)

The existing `livox/lidar` (CustomMsg or PointCloud2) and `livox/imu`
(sensor_msgs/Imu) topics remain unchanged. Association is published on
separate companion topics so standard message types and existing subscribers
remain compatible.

## Message schema

Proposed generated interface: `msg/SampleAssociation.msg`

```text
# Header copied from the exact associated data message.
std_msgs/Header header

# SDK-local device handle; not a serial number or reboot epoch.
uint32 handle

# Correlates an asynchronous metadata query only.
uint64 metadata_request_generation

# Monotonic process-local ingress order per SDK handle.
# Shared by point-cloud and IMU ingress; not a reboot epoch/session ID.
uint64 ingress_sequence

# Stable wire values; do not serialize the C++ enum ordinal implicitly.
uint8 METADATA_UNKNOWN=0
uint8 METADATA_QUERY_PENDING=1
uint8 METADATA_VALIDATED=2
uint8 METADATA_FAULTED=3
uint8 metadata_state

# Diagnostic metadata snapshot captured at ingress.
string serial_number
uint32 powerup_count
uint8 time_sync_type
bool metadata_validated

# Reserved fail-closed invariant. Must remain false in this component.
bool sample_admission_allowed
```

The C++ `MetadataState` maps explicitly to the constants above. A future
message change must preserve these numeric assignments or introduce a new
versioned interface; it must not rely on compiler enum representation.

## Pairing and topic rules

Publish exactly one association message for each successfully published
point-cloud storage packet and each successfully published IMU sample:

- Point cloud: `livox/lidar_association` alongside the existing
  `livox/lidar` topic.
- IMU: `livox/imu_association` alongside the existing `livox/imu` topic.
- In multi-topic mode, use the same per-device topic suffix as the matching
  data publisher, with `_association` appended to the base topic name.

The association `header.stamp` must equal the associated data message's
header stamp exactly. Its `header.frame_id` must equal that data message's
frame_id. For point clouds this is the packet base time and configured
frame_id; for IMU it is the IMU sample timestamp and the driver's IMU frame
identifier. The association is copied from the same dequeued
`StoragePacket::association` or `ImuData::association` as the data message;
do not recapture registry state in the ROS publishing thread.

The authoritative join key is the pair `(handle, ingress_sequence)`.
Timestamp alone is not a join key: point-cloud and IMU streams can share
timestamps, timestamps can repeat, and clock synchronization may change.
Consumers must also check the expected stream/topic and handle. Since the
sequence is shared across point-cloud and IMU ingress for a handle, it
provides one local ordering domain across those two sample kinds.

The two ROS publications are separate DDS messages and are not an atomic
transaction. Publishing them consecutively from the same dequeue/publish
path reduces avoidable skew but does not guarantee that both arrive. Consumers
must use bounded pending-pair caches, detect missing/duplicate association
records, expire unmatched entries, and fail closed on a missing or inconsistent
pair. Do not use timestamp-only approximate synchronization.

## Field semantics and safety limits

- `handle`: SDK handle observed at the sample ingress boundary. It can be
  reused and is not globally unique across process restarts.
- `metadata_request_generation`: async query correlation generation only.
  It is not a reboot counter, session ID, or packet fence.
- `ingress_sequence`: process-local, per-handle callback order shared by
  point-cloud and IMU capture. It resets with process lifetime and does not
  identify delayed UDP packets from an earlier device lifetime.
- `metadata_state`, serial, powerup count, and time-sync type: immutable
  diagnostic snapshot at ingress. A later query completion must not rewrite
  metadata attached to an already queued sample.
- `metadata_validated`: reports parser/serial/device-type validation only;
  it does not mean the sample belongs to a trusted stream epoch.
- `sample_admission_allowed`: always false. Any true value is a contract
  violation and must be rejected by the driver-side publisher and consumer.

A validated internal-info response is not atomic with point-cloud/IMU
ingress. This message does not fence in-flight UDP datagrams, stale queue
entries, DDS backlog, device reboot/reconnect, or handle reuse. It does not
grant reset, re-arm, or Point-LIO output-gate authority.

## Implementation sequence and required tests

1. Add the ROS 2 interface and register it in `rosidl_generate_interfaces`;
   add the generated C++ include/dependency to the Driver target.
2. Add per-topic association publishers without changing existing data topic
   names, message types, QoS intent, or payloads.
3. Build association messages from the immutable association already carried
   by the dequeued point/IMU sample. Mirror the exact data header stamp/frame.
4. Add deterministic tests for stable state mapping, all fields copied,
   point and IMU join-key preservation, metadata snapshot immutability,
   and rejection of `sample_admission_allowed=true`.
5. Add publisher-path tests proving one companion record per successfully
   published data sample, including empty/drop paths (no companion for a data
   sample that is not published), and multi-topic naming.
6. Re-run the pinned-driver overlay build and the complete standalone ASan/
   UBSan CTest suite in a fresh verification directory.

No Point-LIO consumer, message synchronization, epoch fencing, admission
policy, automatic reset/re-arm, or Nav2 motion is part of this implementation
stage. Point-LIO OutputGate remains Closed.
