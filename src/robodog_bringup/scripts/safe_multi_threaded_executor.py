#!/usr/bin/env python3
"""MultiThreadedExecutor shutdown ordering safe for ROS 2 Jazzy rclpy.

Jazzy rclpy 7.1.x destroys the executor GuardCondition in the base
Executor.shutdown() before MultiThreadedExecutor joins its worker pool.
A worker handler may still call GuardCondition.trigger() while unwinding.
Keep the guard alive until the spin thread has stopped submitting work and
all worker threads have completed, then delegate final entity cleanup to
the base implementation.

This intentionally uses rclpy executor internals and must be re-reviewed if
the supported rclpy implementation changes.
"""

import time

from rclpy.executors import MultiThreadedExecutor


class SafeMultiThreadedExecutor(MultiThreadedExecutor):
    """Drain the worker pool before allowing the base class to destroy its guard."""

    def shutdown(
        self,
        timeout_sec=None,
        *,
        wait_for_threads=True,
    ):
        start = time.monotonic()

        # Request shutdown and wake spin, but do not call the base shutdown yet:
        # the base implementation destroys _guard before the worker pool joins.
        with self._shutdown_lock:
            if not self._is_shutdown:
                self._is_shutdown = True
                self._guard.trigger()

        if timeout_sec is None or timeout_sec < 0.0:
            remaining = None
        else:
            remaining = max(
                0.0,
                timeout_sec - (time.monotonic() - start),
            )

        # No more handlers can be submitted once spin has exited.
        if not self._spin_done.wait(remaining):
            return False

        # ThreadPoolExecutor drains queued and running handlers. Keep _guard
        # valid during this wait because each handler may trigger it on exit.
        self._executor.shutdown(wait=wait_for_threads)

        if not wait_for_threads:
            # The pool has been asked to stop but may still have live workers.
            # A later shutdown(wait_for_threads=True) completes the drain and
            # performs final base-class cleanup.
            return False

        # All worker handlers are now complete; base cleanup can safely
        # destroy the executor guard and clear its node references.
        return super().shutdown(timeout_sec=0.0)
