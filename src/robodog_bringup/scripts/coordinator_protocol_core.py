#!/usr/bin/env python3
"""Versioned, replay-aware coordinator authority message validation.

The transport is JSON over std_msgs/String for now. This module is ROS-
independent so malformed, stale, or cross-session messages are rejected
before touching the velocity authority core.
"""

import json


PROTOCOL_VERSION = 1
SOURCES = frozenset({"none", "nav", "docking"})
ACTION_TYPES = frozenset({
    "none",
    "navigate_to_pose",
    "navigate_through_poses",
    "dock_robot",
    "undock_robot",
})
PHASES = frozenset({"idle", "reserved", "executing", "canceling"})
_REQUIRED_FIELDS = frozenset({
    "version", "coordinator_epoch", "sequence", "source",
    "action_type", "goal_uuid", "phase", "authorized",
})


class CoordinatorProtocolCore:
    """Validate authority snapshots and reject replay/out-of-order messages.

    A new coordinator epoch must begin with a canonical non-authorizing idle
    message. Epochs already observed by this receiver are retired and cannot
    become active again. Sequence numbers strictly increase within an epoch.
    This protects against delayed transport data, not publisher forgery.
    """

    def __init__(self):
        self._epoch = None
        self._last_sequence = None
        self._retired_epochs = set()
        self._source = "none"

    @property
    def active_source(self):
        return self._source

    @property
    def coordinator_epoch(self):
        return self._epoch

    @property
    def last_sequence(self):
        return self._last_sequence

    def revoke(self):
        self._source = "none"

    @staticmethod
    def _is_int(value):
        return isinstance(value, int) and not isinstance(value, bool)

    @staticmethod
    def _canonical_epoch_start(message):
        return (
            message["source"] == "none"
            and message["authorized"] is False
            and message["action_type"] == "none"
            and message["goal_uuid"] == ""
            and message["phase"] == "idle"
        )

    @classmethod
    def _parse(cls, payload):
        if not isinstance(payload, str):
            return None, "payload_not_string"
        try:
            message = json.loads(payload)
        except (TypeError, ValueError):
            return None, "invalid_json"
        if not isinstance(message, dict):
            return None, "payload_not_object"
        if set(message) != _REQUIRED_FIELDS:
            return None, "field_set_mismatch"

        version = message["version"]
        if not cls._is_int(version) or version != PROTOCOL_VERSION:
            return None, "unsupported_version"

        epoch = message["coordinator_epoch"]
        if not isinstance(epoch, str) or not epoch.strip() or len(epoch) > 128:
            return None, "invalid_epoch"

        sequence = message["sequence"]
        if not cls._is_int(sequence) or sequence < 0:
            return None, "invalid_sequence"

        source = message["source"]
        if not isinstance(source, str) or source not in SOURCES:
            return None, "invalid_source"

        action_type = message["action_type"]
        if not isinstance(action_type, str) or action_type not in ACTION_TYPES:
            return None, "invalid_action_type"

        phase = message["phase"]
        if not isinstance(phase, str) or phase not in PHASES:
            return None, "invalid_phase"

        goal_uuid = message["goal_uuid"]
        if not isinstance(goal_uuid, str) or len(goal_uuid) > 128:
            return None, "invalid_goal_uuid"

        authorized = message["authorized"]
        if not isinstance(authorized, bool):
            return None, "invalid_authorized"

        if authorized:
            if source == "none":
                return None, "authorized_none_source"
            if not goal_uuid.strip():
                return None, "authorized_empty_goal_uuid"
            if phase != "executing":
                return None, "authorized_non_executing_phase"
            if action_type in (
                "navigate_to_pose", "navigate_through_poses"
            ) and source != "nav":
                return None, "navigation_source_mismatch"
            if action_type == "dock_robot":
                # DockRobot is phase-dependent: NAV_TO_STAGING_POSE is
                # executed by Nav2 navigation; retry approach and CONTROLLING
                # are executed by the Docking Server.
                if source not in ("nav", "docking"):
                    return None, "docking_source_mismatch"
            elif action_type == "undock_robot" and source != "docking":
                return None, "docking_source_mismatch"
            if action_type == "none":
                return None, "authorized_without_action"
        else:
            if source != "none":
                return None, "revocation_must_use_none_source"
            if action_type == "none":
                if goal_uuid != "" or phase != "idle":
                    return None, "invalid_idle_snapshot"
            elif not goal_uuid.strip():
                return None, "revocation_missing_goal_uuid"

        return message, "ok"

    def accept(self, payload):
        """Return (accepted, source, reason); every rejection revokes source."""
        message, reason = self._parse(payload)
        if message is None:
            self.revoke()
            return False, "none", reason

        epoch = message["coordinator_epoch"]
        sequence = message["sequence"]

        if epoch in self._retired_epochs:
            self.revoke()
            return False, "none", "retired_epoch"

        if self._epoch is None:
            if not self._canonical_epoch_start(message):
                self.revoke()
                return False, "none", "epoch_requires_idle_bootstrap"
            self._epoch = epoch
            self._last_sequence = sequence
            self._source = "none"
            return True, "none", "epoch_bootstrapped"

        if epoch != self._epoch:
            if not self._canonical_epoch_start(message):
                self.revoke()
                return False, "none", "new_epoch_requires_idle_bootstrap"
            self._retired_epochs.add(self._epoch)
            self._epoch = epoch
            self._last_sequence = sequence
            self._source = "none"
            return True, "none", "epoch_switched"

        if self._last_sequence is not None and sequence <= self._last_sequence:
            self.revoke()
            return False, "none", "non_increasing_sequence"

        self._last_sequence = sequence
        self._source = message["source"]
        return True, self._source, "accepted"
