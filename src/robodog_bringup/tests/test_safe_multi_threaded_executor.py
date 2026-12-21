import threading

import rclpy
from rclpy.node import Node

from safe_multi_threaded_executor import SafeMultiThreadedExecutor


def _run_blocked_timer_shutdown(wait_for_threads):
    rclpy.init(args=None)
    node = Node("safe_executor_shutdown_test")
    executor = SafeMultiThreadedExecutor(num_threads=2)
    executor.add_node(node)

    callback_started = threading.Event()
    release_callback = threading.Event()
    spin_thread = None

    def blocked_callback():
        callback_started.set()
        release_callback.wait(timeout=5.0)

    node.create_timer(0.01, blocked_callback)

    try:
        spin_thread = threading.Thread(target=executor.spin, daemon=True)
        spin_thread.start()
        assert callback_started.wait(timeout=3.0)

        if wait_for_threads:
            shutdown_done = threading.Event()
            shutdown_result = []

            def shutdown_executor():
                shutdown_result.append(executor.shutdown(timeout_sec=3.0))
                shutdown_done.set()

            shutdown_thread = threading.Thread(
                target=shutdown_executor,
                daemon=True,
            )
            shutdown_thread.start()

            # Shutdown must not destroy the guard or return while the
            # callback is still running in a worker.
            assert not shutdown_done.wait(timeout=0.1)
            assert executor._guard is not None
            release_callback.set()

            shutdown_thread.join(timeout=3.0)
            assert not shutdown_thread.is_alive()
            assert shutdown_result == [True]
        else:
            # Nonblocking shutdown requests pool termination but deliberately
            # leaves the guard alive until a later blocking drain.
            assert executor.shutdown(
                timeout_sec=3.0,
                wait_for_threads=False,
            ) is False
            assert executor._guard is not None
            release_callback.set()
            assert executor.shutdown(
                timeout_sec=3.0,
                wait_for_threads=True,
            ) is True

        spin_thread.join(timeout=3.0)
        assert not spin_thread.is_alive()
        assert executor._guard is None
    finally:
        release_callback.set()
        if spin_thread is not None and spin_thread.is_alive():
            if executor._guard is not None:
                executor.shutdown(timeout_sec=None, wait_for_threads=True)
            spin_thread.join(timeout=3.0)
        if executor._guard is not None:
            executor.shutdown(timeout_sec=None, wait_for_threads=True)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def test_blocking_shutdown_drains_worker_before_guard_cleanup():
    _run_blocked_timer_shutdown(wait_for_threads=True)


def test_nonblocking_shutdown_keeps_guard_until_later_drain():
    _run_blocked_timer_shutdown(wait_for_threads=False)
