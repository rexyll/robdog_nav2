#!/usr/bin/env python3
"""Fix the stopped-handler test input to use a mutable byte buffer."""

from pathlib import Path
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
RELATIVE_PATH = Path("sdk_core/tests/debug_point_cloud_lifecycle_test.cpp")
BACKUP_SUFFIX = ".0019_debug_point_cloud_test_mutable_buffer.bak"
OLD = '''  if (!Check(!handler.StoreData(reinterpret_cast<uint8_t*>("x"), 1),
             "StoreData must reject data while stopped")) return false;'''
NEW = '''  uint8_t stopped_byte = static_cast<uint8_t>('x');
  if (!Check(!handler.StoreData(&stopped_byte, 1),
             "StoreData must reject data while stopped")) return false;'''


def main():
    if len(sys.argv) != 2:
        print("usage: {} <Livox-SDK2-directory>".format(sys.argv[0]), file=sys.stderr)
        return 2

    sdk = Path(sys.argv[1]).expanduser().resolve()
    if not sdk.is_dir():
        print("SDK_DIRECTORY_NOT_FOUND: {}".format(sdk), file=sys.stderr)
        return 2

    import subprocess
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
    if original.count(OLD) != 1:
        print("EXPECTED_TEST_ANCHOR_COUNT_MISMATCH: {}".format(original.count(OLD)),
              file=sys.stderr)
        return 2

    # Complete all validation before creating the backup or changing the target.
    backup.write_bytes(target.read_bytes())
    target.write_text(original.replace(OLD, NEW, 1), encoding="utf-8")

    updated = target.read_text(encoding="utf-8")
    if OLD in updated or updated.count(NEW) != 1:
        print("POST_WRITE_VALIDATION_FAILED", file=sys.stderr)
        return 3

    print("PATCH_0019_APPLIED")
    print("UPDATED {}".format(RELATIVE_PATH.as_posix()))
    print("BACKUP  {}".format(backup.relative_to(sdk).as_posix()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
