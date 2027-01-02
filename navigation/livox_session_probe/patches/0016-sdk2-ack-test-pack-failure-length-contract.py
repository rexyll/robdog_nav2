#!/usr/bin/env python3
"""Apply SDK2 patch 0016: align ACK test with Pack failure length contract.

Run from any directory:
  python3 0016-sdk2-ack-test-pack-failure-length-contract.py /path/to/Livox-SDK2

This test-only patch expects the canonical SDK pin and preserves the original
test source in a unique backup. It never resets, cleans, deletes, or overwrites.
"""
from pathlib import Path
import subprocess
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"

def fail(message):
    print("PATCH_0016_ABORT:", message, file=sys.stderr)
    raise SystemExit(2)

if len(sys.argv) != 2:
    fail("usage: script.py /path/to/Livox-SDK2")

root = Path(sys.argv[1]).expanduser().resolve()
if not (root / ".git").exists():
    fail(f"not an SDK git worktree: {root}")

head = subprocess.check_output(
    ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
).strip()
if head != EXPECTED_HEAD:
    fail(f"unexpected HEAD {head}; expected {EXPECTED_HEAD}")

path = root / "sdk_core/tests/command_handler_ack_dispatch_test.cpp"
if not path.is_file():
    fail(f"required test source missing: {path}")

backup = path.with_name(path.name + ".0016_pack_failure_length_contract.bak")
if backup.exists():
    fail(f"backup already exists; refusing to overwrite: {backup}")

source = path.read_text()
old = """  packet.data_len = 1;
  if (protocol.Pack(buffer, sizeof(buffer), &packed_size, packet) == 0) {
    return 282;
  }
  if (packed_size != 0x1234) {
    return 283;
  }"""
new = """  packet.data_len = 1;
  if (protocol.Pack(buffer, sizeof(buffer), &packed_size, packet) == 0) {
    return 282;
  }
  // Pack() clears a valid output-length pointer before validating the packet.
  if (packed_size != 0) {
    return 283;
  }"""
if source.count(old) != 1:
    fail("expected legacy Pack failure assertion did not match exactly once")

# Exclusive backup creation prevents accidental replacement of prior evidence.
with backup.open("xb") as stream:
    stream.write(path.read_bytes())

path.write_text(source.replace(old, new, 1))

print("PATCH_0016_APPLIED=1")
print("SDK_HEAD=" + head)
print("MODIFIED=" + str(path.relative_to(root)))
print("BACKUP=" + str(backup.relative_to(root)))
