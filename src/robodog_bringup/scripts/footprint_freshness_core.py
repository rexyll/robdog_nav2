#!/usr/bin/env python3
"""Fail-closed freshness gate for dynamic robot footprints."""

import math


class FootprintFreshnessCore:
    """Track whether a valid footprint has been received recently.

    Time values must come from a monotonic clock.
    Invalid observations revoke readiness immediately.
    """

    def __init__(self, timeout_sec=0.5):
        try:
            timeout = float(timeout_sec)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("timeout_sec must be finite and positive")

        if not math.isfinite(timeout) or timeout <= 0.0:
            raise ValueError("timeout_sec must be finite and positive")

        self.timeout_sec = timeout
        self._last_observation_at = None
        self._last_valid_at = None

    @staticmethod
    def _valid_time(now):
        if isinstance(now, bool):
            return False
        try:
            value = float(now)
        except (TypeError, ValueError, OverflowError):
            return False
        return math.isfinite(value)

    def reset(self):
        """Return to the startup state: no valid footprint."""
        self._last_observation_at = None
        self._last_valid_at = None

    def invalidate(self):
        """Revoke readiness without accepting any cached footprint."""
        self._last_valid_at = None

    def update(self, valid, now):
        """Record one footprint observation.

        `valid` must be the literal bool True. Invalid observations,
        invalid time, and time reversal fail closed.
        """
        if valid is not True or not self._valid_time(now):
            self.reset()
            return False

        now = float(now)

        if (
            self._last_observation_at is not None
            and now < self._last_observation_at
        ):
            self.reset()
            return False

        self._last_observation_at = now
        self._last_valid_at = now
        return True

    def is_fresh(self, now):
        """Return true only while the latest valid footprint is fresh."""
        if not self._valid_time(now):
            self.reset()
            return False

        now = float(now)

        if (
            self._last_observation_at is not None
            and now < self._last_observation_at
        ):
            self.reset()
            return False

        if self._last_valid_at is None:
            return False

        age = now - self._last_valid_at

        if age > self.timeout_sec:
            self.invalidate()
            return False

        return age >= 0.0

    @property
    def last_valid_at(self):
        return self._last_valid_at
