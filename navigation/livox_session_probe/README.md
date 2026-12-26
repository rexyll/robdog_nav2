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
buf_size before computing payload CRC32. ParsePacket also lacks an independent
upper-bound check. The SDK patch must reject an oversized declared packet
before any payload read/CRC operation, and repeat the bound check in
ParsePacket. DeviceManager::OnData passes the actual positive RecvFrom datagram
size, which is the available bound. Only after that check is CommPacket::data_len
safe to forward to a size-aware callback. Do not infer the length
from param_num or sizeof(LivoxLidarDiagInternalInfoResponse). The parser
continues to require the actual payload byte length. Callback memory must be
copied while the callback is active; this core does not retain SDK pointers.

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

The standalone test suite includes parser tests and metadata-registry tests
for borrowed-buffer deep-copy behavior, null/empty/oversized response rejection,
pending/validated/faulted transitions, serial mismatch, wrong device type,
stale async completions, query failure, and the invariant that metadata
validation never enables sample admission.
```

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

**Status:** the earlier patch revision was applied to a fresh isolated checkout at the exact pin (verify13), passed a full normal SDK build, and passed the protocol/callback synthetic CTest (1/1). The same test passed in a separate ASan/UBSan build (1/1, no sanitizer reports). The shared and static libraries both exported `QueryLivoxLidarInternalInfoWithSize` and its internal `CommandImpl` implementation symbol. A subsequent handler-level test was added for General direct ACK and HAP/MID360/MID360s handler `Handle()` ACK/timeout branches using synthetic in-process commands. Review found its CMake target was outside the opt-in `LIVOX_SDK_BUILD_TESTS` block; this has now been corrected so both test targets are opt-in. **The corrected current patch has not yet been applied, compiled, or run in a fresh VM checkout.** The user's Verify14 checkout was created from a stale local patch: it built the SDK and passed only the protocol test (1/1); the handler test source and CTest target were absent, so that run is not handler-level evidence. None of these results validates a physical MID-360, real UDP transport, callback concurrency/reentrancy, or LiDAR/IMU session association. The patch does not modify Point-LIO, the Livox ROS driver, or any output-gate/re-arm behavior.
