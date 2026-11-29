# Estimator Epoch Fresh-State Policy

- Status: **Frozen design policy; implementation not yet present**
- Date: 2026-11-29
- Scope: project-owned localization adapter/reset coordinator around the pinned Point-LIO ESEKF models
- Upstream Point-LIO pin: 97b0042e397ec71c327966abebff9b4b7e2c154a
- Related contract: docs/implementation/point_lio_jazzy_poc_baseline.md §11–§13

## 1. Purpose and non-goals

A reset starts a new estimator epoch. It must not silently carry state learned in the previous epoch into a new dataset, process, sensor connection, calibration identity, or estimator mode.

This policy specifies where each state component comes from. It does not claim that the current Point-LIO hard-coded prior is statistically calibrated, that MID-360/Lite3 hardware values are known, or that a usable odometry stream can already be produced.

The policy is intentionally fail-closed: a nominal zero/default value is not evidence that the corresponding state is initialized or valid.

## 2. Three provenance classes

Every reset candidate field must be tagged with one of these sources:

1. **Validated static calibration/configuration** — immutable, versioned input with device identity, frame convention, units, calibration procedure/date, content hash, and explicit approval status. It may be reloaded across epochs only while all referenced device/configuration identities still match.
2. **New-epoch measurement initialization** — estimated from samples captured after the reset barrier and belonging exclusively to the new generation. It must pass freshness, time-domain, stationarity/quality, and numerical checks. No prior-epoch estimate may seed it.
3. **Synthetic test fixture** — deterministic values used only by unit tests. It must be visibly marked test-only and cannot be loaded by hardware/production bringup.

Unknown or missing provenance means UNINITIALIZED, not a default accepted value.

## 3. State policy common to both models

| State | Reset nominal / source | Reuse across epochs | Output gate |
|---|---|---|---|
| Position pos | Zero in the new estimator-local camera_init origin; this defines a new local origin, not a globally known position | Never carry previous estimate | No pose output until new-epoch initialization succeeds |
| Orientation rot | Reinitialize from new-epoch IMU initialization; gravity can constrain roll/pitch only. Yaw requires an independently trusted heading source if globally meaningful yaw is required | Never carry previous estimate | Must pass finite/unit quaternion and orthogonality checks; yaw provenance recorded |
| LiDAR→IMU rotation offset_R_L_I | Reload only from validated, device-matched extrinsic calibration | Reuse only under exact sensor identity + calibration hash match | Missing/mismatched calibration blocks estimator activation |
| LiDAR→IMU translation offset_T_L_I | Reload only from validated, device-matched extrinsic calibration | Same rule as rotation | Missing/mismatched calibration blocks estimator activation |
| World velocity vel | Nominal zero only as an initialization placeholder; establish valid initial velocity from a new-epoch stationary/motion initialization procedure | Never carry previous estimate | No valid odometry until initialization and covariance gates pass |
| Gravity | Estimate direction/magnitude from a new-epoch stationary IMU window, with sensor convention and units validated | Do not carry estimated gravity; a physical magnitude constant may come from validated configuration, not a prior estimate | Require sufficient samples, stationarity, finite values, and consistent magnitude |
| Gyro bias bg | Estimate from a new-epoch stationary IMU window | Never carry prior estimate | Require bias initialization gate; no silently inherited bias |
| Accelerometer bias ba | Estimate from a new-epoch stationary IMU window with validated gravity/axis convention | Never carry prior estimate | Require bias initialization gate |
| Time alignment / clock mapping | Rebuild from current process/session and new sensor connection generation | Never carry prior time cursors or clock mapping | Reject stale, backward, mixed-domain, or pre-barrier samples |
| IMU processor, queues, scan/map, initialization windows | Empty/reconstruct for the new generation | Never reuse | Any uncleared context blocks reset commit |
| Epoch/generation | Monotonically increment; all callbacks and queued samples carry/capture generation | Never reuse | Old-generation data is rejected |

A zero nominal for position/velocity is only a coordinate/initialization seed. It does not by itself satisfy the estimator initialization gate or justify publishing a zero covariance.

## 4. Mode-specific state policy

### 4.1 Input mode (use_imu_as_input=true, 24 DOF)

Fixed state order: pos, rot, offset_R_L_I, offset_T_L_I, vel, bg, ba, gravity.

- omg is not a state in this model. Angular velocity must come from a time-aligned, validated gyro measurement corrected by the new-epoch bg; its uncertainty must include measurement noise and bias uncertainty/correlation. It must not be fabricated from the 24×24 state covariance.
- acc is not a state in this model. Linear acceleration is not inferred as a directly estimated state.
- bg, ba, and gravity are reinitialized from the new epoch; no old filter or IMU processor state is retained.

### 4.2 Output mode (use_imu_as_input=false, 30 DOF)

Fixed state order: pos, rot, offset_R_L_I, offset_T_L_I, vel, omg, acc, gravity, bg, ba.

- omg and acc nominal values are initialized only from the new-epoch IMU initialization path after axis, unit, timestamp, and sensor identity checks. They are not copied from the previous epoch.
- bg, ba, and gravity follow the common new-epoch measurement policy.
- The current upstream default use_imu_as_input=false is not evidence that output mode is the runtime mode; the actual mode is captured once per reset transaction and logged.

## 5. Non-active filter and mode switching

The non-active filter is marked INVALID_FOR_USE on every reset. It is not required to be synchronously initialized, but it must never be silently reused.

A runtime mode switch is a full estimator reinitialization:
1. close input and output gates;
2. increment generation and invalidate queued callbacks;
3. construct a fresh state and prior for the target mode;
4. reset all shared IMU/time/scan/map context;
5. run the target mode's complete initialization gates;
6. permit tracking/output only after readback and health checks pass.

No mode switch may restore a cached state or covariance from the non-active filter.

## 6. Covariance prior policy

The upstream source currently hard-codes different initial covariance matrices for input and output modes. Those matrices are source-code defaults, not MID-360/Lite3 calibration and not a validated statistical prior.

Therefore:

- Production/hardware activation requires an explicit, versioned, mode-specific covariance profile with documented units/statistical interpretation, device applicability, provenance, and validation evidence.
- Until such a profile is approved, the prior is UNAVAILABLE_FOR_PRODUCTION; reset may be exercised only in synthetic test harnesses or explicitly labeled software-only experiments that cannot publish trusted odometry or connect to robot_localization/Nav2.
- Synthetic tests must construct finite, symmetric, positive-semidefinite matrices of exactly 24×24 or 30×30, with explicit fixture IDs. Tests must not copy the upstream hard-coded constants and label them calibrated.
- A profile's diagonal values alone are insufficient evidence. Cross-covariance assumptions, parameter scaling, SO(3) tangent convention, and initialization procedure must be documented and tested.
- Any invalid dimension, NaN/Inf, asymmetry, materially negative eigenvalue, unsupported mode, or missing provenance rejects the candidate before it touches the active filter.

## 7. Reset transaction acceptance checklist

A reset candidate can commit only if all applicable checks pass:

- [ ] Runtime mode captured once and fixed for the transaction.
- [ ] Sensor/device identity and calibration hashes match the selected configuration.
- [ ] Extrinsics are validated static calibration, not defaults or stale estimates.
- [ ] All estimated fields are tagged as new-epoch initialization or remain explicitly uninitialized.
- [ ] No previous-epoch state, bias, gravity estimate, velocity, clock mapping, queue, scan, map, or IMU processor state is reused.
- [ ] Covariance prior is either an approved profile or the transaction is restricted to a test-only/non-publishing environment.
- [ ] State/P dimensions, finite values, symmetry, PSD, and readback checks pass.
- [ ] Old-generation inputs and callbacks are rejected.
- [ ] Output remains disabled through WAITING_FOR_INITIALIZATION; only a complete initialization gate may enter TRACKING.
- [ ] Any failure enters FAULTED and keeps output disabled.

## 8. Evidence boundary and next implementation step

This policy is a design artifact only. It does not fix the upstream reset defect, implement an adapter, validate a covariance model, or prove ROS/runtime behavior.

Next implementation step: create a ROS-independent C++17 reset coordinator with typed 24-DOF/30-DOF policy descriptors, injected filter/context seams, generation fencing, readback, and deterministic failure injection. Implement RST-01..RST-12 against fake seams before any fixed-upstream integration. Keep Point-LIO, ROS graph, sensor SDKs, and motion control out of the unit-test target.
