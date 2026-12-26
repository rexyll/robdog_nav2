#!/usr/bin/env bash
# Build pinned Livox SDK2, Livox ROS Driver2 and Intel's patched Point-LIO in one Jazzy workspace.
# Usage: scripts/build_point_lio_jazzy.sh [workspace_root]
set -euo pipefail

WORKSPACE="$HOME/robodog_nav2_ws"
if [[ "$#" -gt 0 ]]; then
  WORKSPACE="$1"
fi
POINTLIO_DIR="$WORKSPACE/src/point_lio"
DRIVER_DIR="$WORKSPACE/src/livox_ros_driver2"
# Keep the standalone SDK source outside the entire colcon workspace:
# Driver2's build.sh invokes colcon from the workspace root, whose default
# package discovery also traverses sibling directories such as workspace/vendor.
SDK_SOURCE_ROOT="${WORKSPACE}_external"
SDK_DIR="$SDK_SOURCE_ROOT/Livox-SDK2"

POINTLIO_BASE="97b0042e397ec71c327966abebff9b4b7e2c154a"
DRIVER_COMMIT="13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
SDK_COMMIT="f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BUILD_JOBS="$(printenv BUILD_JOBS || echo 2)"

if [[ ! -f /opt/ros/jazzy/setup.bash ]]; then
  echo "ERROR: ROS 2 Jazzy is not installed at /opt/ros/jazzy." >&2
  exit 2
fi

if [[ ! -f "$POINTLIO_DIR/.git/robodog-intel-patches.lock" ]]; then
  echo "ERROR: pinned Point-LIO source/patch lock missing. Run prepare_point_lio_intel_ros2.sh first." >&2
  exit 3
fi
grep -Fxq "upstream=$POINTLIO_BASE" "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "patches=0001,0002,0003,0004,0005,0006,0007,0008,0009,0010" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0007_commit=fc446cc2c6a71de764c7f5da66ff7c7e08735f0b" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0008_commit=bcdd4e0ac360e71d5d913130891e41bcd1404a0c" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0009_commit=64b5d84ebef95a6260ca56423b10a1d41c31c95e" \
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
grep -Fxq "project_patch_0010_commit=00fe465a8b524b823c06befc063083074ce9afe7" \\
  "$POINTLIO_DIR/.git/robodog-intel-patches.lock"
if [[ "$(git -C "$POINTLIO_DIR" rev-list --count