#!/usr/bin/env python3
"""ROS-independent admission gate for the public navigation Action API."""

from dataclasses import dataclass
from threading import Lock
from typing import Optional


@dataclass(frozen=True)
class OperationSnapshot:
    action_type: str
    reservation_id: str
    goal_uuid: Optional[str]
    phase: str
    cancel_requested: bool


class ActionGatewayCore:
    """Thread-safe, single-operation admission gate."""

    ACTION_TYPES = frozenset({
        "navigate_to_pose",
        "navigate_through_poses",
        "dock_robot",
        "undock_robot",
    })

    PHASE_RESERVED = "reserved"
    PHASE_EXECUTING = "executing"
    PHASE_CANCELING = "canceling"

    def __init__(self):
        self._lock = Lock()
        self._active: Optional[OperationSnapshot] = None

    @classmethod
    def _validate_action(cls, action_type: str) -> None:
        if (
            not isinstance(action_type, str)
            or action_type not in cls.ACTION_TYPES
        ):
            raise ValueError(f"Unsupported action_type: {action_type!r}")

    @staticmethod
    def _validate_identifier(value: str, name: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")

    def reserve(self, action_type: str, reservation_id: str) -> bool:
        """Reserve the operation slot before a ROS goal is accepted."""
        self._validate_action(action_type)
        self._validate_identifier(reservation_id, "reservation_id")

        with self._lock:
            if self._active is not None:
                return False

            self._active = OperationSnapshot(
                action_type=action_type,
                reservation_id=reservation_id,
                goal_uuid=None,
                phase=self.PHASE_RESERVED,
                cancel_requested=False,
            )
            return True

    def bind_goal(self, reservation_id: str, goal_uuid: str) -> bool:
        """Bind an accepted ROS goal to its earlier reservation."""
        self._validate_identifier(reservation_id, "reservation_id")
        self._validate_identifier(goal_uuid, "goal_uuid")

        with self._lock:
            current = self._active
            if current is None or current.reservation_id != reservation_id:
                return False

            if current.goal_uuid is not None:
                return current.goal_uuid == goal_uuid

            self._active = OperationSnapshot(
                action_type=current.action_type,
                reservation_id=current.reservation_id,
                goal_uuid=goal_uuid,
                phase=current.phase,
                cancel_requested=current.cancel_requested,
            )
            return True

    def mark_executing(self, goal_uuid: str) -> bool:
        """Mark the matching accepted goal as executing."""
        self._validate_identifier(goal_uuid, "goal_uuid")

        with self._lock:
            current = self._active
            if current is None or current.goal_uuid != goal_uuid:
                return False

            if current.phase == self.PHASE_CANCELING:
                return True

            if current.phase not in (
                self.PHASE_RESERVED,
                self.PHASE_EXECUTING,
            ):
                return False

            self._active = OperationSnapshot(
                action_type=current.action_type,
                reservation_id=current.reservation_id,
                goal_uuid=current.goal_uuid,
                phase=self.PHASE_EXECUTING,
                cancel_requested=False,
            )
            return True

    def request_cancel(self, goal_uuid: str) -> bool:
        """Mark cancellation for the matching accepted goal."""
        self._validate_identifier(goal_uuid, "goal_uuid")

        with self._lock:
            current = self._active
            if current is None or current.goal_uuid != goal_uuid:
                return False

            self._active = OperationSnapshot(
                action_type=current.action_type,
                reservation_id=current.reservation_id,
                goal_uuid=current.goal_uuid,
                phase=self.PHASE_CANCELING,
                cancel_requested=True,
            )
            return True

    def finish(self, goal_uuid: str) -> bool:
        """Release a completed operation by its actual ROS goal UUID."""
        self._validate_identifier(goal_uuid, "goal_uuid")

        with self._lock:
            current = self._active
            if current is None or current.goal_uuid != goal_uuid:
                return False

            self._active = None
            return True

    def release_reservation(self, reservation_id: str) -> bool:
        """Release a reservation if its Action goal cannot be bound."""
        self._validate_identifier(reservation_id, "reservation_id")

        with self._lock:
            current = self._active
            if current is None or current.reservation_id != reservation_id:
                return False

            self._active = None
            return True

    def active_operation(self) -> Optional[OperationSnapshot]:
        with self._lock:
            return self._active

    def reset(self) -> None:
        """Clear in-memory state during controlled shutdown/reinitialization."""
        with self._lock:
            self._active = None
