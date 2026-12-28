#!/usr/bin/env python3
"""Add observable start/stop events for the Livox driver metadata query worker."""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

PIN = "13eb05e4e6dd7a765b934d0c5fd6236676a57b49"
MARKER = "ROBODOG_DRIVER_LIFECYCLE_DIAGNOSTICS"


def read_text(path: pathlib.Path) -> tuple[str, str]:
    raw = path.read_bytes()
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    if crlf and crlf != lf:
        raise RuntimeError(f"mixed LF/CRLF line endings: {path}")
    if b"\r" in raw.replace(b"\r\n", b""):
        raise RuntimeError(f"unsupported bare CR line endings: {path}")
    return raw.replace(b"\r\n", b"\n").decode("utf-8"), "\r\n" if crlf else "\n"


def write_text(path: pathlib.Path, content: str, newline: str) -> None:
    path.write_bytes(content.replace("\n", newline).encode("utf-8"))


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    return source.replace(old, new, 1)


def preflight(driver: pathlib.Path) -> bool:
    head = subprocess.check_output(
        ["git", "-C", str(driver), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != PIN:
        raise RuntimeError(f"driver HEAD {head}; required {PIN}")

    source, _ = read_text(driver / "src/lds_lidar.cpp")
    header, _ = read_text(driver / "src/lds_lidar.h")
    sem_h, _ = read_text(driver / "src/comm/semaphore.h")

    if "MetadataQueryWorker" not in source or "StopMetadataQueryWorker" not in source:
        raise RuntimeError("the SDK discovery/query overlay must be applied first")
    if "sdk_initialized_" not in header:
        raise RuntimeError("the driver shutdown overlay must be applied first")
    if "void Close()" not in sem_h or "bool Wait()" not in sem_h:
        raise RuntimeError("the shutdown-aware semaphore overlay must be applied first")

    if MARKER in source:
        required = (
            "[robodog-livox] device-discovery callback registered",
            "[robodog-livox] SDK Init succeeded; starting metadata query worker",
            "[robodog-livox] metadata query worker started",
            "[robodog-livox] metadata query worker stopped",
            "[robodog-livox] metadata query worker stop complete",
        )
        missing = [item for item in required if item not in source]
        if missing:
            raise RuntimeError("diagnostic marker exists but messages are missing: " + ", ".join(missing))
        return True

    if "[robodog-livox]" in source:
        raise RuntimeError("partial lifecycle diagnostics already exist without the marker")

    expected_worker = (
        "void LdsLidar::MetadataQueryWorker() {\n"
        "  robodog_livox_session::DeviceDiscoveryRecord record{};\n"
        "  while (discovery_queue_.wait_pop(record)) {\n"
        "    try {\n"
        "      QueryDiscoveredDevice(record);\n"
        "    } catch (const std::exception& error) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \": \" << error.what() << std::endl;\n"
        "    } catch (...) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \" with unknown exception\" << std::endl;\n"
        "    }\n"
        "  }\n"
        "}\n"
    )
    if source.count(expected_worker) != 1:
        raise RuntimeError("unexpected MetadataQueryWorker implementation; inspect source before adapting")
    expected_stop = (
        "void LdsLidar::StopMetadataQueryWorker() {\n"
        "  const std::size_t discarded = discovery_queue_.close_and_discard();\n"
        "  if (metadata_query_worker_.joinable()) metadata_query_worker_.join();\n"
        "  const std::uint64_t overflows = discovery_queue_.overflow_count();\n"
        "  if (discarded != 0 || overflows != 0) {\n"
        "    std::cout << \"Livox discovery queue shutdown: discarded=\" << discarded\n"
        "              << \" overflowed=\" << overflows << std::endl;\n"
        "  }\n"
        "}\n"
    )
    if source.count(expected_stop) != 1:
        raise RuntimeError("unexpected StopMetadataQueryWorker implementation; inspect source before adapting")

    callback_anchor = (
        "  SetLivoxLidarDeviceDiscoveredCallback(&LdsLidar::OnDeviceDiscovered, this);\n"
    )
    thread_anchor = (
        "#ifdef BUILDING_ROS2\n"
        "  try {\n"
        "    metadata_query_worker_ = std::thread(&LdsLidar::MetadataQueryWorker, this);\n"
    )
    if source.count(callback_anchor) != 1 or source.count(thread_anchor) != 1:
        raise RuntimeError("unexpected discovery callback or metadata-worker start anchor")
    return False


def apply(driver: pathlib.Path) -> None:
    path = driver / "src/lds_lidar.cpp"
    source, newline = read_text(path)

    callback_old = (
        "  SetLivoxLidarDeviceDiscoveredCallback(&LdsLidar::OnDeviceDiscovered, this);\n"
    )
    callback_new = (
        "  SetLivoxLidarDeviceDiscoveredCallback(&LdsLidar::OnDeviceDiscovered, this);\n"
        "  std::cout << \"[robodog-livox] device-discovery callback registered\" << std::endl;\n"
    )
    source = replace_once(source, callback_old, callback_new, "discovery callback diagnostic")

    start_old = (
        "#ifdef BUILDING_ROS2\n"
        "  try {\n"
        "    metadata_query_worker_ = std::thread(&LdsLidar::MetadataQueryWorker, this);\n"
    )
    start_new = (
        "#ifdef BUILDING_ROS2\n"
        f"  // {MARKER}: runtime-only lifecycle visibility; no behavior change.\n"
        "  std::cout << \"[robodog-livox] SDK Init succeeded; starting metadata query worker\" << std::endl;\n"
        "  try {\n"
        "    metadata_query_worker_ = std::thread(&LdsLidar::MetadataQueryWorker, this);\n"
    )
    source = replace_once(source, start_old, start_new, "metadata worker start diagnostic")

    worker_old = (
        "void LdsLidar::MetadataQueryWorker() {\n"
        "  robodog_livox_session::DeviceDiscoveryRecord record{};\n"
        "  while (discovery_queue_.wait_pop(record)) {\n"
        "    try {\n"
        "      QueryDiscoveredDevice(record);\n"
        "    } catch (const std::exception& error) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \": \" << error.what() << std::endl;\n"
        "    } catch (...) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \" with unknown exception\" << std::endl;\n"
        "    }\n"
        "  }\n"
        "}\n"
    )
    worker_new = (
        "void LdsLidar::MetadataQueryWorker() {\n"
        "  std::cout << \"[robodog-livox] metadata query worker started\" << std::endl;\n"
        "  robodog_livox_session::DeviceDiscoveryRecord record{};\n"
        "  while (discovery_queue_.wait_pop(record)) {\n"
        "    try {\n"
        "      QueryDiscoveredDevice(record);\n"
        "    } catch (const std::exception& error) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \": \" << error.what() << std::endl;\n"
        "    } catch (...) {\n"
        "      std::cout << \"Livox metadata worker failed for handle \" << record.handle\n"
        "                << \" with unknown exception\" << std::endl;\n"
        "    }\n"
        "  }\n"
        "  std::cout << \"[robodog-livox] metadata query worker stopped\" << std::endl;\n"
        "}\n"
    )
    source = replace_once(source, worker_old, worker_new, "metadata worker start/stop events")

    stop_old = (
        "void LdsLidar::StopMetadataQueryWorker() {\n"
        "  const std::size_t discarded = discovery_queue_.close_and_discard();\n"
        "  if (metadata_query_worker_.joinable()) metadata_query_worker_.join();\n"
        "  const std::uint64_t overflows = discovery_queue_.overflow_count();\n"
        "  if (discarded != 0 || overflows != 0) {\n"
        "    std::cout << \"Livox discovery queue shutdown: discarded=\" << discarded\n"
        "              << \" overflowed=\" << overflows << std::endl;\n"
        "  }\n"
        "}\n"
    )
    stop_new = (
        "void LdsLidar::StopMetadataQueryWorker() {\n"
        "  const bool worker_was_joinable = metadata_query_worker_.joinable();\n"
        "  const std::size_t discarded = discovery_queue_.close_and_discard();\n"
        "  if (worker_was_joinable) metadata_query_worker_.join();\n"
        "  const std::uint64_t overflows = discovery_queue_.overflow_count();\n"
        "  std::cout << \"[robodog-livox] metadata query worker stop complete; joined=\"\n"
        "            << (worker_was_joinable ? \"true\" : \"false\")\n"
        "            << \" discarded=\" << discarded\n"
        "            << \" overflowed=\" << overflows << std::endl;\n"
        "}\n"
    )
    source = replace_once(source, stop_old, stop_new, "metadata worker join diagnostic")

    write_text(path, source, newline)
    subprocess.run(
        [
            "git", "-c",
            "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol",
            "-C", str(driver), "diff", "--check",
        ],
        check=True,
    )
    print("Added non-functional driver lifecycle logs around discovery registration and metadata worker start/stop.")
    print("The stop-complete event reports whether a worker was joinable and confirms the join returned.")
    print("No discovery/query admission, SDK networking, or shutdown behavior was changed.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver-root", required=True, type=pathlib.Path)
    args = parser.parse_args()
    driver = args.driver_root.resolve()
    if preflight(driver):
        print("Driver lifecycle diagnostics already applied; no changes made.")
        return 0
    apply(driver)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
