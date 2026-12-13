#!/usr/bin/env python3
"""ROS-independent, fail-closed Gateway-to-velocity-authority coordinator."""
import math
import json
import uuid

from coordinator_protocol_core import PROTOCOL_VERSION
from docking_coordinator_core import (
    DockFeedbackState,
    DockingCoordinatorCore,
    GoalStatus,
)


class CommandCoordinatorCore:
    ACTIONS = {
        "none",
        "navigate_to_pose",
        "navigate_through_poses",
        "dock_robot",
        "undock_robot",
    }
    PHASES = {"idle", "reserved", "executing", "canceling"}

    def __init__(self, coordinator_epoch=None, gateway_timeout_sec=0.35):
        if (
            not self._is_finite_number(gateway_timeout_sec)
            or gateway_timeout_sec <= 0
        ):
            raise ValueError(
                "gateway_timeout_sec must be finite and positive"
            )

        self._epoch = (
            uuid.uuid4().hex
            if coordinator_epoch is None
            else coordinator_epoch
        )
        if (
            not isinstance(self._epoch, str)
            or not self._epoch.strip()
            or len(self._epoch) > 128
        ):
            raise ValueError("invalid coordinator_epoch")

        self._timeout = float(gateway_timeout_sec)
        self._sequence = 0
        self._last_gateway_time = None
        self._action_type = "none"
        self._goal_uuid = ""
        self._phase = "idle"
        self._source = "none"
        self._authorized = False
        self._docking = DockingCoordinatorCore()
        self._last_error = "awaiting_gateway_snapshot"

    @staticmethod
    def _is_int(value):
        return isinstance(value, int) and not isinstance(value, bool)

    @staticmethod
    def _idle_state():
        return {
            "action_type": "none",
            "goal_uuid": "",
            "phase": "idle",
            "source": "none",
            "authorized": False,
        }

    @staticmethod
    def _is_finite_number(value):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return False
        try:
            return math.isfinite(float(value))
        except (OverflowError, TypeError, ValueError):
            return False

    @property
    def coordinator_epoch(self):
        return self._epoch

    @property
    def last_error(self):
        return self._last_error

    @property
    def desired_source(self):
        return self._source if self._authorized else "none"

    @property
    def gateway_fresh(self):
        return self._last_gateway_time is not None

    def _revoke(self, reason):
        self._action_type = "none"
        self._goal_uuid = ""
        self._phase = "idle"
        self._source = "none"
        self._authorized = False
        self._docking.reset()
        self._last_error = reason

    def _parse_snapshot(self, payload):
        if not isinstance(payload, str):
            return None, "payload_not_string"

        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            return None, "invalid_json"

        if not isinstance(data, dict):
            return None, "payload_not_object"

        required = {
            "action_type",
            "goal_uuid",
            "phase",
            "cancel_requested",
            "docking_feedback",
        }
        if set(data) != required:
            return None, "field_set_mismatch"

        action = data["action_type"]
        goal_uuid = data["goal_uuid"]
        phase = data["phase"]
        cancel_requested = data["cancel_requested"]
        feedback = data["docking_feedback"]

        if not isinstance(action, str) or action not in self.ACTIONS:
            return None, "invalid_action_type"
        if not isinstance(goal_uuid, str) or len(goal_uuid) > 128:
            return None, "invalid_goal_uuid"
        if not isinstance(phase, str) or phase not in self.PHASES:
            return None, "invalid_phase"
        if not isinstance(cancel_requested, bool):
            return None, "invalid_cancel_requested"

        if action == "none":
            if (
                goal_uuid != ""
                or phase != "idle"
                or cancel_requested
                or feedback is not None
            ):
                return None, "invalid_idle_snapshot"
            return data, "ok"

        # A reserved operation may not have a UUID yet. It is valid input,
        # but cannot authorize motion and maps to the canonical idle message.
        if phase == "reserved" and goal_uuid == "":
            if feedback is not None:
                return None, "reserved_feedback_must_be_null"
            return data, "ok"

        if not goal_uuid.strip():
            return None, "active_operation_missing_uuid"

        if action == "dock_robot":
            if feedback is not None:
                if not isinstance(feedback, dict):
                    return None, "invalid_docking_feedback"
                if set(feedback) != {"state", "num_retries"}:
                    return None, "docking_feedback_field_set_mismatch"
                if not self._is_int(feedback["state"]):
                    return None, "invalid_docking_feedback_state"
                if (
                    not self._is_int(feedback["num_retries"])
                    or feedback["num_retries"] < 0
                ):
                    return None, "invalid_docking_feedback_retries"
        elif feedback is not None:
            return None, "unexpected_docking_feedback"

        return data, "ok"

    def update_gateway_snapshot(self, payload, now):
        """Consume one Gateway status JSON snapshot.

        Invalid snapshots revoke immediately and do not refresh the lease.
        """
        if not self._is_finite_number(now):
            self._revoke("invalid_time")
            return False

        data, reason = self._parse_snapshot(payload)
        if data is None:
            self._revoke(reason)
            return False

        if self._last_gateway_time is not None and now < self._last_gateway_time:
            self._revoke("time_moved_backwards")
            return False

        self._last_gateway_time = float(now)
        self._docking.reset()
        self._source = "none"
        self._authorized = False

        action = data["action_type"]
        goal_uuid = data["goal_uuid"]
        phase = data["phase"]

        # The canonical idle state also handles reserved-without-UUID.
        if action == "none" or (phase == "reserved" and not goal_uuid):
            self._action_type = "none"
            self._goal_uuid = ""
            self._phase = "idle"
            self._last_error = "idle_or_unbound_reservation"
            return True

        self._action_type = action
        self._goal_uuid = goal_uuid
        self._phase = phase

        if cancel_requested := data["cancel_requested"]:
            self._last_error = "cancel_requested"
            return True

        if phase != "executing":
            self._last_error = "operation_not_executing"
            return True

        if action in ("navigate_to_pose", "navigate_through_poses"):
            self._source = "nav"
            self._authorized = True
            self._last_error = "authorized"
            return True

        if action in ("dock_robot", "undock_robot"):
            if not self._docking.begin_goal(action, goal_uuid):
                self._revoke("docking_goal_registration_failed")
                return False

            if not self._docking.update_goal_status(
                goal_uuid, GoalStatus.EXECUTING
            ):
                self._revoke("docking_goal_status_failed")
                return False

            if action == "dock_robot":
                feedback = data["docking_feedback"]
                if feedback is not None:
                    if not self._docking.update_feedback(
                        goal_uuid,
                        feedback["state"],
                        feedback["num_retries"],
                    ):
                        self._revoke("docking_feedback_rejected")
                        return False

            self._source = self._docking.desired_source()
            self._authorized = self._source != "none"
            self._last_error = (
                "authorized" if self._authorized
                else "docking_state_not_authorizing"
            )
            return True

        self._revoke("unsupported_action")
        return False

    def tick(self, now):
        """Expire Gateway state when no fresh status snapshot arrives."""
        if not self._is_finite_number(now):
            self._revoke("invalid_time")
            return False

        if self._last_gateway_time is None:
            self._revoke("awaiting_gateway_snapshot")
            return False

        if now < self._last_gateway_time:
            self._revoke("time_moved_backwards")
            return False

        if now - self._last_gateway_time > self._timeout:
            self._revoke("gateway_timeout")
            return False

        return True

    def protocol_message(self, now):
        """Return the next protocol JSON message; sequence always increases."""
        self.tick(now)

        if not self._authorized:
            state = self._idle_state()
        else:
            state = {
                "action_type": self._action_type,
                "goal_uuid": self._goal_uuid,
                "phase": "executing",
                "source": self._source,
                "authorized": True,
            }

        message = {
            "version": PROTOCOL_VERSION,
            "coordinator_epoch": self._epoch,
            "sequence": self._sequence,
            "source": state["source"],
            "action_type": state["action_type"],
            "goal_uuid": state["goal_uuid"],
            "phase": state["phase"],
            "authorized": state["authorized"],
        }
        self._sequence += 1
        return json.dumps(message, separators=(",", ":"), sort_keys=True)
