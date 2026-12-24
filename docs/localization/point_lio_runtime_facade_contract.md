# Point-LIO Same-Process Runtime Facade Contract

- Status: **partial source implementation: typed state layout/readback tests and typed LiDAR-frame profiling association; reset facade and production backend are not implemented**
- Scope: project-owned reset/readback/evidence boundary inside the pinned Point-LIO ROS 2 process
- Point-LIO base: `hku-mars/Point-LIO@97b0042e397ec71c327966abebff9b4b7e2c154a`
- ROS 2 port and patches: `open-edge-platform/edge-ai-suites@decbb06fc1b746b229957b66b92ab972e1f05609`, patches 0001–0003; project patch 0004 is pinned in `rexyll/robdog_nav2@206f15aad3ae14296ce6e63f160d49bd5aced59c`; project patch 0005 is pinned in `rexyll/robdog_nav2@f3b380151277c756a3220855f552ba3d2a146836`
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

1. Continue the separate project patch series after Intel patches 0001–0003. Patch 0004 adds typed layout assertions and live filter readback tests; patch 0005 binds LiDAR frame metadata to each frame and removes unbounded/write-only timing arrays. The complete facade remains future work. Never hand-edit the user's generated Point-LIO checkout.
2. Implement explicit 24D/30D state conversion with tests for every manifold field and covariance index. Do not assume a flat vector is the same as the ESEKF's storage layout.
3. Add same-thread reset/readback tests and fault injection after each transaction stage. Verify no output publication during reset or after any partial failure.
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
