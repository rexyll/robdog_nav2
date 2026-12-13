#!/usr/bin/env python3
"""Unified, single-operation ROS 2 Action Gateway for RobDog Nav2."""

from dataclasses import dataclass
import json
import math
import threading
import time
import uuid
from typing import Optional

import rclpy
from rclpy.action import (
    ActionClient,
    ActionServer,
    CancelResponse,
    GoalResponse,
)
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.node import Node
from rclpy.task import Future

from action_msgs.msg import GoalStatus
from nav2_msgs.action import (
    DockRobot,
    NavigateThroughPoses,
    NavigateToPose,
    UndockRobot,
)
from std_msgs.msg import String

from action_gateway_core import ActionGatewayCore


@dataclass
class _GatewayContext:
    action_type: str
    reservation_id: str
    goal_uuid: str
    public_handle: object
    internal_handle: Optional[object] = None
    cancel_requested: bool = False
    cancel_future: Optional[object] = None
    docking_feedback: Optional[dict] = None


class ActionGateway(Node):
    """Expose four public Actions and forward them to private Nav2 Actions."""

    ACTIONS = {
        "navigate_to_pose": (
            NavigateToPose,
            "/navigate_to_pose",
            "/nav2_internal/navigate_to_pose",
        ),
        "navigate_through_poses": (
            NavigateThroughPoses,
            "/navigate_through_poses",
            "/nav2_internal/navigate_through_poses",
        ),
        "dock_robot": (
            DockRobot,
            "/dock_robot",
            "/docking_server_internal/dock_robot",
        ),
        "undock_robot": (
            UndockRobot,
            "/undock_robot",
            "/docking_server_internal/undock_robot",
        ),
    }

    def __init__(self):
        super().__init__("action_gateway")

        self.declare_parameter("status_topic", "/action_gateway/active_operation")
        self.declare_parameter("status_publish_rate", 10.0)

        self._core = ActionGatewayCore()
        self._lock = threading.RLock()
        self._callback_group = ReentrantCallbackGroup()

        # There can be only one pending reservation because the core has
        # exactly one global operation slot.
        self._pending = None
        self._active: Optional[_GatewayContext] = None

        self._action_clients = {}
        self._servers = {}

        for action_type, (action_class, _public_name, internal_name) in (
            self.ACTIONS.items()
        ):
            self._action_clients[action_type] = ActionClient(
                self,
                action_class,
                internal_name,
                callback_group=self._callback_group,
            )

        for action_type, (action_class, public_name, _internal_name) in (
            self.ACTIONS.items()
        ):
            async def execute_callback(handle, kind=action_type):
                return await self._execute(kind, handle)

            self._servers[action_type] = ActionServer(
                self,
                action_class,
                public_name,
                execute_callback=execute_callback,
                goal_callback=(
                    lambda request, kind=action_type:
                    self._goal_request(kind, request)
                ),
                handle_accepted_callback=(
                    lambda handle, kind=action_type:
                    self._handle_accepted(kind, handle)
                ),
                cancel_callback=(
                    lambda handle, kind=action_type:
                    self._cancel(kind, handle)
                ),
                callback_group=self._callback_group,
            )

        status_topic = str(self.get_parameter("status_topic").value)
        publish_rate = float(
            self.get_parameter("status_publish_rate").value
        )
        if not math.isfinite(publish_rate) or publish_rate <= 0.0:
            raise ValueError(
                "status_publish_rate must be finite and positive"
            )

        self._status_pub = self.create_publisher(String, status_topic, 10)
        self._status_timer = self.create_timer(
            1.0 / publish_rate,
            self._publish_status,
            callback_group=self._callback_group,
        )

        self.get_logger().info(
            "Action Gateway ready; public actions="
            + ", ".join(item[1] for item in self.ACTIONS.values())
        )
        self.get_logger().info(
            "Internal actions="
            + ", ".join(item[2] for item in self.ACTIONS.values())
        )
        self.get_logger().info(
            f"Active-operation status: {status_topic} "
            f"({publish_rate:.1f} Hz)"
        )

    def _goal_request(self, action_type, _request):
        """Reserve the global operation slot before accepting a public goal."""
        with self._lock:
            if self._active is not None or self._pending is not None:
                self.get_logger().warning(
                    f"Rejecting {action_type}: another operation is active "
                    "or being admitted"
                )
                return GoalResponse.REJECT

            client = self._action_clients[action_type]
            if not client.server_is_ready():
                self.get_logger().warning(
                    f"Rejecting {action_type}: internal Action server "
                    "is unavailable"
                )
                return GoalResponse.REJECT

            reservation_id = uuid.uuid4().hex
            try:
                reserved = self._core.reserve(
                    action_type,
                    reservation_id,
                )
            except Exception as exc:
                self.get_logger().error(
                    f"Could not reserve {action_type}: {exc}"
                )
                return GoalResponse.REJECT

            if not reserved:
                return GoalResponse.REJECT

            self._pending = (action_type, reservation_id)
            self.get_logger().info(
                f"Reserved operation {action_type}, "
                f"reservation={reservation_id}"
            )
            return GoalResponse.ACCEPT

    def _handle_accepted(self, action_type, public_handle):
        """Bind the accepted public ROS goal UUID to its reservation."""
        goal_uuid = bytes(public_handle.goal_id.uuid).hex()

        with self._lock:
            pending = self._pending
            if pending is None or pending[0] != action_type:
                self.get_logger().error(
                    "Accepted public goal has no matching reservation; "
                    "it will be aborted"
                )
                public_handle.execute()
                return

            reservation_id = pending[1]
            if not self._core.bind_goal(reservation_id, goal_uuid):
                self.get_logger().error(
                    "Could not bind accepted goal to its reservation; "
                    "it will be aborted"
                )
                self._core.release_reservation(reservation_id)
                self._pending = None
                public_handle.execute()
                return

            ctx = _GatewayContext(
                action_type=action_type,
                reservation_id=reservation_id,
                goal_uuid=goal_uuid,
                public_handle=public_handle,
            )
            self._active = ctx
            self._pending = None

        self.get_logger().info(
            f"Accepted {action_type}, public_goal_uuid={goal_uuid}"
        )
        public_handle.execute()

    def _cancel(self, action_type, public_handle):
        """Accept cancellation only for the currently active public goal."""
        goal_uuid = bytes(public_handle.goal_id.uuid).hex()

        with self._lock:
            ctx = self._active
            if (
                ctx is None
                or ctx.action_type != action_type
                or ctx.goal_uuid != goal_uuid
            ):
                return CancelResponse.REJECT

            if not self._core.request_cancel(goal_uuid):
                return CancelResponse.REJECT

            ctx.cancel_requested = True

            # The internal goal may not have been acknowledged yet. In that
            # case _execute() requests cancellation immediately after ack.
            if (
                ctx.internal_handle is not None
                and ctx.cancel_future is None
            ):
                try:
                    ctx.cancel_future = (
                        ctx.internal_handle.cancel_goal_async()
                    )
                except Exception as exc:
                    self.get_logger().error(
                        f"Could not request internal cancellation: {exc}"
                    )

        self.get_logger().info(
            f"Cancellation requested for {action_type}, "
            f"public_goal_uuid={goal_uuid}"
        )
        return CancelResponse.ACCEPT

    def _publish_feedback(self, ctx, feedback_message):
        with self._lock:
            if (
                self._active is not ctx
                or ctx.cancel_requested
                or not ctx.public_handle.is_active
            ):
                return

            if ctx.action_type == "dock_robot":
                try:
                    feedback = feedback_message.feedback
                    ctx.docking_feedback = {
                        "state": int(feedback.state),
                        "num_retries": int(feedback.num_retries),
                    }
                except (AttributeError, TypeError, ValueError) as exc:
                    self.get_logger().warning(
                        f"Invalid DockRobot feedback snapshot: {exc}"
                    )

        try:
            ctx.public_handle.publish_feedback(
                feedback_message.feedback
            )
        except Exception as exc:
            self.get_logger().warning(
                f"Feedback forwarding failed for {ctx.action_type}: {exc}"
            )
    async def _wait_for_public_canceling(
        self,
        public_handle,
        timeout_sec=1.0,
    ):
        """Wait asynchronously for the public Action Server cancel transition."""
        future = Future(executor=self.executor)
        deadline = time.monotonic() + timeout_sec

        def check_public_status():
            if future.done():
                return

            status = public_handle.status

            if status == GoalStatus.STATUS_CANCELING:
                future.set_result(True)
            elif status != GoalStatus.STATUS_EXECUTING:
                future.set_result(False)
            elif time.monotonic() >= deadline:
                future.set_result(False)

        timer = self.create_timer(
            0.001,
            check_public_status,
            callback_group=self._callback_group,
        )

        try:
            check_public_status()
            return await future
        finally:
            timer.cancel()
            self.destroy_timer(timer)

    @staticmethod
    def _failure_result(action_type, message):
        action_class = ActionGateway.ACTIONS[action_type][0]
        result = action_class.Result()

        if action_type in ("navigate_to_pose", "navigate_through_poses"):
            # Navigation Result defines NONE=0 but has no UNKNOWN constant.
            # 1 is a Gateway-local generic failure code, not a Nav2 enum.
            result.error_code = 1
            result.error_msg = str(message)
        else:
            result.success = False
            result.error_code = getattr(result, "UNKNOWN", 999)
            result.error_msg = str(message)

        return result

    async def _execute(self, action_type, public_handle):
        """Forward one accepted public goal and mirror its terminal result."""
        with self._lock:
            ctx = self._active

        if (
            ctx is None
            or ctx.action_type != action_type
            or ctx.public_handle is not public_handle
        ):
            result = self._failure_result(
                action_type,
                "Gateway execution context is missing",
            )
            if public_handle.is_active:
                public_handle.abort()
            return result

        client = self._action_clients[action_type]

        try:
            # Availability was checked during public-goal admission. Do not
            # repeat the instantaneous readiness check here: discovery state
            # can fluctuate between admission and execution, and a false
            # negative would abort an already accepted public goal before the
            # internal request is even submitted.
            send_future = client.send_goal_async(
                public_handle.request,
                feedback_callback=(
                    lambda message: self._publish_feedback(ctx, message)
                ),
            )
            internal_handle = await send_future

            if not internal_handle.accepted:
                raise RuntimeError(
                    "Internal Action server rejected the goal"
                )

            with self._lock:
                ctx.internal_handle = internal_handle

                if ctx.cancel_requested and ctx.cancel_future is None:
                    try:
                        ctx.cancel_future = (
                            internal_handle.cancel_goal_async()
                        )
                    except Exception as exc:
                        self.get_logger().error(
                            "Could not forward pending cancellation: "
                            f"{exc}"
                        )

                if not self._core.mark_executing(ctx.goal_uuid):
                    raise RuntimeError(
                        "Gateway core rejected executing transition"
                    )

            self.get_logger().info(
                f"Internal {action_type} goal accepted; "
                f"public_goal_uuid={ctx.goal_uuid}"
            )

            wrapped_result = await internal_handle.get_result_async()

            with self._lock:
                cancel_requested = ctx.cancel_requested

            status = wrapped_result.status
            result = wrapped_result.result

            # The internal terminal status is authoritative. Never await the
            # cancel-service response here: it may arrive late or fail after
            # the internal goal has already reached a terminal state.
            internal_canceled = (
                cancel_requested
                and status == GoalStatus.STATUS_CANCELED
            )

            if status == GoalStatus.STATUS_SUCCEEDED:
                if cancel_requested:
                    # The internal operation completed successfully despite
                    # the public cancellation request. Do not report canceled.
                    public_handle.abort()
                else:
                    public_handle.succeed()

            elif status == GoalStatus.STATUS_CANCELED:
                if internal_canceled:
                    canceling_ready = (
                        await self._wait_for_public_canceling(
                            public_handle
                        )
                    )

                    if canceling_ready:
                        public_handle.canceled()
                    elif public_handle.is_active:
                        current_status = public_handle.status

                        if current_status == GoalStatus.STATUS_CANCELING:
                            public_handle.canceled()
                        elif current_status == GoalStatus.STATUS_EXECUTING:
                            self.get_logger().error(
                                "Public goal did not enter CANCELING "
                                "after accepted cancellation; aborting "
                                f"{action_type}"
                            )
                            public_handle.abort()
                        else:
                            self.get_logger().error(
                                "Public goal has unexpected status after "
                                f"internal cancellation: {current_status}"
                            )
                else:
                    public_handle.abort()

            else:
                public_handle.abort()

            self.get_logger().info(
                f"Finished {action_type}: internal_status={status}, "
                f"cancel_requested={cancel_requested}, "
                f"internal_canceled={internal_canceled}"
            )
            return result

        except Exception as exc:
            self.get_logger().error(
                f"Gateway execution failed for {action_type}: "
                f"{type(exc).__name__}: {exc}"
            )

            # Best-effort cancellation. Do not wait here: a broken internal
            # server must not prevent the public goal from being terminated.
            with self._lock:
                internal_handle = ctx.internal_handle
                if (
                    internal_handle is not None
                    and ctx.cancel_future is None
                ):
                    try:
                        ctx.cancel_future = (
                            internal_handle.cancel_goal_async()
                        )
                    except Exception as cancel_exc:
                        self.get_logger().error(
                            "Best-effort internal cancellation failed: "
                            f"{cancel_exc}"
                        )

            if public_handle.is_active:
                public_handle.abort()

            return self._failure_result(
                action_type,
                f"{type(exc).__name__}: {exc}",
            )

        finally:
            with self._lock:
                if self._active is ctx:
                    self._active = None

                # finish() is UUID guarded; it cannot release a later goal.
                self._core.finish(ctx.goal_uuid)

            self.get_logger().info(
                f"Released Gateway operation {action_type}, "
                f"public_goal_uuid={ctx.goal_uuid}"
            )

    def _publish_status(self):
        """Publish a periodic, fail-closed operation snapshot for Coordinator."""
        with self._lock:
            snapshot = self._core.active_operation()
            ctx = self._active
            docking_feedback = (
                dict(ctx.docking_feedback)
                if (
                    ctx is not None
                    and snapshot is not None
                    and ctx.goal_uuid == snapshot.goal_uuid
                    and ctx.action_type == "dock_robot"
                    and ctx.docking_feedback is not None
                )
                else None
            )

        if snapshot is None:
            payload = {
                "action_type": "none",
                "goal_uuid": "",
                "phase": "idle",
                "cancel_requested": False,
                "docking_feedback": None,
            }
        else:
            payload = {
                "action_type": snapshot.action_type,
                "goal_uuid": snapshot.goal_uuid or "",
                "phase": snapshot.phase,
                "cancel_requested": snapshot.cancel_requested,
                "docking_feedback": docking_feedback,
            }

        message = String()
        message.data = json.dumps(payload, separators=(",", ":"))
        self._status_pub.publish(message)

    def destroy_node(self):
        with self._lock:
            ctx = self._active
            if ctx is not None and ctx.internal_handle is not None:
                try:
                    ctx.internal_handle.cancel_goal_async()
                except Exception as exc:
                    self.get_logger().warning(
                        f"Shutdown cancellation request failed: {exc}"
                    )

        self._status_timer.cancel()

        for server in self._servers.values():
            server.destroy()

        for client in self._action_clients.values():
            client.destroy()

        self._core.reset()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = ActionGateway()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
