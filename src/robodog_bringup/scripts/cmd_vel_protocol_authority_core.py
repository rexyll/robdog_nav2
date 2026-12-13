#!/usr/bin/env python3
"""Combine Coordinator protocol validation and velocity authority."""

import json

from coordinator_protocol_core import CoordinatorProtocolCore
from cmd_vel_authority_core import CmdVelAuthorityCore


class CmdVelProtocolAuthorityCore:
    """Fail-closed protocol-to-velocity-authority adapter."""

    def __init__(
        self,
        input_timeout_sec=0.25,
        lease_timeout_sec=0.5,
    ):
        self.protocol = CoordinatorProtocolCore()
        self.authority = CmdVelAuthorityCore(
            input_timeout_sec=input_timeout_sec,
            lease_timeout_sec=lease_timeout_sec,
        )
        self._active_operation_identity = None

    @property
    def active_source(self):
        return self.authority.active_source

    @property
    def protocol_source(self):
        return self.protocol.active_source

    @property
    def coordinator_epoch(self):
        return self.protocol.coordinator_epoch

    @property
    def last_sequence(self):
        return self.protocol.last_sequence

    @property
    def active_operation_identity(self):
        return self._active_operation_identity

    def clear_command_cache(self):
        """Clear velocity commands without changing protocol or lease state."""
        self.authority.clear_command_cache()

    def _clear_operation_identity(self):
        self._active_operation_identity = None

    def revoke(self):
        """Revoke authority without discarding replay-protection state."""
        self.protocol.revoke()
        self.authority.revoke()
        self._clear_operation_identity()

    @staticmethod
    def _operation_identity(payload):
        """Extract identity from a protocol message already accepted."""
        message = json.loads(payload)
        return (
            message["coordinator_epoch"],
            message["source"],
            message["action_type"],
            message["goal_uuid"],
        )

    def accept_protocol(self, payload, now):
        """Validate protocol and prevent command reuse across operations.

        Returns:
            (accepted, source, reason)
        """
        accepted, source, reason = self.protocol.accept(payload)

        if not accepted:
            self.authority.revoke()
            self._clear_operation_identity()
            return False, "none", reason

        if source == "none":
            self._clear_operation_identity()
        else:
            try:
                identity = self._operation_identity(payload)
            except (TypeError, ValueError, KeyError):
                self.protocol.revoke()
                self.authority.revoke()
                self._clear_operation_identity()
                return False, "none", "operation_identity_invalid"

            # A new goal/action/session must never inherit an old velocity.
            if identity != self._active_operation_identity:
                self.authority.clear_command_cache()

            self._active_operation_identity = identity

        if not self.authority.accept_authority(source, now):
            self.protocol.revoke()
            self.authority.revoke()
            self._clear_operation_identity()
            return False, "none", "authority_rejected"

        return True, source, reason

    def update_command(self, source, values, now):
        return self.authority.update_command(source, values, now)

    def output(self, now):
        values = self.authority.output(now)

        # Keep protocol-side state synchronized with lease expiry/revocation.
        if self.authority.active_source == "none":
            self.protocol.revoke()
            self._clear_operation_identity()

        return values

    def status(self, now):
        status = self.authority.status(now)

        if not status["lease_fresh"]:
            self.protocol.revoke()
            self._clear_operation_identity()

        return status
