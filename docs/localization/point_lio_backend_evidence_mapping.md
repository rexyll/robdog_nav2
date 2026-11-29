# Pinned Point-LIO Backend Evidence Mapping

- Date: 2026-11-29
- Status: **Read-only source audit; no production collector or backend implementation yet**
- Upstream: `hku-mars/Point-LIO` commit `97b0042e397ec71c327966abebff9b4b7e2c154a`
- ROS 2 port: Intel `open-edge-platform/edge-ai-suites` commit `decbb06fc1b746b229957b66b92ab972e1f05609`, patches 0001–0003
- Related contracts: `initialization_quality_gate_contract.md`, `estimator_epoch_fresh_state_policy.md`, `point_lio_jazzy_poc_baseline.md`
- This document records only fields and behavior confirmed in the pinned source. It does not claim that the ROS 2 port has been built or run in the user's VM, or that real sensor evidence exists.

## 1. Confirmed in-process state and covariance access

The pinned source declares two global ESEKF instances in `src/Estimator.cpp`:

| Runtime mode | State type | Error-state dimension | State field order |
|---|---|---:|---|
| `use_imu_as_input=true` | `state_input` / `kf_input` | 24 | pos, rot, offset_R_L_I, offset_T_L_I, vel, bg, ba, gravity |
| `use_imu_as_input=false` | `state_output` / `kf_output` | 30 | pos, rot, offset_R_L_I, offset_T_L_I, vel, omg, acc, gravity, bg, ba |

The pinned IKFoM `esekf` exposes:
- `get_x() const` and `get_P() const` for read-only state/covariance access;
- `change_x(state&)` and `change_P(cov&)` for reset writes;
- `change_x()` rebuilds manifold index bookkeeping when the supplied state has no built state-index vectors.

These are C++ object APIs inside the Point-LIO process. They are not ROS topics/services, are not remotely readable by a separate adapter process, and do not themselves provide a synchronized snapshot or an epoch identifier. Any production bridge must execute inside the same process and under a processing/reset barrier that prevents concurrent mutation while copying x/P.

## 2. What the pinned source actually exposes for initialization

### 2.1 IMU initialization

Confirmed in `src/IMU_Processing.h/.cpp` and `src/laserMapping.cpp`:

- `MAX_INI_COUNT` is fixed at 100.
- `ImuProcess::IMU_init()` accumulates `mean_acc` and `mean_gyr` over received IMU samples and increments private `init_iter_num`.
- `mean_acc`, `imu_need_init_`, `after_imu_init_`, and `b_first_frame_` are public members. `mean_gyr` and `init_iter_num` are private.
- Once `init_iter_num > MAX_INI_COUNT`, `imu_need_init_` becomes false. The main loop then calls `Set_init()`, derives an initial gravity-alignment rotation, and sets `after_imu_init_`.
- The inspected code does not calculate an IMU stationarity variance/window-dispersion statistic, does not expose a timestamped initialization window summary, and does not provide a typed initialization result.
- `mean_gyr` is accumulated but is not assigned to the filter gyro-bias state in the inspected initialization path. Do not report it as an initialized bias.

Consequently, `after_imu_init_ == true` means the fixed sample-count initialization path ran; it is not proof of stationarity, calibrated bias, time synchronization, or statistically valid covariance. The adapter may independently count and analyze actual post-barrier IMU messages, but must label those derived statistics as adapter measurements and validate their units/frame/time provenance.

### 2.2 LiDAR map and measurement update

Confirmed in `src/laserMapping.cpp` and `src/Estimator.cpp`:

- The first local map is populated until `init_feats_world->size() >= init_map_size`, after which `init_map` becomes true.
- `init_map` therefore reports that the initial map reached a configured point-count condition. It is not an estimator convergence indicator.
- `h_model_input/output` rejects an update when its effective feature count is zero by setting `dyn_share.valid=false`; it increments `effct_feat_num` for selected plane correspondences.
- `update_iterated_dyn_share_modified()` sets `maximum_iter=1` in the pinned initializer, returns false when the measurement callback marks the update invalid, and otherwise returns true after one update. It does not expose a convergence metric or perform multiple relinearization iterations.
- The `converge` member exists in the dynamic-share structure, but the inspected Point-LIO measurement code does not populate it as a usable convergence report.

Therefore, a successful update return or `init_map == true` must not be relabeled as “LiDAR converged”. A future collector can record scan counts, accepted-update counts, effective correspondence counts, and explicitly defined residual statistics only after their exact collection point and semantics are instrumented and tested. Production thresholds remain unapproved.

## 3. Reset-relevant state/context inventory

The pinned `flg_reset` branch in `src/laserMapping.cpp` currently:
- calls `p_imu->Reset()`;
- replaces `feats_undistort`;
- resets the active filter covariance using `change_P(P_init)` or `change_P(P_init_output)`;
- assigns a default state to temporary `state_in/state_out`, but does not pass that state to `change_x()`;
- resets first-scan/map flags and recreates the IVox map.

It does not establish a complete new epoch. The earlier source audit in `point_lio_jazzy_poc_baseline.md §12.4` records the critical x/P inconsistency: the active filter state is not reset while its covariance is replaced. The reset branch also does not demonstrate a complete clear/rebuild of every input queue, time cursor, scan accumulator, map staging buffer, and output state.

The adapter-owned reset context must explicitly account for at least:

| State/context | Pinned source location | Required adapter action |
|---|---|---|
| Active filter x and P | `kf_input/kf_output`; `get_x/get_P/change_x/change_P` | Replace both under one output-closed barrier; read back both |
| Inactive filter | other global filter instance | Mark invalid for use or reset explicitly; never silently reuse after a mode switch |
| IMU initialization | `p_imu` | Reset/reconstruct and validate all required flags/statistics; do not assume upstream Reset covers the complete epoch |
| IMU queue and last/next samples | `imu_deque`, `imu_last`, `imu_next` | Clear old-generation samples and re-prime from post-barrier samples |
| LiDAR queues/time buffers | `lidar_buffer`, `time_buffer`, `lidar_pushed`, `imu_pushed` | Clear and fence old callbacks |
| Timestamp cursors | `last_timestamp_lidar`, `last_timestamp_imu`, `time_current`, `time_update_last`, `time_predict_last_const`, `t_last`, first-scan timestamps | Reinitialize with explicit validity flags; never reuse prior-epoch cursors |
| Current scan / undistorted points | `Measures`, `feats_undistort`, downsampled point vectors | Clear and reject pre-barrier data |
| Local map | `init_map`, `init_feats_world`, `ivox_` | Reconstruct all map staging and search structures |
| Output state | odometry publisher, TF broadcaster, path/cloud publishers | Disable before barrier and keep disabled until the project-owned quality gate accepts the current epoch |

This table is a minimum inventory, not proof that every symbol has already been reset by a new adapter.

## 4. Timestamp and source identity boundary

- Point-LIO receives ROS IMU and LiDAR messages and uses their ROS header stamps as seconds-valued doubles in synchronization and propagation.
- The project baseline separately audits Livox Driver2 1.2.6 CustomMsg `timebase/header.stamp` and per-point `offset_time` semantics. The adapter must preserve the original message timestamps and point offsets; it must not infer PTP lock or zero LiDAR/IMU offset from equal units alone.
- The pinned Point-LIO code does not provide a stable device serial/session identity, calibration content hash, host monotonic receive timestamp, clock-domain identifier, or reset epoch. Those must be captured/assigned at the trusted ROS adapter ingress and local configuration boundary.
- Existing `time_diff_lidar_to_imu` and `time_lag_IMU_wtr_lidar` adjustment variables are not proof of measured clock synchronization. Their configured/effective values and provenance must be recorded separately.

## 5. Evidence mapping: implementable now vs. not exposed

| Quality-gate concept | Actual source evidence | Status / rule |
|---|---|---|
| Active estimator mode | `use_imu_as_input` parameter | Read once at process configuration; bind every reset and snapshot to that mode |
| State/covariance dimensions | `kf_input` 24D / `kf_output` 30D and `get_x/get_P` | Available in-process; copy under barrier and validate dimensions, finite values, symmetry, PSD and readback |
| IMU initialization completion | `imu_need_init_`, `after_imu_init_`, fixed 100-sample counter behavior | Available but weak; not a stationarity or bias-quality pass |
| IMU sample count/window | No public exact count/window snapshot | Adapter must count actual post-barrier samples itself |
| IMU mean acceleration | `p_imu->mean_acc` | Available; only meaningful with validated units, axes, timestamps and a defined sample window |
| IMU mean gyro | private `mean_gyr` | Not directly exposed; do not make it a production gate field without an explicit internal accessor or adapter-side accumulation |
| IMU dispersion/stationarity | No variance or stationarity result | Not exposed; adapter-side calculation required and needs approved thresholds |
| LiDAR map initialized | `init_map` | Available in process; only point-count/map readiness, not convergence |
| LiDAR update accepted | return value of `update_iterated_dyn_share_modified()` | Available at call site; means measurement update accepted, not converged |
| Effective correspondences | `effct_feat_num` | Internal transient count; instrument at update boundary and define aggregation/window |
| LiDAR residual distribution / inlier ratio | Per-point plane residual exists in measurement model, but no stable exported summary | Requires explicit instrumentation, documented formula and tests; no generic “inlier ratio” claim |
| Estimator convergence | No validated convergence output in the inspected pinned path | Not exposed; cannot be asserted from elapsed time, map initialization, or successful update return |
| Backend readback | `get_x()`, `get_P()` | Available in-process; must be captured after reset/initialization under synchronization |
| Sensor identity/calibration hash | Not in Point-LIO core state | Trusted adapter/configuration responsibility |
| Host monotonic freshness | Not in Point-LIO messages/state | Trusted adapter ingress responsibility |

## 6. Integration architecture decision

The Point-LIO C++ estimator objects and internal queues are process-local. A separate ROS node cannot implement a correct `ResetBackend` by observing only `/aft_mapped_to_init`; the ROS output omits state/covariance fields and the current upstream reset path is inconsistent.

The first production-capable integration seam must therefore live **inside the same Point-LIO process** (or a deliberately refactored library/process boundary that owns the estimator objects). It must expose a narrow project-owned interface to the localization adapter:

1. request a reset barrier and close all estimator output publishers;
2. construct a mode-specific fresh state and an explicitly approved covariance profile (production remains blocked until such a profile exists);
3. replace active x and P, invalidate the inactive filter, clear/rebuild all queues/time/map/IMU context, and commit a new generation;
4. provide a synchronized readback snapshot of x/P/context after reset;
5. collect post-barrier IMU/LiDAR evidence with adapter-assigned monotonic sequence and receive timestamps;
6. report only metrics that are actually observed or explicitly instrumented; do not synthesize a `converged` boolean;
7. keep output closed while evidence is incomplete or while production covariance/calibration policy is unavailable.

The reset barrier must be coordinated with the Point-LIO processing loop. The exact executor/threading model in the Intel ROS 2 patch must be verified before choosing a mutex or callback-group implementation; do not assume the upstream ROS 1 `spinOnce()` threading model survived unchanged.

## 7. Immediate implementation sequence

1. Audit the fixed Intel ROS 2 patch's main-loop/executor and publisher lifecycle changes; record which thread owns estimator mutation and how callbacks are serialized.
2. Add a small internal Point-LIO runtime facade around the actual globals. First tests must prove same-thread/barrier behavior and x/P readback; no ROS output is enabled.
3. Implement the project-owned reset operation through `change_x()` + `change_P()` and complete context clear/rebuild. Add fault injection at every stage and test both 24D and 30D modes.
4. Add adapter-side post-barrier sensor ingress counters and host monotonic timestamps. Keep device time, ROS time and host monotonic time distinct.
5. Instrument actual LiDAR update accepted/effective-correspondence/residual data without calling it convergence; add deterministic unit/integration tests for the metric definitions.
6. Extend the typed initialization gate only with these observed metrics. Production acceptance remains blocked until approved hardware-specific thresholds, static calibration identity/hash and covariance profile are supported by device evidence.
7. Only after the above gates pass may a separate pose/twist/covariance adapter be considered. Do not publish trusted Odometry/TF/Nav2 inputs or motion commands in this phase.

## 8. Fixed source links

- [Point-LIO common state declarations](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/include/common_lib.h)
- [Point-LIO ESEKF implementation](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/include/IKFoM/IKFoM_toolkit/esekfom/esekfom.hpp)
- [Point-LIO IMU initialization](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/src/IMU_Processing.cpp)
- [Point-LIO estimator update](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/src/Estimator.cpp)
- [Point-LIO main processing loop and reset path](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/src/laserMapping.cpp)
- [Intel fixed ROS 2 port and patch series](https://github.com/open-edge-platform/edge-ai-suites/tree/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo)


## 9. Intel ROS 2 patch executor and callback ownership

The fixed Intel Patch 0001 changes the ROS 1 `AsyncSpinner` path to:
- construct `rclcpp::executors::MultiThreadedExecutor`;
- add the Point-LIO node;
- call `executor->spin_some()` from inside the existing 500 Hz estimator main loop before `sync_packages(Measures)`.

The executor type name alone does not mean callbacks are currently running in a worker pool. In ROS 2 Jazzy `rclcpp`, `Executor::spin_some()` calls `spin_some_impl()`, which obtains ready executables and calls `execute_any_executable()` synchronously in the calling thread. The worker-thread creation loop is in `MultiThreadedExecutor::spin()`; Patch 0001 does not call `spin()` or start a background executor thread.

**Current-thread conclusion:** under the pinned Patch 0001 control flow, sensor callbacks and any future service callbacks serviced by that `spin_some()` execute serially on the estimator main-loop thread, and the main loop proceeds to `sync_packages` / ESEKF processing only after `spin_some()` returns. This provides a possible serialized integration seam, but it is an implicit property of the current call pattern, not a guarantee if the executor is later moved to a background thread or changed to `spin()`.

The callbacks' old `m_time`/buffer lock calls are commented out in the patch. They are therefore relying on the synchronous `spin_some()` call pattern for serialization. A future patch must make the ownership contract explicit and test it. Preferred choices are:
1. use `SingleThreadedExecutor` explicitly while callbacks and estimator processing remain in one loop; or
2. if a background/multi-threaded executor is required, add a shared, audited synchronization/barrier protocol covering every callback queue and every estimator/context mutation.

For a reset service integrated in this process, the callback must execute the complete reset transaction on the serialized estimator thread (or submit a request that the main loop commits before any further processing/output). It must close output first and must not start a detached reset worker.

**Queued sensor-message caveat:** serialization does not prove that a message delivered after the reset callback was measured after the reset barrier. The middleware may already have queued old IMU/LiDAR samples. The runtime facade must fence or drain pre-reset queued samples, preserve original measurement stamps, bind callbacks to the active connection/session generation, and require strictly post-barrier sample timestamps under the approved clock policy. Host receive time captured only when a queued callback finally executes is not sufficient by itself to establish sample freshness.

Fixed references:
- [Intel ROS 2 Patch 0001](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches/0001-Port-Point-LIO-to-ROS2-and-add-benchmarking-instrume.patch)
- [ROS 2 Jazzy rclcpp Executor::spin_some](https://github.com/ros2/rclcpp/blob/jazzy/rclcpp/src/rclcpp/executor.cpp)
- [ROS 2 Jazzy MultiThreadedExecutor::spin](https://github.com/ros2/rclcpp/blob/jazzy/rclcpp/src/rclcpp/executors/multi_threaded_executor.cpp)
