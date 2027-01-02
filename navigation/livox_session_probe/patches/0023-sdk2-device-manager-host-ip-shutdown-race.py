#!/usr/bin/env python3
"""Remove the premature DeviceManager detection_host_ip_ teardown write.

The detection I/O worker may still execute OnData() after StopDetection()
returns. The final assignment after all I/O worker joins is retained as the
single teardown write.
"""

from pathlib import Path
import subprocess
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
RELATIVE_PATH = Path("sdk_core/device_manager.cpp")
BACKUP_SUFFIX = ".0023_device_manager_host_ip_shutdown_race.bak"
ASSIGNMENT = b'  detection_host_ip_ = "";'
JOIN_MARKERS = (
    b"detection_io_thread_->StopAndJoin();",
    b"cmd_io_thread_->StopAndJoin();",
    b"data_io_thread_->StopAndJoin();",
)


def fail(message, code=2):
    print(message, file=sys.stderr)
    return code


def main():
    if len(sys.argv) != 2:
        return fail("usage: {} <Livox-SDK2-directory>".format(sys.argv[0]))

    sdk = Path(sys.argv[1]).expanduser().resolve()
    if not sdk.is_dir():
        return fail("SDK_DIRECTORY_NOT_FOUND: {}".format(sdk))

    try:
        head = subprocess.check_output(
            ["git", "-C", str(sdk), "rev-parse", "HEAD"], text=True
        ).strip()
    except subprocess.CalledProcessError as exc:
        return fail("GIT_HEAD_CHECK_FAILED: {}".format(exc))

    if head != EXPECTED_HEAD:
        return fail(
            "SDK_HEAD_MISMATCH: expected {}, got {}".format(EXPECTED_HEAD, head)
        )

    target = sdk / RELATIVE_PATH
    if not target.is_file():
        return fail("TARGET_NOT_FOUND: {}".format(target))

    backup = target.with_name(target.name + BACKUP_SUFFIX)
    original = target.read_bytes()

    # Preserve CRLF/LF and indentation by locating the exact assignment line.
    lines = original.splitlines(keepends=True)
    assignment_lines = [
        (index, line) for index, line in enumerate(lines)
        if line.rstrip(b"\r\n").strip() == ASSIGNMENT.strip()
    ]

    if len(assignment_lines) == 1:
        only_index = assignment_lines[0][0]
        joined_positions = [
            i for i, line in enumerate(lines)
            if any(marker in line for marker in JOIN_MARKERS)
        ]
        if (len(joined_positions) == 3
                and only_index > max(joined_positions)):
            print("PATCH_0023_ALREADY_APPLIED")
            print("RETAINED_POST_JOIN_ASSIGNMENT line={}".format(only_index + 1))
            return 0
        return fail("UNEXPECTED_SINGLE_ASSIGNMENT_POSITION")

    if len(assignment_lines) != 2:
        return fail(
            "EXPECTED_EXACTLY_TWO_ASSIGNMENTS: found {}".format(len(assignment_lines))
        )

    join_positions = {
        marker: [
            i for i, line in enumerate(lines) if marker in line
        ]
        for marker in JOIN_MARKERS
    }
    if any(len(positions) != 1 for positions in join_positions.values()):
        return fail("IO_THREAD_JOIN_ANCHOR_MISMATCH")

    first_assignment_index = assignment_lines[0][0]
    second_assignment_index = assignment_lines[1][0]
    last_join_index = max(positions[0] for positions in join_positions.values())

    if not (first_assignment_index < min(
            positions[0] for positions in join_positions.values())):
        return fail("EARLY_ASSIGNMENT_NOT_BEFORE_IO_JOINS")
    if not second_assignment_index > last_join_index:
        return fail("FINAL_ASSIGNMENT_NOT_AFTER_ALL_IO_JOINS")

    if backup.exists():
        return fail("BACKUP_ALREADY_EXISTS: {}".format(backup))

    # Delete only the first assignment line. Keep the post-join cleanup intact.
    del lines[first_assignment_index]
    updated = b"".join(lines)

    remaining_assignments = sum(
        1 for line in updated.splitlines()
        if line.strip() == ASSIGNMENT.strip()
    )
    if remaining_assignments != 1:
        return fail("PATCH_CONTENT_VALIDATION_FAILED")
    if any(marker not in updated for marker in JOIN_MARKERS):
        return fail("PATCH_REMOVED_OR_CHANGED_JOIN_MARKER")

    # Backup exact original bytes before modifying the source.
    backup.write_bytes(original)
    target.write_bytes(updated)

    if target.read_bytes() != updated:
        return fail("POST_WRITE_VALIDATION_FAILED", 3)
    if backup.read_bytes() != original:
        return fail("BACKUP_VERIFICATION_FAILED", 3)

    print("PATCH_0023_APPLIED")
    print("UPDATED {}".format(RELATIVE_PATH.as_posix()))
    print("REMOVED_PRE_JOIN_ASSIGNMENT_LINE={}".format(first_assignment_index + 1))
    print("RETAINED_POST_JOIN_ASSIGNMENT_LINE={}".format(second_assignment_index))
    print("BACKUP {}".format(backup.relative_to(sdk).as_posix()))
    print("SDK_HEAD {}".format(head))
    return 0


if __name__ == "__main__":
    sys.exit(main())
