#!/usr/bin/env python3
"""Fail-closed coordinator heartbeat lease for command arbitration."""

import math


class CoordinatorLeaseCore:
    """Track a monotonic-time heartbeat lease.

    A missing, expired, invalid, or time-reversed lease is never fresh.
    """

    def __init__(self, timeout_sec: float = 0.5):
        timeout = float(timeout_sec)
        if not math.isfinite(timeout) or timeout <= 0.0:
            raise ValueError("timeout_sec must be finite and > 0")

        self.timeout_sec = timeout
        self._last_heartbeat: float | None = None

    @staticmethod
    def _valid_time(value) -> bool:
        if isinstance(value, bool):
            return False
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            return False
        return math.isfinite(value)

    def update_heartbeat(self, now: float) -> bool:
        """Record a heartbeat receipt time. Reject invalid/backward time."""
        if not self._valid_time(now):
            return False

        now = float(now)
        if self._last_heartbeat is not None and now < self._last_heartbeat:
            return False

        self._last_heartbeat = now
        return True

    def is_fresh(self, now: float) -> bool:
        """Return true only while a valid heartbeat lease remains active."""
        if not self._valid_time(now) or self._last_heartbeat is None:
            return False

        age = float(now) - self._last_heartbeat
        return 0.0 <= age <= self.timeout_sec

    def reset(self) -> None:
        """Invalidate the lease, including after coordinator restart."""
        self._last_heartbeat = None

    @property
    def last_heartbeat(self):
        return self._last_heartbeat
