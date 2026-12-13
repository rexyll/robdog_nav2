#!/usr/bin/env python3
"""Require consecutive valid footprint observations before readiness."""

from footprint_freshness_core import FootprintFreshnessCore


class FootprintStreamCore:
    """Combine valid-message streak and monotonic receive freshness."""

    def __init__(self, timeout_sec=0.5, required_messages=2):
        if (
            isinstance(required_messages, bool)
            or not isinstance(required_messages, int)
            or required_messages < 2
        ):
            raise ValueError("required_messages must be an integer >= 2")

        self.freshness = FootprintFreshnessCore(timeout_sec)
        self.required_messages = required_messages
        self._consecutive_valid = 0

    def reset(self):
        """Return to cold-start state."""
        self.freshness.reset()
        self._consecutive_valid = 0

    def update(self, valid, monotonic_now):
        """Record one validated message and return current readiness."""
        if valid is not True:
            self.reset()
            return False

        if not self.freshness.update(True, monotonic_now):
            self.reset()
            return False

        self._consecutive_valid += 1
        return self._consecutive_valid >= self.required_messages

    def is_ready(self, monotonic_now):
        """Return readiness only while the latest message remains fresh."""
        if not self.freshness.is_fresh(monotonic_now):
            self._consecutive_valid = 0
            return False

        return self._consecutive_valid >= self.required_messages

    @property
    def consecutive_valid_count(self):
        return self._consecutive_valid
