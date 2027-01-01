#!/usr/bin/env python3
"""Add deterministic ACK-vs-completion race coverage to the SDK2 lifecycle test."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
REL = Path("sdk_core/tests/command_handler_ack_dispatch_test.cpp")
BACKUP_SUFFIX = ".cmd_race_test.bak"

RACE_TEST = r'''
struct ConcurrentCapture {
  std::atomic<livox_status> status{kLivoxLidarStatusFailure};
  std::atomic<uint32_t> handle{0};
  std::atomic<uint32_t> size{0};
  std::atomic<uint32_t> calls{0};
};

void concurrent_capture_callback(livox_status status, uint32_t handle,
                                 const uint8_t*, uint32_t size,
                                 void* context) {
  auto* capture = static_cast<ConcurrentCapture*>(context);
  capture->status.store(status, std::memory_order_relaxed);
  capture->handle.store(handle, std::memory_order_relaxed);
  capture->size.store(size, std::memory_order_relaxed);
  capture->calls.fetch_add(1, std::memory_order_release);
}

int test_completion_races() {
  using namespace livox::lidar;
  GeneralCommandHandler& general = GeneralCommandHandler::GetInstance();
  const uint32_t handle = 0x0300007f;
  CommPort comm_port;

  // ACK dispatch competes with an independent send-failure completion.
  // Exactly one path must remove the pending entry and invoke its callback.
  for (uint32_t i = 0; i < 128; ++i) {
    const uint16_t sequence = static_cast<uint16_t>(0x3000 + i);
    ConcurrentCapture capture;
    Command request;
    request.handle = handle;
    request.packet.seq_num = sequence;
    request.packet.cmd_type = kCommandTypeCmd;
    request.cb = MakeCommandCallbackWithSize(concurrent_capture_callback, &capture);
    if (!general.RegisterCommand(request)) {
      return 110;
    }

    CommPacket response{};
    response.protocol = kLidarSdk;
    response.version = 3;
    response.seq_num = sequence;
    response.cmd_id = kCommandIDLidarGetInternalInfo;
    response.cmd_type = kCommandTypeAck;
    response.sender_type = kLidarSend;
    alignas(8) std::array<uint8_t, 128> packet_bytes{};
    uint32_t packet_size = 0;
    if (comm_port.Pack(packet_bytes.data(), packet_bytes.size(),
                       &packet_size, response) != 0) {
      return 111;
    }

    std::atomic<uint32_t> ready{0};
    std::atomic<bool> go{false};
    std::thread ack_thread([&]() {
      ready.fetch_add(1, std::memory_order_release);
      while (!go.load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      general.Handler(handle, kMid360LidarCmdPort,
                      packet_bytes.data(), packet_size);
    });
    std::thread failure_thread([&]() {
      ready.fetch_add(1, std::memory_order_release);
      while (!go.load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      general.CompleteCommand(sequence, kLivoxLidarStatusSendFailed);
    });
    while (ready.load(std::memory_order_acquire) != 2) {
      std::this_thread::yield();
    }
    go.store(true, std::memory_order_release);
    ack_thread.join();
    failure_thread.join();

    if (capture.calls.load(std::memory_order_acquire) != 1 ||
        (capture.status.load(std::memory_order_relaxed) != kLivoxLidarStatusSuccess &&
         capture.status.load(std::memory_order_relaxed) != kLivoxLidarStatusSendFailed)) {
      return 112;
    }
    // A duplicate ACK after the winner has completed must be ignored.
    general.Handler(handle, kMid360LidarCmdPort,
                    packet_bytes.data(), packet_size);
    if (capture.calls.load(std::memory_order_acquire) != 1) {
      return 113;
    }
  }

  // ACK dispatch competes with timeout extraction using the same pending map.
  for (uint32_t i = 0; i < 128; ++i) {
    const uint16_t sequence = static_cast<uint16_t>(0x4000 + i);
    ConcurrentCapture capture;
    Command request;
    request.handle = handle;
    request.packet.seq_num = sequence;
    request.packet.cmd_type = kCommandTypeCmd;
    request.cb = MakeCommandCallbackWithSize(concurrent_capture_callback, &capture);
    if (!general.RegisterCommand(request)) {
      return 114;
    }

    CommPacket response{};
    response.protocol = kLidarSdk;
    response.version = 3;
    response.seq_num = sequence;
    response.cmd_id = kCommandIDLidarGetInternalInfo;
    response.cmd_type = kCommandTypeAck;
    response.sender_type = kLidarSend;
    alignas(8) std::array<uint8_t, 128> packet_bytes{};
    uint32_t packet_size = 0;
    if (comm_port.Pack(packet_bytes.data(), packet_bytes.size(),
                       &packet_size, response) != 0) {
      return 115;
    }

    std::atomic<uint32_t> ready{0};
    std::atomic<bool> go{false};
    std::thread ack_thread([&]() {
      ready.fetch_add(1, std::memory_order_release);
      while (!go.load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      general.Handler(handle, kMid360LidarCmdPort,
                      packet_bytes.data(), packet_size);
    });
    std::thread timeout_thread([&]() {
      ready.fetch_add(1, std::memory_order_release);
      while (!go.load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      general.CommandsHandle(std::chrono::steady_clock::now() +
                             std::chrono::seconds(2));
    });
    while (ready.load(std::memory_order_acquire) != 2) {
      std::this_thread::yield();
    }
    go.store(true, std::memory_order_release);
    ack_thread.join();
    timeout_thread.join();

    if (capture.calls.load(std::memory_order_acquire) != 1 ||
        (capture.status.load(std::memory_order_relaxed) != kLivoxLidarStatusSuccess &&
         capture.status.load(std::memory_order_relaxed) != kLivoxLidarStatusTimeout)) {
      return 116;
    }
    general.Handler(handle, kMid360LidarCmdPort,
                    packet_bytes.data(), packet_size);
    if (capture.calls.load(std::memory_order_acquire) != 1) {
      return 117;
    }
  }
  return 0;
}

'''

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)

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

    target = root / REL
    require(target.is_file(), "missing test source: " + str(target))
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    require(not backup.exists(), "backup already exists; refusing overwrite: " + str(backup))
    source = target.read_text()
    require("int test_completion_races()" not in source,
            "race test already appears to be applied")
    require('#include <atomic>\n' in source, "expected atomic include missing")
    require('#include <chrono>\n' in source, "expected chrono include missing")
    require('#include <cstring>\n' in source, "expected cstring include missing")
    require("int test_pending_lifecycle()" in source,
            "0004 lifecycle test marker missing")
    anchor = "}  // namespace\n\nint main()"
    require(source.count(anchor) == 1, "test insertion anchor is not unique")

    updated = source.replace(
        '#include <cstring>\n',
        '#include <cstring>\n#include <thread>\n', 1)
    updated = updated.replace(anchor, RACE_TEST + anchor, 1)
    old_main = """  result = test_pending_lifecycle();
  if (result != 0) {
    return result;
  }
"""
    require(updated.count(old_main) == 1, "main test-call anchor is not unique")
    updated = updated.replace(
        old_main,
        old_main + """  result = test_completion_races();
  if (result != 0) {
    return result;
  }
""", 1)

    shutil.copy2(target, backup)
    fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(updated)
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

    print("RACE_TEST_PATCH_APPLIED=1")
    print("SDK_ROOT=" + str(root))
    print("SDK_HEAD=" + head)
    print("BACKUP=" + str(backup))
    print("RACE_ITERATIONS=128 ACK-vs-SendFailed + 128 ACK-vs-Timeout")
    print("NOTE=No build or test was run by this script.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("PATCH_ABORTED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
