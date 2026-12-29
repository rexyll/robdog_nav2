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

The user's verify9 log (`log/log188.txt`) records the fixed SDK2 pin, Patch 0001/0002 source modifications, a clean `git diff --check`, and a successful Release configure plus full SDK/shared+static library and sample build. The build emitted upstream spdlog/RapidJSON compatibility and CMake
deprecation warnings, but no build failures. These are Ubuntu 24.04 x86-64
VM results. The independent Debug ASan+UBSan configure/build also passed with
leak detection and halt-on-error enabled; all six tests were discovered and
passed once, then each passed 20 consecutive runs (120 executions total),
with no sanitizer report in the supplied output. TSan has not passed and
remains blocked by the previously observed VM GCC runtime mapping failure.
No discovery callback runtime test has yet been run. The patches do not start
metadata queries, modify the ROS2 driver overlay, or authorize sample
admission.

The next integration step is to register this callback in the pinned ROS2
driver before SDK init and copy the discovered 16-byte SN immediately. The
callback must only enqueue the bounded identity record; a separate worker
must not issue the size-aware internal-info query until
`LivoxLidarSdkInit()` has returned successfully. Stop and drain this worker
before `LivoxLidarSdkUninit()`, while respecting the SDK's external-control
thread-only serialized Uninit contract. The query completion updates
diagnostic metadata only; it does not establish a sample session epoch or
authorize Point-LIO admission.


### Final SDK patch-stack sanitizer verification and driver-overlay revalidation

The final SDK2 patch stack has passed a fresh pinned checkout application
(0001 -> 0002 -> 0003), full Release configure/build, and all six Release
CTest cases both once and for 20 consecutive iterations (120 executions).
A separate Debug build with AddressSanitizer and UndefinedBehaviorSanitizer
also passed configure/build, discovered all six tests, passed 6/6 once, and
passed 20 consecutive iterations for each test (120 executions) with
`ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` and
`UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1`. No sanitizer report
appeared in the user's supplied output. These results are limited to the
Ubuntu 24.04 x86-64 VM and the six synthetic SDK tests. TSan has not passed;
the previous VM GCC runtime mapping failure remains unresolved.

A pinned-source audit also found that this driver's upstream
`Lds::PushLidarData()` is direct; the pinned source has no
`PushLidarDataLocked()`. The association overlay script was corrected to
anchor its registry members on the real `request_exit_` member, capture
associations at the two real point ingress call sites, and pass the captured
association through the real `PushLidarData()` / `QueuePushAny()` path.
This script correction has **not yet** been applied to a fresh pinned driver
clone or built. Re-run it only in a new isolated clone at driver pin
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`; preserve prior verify workspaces.

Before adding SDK device-discovery registration and the metadata query worker,
revalidate this corrected base overlay. The discovery callback must only copy
the bounded 16-byte SN and enqueue an event. Start the query worker only after
`LivoxLidarSdkInit()` returns success; stop and join the worker before
`LivoxLidarSdkUninit()`, then rely on the SDK callback-drain barrier before
releasing query callback contexts. Metadata remains diagnostic only and never
opens Point-LIO sample admission.


### 2026-12-28 pinned driver overlay attempt and queue-path correction

A fresh driver clone at pin
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49` exposed another mismatch in the
overlay script. The pinned `ldq.cpp` copies ring-slot fields in
`QueuePrePop()` and populates ring slots in `QueuePushAny()`; it does not
contain the previously assumed assignment from a `source` object. The
script now copies handle, lidar type, and sample association at those real
queue boundaries. It also validates a clean checkout and all critical source
anchors before writing any overlay changes. Consequently, copy
`package_ROS2.xml` to `package.xml` only after the overlay succeeds.

The failed attempt partially modified its isolated clone and stopped before
the CMake include-directory edit. Its subsequent colcon error about the
missing `robodog_livox_session/sample_association.hpp` therefore does not
represent a complete overlay build. Preserve that failed checkout and use a
new clean clone for the next verification.

The queue harness was also corrected after checking the pinned SDK's shared
`data_io_thread_` and the driver's point ring queue, which has no internal
mutex. The point ring is now tested serially; concurrent sequence assignment
is tested on the mutex-protected `SampleAssociationTracker`, and the IMU
queue retains its multi-producer test because it has an internal mutex. The
previous multi-producer test against the unsynchronized point ring must not
be cited as concurrency-safety evidence.

The corrected preflight, overlay, and harness have not yet been executed on
the VM. Next gate: a new clean clone at the exact driver pin, successful
overlay, `git diff --check`, Jazzy build, and the corrected queue-association
CTest under ASan/UBSan. The prior partial checkout is retained as a failed
audit record and is not to be reused or cleaned.


### Pinned driver Lds signature and newline-preserving overlay correction

The next clean verification clone reached the new source preflight and stopped
before any overlay writes. The exact pinned driver definition is a single-line
Lds::PushLidarData(PointPacket*, uint8_t, uint64_t) signature; both the
preflight and edit anchor had incorrectly expected the parameter list to be
split across two lines. The overlay now uses the exact pinned signature for
both checks.

Review of the pinned source blobs also showed CRLF line endings in
src/comm/ldq.cpp and src/lds.cpp. The overlay now normalizes line endings
only in memory and writes each edited file back using its original LF or CRLF
convention. The IMU queue duplicate-copy normalization uses the same
newline-preserving helpers. The previously unchecked src/lds.h include
insertion anchor is now included in preflight.

A direct pinned-source comparison checked all 22 critical anchors across the
eight affected upstream files; each had its expected match count. This is
source-anchor review only: the updated overlay has not yet been run or built
on the VM. The failed preflight left the new verify clone unmodified
(git diff --check returned 0); confirm git status --short is still empty
before retrying the overlay in that same clone. After overlay success, inspect
the diff to ensure the CRLF files show only intended code edits rather than a
whole-file newline conversion, then continue with the Jazzy driver build and
the corrected queue-association tests.


### CRLF-aware overlay whitespace check

The first execution of the newline-preserving overlay reached its final
git diff --check, after writing the association changes, but Git flagged
new CRLF lines as trailing whitespace (^M). This is Git's default
core.whitespace treatment of carriage returns at end of line, not evidence
of added spaces within those lines. The modified verification clone is
therefore a failed/incomplete overlay record and must be preserved; do not
rerun the clean-tree-only script or build from that checkout.

The overlay now runs git diff --check with the normal whitespace checks
(blank-at-eol, blank-at-eof, and space-before-tab) plus cr-at-eol. A local Git
fixture confirmed that this accepts clean CRLF additions while still
rejecting actual trailing spaces. Revalidate from a new clean clone at the
exact pinned driver commit. Only a successful script return and a clean
CRLF-aware diff check permit the driver build.


### Pinned Livox ROS2 driver association overlay applied cleanly in verify4

A fresh verification checkout at driver pin
13eb05e4e6dd7a765b934d0c5fd6236676a57b49 passed the association overlay.
The script returned OVERLAY_RC=0, and an independent CRLF-aware
git diff --check returned DIFF_RC=0. The resulting diff changes eight files
with 68 insertions and 7 deletions. The CRLF source files were modified only
at the intended hunks: ldq.cpp has 8 additions / 1 deletion and lds.cpp
35 additions / 4 deletions, with no whole-file newline conversion.

The reviewed point path captures the sample association at both point ingress
call sites, passes it through Lds::PushLidarData() into QueuePushAny(), stores
handle / lidar type / association in the ring slot, and copies them back from
QueuePrePop() to StoragePacket. IMU ingress captures association and retains
the queue-copy path. This is source integration plus clean-diff evidence only;
the ROS 2 driver has not yet been built and the pinned queue CTest has not yet
run. Next gate: copy package_ROS2.xml to package.xml only after the overlay,
build livox_ros_driver2 with ROS 2 Jazzy, then configure the standalone probe
with ROBODOG_DRIVER_ROOT pointing at this exact overlaid checkout and run all
six CTests, including the pinned driver queue association test.


### First verify4 build pass and queue-test contract correction

The pinned driver overlay in verify4 built successfully with ROS 2 Jazzy
(DRIVER_BUILD_RC=0). The standalone association project configured and built
with ASan/UBSan (TEST_CONFIG_RC=0, TEST_BUILD_RC=0), discovered all six tests,
and passed five. The pinned driver queue association test failed: its
capacity assertion expected QueuePushAny() itself to reject a full ring, but
the upstream queue primitive had no such guard. The next test then declared
101 points while retaining a pointer to only one stack point, causing a
real ASan stack-buffer-overflow during memcpy. This is an invalid test input,
not a valid proof that ordinary queue round-trip corrupts data; nevertheless,
the absence of defensive checks at the queue entrypoint was worth hardening.

Pinned PubHandler source review confirmed that PointPacket.points_num is set
from an aggregated points_[handle] vector returned by GetLidarPointClouds()
for a publish interval. Therefore the legacy kMaxPointPerEthPacket value
(100) is not the upper bound for one queued PointPacket; valid aggregated
clouds may contain more than 100 points. Do not add that cap to QueuePushAny.

The overlay now adds fail-closed QueuePushAny guards for null queue/storage/
data, a full ring, empty point input, null point storage, a mismatched
association handle, and sample_admission_allowed=true. The queue remains
single-producer as dictated by the pinned SDK/driver topology; this guard
also protects callers that bypass Lds::PushLidarData's existing full check.
The queue harness test was rewritten to verify full-ring rejection, a valid
101-point aggregate round-trip, null inputs, handle mismatch, and the
never-open-admission invariant. The 101-point test allocates actual storage
for every point.

These new production-guard and harness edits have not yet been applied to a
fresh pinned clone, built, or tested on the VM. Preserve verify4 as the
previous successful base-overlay/driver-build plus failed sanitizer-test
record. Revalidate the revised overlay from a new clean clone, then rebuild
the driver and run the six ASan/UBSan CTests before claiming a test pass.


### Verify5 pinned driver build and queue-association ASan/UBSan pass

A fresh driver clone at pin
13eb05e4e6dd7a765b934d0c5fd6236676a57b49 passed the revised overlay
(OVERLAY_RC=0) and independent CRLF-aware whitespace validation
(DIFF_RC=0). The overlay adds fail-closed validation at QueuePushAny()
without treating the legacy 100-point Ethernet packet constant as a limit
on publish-interval aggregates.

The user then copied package_ROS2.xml to package.xml and built the exact
pinned livox_ros_driver2 target under ROS 2 Jazzy successfully
(DRIVER_BUILD_RC=0). The standalone probe configured and built with ASan and
UBSan (TEST_CONFIG_RC=0, TEST_BUILD_RC=0), discovered all six tests, and
passed all six in one run (DRIVER_ASSOCIATION_CTEST_RC=0). The
--repeat until-fail:20 run also passed every test 20 consecutive times
(REPEAT_RC=0), for 120 successful test executions. No ASan, LSan, or UBSan
diagnostic appeared in the supplied output. The only driver-build diagnostic
was the existing non-fatal PCL FindFLANN/CMP0144 developer warning.

The queue test now verifies a valid 101-point publish-interval aggregate
using a fully allocated backing vector, ring full rejection, null/empty
inputs, association-handle consistency, and sample admission remaining
disabled. The integration target compiles the actual overlaid pinned
ldq.cpp and lidar_imu_data_queue.cpp, not a reimplementation.

Scope: Ubuntu 24.04 x86-64 VM, exact driver source pin, synthetic test
fixtures. This does not prove real MID-360 discovery/UDP behavior, SDK
query-worker runtime, ARM64/Jetson AGX Orin, physical robot safety, or
Point-LIO reset/recovery. Keep Point-LIO OutputGate closed.

### SDK2 device-discovery integration lifecycle audit

The pinned driver currently registers its older InfoChange callback only
after LivoxLidarSdkInit(). The new device-discovery callback must instead be
registered before SDK Init, because the SDK may emit discovery while Init is
still running. Its callback runs on the detection IO worker and is only a
first-new-handle detection notification; it must immediately copy handle,
device type, and exactly 16 SN bytes into a bounded queue, without parsing,
querying, waiting, or retaining the borrowed LivoxLidarInfo pointer.

Driver shutdown order was source-audited: DriverNode destructor requests
Lds exit, signals the poll-thread future, and joins the point-cloud and IMU
poll threads. Destruction of Lddc then calls PrepareExit(), which calls
LdsLidar::PrepareExit() and DeInitLdsLidar(), where SDK Uninit currently
occurs. The metadata-query worker must therefore be stopped and joined in
DeInitLdsLidar before calling LivoxLidarSdkUninit(). Query callback contexts
must remain allocated until SDK Uninit returns.

The pinned SDK callback-drain patch provides the required barrier when used
as built: Uninit stops the detection producer, prepares logger shutdown,
destroys DeviceManager while joining detection/command/data IO workers with
StopAndJoin(), and only then destroys logger/data/command handler state.
The external driver control thread must call Uninit; never call it from an
SDK callback. After Uninit returns, no SDK IO callback remains in flight, so
query contexts can be released. Size-aware internal-info callback data is
borrowed only during callback; copy the exact response_size bytes before
return and use the strict parser/registry. Start the query worker only after
LivoxLidarSdkInit() returns success so discovery records received during Init
remain queued until the SDK is fully initialized.

The patched SDK has now been installed to the isolated prefix
`~/workspace/livox_sdk2_install_prefix_20261228`; the installed public
headers contain the discovery/query declarations and the shared library
exports both new API symbols. This confirms the SDK install artifact, but the
ROS2 driver has not yet been shown to consume it. The driver build must still
pass the exact include directory and shared-library path via
`LIVOX_LIDAR_SDK_INCLUDE_DIR` and `LIVOX_LIDAR_SDK_LIBRARY`, and verify the
CMake cache plus runtime loader resolution. Do not silently compile against
an older `/usr/local` SDK.


## SDK discovery callback and post-init metadata query worker

The driver integration is split into two idempotence-protected stages on a
fresh clone of driver commit
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`:

1. Run the base `apply_driver_sample_association_overlay.py` to add per-sample
   association capture/queue retention.
2. Run `apply_driver_sdk_discovery_overlay.py` to add the SDK2 discovery and
   metadata-query lifecycle. It requires the base overlay and refuses an
   already modified discovery/query source tree.

The second stage registers `SetLivoxLidarDeviceDiscoveredCallback()` before
`LivoxLidarSdkInit()`, buffering events in a fixed-capacity 64-record queue.
Each record stores only the handle, device type, and all 16 SN bytes. The
detection I/O callback does not parse, query, log, allocate, wait, or retain
the borrowed `LivoxLidarInfo*`. Events that arrive during Init remain queued.
The worker starts only after SDK Init returns success and makes one
`QueryLivoxLidarInternalInfoWithSize()` attempt per handle.

The response callback copies exactly the SDK-reported response length before
passing owned bytes to the strict parser/metadata registry. Expected SN
extraction is bounded to the copied 16-byte discovery field. On shutdown the
event queue is closed and pending events discarded, the worker is joined,
and then SDK Uninit runs. Query callback contexts remain allocated until
Uninit returns; the patched SDK Patch 0002 IO-thread join is the callback-drain
barrier. Query failure is not automatically retried.

The standalone bounded-queue test covers pre-worker buffering/FIFO,
capacity/overflow accounting, deterministic blocked-consumer wakeup, and
reopen. The SDK setter's state is retained by the pinned SDK's Init path:
the patched callback field is reset in `GeneralCommandHandler::Destory()`,
not in its Init overloads; Uninit performs Destory after the SDK's IO drain.

**Verification status:** the SDK artifact has been installed to the user's
isolated prefix and its headers/shared-library exports verified. The new
driver discovery overlay and its CTest have not yet been applied/built on the
VM. The next build must explicitly set
`LIVOX_LIDAR_SDK_LIBRARY=<prefix>/lib/liblivox_lidar_sdk_shared.so` and
`LIVOX_LIDAR_SDK_INCLUDE_DIR=<prefix>/include`, inspect CMakeCache, and then
confirm runtime loading with `ldd` or `LD_DEBUG=libs`.

Discovery is a first accepted detection record for a new handle, not a
reboot/identity-change event. Query generation does not establish a point/IMU
session epoch; `sample_admission_allowed` remains false and Point-LIO
OutputGate remains Closed.


The second-stage discovery overlay now validates all source-edit anchors for
the Lds registry wrappers, LdsLidar header members, SDK Init/failure path,
worker insertion point, existing info-change callback, and SDK Uninit block
before copying or modifying any driver file. This is a source preflight only;
fresh-clone application and compile remain pending.


## verify6 base overlay, patched-SDK link and sanitizer result（2026-12-28）

On the new verify6 checkout, the base sample-association overlay passed
(BASE_OVERLAY_RC=0) and the CRLF-aware diff check passed. The second-stage
SDK discovery overlay stopped during its preflight before modifying any
driver files. The failure was traced to its DeInit anchor: the Python source
string interpreted the escaped newline in the embedded C printf() literal
as an actual line break. The overlay script has been corrected to retain the
literal backslash-n in that source anchor.

The user nevertheless completed a valid build of the base-overlaid pinned
driver. ROS 2 Jazzy colcon build returned DRIVER_BUILD_RC=0. The driver
CMake cache resolves both LIVOX_LIDAR_SDK_INCLUDE_DIR and
LIVOX_LIDAR_SDK_LIBRARY to the isolated SDK install prefix, and the generated
link.txt includes the exact shared-library path from that prefix. This proves
the base-overlaid driver link command selected the patched SDK shared
library; discovery/query source was not yet part of this build.

The standalone suite configured and built with ASan/UBSan, discovered all
seven CTest cases, and passed 7/7 once plus 20 consecutive repetitions of
every test (140/140 total). The shown output contains no ASan/LSan/UBSan
diagnostic. The pinned queue harness compiles the actual overlaid driver
ldq.cpp and lidar_imu_data_queue.cpp.

The user's first ldd check accidentally selected
liblivox_ros_driver2__rosidl_typesupport_fastrtps_c.so rather than the
main liblivox_ros_driver2.so; therefore runtime loader resolution is still
unverified. The next check must target the exact main library path and may
also inspect its DT_NEEDED/RUNPATH entries with readelf -d.

The second-stage discovery overlay still needs to be applied on verify6 after
the preflight fix. Only after successful application and a subsequent
driver rebuild can the discovery callback, post-init query worker, callback
context lifetime and teardown order be considered compile-tested.


## verify6 driver discovery/query overlay build status

On 2026-12-28, the user applied the second-stage discovery/query overlay to
the existing verify6 checkout after the base association overlay. The
pinned driver checkout remained at
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`. The script returned
`DISCOVERY_OVERLAY_RC=0`, and an independent CRLF-aware
`git diff --check` returned `DIFF_CHECK_RC=0`. The second-stage diff
changed 10 tracked source/build files (310 insertions, 9 deletions) and
added the discovery-queue header under the driver helper directory.

The complete ROS 2 Jazzy target build then passed
(`DISCOVERY_DRIVER_BUILD_RC=0`). This compile-tests the discovery callback,
post-init metadata-query worker and shutdown integration against the
installed patched SDK headers/library. It does not exercise actual SDK
callbacks or a physical LiDAR.

The main driver library
`install/livox_ros_driver2/lib/liblivox_ros_driver2.so` has a
`DT_NEEDED` entry for `liblivox_lidar_sdk_shared.so`. With
`LD_LIBRARY_PATH` explicitly prefixed by the isolated SDK install
directory, `ldd` resolves the dependency to that exact SDK artifact.
The inspected `readelf -d` output did not contain an RPATH or RUNPATH
entry, so this is an environment-assisted resolution result, not proof
that the SDK is found without the environment variable. Set the SDK prefix
in `LD_LIBRARY_PATH` for runtime tests and use `LD_DEBUG=libs` to verify
the actual process load.

Next gate: run the MID-360 launch file with no device connected, verify the
SDK is loaded from the isolated prefix, then send SIGINT and confirm the
idle discovery worker wakes, joins, and allows SDK Uninit/process shutdown.
Until that passes, driver runtime shutdown is not verified. Metadata remains
diagnostic only; `sample_admission_allowed` remains false and Point-LIO's
OutputGate remains Closed.


## verify6 runtime attempt: loader pass, SDK bind failure, shutdown hang

The first no-device launch attempt on 2026-12-28 confirmed that the process
actually loaded the patched SDK shared object from the isolated install
prefix: LD_DEBUG=libs recorded its calling init path under
livox_sdk2_install_prefix_20261228.

The driver then failed during LivoxLidarSdkInit() with bind failed.
The installed MID360 config contains host addresses 192.168.1.5; the
pinned SDK's Linux CreateSocket() binds directly to the supplied non-empty
local interface address. A missing local address would cause an address-not-
available bind failure, while an occupied UDP endpoint is another
possibility. The captured log does not report errno or the failed endpoint,
so inspect local IPv4 addresses, configured ports and/or the bind() syscall
before deciding which cause applies.

Because SDK Init failed, the discovery/query worker (started only after
successful Init) was never started. This attempt does not test its idle
queue shutdown path.

After Ctrl+C, ROS launch waited for SIGINT and SIGTERM grace periods and
then killed the driver with SIGKILL (exit code -9). This is a failed
shutdown, regardless of the launch command's final shell return code.
The pinned driver has an already-audited issue where Lds::RequestExit()
sets a flag but does not wake the point-cloud and IMU semaphore waiters;
DriverNode then joins those poll threads. A driver shutdown-aware
semaphore change and regression test are required before repeating the
runtime shutdown test.

Next: identify the exact bind address/port/errno; create a temporary
VM-local config only inside the isolated verify workspace if the configured
host IP is absent; implement and test poll-thread wakeup on shutdown; inspect
SDK partial-init rollback; then repeat no-device startup and SIGINT. Do not
edit the installed default/vendor config as part of diagnosis. No actual
device discovery or query was observed. sample_admission_allowed remains
false.

## Third-stage pinned-driver shutdown overlay (VM verification pending)

A third-stage overlay is now available at
navigation/livox_session_probe/tools/apply_driver_shutdown_overlay.py. It
requires the exact pinned driver revision plus the already-applied base
sample-association and SDK discovery/query stages.

It changes the driver's real Semaphore to a terminal closeable semaphore:
Close wakes all waiters, Wait returns false after close, and Signal cannot
reopen a closed semaphore. Lds::RequestExit uses an atomic exit flag and
closes both point-cloud and IMU semaphores. The two Lddc poll paths check the
wait result and exit flag, so DriverNode's thread joins no longer depend on
new LiDAR packets arriving after SIGINT.

The overlay also tracks successful SDK initialization separately from the
higher-level driver initialized flag. This lets DeInit stop/join the query
worker and call SDK Uninit if SDK Init succeeded but a later driver setup
step failed. It does not claim to repair partial SDK internals when
LivoxLidarSdkInit itself returns false; that rollback path is still under
review.

A new integration test compiles the actual pinned driver's
src/comm/semaphore.cpp and checks counting, multi-waiter Close wakeup, and
terminal post-close behavior. The ROBODOG_DRIVER_ROOT CTest suite will have
eight tests after this third-stage overlay. The script and test are staged
on nav but have not yet been applied, compiled, or run on the VM.

The recent no-device attempt did confirm runtime loading of the isolated
patched SDK prefix, but SDK Init failed with bind failed and the query worker
never started. The launch then escalated SIGINT to SIGTERM and SIGKILL. The
configured host IP is 192.168.1.5; inspect VM IPv4 addresses and UDP socket
usage before assigning a bind failure cause. Use a temporary VM-specific
test config in the isolated verify workspace if the configured address is
not assigned; do not modify the vendor/default config.



## verify6 third-stage driver shutdown compile and sanitizer result

On 2026-12-28, the user applied the third-stage shutdown overlay to the
existing verify6 checkout after the base association and SDK discovery/query
overlays. The script returned SHUTDOWN_OVERLAY_RC=0, and the CRLF-aware
diff check returned SHUTDOWN_DIFF_CHECK_RC=0.

The ROS 2 Jazzy pinned driver build passed
(SHUTDOWN_DRIVER_BUILD_RC=0). A fresh ASan/UBSan standalone build with
ROBODOG_DRIVER_ROOT set to verify6 discovered eight CTest tests and built
successfully. All eight tests passed 20 consecutive runs (160/160 total),
with no sanitizer report in the supplied output. Test 8 compiles the actual
pinned driver's src/comm/semaphore.cpp, exercising counting, multi-waiter
close, and terminal post-close behavior. This is a component integration
test, not a complete ROS DriverNode/poll-thread SIGINT runtime test.

The VM has 192.168.255.128/24 on ens33; the MID360 config requests
192.168.1.5 as its host-side IP, which is not assigned locally. The route
to that address uses gateway 192.168.255.2 with source
192.168.255.128. Binding a socket to the unassigned .5 address can
produce EADDRNOTAVAIL. However, the SDK first tries to create its
detection broadcast socket with 255.255.255.255 as the bind address, so
the first failing bind is not yet known. The inspected UDP port set had no
matching listeners. Run strace -f -e trace=bind -s 128 and identify the
first failed sockaddr and errno before editing the test config.

The prior no-device attempt did load the SDK from the isolated prefix, but
SDK Init failed before starting the discovery/query worker. SIGINT escalated
through SIGTERM to SIGKILL. The third-stage compile and semaphore tests
have passed; full process shutdown has not yet been runtime-verified.

The launch files are installed under share/livox_ros_driver2/launch_ROS2/,
not share/livox_ros_driver2/launch/. SDK Init partial-failure rollback
also remains separately unverified; do not assume Patch 0002's Uninit drain
can clean an Init that returned false while the global SDK initialized flag
remained false.



### Linux bind-address clarification from verify6 diagnostics

The user's VM address list shows 192.168.255.128/24 on ens33 and no
192.168.1.5, while the configured host_net_info uses 192.168.1.5. On Linux,
INADDR_BROADCAST (255.255.255.255) has the same bind(2) effect as
INADDR_ANY, so the SDK's initial broadcast-socket bind is not expected to
fail merely because 255.255.255.255 is not assigned to the interface. The
next configured unicast host-address bind to 192.168.1.5 is the likely
failure point and would be consistent with EADDRNOTAVAIL. Capture the exact
bind sockaddr and errno with strace before changing the test config.


### verify6 GDB shutdown crash: spdlog ABI mismatch identified (2026-12-28 / v0.3.624)

The VM-local no-device run initialized the SDK successfully and returned from
`LivoxLidarSdkUninit()`, but GDB captured a SIGSEGV during process-exit
static destruction. The main-thread stack passes through fmt v9 memory buffer,
spdlog `log_msg_buffer`, circular queue, backtracer, logger, the SDK-owned
`std::shared_ptr<spdlog::logger>`, and finally `__run_exit_handlers`.

GDB's loaded libraries include system `libspdlog.so.1.12` and
`libfmt.so.9`. Source inspection of SDK pin
`f5d9375f84efe2b15bc0a052d3e18482ed13adf4` found that
`sdk_core/CMakeLists.txt` adds `../3rdparty/spdlog` to the SDK private
include path; its bundled `version.h` declares spdlog 1.3.1. The SDK logger
is therefore compiled against bundled 1.3.1 headers while the ROS 2 process
loads the system 1.12 shared library. This strongly matches upstream
Livox-SDK2 issue #44, which reports the same ROS 2 exit-time shared_ptr/logger
destructor failure and identifies the bundled-header/system-library mismatch.

A separate upstream issue #122 documents that SDK `UninitLogger()` calling
`spdlog::drop_all()` can destroy loggers owned by the application or other
libraries. The new overlay also removes this global-registry side effect.

Added `tools/apply_sdk_spdlog_abi_overlay.py` and
`tests/sdk_logger_abi_test.cpp`. Apply them to a fresh SDK checkout after
SDK patches 0001-0003. The overlay selects the system spdlog CMake package
on Unix, removes the bundled include path, links both SDK library variants
to `spdlog::spdlog`, creates an unregistered private logger, and makes
UninitLogger flush/reset only that SDK-owned logger. The CTest exercises
repeated init/uninit and checks that the application default logger survives.

This is a source-level diagnosis and committed overlay, not yet a build or
runtime pass. Preserve the previous clean3 SDK build/install prefix and
verify6 driver workspace. Use a fresh SDK checkout and fresh install prefix,
rebuild the pinned driver against that prefix, and repeat VM-local no-device
SIGINT. Require process RC=0 and no signal during static destruction.
SDK partial-Init rollback remains a separate unresolved issue.

Security invariant unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; metadata remains diagnostic only.


### verify6 clean SIGINT and next partial-init rollback guard (2026-12-28 / v0.3.625)

The user built the SDK in a new workspace with the system-spdlog ABI overlay.
Release build succeeded; all seven registered CTests passed through
`--repeat until-fail:20` (140 successful executions). SDK install succeeded.
CMakeCache selected `/usr/lib/x86_64-linux-gnu/cmake/spdlog`; the installed
SDK shared library NEEDED entries are `libspdlog.so.1.12` and `libfmt.so.9`,
and `ldd` resolves both to the system libraries.

The user then ran the existing verify6 ROS 2 driver against the new SDK
install prefix with the VM-local no-device config. SDK Init succeeded;
SIGINT reached the process; SDK Uninit returned; Lddc and Lds destructors
completed; GDB reported `[Inferior ... exited normally]`. This is the first
full no-device ROS 2 driver SIGINT clean-exit runtime pass after the
spdlog ABI repair. It confirms the earlier static logger destructor SIGSEGV
is absent in this test configuration. The driver binary remained the
previous verify6 build; its public SDK API is unchanged. GDB confirms it
loaded the new isolated SDK library.

Further source review of partial SDK Init cleanup found a boundary in the
existing Patch 0002 thread teardown: `ThreadBase::Join()` dereferences
`thread_->joinable()` in its else branch even when `thread_ == nullptr`.
The SDK cleanup path may call `IOThread::StopAndJoin()` for an allocated
IOThread whose Init failed before Start created a worker. A new
`tools/apply_sdk_init_failure_rollback_overlay.py` and two CTests are added:
one covers never-initialized and initialized-but-not-started IOThread objects;
the other triggers a real view-mode DeviceManager partial Init failure by
binding to an unassigned test-net host IP and repeats the failed Init twice
in one process. The overlay makes ThreadBase::Join null-safe.

These new rollback changes are source-only and not yet applied or tested.
Use a fresh SDK workspace and install prefix; retain the successful
spdlog-ABI SDK workspace and the original verify6 workspace. The
partial-init test does not send commands to a real LiDAR; it exercises
host-side socket/thread initialization and rollback only.

Safety invariants remain unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; no Nav2 motion.


### Partial-init rollback overlay compatibility correction (2026-12-28) (2026-12-28)

The first VM application exposed an overlay-anchor mismatch before any of
the new CTest targets were inserted. SDK patches 0001-0003 and the system
spdlog ABI overlay had applied successfully. The rollback overlay then
expected the pre-Patch-0002 `ThreadBase::Join()` body, but the freshly
patched SDK source already contained Patch 0002's null-safe form:
`quit_ = true`, an early return when `thread_` is null, conditional join,
and `thread_.reset()`. The earlier v0.3.625 note that Patch 0002 retained
a null dereference was incorrect; Patch 0002 itself already removed that
null dereference.

The overlay generator has now been corrected to match the post-Patch-0002
function exactly, retain its existing atomic assignment ordering, add only
an idempotence marker, and install the two intended regression tests.
Python string literals for CMake target references were also corrected so
the generator no longer emits invalid-escape SyntaxWarnings. Final source
fix is on `nav` at commit
`a45a6712c1c1f27906ea7c9ce84e32f65cf089f2`.

VM evidence from the first attempt:
- Release SDK build and install succeeded with patches 0001-0003 plus the
  spdlog ABI overlay. The registered suite still contained only the
  original seven CTests; `--repeat until-fail:20` passed all seven tests
  for 140 successful executions. This is a regression pass for the
  existing suite, not a pass for either new rollback test.
- The installed SDK resolves `libspdlog.so.1.12` and `libfmt.so.9` to
  the system libraries.
- The verify6 driver loaded this SDK install, then failed SDK Init at
  `bind failed` using the installed VM-no-device MID360 configuration.
  After Ctrl+C, Driver Lddc/Lds destruction messages appeared and GDB
  reported that the inferior exited normally. This is a failed-Init
  no-device process-exit observation; the log does not identify the
  failing bind sockaddr/errno and does not prove a successful SDK
  Init/Uninit cycle.
- Because the overlay stopped before adding its CTest targets, neither
  `livox_sdk_io_thread_unstarted_join_test` nor
  `livox_sdk_init_failure_rollback_test` was built or run.

Next verification must use a fresh SDK checkout/build/install workspace,
apply patches 0001-0003, the spdlog ABI overlay, and the corrected rollback
overlay in that order, then require nine registered CTests and run the
full suite repeatedly. Keep the first attempt workspace and the previously
successful spdlog-ABI/driver workspaces unchanged. The failed-init test is
host-side socket/thread cleanup only; no real MID-360 commands or motion.

Safety invariants remain unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; no Nav2 motion.

## SDK partial-init rollback eight-test repeat and CTest-registration correction (2026-12-28 / v0.3.627)

- 用户在 fresh workspace `~/workspace/livox_sdk2_init_rollback_verify2_20261228` checked out SDK pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`, applied SDK patches 0001-0003, system-spdlog ABI overlay, and corrected partial-init overlay. Both overlays returned success; `git diff --check` was clean. `ThreadBase::Join()` retained Patch 0002's null-safe implementation and original `quit_ = true` assignment ordering.
- Release SDK configure and build completed 100%. Both newly added executables (`livox_sdk_io_thread_unstarted_join_test` and `livox_sdk_init_failure_rollback_test`) compiled and linked.
- CTest registered **8**, not the expected 9: protocol bounds, command ACK, logger ABI, IOThread shutdown, wakeup init failure, poll wakeup init failure, IOThread unstarted join, SDK Init failure rollback. The select wakeup init-failure executable was visibly built, but its `add_test(NAME livox_sdk_select_wakeup_init_failure_test ...)` registration was missing. This happened because the overlay replaced its entire insertion anchor instead of preserving the anchor's existing test registration.
- The registered 8-test suite completed `ctest --repeat until-fail:20` with `100% tests passed, 0 tests failed out of 8`; all 160 registered test executions passed. The init-failure rollback case was Passed (not Skipped) in all 20 CTest runs. Its test body attempts two failing public SDK Init calls per process, hence 40 failed-Init cleanup attempts across the repeat run. The IOThread unstarted-join regression test also passed 20/20.
- SDK install succeeded. Installed shared library NEEDED `libspdlog.so.1.12` and `libfmt.so.9`, both resolved by `ldd` to system libraries.
- The existing verify6 ROS 2 driver, using the verify2 SDK install prefix and installed MID360 no-device config, reported `bind failed` / `Init lds lidar fail!`. After Ctrl+C, Driver Lddc/Lds destructors completed and GDB reported `[Inferior ... exited normally]`. This establishes clean process exit on the SDK failed-Init/no-device path; it does not show successful SDK Init/Uninit or identify the failing bind sockaddr/errno.
- Corrected `apply_sdk_init_failure_rollback_overlay.py` on `nav` to preserve the select wakeup test registration when inserting the two new CTests. The script's already-applied/idempotence check now also requires the legacy select CTest registration and reports missing registrations rather than silently accepting an incomplete CTest set. Source commits: `17b7b9e5ea391ad7ce6f818cf17dbaa569606e6d` (preserve select registration) and `4b85134c1243b5a254905dde391392bcbc749f85` (validate registration).
- The VM checkout used for this run predates this latest CMake-generator correction. To complete a nine-test verification without rebuilding the SDK, restore the missing select `add_test()` line in this verify2 SDK `sdk_core/CMakeLists.txt`, reconfigure the existing build directory, confirm `ctest -N` lists 9 tests, and rerun `--repeat until-fail:20`. Also validate a fresh overlay application on a clean SDK checkout before treating the corrected generator as VM-tested.
- Evidence boundary: Ubuntu 24.04 x86-64 VM only; no physical MID-360, real LiDAR discovery/data, ARM64/Orin, or robot motion test. The init-failure CTest exercises host-side SDK sockets/threads and sends no LiDAR commands. Safety invariants remain: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no Nav2 motion.


## SDK partial-init rollback nine-test repeat verification complete (2026-12-28 / v0.3.628)

- User restored the missing `livox_sdk_select_wakeup_init_failure_test` registration in the isolated verify2 SDK CMake file, reconfigured the existing Release build, and rebuilt successfully. The executable had already been built in the preceding run; this change restored only its CTest registration.
- `ctest -N` now lists all **9** expected tests: protocol bounds, command-handler ACK, logger ABI, IOThread shutdown, epoll wakeup Init failure, poll wakeup Init failure, select wakeup Init failure, IOThread unstarted join, and SDK Init failure rollback.
- Full suite command `ctest --output-on-failure --repeat until-fail:20` completed with `100% tests passed, 0 tests failed out of 9`; total test time 6.28 s. Each of the 9 tests passed 20 consecutive invocations: **180/180 executions**, with no skips. In particular, `livox_sdk_io_thread_unstarted_join_test` passed 20/20 and `livox_sdk_init_failure_rollback_test` passed 20/20. The latter performs two expected failed public SDK Init attempts in each process, so the repeated suite exercised 40 failed-Init rollback attempts.
- The completed Release build includes both SDK shared and static libraries and both added test executables. SDK install had succeeded in the immediately preceding run from the same verify2 build tree; this latest CMake-only CTest-registration correction did not alter SDK library source or ABI, and the latest turn did not rerun `cmake --install`.
- Dynamic dependency check from the preceding run showed the installed SDK shared library requires `libspdlog.so.1.12` and `libfmt.so.9`, both resolving to the system libraries.
- Separate driver runtime evidence from the preceding run remains: verify6 Driver loaded the verify2 SDK install, then failed SDK Init at `bind failed` with the installed VM no-device MID360 config. After Ctrl+C, Lddc/Lds destructors completed and GDB reported the inferior exited normally. This is a clean exit on the failed-Init/no-device path, not a successful SDK Init/Uninit runtime test; the failing bind sockaddr/errno remains unidentified.
- Assessment: the pinned Livox SDK source overlays (patches 0001-0003, system-spdlog ABI/private logger overlay, and partial-init rollback overlay) have now passed the complete nine-test repeated host-side regression suite on the Ubuntu 24.04 x86-64 VM. The two rollback-specific tests have direct repeated pass evidence. This closes the current SDK synthetic/host-side partial-init rollback verification gate.
- Evidence boundary: no physical MID-360 discovery, control, point-cloud or IMU data test; no ARM64/Jetson Orin build/runtime; no robot motion or Nav2 motion. The SDK Init failure CTest uses host-side UDP/socket/thread setup and sends no LiDAR commands. Do not extrapolate VM results to the target hardware.
- Safety invariants remain unchanged: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no automatic reset/re-arm; no Nav2 motion.

## Driver successful no-device Init/Uninit runtime verification preparation (2026-12-28 / v0.3.629)

- Source re-audit confirms the DriverNode lifecycle order: DriverNode::~DriverNode() calls Lds::RequestExit(), signals the exit promise, and joins point-cloud/IMU poll threads; subsequent Lddc::~Lddc() calls PrepareExit(), dispatching to LdsLidar::DeInitLdsLidar(). The stage-3 shutdown overlay closes both poll semaphores, and DeInitLdsLidar() stops/joins the metadata query worker before calling SDK Uninit. SDK Patch 0002 joins DeviceManager's detection/cmd/data IOThread workers before Uninit returns. These are source-level expectations; successful-init runtime evidence is still pending.
- Upstream pinned MID360 config schema was checked. In MID360.host_net_info, SDK ParseHostNetInfo() first maps cmd_data_ip to HostNetInfo.host_ip; if an explicit host_ip field exists, it overrides cmd_data_ip. DeviceManager uses that resolved local host IP for detection, command, point-cloud and IMU socket binds. Existing VM config value 192.168.1.5 is not assigned to the VM, which explains why this configuration cannot be used as the VM-local runtime config.
- For a VM-only no-device run, create a copy of the installed MID360_config.json under a new runtime evidence directory and update only MID360.host_net_info.cmd_data_ip (and host_ip only if that optional override field exists) to the IPv4 source address returned by ip route get toward the configured LiDAR IP. Leave lidar_configs[0].ip, all ports, data types and extrinsics unchanged. This is a local socket-bind test, not a claim that this VM address matches the future robot/LiDAR wiring.
- Added tools/apply_driver_lifecycle_diagnostics_overlay.py for the existing pinned driver stage-2 + stage-3 overlaid source. It adds non-functional console events for discovery callback registration, successful SDK Init / metadata worker start, metadata worker start/stop, and stop/join completion (including whether the thread was joinable). It preflights the fixed driver pin and required discovery/shutdown overlay markers, preserves CRLF, and runs git diff --check. Commit: d483455d2f3f3407e83fad3c2d5d574dfa3d2df7.
- The diagnostic overlay has not yet been applied or compiled in the VM. Preserve the completed verify6 and verify2 workspaces unchanged. Create a fresh verify7 driver clone at the pinned driver commit, then apply the sample-association, SDK discovery/query, shutdown, and lifecycle-diagnostics overlays in that order; build livox_ros_driver2 against SDK install livox_sdk2_init_rollback_verify2_20261228/install. Create a fresh config copy with the actual VM-local source IP; run the node directly under GDB (avoids launch-parent signal timeout behavior); wait for SDK Init and metadata worker start events; then Ctrl+C and require poller exit messages, metadata worker stopped + joined=true, SDK DeInit-complete output, Lddc/Lds destruction, GDB inferior exited normally, and no remaining threads. Use LD_DEBUG_OUTPUT to prove the running process loaded the verify2 SDK library.
- The SDK's no-device detection loop sends UDP discovery broadcast traffic (port 56000) on the selected VM network. It sends no device-directed query unless a LiDAR is actually discovered; metadata query handling is queued after discovery. Keep no physical MID-360 attached/reachable for this test. Do not interpret a successful empty-queue worker start as a real discovery/query/data test.
- Evidence boundary remains unchanged: no actual MID-360 discovery, directed device command, point-cloud/IMU stream, ARM64/Orin or physical robot validation. sample_admission_allowed=false; Point-LIO OutputGate Closed; no reset/re-arm; no Nav2 motion.


### Pinned Driver ROS 2 Jazzy build staging

The pinned upstream source keeps the ROS 2 manifest as `package_ROS2.xml`.
Before invoking colcon directly, create the expected root `package.xml`
from that file and stage `launch_ROS2/` as `launch/`. Also pass
`-DROS_EDITION=ROS2 -DDISTRO_ROS=jazzy`, along with the isolated SDK
include/library paths. These steps mirror the preparation performed by the
upstream `build.sh jazzy`. Do not invoke that script blindly in an isolated
verification workspace: it removes workspace-relative build/devel/install
directories before building. The manual staging/build path avoids that
cleanup while retaining the upstream ROS 2 package metadata.

The overlays preserve CRLF source files. For whitespace validation, use
`git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --check`
rather than treating preserved CRLF line endings as trailing whitespace.

The 2026-12-28 verify7 attempt stopped in CMake package metadata setup because
the ROS 2 manifest staging and ROS edition/distro flags were omitted. It
produced no Driver install tree or executable; its later config, ldd and GDB
checks therefore did not run. Preserve that attempt and use a fresh workspace
for the corrected build procedure.


### verify8 Driver no-device lifecycle result (2026-12-29)

The pinned Livox ROS Driver2 source with the four local overlays now builds in a fresh ROS 2 Jazzy verification workspace against the isolated, patched SDK install. The manual ROS 2 staging step is required before direct colcon builds: copy `package_ROS2.xml` to `package.xml` and `launch_ROS2/` to `launch/`; pass the ROS2/Jazzy CMake settings and the intended SDK include/library paths. Avoid invoking the upstream build script blindly in disposable verification workspaces because it removes workspace-relative build/devel/install directories.

The verify8 no-device runtime used a copy of MID360_config.json with the VM-assigned host IP, and explicitly loaded the SDK shared library from the verify2 install via `LD_LIBRARY_PATH`. Driver/SDK Init succeeded. Under GDB, SIGINT was passed to ROS; the metadata worker and point-cloud/IMU pollers stopped, SDK Deinit completed, Lddc/Lds destructors ran, all observed threads exited, and the inferior exited normally with no remaining GDB threads. A second metadata-worker stop diagnostic reported `joined=false` after the first stop had already reported `joined=true`; this is the repeated idempotent stop path, not a failed first join.

This result is limited to Ubuntu 24.04 x86-64 VM no-device lifecycle behavior. It does not establish real MID-360 discovery, metadata response, point-cloud/IMU data, ARM64/Jetson Orin behavior, or physical robot integration. SDK discovery may emit UDP broadcast traffic on port 56000. Keep `sample_admission_allowed=false`, Point-LIO OutputGate Closed, no automatic reset/re-arm, and no Nav2 motion.


### Metadata registry sharing and sample observation

The pinned source has a single registry ownership path for this adapter: `LdsLidar` derives from `Lds`, and the discovery/query wrappers as well as point/IMU association capture use the base-class registry. The sample-association overlay's `observe_device(handle)` creates or touches an entry without clearing its current metadata state. A new pinned-driver queue regression test now protects that behavior across QueryPending and Faulted states, including generation propagation and the permanently closed sample-admission flag. This new test has been added to source but still requires VM compilation and execution.

Association currently survives the Driver's internal point and IMU queues only. There is no companion ROS message/topic yet; do not describe this as a public downstream Point-LIO association interface. Keep `sample_admission_allowed=false` and Point-LIO OutputGate Closed.


### Sample-observation regression verification

The pinned Driver queue-association CTest now has VM evidence in a fresh exact-pin checkout with the base sample-association overlay: the target built, passed once, and passed 20 consecutive repeated executions with sanitizers enabled. The regression protects QueryPending generation/serial and Faulted state/detail from being erased by later `observe_device()` calls, while keeping sample admission disabled.

The all-target standalone build remains incomplete because a separate shutdown-semaphore test expects a bool-returning `Semaphore::Wait()` and `Semaphore::Close()`, which are not part of the pinned upstream semaphore API in this base-overlay-only verification. This does not invalidate the independently built/passed queue-association target, but it is not a full-suite pass. Internal point/IMU queue association still has no companion ROS message/topic for Point-LIO. Keep `sample_admission_allowed=false`, Point-LIO OutputGate Closed, and no Nav2 motion.


### Standalone integration-test overlay requirements

The pinned-driver queue-association test requires the base sample-association overlay. The pinned-driver shutdown-semaphore test additionally requires the terminal-close Semaphore API from `apply_driver_shutdown_overlay.py`. CMake now detects that API and only registers the shutdown test when the complete declaration/implementation is present; a partial overlay is a configure-time error. A base-only checkout explicitly skips that shutdown integration target rather than failing an unrelated all-target build. This CMake correction still needs VM validation.

## Driver per-sample ROS association contract

The pinned-driver queue association regression now passes in a fresh VM
verification workspace: Debug + ASan build of all seven registered standalone
targets succeeded, and all seven CTest targets passed 20 consecutive runs
(140 successful test executions total). The new regression specifically proves
that repeated sample-side `observe_device()` calls preserve QueryPending and
Faulted metadata state, request generation, expected serial, and diagnostic
detail. This is Ubuntu 24.04 x86-64 VM synthetic evidence only.

The proposed ROS 2 companion interface and pairing rules are specified in
`DRIVER_ASSOCIATION_ROS_CONTRACT.md`. This is a design contract only; no ROS
message, publisher, or Point-LIO consumer has been implemented yet. Existing
`livox/lidar` and `livox/imu` topics remain the compatibility baseline. The
companion record is joined by `(handle, ingress_sequence)`, mirrors the exact
data header, and carries the immutable metadata snapshot. Timestamp alone is
not a join key, and separate DDS publications are not atomic.

The first verification workspace exposed an unrelated all-target build issue:
the driver shutdown semaphore test was being registered although its shutdown
overlay had not been applied. The CMake registration was corrected to skip
that optional target for a base-only driver overlay and to reject partial
shutdown overlays. A second fresh workspace then built all registered targets
and passed the complete 7-test suite 20 times. No existing verification
directory was modified.

Safety limits remain unchanged: `sample_admission_allowed=false`,
Point-LIO OutputGate Closed, no reset/re-arm, and no Nav2 motion.


### ROS 2 SampleAssociation companion overlay source (2026-12-29)

Added `tools/apply_driver_ros_association_overlay.py` for the pinned
Livox ROS Driver2 commit. Apply it after the base sample-association overlay;
for the full Driver verification, apply the SDK-discovery, shutdown, and
lifecycle-diagnostics overlays first, then this ROS association overlay last.

The overlay adds the generated `SampleAssociation.msg` interface and
ROS 2-only companion publishers for the point-cloud and IMU data paths.
Global topics are `livox/lidar_association` and `livox/imu_association`;
multi-topic names append `_association` to the matching data topic. The
companion header is copied from the exact data message header, and the
association is copied from the same dequeued sample object. Existing data
topics and message types are not changed.

Before data publication, the ROS 2 path rejects handle mismatch, zero
ingress sequence, inconsistent metadata state/validation, missing companion
publisher, or any true `sample_admission_allowed`. QueryPending and
MetadataValidated require a nonzero query generation. The companion is
published immediately after the data message; DDS delivery is still not
atomic and consumers must pair by `(handle, ingress_sequence)`, never by
timestamp alone.

**Verification status:** source overlay added to `nav`, but not yet applied
to a Driver checkout, built, linted, or runtime-tested. The existing verify8
four-overlay build/runtime result does not include this new ROS companion
overlay. Next verification must use a fresh Driver workspace and preserve all
previous verify directories. This is not a real MID-360 or Point-LIO
integration result.

Safety invariants remain unchanged: `sample_admission_allowed=false`,
Point-LIO OutputGate Closed, no reset/re-arm, and no Nav2 motion.


### verify9 preflight correction (2026-12-29)

The first verify9 attempt applied the first four Driver overlays successfully.
The fifth overlay stopped before changing ROS publisher sources because its
preflight expected the wrong point-queue assignment spelling. The base overlay
actually writes `queue->storage_packet[wr_idx].association = association;`
and copies it out through
`storage_packet->association = queue->storage_packet[rd_idx].association;`.
The preflight now checks both exact push/pop anchors (commit `adaa448`).
No ROS association message or publisher source was created in verify9 by the
failed attempt; rerun only the fifth overlay after pulling the correction.
The subsequent build/interface/test commands did not execute because no build
or install tree existed. No build failure or test failure is inferred.


### verify9 second attempt and scoped publisher-anchor correction (2026-12-29)

The next run passed preflight and partially applied the ROS association overlay: it created SampleAssociation.msg, registered the interface, added the generated-header include and Lddc declarations/storage, and changed point-cloud call/signature sites. It then stopped because the PointCloud2 and CustomMsg functions share the same generic publish-block text (two matches). The script now anchors each block using its typed ROS publisher declaration, preserving the distinct `cloud.header` and `livox_msg.header` copies (commits `87c9da8`, `c4f7481`). This correction is source-only and has not yet been run by the user. Preserve verify9 and rerun only the fifth overlay after pulling latest nav; do not repeat the first four overlays. Run `python3 -m py_compile` first and inspect the resulting diff. No ROS 2 build, CTest, no-device runtime, or hardware result exists yet.


### IMU companion publisher isolation from rosbag output (2026-12-29)

Source review confirmed that the ROSIDL namespace is consistent: the package/project is `livox_ros_driver2`, and the generated C++ message is `livox_ros_driver2::msg::SampleAssociation`. The `livox_interfaces2` identifier is the rosidl CMake target, not the generated message namespace.

The review also found that the initial ROS association overlay checked/created the IMU companion publisher before branching on `output_type_`. That incorrectly made ROS 2 rosbag output depend on the diagnostic ROS companion publisher and sample-association validation. The overlay source is corrected so association validation and the companion publisher requirement exist only in the `kOutputToRos` branch. The rosbag branch retains the existing bag-write behavior and does not depend on companion transport. ROS 1 behavior remains unchanged apart from a null-publisher guard.

This is an overlay-source correction only. It has not yet been pulled, applied to a fresh Driver checkout, built, or runtime-tested. Preserve verify9 as evidence of the earlier applied overlay and use a new verify10 directory for the next full validation. The data and companion DDS publications remain non-atomic; consumers must pair by `(handle, ingress_sequence)` and fail closed on missing, duplicate, or expired pairs. Safety invariants remain unchanged.


Jazzy/Humble CMake compatibility note: the ROS association overlay explicitly initializes the legacy LIVOX_INTERFACES_INCLUDE_DIRECTORIES variable to an empty value after linking the generated C++ typesupport target. This avoids the pinned upstream CMake file's unconditional include-directory reference resolving to NOTFOUND on Jazzy. Fresh-workspace build verification is still required.
