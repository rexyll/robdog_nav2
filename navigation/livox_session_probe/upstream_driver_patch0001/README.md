# Livox ROS Driver 2 queue/shutdown overlay — patch 0001

Pinned upstream: `Livox-SDK/livox_ros_driver2` commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`.

Candidate overlay for internal point-cloud queue synchronization, sample identity preservation, storage-ingress shutdown barrier and poll-thread wakeup. No ROS message or SDK API changes.

Copy the corresponding `src/...` files from this directory over a fresh checkout at exactly the pinned commit. Never apply to either existing user driver checkout.

## Standalone primitive tests

From the main `robdog_nav2` checkout, after creating the fresh upstream clone at `$VERIFY/src/livox_ros_driver2` and copying the overlay files:

```bash
OVERLAY="$PWD/navigation/livox_session_probe/upstream_driver_patch0001"
TEST_BUILD=/tmp/livox_driver2_patch0001_tests
cmake -S "$OVERLAY" -B "$TEST_BUILD" \
  -DLIVOX_DRIVER_OVERLAY_ROOT="$OVERLAY" \
  -DLIVOX_DRIVER_SOURCE_ROOT="$VERIFY/src/livox_ros_driver2"
cmake --build "$TEST_BUILD" --parallel 2
ctest --test-dir "$TEST_BUILD" --output-on-failure
```

This compiles the actual overlaid `ldq.cpp` and `semaphore.cpp` against the pinned checkout's unchanged dependency headers. The tests cover metadata identity retention, full/empty/wraparound behavior, four concurrent producers plus a consumer (10,000 samples), and close waking six blocked waiters. These are primitive-level tests, not full ROS2 package or SDK shutdown tests.

Changes:
- Mutex protects queue allocation/reset/enqueue/dequeue/index observations; QueuePop copies all fields and advances atomically.
- Preserve `lidar_type` and `handle`; reject malformed packets and queue overflow atomically.
- Value-initialize LidarDevice array and queue state.
- Closeable binary semaphore; Wait returns false on close; close wakes all poll waiters.
- RequestExit serializes with Storage* and public PushLidarData, rejects later ingress, then closes both poll semaphores.

Limitations:
- Does not prove SDK callback drain or callback lifetime safety during LivoxLidarSdkUninit.
- Does not add session metadata or ROS2 envelope messages.
- QueuePrePop + QueuePopUpdate remain for compatibility but the pair is not atomic; use QueuePop.
- Not yet built or stress-tested against the pinned ROS2 driver. Treat as candidate pending isolated VM validation.
