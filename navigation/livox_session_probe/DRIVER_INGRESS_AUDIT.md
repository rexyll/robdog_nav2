# Livox ROS2 driver ingress and shutdown audit

## Scope and pinned source

Read-only audit of the official `Livox-SDK/livox_ros_driver2` source at:

`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`

No upstream driver checkout or SDK checkout was modified. This document records source-level findings only; it is not a driver build, runtime, shutdown stress, or hardware test.

## Sample ingress and queue propagation

The SDK callbacks enter the driver through:

- `LidarCommonCallback::OnLidarPointClounCb()` -> `Lds::StoragePointData()` -> `PushLidarData()` -> `QueuePushAny()`.
- `LidarCommonCallback::LidarImuDataCallback()` -> `Lds::StorageImuData()` -> `LidarImuDataQueue::Push()`.

This confirms that metadata association must be captured at these ingress/storage callbacks, before point-cloud and IMU data enter their independent queues. Reading the current registry state during ROS publication would allow metadata changes during queue delay to be attached to an older sample.

### Critical point-cloud identity loss

At this pinned revision, `QueuePushAny()` copies only `base_time`, `points_num`, and point bytes into `StoragePacket`; it does not copy `PointPacket::handle` or `lidar_type`. `QueuePrePop()` likewise does not restore those fields into the popped `StoragePacket`. Although `StoragePacket` declares `handle` and `lidar_type`, they are not populated by this queue path.

The ROS2 `InitCustomMsg()` then obtains `lidar_id` from the live `lds_->lidars_[index].handle`, not from the queued packet. This is not a stable per-sample identity if a handle/index mapping changes while data is queued. The integration patch must preserve handle and lidar type in both queue push and pop, and use the queued identity for all per-sample metadata and message construction.

### IMU queue

`LidarImuDataQueue::Push()` copies the IMU handle, lidar type, timestamp, and measurements into its queue object. The new association record must be copied in this same operation; publication-time registry lookup is too late. The existing ROS2 output remains `sensor_msgs/Imu`, which has no fields for SDK handle or session metadata.

### Queue synchronization needs explicit treatment

The point-cloud ring queue uses `volatile` read/write indices without a mutex or C++ atomics. The producer writes packet contents and increments `wr_idx`; the poll thread reads the queue and advances `rd_idx`. `volatile` does not establish inter-thread synchronization in C++. Before adding variable-sized association data to this queue, the driver patch must either establish and test a strict single-producer/single-consumer atomic protocol or use a mutex-protected queue. Queue reset/deinit must occur only after producers and consumers are quiesced.

The IMU queue already uses a mutex and copies each `ImuData` value. `CacheIndex::GetIndex()` also performs a map lookup before acquiring its mutex; concurrent device registration and callback lookup need review before claiming thread safety.

## Shutdown / quiesce blocker

`DriverNode::~DriverNode()` calls `lds_->RequestExit()`, signals its exit promise, then joins the point-cloud and IMU poll threads. Both distribution functions can block in `Semaphore::Wait()`. At this revision, `Semaphore::Wait()` waits indefinitely until `count_ > 0`, while `Lds::RequestExit()` only sets a flag and does not signal either semaphore. Therefore, if a poll thread is already asleep in `Wait()` when destruction begins and no further sensor data arrives, the join can wait indefinitely. The exit promise does not wake these semaphore waits.

A driver integration patch must make the waits shutdown-aware (preferred: close/wake semantics in the semaphore) or otherwise guarantee both waits are woken on exit, and add a deterministic no-data shutdown regression test. Do not claim clean SDK callback drain or a safe ingress barrier from the current destructor ordering alone.

## Message contract recommendation

Keep existing ROS topics and message types compatible. Publish a companion per-sample association message for both point-cloud and IMU samples, populated from the association copied into the queue entry. It should carry at least:

- sample kind (point cloud or IMU), SDK handle, and the exact sensor sample timestamp;
- process-local ingress sequence and metadata query request generation as separate fields;
- metadata state, serial number, powerup counter, time-sync type, and metadata-validated flag;
- an explicit `sample_admission_allowed` field that remains false.

The side-channel must be emitted from the same popped queue item as its corresponding sensor message. Timestamp alone is not a session ID; consumers should use the explicit handle and ingress sequence for correlation. Existing `CustomMsg.lidar_id` and `sensor_msgs/Imu.header` are not sufficient session identity. A companion topic also covers the PointCloud2 output path without changing its standard message type.

## Trust boundary retained

`SampleAssociationTracker` sequence is process-local callback/storage ordering only. Metadata query generation correlates an asynchronous query only. Neither proves that delayed UDP data belongs to a new device lifetime. MID-360 `powerup_cnt` persistence/increment semantics are not established by the protocol source alone. The SDK discovery/query flow and ROS driver queue drain do not yet establish a trusted sensor ingress epoch.

Accordingly:

- metadata pending, unavailable, malformed, timeout, mismatch, or fault remains untrusted;
- `sample_admission_allowed` remains false;
- no Point-LIO reset/re-arm or output-gate opening is authorized;
- if stale in-flight packets cannot be distinguished, require a controlled driver/SDK process restart and external sensor-session re-establishment, or remain fail-closed.

## Next implementation slice

1. Add an SDK query callback adapter to the pinned ROS2 driver using the patched size-aware SDK API. Deep-copy exactly the reported response bytes inside the callback before parsing.
2. Register each discovered device as pending before data admission; validate device type and discovery serial against the parsed response.
3. Capture `SampleAssociation` in both storage callbacks and copy it through `StoragePacket` and `ImuData` queue operations.
4. Preserve point-cloud handle/type through the ring queue and eliminate the publication-time live-handle substitution.
5. Add a ROS2 companion association message/topic for point-cloud and IMU samples.
6. Fix and test shutdown wake-up and point queue synchronization before claiming an ingress quiesce barrier.
7. Build/test only in a fresh driver clone against the patched SDK install prefix. Keep the original two driver checkouts and original SDK checkout untouched.

All of the above are pending implementation and verification.


## SDK discovery/query adapter implementation staged (VM verification pending)

The new `apply_driver_sdk_discovery_overlay.py` is a separate second-stage
overlay that runs only after the verified base association overlay on a fresh
pinned driver clone. It adds a bounded 64-entry event queue containing the SDK
handle, device type, and fixed 16-byte SN. The SDK discovery callback only
copies this identity record. It is registered before SDK Init; a worker starts
only after Init succeeds and then issues one size-aware internal-info query
per handle.

The query completion callback copies the exact byte count inside the callback
and then uses the existing strict parser/registry. Query contexts remain
stable until SDK Uninit returns. Shutdown closes/discards pending discovery
events, joins the query worker, and only then calls Uninit. The implementation
depends on the patched SDK's IO-thread join barrier.

Pinned SDK lifecycle was cross-checked: `GeneralCommandHandler::Init()`
does not clear the discovery callback field; Patch 0003 clears it in
`GeneralCommandHandler::Destory()`, called by SDK Uninit after the Patch 0002
IO-thread drain. This permits registration before Init without losing the
callback, and ensures the callback field is cleared at teardown.

This remains source-only. Fresh driver application, full compile/link against
the isolated SDK prefix, queue CTest, no-device startup/SIGINT teardown, and
real-device callback/query behavior are pending. No sensor epoch or admission
authority is introduced.


## verify6 evidence: base overlay and patched SDK link pass; discovery overlay pending

The user completed verify6 on the pinned driver revision
13eb05e4e6dd7a765b934d0c5fd6236676a57b49. The base sample-association
overlay returned success; the SDK discovery second-stage preflight failed
before writes because its C++ DeInit string anchor mishandled the literal
\n inside the printf() string. That anchor is now corrected.

The base-overlaid ROS2 driver built successfully against the exact isolated
patched SDK include and shared-library paths. CMakeCache and generated link
command confirm the selected paths. The sanitizer-enabled standalone build
discovered seven CTest tests; all passed once and through 20 repeats
(140/140). The test set includes the bounded discovery-queue component test,
but does not compile the driver discovery adapter: the queue component is
tested independently and the second overlay did not apply.

The attempted ldd inspection targeted a ROSIDL typesupport library by
mistake, so runtime loading of the SDK from the main driver shared object
remains unverified. Use the exact install/livox_ros_driver2/lib/liblivox_ros_driver2.so
path for that check.

No real device detection/query, callback drain or driver SIGINT teardown has
been established by these results.


## verify6 SDK discovery/query adapter compile result

The user applied the second-stage overlay to the verify6 checkout after the
base association overlay. The driver remained at pin
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`. The overlay returned
`DISCOVERY_OVERLAY_RC=0`, the CRLF-aware diff check returned
`DIFF_CHECK_RC=0`, and the ROS 2 Jazzy driver target build returned
`DISCOVERY_DRIVER_BUILD_RC=0`. The resulting diff changed 10 tracked files
(310 insertions, 9 deletions) and added the fixed-capacity discovery queue
header. This is source application plus compile evidence; no real SDK
discovery or query callback has yet been observed.

The exact main driver shared object declares
`liblivox_lidar_sdk_shared.so` in `DT_NEEDED`. `ldd` resolves it to
the isolated patched SDK prefix when that prefix is explicitly added to
`LD_LIBRARY_PATH`. Since `readelf -d` showed no RPATH/RUNPATH entry,
this does not prove default runtime resolution without that variable.
Use an explicit SDK-prefix `LD_LIBRARY_PATH` and `LD_DEBUG=libs` in the
next startup test.

Source review of the applied adapter confirms: register discovery callback
before SDK Init; the detection callback copies only handle, device type and
the fixed 16-byte SN into the bounded queue; start the metadata worker only
after successful Init; issue one size-aware query per handle; copy the exact
callback response length before parsing; retain callback contexts until
SDK Uninit has drained SDK I/O workers; and close/discard the queue and join
the metadata worker before Uninit. The query registry is diagnostic only.

The no-device startup/SIGINT test remains the next gate. It must confirm that
an idle queue consumer wakes and joins on shutdown and that SDK Uninit
returns without hanging. No physical-device discovery/query, ARM64/Orin
runtime, session-epoch proof, or sample-admission authority is established.
`sample_admission_allowed` remains false.


## verify6 runtime attempt findings

The user ran the verify6 driver launch with the isolated SDK prefix in
LD_LIBRARY_PATH and LD_DEBUG=libs. The process log confirmed that the
patched liblivox_lidar_sdk_shared.so under
livox_sdk2_install_prefix_20261228/lib was actually initialized by the
dynamic loader.

The SDK then printed bind failed, followed by driver SDK-init failure.
The installed MID360 config uses 192.168.1.5 for its host-side addresses.
The pinned SDK's Linux util::CreateSocket() uses a non-empty netif
argument as the local address passed to bind(). If that IP is absent from
the VM, it will fail to bind; if present, a conflicting UDP port must be
considered. No errno or specific address/port was captured, so inspect
ip -4 -o addr show, ip route get 192.168.1.5, and listening UDP sockets
or trace bind() before asserting the cause.

The failed SDK Init means the post-init metadata worker did not start. It is
therefore not evidence for idle discovery-queue shutdown.

Ctrl+C did not stop the driver cleanly: ROS launch escalated from SIGINT to
SIGTERM and then SIGKILL. This reproduces the previously identified
poll-thread shutdown risk. Lds::RequestExit() only sets the exit flag,
while Semaphore::Wait() blocks until its count is positive; the driver
destructor joins both poll threads. Add a shutdown-aware wake/close protocol
to the actual driver semaphore and test it before claiming a clean exit.
Also audit partial SDK Init cleanup when socket/channel creation fails.

The loader path is verified; SDK startup, discovery/query worker runtime,
SDK Uninit, and clean driver shutdown remain unverified.

## Third-stage shutdown fix staged; runtime failure details

The repository now contains a third-stage pinned-driver overlay that
connects the already-tested closeable-semaphore semantics to the actual
Livox driver. It changes the driver's Semaphore API and implementation,
makes Lds::RequestExit atomically set the exit state and close both poll
semaphores, and makes both Lddc poll paths return on a closed wait. It also
tracks SDK Init success independently so a later driver setup failure can
still run the query-worker stop and SDK Uninit sequence.

The new CTest target compiles the exact pinned driver's semaphore.cpp, not
a helper reimplementation. It covers counting and terminal Close behavior
with multiple waiters. The target is included only when the standalone probe
is configured with ROBODOG_DRIVER_ROOT. The third-stage overlay and its
integration test are committed but remain VM-unverified; expected CTest
count becomes eight after application.

This change does not fix the SDK's internal partial-initialization rollback
when LivoxLidarSdkInit returns false. The recent runtime attempt failed at
SDK bind before the discovery/query worker was started, so its SIGINT test
does not validate worker shutdown. A separate SDK cleanup audit is required
if bind/channel creation fails after some SDK threads have already started.



## verify6 third-stage shutdown compile and bind diagnosis

The user applied the third-stage shutdown overlay to verify6. The script
passed (SHUTDOWN_OVERLAY_RC=0), the CRLF-aware diff check passed, and the
pinned driver built under ROS 2 Jazzy (SHUTDOWN_DRIVER_BUILD_RC=0).
The standalone ASan/UBSan suite configured and built with
ROBODOG_DRIVER_ROOT pointing at verify6, discovered eight CTests, and
passed every test 20 consecutive times (160/160). The eighth test compiles
the actual pinned driver src/comm/semaphore.cpp and covers close/wakeup
and terminal semantics. This does not yet exercise the complete
DriverNode destructor and poll-thread join at runtime.

The VM address evidence is now explicit: ens33 owns
192.168.255.128/24, but the installed MID360 config sets host-side bind
addresses to 192.168.1.5. ip route get 192.168.1.5 shows the address is
routed via 192.168.255.2 with source 192.168.255.128; that does not make
.5 a local bindable address. The checked SDK UDP port set had no matching
listeners. The likely host-address bind failure remains to be confirmed by
tracing the actual bind call, because CreateDetectionChannel first attempts
a socket bound to 255.255.255.255 for broadcast before binding the
configured host address. Capture sockaddr and errno using strace, then
select the test-only config change from that evidence.

No-device SDK Init still failed in the supplied runtime attempt, so the
metadata worker never started. The process required SIGKILL after SIGINT
and SIGTERM timeouts. The SDK library loader path is confirmed, but clean
driver shutdown remains unverified. Also review the SDK's partial Init
failure rollback: the external Uninit API returns immediately while the
global initialized flag is false, so a failed Init cannot automatically be
cleaned through ordinary Uninit unless the SDK explicitly tracks and rolls
back partial resources.

The driver launch files are installed under launch_ROS2. No physical
MID-360 or actual discovery/query evidence was produced.



### Linux bind semantics and likely failing socket

The SDK's detection channel first binds a socket using
255.255.255.255, then binds its detection socket using the configured host
IP. Linux ip(7) specifies that INADDR_BROADCAST has the same bind(2) effect
as INADDR_ANY. Therefore, the absence of 255.255.255.255 from the VM's
interface list does not by itself explain the failure. The configured
192.168.1.5 address is absent from the VM (ens33 is 192.168.255.128/24),
making the second bind the leading hypothesis for EADDRNOTAVAIL. A strace
bind trace remains the definitive check.


## verify6 GDB result: logger static-destruction ABI diagnosis (2026-12-28)

GDB caught SIGSEGV after SDK Uninit returned and after the Lddc/Lds
destruction messages. The main thread was in `__run_exit_handlers`, not
in either point-cloud/IMU poll thread. The stack passes through fmt v9,
spdlog `log_msg_buffer`, circular queue, backtracer, logger, and the SDK
global `std::shared_ptr<spdlog::logger>` destructor. GDB also shows the
system `libspdlog.so.1.12` and `libfmt.so.9` loaded in the process.

At SDK pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`,
`sdk_core/CMakeLists.txt` selects `../3rdparty/spdlog` as a private
include directory and bundled `version.h` declares spdlog 1.3.1. This
strongly matches upstream Livox-SDK2 issue #44: the SDK logger is compiled
with bundled spdlog headers while ROS 2 loads the system spdlog library.
This is a stronger explanation than a driver semaphore or Lds object
destructor failure.

Also avoid the separate registry hazard described in upstream issue #122:
the current SDK `UninitLogger()` calls `spdlog::drop_all()`, which can
remove unrelated application loggers.

Added `tools/apply_sdk_spdlog_abi_overlay.py` and
`tests/sdk_logger_abi_test.cpp`. The overlay is for a fresh exact-pin SDK
checkout after patches 0001-0003. It selects system spdlog headers/library,
links both SDK library variants to `spdlog::spdlog`, makes the SDK logger
private/unregistered, and flushes/resets only that logger on Uninit. Its
CTest checks repeat init/uninit and application-default-logger preservation.

Not yet applied, compiled, installed, or runtime-verified. Keep clean3 and
verify6 unchanged; use a fresh SDK workspace and install prefix, rebuild the
pinned driver, then repeat no-device SIGINT under GDB. Require clean process
exit (RC=0) and no static-destruction SIGSEGV. SDK partial-Init rollback
remains a separate issue.


## verify6 no-device SIGINT clean-exit pass with system spdlog SDK (2026-12-28)

A fresh SDK checkout at pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`
received patches 0001-0003 and the system-spdlog ABI overlay. The SDK Release
build passed; seven CTests passed under repeat-until-fail 20
(140 successful executions); install completed. CMakeCache selected the
Ubuntu system spdlog package. The installed SDK shared library has NEEDED
entries for `libspdlog.so.1.12` and `libfmt.so.9`, both resolved by
`ldd` to the system libraries.

The user ran the verify6 driver under GDB using the new SDK install prefix
and VM-local no-device config. SDK Init succeeded, SIGINT was delivered,
SDK Uninit returned, Lddc/Lds destruction completed, and GDB reported the
inferior exited normally. No logger static-destructor SIGSEGV occurred.
This is a full host-side no-device ROS 2 clean-exit pass; no physical
MID-360 discovery/data test is implied.

### Follow-up source finding: ThreadBase no-worker join edge

Reviewing Patch 0002 failed-Init cleanup found that
`ThreadBase::Join()` accesses `thread_->joinable()` in its else branch
even when `thread_ == nullptr`. During partial DeviceManager IOThread
creation, cleanup may call `IOThread::StopAndJoin()` for an allocated
thread object whose Init failed before Start created its worker. This
boundary is not covered by the existing successful IOThread shutdown test.

Added `tools/apply_sdk_init_failure_rollback_overlay.py` with two new
tests: an actual IOThread no-worker/initialized-but-not-started teardown
test, and an SDK public-API Init rollback test that chooses an unassigned
test-net IPv4 address, forces DeviceManager to fail after creating I/O
threads and the broadcast socket, and repeats the failing Init twice in
one process. The overlay makes ThreadBase::Join null-safe. These files are
not yet applied or verified. Keep the successful spdlog-ABI build and
existing verify6 directory unchanged; use a fresh SDK checkout/install.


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


### verify7 Driver build stopped before compilation (2026-12-28)

The four source overlays applied to the pinned Driver checkout, but direct
colcon configuration failed because the ROS 2 manifest had not been staged:
the upstream checkout provides `package_ROS2.xml`, and CMake/ament expects
the generated root `package.xml`. The missing-manifest error also caused
the rosidl interface-group complaint. The build command additionally needs
`ROS_EDITION=ROS2` and `DISTRO_ROS=jazzy`; the upstream Jazzy build script
copies `launch_ROS2/` to `launch/` before colcon.

Do not invoke upstream `build.sh jazzy` blindly: it removes workspace
build/devel/install directories. Manually stage the ROS 2 manifest and launch
directory and use an explicit isolated colcon command instead. Plain
`git diff --check` reports preserved CRLF as trailing whitespace; use the
CRLF-aware `core.whitespace=...cr-at-eol` check employed by the overlays.

No Driver shared library, node executable, installed config, or runtime GDB
log was produced by verify7. No successful-Init/Uninit or hardware evidence
is established. Continue in a new verify8 workspace, leaving verify7
unchanged.


## Driver verify8 successful no-device Init/Uninit runtime evidence (2026-12-29)

### Build and provenance

- Workspace: `~/workspace/livox_driver2_m1_success_runtime_verify8_20261228` (kept separate from the failed verify7 attempt).
- Livox ROS Driver2 source pin: `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`.
- Four overlays applied in required order: sample association, SDK discovery/query, shutdown, lifecycle diagnostics. ROS 2 staging was completed manually by copying `package_ROS2.xml` to `package.xml` and `launch_ROS2/` to `launch/`; CRLF-aware diff check passed.
- `colcon build` completed for `livox_ros_driver2` against the separately installed SDK prefix `~/workspace/livox_sdk2_init_rollback_verify2_20261228/install`. Installed Driver library, node and MID360 config were present. CMakeCache selected that SDK include/library prefix and ROS2/Jazzy. Only a non-fatal PCL CMP0144 developer warning was reported.

### No-device configuration and dynamic loader

- Runtime config copy: `verify8/runtime_no_device/MID360_config.json`. The four non-empty `MID360.host_net_info` IP fields were set to the VM's assigned source IP `192.168.255.128`; configured LiDAR IP `192.168.1.12`, ports, data types and extrinsics were retained. The installed source config was not modified.
- The node was run directly with explicit `user_config_path`, ROS_DOMAIN_ID=96, and `LD_LIBRARY_PATH` placing the verify2 SDK install and verify8 Driver library directories first. `ldd` resolved `liblivox_lidar_sdk_shared.so` to the intended verify2 install; `libspdlog.so.1.12` and `libfmt.so.9` resolved to system libraries. No RPATH/RUNPATH was embedded, so the explicit loader path is material to this result.
- This config validates local socket binding in the VM; it is not a recommended physical robot/LiDAR network configuration.

### Successful Init and graceful shutdown

- Normal runtime output showed Driver version 1.2.6, raw-LiDAR data source, the explicit runtime config path, successful config parse, discovery callback registration, SDK Init success, metadata query worker start, and `Init lds lidar success!`.
- Ctrl+C was handled by ROS after GDB was configured to pass SIGINT to the inferior. Shutdown showed point-cloud exit request, metadata worker stopped, first stop/join diagnostic `joined=true`, second idempotent stop diagnostic `joined=false`, SDK `Deinit completely!`, and Lddc/Lds destruction.
- GDB observed 23 threads during execution. After SIGINT pass-through, all ROS executor/signal, FastDDS UDP/SHM, SDK IO/detection, Driver point-cloud/IMU poller, metadata worker and support threads exited. The inferior exited normally; `info threads` returned `No threads.` This is direct successful-Init/normal-Uninit runtime evidence for the VM no-device path, not merely the earlier SDK failed-Init rollback path.
- The `joined=false` line occurs on the second stop call after the worker has already been joined; paired with the first `joined=true` and complete thread exit, it is consistent with idempotent repeated stop and is not evidence of a failed join.
- GDB's debuginfod source-download warning occurred while fetching external debug source and did not correspond to an inferior fault. No signal crash or non-normal inferior exit was observed.

### Scope and safety limits

- Verified: x86-64 Ubuntu 24.04 VM Driver build; intended SDK shared library loaded; successful SDK Init; metadata worker startup; graceful SIGINT shutdown; Driver poller/worker joins; SDK Deinit; object destruction; normal process exit; no remaining GDB threads.
- Not verified: actual MID-360 discovery, device-directed metadata query, point-cloud/IMU packet flow, physical network behavior, ARM64/Jetson Orin build or runtime, physical robot integration, or Nav2 motion. The SDK discovery loop can send UDP broadcast discovery traffic on port 56000. An empty metadata queue and successful worker startup do not prove a physical device was discovered.
- Preserve `sample_admission_allowed=false`, Point-LIO OutputGate Closed, no automatic reset/re-arm, and no Nav2 motion. Do not treat this VM result as target-hardware safety or performance evidence.


## Registry ownership and sample-observation regression guard (2026-12-29)

- Re-audited the pinned Driver inheritance path: `LdsLidar final : public Lds`. The SDK discovery/query adapter's `BeginMetadataQuery`, `CompleteMetadataQuery`, and `FailMetadataQuery` wrappers are implemented on `Lds` and operate on the same base-class `metadata_registry_` used by `Lds::CaptureSampleAssociation()`. Therefore the source does not contain two independent metadata registries for query completion and point/IMU sample capture; the suspected split-registry issue is not present.
- The sample-association overlay adds `DeviceMetadataRegistry::observe_device(handle)` to the driver-local helper copy. Its implementation only obtains the map entry and assigns `snapshot.handle`; it does not clear or overwrite `QueryPending`, `MetadataValidated`, or `Faulted` metadata. `CaptureSampleAssociation()` calls it before taking a registry snapshot, so repeated sample observations should preserve query state.
- Added a focused regression group to `tests/test_driver_queue_association.cpp`: create an Unknown entry by observation, begin a MID-360 metadata query, observe the same handle again, and assert the pending generation/expected serial survive and are captured by the tracker; then fail that generation, observe again, and assert Faulted state/detail remain visible in the next association. The test also checks monotonically advancing per-handle ingress sequence and that admission remains false. Commit: `50c71cbb61a4232323031c9058654bf266f05075`.
- This is a source/test addition only; the new regression group has **not yet been compiled or run in the VM**. It is part of the optional pinned-driver queue association CTest target and requires a fresh exact-pin driver checkout with the sample-association overlay applied, plus `ROBODOG_DRIVER_ROOT` pointing to that overlaid checkout. Existing verify8 runtime evidence is unchanged and does not include this new test.
- Current integration scope: association is captured at point/IMU ingress and copied through the Driver's internal queues. No companion ROS message/topic has yet been implemented, so downstream Point-LIO cannot currently consume these association fields through a public ROS interface. Keep this explicitly separate from the internal queue-retention result.
- Next gate: run the updated pinned-driver queue association target in a new isolated verification directory (normal and ASan/UBSan if practical), then decide the companion ROS message contract and timestamp/ordering semantics before implementing any public diagnostic topic. Do not change sample admission behavior: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no reset/re-arm; no Nav2 motion.


## Sample-observation regression verification result (2026-12-29)

- Fresh workspace `livox_driver2_m1_registry_observe_verify1_20261229`; exact Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`; base sample-association overlay applied successfully; CRLF-aware diff check clean.
- Sanitizer-enabled Debug configuration succeeded and the pinned-driver queue-association target compiled/linked. Its CTest passed once and then 20 consecutive times with `--repeat until-fail:20`.
- The new `TestObserveDevicePreservesQueryStateAcrossSampleIngress` therefore has direct VM execution evidence: QueryPending generation and expected serial survive repeated sample-side observation; the tracker captures QueryPending; Faulted state and error detail survive later observation; ingress sequence advances; admission remains false.
- The all-target build stopped at the separate `test_driver_shutdown_semaphore.cpp` target because it assumes bool-returning `Semaphore::Wait()` and `Semaphore::Close()`, while this verification applies only the base sample-association overlay to the pinned upstream source, whose semaphore API has void-returning `Wait()` and no `Close()`. The queue-association target itself built and passed. CTest's other missing executables are consequences of the interrupted all-target build; no full-suite pass is claimed.
- Scope remains internal Driver point/IMU queue propagation only. No companion ROS association message/topic exists yet. No physical MID-360, ARM64/Orin, Point-LIO downstream consumption, or motion validation. Keep `sample_admission_allowed=false`, Point-LIO OutputGate Closed, no reset/re-arm, and no Nav2 motion.


## Standalone CMake shutdown-test overlay dependency correction (2026-12-29)

The standalone project previously added the pinned-driver shutdown-semaphore test whenever `ROBODOG_DRIVER_ROOT` was set, even when that checkout had only the base sample-association overlay. The shutdown test is specifically written against the terminal-close Semaphore API added by `apply_driver_shutdown_overlay.py`; compiling it against the unmodified upstream Semaphore API caused the unrelated all-target build failure seen in verify1.

CMake now inspects the pinned Driver semaphore header/source. It registers the shutdown test only when bool-returning `Semaphore::Wait()` and `Semaphore::Close()` declarations and definitions are all present. A base-only overlay emits an explicit skip status; a partial shutdown API fails at configure time. This change is source-only and still requires VM verification. Commit: `bbef2d326cfe9717a6054e153be5999692ffa78f`.

## Per-sample ROS companion contract and registry-observation verification (2026-12-29)

### Registry observation regression result

The pinned Driver checkout at
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`, with only
`apply_driver_sample_association_overlay.py` applied, was verified in the
fresh workspace
`livox_driver2_m1_registry_observe_verify2_20261229`.

- Debug + AddressSanitizer configure and all registered target builds passed.
- Seven CTest targets were discovered.
- The full suite passed with `--repeat until-fail:20`: 7/7 tests, 140
  successful executions, no failures in the supplied output.
- The pinned-driver association target includes a regression asserting that
  repeated `observe_device()` calls do not erase QueryPending or Faulted
  metadata state, request generation, expected serial, or failure detail.
- CRLF-aware `git diff --check` passed.

The first fresh workspace, verify1, had an all-target build failure because the
shutdown semaphore integration test was registered without the shutdown
overlay. Its focused pinned-driver association test did pass once and 20
repeated executions. The CMake test-registration guard was corrected; verify2
is the authoritative full-suite result. This is synthetic host-side evidence
on Ubuntu 24.04 x86-64, not physical sensor, ARM64/Orin, or robot evidence.

### ROS companion association contract

A design-only contract is now recorded in
`DRIVER_ASSOCIATION_ROS_CONTRACT.md`. The proposed ROS 2
`SampleAssociation` interface mirrors the exact associated data header and
contains SDK handle, metadata request generation, process-local ingress
sequence, stable metadata-state wire constants, serial/powerup/time-sync
diagnostics, metadata_validated, and the permanently false
sample_admission_allowed field.

The join key is `(handle, ingress_sequence)`; timestamp is not sufficient.
One companion record is proposed per successfully published point-cloud
storage packet and per IMU sample, on parallel lidar/IMU association topics.
The metadata snapshot must be copied from the same dequeued sample record,
not recaptured during ROS publication. Separate DDS publications are not
atomic, so consumers need bounded pairing caches and fail-closed behavior.

This is not yet an implementation: no ROS interface or publisher has been
added, and no Point-LIO consumer exists. The exact per-sample ingress sequence
remains a process-local ordering aid, not a reboot epoch or trusted session
token. `sample_admission_allowed` remains false; Point-LIO OutputGate remains
Closed; no reset/re-arm or Nav2 motion is authorized.


## ROS 2 per-sample association overlay source added (2026-12-29)

Added
`navigation/livox_session_probe/tools/apply_driver_ros_association_overlay.py`
for Driver pin
`13eb05e4e6dd7a765b934d0c5fd6236676a57b49`. The script is composable after
the base sample-association overlay and checks that point/IMU association
fields are already present and copied through their respective internal
queues. For full lifecycle verification, apply the existing SDK discovery,
shutdown, and lifecycle-diagnostics overlays, then this ROS association
overlay last.

Source changes authored by the overlay:

- Add `msg/SampleAssociation.msg` with exact data `std_msgs/Header`, SDK
  handle, metadata request generation, per-handle ingress sequence, stable
  metadata-state constants, diagnostic serial/powerup/time-sync fields,
  metadata validation flag, and permanently false sample-admission flag.
- Register the interface in the existing ROS 2
  `rosidl_generate_interfaces` call and include its generated C++ header.
- Add ROS 2-only companion publishers for global and multi-topic point-cloud
  and IMU paths, with `_association` suffixes. Existing data topic names,
  payload types, and ROS 1 branches are not intentionally changed.
- Construct each companion from the same dequeued `StoragePacket` or
  `ImuData` association and copy the exact associated data message Header.
- Validate the association against the queued sample handle, require a
  nonzero ingress sequence, require state/validation consistency and nonzero
  query generation for QueryPending/MetadataValidated, and reject
  `sample_admission_allowed=true`. Ensure the companion publisher exists
  before publishing the data, then publish the companion immediately after.

Commits for the overlay source and incremental hardening:
`0f30a43`, `4b9e6d7`, `286772c`, `9073a0d`, `2cb191a`.

**No verification claim:** the overlay has not yet been applied to a fresh
pinned Driver checkout, compiled, linted, or runtime-tested. The successful
verify8 build and no-device GDB lifecycle run used four earlier overlays and
did not include this new ROS association overlay. A fresh verify workspace is
required. The standalone association core's 7-test/20-repeat result also
does not test ROS message generation or publisher behavior.

Remaining tests include a fresh ROS 2 Jazzy Driver build, generated interface
inspection, full registered CTest/lint result, no-device Init/Uninit
regression, and deterministic checks for one companion per successfully
published data sample, exact Header mirroring, state mapping, field copying,
drop/empty paths, and multi-topic names. No actual MID-360, Point-LIO
subscriber, ARM64/Orin, or physical robot evidence exists.

Safety remains: `sample_admission_allowed=false`, Point-LIO OutputGate
Closed, no reset/re-arm, and no Nav2 motion.


## verify9 first application attempt: preflight anchor mismatch (2026-12-29)

The exact pinned checkout and first four overlays were successful. The ROS
association overlay then stopped in its preflight before modifying ROS
publisher files: it expected `storage_packet->association = association;`
instead of the base overlay's actual queue push and pop assignments. Corrected
preflight now requires both
`queue->storage_packet[wr_idx].association = association;` and
`storage_packet->association = queue->storage_packet[rd_idx].association;`
(commit `adaa448`). The user's output confirms no SampleAssociation.msg was
created and no build/test was run. This is an overlay-script precondition bug,
not a regression in the base queue propagation implementation.


## verify9 second attempt: duplicate publish-block anchors (2026-12-29)

A later fifth-overlay run passed preflight and partially modified verify9 before stopping at the PointCloud2 fail-closed publication edit. The same generic publish-block anchor occurs once in the PointCloud2 function and once in the CustomMsg function. The overlay now uses typed publisher declarations as function-local context, so the two paths receive their respective exact data headers (`cloud.header` and `livox_msg.header`) rather than broadening the expected match count. Source commits: `87c9da8`, `c4f7481`. This script correction is not yet user-executed or build-verified. Preserve the partially modified verify9 checkout, pull latest nav, run `python3 -m py_compile`, then rerun only the ROS association overlay. No ROSIDL/build/CTest/runtime or real-device evidence is claimed.


## IMU ROS association publisher isolation correction (2026-12-29)

Source review confirmed the generated interface namespace: package/project `livox_ros_driver2` produces `livox_ros_driver2::msg::SampleAssociation`; `livox_interfaces2` is only the rosidl CMake target name.

The first ROS association overlay placed IMU association-publisher creation and validation before the output destination branch. This caused the ROS 2 rosbag path to depend on a companion ROS publisher and diagnostic association even though rosbag output does not publish the companion topic. The overlay source now scopes the companion publisher lookup and association validation inside `kOutputToRos`; the ROS 2 rosbag branch does not require either. The normal ROS path checks both publishers and validates the sample before publishing data, then publishes the matching companion. ROS 1 behavior is preserved, with a null-publisher guard.

This is source-only and awaits a fresh exact-pin application/build. The partially applied verify9 workspace is preserved and must not be used to claim the corrected behavior. Verify the corrected overlay in a new workspace, including ROSIDL generation, build, bag-path static checks, and deterministic publisher-path tests. DDS pair delivery remains non-atomic; Point-LIO admission remains disabled.


## verify11 Jazzy CMake generation failure and source correction (2026-12-29)

The fresh ROS 2 Jazzy build configured dependencies and generated build-system inputs, then failed during CMake generation because LIVOX_INTERFACES_INCLUDE_DIRECTORIES was NOTFOUND. In the pinned upstream Driver CMake, Jazzy/Humble obtains and links the C++ typesupport target but does not assign this legacy variable; only the non-Jazzy branch obtains it with get_target_property(). The variable is still referenced unconditionally in target_include_directories(). The ROS association overlay now sets the legacy variable to an empty string in the Jazzy/Humble branch, relying on the linked typesupport target to propagate generated include directories. This correction has not yet been applied or built in the VM. The PCL CMP0144 message is a non-fatal developer warning. The displayed colcon exit status 0 was captured after an echo, so the actual colcon result is failure (0 packages finished, 1 failed).

## verify13 ROS 2 Jazzy build and lint baseline (2026-12-29)

The fresh exact-pin workspace `livox_driver2_m1_ros_assoc_verify13_20261229`
applied all five overlays in the required order and staged the ROS2 package
manifest/launch directory. The Release ROS 2 Jazzy build succeeded with an
actual colcon exit status of zero when configured with `-DDISTRO_ROS=jazzy`.
Generated SampleAssociation C/C++ headers and typesupport artifacts were
present in build/install output.

The package registered eight CTest lint targets. `cppcheck` and `pep257`
passed. Six failed: `copyright`, `cpplint`, `flake8`, `lint_cmake`,
`uncrustify`, and `xmllint`. The XML validator pinpointed a genuine
package-format-3 ordering error: `member_of_group` preceded later `depend`
elements in `package_ROS2.xml`. The copyright test also reported the seven
newly copied `src/robodog_livox_session` C++ files as missing copyright
notices. The overlay is being hardened to repair the manifest ordering and
stamp those seven project-owned files with MIT SPDX headers.

Remaining lint output is dominated by pinned upstream RapidJSON headers,
pre-existing launch scripts, and upstream CMake formatting; uncrustify also
aborts while parsing vendored RapidJSON. Do not reformat or rewrite those
third-party files as part of this association integration. No ROS runtime
publisher test, no-device lifecycle test, real MID-360, ARM64/Orin, or
Point-LIO consumer validation is established by this build. Admission remains
disabled and Point-LIO OutputGate remains Closed.


## verify15 ROS 2 Jazzy build and CTest results (2026-12-29)

The fresh exact-pin verify15 workspace applied all five overlays successfully; the ROS association overlay was re-applied a second time with exit status zero. ROS 2 staging completed, package-format-3 manifest ordering passed the explicit XML check, the seven project-owned C++ files received copyright/SPDX headers, and the CRLF-aware diff check passed.

The Release ROS 2 Jazzy driver build and install succeeded (DRIVER_BUILD_RC=0, one package finished) with -DDISTRO_ROS=jazzy. The driver node, shared library, generated SampleAssociation header, and generated ROSIDL C/C++ and typesupport artifacts were present. The only build warning was the non-fatal PCL FindFLANN CMP0144 developer warning.

CTest registered eight lint targets: cppcheck, pep257, and xmllint passed; copyright, cpplint, flake8, lint_cmake, and uncrustify failed (3/8 pass, 5/8 fail, CTest exit 8). The earlier manifest ordering defect is therefore resolved. Copyright now recognizes the seven project-owned files' copyright notices but still reports their SPDX-only license as unknown; the upstream checkout also lacks CONTRIBUTING.md and LICENSE and has unrelated upstream copyright findings. Flake8 examined only the 14 copied ROS launch scripts and reported 308 pre-existing style/import findings. Cpplint reports extensive pre-existing Driver/RapidJSON findings and also identifies include-order issues in the new project-owned headers plus style warnings in touched integration files; these need a narrow changed-code audit. lint_cmake reports ten existing CMake formatting/readability findings. Uncrustify aborts while parsing vendored RapidJSON before completing the broader source scan.

Do not bulk-format or rewrite upstream RapidJSON, launch scripts, or CMake solely to make the aggregate lint suite green. No no-device runtime, SIGINT teardown, real MID-360, ARM64/Orin, or Point-LIO consumer evidence is established. Admission remains disabled and Point-LIO OutputGate remains Closed.


## verify15 targeted project-owned lint diagnosis and hygiene correction (2026-12-29)

The user's targeted check of the seven copied `src/robodog_livox_session` files found that Jazzy `ament_copyright` recognizes the copyright holder but reports `license=<unknown>` for the SPDX-only MIT header. The installed Jazzy license list includes `mit`; the overlay now delegates header generation to `ament_copyright --add-missing "RobDog Navigation Project contributors" mit` so it emits the distro-recognized MIT template rather than relying on SPDX-only recognition. This is based on the actual targeted tool output; the updated header still needs verification.

Targeted cpplint found ten include-order errors in `device_metadata_registry.hpp` and `sample_association.hpp`; project headers have been moved after the standard C++ headers in the canonical source copies. Targeted uncrustify showed formatting divergence in all seven project-owned files. The ROS association overlay now runs `ament_uncrustify --reformat` on exactly those seven files after copying them into the pinned Driver checkout. It does not reformat upstream Driver or RapidJSON sources. All five overlay scripts passed `py_compile` in the user's targeted check.

These source corrections are not yet verified by a fresh overlay application, targeted lint, build, or CTest. The 308 upstream launch flake8 findings, upstream lint_cmake findings, and third-party RapidJSON failures remain separate baseline issues and are not addressed here. No runtime or hardware evidence is added; admission remains false and Point-LIO OutputGate Closed.


## verify16 hygiene overlay correction (2026-12-29)

The fresh verify16 run confirmed the seven owned C++ files pass ament_copyright, cpplint, and uncrustify after the initial overlay has rewritten them. It exposed two overlay postcondition defects: ament_uncrustify --reformat returns nonzero when it reports and fixes formatting differences, and ament_copyright --add-missing emits the canonical MIT license text rather than retaining the previous SPDX line. The overlay now treats the formatter's reformat status as diagnostic and runs a separate check-mode invocation as the authoritative result; its copyright postcondition checks the canonical MIT permission and warranty text plus the copyright holder. The fix is committed as 3f34386. It remains unverified until a new clean checkout runs both first and repeated overlay successfully. verify16 is preserved; no build/runtime/hardware evidence is claimed.


## verify18 overlay and project-owned source hygiene gates (2026-12-29)

A fresh exact-pin verify18 checkout successfully compiled all five overlay scripts, applied all five overlays, and reapplied the ROS association overlay with exit status zero. The first ROS association overlay run generated the Jazzy-recognized MIT headers and formatted only the seven project-owned C++ files; the subsequent check-mode formatter and repeated overlay run found no divergence. ROS2 staging completed. Targeted ament_copyright, ament_cpplint, and ament_uncrustify all passed for the seven owned files. The format-3 package manifest dependency/member_of_group/export ordering check and CRLF-aware diff check also passed. This closes the overlay application and owned-source hygiene gate. ROS 2 Jazzy Release build and full CTest have not yet been run in verify18; use -DDISTRO_ROS=jazzy. No runtime or hardware evidence is added. sample_admission_allowed remains false and Point-LIO OutputGate remains Closed.
