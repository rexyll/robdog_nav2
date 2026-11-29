# ROS 2 Estimator Reset Control Contract

- Status: **Design baseline; ROS interface package and runtime server not implemented**
- Date: 2026-11-29
- Scope: project-owned ROS 2 control plane around `robodog_localization_core::ResetCoordinator`
- Related:
  - `docs/localization/estimator_epoch_fresh_state_policy.md`
  - `docs/implementation/point_lio_jazzy_poc_baseline.md` §11–§13
  - `src/robodog_localization_core/include/robodog_localization_core/reset_coordinator.hpp`

## 1. Purpose

Define a narrow ROS 2 control contract for requesting a new estimator epoch and observing its state. This is not a Point-LIO reset implementation and does not authorize estimator output.

The first implementation must preserve the existing diagnostics-only behavior until a backend is explicitly injected and its reset/readback contract is verified. With no backend connected, every reset request must be rejected without changing epoch, phase, or output-gate state.

## 2. Control-plane separation

The ROS API must not let an arbitrary ROS client supply trusted estimator state, covariance, calibration approval, or initialization approval.

In particular, the service request must **not** contain:
- 24-DOF or 30-DOF state arrays;
- covariance matrices or caller-selected covariance provenance;
- booleans such as `static_calibration_valid` or `initialization_policy_valid`;
- a caller-controlled `test_only=false` escape hatch;
- arbitrary Point-LIO internal state or queue contents.

Those values belong to a backend-owned candidate factory and validated configuration path. The existing C++ `ResetCandidate` remains an internal coordinator/backend boundary, not a remotely writable ROS message.

## 3. Proposed ROS interface

Create a dedicated `robodog_localization_interfaces` package using `rosidl`.

### 3.1 `ResetEstimator.srv` request

| Field | Type | Meaning |
|---|---|---|
| `request_id` | string | Caller-generated non-empty idempotency/correlation token |
| `expected_epoch` | uint64 | Compare-and-swap guard; must equal the currently observed epoch |
| `target_mode` | uint8 | Explicit estimator mode: INPUT_24 or OUTPUT_30 |
| `calibration_profile_id` | string | Identifier resolved against locally installed, hash-verified approved calibration |
| `initialization_policy_id` | string | Identifier resolved against locally installed, versioned initialization policy |

No request field can assert that a profile or policy is valid. The server resolves identifiers locally and rejects unknown, revoked, device-mismatched, or unapproved records. The server must not accept a filesystem path or URL as a profile identifier.

### 3.2 `ResetEstimator.srv` response

| Field | Type | Meaning |
|---|---|---|
| `accepted` | bool | Request admitted to the serialized reset executor; not a claim that initialization or tracking completed |
| `request_id` | string | Echo of accepted/rejected request correlation token |
| `current_epoch` | uint64 | Epoch known when the response is formed |
| `phase` | uint8 | Current reset phase |
| `output_enabled` | bool | Must remain false until the initialization quality gate completes |
| `reason` | string | Stable machine-readable rejection/failure code plus concise detail |

A successful service response means only that the request passed admission checks and was queued/started. It does **not** mean the estimator is TRACKING. Clients must observe the status stream for completion.

### 3.3 `LocalizationStatus.msg`

Publish a latched/transient-local status snapshot and subsequent transitions containing:
- timestamp;
- current epoch/generation;
- estimator mode;
- reset phase;
- output gate state;
- backend connected / reset backend available;
- active request id;
- last stable error/rejection code.

The status message must not contain raw state or covariance in this first interface version. Detailed numerical state export is a separate, explicitly reviewed interface.

### 3.4 Enumerations

Use stable numeric values and document them in the interface package:
- mode: `UNSPECIFIED=0`, `INPUT_24=1`, `OUTPUT_30=2`;
- phase: `UNINITIALIZED=0`, `TRACKING=1`, `RESETTING=2`, `WAITING_FOR_INITIALIZATION=3`, `FAULTED=4`.

Unknown enum values are rejected. Never silently map an unknown mode to a default.

## 4. Admission and concurrency semantics

The server validates, in order:
1. request id is non-empty and within a documented length bound;
2. target mode is supported;
3. expected epoch exactly matches the current epoch;
4. no reset transaction is already active;
5. phase is not FAULTED;
6. backend is connected and reset-capable;
7. profile and policy identifiers resolve to locally approved, device-matched records;
8. a backend-owned candidate can be created for the target mode.

The request is then admitted to one serialized reset executor/barrier. Concurrent requests are rejected as BUSY; they are not silently queued behind an unknown state. Repeated request IDs return the cached result for that request and must not execute a second reset. Reuse of a request ID with different request content is rejected as an idempotency conflict.

Stable initial reason codes:
- `INVALID_REQUEST_ID`
- `UNSUPPORTED_MODE`
- `STALE_EPOCH`
- `BUSY`
- `FAULTED`
- `BACKEND_UNAVAILABLE`
- `PROFILE_NOT_APPROVED`
- `POLICY_NOT_APPROVED`
- `DEVICE_IDENTITY_MISMATCH`
- `CANDIDATE_REJECTED`
- `RESET_COMMIT_FAILED`
- `INITIALIZATION_GATE_FAILED`
- `IDEMPOTENCY_CONFLICT`

## 5. State transition and fail-closed rules

- Before touching backend state, close estimator output and invalidate the prior generation.
- During reset, input callbacks and queued work must be fenced by generation; old-generation samples/callbacks are rejected.
- Reset must include filter state, covariance, IMU processor, time mapping/cursors, initialization windows, scan queues, map context, and all mode-specific active/inactive filter validity.
- The backend must perform state → covariance → context reset under one serialized barrier and then read back state, covariance, epoch, and context-cleared sentinels.
- Any partial commit, readback mismatch, timeout, or context-clear failure transitions to FAULTED and leaves output disabled. No automatic rollback or retry is allowed.
- A committed reset transitions to WAITING_FOR_INITIALIZATION. Only fresh new-epoch measurements passing the full initialization/health gate may transition to TRACKING and enable output.
- A successful reset service response must never itself enable output.
- If backend is absent (the current implementation), reject with `BACKEND_UNAVAILABLE`; remain in the diagnostics-only shell and publish no state estimate.

## 6. Lifecycle interaction

- UNCONFIGURED: no reset service server is available.
- INACTIVE: service may exist only if backend configuration is valid; otherwise reject all requests as BACKEND_UNAVAILABLE.
- ACTIVE: diagnostics/status are published; reset admission is enabled only after backend readiness checks pass.
- DEACTIVATE: close output gate first, stop accepting new reset requests, then stop status/diagnostic timers.
- CLEANUP: destroy service/status resources and return to UNCONFIGURED.
- ERROR/FAULTED: keep output gate closed; lifecycle cleanup must not erase fault evidence or silently restore TRACKING.

Lifecycle ACTIVE means the ROS component is operational, not that localization output is valid.

## 7. First implementation/test stages

1. Add `robodog_localization_interfaces` with the service and status message only; build it in both Humble and Jazzy CI.
2. Add ROS adapter service server with no backend; verify every request is rejected with BACKEND_UNAVAILABLE and the epoch/phase/output gate do not change.
3. Add request validation tests: empty/oversized ID, unknown mode, stale epoch, duplicate ID, conflicting duplicate ID, concurrent BUSY, and unavailable backend.
4. Add status publication tests and lifecycle teardown tests.
5. Inject a fake backend only in test targets; verify service admission, serialized reset, WAITING_FOR_INITIALIZATION, initialization gate, FAULTED behavior, readback mismatch, and stale-generation rejection.
6. Only after the ROS contract tests pass, design the concrete Point-LIO backend against the pinned source and the frozen fresh-state policy.

## 8. Explicit non-goals and safety boundary

This contract does not implement or prove:
- a real Point-LIO/ESEKF reset;
- a production MID-360 covariance prior;
- sensor synchronization or calibration;
- Odometry, TF, Nav2 input, or motion command output;
- ARM64 deployment, Lite3 SDK integration, Gazebo simulation, or physical robot safety.

Until all corresponding gates are independently met, estimator output and robot motion remain disabled.
