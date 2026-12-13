#!/usr/bin/env python3
"""Fail-closed, single-channel command authority management."""

import math

from cmd_vel_arbiter_core import CmdVelArbiterCore, ZERO_TWIST
from cmd_vel_lease_core import CoordinatorLeaseCore


class CmdVelAuthorityCore:
    """Combine source selection and coordinator lease into one authority."""

    SOURCES = ("none", "nav", "docking")

    def __init__(
        self,
        input_timeout_sec=0.25,
        lease_timeout_sec=0.5,
    ):
        self.arbiter = CmdVelArbiterCore(input_timeout_sec)
        self.lease = CoordinatorLeaseCore(lease_timeout_sec)

    @property
    def active_source(self):
        return self.arbiter.active_source

    @staticmethod
    def _valid_time(now):
        if isinstance(now, bool):
            return False
        try:
            value = float(now)
        except (TypeError, ValueError, OverflowError):
            return False
        return math.isfinite(value)

    def clear_command_cache(self):
        """Clear NAV and DOCKING commands without revoking authority."""
        self.arbiter.clear_command_cache()

    def revoke(self):
        """Revoke authority and discard every cached velocity command."""
        if self.arbiter.active_source != "none":
            self.arbiter.set_active_source("none")
        else:
            self.arbiter.clear_command_cache()

        self.lease.reset()

    def accept_authority(self, source, now):
        """Accept one authority message and refresh its lease.

        Invalid messages, invalid time, and time reversal revoke authority.
        A source change or expired lease starts with empty command caches.
        """
        if not isinstance(source, str) or source not in self.SOURCES:
            self.revoke()
            return False

        if not self._valid_time(now):
            self.revoke()
            return False

        now = float(now)

        if source == "none":
            self.revoke()
            return True

        last = self.lease.last_heartbeat

        # Detect time reversal before any reset can erase the comparison.
        if last is not None and now < last:
            self.revoke()
            return False

        # An expired lease is a new authorization epoch. Old commands
        # must not survive even when the source name has not changed.
        if last is not None and not self.lease.is_fresh(now):
            self.revoke()

        if not self.lease.update_heartbeat(now):
            self.revoke()
            return False

        if self.arbiter.active_source != source:
            self.arbiter.set_active_source(source)

        return True

    def is_authorized(self, now):
        """Check the lease and revoke automatically on expiry."""
        if self.active_source == "none":
            return False

        if not self._valid_time(now):
            self.revoke()
            return False

        if not self.lease.is_fresh(now):
            self.revoke()
            return False

        return True

    def update_command(self, source, values, now):
        return self.arbiter.update_command(source, values, now)

    def output(self, now):
        if not self.is_authorized(now):
            return ZERO_TWIST

        return self.arbiter.output(now)

    def status(self, now):
        authorized = self.is_authorized(now)
        core_status = self.arbiter.status(now)

        return {
            "active_source": self.active_source,
            "lease_fresh": authorized,
            "input_fresh": core_status["input_fresh"],
            "output_enabled": (
                authorized and core_status["input_fresh"]
            ),
        }
