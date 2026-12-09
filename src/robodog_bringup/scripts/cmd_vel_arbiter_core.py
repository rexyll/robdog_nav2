#!/usr/bin/env python3

import math


SOURCES = ("none", "nav", "docking")
ZERO_TWIST = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


class CmdVelArbiterCore:
    """ROS-independent command selection and freshness logic."""

    def __init__(self, input_timeout_sec=0.25):
        if not math.isfinite(input_timeout_sec) or input_timeout_sec <= 0.0:
            raise ValueError("input_timeout_sec must be finite and positive")

        self.input_timeout_sec = float(input_timeout_sec)
        self.active_source = "none"
        self._commands = {
            "nav": None,
            "docking": None,
        }

    def set_active_source(self, source):
        if source not in SOURCES:
            raise ValueError(
                f"active source must be one of {SOURCES}, got {source!r}"
            )

        if source == self.active_source:
            return False

        self.active_source = source

        # Never reuse a command received before a source transition.
        self._commands["nav"] = None
        self._commands["docking"] = None
        return True

    def clear_command_cache(self):
        """Discard every previously received command."""
        self._commands["nav"] = None
        self._commands["docking"] = None

    def update_command(self, source, values, now):
        if source not in ("nav", "docking"):
            raise ValueError(f"invalid command source: {source!r}")

        try:
            values = tuple(float(value) for value in values)
        except (TypeError, ValueError, OverflowError):
            self._commands[source] = None
            return False

        if len(values) != 6 or not all(math.isfinite(v) for v in values):
            self._commands[source] = None
            return False

        if not math.isfinite(now):
            self._commands[source] = None
            return False

        self._commands[source] = (values, float(now))
        return True

    def is_fresh(self, now):
        if self.active_source == "none":
            return False

        entry = self._commands[self.active_source]
        if entry is None:
            return False

        _, received_at = entry
        age = now - received_at

        return 0.0 <= age <= self.input_timeout_sec

    def output(self, now):
        if not self.is_fresh(now):
            return ZERO_TWIST

        values, _ = self._commands[self.active_source]
        return values

    def status(self, now):
        fresh = self.is_fresh(now)
        return {
            "active_source": self.active_source,
            "input_fresh": fresh,
            "output_enabled": fresh,
        }
