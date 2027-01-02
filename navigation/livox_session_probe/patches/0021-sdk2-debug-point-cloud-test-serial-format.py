#!/usr/bin/env python3
"""Use a bounded unsigned format for race-test serial numbers."""

from pathlib import Path
import subprocess
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
RELATIVE_PATH = Path("sdk_core/tests/debug_point_cloud_lifecycle_test.cpp")
BACKUP_SUFFIX = ".0021_debug_point_cloud_test_serial_format.bak"

OLD = '''    std::snprintf(serial, sizeof(serial), "RACE%03lu",
                  static_cast<unsigned long>(i));'''
NEW = '''    std::snprintf(serial, sizeof(serial), "RACE%03u",
                  static_cast<unsigned int>(i));'''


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
    if original.count(OLD) != 1 or original.count(NEW) != 0:
        print("EXPECTED_SERIAL_FORMAT_ANCHOR_MISMATCH", file=sys.stderr)
        return 2

    updated = original.replace(OLD, NEW, 1)
    if updated.count(NEW) != 1:
        print("PATCH_CONTENT_VALIDATION_FAILED", file=sys.stderr)
        return 2

    # Preserve the exact pre-patch bytes before changing the test source.
    backup.write_bytes(target.read_bytes())
    target.write_text(updated, encoding="utf-8")

    if target.read_text(encoding="utf-8") != updated:
        print("POST_WRITE_VALIDATION_FAILED", file=sys.stderr)
        return 3

    print("PATCH_0021_APPLIED")
    print("UPDATED {}".format(RELATIVE_PATH.as_posix()))
    print("BACKUP  {}".format(backup.relative_to(sdk).as_posix()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
