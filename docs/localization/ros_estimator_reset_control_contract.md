# ROS 2 Estimator Reset Control Contract

- Status: **Interface contract implemented; backend admission/transaction path remains intentionally unavailable**
- Date: 2026-11-29
- Scope: project-owned ROS 2 control plane around `robodog_localization_core::ResetCoordinator`
- Implemented:
  - `src/robodog_localization_interfaces/srv/ResetEstimator.srv`
  - `src/robodog_localization_interfaces/msg/LocalizationStatus.msg`
  - `src/robodog_localization_ros/src/localization_adapter_node.cpp`
- Related:
  - `docs/localization/estimator_epoch_fresh_state_policy.md`
  - `docs/implementation/point_lio_jazzy_poc_baseline.md` §11–§13
  - `src/robodog_localization_core/include/robodog_localization_core/reset_coordinator.hpp`

## 1. Purpose

Define a narrow ROS 2 control contract for requesting a new estimator epoch and observing its state. This is not a Point-LIO reset implementation and does not authorize estimator output.

The current adapter preserves fail-closed behavior. It has no estimator backend and rejects all otherwise well-formed reset requests without changing epoch, phase, or output-gate state.

## 2. Control-plane separation

The ROS API does not let an arbitrary ROS client supply trusted estimator state, covariance, calibration approval, or initialization approval.

In particular, the service request does **not** contain:
- 24-DOF or 30-DOF state arrays;
- covariance matrices or caller-selected covariance provenance;
- booleans such as `static_calibration_valid` or `initialization_policy_valid`;
- a caller-controlled `test_only=false` escape hatch;
- arbitrary Point-LIO internal state or queue contents.

Those values belong to a backend-owned candidate factory and validated configuration path. The existing C++ `ResetCandidate` remains an internal coordinator/backend boundary, not a remotely writable ROS message.

## 3. Implemented ROS interface

Package: `robodog_localization_interfaces` (ament/rosidl).

### 3.1 `ResetEstimator.srv`

Request:
| Field | Type | Meaning |
|---|---|---|
| `request_id` | string | Caller-generated idempotency/correlation token; 1–128 UTF-8 bytes |
| `expected_epoch` | uint64 | Compare-and-swap guard; must equal the currently observed epoch |
| `target_mode` | uint8 | `1=INPUT_24`, `2=OUTPUT_30`; other values rejected |
| `calibration_profile_id` | string | Identifier resolved against locally installed, hash-verified approved calibration |
| `initialization_policy_id` | string | Identifier resolved against locally installed, versioned initialization policy |

No request field can assert that a profile or policy is valid. The server must not accept a filesystem path or URL as a profile identifier.

Response:
| Field | Type | Meaning |
|---|---|---|
| `accepted` | bool | Request admitted to the serialized reset executor; not a claim that initialization or tracking completed |
| `request_id` | string | Echo of accepted/rejected request correlation token |
| `current_epoch` | uint64 | Epoch known when the response is formed |
| `phase` | uint8 | Current reset phase |
| `output_enabled` | bool | Must remain false until the initialization quality gate completes |
| `reason` | string | Stable machine-readable reason code |

Current service endpoint: `/robodog_localization_adapter/reset_estimator`. It is created during configure. It remains present in INACTIVE/ACTIVE while configured, but every valid request is rejected because no backend is connected. It is removed during cleanup.

### 3.2 `LocalizationStatus.msg`

Published on `/localization/status` using transient-local QoS, and contains:
- timestamp;
- current epoch/generation;
- estimator mode;
- reset phase;
- output gate state;
- backend connected / reset backend available;
- active request id;
- last stable error/rejection code.

The status message has no raw state or covariance fields. Detailed numerical state export is a separate, explicitly reviewed interface.

### 3.3 Stable enumerations

Defined as constants in `LocalizationStatus.msg`:
- mode: `MODE_UNSPECIFIED=0`, `MODE_INPUT_24=1`, `MODE_OUTPUT_30=2`;
- phase: `PHASE_UNINITIALIZED=0`, `PHASE_TRACKING=1`, `PHASE_RESETTING=2`, `PHASE_WAITING_FOR_INITIALIZATION=3`, `PHASE_FAULTED=4`.

Unknown mode values are rejected. The no-backend adapter reports mode UNSPECIFIED and phase UNINITIALIZED.

## 4. Current admission behavior and idempotency

The current shell validates, in order:
1. request id is non-empty and at most 128 bytes;
2. target mode is INPUT_24 or OUTPUT_30;
3. expected epoch exactly matches the current epoch;
4. backend availability.

Since no backend exists, a valid request receives `accepted=false` and `reason=BACKEND_UNAVAILABLE`. No profile is loaded, no candidate is created, and no state, covariance, context, epoch, phase, or output gate is changed.

Stable reasons implemented by this shell:
- `INVALID_REQUEST_ID`
- `UNSUPPORTED_MODE`
- `STALE_EPOCH`
- `BACKEND_UNAVAILABLE`
- `IDEMPOTENCY_CONFLICT`

The process caches responses for up to 256 most recently inserted distinct request IDs. A repeat with identical payload returns the cached response; reuse of an ID with different payload returns `IDEMPOTENCY_CONFLICT`. Invalid empty/oversized IDs are not cached. This cache is process-local and is not a durable exactly-once guarantee across process restart.

The following reasons remain reserved for a backend-enabled implementation and are not yet exercised:
- `BUSY`
- `FAULTED`
- `PROFILE_NOT_APPROVED`
- `POLICY_NOT_APPROVED`
- `DEVICE_IDENTITY_MISMATCH`
- `CANDIDATE_REJECTED`
- `RESET_COMMIT_FAILED`
- `INITIALIZATION_GATE_FAILED`

The current standalone node uses a `SingleThreadedExecutor` on the same thread that constructs the adapter. If a backend is injected, the adapter wraps it in `OwnerThreadResetBackend`, which captures the construction thread and rejects all five backend operations when called from another thread. The guard does not marshal or queue work. This is an affinity check at the adapter boundary, not proof that the thread is Point-LIO's estimator owner thread. Production same-process integration must construct the adapter/backend on the estimator owner thread and dispatch its ROS callbacks synchronously from that thread (for example, by calling `spin_some()` in the estimator loop). Since the shell admits no production reset transaction, this still does not implement BUSY/queue/barrier semantics for an asynchronous backend.

## 5. Required future state transition and fail-closed rules

- Before touching backend state, close estimator output and invalidate the prior generation.
- During reset, input callbacks and queued work must be fenced by generation; old-generation samples/callbacks are rejected.
- Reset must include filter state, covariance, IMU processor, time mapping/cursors, initialization windows, scan queues, map context, and all mode-specific active/inactive filter validity.
- The backend must perform state → covariance → context reset under one serialized barrier and then read back state, covariance, epoch, and context-cleared sentinels.
- Any partial commit, readback mismatch, timeout, or context-clear failure transitions to FAULTED and leaves output disabled. No automatic rollback or retry is allowed.
- A committed reset transitions to WAITING_FOR_INITIALIZATION. Only fresh new-epoch measurements passing the full initialization/health gate may transition to TRACKING and enable output.
- A successful reset service response must never itself enable output.
- If backend is absent, reject with `BACKEND_UNAVAILABLE`; publish no state estimate.

## 6. Lifecycle interaction

- UNCONFIGURED: no reset service server is available.
- INACTIVE: current service remains available but rejects requests with `BACKEND_UNAVAILABLE` after validating request id/mode/epoch.
- ACTIVE: diagnostics/status are published; current reset admission remains fail-closed because backend readiness is false.
- DEACTIVATE: estimator output is false, service remains but diagnostics/status publishers are deactivated.
- CLEANUP: destroy service/status resources and return to UNCONFIGURED.
- ERROR/FAULTED: future backend implementation must keep the output gate closed; lifecycle cleanup must not erase fault evidence or silently restore TRACKING.

Lifecycle ACTIVE means the ROS component is operational, not that localization output is valid.

## 7. Test coverage and next stages

The launch integration test is designed to cover:
- lifecycle configure/activate/deactivate/cleanup;
- diagnostics and transient-local status publication;
- initial epoch/mode/phase and disabled output gate;
- empty and oversized request IDs;
- unknown mode and stale epoch rejection;
- unavailable backend rejection;
- duplicate request idempotency and conflicting duplicate rejection;
- publisher graph limited to diagnostics and LocalizationStatus (no Odometry/TF/motion publisher).

Next:
1. Validate the adapter's owner-thread wrapper with the fake-backend ROS launch tests and retain the core foreign-thread rejection test.
2. Run Humble/Jazzy CI and VM builds/tests for the interface and adapter packages.
3. Implement a backend-owned profile/policy resolver and candidate factory only after its trust/provenance model is defined.
4. Introduce an estimator-owner-thread reset barrier and generation fencing.
5. Add test-only fake backend tests for commit order, partial failure, readback, context sentinels, initialization gate, and FAULTED behavior.
6. Only then design a concrete Point-LIO backend against the pinned source and frozen fresh-state policy.

## 8. Explicit non-goals and safety boundary

This implementation does not implement or prove:
- a real Point-LIO/ESEKF reset;
- a production MID-360 covariance prior;
- sensor synchronization or calibration;
- Odometry, TF, Nav2 input, or motion command output;
- ARM64 deployment, Lite3 SDK integration, Gazebo simulation, or physical robot safety.

Until all corresponding gates are independently met, estimator output and robot motion remain disabled.
