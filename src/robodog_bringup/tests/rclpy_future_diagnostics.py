#!/usr/bin/env python3
"""Test-only diagnostics for unobserved rclpy Future exceptions."""

import sys
import traceback

from rclpy.task import Future


_ORIGINAL_FUTURE_DEL = Future.__del__


def _diagnostic_future_del(self):
    exception = getattr(self, "_exception", None)
    exception_fetched = getattr(self, "_exception_fetched", True)

    if exception is not None and not exception_fetched:
        print(
            "[rclpy Future diagnostic] Unobserved Future exception traceback:",
            file=sys.stderr,
        )
        traceback.print_exception(
            type(exception),
            exception,
            exception.__traceback__,
            file=sys.stderr,
        )

    _ORIGINAL_FUTURE_DEL(self)


def install_rclpy_future_exception_traceback():
    """Print the original traceback before rclpy logs an unobserved exception."""
    if getattr(Future, "_robodog_traceback_diagnostic_installed", False):
        return

    Future.__del__ = _diagnostic_future_del
    Future._robodog_traceback_diagnostic_installed = True
