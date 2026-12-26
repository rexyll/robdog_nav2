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

## Important SDK callback boundary limitation

The public SDK2 v1.3.1 query callback provides a response pointer but no
explicit response byte length. A source audit found that the length is not
actually lost inside the SDK: DeviceManager::OnData receives the UDP datagram
length; SdkProtocol::ParsePacket validates the packet against that datagram
and sets CommPacket::data_len; GeneralCommandHandler::Handler retains that
length in the parsed ACK packet, but its current CommandCallback interface
invokes the application callback with only status, handle, and data pointer.
Thus a safe SDK integration is feasible only by adding a size-aware callback
path (or equivalent SDK-internal bridge) that forwards the already validated
CommPacket::data_len alongside the response pointer. Do not infer the length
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
```

Tests use synthetic byte fixtures only. They do not validate a physical MID-360,
firmware behavior, SDK callback lifetime, packet-to-query association, or
LiDAR/IMU common-session provenance.
