#!/usr/bin/env python3
"""Single-goal ROS 2 Action proxy for Nav2 DockRobot and UndockRobot."""

from dataclasses import dataclass
import threading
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

from action_msgs.msg import GoalStatus
from nav2_msgs.action import DockRobot, UndockRobot


@dataclass
class _ProxyContext:
    kind: str
    public_handle: object
    internal_handle: Optional[object] = None
    cancel_requested: bool = False
    cancel_future: Optional[object] = None


class DockingActionProxy(Node):
    """Expose public docking actions and forward them to private actions.

    This node deliberately does not grant velocity authority. The velocity
    coordinator is a separate integration step after proxy tests pass.
    """

    def __init__(self, parameter_overrides=None):
        super().__init__(
            "docking_action_proxy",
            parameter_overrides=parameter_overrides,
        )

        self.declare_parameter("dock_action_name", "dock_robot")
        self.declare_parameter("undock_action_name", "undock_robot")
        self.declare_parameter(
            "internal_dock_action_name",
            "/docking_server_internal/dock_robot",
        )
        self.declare_parameter(
            "internal_undock_action_name",
            "/docking_server_internal/undock_robot",
        )

        dock_name = str(self.get_parameter("dock_action_name").value)
        undock_name = str(self.get_parameter("undock_action_name").value)
        internal_dock_name = str(
            self.get_parameter("internal_dock_action_name").value
        )
        internal_undock_name = str(
            self.get_parameter("internal_undock_action_name").value
        )

        self._callback_group = ReentrantCallbackGroup()
        self._lock = threading.RLock()
        self._reserved = False
        self._reserved_kind = None
        self._active: Optional[_ProxyContext] = None

        self._dock_client = ActionClient(
            self,
            DockRobot,
            internal_dock_name,
            callback_group=self._callback_group,
        )
        self._undock_client = ActionClient(
            self,
            UndockRobot,
            internal_undock_name,
            callback_group=self._callback_group,
        )

        self._dock_server = ActionServer(
            self,
            DockRobot,
            dock_name,
            execute_callback=self._execute_dock,
            goal_callback=lambda request: self._goal_request("dock", request),
            handle_accepted_callback=(
                lambda handle: self._handle_accepted("dock", handle)
            ),
            cancel_callback=lambda handle: self._cancel("dock", handle),
            callback_group=self._callback_group,
        )

        self._undock_server = ActionServer(
            self,
            UndockRobot,
            undock_name,
            execute_callback=self._execute_undock,
            goal_callback=lambda request: self._goal_request(
                "undock", request
            ),
            handle_accepted_callback=(
                lambda handle: self._handle_accepted("undock", handle)
            ),
            cancel_callback=lambda handle: self._cancel("undock", handle),
            callback_group=self._callback_group,
        )

        self.get_logger().info(
            "Docking Action proxy ready: "
            f"public=({dock_name}, {undock_name}), "
            f"internal=({internal_dock_name}, {internal_undock_name}); "
            "single-goal policy enabled; velocity authority disabled"
        )

    async def _execute_dock(self, public_handle):
        return await self._execute("dock", public_handle)

    async def _execute_undock(self, public_handle):
        return await self._execute("undock", public_handle)

    def _client_for(self, kind):
        if kind == "dock":
            return self._dock_client
        if kind == "undock":
            return self._undock_client
        raise ValueError(f"unknown action kind: {kind}")

    def _goal_request(self, kind, _request):
        with self._lock:
            if self._reserved or self._active is not None:
                self.get_logger().warning(
                    f"Rejecting concurrent {kind} goal: another goal is active"
                )
                return GoalResponse.REJECT

            client = self._client_for(kind)
            if not client.server_is_ready():
                self.get_logger().warning(
                    f"Rejecting {kind} goal: internal Action server unavailable"
                )
                return GoalResponse.REJECT

            self._reserved = True
            self._reserved_kind = kind
            return GoalResponse.ACCEPT

    def _handle_accepted(self, kind, public_handle):
        with self._lock:
            if not self._reserved or self._reserved_kind != kind:
                self.get_logger().error(
                    "Accepted goal has no matching reservation; aborting"
                )
                # Execute the callback so it can return the failure result.
                # Do not set the result Future directly from this callback.
                public_handle.execute()
                return

            self._active = _ProxyContext(
                kind=kind,
                public_handle=public_handle,
            )

        public_handle.execute()

    def _cancel(self, kind, public_handle):
        with self._lock:
            ctx = self._active
            if (
                ctx is None
                or ctx.kind != kind
                or bytes(ctx.public_handle.goal_id.uuid)
                != bytes(public_handle.goal_id.uuid)
            ):
                return CancelResponse.REJECT

            ctx.cancel_requested = True

            # If the internal goal already exists, request its cancellation.
            # If it does not exist yet, _execute() will do so after goal ack.
            if ctx.internal_handle is not None and ctx.cancel_future is None:
                ctx.cancel_future = (
                    ctx.internal_handle.cancel_goal_async()
                )

            return CancelResponse.ACCEPT

    @staticmethod
    def _failure_result(kind, message):
        result_type = DockRobot.Result if kind == "dock" else UndockRobot.Result
        result = result_type()
        result.success = False
        result.error_code = result.UNKNOWN
        result.error_msg = str(message)
        return result

    def _publish_feedback(self, ctx, feedback_message):
        with self._lock:
            if (
                self._active is not ctx
                or ctx.cancel_requested
                or not ctx.public_handle.is_active
            ):
                return

        try:
            ctx.public_handle.publish_feedback(feedback_message.feedback)
        except Exception as exc:
            self.get_logger().warning(
                f"Could not forward {ctx.kind} feedback: {exc}"
            )

    async def _execute(self, kind, public_handle):
        with self._lock:
            ctx = self._active

        if (
            ctx is None
            or ctx.kind != kind
            or ctx.public_handle is not public_handle
        ):
            result = self._failure_result(
                kind, "proxy execution context missing"
            )
            public_handle.abort()
            return result

        client = self._client_for(kind)

        try:
            if not client.server_is_ready():
                raise RuntimeError("internal Action server is unavailable")

            feedback_callback = (
                lambda msg: self._publish_feedback(ctx, msg)
            )

            send_future = client.send_goal_async(
                public_handle.request,
                feedback_callback=feedback_callback,
            )
            internal_handle = await send_future

            if not internal_handle.accepted:
                result = self._failure_result(
                    kind, "internal Docking Server rejected the goal"
                )
                public_handle.abort()
                return result

            with self._lock:
                ctx.internal_handle = internal_handle
                if ctx.cancel_requested and ctx.cancel_future is None:
                    ctx.cancel_future = (
                        internal_handle.cancel_goal_async()
                    )

            result_future = internal_handle.get_result_async()
            wrapped_result = await result_future

            with self._lock:
                cancel_requested = ctx.cancel_requested
                cancel_future = ctx.cancel_future

            cancel_accepted = False
            if cancel_future is not None:
                try:
                    cancel_response = await cancel_future
                    cancel_accepted = bool(
                        getattr(cancel_response, "goals_canceling", [])
                    )
                except Exception as exc:
                    self.get_logger().error(
                        f"Internal cancel request failed: {exc}"
                    )

            result = wrapped_result.result
            status = wrapped_result.status

            if status == GoalStatus.STATUS_SUCCEEDED:
                if cancel_requested:
                    # The upstream action completed despite an external
                    # cancellation request. Do not report cancellation.
                    public_handle.abort()
                else:
                    public_handle.succeed()

            elif status == GoalStatus.STATUS_CANCELED:
                if cancel_requested and cancel_accepted:
                    public_handle.canceled()
                else:
                    public_handle.abort()

            else:
                public_handle.abort()

            return result

        except Exception as exc:
            # Best-effort cancellation if the internal goal was accepted.
            # Do not await the cancel response here: exception cleanup must
            # not hang if the internal action server is unhealthy.
            with self._lock:
                internal_handle = ctx.internal_handle
                cancel_future = ctx.cancel_future
                if internal_handle is not None and cancel_future is None:
                    try:
                        ctx.cancel_future = (
                            internal_handle.cancel_goal_async()
                        )
                        cancel_future = ctx.cancel_future
                    except Exception as cancel_exc:
                        self.get_logger().error(
                            "Best-effort internal cancellation failed: "
                            f"{type(cancel_exc).__name__}: {cancel_exc}"
                        )

            if cancel_future is not None:
                self.get_logger().warning(
                    f"{kind} proxy failed; internal cancellation was "
                    "already requested or has now been requested"
                )

            self.get_logger().error(
                f"{kind} Action proxy failed: {type(exc).__name__}: {exc}"
            )
            result = self._failure_result(
                kind, f"Action proxy failure: {type(exc).__name__}: {exc}"
            )
            if public_handle.is_active:
                public_handle.abort()
            return result

        finally:
            with self._lock:
                if self._active is ctx:
                    self._active = None
                self._reserved = False
                self._reserved_kind = None

    def destroy_node(self):
        # Best-effort internal cancellation before tearing down the clients.
        with self._lock:
            ctx = self._active
            if ctx is not None and ctx.internal_handle is not None:
                try:
                    ctx.internal_handle.cancel_goal_async()
                except Exception:
                    pass

        self._dock_server.destroy()
        self._undock_server.destroy()
        self._dock_client.destroy()
        self._undock_client.destroy()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = DockingActionProxy()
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
