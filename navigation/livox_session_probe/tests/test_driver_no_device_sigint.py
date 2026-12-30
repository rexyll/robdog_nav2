#!/usr/bin/env python3
"""Run the pinned Livox ROS 2 Driver without a sensor, then verify SIGINT teardown."""
from __future__ import annotations

import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time


STARTUP_MARKER = "Init lds lidar success!"
FORBIDDEN_MARKERS = (
    "terminate called after throwing",
    "Segmentation fault",
    "AddressSanitizer",
    "runtime error:",
    "pure virtual method called",
)


def fail(message: str, log_path: pathlib.Path, process=None) -> int:
    print(f"FAIL: {message}", file=sys.stderr)
    if log_path.exists():
        print("----- Driver output -----", file=sys.stderr)
        print(log_path.read_text(errors="replace"), file=sys.stderr)
        print("----- end Driver output -----", file=sys.stderr)
    if process is not None and process.poll() is None:
        process.kill()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
    return 1


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: test_driver_no_device_sigint.py DRIVER_EXECUTABLE", file=sys.stderr)
        return 2
    executable = pathlib.Path(sys.argv[1]).resolve()
    if not executable.is_file() or not os.access(executable, os.X_OK):
        print(f"Driver executable is not runnable: {executable}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="robodog-livox-no-device-") as temp:
        root = pathlib.Path(temp)
        config = root / "no_device.json"
        log_path = root / "driver.log"
        config.write_text('{"lidar_summary_info":{"lidar_type":0}}\n')
        env = os.environ.copy()
        env["ROS_DOMAIN_ID"] = str(180 + (os.getpid() % 50))
        env["RCUTILS_LOGGING_BUFFERED_STREAM"] = "1"
        env["ROS_LOCALHOST_ONLY"] = "1"

        with log_path.open("w+") as output:
            process = subprocess.Popen(
                [
                    str(executable),
                    "--ros-args",
                    "-p",
                    f"user_config_path:={config}",
                ],
                stdout=output,
                stderr=subprocess.STDOUT,
                env=env,
                start_new_session=True,
            )

            startup_deadline = time.monotonic() + 12.0
            while time.monotonic() < startup_deadline:
                if process.poll() is not None:
                    return fail(
                        f"Driver exited before no-device startup marker (rc={process.returncode})",
                        log_path,
                        process,
                    )
                output.flush()
                if STARTUP_MARKER in log_path.read_text(errors="replace"):
                    break
                time.sleep(0.1)
            else:
                return fail("timed out waiting for no-device Driver startup marker", log_path, process)

            # DriverNode starts both pollers after a 3-second initial delay.
            # Wait beyond that delay so both threads can reach their semaphore waits.
            time.sleep(4.5)
            if process.poll() is not None:
                return fail(
                    f"Driver exited before SIGINT (rc={process.returncode})",
                    log_path,
                    process,
                )

            output.flush()
            before_signal = log_path.read_text(errors="replace")
            if "[robodog-livox] device-discovery callback registered" in before_signal:
                return fail("device discovery unexpectedly started with lidar_type=0", log_path, process)

            process.send_signal(signal.SIGINT)
            try:
                return_code = process.wait(timeout=12.0)
            except subprocess.TimeoutExpired:
                return fail("Driver did not exit within 12 seconds after SIGINT", log_path, process)

            output.flush()
            final_log = log_path.read_text(errors="replace")
            if return_code != 0:
                return fail(f"Driver returned non-zero status after SIGINT: {return_code}", log_path)
            for marker in FORBIDDEN_MARKERS:
                if marker in final_log:
                    return fail(f"abnormal shutdown marker found: {marker}", log_path)
            if "[robodog-livox] device-discovery callback registered" in final_log:
                return fail("device discovery callback was registered despite lidar_type=0", log_path)

            print("PASS: actual Driver executable initialized with lidar_type=0.")
            print("PASS: no Livox SDK/device-discovery initialization was observed.")
            print("PASS: SIGINT completed with exit status 0 within 12 seconds.")
            print("PASS: no crash/termination/sanitizer marker was found in captured output.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
