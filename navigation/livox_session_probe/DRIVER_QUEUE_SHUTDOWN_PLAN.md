# Livox ROS2 driver queue and shutdown integration plan

Target upstream repository: `Livox-SDK/livox_ros_driver2`

Pinned base: `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`

This is an implementation plan, **not an apply-ready patch**. The upstream driver has not been modified or built. Keep both existing driver checkouts untouched; implementation must happen in a new clean clone.

## Confirmed source findings

1. `QueuePushAny()` copies point time/count/data into `StoragePacket` but drops `PointPacket::handle` and `lidar_type`.
2. `QueuePrePop()` does not restore those fields.
3. ROS2 `InitCustomMsg()` reads handle from the current device index rather than from the queued packet.
4. The point-cloud queue uses `volatile` indices without mutex/atomic synchronization.
5. `Semaphore::Wait()` can block indefinitely. `Lds::RequestExit()` sets a flag but does not wake point-cloud or IMU waiters; the driver destructor then joins the poll threads.
6. `LidarDataQueue::storage_packet` is not in-class initialized, although `Lds` construction calls `ResetLds()` and `DeInitQueue()` checks that pointer.

## Queue implementation decision

Use a per-device mutex-protected bounded ring queue, not an SPSC atomic queue. The SDK's callback concurrency guarantee (exactly one point-cloud producer per device handle) has not been established. The generic `MutexRingQueue<T>` in this repository is a test model for the required multi-producer/single-consumer behavior.

Planned changes:

- In `src/comm/comm.h`, initialize `storage_packet=nullptr`, read/write indices, mask, and size; add a queue mutex; remove `volatile` from indices.
- In `src/comm/ldq.cpp`, lock every operation that reads/writes queue indices or slots: init/deinit/reset, push, pre-pop/pop-update, used/full/empty queries.
- Recheck capacity inside `QueuePushAny()` while holding the lock; a separate `QueueIsFull()` check in the caller is not sufficient when multiple producers are possible.
- Copy `PointPacket::handle` and `lidar_type` into `StoragePacket` during push and restore them during pop.
- Prefer making `QueuePop()` perform copy + index advance under one lock. If retaining the split `QueuePrePop()` / `QueuePopUpdate()` API, document and enforce its single-consumer-only use.
- In `Lddc::InitCustomMsg()`, set `lidar_id` from the popped `StoragePacket`, never from the live device array.
- Preserve existing ROS1/ROS2 public message/topic contracts in this first patch.

## Shutdown implementation decision

- Replace the semaphore's unsynchronized `volatile count_` with mutex-protected state.
- Add idempotent `Close()` that sets a terminal closed flag and notifies all waiters.
- Change `Wait()` to return `false` when closed; poll entry points return immediately on false.
- Use binary wake semantics because each poll cycle drains the available queue; repeated producer signals coalesce while a wake is pending.
- Make `Lds::request_exit_` an atomic flag. `RequestExit()` stores true then closes both point-cloud and IMU semaphores.
- Reject ingress after the exit flag is observed.
- Any `Reopen()` is valid only before poll threads start; it is not a live reset mechanism.

This only wakes the poll threads. It does **not** prove that SDK callbacks already in flight have completed. The `LivoxLidarSdkUninit()` callback-drain contract must be established separately, and shutdown stress tests must cover callbacks racing with exit before any ingress-quiesce claim is made.

## Standalone test models added

- `MutexRingQueue<T>`: bounded multi-producer-safe queue model. Its test covers capacity, FIFO wraparound, and eight producers × 5000 samples feeding one consumer with per-producer ordering and payload checks.
- `ShutdownSemaphore`: closeable semaphore model. Tests wait until worker threads have entered `wait()` before signalling/closing; close must wake all six waiters and post-close signals must not reopen it.

CMake registers five total CTest targets. The new queue and semaphore test targets explicitly receive ASan/UBSan compile and link flags because they do not link the parser library.

These tests are model-level tests only; they do not prove the upstream driver patch or SDK callback shutdown behavior.

## Verification sequence once implementation is ready

1. Fresh clone the exact upstream pin; verify clean worktree and HEAD.
2. Apply implementation changes in that clone; run `git diff --check` and source-level review.
3. Build the ROS2 driver against the patched SDK install prefix.
4. Add/run deterministic no-data shutdown test and concurrent point queue tests.
5. Run the standalone five-target normal and ASan/UBSan CTest suites.
6. Stress callbacks concurrent with shutdown; verify SDK uninit callback-drain semantics or retain a conservative process-lifetime barrier.
7. Only then add metadata association capture to both ingress queues and companion ROS2 association messages.

No device epoch is established by this work. `sample_admission_allowed` remains false; no Point-LIO reset/re-arm or output-gate opening is authorized.
