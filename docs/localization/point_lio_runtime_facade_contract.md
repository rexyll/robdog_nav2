# Point-LIO Same-Process Runtime Facade Contract

- Status: **patches 0004–0010 are applied, built and tested in the user VM; the live-filter facade and six-channel fail-closed graph have VM evidence. The production Point-LIO ResetBackend, complete context reset and ingress epoch fence remain unimplemented.**
- Scope: project-owned reset/readback/evidence boundary inside the pinned Point-LIO ROS 2 process
- Point-LIO base: `hku-mars/Point-LIO@97b0042e397ec71c327966abebff9b4b7e2c154a`
- ROS 2 port and patches: `open-edge-platform/edge-ai-suites@decbb06fc1b746b229957b66b92ab972e1f05609`, patches 0001–0003; project patch 0004 is pinned in `rexyll/robdog_nav2@206f15aad3ae14296ce6e63f160d49bd5aced59c`; project patch 0005 is pinned in `rexyll/robdog_nav2@f3b380151277c756a3220855f552ba3d2a146836`; project patch 0006 is pinned at `d27c1279e8107dc5c14878425a8e16be0e1836ae`; project patch 0007 is pinned at `fc446cc2c6a71de764c7f5da66ff7c7e08735f0b`
- Livox ROS Driver2: `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`
- Livox SDK2: `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`
- This document does not claim a production backend, trusted odometry, or hardware validation.

## 1. Source and license clarification

The active Jazzy POC candidate is the HKU-MARS Point-LIO source at the exact pin above. The project baseline records that source LICENSE as BSD-3-Clause and the Intel reference repository as Apache-2.0; the three Intel port patches are pinned to the reference repository commit. This is distinct from the separately audited CTU-MRS Point-LIO ROS 2 fork, whose GPL-2.0/LICENSE versus BSD package.xml conflict is not the source selected by this POC.

Do not transfer the CTU-fork license finding to the HKU/Intel candidate. Keep the exact source pins and notices in the third-party inventory and obtain normal distribution/compliance review before product release. No license metadata is changed by this contract.

## 2. Why the facade must be in-process

The estimator state is held by process-local objects:
- `kf_input`: 24-dimensional manifold state and covariance;
- `kf_output`: 30-dimensional manifold state and covariance;
- `p_imu`, `imu_deque`, `Measures`, LiDAR buffers, scan accumulators, timestamp cursors and IVox map;
- ROS publishers and TF broadcaster owned by the Point-LIO node.

A separate ROS node observing `/aft_mapped_to_init` cannot reset or read back the actual filter state/covariance, clear internal queues, or prove that a new epoch is active. The project-owned facade therefore belongs in the same Point-LIO process, or in a deliberately extracted library that owns these objects. A topic-only adapter is not an acceptable substitute.

## 3. Serialized execution contract

The pinned Intel ROS 2 patch replaces the ROS 1 spinner path with a `MultiThreadedExecutor` object whose `spin_some()` is called synchronously by the estimator main loop. In the pinned control flow, `spin_some()` executes ready callbacks on the calling estimator thread; it does not start the worker pool used by `MultiThreadedExecutor::spin()`.

This gives a serialized seam only while all of the following remain true:
1. callbacks are serviced by that synchronous `spin_some()` call;
2. estimator mutation and reset are performed by the same main loop;
3. no callback, profiling worker, or detached thread mutates estimator/context state;
4. future changes do not replace this with background `spin()` or another executor.

The implementation must make this ownership explicit (prefer a `SingleThreadedExecutor` if behavior remains equivalent) and add a runtime assertion/test for thread ownership. If callbacks move to another thread, the facade must add one synchronization protocol covering every callback queue, state/covariance mutation, timestamp cursor, map and output publication. A mutex around only x/P is insufficient.

## 4. Reset transaction

Every reset is performed with estimator outputs and TF publication closed. The transaction is serialized with the processing loop and must be fail-closed:

1. Reject reset if another reset is pending or the backend is faulted.
2. Call the backend's synchronous output gate with `enabled=false`; it must close every odometry, TF, path and cloud publication path on the serialized estimator owner thread. If closure cannot be confirmed, fault the transaction and do not mutate estimator state.
3. Freeze the target mode and the validated static calibration/configuration identity for this transaction.
4. Replace the active filter's complete state **and** covariance using the exact 24D or 30D tangent-space ordering. Do not assign only a temporary local state object. Do not copy the inactive filter.
5. Invalidate the inactive filter for use; a later mode switch is a fresh initialization, not a cached-state restore.
6. Clear/reconstruct every epoch-scoped context item listed in `point_lio_backend_evidence_mapping.md`: IMU initializer, IMU queue and last/next samples, LiDAR message/point buffers, `Measures`, undistorted/current scan vectors, first-scan/map flags, IVox/map staging, and every timestamp cursor.
7. Increment the process-local generation and capture a nonzero reset barrier only after the clear/rebuild has completed.
8. Read back the active filter state and covariance under the same serialized barrier; verify dimensions, finiteness and numerical equality/approved tolerance, plus context generation.
9. Commit the epoch to the project coordinator only after every stage and readback succeeds. Any partial failure leaves outputs closed and the backend faulted.

The coordinator's logical `output_enabled` flag is not itself a physical publication gate. `ResetBackend` therefore requires `set_output_enabled(false)` before reset mutation and `set_output_enabled(true)` only after the initialization quality gate accepts the current epoch. The backend returns true only when the requested all-output state is confirmed; a failed enable must leave every output closed before returning false, and a failed close forbids all estimator mutation. Either failure is terminal and leaves the coordinator FAULTED. The facade must not report success merely because Point-LIO's existing `flg_reset` path ran. The audited upstream reset path does not reset active x together with P and does not establish a complete epoch clear.

## 5. Middleware queue and time-domain fence

A callback serviced after the reset request is not necessarily a measurement acquired after reset: DDS may already have queued the old message. Host steady-clock receive time captured when the callback finally executes cannot, by itself, prove measurement freshness.

The ingress/facade must preserve and distinguish:
- original sensor measurement timestamp (including Livox CustomMsg header/timebase and per-point offset);
- ROS timestamp and ROS clock epoch;
- host `CLOCK_MONOTONIC` receive timestamp;
- sensor connection-session identity and the session generation captured at subscription ingress;
- validated mapping from each source clock to the host-monotonic domain, with mapping identity/version, offset/drift provenance and uncertainty.

The coordinator's reset barrier is host-monotonic. A sample may be admitted only when its **measurement time**, transformed through a valid mapping into the same host-monotonic domain, is strictly later than the barrier. Receive time is an additional freshness/queue diagnostic, not a replacement for measurement time. If mapping is absent, stale, ambiguous, or exceeds the policy uncertainty bound, initialization remains closed.

Queued callbacks must also carry the session/generation they were received under. Recreating subscriptions or draining middleware queues may be part of the implementation, but neither is sufficient without the timestamp/session fence. Do not compare raw ROS/system/device timestamps directly with a host-monotonic barrier.

## 6. Evidence that may be reported

The facade/collector may report only directly observed or explicitly instrumented metrics:
- post-barrier IMU/LiDAR sample counts and measurement-time ranges;
- maximum IMU gap, receive age, source-to-host clock mapping uncertainty;
- IMU window mean/dispersion calculated by the project collector from validated units/axes;
- Point-LIO update accepted/rejected counts and effective correspondence counts at the actual update boundary;
- residual statistics only after the exact residual population, units, aggregation window and rejection semantics are instrumented and tested;
- active mode, x/P dimensions, covariance health and synchronized readback generation.

Do not label any of the following as convergence or stationarity:
- `after_imu_init_` / the fixed sample-count initialization path;
- `init_map == true`;
- a successful one-step measurement update;
- nonzero effective correspondence count;
- elapsed time or a visually plausible point cloud.

The pinned implementation does not currently expose a validated estimator convergence metric, stationarity window, calibrated gyro bias result, or approved covariance profile. Until those are implemented and validated, production initialization must remain rejected. No trusted Odometry or TF is published.

## 7. Implementation sequence and acceptance gates

1. Continue the separate project patch series after Intel patches 0001–0003. Patch 0004 adds typed layout assertions and live filter readback tests; patch 0005 binds LiDAR frame metadata to each frame and removes unbounded/write-only timing arrays; patch 0006 adds the canonical 24D/30D state and row-major covariance codec; patch 0007 adds the owner-thread live-filter replacement/readback primitive. Never hand-edit the user's generated Point-LIO checkout.
2. The 24D/30D canonical state conversion and covariance index mapping are implemented in patch 0006 and covered by unit tests. Preserve those typed mappings; do not assume a flat vector is the same as the ESEKF's storage layout.
3. Patch 0007 adds a runtime owner-thread guard and a typed 24D/30D live-filter x/P replace/readback primitive. Its caller contract requires outputs to have been physically closed first; this patch does not itself gate publishers or perform a reset transaction. Next, wire a fail-closed gate through every odometry, TF, path, world/body/init-cloud publication site, with tests proving all paths remain closed on startup and on every failure.
4. Add generation-tagged ingress and source-clock-to-host-monotonic mapping. Test pre-reset DDS-queued samples, callback reordering, reconnect/session changes, clock rewind, mapping expiry and uncertainty rejection.
5. Instrument actual update/correspondence/residual evidence. Keep the word “converged” unavailable until a validated convergence criterion exists.
6. Only after facade tests pass should the project ROS adapter be colocated/integrated with this process. The public reset request may select a locally approved profile; it must not submit state, covariance, thresholds or a caller-asserted quality pass.
7. Keep all Odometry/TF outputs disabled until approved sensor calibration, source clock policy, covariance profile and initialization thresholds exist and are validated on the intended hardware.

## 8. Non-goals

This facade is not a license to:
- trust the Intel sample MID-360 extrinsics or assume PTP is active;
- publish zero/default covariance as a valid prior;
- treat Point-LIO map initialization as convergence;
- connect synthetic evidence to Nav2 or a physical base;
- infer Lite3 leg odometry, RTK heading, or hardware stop acknowledgement;
- claim Jetson Orin, ARM64, real MID-360, four-legged motion or safety validation from x86_64 VM tests.

## 9. Pinned-source state layout and reset-path audit

The following details were verified directly against HKU-MARS Point-LIO commit `97b0042e397ec71c327966abebff9b4b7e2c154a` and its vendored IKFoM/MTK headers. They are source facts, not assumptions inferred from a flattened state vector.

### 9.1 Tangent-space field ordering

`include/common_lib.h` declares the manifolds in this exact field order. Each MTK `vect3` and `SO3` contributes three tangent degrees of freedom in this implementation (`SO3::DOF == 3`):

| Tangent indices | 24D `state_input` | 30D `state_output` |
|---|---|---|
| 0–2 | `pos` | `pos` |
| 3–5 | `rot` | `rot` |
| 6–8 | `offset_R_L_I` | `offset_R_L_I` |
| 9–11 | `offset_T_L_I` | `offset_T_L_I` |
| 12–14 | `vel` | `vel` |
| 15–17 | `bg` | `omg` |
| 18–20 | `ba` | `acc` |
| 21–23 | `gravity` | `gravity` |
| 24–26 | — | `bg` |
| 27–29 | — | `ba` |

These are **tangent-space / covariance indices**, not a promise about any arbitrary serialized matrix or quaternion representation. The 30D model has `omg` and `acc` before gravity and biases; it is not the 24D layout with six values appended. Any future codec must be typed against `state_input` / `state_output`, and its tests must verify every named field and covariance block independently.

### 9.2 Actual ESEKF access API

The pinned `esekfom::esekf` exposes:
- `change_x(state &)` to replace the authoritative manifold state;
- `get_x() const` to read the authoritative state;
- `change_P(cov &)` to replace covariance;
- `get_P() const` to read covariance.

`change_x` also rebuilds MTK's state-index metadata when the supplied state's metadata vectors are empty. This is preferable to writing internal `x_`/ `P_` members or treating `state_in` / `state_out` scratch globals as the live filter. The facade must call `change_x` on the selected live filter, then read back through `get_x()` and `get_P()` while still inside the serialized estimator transaction.

### 9.3 Existing reset path is materially incomplete

In the pinned upstream reset block (retained by Intel patch 0001), the code assigns a default object to the separate `state_in` or `state_out` variable, but does **not** call `kf_input.change_x(...)` or `kf_output.change_x(...)`. It changes only the active filter covariance. Therefore the live filter's position, rotation, velocity, biases, gravity and extrinsics are not replaced by that assignment. It is not a complete state reset.

The same block resets `p_imu`, replaces `feats_undistort`, restores first-scan/frame flags, clears `init_map`, and replaces the IVox pointer. It does not establish a complete epoch boundary for the remaining process context. The source also contains epoch-sensitive data outside the two filter objects, including:
- measurement aggregation: `Measures` (including its IMU deque and LiDAR cloud), `imu_deque`, `imu_last`, `imu_next`;
- timestamp and scan cursors: `last_timestamp_lidar`, `last_timestamp_imu`, `first_lidar_time`, `first_imu_time`, `lidar_end_time`, `time_current`, `time_update_last`, `time_predict_last_const`, `t_last`, `time_con`;
- scan/map staging: `feats_undistort`, `feats_down_body`, `feats_down_world`, `init_feats_world`, `depth_feats_world`, `feats_down_body_space`, `normvec`, `Nearest_Points`, `pbody_list`, `crossmat_list`, `time_seq`, `pointSearchSqDis`, and per-scan counters/indices;
- publication/history state: `path`, `msg_body_pose`, `pcl_wait_pub`, `pcl_wait_save`, plus any active profiling/output staging introduced by the ROS 2 patch.

The IVox type exposes no public `Clear()` operation in this pin; replacing the owned IVox instance is the available full-map reset mechanism. Replacing IVox alone does not clear `init_feats_world` or other staging buffers.

### 9.4 IMU processor reset audit

Pinned `ImuProcess::Reset()` clears `mean_acc`, `mean_gyr`, `imu_need_init_`, `init_iter_num`, `after_imu_init_`, and `time_last_scan`. It does not restore `b_first_frame_` to true and does not reset `state_cov`. The implementation must either reconstruct the IMU processor from a frozen configuration snapshot or provide an explicit epoch-reset method whose complete mutable-state inventory is tested. Do not indiscriminately reset static sensor configuration such as LiDAR type, enable flags, or calibrated noise scales.

### 9.5 Covariance defaults are not an approved production prior

The pinned helper `reset_cov` initializes 24D covariance to `0.1 I`, then changes gravity block (21–23) to `0.0001 I` and bias blocks (15–20) to `0.001 I`. `reset_cov_output` initializes 30D covariance to `0.01 I`, changes gravity (21–23) to `0.0001 I`, and biases (24–29) to `0.001 I`. These are source defaults used by the POC; they have not been approved as calibrated production priors for the selected MID-360/Lite3 installation. The facade may use them only for deterministic software tests until a separately reviewed profile exists.

### 9.6 Required implementation tests from this audit

1. Compile-time assertions bind every named field's MTK tangent `IDX` and `DOF` to the table above for both modes.
2. Round-trip typed state tests set distinct values in every vector and nontrivial rotations in every SO3 field, call the live ESEKF `change_x`, and compare all fields through `get_x`; covariance tests use distinct, non-symmetric sentinel block values where valid for transfer testing and verify exact matrix readback (separate PSD tests validate approved covariance candidates).
3. Reset tests prove the live selected filter changes, the inactive filter cannot be reused as a warm-start, and injected failure after each stage leaves every output disabled.
4. Context inventory tests prove no pre-reset IMU, LiDAR, scan, map, timestamp, path, or publication staging survives into the new generation.

No production backend or output is implemented by this audit. The production output gate remains closed.

## 10. Patch 0004: typed layout and live filter readback (partial implementation)

Project patch 0004 is maintained at `patches/point_lio/0004-Add-typed-state-layout-and-filter-readback-test.patch` and pinned by the preparation script to repository commit `206f15aad3ae14296ce6e63f160d49bd5aced59c`.

It adds:
- `include/robodog_point_lio_state_layout.hpp`, with compile-time assertions against the actual MTK `SubManifold::IDX` and `DOF` metadata for every 24D and 30D field, plus total dimensions and SO3/vect3 tangent dimensions;
- inclusion of those assertions in the production `pointlio_mapping` translation unit, so a source-layout drift fails the normal build;
- a standalone CTest target that creates actual 24D and 30D `esekfom::esekf` instances, writes distinct values to every named state field and covariance matrix using `change_x` / `change_P`, and checks exact readback through `get_x` / `get_P`.

The test covariance matrices are deterministic transfer sentinels, not proposed estimator priors and not evidence of estimator quality. These tests do not exercise reset, queue clearing, generation barriers, time mapping, publication gating, or convergence. They do not enable production output.

The preparation script now pins patch 0004 by immutable commit and can upgrade a clean, verified legacy checkout carrying the exact three-patch lock. The build script requires the four-patch lock and exactly four commits after the upstream pin. Unknown locks, dirty legacy checkouts, or unexpected commit counts are rejected rather than overwritten.

**Verification status:** source and patch metadata were reviewed; the patch series was not applied or compiled in this environment because the isolated container has no network access. User VM application/build/CTest remain pending. Do not mark patch application or tests as passed until the VM reports the result.


## 11. Patch 0005: typed LiDAR frame and profiling metadata association

Project patch 0005 is maintained at `patches/point_lio/0005-Bind-LiDAR-frame-profiling-metadata.patch` and pinned by the preparation script to repository commit `f3b380151277c756a3220855f552ba3d2a146836`. It applies after Intel patches 0001–0003 and project patch 0004.

It changes the LiDAR queue element from a point-cloud pointer plus independent timestamp and profiling deques to one `LidarFrame` containing the cloud and LiDAR begin timestamp. When `ENABLE_PROFILING` is enabled, that same frame also carries receive wall time, receive monotonic time, preprocessing duration and raw input point count. `sync_packages()` copies these fields into the persistent `MeasureGroup` when it selects the front frame. In the IMU-enabled path, the frame and its metadata remain paired while the function waits for sufficient IMU coverage; the metadata is not consumed on an unsuccessful wait call.

Both PointCloud2 and Livox callback paths use the same typed frame queue. Cut-frame callbacks may enqueue multiple output frames, each retaining the producing callback's receive/preprocessing metadata. The existing con-frame accumulation behavior (10 accumulation callbacks and output on the following callback), first accumulated frame timestamp, point curvature offsets, cut-frame timestamps and cloud contents are not intentionally changed. Profiling OFF builds omit the additional timing fields from both `LidarFrame` and `MeasureGroup`.

The CSV column previously named `s_plot11` is renamed `preprocess_duration`; `queue_wait` is now computed from the selected frame's own `recv_mono` and `preprocess_duration`, not from a global `scan_count`-indexed array. The write-only `T1`, `s_plot`, `s_plot2`, `s_plot3` arrays and their unbounded `time_log_counter` writes are removed after a complete source-tree search found no readers. The unbounded `s_plot11` array is also removed. `scan_count` saturates at 20, preserving the only observed startup threshold conditions (`<5` for Livox and `<20` for PointCloud2) without indefinite integer growth.

A new `pointlio_lidar_frame_test` CTest target checks typed-frame FIFO metadata association with Profiling both enabled and disabled, and checks scan-counter saturation. This is a data-structure/helper test; it does not replace a runtime integration test of IMU wait/retry behavior, nor does it prove callback scheduling on other executor models. The existing serialized `spin_some()` execution assumption remains unchanged; no new locks are added because the audited path did not establish concurrent callback/estimator queue mutation.

**Verification status:** the patch was generated from the uploaded clean patch-0004 source snapshot at `950bca9c5b0b56ef33f1182d5ccc3b2155a73363`. `git apply --check`, actual `git apply`, and `git diff --check` succeeded against a fresh extraction of that exact snapshot. This environment has no ROS 2 Jazzy installation or colcon, so no CMake build, CTest, or bag replay has been run for patch 0005. Those checks remain pending in the user's separate clean verification workspace. No result here establishes ARM64/Orin, physical MID-360, estimator accuracy, or production output readiness.


## 12. Concrete production-backend boundary and canonical state codec

### 12.1 The current ROS adapter cannot remain a separate process

The current `LocalizationAdapterNode` owns a `ResetCoordinator` and invokes `coordinator_->reset(candidate)` synchronously from its reset-service callback. The coordinator then invokes each `ResetBackend` method inline. This is compatible with the Point-LIO owner-thread contract only if the adapter node, coordinator and concrete backend are instantiated in the **same Point-LIO process** and the adapter node is added to the executor whose `spin_some()` is called synchronously by the estimator main loop.

A separately launched `localization_adapter` process cannot implement this backend: it cannot access the Point-LIO ESEKF objects, queues, IVox map, timestamp cursors or publishers. It must continue to report `BACKEND_UNAVAILABLE`; do not replace this with a topic-based approximation.

For the first integrated implementation:

- Construct the concrete backend before exposing the reset service. Pass it to the adapter node through the existing `shared_ptr<ResetBackend>` constructor seam.
- Add the adapter node to the same executor used by Point-LIO. Configure and activate its lifecycle node in-process before accepting reset requests.
- Keep the executor serviced only by the estimator main loop's synchronous `spin_some()`. The service callback, coordinator calls and backend methods must therefore run on the estimator owner thread before the loop enters `sync_packages()` or mutates the next scan.
- Capture the owner `std::thread::id` at estimator-loop startup. Every backend entry point must assert/check that same thread and fail closed on violation. Do not create a detached reset worker, call `spin()` on a background executor, or block waiting for work that only the same executor can dispatch.
- If the executor is later moved to another thread, stop and redesign the transaction around an explicit owner-thread command queue and acknowledgement; a mutex around filter x/P alone is not an acceptable substitute.

The public reset callback must resolve a locally approved profile and policy. The caller may select profile IDs but may not supply raw state, covariance, thresholds, calibration validity or a claimed quality pass.

### 12.2 Canonical transport representation for manifold state

`ResetCandidate::state` is a mode-specific **24- or 30-element canonical tangent-coordinate vector**, not a raw dump of MTK object storage and not a flattened 3x3 rotation matrix. The order is exactly the tangent-index table in §9.1.

For every `SO3` field, the three consecutive values encode the principal rotation vector in radians. The codec validates the input rotation matrix, converts it to a normalized `Eigen::Quaterniond`, chooses the equivalent quaternion with non-negative scalar part, and computes the principal logarithm (using the small-angle limit when the vector part approaches zero). This is mathematically the principal `SO3::log(R)`, but deliberately avoids the pinned MTK `SO3::log` implementation's division by `sin(theta)` near a half-turn. The backend reconstructs the manifold value with `SO3::exp(phi)`. This applies independently to `rot` and `offset_R_L_I`. All `vect3` fields are copied as their three Cartesian values in the documented order. The codec rejects non-finite state components, invalid rotation matrices, and rotation vectors outside the principal range (with a documented numerical tolerance). It must not reinterpret the three rotation values as Euler angles or quaternion coefficients.

For `EstimatorMode::Input24`, the sequence is:
1. `pos[0..2]`
2. `rot_log[3..5]`
3. `offset_R_L_I_log[6..8]`
4. `offset_T_L_I[9..11]`
5. `vel[12..14]`
6. `bg[15..17]`
7. `ba[18..20]`
8. `gravity[21..23]`

For `EstimatorMode::Output30`, the sequence is:
1. `pos[0..2]`
2. `rot_log[3..5]`
3. `offset_R_L_I_log[6..8]`
4. `offset_T_L_I[9..11]`
5. `vel[12..14]`
6. `omg[15..17]`
7. `acc[18..20]`
8. `gravity[21..23]`
9. `bg[24..26]`
10. `ba[27..29]`

Readback uses the inverse mapping: direct vector fields and the same stable principal-log conversion for each rotation. Tests set distinct values in every field, exercise a rotation close to a half-turn, and compare the canonical vector after encode/decode. The codec is tested separately for both modes; do not infer Output30 by appending six values to Input24.

`ResetCandidate::covariance` is an `n × n` matrix serialized in explicit row-major order, where `n` is 24 or 30. The backend maps it into the Eigen covariance without relying on Eigen's default storage order. The coordinator's symmetry/PSD validation remains necessary but does not establish that a covariance is a calibrated prior for the selected robot.

The source `reset_cov()` and `reset_cov_output()` matrices (24D: `0.1 I`, gravity block `0.0001 I`, bias blocks `0.001 I`; 30D: `0.01 I`, gravity block `0.0001 I`, bias blocks `0.001 I`) are pinned-source defaults only. They may be used as deterministic software fixtures while testing reset mechanics. They are **not approved production covariance profiles** and must not be silently selected by the production backend.

### 12.3 Process mode and immutable configuration

The first backend implementation binds itself to the `use_imu_as_input` mode selected at Point-LIO process startup. A reset request for the other mode is rejected; dynamic 24D/30D mode switching is out of scope until every algorithm path, process model, publisher and configuration transition has an explicit tested mode-switch transaction. The inactive ESEKF instance must be marked invalid/unavailable for warm-start reuse.

At process startup, capture an immutable configuration snapshot containing at least:

- `use_imu_as_input`, LiDAR type, IMU enable and preprocessing mode;
- configured `extrinsic_T`, `extrinsic_R`, `extrinsic_est_en`;
- configured `time_diff_lidar_to_imu`;
- IMU noise/scaling parameters and configured gravity vector;
- frame IDs, topic/output configuration and calibration identity/hash.

Reset restores estimator runtime state from this snapshot; it does not erase or replace static calibration. For the current MID-360 POC, `extrinsic_est_en=false`, so the configured extrinsic must be restored as a fixed value. The configured LiDAR-to-IMU time offset is distinct from runtime `timediff_imu_wrt_lidar` / `time_lag_IMU_wtr_lidar`; reset clears/reinitializes runtime estimation state while preserving the configured offset and its provenance.

The gravity configuration is preserved, while the estimator's aligned gravity/orientation and IMU initialization accumulators are rebuilt for the new epoch. Noise scales and sensor-type settings are configuration, not scratch state.

### 12.4 Required physical gate and context ownership

The concrete backend owns the gate for every Point-LIO ROS estimator output path identified in the pinned source:

- `/aft_mapped_to_init` Odometry;
- `camera_init → body` TF;
- `/path`;
- `/cloud_registered`;
- `/cloud_registered_body`;
- `/Laser_map` (including initial-map publication).

Every publication call site must check the same owner-thread gate. The gate must be closed before any reset mutation and remain closed after any failure. Reset also clears path history and pending cloud/map publication staging so a later epoch cannot publish old-epoch content. PCD/file recording is a separate side effect, not one of the six ROS publication paths; during reset it must either be disabled and its pending buffer cleared or be explicitly segmented by epoch. It must never silently combine points from two epochs.

The context reset implementation must cover the pinned globals and object-owned state, including:

- `Measures` itself (replace/reset the LiDAR cloud and clear its IMU deque), the typed `lidar_buffer`, `imu_deque`, `imu_last`, `imu_next`, and con-frame accumulation (`ptr_con`, `frame_ct`, `time_con`);
- LiDAR/IMU timestamp cursors, first-scan and first-IMU times, synchronization flags, pending-frame flags and per-scan counters;
- `p_imu` mutable initialization state. The existing `ImuProcess::Reset()` is incomplete: a new epoch must restore `b_first_frame_`, `state_cov` and every other mutable initializer member, either by reconstructing the processor from the immutable configuration snapshot or by a fully tested reset method;
- `feats_undistort`, `init_feats_world`, IVox, downsampled/current scan vectors, nearest-neighbour/correspondence scratch, path history, pending publication clouds and PCD staging;
- time prediction/update cursors and profiling/frame metadata carried in the current `MeasureGroup`.

Static configuration, calibration and noise parameters are not to be indiscriminately zeroed. Every mutable field must be classified as epoch-scoped, immutable configuration or derived cache, and the classification must be covered by reset-context tests. A middleware callback delivered after reset is still rejected unless its original measurement time maps strictly later than the new monotonic barrier and its source session is the one frozen for the epoch.

### 12.5 Concrete transaction mapping to the existing ResetBackend API

The existing core coordinator calls the backend synchronously in this order:

1. `set_output_enabled(false)`;
2. `reset_filter_state(mode, canonical_state)`;
3. `reset_covariance(mode, row_major_covariance)`;
4. `reset_context(new_epoch, barrier)`;
5. `verify_readback(mode, canonical_state, covariance, new_epoch)`;
6. after accepted initialization evidence, `set_output_enabled(true)`.

All six operations must run on the Point-LIO owner thread. `reset_filter_state` calls the selected live filter's `change_x()`; assigning `state_in` / `state_out` scratch globals is not sufficient. `reset_covariance` calls the matching live filter's `change_P()`. `reset_context` clears all epoch-scoped context, installs the new generation and captures `CLOCK_MONOTONIC` only after the clear. `verify_readback` reads both x and P from the live filter, converts x back to canonical coordinates, checks exact dimensions/finiteness/numerical tolerance, and verifies that context generation equals `new_epoch`.

A failure at any stage is terminal for this backend instance: do not resume estimator updates, do not reopen any publisher, and do not attempt a partial rollback that might expose mixed-epoch state. The process must remain in a diagnosable FAULTED state until restarted or explicitly reconstructed under a separately reviewed recovery protocol.

### 12.6 Implementation sequence and acceptance tests

Implement in small, independently testable stages:

1. Add a Point-LIO-side canonical 24D/30D state codec and row-major covariance conversion tests against the pinned MTK/Eigen types. This closes the ambiguity between the core's flat vector and MTK's manifold representation.
2. Add the in-process runtime facade and concrete `ResetBackend`, initially without enabling estimator output. Assert owner-thread identity on every entry point.
3. Add exhaustive context reset/readback and fault-injection tests for output-close, state write, covariance write, context clear/barrier, readback and output-open. Include repeated reset after IMU initialization to catch the existing incomplete `ImuProcess::Reset()`.
4. Expose the existing adapter node as an in-process library/factory (or an equivalently narrow in-process service boundary), instantiate it with the concrete backend, and add it to the same estimator executor. Keep the standalone adapter executable fail-closed.
5. Add source-clock mapping/session ingress fencing and test DDS-queued pre-reset messages, callback-delivery delay, reconnect, timestamp rollback and mapping uncertainty.
6. Only then add actual post-reset evidence collection and instrumented LiDAR/IMU quality metrics. No production covariance profile or convergence policy is inferred from Point-LIO defaults.

No code, build, CTest, bag replay or hardware behavior is claimed by this design section. The next implementation change is the state codec and its tests; the runtime facade must not be started until that serialization contract is implemented and verified.


## 13. Patch 0006: canonical state and covariance codec

Project patch 0006 is maintained at `patches/point_lio/0006-Add-canonical-state-codec-and-covariance-mapping.patch`, pinned to commit `d27c1279e8107dc5c14878425a8e16be0e1836ae`. It applies after the fixed Intel patches 0001–0003 and project patches 0004–0005.

The new `include/robodog_point_lio_state_codec.hpp` implements the §12.2 canonical transport contract for both actual MTK manifold types:
- `state_input` ↔ 24-element canonical tangent-coordinate vector;
- `state_output` ↔ 30-element canonical tangent-coordinate vector;
- SO3 fields use a validated principal rotation vector, with a stable quaternion logarithm and `SO3::exp` reconstruction;
- vect3 fields preserve their documented field order and Cartesian values;
- covariance conversion explicitly loops row then column for row-major vectors and does not depend on Eigen's default storage order;
- encode/decode rejects non-finite values, invalid rotations, wrong dimensions and out-of-principal-range rotation vectors.

The existing `pointlio_state_layout_test` target is extended rather than adding a second target. It now exercises both state codecs, a near-half-turn rotation, non-finite rejection, and 24D/30D row-major covariance transfer using deliberately non-symmetric sentinel matrices. Those sentinel matrices test serialization order only; they are not valid estimator covariance priors and are not passed through the production quality gate.

The prepare script recognizes a clean, exact five-patch lock and upgrades it by applying 0006; it also applies 0006 after the existing supported four-patch, three-patch and pristine-upstream preparation paths. The build script now requires the six-patch lock and exact patch 0006 pin. Script commits: prepare `90ba7267b545d82e36412a11de28ee43d7cfa165`, build `c02e9763d5aec2b82b1e31b21e7a5328182f035d`.

**Verification status (2026-12-24):** the user applied patch 0006 in the isolated runtime checkout; HEAD `35de2d7` is the patch-0006 commit, the lock records patches 0001–0006 and the exact pin above, and the source worktree is clean. On the user's x86_64 / ROS 2 Jazzy VM, both Profiling ON and Profiling OFF Release builds succeeded with `BUILD_TESTING=ON`; `pointlio_state_layout_test` and `pointlio_lidar_frame_test` passed in each configuration (2/2 per configuration). The OFF build required sourcing the existing `livox_ros_driver2` install overlay. These results verify codec compilation/serialization tests and the existing LiDAR-frame metadata tests only. The codec is not yet connected to a production ResetBackend; live ESEKF mutation/readback, complete context reset, physical publisher gating, epoch ingress fencing, bag replay after integration, and hardware behavior remain unverified. No output or motion path is enabled by patch 0006.


## 9.7 Patch 0007 owner-thread filter primitive

Project patch 0007 adds `robodog_point_lio_runtime::OwnerThread`. It captures the constructing thread ID and rejects a filter replacement call from every other thread before accessing the filter. It does not schedule work or create a worker thread.

The guarded primitive:
- accepts an explicit candidate manifold state and fixed-size covariance;
- validates the candidate through the canonical 24D/30D state codec and row-major covariance codec;
- calls `change_x` and `change_P` on the supplied live ESEKF object;
- reads both values back through `get_x()` and `get_P()` and compares the canonical representation within the supplied tolerance;
- returns false on wrong-thread access, invalid input, exception, or readback mismatch.

The primitive is deliberately not a complete reset backend. The caller must already have closed every physical output path before calling it. If state mutation succeeds but covariance mutation or readback fails, the filter may be partially changed; the transaction owner must treat that as terminal, keep outputs closed, and fault the backend. Patch 0007's unit test exercises both filter dimensions and a foreign-thread rejection path. It does not yet prove the production Point-LIO loop is using this primitive, and it does not establish a physical publisher/TF gate.


## 14. Patch 0008: owner-thread fail-closed output gate primitive

Project patch 0008 is maintained at `patches/point_lio/0008-Add-owner-thread-fail-closed-output-gate.patch`, pinned to repository commit `bcdd4e0ac360e71d5d913130891e41bcd1404a0c`. It adds `include/robodog_point_lio_output_gate.hpp` and the `pointlio_output_gate_test` CTest target.

The `OutputGate` state machine has three states: `Closed` (constructor default), `Enabled`, and sticky `Faulted`. Only the construction/owner thread may perform close/open transitions. A foreign-thread transition attempt faults the gate; `fault()` may be asserted from any thread. The atomic state is read by publication call sites, and `allows_output()` returns true only in `Enabled`. Opening requires an explicit positive result from the caller's initialization-quality policy and a transition from `Closed`; the gate does not calculate or validate estimator quality itself. Closing uses compare/exchange so a concurrent fault cannot be overwritten by a later close. Faulted cannot be cleared in-process.

The new CTest covers default-closed behavior, rejection of an unapproved open, approved open, close, sticky fault, foreign-thread open rejection, and foreign-thread close rejection. The gate header is ROS-independent so these transition semantics can be tested without publishers or an executor.

**Critical integration boundary:** patch 0008 adds only the reusable gate primitive and its unit test. It does **not** yet instantiate the gate in `laserMapping.cpp`, and it does not add checks to any of the six ROS publication paths listed in §12.4. Therefore it does not yet physically suppress Odometry, TF, Path, world/body clouds or initial-map cloud publication. It is not a production output gate until a subsequent patch wires the same gate instance into every publication function and every direct publish call site, including both Odometry and TF within `publish_odometry`. Do not enable Point-LIO output or connect it to Nav2 on the strength of this primitive alone.

Preparation/build scripts now pin an eight-patch source series and support upgrading a clean seven-patch checkout with patch 0008. Static script edits and patch review are not evidence of patch application or compilation; the user's VM must run the preparation script and the new CTest before any PASS is recorded.


## 15. Patch 0008 VM verification and patch 0009 integration requirement

**VM verification (2026-12-26):** The user applied the eight-patch source series in the isolated runtime checkout; the source worktree was clean and the lock recorded patches 0001–0008 with the immutable patch-0008 pin. With `ENABLE_PROFILING=ON` and `PROFILING_CSV_CPU=-1`, the `point_lio` package built successfully (`BUILD_RC=0`). CMakeCache confirmed the requested values. All four registered tests passed: `pointlio_state_layout_test`, `pointlio_lidar_frame_test`, `pointlio_runtime_facade_test`, and `pointlio_output_gate_test` (`TEST_RC=0`).

This verifies the standalone gate state machine only. Patch 0008 does not instantiate the gate in `laserMapping.cpp` and does not guard any ROS publisher or TF broadcaster. It is not yet a physical output interlock.

**Patch-0009 acceptance boundary:** instantiate exactly one `OutputGate` in the estimator process before any publication can occur, and pass/reference that same gate in every publishing function. Guard all six ROS output channels: initial-map cloud, registered world cloud, body cloud, Odometry, TF, and Path. Both Odometry and TF in the odometry routine must be guarded together. Also guard every direct publish/broadcaster callsite so future helper bypasses cannot leak output. The default state remains Closed; no production open transition is added until a reviewed initialization-quality policy and full reset transaction exist. Gate denial must not mutate path history or publish stale buffered content.

The implementation must include a publisher-boundary test seam proving that Closed and Faulted states result in zero ROS publish/broadcast calls across all six channels, while Enabled permits the expected calls. A source-level audit must enumerate every publish/sendTransform occurrence. VM build and CTest are required before recording patch 0009 as verified. Do not connect Point-LIO to Nav2 or enable robot motion based on the primitive or an incomplete gate integration.


## 16. Patch 0009: physical publisher gating and synchronized fault semantics

Project patch 0009 is pinned to `823111910158f5d201561d0faeef6fbbcaaa3afd`. It integrates the single `OutputGate` instance into `laserMapping.cpp` and guards all six ROS estimator output channels: initial-map cloud (`/Laser_map`), registered world cloud (`/cloud_registered`), body cloud (`/cloud_registered_body`), Odometry (`/aft_mapped_to_init`), TF (`camera_init -> body`), and Path (`/path`). Odometry and TF share one gated callback. Path history mutation is inside the gated callback so closed-gate scans do not accumulate poses for a later epoch. PCD persistence remains a separate non-ROS side effect and is not treated as one of these six channels.

The gate is constructed once in `main` on the estimator thread and defaults to Closed. Patch 0009 deliberately adds no production open call: until a reviewed reset transaction and initialization-quality policy exist, no ROS estimator output is allowed. This is an intentional fail-closed intermediate state, not a usable localization publisher configuration.

Patch 0008's original atomic load/store transitions had a race: a concurrent `fault()` could be overwritten by a later `close()` or unapproved-open store. Patch 0009 serializes transitions and `run_if_enabled()` callbacks with one mutex. Publication callbacks execute while holding that mutex; a concurrent fault waits for an already-entered callback to finish, and after `fault()` returns no new callback can pass. The `allows_output()` atomic accessor is only a fast pre-check; every actual publish/broadcast must still execute inside `run_if_enabled()`.

The expanded ROS-independent CTest simulates six output channels and checks Closed (zero callbacks), Enabled (one callback per channel), and Faulted (no further callbacks), plus foreign-thread sticky fault. This does not replace an actual ROS graph test. Source audit and VM validation must still confirm that every direct publisher `publish()` and TF `sendTransform()` call is inside the gated callback and that closed-gate ROS topics/TF remain silent.

**Verification status:** patch 0009, the prepare-script nine-patch migration, and the build-script nine-patch lock check are committed to `nav`, but have not yet been applied or built in the user's VM. No production publisher gating is considered verified until the user reports successful preparation, build, CTest, and a ROS graph zero-output check. Do not connect Nav2 or enable robot motion.

## 17. Patch 0010: bind the live ESEKF filters to the estimator owner thread

Project patch 0010 is pinned to `rexyll/robdog_nav2@00fe465a8b524b823c06befc063083074ce9afe7` and maintained at `patches/point_lio/0010-Bind-live-filters-to-owner-thread-runtime-facade.patch`. It follows patch 0009 and the fixed eight-patch source baseline.

The patch extends the Point-LIO process-local runtime facade and physically instantiates it in `laserMapping.cpp`:
- `PointLioRuntimeFacade` captures the thread that constructs it and provides typed 24D/30D active-filter snapshots through the authoritative ESEKF `get_x()` / `get_P()` accessors, encoded with the canonical state and row-major covariance codec.
- Typed live-filter replacement is permitted only through `OutputGate::run_if_closed()`. That gate operation holds the same transition mutex used by publication and `fault()`, so a concurrent fault waits for an in-progress mutation and no later mutation can start after the fault completes. A failed state/covariance replacement makes the output gate sticky Faulted.
- The facade is constructed on the Point-LIO main/estimator thread after both filter models and their initial covariance matrices are configured. The active 24D or 30D filter is snapshotted once at startup; the main processing loop checks that it is still running on the captured owner thread.
- The legacy `flg_reset` branch is changed from a partial reset (temporary state assignment plus covariance-only mutation and incomplete context clearing) to a terminal fail-closed rejection. It faults the output gate and stops processing rather than mutating the active estimator with an incomplete reset. This is not a ResetBackend and does not make reset requests available.
- The existing `pointlio_runtime_facade_test` is extended to cover 24D and 30D live filter snapshot/readback, replacement while the gate is Closed, mutation rejection while Enabled, and foreign-thread snapshot rejection with a sticky gate fault.

**Important limitations:** the startup snapshot reads the existing Point-LIO filter initialization state; it does not approve the upstream `P_init` / `P_init_output` matrices as production covariance priors. No production reset candidate factory, static calibration resolver, input generation/session fence, full context clear/rebuild, post-barrier evidence collector, or quality-gate-to-output-open integration is added. The gate remains Closed by default and no production open call is introduced. The patch is not yet applied, built, or tested in the user's VM; only patch hunk declarations have been programmatically counted in the repository. VM `git apply --check`, build, CTest, and a source audit are still required before any implementation PASS is recorded.

Next: apply patch 0010 in a clean, verified nine-patch Point-LIO checkout, then build and run the full Point-LIO CTest suite. Do not connect the process to Nav2 or enable motion.


## 12. Patch 0010 VM evidence and ResetBackend interface alignment

Patch 0010 was applied to a clean ten-patch checkout and independently built in the user's Ubuntu 24.04 / ROS 2 Jazzy VM. Its four CTests passed. A separately isolated Domain 100 Office1 bag run observed 4,668 LiDAR and 18,673 IMU messages over 105 seconds; all six output publishers were owned only by `/pointlio_mapping`, and all six output message counts remained zero. This verifies fail-closed graph behavior only; it is not estimator-quality, reset, ARM64 or hardware evidence.

The ROS-independent `ResetBackend` contract has been aligned with the Point-LIO facade's actual primitive:

- `reset_filter(mode, state, covariance)` replaces the active filter's complete state and covariance as one owner-thread operation. The concrete Point-LIO implementation must decode the canonical 24D/30D representation, call the matching live filter's state/covariance replacement, and verify immediate readback before returning success.
- `reset_context(new_epoch, barrier)` must invalidate the inactive filter and clear/reconstruct every epoch-scoped Point-LIO context object. It returns a nonzero host `CLOCK_MONOTONIC` barrier only after cleanup is complete.
- `verify_readback(..., epoch)` checks the active live filter plus context-cleared sentinels and the committed epoch.
- `fault_outputs()` is a sticky, thread-safe physical output-gate fault operation. The coordinator invokes it after output-close failure, invalid candidate admission after closure, any filter/context/readback failure, and output-enable failure. It must serialize against in-flight publication callbacks; it is deliberately permitted from a fault-reporting thread even when owner-thread affinity has been violated.
- The coordinator's intended backend order is now: close outputs → atomic filter state+covariance replacement → context reset/inactive-filter invalidation → nonzero post-clear barrier → synchronized readback → WAITING_FOR_INITIALIZATION. Only a separately accepted typed initialization evidence window may request output enable.

This interface refactor is committed on `nav`, but **has not yet been built or tested in the user's VM**. The concrete Point-LIO backend is not implemented by this change. In particular, `fault_outputs()` must be wired to the real Point-LIO `OutputGate::fault()`; the core fake backend test only verifies the contract call.

The remaining critical implementation is the same-process Point-LIO backend and a generation-tagged ingress boundary. A callback must carry the sensor-session/generation identity captured at ingress, and its original measurement time must be mapped with bounded uncertainty into the same host-monotonic domain as the post-clear barrier. Callback execution/receive time alone cannot establish that the measurement is post-reset. A batch evidence summary must be derived only from samples already admitted by that fence.
