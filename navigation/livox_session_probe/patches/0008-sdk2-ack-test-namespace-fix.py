#!/usr/bin/env python3
"""Fix namespace visibility in the SDK2 0007 ACK regression tests."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
TEST_REL = Path("sdk_core/tests/command_handler_ack_dispatch_test.cpp")
BACKUP_SUFFIX = ".cmd_namespace_fix.bak"
ANCHOR = "struct ReentrantCapture {"
INSERTION = "using namespace livox::lidar;\\n\\n"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def atomic_replace(path: Path, content: str) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", newline="") as stream:
            stream.write(content)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sdk", nargs="?", default=str(
        Path.home() / "workspace/livox_sdk2_init_rollback_verify2_20261228/Livox-SDK2"))
    root = Path(parser.parse_args().sdk).expanduser().resolve()
    require(root.is_dir(), "SDK directory does not exist: " + str(root))
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(head == EXPECTED_HEAD,
            "unexpected SDK HEAD " + head + "; expected " + EXPECTED_HEAD)

    test_path = root / TEST_REL
    require(test_path.is_file(), "ACK test source is missing")
    backup_path = test_path.with_name(test_path.name + BACKUP_SUFFIX)
    require(not backup_path.exists(), "refusing to overwrite " + str(backup_path))

    source = test_path.read_bytes().decode("utf-8")
    require("int test_callback_reentrancy()" in source,
            "0007 callback-reentrancy test is missing; apply 0007 first")
    require("int test_dev_type_ack_dispatch(" in source,
            "0007 dev_type ACK test is missing; apply 0007 first")
    require(source.count(ANCHOR) == 1,
            "ReentrantCapture insertion anchor is not unique")
    require("using namespace livox::lidar;\\n\\n" + ANCHOR not in source,
            "namespace fix already appears to be applied")

    updated = source.replace(ANCHOR, INSERTION + ANCHOR, 1)
    shutil.copy2(test_path, backup_path)
    try:
        atomic_replace(test_path, updated)
    except Exception:
        shutil.copy2(backup_path, test_path)
        raise

    print("ACK_TEST_NAMESPACE_FIX_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUP=" + backup_path.name)
    print("FIX=namespace-scope livox::lidar visibility for 0007 test declarations")
    print("NOTE=No build or test was run by this script.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
