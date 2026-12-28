# Livox MID-360 session probe core

This directory starts a ROS-independent C++17 parser core for Livox SDK2
v1.3.1 internal-info responses. It is deliberately not a ROS package and is
not part of the primary colcon build.

## Implemented

- Byte-wise little-endian decoding of the packed response header and TLVs.
- Exact response-length enforcement, non-zero device ret_code rejection,
  truncated header/value rejection, duplicate-key rejection, and trailing
  byte rejection.
- Required MID-360 fields and pinned v1.3.1 lengths:
  - SN (0x8000): 16 bytes
  - powerup_cnt (0x8008): 4 bytes
  - local_time_now (0x8009): 8 bytes
  - last_sync_time (0x800A): 8 bytes
  - time_offset (0x800B): 8 bytes
  - time_sync_type (0x800C): 1 byte
- Unknown TLVs are retained as raw key/value records for forward-compatible
  diagnostics; duplicate keys are rejected even when unknown.
- No Livox SDK, ROS 2, Eigen, or third-party test framework dependency.
- A thread-safe per-handle metadata registry with request-generation
  correlation, exact discovered-serial matching, MID-360 device-type gating,
  stale async completion rejection, and fail-closed query/parse failure state.
- A callback-boundary copy helper that rejects null/empty/oversized responses
  and deep-copies the exact SDK-reported response length into owned storage.
- A validated metadata state is explicitly **not** a trusted sample session:
  `sample_admission_allowed` remains false because this query is not atomic
  with point-cloud/IMU ingress and does not fence stale in-flight datagrams or
  queued samples. The registry is diagnostic metadata only; no reset/re-arm
  authority is exposed.

## Important SDK callback boundary limitation

The public SDK2 v1.3.1 query callback provides a response pointer but no
explicit response byte length. The source path retains the payload length in CommPacket::data_len, but the
normal configured MID-360 ACK path is DeviceManager::OnData ->
GeneralCommandHandler::Handler(dev_type, ...) -> Mid360CommandHandler::Handle
-> OnCommandAck -> command callback. HAP, MID360s, Avia2 and MID360L have
parallel ACK dispatchers; the view/unconfigured path also has a direct ACK
callback in GeneralCommandHandler. A safe size-aware bridge must cover all
these dispatch and failure/timeout paths while preserving the existing public
callback ABI.

**A second safety issue was found in the pinned SDK source:**
SdkProtocol::CheckPreamble checks the minimum preamble length and CRCs, but does
not check that the packet's declared length is <= the actual received
buf_size before computing payload CRC32. ParsePacket also lacks an
independent upper-bound check. The SDK patch must reject an oversized
declared packet before any payload read/CRC operation, and repeat the bound
check in ParsePacket. DeviceManager::OnData passes the actual positive RecvFrom
datagram size, which is the available bound. Only after that check is
CommPacket::data_len safe to forward to a size-aware callback. Do not infer
the length from param_num or sizeof(LivoxLidarDiagInternalInfoResponse).
The parser continues to require the actual payload byte length. Callback
memory must be copied while the callback is active; this core does not retain
SDK pointers.

The parser does not establish that a query response is atomically associated
with any LiDAR or IMU sample. It does not create a session token, restart a
driver, reset Point-LIO, or open any output gate.

## Build and test

```bash
cmake -S navigation/livox_session_probe -B /tmp/livox_session_probe_build \
  -DROBODOG_BUILD_TESTS=ON -DROBODOG_ENABLE_SANITIZERS=ON
cmake --build /tmp/livox_session_probe_build --parallel 2
ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=print_stacktrace=1 \
  ctest --test-dir /tmp/livox_session_probe_build --output-on-failure
```

The standalone test suite includes parser tests and metadata-registry tests
for borrowed-buffer deep-copy behavior, null/empty/oversized response rejection,
pending/validated/faulted transitions, serial mismatch, wrong device type,
stale async completions, query failure, and the invariant that metadata
validation never enables sample admission.

Tests use synthetic byte fixtures only. They do not validate a physical MID-360,
firmware behavior, SDK callback lifetime, packet-to-query association, or
LiDAR/IMU common-session provenance.


## Optional Livox SDK2 v1.3.1 source patch

The proposed SDK patch is kept outside the primary ROS 2 workspace:

`patches/0001-sdk2-v1.3.1-size-aware-callback-and-packet-bounds.patch`

It targets exactly Livox-SDK2 commit
`f5d9375f84efe2b15bc0a052d3e18482ed13adf4` and contains:

- A packet declared-length upper-bound check in `SdkProtocol::CheckPreamble`
  before payload CRC32, plus a defensive repeat in `ParsePacket`.
- A new `QueryLivoxLidarInternalInfoWithSize` API and callback typedef.
  Existing public callback signatures remain unchanged.
- A derived internal size-aware callback adapter and dispatch on the
  configured MID-360/HAP/MID360s ACK paths and the direct GeneralCommandHandler
  ACK path. Legacy callbacks retain their existing three-argument dispatch;
  a size-aware callback reached through a legacy failure path receives length
  zero rather than a guessed value.
- An opt-in SDK regression target that checks valid packets, truncated
  datagrams, oversized/undersized declared lengths, size-aware success and
  zero-length failure/timeout callbacks, and legacy callback compatibility.
  It is disabled by default.

Apply only to a clean checkout at the exact pin. First run
`git apply --check`; do not apply it over an unknown or modified SDK tree.
After applying, configure with
`-DLIVOX_SDK_BUILD_TESTS=ON`, build, and run
`ctest --test-dir build/sdk_core --output-on-failure` (adjust the build
directory to the chosen SDK build path).

**Status:** the corrected SDK patch was applied to a fresh isolated checkout at the exact pin (Verify18). Full Release SDK build succeeded; protocol and command-handler ACK synthetic CTests passed (2/2). A separate Debug ASan/UBSan build also passed both tests (2/2, no sanitizer reports). Shared and static libraries both exported `QueryLivoxLidarInternalInfoWithSize` and the internal `CommandImpl` implementation symbol. These are synthetic x86 VM tests, not physical MID-360 or real UDP evidence. None of these results validates a physical MID-360, real UDP transport, callback concurrency/reentrancy, or LiDAR/IMU session association. The patch does not modify Point-LIO, the Livox ROS driver, or any output-gate/re-arm behavior.


## Current metadata registry verification

The ROS-independent parser + per-device metadata registry were built in a clean
standalone `/tmp` build directory on the user's VM after the CMake source-list
correction. Normal CMake configure/build succeeded and both CTest targets passed
(2/2). A separate ASan/UBSan configure/build also succeeded and both tests
passed (2/2) with leak detection and halt-on-error enabled. Both build
directories report exactly two registered tests. This remains synthetic
host-side evidence only; it does not validate a physical device, the ROS driver
adapter, stream epoch fencing, or sample admission. `sample_admission_allowed`
remains false.

## Per-sample metadata association core

`sample_association.hpp/.cpp` adds a ROS/SDK-independent projection for the driver storage boundary. The driver can call `SampleAssociationTracker::capture(handle, out)` separately from its point-cloud and IMU ingress callbacks, before either enters its independent queue. Each captured record contains the SDK handle, the query request generation, the immutable metadata values/state observed by that capture, and a monotonically increasing process-local ingress sequence per handle.

The sequence is a local diagnostic ordering aid only. It is not a hardware reboot epoch, cannot reject delayed UDP packets or DDS samples from an earlier device lifetime, and is not a session ID. Query generation only correlates an asynchronous metadata request. Both values must remain distinct in any ROS message contract. Metadata validation and fault states are propagated to both sample types, while `sample_admission_allowed` remains false unconditionally.

The new standalone test target covers common metadata association for point and IMU samples, unknown-handle rejection, fault propagation, and concurrent sequence uniqueness. It does not yet modify or build the upstream ROS driver; the driver adapter/queue/message patch remains a separate integration step.

## Pinned driver ingress and shutdown audit

Read-only audit of Livox ROS2 driver commit
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49` found two integration blockers:

- The point-cloud ring queue drops `PointPacket::handle` and `lidar_type` in
  `QueuePushAny()` and does not restore them in `QueuePrePop()`. The ROS2
  CustomMsg path later reads the live handle from the current device index,
  not from the queued sample. The patch must preserve per-sample identity
  through the queue.
- The point-cloud queue uses `volatile` indices rather than C++ atomics or a
  mutex. The producer and poll thread therefore have no C++ synchronization
  guarantee. The IMU queue is mutex-protected and copies its sample fields.
- The poll threads can block indefinitely in `Semaphore::Wait()`. The current
  `RequestExit()` only sets a flag; it does not wake either semaphore, while
  `DriverNode::~DriverNode()` joins both poll threads. A no-data shutdown can
  therefore hang if a poll thread is already waiting. A shutdown-aware wake
  mechanism and a deterministic regression test are required before claiming
  an ingress quiesce barrier.
- Per-sample metadata must be captured at the point/IMU storage callback and
  copied through the corresponding queue. Keep existing ROS topics compatible
  and publish a companion association message for both point cloud and IMU;
  this also covers PointCloud2 without changing its standard message type.

The detailed audit and pending implementation checklist are in
`DRIVER_INGRESS_AUDIT.md`. These are static source findings, not runtime or
shutdown stress-test results. No upstream driver source has been modified or
built. The SDK2 patch and this parser/association core still do not establish
a trusted ingress epoch; sample admission remains false and Point-LIO output
gates remain closed.


## Driver queue and shutdown primitives (draft integration)

Two ROS-independent primitives are added for the next driver patch:

- `MutexRingQueue<T>`: bounded mutex-protected queue tested with eight concurrent
  producers and one consumer. A mutex is selected instead of SPSC atomics because
  the pinned SDK callback threading model has not yet been proven to guarantee
  exactly one point-cloud producer per device handle.
- `ShutdownSemaphore`: binary wakeup with terminal close semantics. A close
  wakes all blocked waiters and causes `wait()` to return false. Tests wait
  until all worker threads have entered the blocking wait before closing, so
  the no-data wakeup regression is deterministic rather than sleep-based.

The standalone suite now registers five CTest targets: internal-info parser,
metadata registry, sample association, mutex ring queue, and shutdown
semaphore. The two new concurrency tests have been added but have **not yet
been run on the user's VM**.

A detailed implementation plan is at
`DRIVER_QUEUE_SHUTDOWN_PLAN.md`. It targets only the pinned driver commit and proposes: initialize queue storage/index fields,
protect all point-cloud queue operations with one mutex, preserve the queued
SDK handle and lidar type in `StoragePacket`, use that queued identity for
ROS2 CustomMsg `lidar_id`, make the poll semaphores closeable, and wake both
poll threads from `Lds::RequestExit()`. No apply-ready patch has been published: the integration plan is a review
artifact only, has not been applied to a fresh driver clone, and the driver
has not been built. Do not modify either existing driver checkout.

This queue/shutdown patch still does not establish SDK callback quiescence:
callbacks already in flight may race with the beginning of shutdown, and the
SDK's `LivoxLidarSdkUninit()` callback-drain contract remains unverified.
It also does not yet add metadata to either queue or publish the companion
association messages. No ingress epoch or sample-admission authority is
created; `sample_admission_allowed` remains false.


## SDK2 callback-drain shutdown patch candidate (patch 0002)

`patches/0002-sdk2-v1.3.1-callback-drain.patch` targets the same exact SDK2 pin as patch 0001 and is intended to be applied **after** patch 0001 to a fresh clone. It adds:

- Idempotent `ThreadBase::Join()` and `IOThread::StopAndJoin()`; poll resources are destroyed only after the worker has joined.
- `DeviceManager::Destory()` stops/joins the discovery worker and all three IO workers before clearing DeviceManager state or allowing SDK callback handlers to be destroyed. Joined IOThread owners are reset so the singleton's later destructor does not enqueue removals into an already-uninitialized loop.
- `LoggerManager::PrepareForShutdown()` sends best-effort stop-logger requests while command sockets and IO loops are still available, but leaves logger state alive until DeviceManager has drained callbacks. Device metadata map access used by this phase is mutex-protected.
- `LivoxLidarSdkUninit()` now performs logger prepare -> DeviceManager IO drain -> Logger destroy -> DataHandler destroy -> GeneralCommandHandler destroy.
- A deterministic POSIX socketpair regression test blocks inside an actual IO-loop `OnData()` callback and checks that `StopAndJoin()` does not return until that callback is released; it also checks repeated StopAndJoin.

Apply order on a **fresh** checkout at the exact SDK pin:

1. Apply `patches/0001-sdk2-v1.3.1-size-aware-callback-and-packet-bounds.patch`.
2. Apply `patches/0002-sdk2-v1.3.1-callback-drain.patch`.
3. Configure with `-DLIVOX_SDK_BUILD_TESTS=ON`, build, and run all CTests.

This is an implementation candidate, **not yet applied or built on the user's VM**. The regression test proves the IOThread join barrier for a synthetic in-flight callback; it does not by itself prove every SDK callback path, hardware UDP shutdown, Windows behavior, or ThreadSanitizer cleanliness. The SDK API still requires callers to stop invoking public SDK functions and call `LivoxLidarSdkUninit()` before process teardown. No sample-admission or Point-LIO reset authority is introduced.


### Shutdown API contract and initialization rollback gap (2026-12-27)

The callback-drain patch requires the embedding application to obey this
lifecycle contract:

- Stop initiating all SDK API calls from application threads before calling
  `LivoxLidarSdkUninit()`; the patch does not serialize arbitrary public API
  calls against Uninit.
- Call Uninit from one external control thread only. Do not call it from an
  SDK callback, because the callback may be running on an IO worker that
  Uninit must join. Do not call Uninit concurrently from multiple threads.
- Do not destroy callback-owned application state until Uninit returns.
- Sequential repeated `IOThread::StopAndJoin()` is covered by a synthetic
  regression test; concurrent StopAndJoin calls are not supported or tested.

A further pinned-source audit found an initialization rollback defect that
must be fixed before adding failure-injection claims: `WakeUpInit()` currently
ignores both `WakeUpPipe::PipeCreate()` and `PollSetAdd()` results. On Linux,
`MultipleIOEpoll::PollCreate()` can therefore return true even when the wakeup
pipe or its epoll registration failed. In that state, `PostTask()` cannot rely
on the wakeup mechanism to interrupt the poll loop. The failure path must
propagate to PollCreate and release any partially created poll resources;
only then should IOThread initialization-failure injection tests be added.

This is a source-audit finding, not a reproduced runtime failure. Patch 0002
has not yet been revised to fix it, and no failure-injection result exists.


### Wakeup initialization propagation patch update (2026-12-27)

Patch 0002 has now been extended to make `WakeUpInit()` return a status,
check both pipe creation and poll-set registration, and propagate failure from
the epoll, poll, select, and kqueue `PollCreate()` implementations. The epoll
and kqueue failure branches release their partially created poll resources;
the poll/select branches reset their local poll storage/state. The wakeup
uninit path now checks for a missing pipe and relies on the `WakeUpPipe`
destructor for descriptor cleanup rather than explicitly destroying and then
destroying the same pipe again.

This is a **patch-source change only**. It has not yet passed unified-diff
parse/apply against the exact SDK pin, compilation, backend tests, or failure
injection. The pipe-create and poll-set-add failure branches still require
explicit deterministic injection tests. Do not treat the existing Release or
ASan/UBSan callback-drain results as evidence for these new hunks.


The first VM application check of the wakeup hunks found that the generated
unified-diff blocks lacked sufficient context and did not match the pinned
source. Patch 0002 was not applied in that attempt. The wakeup hunks have since
been regenerated from the exact pinned source with surrounding context; this
revision still requires a fresh `git apply --check` before use.


### verify9 VM result and CTest option reminder (2026-12-27)

The user's verify9 log (`log/log188.txt`) records the fixed SDK2 pin, Patch 0001/0002 source modifications, a clean `git diff --check`, and a successful Release configure plus full SDK/shared+static library and sample build. The build emitted upstream spdlog/RapidJSON compatibility warnings but completed successfully.

The same configure omitted `-DLIVOX_SDK_BUILD_TESTS=ON`. Because this option defaults to OFF, no regression test targets were generated: root `ctest -N` reported zero tests and CTest printed `No tests were found!!!`. This is **not** a test pass. Reconfigure the existing verify9 build directory with the option explicitly ON, build, confirm all three tests are discovered, and only then run the repeated CTest suite. Do not re-apply patches already present in the verify9 working tree.



### verify9 Release CTest result and patch overlap note (2026-12-27)

After explicitly configuring the existing Release build with
`-DLIVOX_SDK_BUILD_TESTS=ON`, the SDK, shared/static libraries, samples, and
all three regression test executables built successfully. Root `ctest -N`
discovered the protocol-bounds, command-handler ACK-dispatch, and IO-thread
shutdown tests. Repeating the complete CTest suite 20 times resulted in
3/3 tests passing on every iteration (60 successful test executions total).

The user's Patch 0002 reverse-check passed and `git diff --check` passed.
Patch 0001's independent reverse-check did not: it stops at
`sdk_core/CMakeLists.txt` because Patch 0002 adds the IO-thread shutdown test
inside the test block introduced by Patch 0001. This is an overlapping-hunk
dependency, not evidence that Patch 0001's changes are absent. Do not claim
both patches independently reverse-check while Patch 0002 remains applied.
For strict layer-by-layer verification, use a disposable copy: reverse Patch
0002 first, then check Patch 0001, without disturbing the evidence worktree.

These are x86-64 Linux Release build and synthetic-test results only. The
wakeup initialization failure paths still need deterministic fault injection;
TSan remains blocked by the current VM's unexpected-memory-mapping runtime
failure. No Windows, real MID-360, or ARM64/Orin validation is implied.
Point-LIO sample admission remains disabled and OutputGate remains Closed.



### verify9 disposable-copy patch-layer reverse check (2026-12-27)

The user verified patch layering in a separate copy of the SDK source:
Patch 0002 reverse-check and reverse-apply both succeeded; after that,
Patch 0001 reverse-check also succeeded. The remaining diff passed
`git diff --check`. The primary verify9 evidence tree was not rolled back.

The reverse-apply emitted one trailing-whitespace warning for a removed
line in Patch 0002: the original pinned upstream `ThreadBase::Join()`
logging statement already has trailing whitespace. It is a deleted upstream
line in the forward patch, restored only during reverse application; it is
not whitespace introduced into the patched source. The final disposable-copy
diff check was clean, so the exact upstream context line was preserved.

Patch layering is therefore confirmed by reverse-order checks. This does not
add evidence for deterministic wakeup-init fault injection, TSan, other
platforms, or physical MID-360 operation.


### Wakeup initialization deterministic failure-injection seam (2026-12-27)

Patch 0002 now adds a narrow internal test seam: `MultipleIOBase::CreateWakeUpPipe()`
is virtual and returns the production `WakeUpPipe` by default; `WakeUpPipe::PipeCreate()`
is virtual so a test double can deterministically fail pipe creation. The POSIX
regression test injects both failure points in `WakeUpInit()`:

- PipeCreate returns false: initialization must fail and the allocated pipe
  object must be released exactly once.
- PollSetAdd returns false: initialization must fail, the created pipe must
  be released exactly once, and a subsequent cleanup call must remain safe.

The test compiles the actual pinned `multiple_io_base.cpp` and Unix
`wake_up_pipe.cpp` directly, avoiding a second copy of SDK library symbols.
It is registered only on UNIX under `LIVOX_SDK_BUILD_TESTS`.

This is a **patch-source change only**. It has not yet passed
`git apply --check`, build, CTest, or ASan/UBSan on the user's VM. The test
covers the shared WakeUpInit failure branches and cleanup idempotence; it does
**not** yet exercise the real epoll/poll/select/kqueue PollCreate rollback
implementations, IOThread::Init failure propagation, or OS-level pipe/epoll
resource accounting. Those remain separate follow-up tests. TSan remains
blocked in the current VM by its previously observed runtime mapping error.


Patch assembly follow-up: the new base-class test seam and the earlier
WakeUpInit changes were consolidated into one pinned-source diff for
`multiple_io_base.cpp`; the base header and CMake hunk counts were also
corrected. A local structural audit of every unified-diff hunk now finds
matching old/new line counts. This is only a textual consistency check, not a
substitute for `git apply --check` against a fresh checkout.


## SDK device-discovery identity callback extension (patch 0003)

The pinned SDK's configured-device detection path receives a bounded
`DetectionData::sn[16]` field and stores it in its internal `DeviceInfo`,
but the public API does not expose that identity on first discovery. The
driver's existing `LivoxLidarInfoChangeCallback` is a later configuration
change callback and is not a reliable first-discovery source.

`patches/0003-sdk2-v1.3.1-device-discovery-callback.patch` adds a separate
`SetLivoxLidarDeviceDiscoveredCallback()` API. It reports the SDK handle,
device type, bounded SN bytes, and IP when the SDK accepts the first
detection record for a new handle and creates its `DeviceInfo`. This is not a
configuration-match, reboot, or identity-change notification. Register it
before `LivoxLidarSdkInit()`, because SDK initialization
starts the detection and command I/O workers. The callback runs on the
detection I/O worker (the detection socket is registered with
`detection_io_thread_`, not `cmd_io_thread_`). The `LivoxLidarInfo*` is
borrowed only for the callback duration; consumers must copy the SN bytes
immediately and must not start a blocking operation or wait for another SDK
callback from this callback. The SDK invokes it when a handle is first added
to `devices_`; repeated detection for an existing handle returns before the
discovery callback, including the later SN-conflict logging path.

Apply order on a fresh checkout at the exact SDK2 pin:

1. Apply patch 0001 (size-aware internal-info callback and packet bounds).
2. Apply patch 0002 (SDK callback drain and Uninit lifecycle).
3. Apply patch 0003 (device discovery identity callback).

The final patch stack (0001 -> 0002 -> 0003) has passed
`git apply --check`, application, and `git diff --check` for each patch in a
fresh checkout at the exact SDK2 pin. The combined top-level Release configure
and build also passed with `LIVOX_SDK_BUILD_TESTS=ON`, including the static
and shared SDK libraries, samples, and all six test executables. CTest
discovered all six tests; the single run passed 6/6, and
`--repeat until-fail:20` passed all six tests on every iteration (120
successful executions total). The build emitted upstream spdlog/RapidJSON
compatibility and CMake deprecation warnings, but no build failures. These
are Ubuntu 24.04 x86-64 VM results; ASan/UBSan is the next verification gate,
and no discovery callback runtime test has yet been run. The patches do not
start metadata queries, modify the ROS2 driver overlay, or authorize sample
admission. The next integration step is to register this callback in the
pinned ROS2 driver before SDK init, copy the discovered SN into the
thread-safe metadata adapter, and only then start a size-aware internal-info
query from a non-SDK-callback context.
