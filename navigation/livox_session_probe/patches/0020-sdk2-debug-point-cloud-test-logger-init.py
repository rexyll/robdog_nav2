#!/usr/bin/env python3
"""Initialize and release the SDK logger in the debug point-cloud lifecycle test."""

from pathlib import Path
import subprocess
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
RELATIVE_PATH = Path("sdk_core/tests/debug_point_cloud_lifecycle_test.cpp")
BACKUP_SUFFIX = ".0020_debug_point_cloud_test_logger_init.bak"

OLD_INCLUDE = '#include "debug_point_cloud_handler/debug_point_cloud_manager.h"'
NEW_INCLUDE = OLD_INCLUDE + '\n#include "base/logging.h"'

OLD_MAIN = """int main() {
  if (!TestDirectHandlerLifecycle()) return 1;
  if (!TestManagerLifecycleAndUnknownHandles()) return 2;
  if (!TestConcurrentManagerAccess()) return 3;
  if (!TestFailedOpenCanRetryAndFailsClosed()) return 4;
  std::puts("debug point-cloud lifecycle tests passed");
  return 0;
}"""

NEW_MAIN = """int main() {
  InitLogger();

  int result = 0;
  if (!TestDirectHandlerLifecycle()) {
    result = 1;
  } else if (!TestManagerLifecycleAndUnknownHandles()) {
    result = 2;
  } else if (!TestConcurrentManagerAccess()) {
    result = 3;
  } else if (!TestFailedOpenCanRetryAndFailsClosed()) {
    result = 4;
  }

  if (result == 0) {
    std::puts("debug point-cloud lifecycle tests passed");
  }
  UninitLogger();
  return result;
}"""


def main():
    if len(sys.argv) != 2:
        print("usage: {} <Livox-SDK2-directory>".format(sys.argv[0]), file=sys.stderr)
        return 2

    sdk = Path(sys.argv[1]).expanduser().resolve()
    if not sdk.is_dir():
        print("SDK_DIRECTORY_NOT_FOUND: {}".format(sdk), file=sys.stderr)
        return 2

    head = subprocess.check_output(
        ["git", "-C", str(sdk), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != EXPECTED_HEAD:
        print("SDK_HEAD_MISMATCH: expected {}, got {}".format(EXPECTED_HEAD, head),
              file=sys.stderr)
        return 2

    target = sdk / RELATIVE_PATH
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    if not target.is_file():
        print("TARGET_NOT_FOUND: {}".format(target), file=sys.stderr)
        return 2
    if backup.exists():
        print("BACKUP_ALREADY_EXISTS: {}".format(backup), file=sys.stderr)
        return 2

    original = target.read_text(encoding="utf-8")
    if original.count(OLD_INCLUDE) != 1 or original.count(NEW_INCLUDE) != 0:
        print("EXPECTED_INCLUDE_ANCHOR_MISMATCH", file=sys.stderr)
        return 2
    if original.count(OLD_MAIN) != 1:
        print("EXPECTED_MAIN_ANCHOR_COUNT_MISMATCH: {}".format(original.count(OLD_MAIN)),
              file=sys.stderr)
        return 2

    updated = original.replace(OLD_INCLUDE, NEW_INCLUDE, 1)
    updated = updated.replace(OLD_MAIN, NEW_MAIN, 1)
    if updated.count(NEW_INCLUDE) != 1 or updated.count(NEW_MAIN) != 1:
        print("PATCH_CONTENT_VALIDATION_FAILED", file=sys.stderr)
        return 2

    # Preserve the exact pre-patch bytes before changing the test source.
    backup.write_bytes(target.read_bytes())
    target.write_text(updated, encoding="utf-8")

    written = target.read_text(encoding="utf-8")
    if written != updated:
        print("POST_WRITE_VALIDATION_FAILED", file=sys.stderr)
        return 3

    print("PATCH_0020_APPLIED")
    print("UPDATED {}".format(RELATIVE_PATH.as_posix()))
    print("BACKUP  {}".format(backup.relative_to(sdk).as_posix()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
