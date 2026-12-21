# Initialization Quality Gate Contract

- Status: **Core quality-gate implementation present; concrete estimator/backend evidence collection pending**
- Date: 2026-11-29
- Scope: project-owned localization reset coordinator and future Point-LIO adapter
- Related policy: `docs/localization/estimator_epoch_fresh_state_policy.md`
- Related ROS contract: `docs/localization/ros_estimator_reset_control_contract.md`
- Fixed Point-LIO upstream pin remains: `97b0042e397ec71c327966abebff9b4b7e2c154a`

## 1. Purpose

A successful reset only establishes a fresh estimator epoch and leaves the coordinator in `WAITING_FOR_INITIALIZATION`. It does not establish that the estimator has received enough valid measurements, converged, or produced a trustworthy covariance.

This contract replaces the unsafe conceptual interface `complete_initialization(epoch, bool)` with a typed, epoch-bound evidence evaluation. No ROS client may submit a boolean, raw state vector, covariance matrix, sample counts, calibration approval, or quality metrics to open the output gate.

The quality gate is a local component constructed from an approved, versioned policy and trusted device/calibration configuration. Measurement evidence must be collected by the active estimator adapter from actual new-epoch sensor and estimator data. A test fixture may exercise the interface but must remain visibly test-only and non-publishing.

## 2. Required evidence groups

An evidence snapshot is valid only when every required group below is present, current, and internally consistent.

### 2.1 Epoch and source identity

- Evidence carries the exact reset epoch/generation. A mismatch is rejected.
- Each epoch carries a strictly increasing, adapter-assigned evidence-window sequence. The coordinator consumes every sequence once, including rejected windows; any duplicate or lower sequence is rejected. The sequence counter resets only when a new reset epoch is committed.
- Sensor session identifiers and device identities match the active session and the locally selected hardware profile.
- LiDAR and IMU timestamps belong to the same declared clock domain or to a validated mapping for this session.
- All samples are captured after the reset barrier; pre-reset samples and callbacks are rejected.
- Evidence records monotonic first/last sample timestamps and cannot be replayed from a prior evaluation. The active adapter assigns the monotonically increasing sequence; ROS clients cannot assign it.

### 2.2 Sensor readiness and time alignment

- IMU sample count and LiDAR scan count meet policy-defined minimums.
- Sample timestamps are finite, ordered, fresh, and within policy-defined maximum gap / age bounds. The evidence includes an evaluation timestamp from the same monotonic clock domain; age is computed as evaluation time minus last sample time, not trusted from a caller-provided age summary.
- The policy pins the expected clock-domain identity; evidence from a different domain is rejected.
- Clock synchronization is explicitly valid; offset and uncertainty are finite and within approved policy bounds.
- No mixed time domain, backward timestamp, stale sample, or unexplained sequence discontinuity is accepted.
- Queue/processor generation is the active epoch, and the reset context reports cleared/rebuilt state before collection starts.

### 2.3 IMU initialization quality

The evidence reports actual window statistics, not a caller-supplied pass bit:
- gyro mean magnitude and per-axis dispersion;
- accelerometer mean magnitude and per-axis dispersion;
- stationarity classification and the algorithm/version that produced it;
- finite values and valid units/frame convention;
- estimated gravity direction/magnitude and bias estimates are derived only from this epoch.

Thresholds for stationarity, gravity magnitude, bias, and dispersion must come from the approved device/mode initialization policy. This repository does not currently have validated MID-360/Lite3 thresholds; no numeric production thresholds are invented here.

### 2.4 LiDAR initialization quality

- Minimum scan and point counts are policy-defined.
- Scan timestamps and scan-to-IMU association are valid for the active epoch.
- The estimator reports registration/convergence status and quantitative residual/inlier or equivalent quality metrics.
- Metrics are finite and meet the approved mode/device policy.
- A synthetic scan fixture can only satisfy a test-only policy and cannot authorize production output.

The precise metric definitions must be bound to the selected Point-LIO implementation/version; do not assume a generic residual or inlier metric exists until verified in the pinned source and adapter.

### 2.5 Estimator and covariance health

- Estimator initialization/convergence state is obtained from the backend, not inferred from elapsed time.
- Active mode and state/covariance dimensions match the reset transaction (24/24×24 or 30/30×30).
- State and covariance are finite; covariance is symmetric and PSD under the approved numerical tolerance.
- Covariance diagonal/scale, condition/degeneracy indicators, and any required cross-covariance checks meet the versioned policy.
- Readback corresponds to the active epoch and the actual backend state after initialization.
- A finite PSD matrix alone is not sufficient evidence of statistically calibrated uncertainty. Until an approved MID-360 covariance profile and validation data exist, production trusted-odometry output remains blocked.

### 2.6 Static calibration eligibility

- Static calibration is resolved locally, not submitted as approval by a ROS client.
- Sensor model/serial or other stable device identity, frame convention, units, calibration procedure/version, calibration date, and content hash are checked.
- LiDAR-to-IMU extrinsics match the connected devices and approved calibration hash.
- Static calibration may be reused across epochs only if every identity/hash remains unchanged.
- Dynamic estimates (pose, velocity, gravity estimate, biases, time mapping, scan/map/IMU processor state) are never reused across epochs.

## 3. Policy and evidence separation

The gate consumes two distinct objects:

1. **InitializationQualityPolicy** — immutable local configuration selected by trusted bringup. It contains policy ID/version, device and sensor identity constraints, estimator mode, minimum sample/scan/point counts, timestamp age/gap bounds, clock uncertainty bounds, IMU stationarity bounds, LiDAR convergence bounds, and covariance health bounds. It also records whether the policy is production-approved or test-only.
2. **InitializationEvidence** — epoch-bound measurements and backend reports collected by the active adapter. It contains source/session IDs, timestamps, sample counts, clock diagnostics, IMU window statistics, LiDAR metrics, estimator convergence state, state/covariance health summary, readback epoch, and calibration identity/hash observed by the adapter.

A client request may select a policy identifier only. The server resolves that identifier against local approved configuration. The client cannot provide or override policy thresholds or evidence.

## 4. Evaluation result and state transition

The gate returns a structured result with:
- accepted/rejected;
- stable rejection reason codes (for example: `EPOCH_MISMATCH`, `STALE_SAMPLE`, `CLOCK_UNSYNCED`, `INSUFFICIENT_IMU_WINDOW`, `IMU_NOT_STATIONARY`, `LIDAR_NOT_CONVERGED`, `COVARIANCE_UNHEALTHY`, `CALIBRATION_IDENTITY_MISMATCH`, `BACKEND_READBACK_MISMATCH`, `TEST_POLICY_NOT_ALLOWED`);
- policy ID/version and evidence sequence/window identity;
- diagnostic values needed to explain the decision.

Only a successful evaluation for the coordinator's current pending epoch may transition `WAITING_FOR_INITIALIZATION → TRACKING`. Rejected or incomplete evidence leaves output disabled. Stale epoch evidence is rejected. A backend integrity failure, impossible state, or inconsistent readback faults the coordinator and keeps output disabled; ordinary not-yet-ready evidence remains waiting and may be reevaluated with a fresh, non-replayed evidence window.

The decision is performed inside the trusted adapter/coordinator boundary. There is no public ROS service that accepts `quality_gate_passed=true`.

## 5. Failure and recovery semantics

- Missing data, insufficient window, unsynchronized clocks, or not-yet-converged estimator: remain `WAITING_FOR_INITIALIZATION`, output disabled; collect a new window.
- Epoch mismatch, stale/replayed evidence, invalid metrics, wrong dimensions, or policy mismatch: reject that evidence; output remains disabled.
- Calibration identity/hash mismatch or backend readback/integrity failure: enter `FAULTED` where continuing could mix incompatible state; output remains disabled.
- No automatic fallback to upstream hard-coded covariance, zero covariance, synthetic fixture, or prior-epoch estimate.
- Recovery from `FAULTED` requires explicit lifecycle/process reconstruction and a fresh reset transaction under the same frozen reset policy.

## 6. Verification plan

Before any production output path is added, tests must cover:
- every required evidence group missing, malformed, non-finite, stale, or from the wrong epoch;
- time moving backward, mixed clock domains, offset/uncertainty boundary, and sample-gap boundary;
- insufficient and sufficient IMU/LiDAR windows, with policy boundary tests;
- IMU stationarity and gravity/bias metric boundary tests;
- LiDAR convergence/residual/degeneracy boundary tests using metrics actually exposed by the pinned backend;
- 24-DOF and 30-DOF state/covariance health and readback checks;
- calibration device identity/hash mismatch and permitted same-device reuse;
- duplicate/replayed evidence window rejection;
- pending evidence never opens output until every gate is satisfied;
- current-epoch success opens output exactly once; stale-epoch success never does;
- production policy rejects synthetic/test evidence and test-only policy cannot enable production outputs;
- all integrity failures remain fail-closed.

## 7. Current implementation boundary and next steps

The ROS-independent core now exposes `complete_initialization(epoch, policy, evidence)` and `evaluate_initialization_quality(...)`; there is no bare-boolean completion API. The coordinator checks epoch and evidence-window replay, validates policy/evidence metrics, and opens TRACKING only after an accepted typed evidence window. The reset backend must also return a nonzero host-monotonic reset barrier after clearing epoch-scoped context. The coordinator binds the epoch to the selected IMU/LiDAR connection-session IDs and clock domain, rejects evidence from a changed session, rejects samples at or before the reset barrier, and rejects a policy whose clock domain differs from the reset context. These checks are core logic only; no production collector currently supplies trusted session identity, barrier timestamps, or estimator metrics.

Implementation order:
1. **Core typed policy/evidence gate:** implemented in `robodog_localization_core`; it validates epoch, freshness, clock domain, sample counts, IMU/LiDAR quality, covariance dimensions/health, readback epoch, and evidence-window replay.
2. **Epoch input fencing:** implemented for reset barrier, source connection sessions, and clock-domain binding. `ResetBackend::reset_context` must return the barrier only after its epoch-scoped queues/processors have been cleared.
3. **Core verification:** deterministic fake-backend tests cover successful and rejected evidence, replay, reset failures, source-session changes, pre-barrier samples, and missing barrier timestamps. These are software fixtures, not sensor evidence.
4. **Production policy:** still unavailable; no MID-360/Lite3 covariance, stationarity, clock, or LiDAR quality thresholds are approved. Synthetic/test evidence cannot authorize a production policy.
5. **ROS adapter collector:** pending. The current ROS node remains a reset-control shell without an estimator backend and does not publish Odometry/TF.
6. **Point-LIO backend collector:** pending. The pinned-source audit must be respected; do not infer convergence or covariance outputs from initialization flags or filter internals without a synchronized, version-pinned in-process adapter and tests.

This contract does not claim that the pinned Point-LIO backend exposes all required metrics, that MID-360 calibration/covariance is approved, or that a production initialization gate is implemented. Until those gaps close, no trusted Odometry/TF/Nav2 output is permitted.
