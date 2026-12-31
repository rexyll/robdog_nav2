# Livox atomic associated-sample ROS contract v2

## Status

Design decision for the next Driver / Point-LIO integration slice. This document supersedes the separate-topic join strategy as the authoritative Point-LIO transport contract. The existing `SampleAssociation.msg` and its companion topics remain diagnostic compatibility outputs; Point-LIO must not join them to the legacy data topics.

This contract does **not** grant sample admission. `sample_admission_allowed` remains false, Point-LIO must reject every received sample, and OutputGate remains Closed.

## Problem being corrected

The v1 transport publishes sensor data and `SampleAssociation` as separate DDS samples. The pair can be split by loss, delay, duplication, or reordering. Legacy `CustomMsg` and `sensor_msgs/Imu` do not carry the association key. Header equality is an integrity check, not a join key. A consumer cannot reconstruct a guaranteed one-to-one pair by timestamp or FIFO assumptions.

## ROS 2 interface definitions

Add these message definitions to the pinned Driver ROS 2 interface package and register all three in `rosidl_generate_interfaces`.

### `msg/AssociatedCustomMsg.msg`

```text
# One indivisible DDS sample containing a Livox custom point cloud and its metadata.
livox_ros_driver2/CustomMsg data
livox_ros_driver2/SampleAssociation association
```

### `msg/AssociatedPointCloud2.msg`

```text
# One indivisible DDS sample containing a standard PointCloud2 and its metadata.
sensor_msgs/PointCloud2 data
livox_ros_driver2/SampleAssociation association
```

### `msg/AssociatedImu.msg`

```text
# One indivisible DDS sample containing a standard IMU sample and its metadata.
sensor_msgs/Imu data
livox_ros_driver2/SampleAssociation association
```

The package-local message references may be written using the ROS interface package's accepted local-type syntax (for example `CustomMsg` and `SampleAssociation`) if required by the generator version; generated type identity must remain the same package. Do not duplicate the payload fields or reconstruct the sensor message.

## Topics and compatibility

- Custom point cloud: `/livox/associated_custom`
- PointCloud2: `/livox/associated_pointcloud2`
- IMU: `/livox/associated_imu`
- Multi-topic mode: append the same per-device suffix to each associated topic as the corresponding existing data topic; derive it from the immutable queued sample handle, never from a live Lds index lookup.
- Keep existing `/livox/lidar`, `/livox/imu`, and v1 companion topics for compatibility and diagnostics. Their payload types and names remain unchanged.
- Publish the associated wrapper from the same dequeued queue item and publication path as the legacy data sample. The wrapper's `data` is the exact message value used for the legacy publish, and its `association` is the immutable record copied through that same queue item.
- The wrapper is the only supported Point-LIO input for the associated Livox path. Point-LIO must not subscribe to the legacy data topic or v1 companion topic as an alternate/fallback path.

A ROS wrapper message is one DDS sample: the data and association cannot be independently delivered as two ROS topic samples. This does not imply reliable delivery, exactly-once delivery, durable storage, or a trusted sensor epoch. QoS must be selected and tested explicitly; consumers still reject loss, duplicate keys, stale samples, and malformed content.

## Validation contract

Before publishing a wrapper, the Driver must verify:
- nonzero SDK handle and nonzero ingress sequence;
- association handle equals the immutable handle on the queued data item;
- association metadata state and validation fields are internally consistent;
- `sample_admission_allowed == false` (true is a contract violation and must not be forwarded);
- association header stamp and frame_id exactly equal the wrapped payload header;
- the sample kind matches the wrapper type and configured source.

Point-LIO must repeat consumer-side validation before preprocessing or queue insertion:
- wrapper type is the expected stream type;
- handle and ingress sequence are nonzero;
- metadata state is a recognized wire value and its fields are consistent;
- association header exactly equals the wrapped payload header;
- `sample_admission_allowed` is false, therefore reject the sample;
- reject duplicate `(handle, ingress_sequence)` keys across the point-cloud and IMU streams, not merely within each subscription;
- reject malformed, unknown, or unsupported payload variants;
- never fall back to legacy topics if the wrapper is absent, times out, or fails validation.

Because the admission flag is deliberately false, consumer tests must assert zero accepted samples and zero queue insertions for every wrapper case. Positive-path tests may exercise parsing and validation with a test-only policy seam, but production admission must not be made configurable or opened by a test parameter.

## Ordering, replay, and epoch limits

The sequence remains process-local per SDK handle and shared across point-cloud and IMU ingress. It is a diagnostic correlation key, not a reboot/session epoch. A driver process restart may reset it; SDK handle reuse is possible. This v2 wrapper removes the cross-topic join race but does not fence old UDP packets, DDS history, process restarts, device reboot/reconnect, or stale queued data.

Duplicate detection must cover both streams. Do not require strict arrival-order monotonicity across separate topic subscriptions because DDS may deliver the two topics at different rates. Use a bounded per-handle replay window that records recently observed sequence values and rejects duplicates; values older than the retained window must be rejected as stale rather than silently accepted. Window size and QoS depth must be explicit constants/configuration documented and tested together. No time-based pairing is permitted.

No field in this schema is a trusted session epoch. Do not infer one from `metadata_request_generation`, serial number, `powerup_count`, `metadata_validated`, ROS timestamp, or SDK handle. Until an independently designed epoch/fencing protocol exists, admission stays false.

## Required implementation and verification order

1. Add the three interface definitions and ROSIDL dependencies to the pinned ROS 2 Driver overlay. Do not change the existing v1 message or topics.
2. Add associated publishers to the exact existing CustomMsg, PointCloud2, and IMU publication paths. Copy the already-built legacy message into the wrapper; copy the queued association; validate header equality before publication.
3. Derive multi-topic names from queued sample handles and test two synthetic devices.
4. Extend publisher GTests for wrapper content/header equality, all association fields, per-device routing, false admission propagation, and rejection of malformed associations. Keep legacy publisher tests.
5. Add a ROS transport test that drops, duplicates, delays, and reorders wrapper samples and verifies the consumer rejects duplicates/stale keys without ever pairing independent topics.
6. Implement Point-LIO wrapper subscriptions and ingress validation in a separate patch series against the exact clean Point-LIO base. Validate before LiDAR preprocessing and before IMU enqueue; retain the association in `LidarFrame` and IMU queue items.
7. Test that all production samples are rejected while `sample_admission_allowed=false`; verify no LiDAR/IMU queue insertion and no estimator update. OutputGate must remain Closed.
8. Build and test Driver and Point-LIO in separate fresh workspaces. Record x86_64 synthetic evidence separately from any future ARM64/Orin or hardware evidence.

## Explicit non-goals

This contract does not implement a trusted session epoch, permit data admission, open OutputGate, perform automatic reset/re-arm, control or connect to a MID-360, or enable Nav2 motion.
