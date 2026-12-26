#!/usr/bin/env bash
# Prepare the pinned Intel ROS 2 Jazzy Point-LIO port on a pristine upstream tree.
# Usage: scripts/prepare_point_lio_intel_ros2.sh [workspace_root]
set -euo pipefail

WORKSPACE="$HOME/robodog_nav2_ws"
if [[ "$#" -gt 0 ]]; then
  WORKSPACE="$1"
fi
POINTLIO_DIR="$WORKSPACE/src/point_lio"
UPSTREAM_URL="https://github.com/hku-mars/Point-LIO.git"
UPSTREAM_COMMIT="97b0042e397ec71c327966abebff9b4b7e2c154a"
INTEL_BASE="https://raw.githubusercontent.com/open-edge-platform/edge-ai-suites/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches"
LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005,0006,0007,0008,0009
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836
project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae
project_patch_0007_commit=fc446cc2c6a71de764c7f5da66ff7c7e08735f0b
project_patch_0008_commit=bcdd4e0ac360e71d5d913130891e41bcd1404a0c
project_patch_0009_commit=64b5d84ebef95a6260ca56423b10a1d41c31c95e"
TEN_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005,0006,0007,0008,0009,0010
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836
project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae
project_patch_0007_commit=fc446cc2c6a71de764c7f5da66ff7c7e08735f0b
project_patch_0008_commit=bcdd4e0ac360e71d5d913130891e41bcd1404a0c
project_patch_0009_commit=64b5d84ebef95a6260ca56423b10a1d41c31c95e
project_patch_0010_commit=00fe465a8b524b823c06befc063083074ce9afe7"
EIGHT_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005,0006,0007,0008
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836
project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae
project_patch_0007_commit=fc446cc2c6a71de764c7f5da66ff7c7e08735f0b
project_patch_0008_commit=bcdd4e0ac360e71d5d913130891e41bcd1404a0c"
SEVEN_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005,0006,0007
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836
project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae
project_patch_0007_commit=fc446cc2c6a71de764c7f5da66ff7c7e08735f0b"
SIX_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005,0006
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_0005_commit=f3b380151277c756a3220855f552ba3d2a146836
project_patch_0006_commit=d27c1279e8107dc5c14878425a8e16be0e1836ae"
FIVE_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004,0005
project_patch_repo=rexyll/robdog_nav2
project_patch_0004_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c
project_patch_commit=f3b380151277c756a3220855f552ba3d2a146836"
FOUR_PATCH_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003,0004
project_patch_repo=rexyll/robdog_nav2
project_patch_commit=206f15aad3ae14296ce6e63f160d49bd5aced59c"
LEGACY_LOCK_CONTENT="upstream=97b0042e397ec71c327966abebff9b4b7e2c154a
intel_repo=decbb06fc1b746b229957b66b92ab972e1f05609
patches=0001,0002,0003"
PROJECT_PATCH_0004_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/206f15aad3ae14296ce6e63f160d49bd5aced59c/patches/point_lio/0004-Add-typed-state-layout-and-filter-readback-test.patch"
PROJECT_PATCH_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/f3b380151277c756a3220855f552ba3d2a146836/patches/point_lio/0005-Bind-LiDAR-frame-profiling-metadata.patch"
PROJECT_PATCH_0006_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/d27c1279e8107dc5c14878425a8e16be0e1836ae/patches/point_lio/0006-Add-canonical-state-codec-and-covariance-mapping.patch"
PROJECT_PATCH_0007_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/fc446cc2c6a71de764c7f5da66ff7c7e08735f0b/patches/point_lio/0007-Add-owner-thread-filter-runtime-facade.patch"
PROJECT_PATCH_0008_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/bcdd4e0ac360e71d5d913130891e41bcd1404a0c/patches/point_lio/0008-Add-owner-thread-fail-closed-output-gate.patch"
PROJECT_PATCH_0009_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/64b5d84ebef95a6260ca56423b10a1d41c31c95e/patches/point_lio/0009-Wire-fail-closed-output-gate-into-publishers.patch"
PROJECT_PATCH_0010_URL="https://raw.githubusercontent.com/rexyll/robdog_nav2/00fe465a8b524b823c06befc063083074ce9afe7/patches/point_lio/0010-Bind-live-filters-to-owner-thread-runtime-facade.patch"

apply_project_patch_0005() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Bind LiDAR frame and profiling metadata"
}

apply_project_patch_0006() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Add canonical Point-LIO state codec"
}

apply_project_patch_0007() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Add owner-thread Point-LIO filter facade"
}

apply_project_patch_0008() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Add fail-closed Point-LIO output gate"
}

apply_project_patch_0009() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Wire fail-closed gate into Point-LIO publishers"
}

apply_project_patch_0010() {
  local patch_path="$1"
  git -C "$POINTLIO_DIR" apply --index "$patch_path"
  git -C "$POINTLIO_DIR" \
    -c user.name="RobDog Nav2 Patch Preparation" \
    -c user.email="robodog-nav2-patch-prep@users.noreply.github.com" \
    commit -m "Bind live Point-LIO filters to owner-thread facade"
}

mkdir -p "$WORKSPACE/src"
CLONED_NEW_TREE=0
if [[ ! -e "$POINTLIO_DIR" ]]; then
  git clone --branch point-lio-with-grid-map --no-checkout "$UPSTREAM_URL" "$POINTLIO_DIR"
  git -C "$POINTLIO_DIR" checkout --detach "$UPSTREAM_COMMIT"
  CLONED_NEW_TREE=1
fi

if [[ ! -d "$POINTLIO_DIR/.git" ]]; then
  echo "ERROR: $POINTLIO_DIR exists but is not a Git checkout." >&2
  exit 2
fi

LOCK_FILE="$POINTLIO_DIR/.git/robodog-intel-patches.lock"
if [[ -f "$LOCK_FILE" ]]; then
  EXISTING_LOCK="$(cat "$LOCK_FILE")"
  if [[ "$EXISTING_LOCK" == "$TEN_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 10 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: ten-patch lock does not match a clean ten-commit Point-LIO tree." >&2
      exit 3
    fi
    echo "Point-LIO source and ten-patch series already prepared."
    git -C "$POINTLIO_DIR" log -10 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: nine-patch lock does not match a clean nine-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified nine-patch Point-LIO checkout with project patch 0010."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0010_URL" \
      --output "$TMP_UPGRADE/0010-pointlio-runtime-facade.patch"
    git -C "$POINTLIO_DIR" apply --check "$TMP_UPGRADE/0010-pointlio-runtime-facade.patch"
    apply_project_patch_0010 "$TMP_UPGRADE/0010-pointlio-runtime-facade.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 10 ]]; then
      echo "ERROR: project patch 0010 did not leave the expected clean ten-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$TEN_PATCH_LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patch 0010 applied successfully."
    git -C "$POINTLIO_DIR" log -10 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$EIGHT_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 8 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: eight-patch lock does not match a clean eight-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified eight-patch Point-LIO checkout with project patch 0009."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patch 0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patch 0009 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$SEVEN_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 7 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: seven-patch lock does not match a clean seven-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified seven-patch Point-LIO checkout with project patch 0008."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
      --output "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    apply_project_patch_0008 "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patches 0008/0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patch 0008 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$SIX_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 6 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: six-patch lock does not match a clean six-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified six-patch Point-LIO checkout with project patch 0007."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0007_URL" \
      --output "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    apply_project_patch_0007 "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
      --output "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    apply_project_patch_0008 "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patches 0007/0008/0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patches 0007/0008/0009 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$FIVE_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 5 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: five-patch lock does not match a clean five-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified five-patch Point-LIO checkout with project patch 0006."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0006_URL" \
      --output "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    apply_project_patch_0006 "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0007_URL" \
      --output "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    apply_project_patch_0007 "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
      --output "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    apply_project_patch_0008 "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patches 0006/0007/0008/0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patches 0006, 0007, 0008 and 0009 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$FOUR_PATCH_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 4 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: four-patch lock does not match a clean four-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified four-patch Point-LIO checkout with project patch 0005."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_URL" \
      --output "$TMP_UPGRADE/0005-pointlio-lidar-frame.patch"
    apply_project_patch_0005 "$TMP_UPGRADE/0005-pointlio-lidar-frame.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0006_URL" \
      --output "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    apply_project_patch_0006 "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0007_URL" \
      --output "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    apply_project_patch_0007 "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
      --output "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    apply_project_patch_0008 "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patches 0005/0006/0007/0008/0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patches 0005, 0006, 0007, 0008 and 0009 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  if [[ "$EXISTING_LOCK" == "$LEGACY_LOCK_CONTENT" ]]; then
    if [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 3 ]] ||
       [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
      echo "ERROR: legacy three-patch lock does not match a clean three-commit Point-LIO tree." >&2
      echo "Refusing to alter an unknown or dirty checkout." >&2
      exit 3
    fi
    echo "Upgrading the verified three-patch Point-LIO checkout with project patches 0004 and 0005."
    TMP_UPGRADE="$(mktemp -d)"
    trap 'rm -rf "$TMP_UPGRADE"' EXIT
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0004_URL" \
      --output "$TMP_UPGRADE/0004-pointlio-state-layout.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_URL" \
      --output "$TMP_UPGRADE/0005-pointlio-lidar-frame.patch"
    git -C "$POINTLIO_DIR" am --keep-cr "$TMP_UPGRADE/0004-pointlio-state-layout.patch"
    apply_project_patch_0005 "$TMP_UPGRADE/0005-pointlio-lidar-frame.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0006_URL" \
      --output "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    apply_project_patch_0006 "$TMP_UPGRADE/0006-pointlio-state-codec.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0007_URL" \
      --output "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    apply_project_patch_0007 "$TMP_UPGRADE/0007-pointlio-runtime-facade.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
      --output "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    apply_project_patch_0008 "$TMP_UPGRADE/0008-pointlio-output-gate.patch"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
      --output "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    apply_project_patch_0009 "$TMP_UPGRADE/0009-pointlio-output-gate-publishers.patch"
    if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
       [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
      echo "ERROR: project patches 0004/0005/0006/0007/0008/0009 did not leave the expected clean nine-patch tree." >&2
      exit 6
    fi
    printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
    echo "Point-LIO project patches 0004, 0005, 0006, 0007, 0008 and 0009 applied successfully."
    git -C "$POINTLIO_DIR" log -9 --oneline
    exit 0
  fi
  echo "ERROR: existing Point-LIO patch lock does not match a recognized source set." >&2
  exit 3
fi

CURRENT_HEAD="$(git -C "$POINTLIO_DIR" rev-parse HEAD)"
if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]]; then
  echo "ERROR: Point-LIO checkout is dirty; refusing to apply vendor patches." >&2
  exit 5
fi

# Recover the known interruption point after Intel patch 0001. Download the
# entire remaining nine-patch preparation series before changing HEAD, so a
# transient HTTP failure cannot strand the checkout halfway through git am.
PATCH_COUNT="$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)"
if [[ "$CURRENT_HEAD" == "d956f37b254f46da3014c1dc4aeff51d7cd186cf" ]]; then
  if [[ "$PATCH_COUNT" -ne 1 ]] ||
     [[ "$(git -C "$POINTLIO_DIR" show -s --format=%s HEAD)" != "Port Point-LIO to ROS2 and add benchmarking instrumentation" ]]; then
    echo "ERROR: patch-0001 recovery candidate does not match the pinned first commit." >&2
    exit 7
  fi

  echo "Resuming the verified clean checkout after Intel patch 0001."
  git -C "$POINTLIO_DIR" config user.name "RobDog Nav2 Patch Preparation"
  git -C "$POINTLIO_DIR" config user.email "robodog-nav2-patch-prep@users.noreply.github.com"
  TMP_RESUME="$(mktemp -d)"
  trap 'rm -rf "$TMP_RESUME"' EXIT

  download_patch() {
    local url="$1"
    local output="$2"
    curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 \
      "$url" --output "$output"
  }

  echo "Downloading all remaining pinned patches before applying any."
  download_patch "$INTEL_BASE/0002-Reformat-sources-to-match-the-project-s-real-clang-f.patch" "$TMP_RESUME/0002.patch"
  download_patch "$INTEL_BASE/0003-Fix-early-loop-exit-and-a-distance-threshold-typo.patch" "$TMP_RESUME/0003.patch"
  download_patch "$PROJECT_PATCH_0004_URL" "$TMP_RESUME/0004.patch"
  download_patch "$PROJECT_PATCH_URL" "$TMP_RESUME/0005.patch"
  download_patch "$PROJECT_PATCH_0006_URL" "$TMP_RESUME/0006.patch"
  download_patch "$PROJECT_PATCH_0007_URL" "$TMP_RESUME/0007.patch"
  download_patch "$PROJECT_PATCH_0008_URL" "$TMP_RESUME/0008.patch"
  download_patch "$PROJECT_PATCH_0009_URL" "$TMP_RESUME/0009.patch"

  echo "Applying pinned Intel patches 0002 and 0003."
  git -C "$POINTLIO_DIR" am --keep-cr "$TMP_RESUME/0002.patch"
  git -C "$POINTLIO_DIR" am --keep-cr "$TMP_RESUME/0003.patch"
  echo "Applying pinned project patch 0004."
  git -C "$POINTLIO_DIR" am --keep-cr "$TMP_RESUME/0004.patch"
  apply_project_patch_0005 "$TMP_RESUME/0005.patch"
  apply_project_patch_0006 "$TMP_RESUME/0006.patch"
  apply_project_patch_0007 "$TMP_RESUME/0007.patch"
  apply_project_patch_0008 "$TMP_RESUME/0008.patch"
  apply_project_patch_0009 "$TMP_RESUME/0009.patch"

  if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
     [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
    echo "ERROR: resumed preparation did not leave the expected clean nine-patch tree." >&2
    exit 6
  fi
  printf '%s\\n' "$LOCK_CONTENT" > "$LOCK_FILE"
  echo "Resumed Point-LIO preparation completed: nine-patch lock written."
  git -C "$POINTLIO_DIR" log -9 --oneline
  exit 0
fi

if [[ "$CURRENT_HEAD" != "$UPSTREAM_COMMIT" ]]; then
  echo "ERROR: expected pristine upstream $UPSTREAM_COMMIT, got $CURRENT_HEAD." >&2
  echo "Refusing to reset or overwrite an unknown Point-LIO tree." >&2
  exit 4
fi

# git am needs a committer identity. Keep this scoped to the disposable
# Point-LIO clone; never alter the user's global Git configuration.
git -C "$POINTLIO_DIR" config user.name "RobDog Nav2 Patch Preparation"
git -C "$POINTLIO_DIR" config user.email "robodog-nav2-patch-prep@users.noreply.github.com"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

for patch in \
  "0001-Port-Point-LIO-to-ROS2-and-add-benchmarking-instrume.patch" \
  "0002-Reformat-sources-to-match-the-project-s-real-clang-f.patch" \
  "0003-Fix-early-loop-exit-and-a-distance-threshold-typo.patch"
do
  echo "Downloading pinned patch: $patch"
  curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 \
    "$INTEL_BASE/$patch" \
    --output "$TMP_DIR/$patch"
  echo "Applying patch: $patch"
  git -C "$POINTLIO_DIR" am --keep-cr "$TMP_DIR/$patch"
done

echo "Downloading pinned project patch 0004"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0004_URL" \
  --output "$TMP_DIR/0004-pointlio-state-layout.patch"
echo "Applying project patch 0004"
git -C "$POINTLIO_DIR" am --keep-cr "$TMP_DIR/0004-pointlio-state-layout.patch"

echo "Downloading pinned project patch 0005"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_URL" \
  --output "$TMP_DIR/0005-pointlio-lidar-frame.patch"
echo "Applying project patch 0005"
apply_project_patch_0005 "$TMP_DIR/0005-pointlio-lidar-frame.patch"

echo "Downloading pinned project patch 0006"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0006_URL" \
  --output "$TMP_DIR/0006-pointlio-state-codec.patch"
echo "Applying project patch 0006"
apply_project_patch_0006 "$TMP_DIR/0006-pointlio-state-codec.patch"
echo "Downloading project patch 0007"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0007_URL" \
  --output "$TMP_DIR/0007-pointlio-runtime-facade.patch"
echo "Applying project patch 0007"
apply_project_patch_0007 "$TMP_DIR/0007-pointlio-runtime-facade.patch"
echo "Downloading project patch 0008"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0008_URL" \
  --output "$TMP_DIR/0008-pointlio-output-gate.patch"
echo "Applying project patch 0008"
apply_project_patch_0008 "$TMP_DIR/0008-pointlio-output-gate.patch"
curl --fail --location --silent --show-error --retry 5 --retry-all-errors --retry-delay 2 "$PROJECT_PATCH_0009_URL" \
  --output "$TMP_DIR/0009-pointlio-output-gate-publishers.patch"
apply_project_patch_0009 "$TMP_DIR/0009-pointlio-output-gate-publishers.patch"

if [[ -n "$(git -C "$POINTLIO_DIR" status --porcelain)" ]] ||
   [[ "$(git -C "$POINTLIO_DIR" rev-list --count "$UPSTREAM_COMMIT"..HEAD)" -ne 9 ]]; then
  echo "ERROR: patch application did not leave the expected clean nine-patch worktree." >&2
  exit 6
fi

printf '%s\n' "$LOCK_CONTENT" > "$LOCK_FILE"
echo "Pinned Intel ROS 2 and nine-patch project series applied successfully."
git -C "$POINTLIO_DIR" log -9 --oneline
