# Livox per-sample ROS association contract and overlay implementation

## Status and scope

This document defines the ROS 2 companion-message contract for the diagnostic
per-sample association carried through the pinned Driver queues and published
on companion topics. The five-overlay integration has been applied to a fresh
pinned checkout and the ROS 2 Jazzy Release driver plus SampleAssociation
interface have built and installed successfully. In verify22, the global-topic
publisher GTest built and passed all three cases after the test process was
given the isolated build/install/SDK/ROS library search paths. The six-overlay
multi-topic extension and its two-device synthetic test have now been added to
the repository, but are not yet VM-verified. No-device lifecycle, real
hardware, and Point-LIO consumer behavior remain unverified.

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


## ROS 2 overlay source implementation (2026-12-29)

Added
`tools/apply_driver_ros_association_overlay.py` for the exact pinned Driver
commit above. It must be applied after
`apply_driver_sample_association_overlay.py`; for the complete Driver
verification, apply the existing SDK-discovery, shutdown, and lifecycle
diagnostic overlays as well, then apply this ROS association overlay last.

The script adds `msg/SampleAssociation.msg`, registers it with the existing
ROS 2 `rosidl_generate_interfaces` call, includes the generated C++ header,
and adds companion publishers to the ROS 2 Lddc path. It preserves the
existing point-cloud and IMU message types and topic names. Global companion
topics are `livox/lidar_association` and `livox/imu_association`; multi-topic
mode appends `_association` to each existing per-source data topic name.

The point-cloud and IMU publisher paths use the immutable association copied
through their respective queues. Each companion header is copied from the
exact data message header. Before publishing the data message, the path checks
the association handle against the queued sample handle, requires a nonzero
ingress sequence, validates metadata-state/validation consistency (including
nonzero query generation for QueryPending and MetadataValidated), and rejects
any true `sample_admission_allowed`. It ensures the companion publisher
exists before publishing the data message, then publishes the companion
immediately afterward. The two DDS messages remain non-atomic.

The overlay is guarded to the ROS 2 build path; ROS 1 source paths and all
existing data topics/messages are intended to remain unchanged. This claim
still requires a ROS 1 compile check if ROS 1 support is later exercised.

The five-overlay implementation and its global-topic publisher GTest have
been applied, built, and run in verify22. The initial GTest invocation failed
because the isolated install prefix was absent from the runtime library search
path; the retry with the build, install, SDK, and Jazzy library directories
passed. This is a test-environment correction, not a publisher-code change.
The new sixth overlay removes the publisher-path test's dependency on an Lds
instance by resolving per-device topic names from the handle carried by each
queued sample. Its two-device PointCloud2/IMU isolation test is pending fresh
VM application, build, and execution. No real MID-360 messages are involved.
No-device Init/Uninit, hardware, and Point-LIO consumer behavior remain
unverified.


## verify9 preflight correction (2026-12-29)

The first attempt reached the ROS association overlay after successfully
applying the preceding four overlays. Its preflight used an incorrect point
queue assignment anchor and stopped before making ROS association changes.
The corrected preflight checks the actual base overlay's queue push and pop
copies (commit `adaa448`). The failed attempt did not create the message
definition or alter publisher sources. Build and test commands issued after
that failure had no build/install tree and therefore did not execute.


## verify9 partial application and scoped anchor correction (2026-12-29)

The second fifth-overlay attempt passed preflight and wrote the message definition, ROSIDL registration, generated-header include, Lddc declarations/storage, and point-cloud call/signature edits before stopping at a duplicate generic publish-block anchor. The PointCloud2 and CustomMsg methods have identical generic `if (kOutputToRos)` structures, so the overlay now scopes each edit with its typed publisher declaration and preserves the corresponding exact Header (`cloud.header` versus `livox_msg.header`). Source commits: `87c9da8`, `c4f7481`. The current verify9 tree is partially modified; the correction has not yet been applied by the user or compiled. After pulling latest nav, run Python syntax validation and only the fifth overlay in the existing checkout. No generated interface build, CTest, runtime, or hardware behavior is yet verified.


## IMU ROS-versus-rosbag branch correction (2026-12-29)

The companion publisher requirement applies only when the Driver is publishing ROS messages. In ROS 2 `kOutputToRos`, the data publisher and association publisher must both exist and the association must validate before data publication; the companion follows immediately. In `kOutputToRosBagFile`, the driver writes the existing IMU message to the bag without creating or requiring a ROS association publisher and without applying ROS association validation. This preserves the distinction between ROS diagnostic transport and rosbag recording. ROS 1 behavior remains unchanged.

The overlay source has been corrected accordingly, but this correction has not yet been applied or compiled in a fresh checkout. Separate data/companion DDS publications remain non-atomic, and consumers still must pair by `(handle, ingress_sequence)` and fail closed. No admission authority is added.


## Jazzy generated-interface include propagation correction (2026-12-29)

The pinned upstream CMake file uses rosidl_get_typesupport_target() on Jazzy/Humble and links the resulting target, but only assigns the legacy LIVOX_INTERFACES_INCLUDE_DIRECTORIES variable in the non-Jazzy branch. The variable is nevertheless referenced unconditionally by target_include_directories(), producing a CMake NOTFOUND generation error on Jazzy. The overlay now explicitly initializes that legacy variable to an empty string in the Jazzy/Humble branch; generated interface include directories are propagated through the linked C++ typesupport target. This is a source-level build-system correction only and awaits fresh-workspace verification.

## ROS 2 Jazzy CTest baseline and overlay hygiene correction (2026-12-29)

A fresh pinned-driver workspace (verify13) applied all five overlays and
successfully built and installed the ROS 2 Jazzy driver with
`-DDISTRO_ROS=jazzy`. ROSIDL generated the SampleAssociation C/C++ and
typesupport artifacts. The subsequent package CTest run registered eight
ament lint tests: `cppcheck` and `pep257` passed; `copyright`, `cpplint`,
`flake8`, `lint_cmake`, `uncrustify`, and `xmllint` failed. The XML failure
was a genuine package-format-3 ordering defect: `member_of_group` appeared
before later `depend` elements in the upstream ROS2 manifest. The copyright
report also identified all seven project-owned C++ files copied into
`src/robodog_livox_session` as lacking copyright notices. The overlay now
relocates `member_of_group` after all dependency declarations and before
`export`, validates the XML ordering, and adds explicit MIT SPDX/copyright
headers to those seven files. Remaining broad lint failures are largely in
pinned upstream RapidJSON, launch scripts, and pre-existing CMake formatting;
the overlay does not rewrite those third-party files. This source correction
is pending fresh-clone application and VM verification.


## verify15 ROS 2 Jazzy build and CTest result (2026-12-29)

A fresh exact-pin verify15 checkout applied all five overlays; repeating the ROS association overlay succeeded with exit status zero. The ROS2 package manifest ordering check and CRLF-aware diff check passed. A Release ROS 2 Jazzy build/install completed successfully with -DDISTRO_ROS=jazzy; the SampleAssociation ROSIDL header and generated C/C++/FastRTPS/introspection/Python/Rust typesupport artifacts were generated and installed.

The package's eight CTest lint targets produced 3/8 passes (cppcheck, pep257, xmllint) and 5/8 failures (copyright, cpplint, flake8, lint_cmake, uncrustify). The package-format-3 XML issue is fixed. Copyright now recognizes project-owned copyright notices but reports the SPDX-only MIT license as unknown; upstream files also have missing-license/copyright findings. Flake8 reports 308 style/import findings across the 14 copied upstream launch scripts. Cpplint contains broad upstream baseline findings and some new-header include-order/touched-code findings; those require a focused changed-code review. lint_cmake reports ten existing CMake style/readability findings. Uncrustify stops at a parser error in vendored RapidJSON. These failures must not be hidden or represented as a fully passing lint suite, and upstream third-party/launch files should not be mass-reformatted as a workaround.

The successful build does not establish runtime companion publication, exact pair delivery, no-device Init/Uninit teardown, physical MID-360 operation, ARM64/Orin compatibility, or Point-LIO consumer correctness. sample_admission_allowed remains false and Point-LIO OutputGate remains Closed.


## Project-owned source lint correction (2026-12-29)

The verify15 targeted lint run isolated three new-code hygiene issues: Jazzy ament_copyright did not recognize the SPDX-only MIT line as a license, cpplint reported include-order errors in two new headers, and uncrustify reported formatting divergence in all seven copied project-owned C++ files. The ROS association overlay now uses the installed ament copyright template for MIT, moves project header includes after standard includes in the canonical headers, and invokes ament_uncrustify reformatting only on the seven owned files after copying them into the pinned Driver checkout. This avoids modifying third-party RapidJSON or the upstream Driver files.

The user's targeted run established the findings and confirmed all five overlay Python scripts compile. It did not yet verify the corrections. A new fresh exact-pin verification is required for copyright, cpplint, uncrustify, ROS2 build, and complete CTest. No runtime publication or hardware claim is implied; sample_admission_allowed remains false and Point-LIO OutputGate remains Closed.


## verify16 hygiene overlay correction (2026-12-29)

The fresh verify16 run confirmed the seven owned C++ files pass ament_copyright, cpplint, and uncrustify after the initial overlay has rewritten them. It exposed two overlay postcondition defects: ament_uncrustify --reformat returns nonzero when it reports and fixes formatting differences, and ament_copyright --add-missing emits the canonical MIT license text rather than retaining the previous SPDX line. The overlay now treats the formatter's reformat status as diagnostic and runs a separate check-mode invocation as the authoritative result; its copyright postcondition checks the canonical MIT permission and warranty text plus the copyright holder. The fix is committed as 3f34386. It remains unverified until a new clean checkout runs both first and repeated overlay successfully. verify16 is preserved; no build/runtime/hardware evidence is claimed.


## verify18 overlay application and owned-source lint result (2026-12-29)

The fresh verify18 checkout at the pinned Driver revision applied all five overlays successfully; the ROS association overlay also passed a second application, confirming idempotence. All seven project-owned C++ files passed Jazzy ament_copyright, ament_cpplint, and ament_uncrustify. ROS2 staging, package format-3 manifest ordering, and CRLF-aware diff checks passed. This validates source overlay application and owned-source hygiene only. The ROS 2 Jazzy Release build and complete CTest remain the next gates; no no-device runtime, exact DDS pair delivery, Point-LIO consumer, real sensor, ARM64/Orin, or hardware validation is implied. sample_admission_allowed remains false and Point-LIO OutputGate remains Closed.


## SDK-independent ROS 2 publisher-path test source (2026-12-29)

The repository now includes
`tests/test_livox_ros_association_publishers.cpp`. It is copied into the
pinned Driver checkout's `test/` directory by the ROS association overlay and
registered as an `ament_cmake_gtest` target. The fixture injects a plain
`rclcpp::Node` into Lddc and invokes the actual private ROS publish methods
through a narrowly scoped friend test class. It does not instantiate
`DriverNode` or `Lds`, and does not call SDK initialization or require a
physical sensor.

The current cases exercise:
- PointCloud2 data plus `livox/lidar_association`;
- CustomMsg data plus `livox/lidar_association`;
- IMU queue association-copy behavior plus `livox/imu_association`;
- exact Header stamp/frame equality and association field propagation;
- rejection of a mismatched handle and any association with
  `sample_admission_allowed=true`, with neither data nor companion sample
  published.

The test waits for DDS subscription discovery before publishing. This is
synthetic same-process ROS 2 transport evidence only. The original three cases
exercise global topics and do not prove delivery under packet loss, process
restart, hardware traffic, or across machines. A sixth overlay and fourth test
case have now been added to cover two synthetic device handles across the
per-device lidar, lidar-association, IMU, and IMU-association topics. The
publisher lookup receives the handle from the queued sample and does not
construct an Lds object, avoiding the Lds constructor's raw point-queue
initialization risk. This new case remains pending VM verification.

The fifth overlay also changes the ROS 2 Lddc node seam to accept
`rclcpp::Node*` (DriverNode remains convertible), explicitly initializes the
node pointer to null, registers the GTest target, and declares
`ament_cmake_gtest` as a test dependency. The sixth overlay is applied after
the fifth and changes only the handle-to-topic publisher lookup plus the
synthetic test source; it does not change the SampleAssociation wire schema or
the admission invariant.


## verify22 global-topic publisher GTest pass and ROSIDL runtime path diagnosis (2026-12-30)

The fresh exact-pin verify22 workspace completed the ROS 2 Jazzy Release
Driver build successfully. The generated
`liblivox_ros_driver2__rosidl_typesupport_fastrtps_cpp.so` existed in both
build and install trees. The first GTest attempt could not load that library
because the runtime library search path omitted the isolated Driver install
prefix. With build, install, SDK, and Jazzy library directories explicitly
provided, `ldd -r` returned zero and the publisher GTest passed 3/3 cases:
PointCloud2, CustomMsg, and IMU. This is synthetic global-topic publisher-path
evidence; it does not verify multi-topic naming, no-device lifecycle, physical
MID-360 traffic, ARM64/Orin, or Point-LIO consumption.

## Multi-topic publisher routing overlay added (2026-12-30)

A sixth overlay,
`tools/apply_driver_multi_topic_association_overlay.py`, has been added after
the existing five overlays. It routes the ROS 2 data and companion publisher
lookups using the immutable device handle carried by each queued point-cloud
or IMU sample, rather than dereferencing `lds_->lidars_[index].handle` merely
to construct a per-device topic. The source adds explicit bounds checks for
publisher-array indices and preserves the global-topic path.

The publisher GTest source now includes a two-device synthetic case using
distinct IP-derived handles. It subscribes independently to each device's
lidar, lidar-association, IMU, and IMU-association topics, publishes one pair
for each stream/device, and checks header equality and that no device's
messages appear on the other device's topics. The fixture does not construct
`Lds` or initialize the SDK. The sixth overlay, its idempotency, compilation,
and this new test remain pending fresh exact-pin VM verification.

The safety boundary is unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; no automatic reset/re-arm, device control,
or Nav2 motion is introduced.
