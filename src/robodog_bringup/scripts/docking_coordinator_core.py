"""ROS-independent fail-closed docking command-source coordinator core."""

from dataclasses import dataclass
from typing import Dict, Optional


class GoalStatus:
    UNKNOWN = 0
    ACCEPTED = 1
    EXECUTING = 2
    CANCELING = 3
    SUCCEEDED = 4
    CANCELED = 5
    ABORTED = 6


class DockFeedbackState:
    NONE = 0
    NAV_TO_STAGING_POSE = 1
    INITIAL_PERCEPTION = 2
    CONTROLLING = 3
    WAIT_FOR_CHARGE = 4
    RETRY = 5


@dataclass
class _Goal:
    action_type: str
    status: int = GoalStatus.ACCEPTED
    feedback_state: Optional[int] = None
    num_retries: int = 0


class DockingCoordinatorCore:
    """Select a command source from observed DockRobot/UndockRobot state.

    UUIDs are opaque non-empty strings. ROS adapters should normalize UUID
    messages to stable hexadecimal strings before calling this class.

    This class deliberately does not infer motion authorization from a goal
    being merely accepted. Only one executing goal may authorize a source.
    """

    ACTION_DOCK = "dock_robot"
    ACTION_UNDOCK = "undock_robot"

    SOURCE_NONE = "none"
    SOURCE_NAV = "nav"
    SOURCE_DOCKING = "docking"

    _ACTIVE_STATUSES = {
        GoalStatus.ACCEPTED,
        GoalStatus.EXECUTING,
        GoalStatus.CANCELING,
    }
    _TERMINAL_STATUSES = {
        GoalStatus.SUCCEEDED,
        GoalStatus.CANCELED,
        GoalStatus.ABORTED,
    }

    def __init__(self):
        self._goals: Dict[str, _Goal] = {}
        self._conflict_latched = False

    @staticmethod
    def _valid_uuid(goal_uuid):
        return (
            isinstance(goal_uuid, str)
            and bool(goal_uuid.strip())
        )

    @staticmethod
    def _valid_int(value):
        return isinstance(value, int) and not isinstance(value, bool)

    def begin_goal(self, action_type, goal_uuid):
        """Register an accepted goal. Return False for invalid/duplicate IDs."""
        if action_type not in (self.ACTION_DOCK, self.ACTION_UNDOCK):
            return False
        if not self._valid_uuid(goal_uuid):
            return False
        if goal_uuid in self._goals:
            return False

        if self._goals:
            # Two action servers may accept goals concurrently. Do not guess
            # which one owns the shared DockingServer velocity publisher.
            self._conflict_latched = True

        self._goals[goal_uuid] = _Goal(action_type=action_type)
        return True

    def update_goal_status(self, goal_uuid, status):
        """Update one tracked goal from Action status; ignore unknown UUIDs."""
        goal = self._goals.get(goal_uuid)
        if goal is None:
            return False

        if not self._valid_int(status):
            goal.status = GoalStatus.UNKNOWN
            return False

        if status in self._TERMINAL_STATUSES:
            del self._goals[goal_uuid]
            if not self._goals:
                self._conflict_latched = False
            return True

        if status in self._ACTIVE_STATUSES:
            goal.status = status
            return True

        # UNKNOWN or an unrecognized future status must never authorize motion.
        goal.status = GoalStatus.UNKNOWN
        return False

    def update_feedback(self, goal_uuid, state, num_retries):
        """Store feedback only for the matching DockRobot goal UUID."""
        goal = self._goals.get(goal_uuid)
        if goal is None or goal.action_type != self.ACTION_DOCK:
            return False

        if (
            not self._valid_int(state)
            or not self._valid_int(num_retries)
            or num_retries < 0
        ):
            goal.feedback_state = -1
            goal.num_retries = 0
            return False

        goal.feedback_state = state
        goal.num_retries = num_retries
        return True

    def end_goal(self, goal_uuid):
        """Explicitly forget a goal, e.g. after client result/cancel handling."""
        if goal_uuid not in self._goals:
            return False

        del self._goals[goal_uuid]
        if not self._goals:
            self._conflict_latched = False
        return True

    def reset(self):
        """Clear all observations. Caller must revoke the arbiter lease first."""
        self._goals.clear()
        self._conflict_latched = False

    def desired_source(self):
        """Return 'none', 'nav', or 'docking'. Unknown states fail closed."""
        if self._conflict_latched or len(self._goals) != 1:
            return self.SOURCE_NONE

        goal = next(iter(self._goals.values()))

        # ACCEPTED and CANCELING are deliberately not motion-authorizing.
        if goal.status != GoalStatus.EXECUTING:
            return self.SOURCE_NONE

        if goal.action_type == self.ACTION_UNDOCK:
            # UndockRobot has no phase feedback. Its active execution is the
            # only available indication that the docking controller owns it.
            return self.SOURCE_DOCKING

        if goal.action_type != self.ACTION_DOCK:
            return self.SOURCE_NONE

        state = goal.feedback_state

        if state == DockFeedbackState.NAV_TO_STAGING_POSE:
            return self.SOURCE_NAV

        if state == DockFeedbackState.INITIAL_PERCEPTION:
            # First perception is stationary. Retry perception is actually
            # resetApproach() motion back to the staging pose.
            return (
                self.SOURCE_DOCKING
                if goal.num_retries > 0
                else self.SOURCE_NONE
            )

        if state == DockFeedbackState.CONTROLLING:
            return self.SOURCE_DOCKING

        # NONE, WAIT_FOR_CHARGE, RETRY, unknown and missing feedback.
        return self.SOURCE_NONE

    @property
    def active_goal_count(self):
        return len(self._goals)

    @property
    def conflict_latched(self):
        return self._conflict_latched

    def snapshot(self):
        """Return a read-only diagnostic representation for tests/logging."""
        return {
            "active_goal_count": len(self._goals),
            "conflict_latched": self._conflict_latched,
            "desired_source": self.desired_source(),
            "goals": {
                uuid: {
                    "action_type": goal.action_type,
                    "status": goal.status,
                    "feedback_state": goal.feedback_state,
                    "num_retries": goal.num_retries,
                }
                for uuid, goal in self._goals.items()
            },
        }
