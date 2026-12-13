#!/usr/bin/env python3
"""Independent fail-closed Footprint gate for NAV and DOCKING motion."""

from cmd_vel_arbiter_core import ZERO_TWIST


class FootprintMotionGateCore:
    """Gate velocity output without resetting Coordinator protocol state.

    Recovery requires, in order:
      1. Footprint readiness.
      2. A new accepted Coordinator authorization after readiness.
      3. A new velocity command after that authorization.
    """

    def __init__(self, protocol_authority):
        if protocol_authority is None:
            raise ValueError("protocol_authority is required")

        self.authority = protocol_authority
        self._footprint_ready = False
        self._authorized_after_ready = False

    @property
    def footprint_ready(self):
        return self._footprint_ready

    @property
    def authorized_after_ready(self):
        return self._authorized_after_ready

    def set_footprint_ready(self, ready):
        """Update readiness; every closed transition discards old commands."""
        if not isinstance(ready, bool):
            raise ValueError("ready must be bool")

        if not ready:
            self.authority.clear_command_cache()
            self._footprint_ready = False
            self._authorized_after_ready = False
            return False

        if not self._footprint_ready:
            # Recovery starts a new motion admission cycle.
            self.authority.clear_command_cache()
            self._authorized_after_ready = False

        self._footprint_ready = True
        return True

    def accept_protocol(self, payload, now):
        """Always process protocol messages, even while Footprint is invalid."""
        accepted, source, reason = self.authority.accept_protocol(
            payload, now
        )

        if not accepted:
            self._authorized_after_ready = False
            self.authority.clear_command_cache()
            return False, "none", reason

        if not self._footprint_ready or source == "none":
            self._authorized_after_ready = False
            self.authority.clear_command_cache()
        else:
            # This authorization was received after Footprint became ready.
            self._authorized_after_ready = True

        return accepted, source, reason

    def update_command(self, source, values, now):
        """Reject commands until both readiness and fresh authorization exist."""
        if not self._footprint_ready or not self._authorized_after_ready:
            self.authority.clear_command_cache()
            return False

        return self.authority.update_command(source, values, now)

    def output(self, now):
        """Return zero unless all Footprint admission conditions are met."""
        if not self._footprint_ready or not self._authorized_after_ready:
            return ZERO_TWIST

        values = self.authority.output(now)

        # Authority may have expired while output() checked its lease.
        if self.authority.active_source == "none":
            self._authorized_after_ready = False
            self.authority.clear_command_cache()
            return ZERO_TWIST

        return values

    def status(self, now):
        """Expose gate and underlying authority state."""
        authority_status = self.authority.status(now)

        if not authority_status["lease_fresh"]:
            self._authorized_after_ready = False
            self.authority.clear_command_cache()

        enabled = (
            self._footprint_ready
            and self._authorized_after_ready
            and authority_status["lease_fresh"]
            and authority_status["input_fresh"]
        )

        return {
            **authority_status,
            "footprint_ready": self._footprint_ready,
            "authorized_after_footprint_ready": (
                self._authorized_after_ready
            ),
            "output_enabled": enabled,
        }
