#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM_URL="https://github.com/ros-navigation/navigation2.git"
UPSTREAM_COMMIT="58e4019eb149ed4387938d9cd13f38659b86f754"
PATCH_FILE="$ROOT/third_party/nav2_collision_monitor-lifecycle-process-mutex.patch"
LICENSE_FILE="$ROOT/third_party/navigation2-LICENSE.txt"
DEST="$ROOT/src/nav2_collision_monitor"

for required in "$PATCH_FILE" "$LICENSE_FILE"; do
  if [[ ! -f "$required" ]]; then
    echo "ERROR: required integration file is missing: $required" >&2
    exit 2
  fi
done

if [[ -e "$DEST" ]]; then
  echo "ERROR: $DEST already exists; refusing to overwrite or remove it." >&2
  echo "Inspect the existing directory before retrying." >&2
  exit 2
fi

WORK_DIR="$(mktemp -d "\${TMPDIR:-/tmp}/robodog-nav2-cm.XXXXXX")"
trap 'rm -rf "$WORK_DIR"' EXIT
CHECKOUT="$WORK_DIR/navigation2"

git init "$CHECKOUT"
git -C "$CHECKOUT" remote add origin "$UPSTREAM_URL"
git -C "$CHECKOUT" fetch --depth 1 --filter=blob:none origin "$UPSTREAM_COMMIT"
git -C "$CHECKOUT" sparse-checkout init --cone
git -C "$CHECKOUT" sparse-checkout set nav2_collision_monitor
git -C "$CHECKOUT" checkout --detach FETCH_HEAD

ACTUAL_COMMIT="$(git -C "$CHECKOUT" rev-parse HEAD)"
if [[ "$ACTUAL_COMMIT" != "$UPSTREAM_COMMIT" ]]; then
  echo "ERROR: upstream checkout mismatch: $ACTUAL_COMMIT" >&2
  exit 3
fi

if ! cmp -s "$CHECKOUT/LICENSE" "$LICENSE_FILE"; then
  echo "ERROR: upstream root LICENSE does not match the recorded license copy." >&2
  exit 3
fi

git -C "$CHECKOUT" apply --check "$PATCH_FILE"
git -C "$CHECKOUT" apply "$PATCH_FILE"

PACKAGE_XML="$CHECKOUT/nav2_collision_monitor/package.xml"
if ! grep -q '<name>nav2_collision_monitor</name>' "$PACKAGE_XML"; then
  echo "ERROR: expected nav2_collision_monitor package was not found." >&2
  exit 4
fi
if ! grep -q 'std::mutex process_mutex_' \
  "$CHECKOUT/nav2_collision_monitor/include/nav2_collision_monitor/collision_monitor_node.hpp"; then
  echo "ERROR: lifecycle/process mutex patch was not applied." >&2
  exit 4
fi

mkdir -p "$(dirname "$DEST")"
cp -a "$CHECKOUT/nav2_collision_monitor" "$DEST"
cat > "$DEST/.robodog_nav2_collision_monitor_source" <<EOF
upstream_url=$UPSTREAM_URL
upstream_commit=$UPSTREAM_COMMIT
patch=third_party/nav2_collision_monitor-lifecycle-process-mutex.patch
EOF

echo "Prepared patched nav2_collision_monitor at: $DEST"
echo "Upstream commit: $ACTUAL_COMMIT"
echo "The package source is generated and intentionally git-ignored."
