#!/usr/bin/env python3
"""Apply SDK2 debug point-cloud file I/O failure recovery (patch 0018)."""
from pathlib import Path
import subprocess
import sys

if len(sys.argv) != 2:
    print("Usage: python3 0018-sdk2-debug-point-cloud-io-recovery.py /path/to/Livox-SDK2",
          file=sys.stderr)
    raise SystemExit(2)

ROOT = Path(sys.argv[1]).expanduser().resolve()
if not (ROOT / "sdk_core" / "CMakeLists.txt").is_file():
    print("ERROR: invalid SDK root: " + str(ROOT), file=sys.stderr)
    raise SystemExit(1)

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".0018_debug_point_cloud_io_recovery.bak"

def fail(message):
    print("ERROR:", message, file=sys.stderr)
    raise SystemExit(1)

head = subprocess.check_output(
    ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
).strip()
if head != EXPECTED_HEAD:
    fail("unexpected SDK HEAD: " + head)

def read(rel):
    return (ROOT / rel).read_text()

def stage(rel, updated, original):
    path = ROOT / rel
    backup = Path(str(path) + BACKUP_SUFFIX)
    if backup.exists():
        fail("backup already exists; refusing to overwrite: " + str(backup))
    if path.read_text() != original:
        fail("source changed while preparing patch: " + rel)
    return path, backup, updated, original

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        fail("%s anchor count is %d, expected 1" % (label, count))
    return source.replace(old, new, 1)

changes = []

# The file handle and size are owned by the worker and protected by data_mutex_.
rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_handler.h"
original = read(rel)
updated = replace_once(
    original,
    "  void Stop();\n",
    "  void Stop();\n\n private:\n  // Called by WriteData while data_mutex_ is held.\n  void CloseFile();\n\n private:\n",
    rel + " CloseFile declaration",
)
changes.append(stage(rel, updated, original))

rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_handler.cpp"
original = read(rel)
old = """void DebugPointCloudHandler::WriteData() {
  while (true) {
    std::unique_lock<std::mutex> lock(data_mutex_);
    cv_.wait(lock, [this]{ return !data_.empty() || !enable_.load(); });
    if (!enable_.load()) return;
    if (file_size_ >= max_file_size_) {
      LOG_WARN("{} file size over 4 GB", file_name_);
      enable_.store(false);
      return;
    }
    if (!file_handle_) {
      file_handle_ = std::make_shared<std::ofstream>();
      file_name_ = fmt::format("lidar_{}_{}.LivoxDebugPointCloudData", handle_, GetCurrentSystemTime());
      file_handle_->open(fmt::format("{}/{}", file_path_, file_name_), std::ios::binary);
      if (!file_handle_->is_open()) {
        LOG_ERROR("failed to open {} path", file_path_);
        enable_.store(false);
        return;
      }
      // write file header
      FastCRC16 crc_16;
      LivoxLidarDebugPointCloudFileHeader file_header;
      file_header.file_ver  = {0x01};
      file_header.dev_type  = {dev_type_};
      file_header.data_type = {0x01};
      memcpy(file_header.sn, sn_.c_str(), sizeof(file_header.sn));
      memset(file_header.rsvd, 0, sizeof(file_header.rsvd));
      file_header.crc16 = crc_16.ccitt(reinterpret_cast<const uint8_t*>(&file_header),
                                      offsetof(LivoxLidarDebugPointCloudFileHeader, crc16));

      file_handle_->write(reinterpret_cast<char*>(&file_header), sizeof(file_header));
      file_size_ += sizeof(file_header);
    }
    file_handle_->write(reinterpret_cast<char*>(data_.data()), data_.size());
    file_size_ += data_.size();
    data_.clear();
  }
}
"""
new = """void DebugPointCloudHandler::CloseFile() {
  if (file_handle_) {
    if (file_handle_->is_open()) {
      file_handle_->close();
      if (file_handle_->fail()) {
        LOG_ERROR("failed to close debug point-cloud file {}", file_name_);
      }
    }
    file_handle_.reset();
  }
  file_size_ = 0;
  file_name_.clear();
}

void DebugPointCloudHandler::WriteData() {
  while (true) {
    std::unique_lock<std::mutex> lock(data_mutex_);
    cv_.wait(lock, [this]{ return !data_.empty() || !enable_.load(); });
    if (!enable_.load()) {
      CloseFile();
      return;
    }

    if (file_size_ >= max_file_size_) {
      LOG_WARN("{} file size reached 4 GB", file_name_);
      data_.clear();
      enable_.store(false);
      CloseFile();
      return;
    }

    if (!file_handle_) {
      file_handle_.reset(new std::ofstream());
      file_name_ = fmt::format("lidar_{}_{}.LivoxDebugPointCloudData", handle_, GetCurrentSystemTime());
      file_handle_->open(fmt::format("{}/{}", file_path_, file_name_), std::ios::binary);
      if (!file_handle_->is_open()) {
        LOG_ERROR("failed to open {} path", file_path_);
        data_.clear();
        enable_.store(false);
        CloseFile();
        return;
      }

      // Write and validate the file header before accepting any point-cloud data.
      FastCRC16 crc_16;
      LivoxLidarDebugPointCloudFileHeader file_header;
      file_header.file_ver  = {0x01};
      file_header.dev_type  = {dev_type_};
      file_header.data_type = {0x01};
      memcpy(file_header.sn, sn_.c_str(), sizeof(file_header.sn));
      memset(file_header.rsvd, 0, sizeof(file_header.rsvd));
      file_header.crc16 = crc_16.ccitt(reinterpret_cast<const uint8_t*>(&file_header),
                                      offsetof(LivoxLidarDebugPointCloudFileHeader, crc16));

      file_handle_->write(reinterpret_cast<const char*>(&file_header), sizeof(file_header));
      file_handle_->flush();
      if (!(*file_handle_)) {
        LOG_ERROR("failed to write debug point-cloud file header {}", file_name_);
        data_.clear();
        enable_.store(false);
        CloseFile();
        return;
      }
      file_size_ += sizeof(file_header);
    }

    // Do not let a packet make the output exceed the per-file size limit.
    if (data_.size() > max_file_size_ - file_size_) {
      LOG_WARN("{} next packet would exceed 4 GB file limit", file_name_);
      data_.clear();
      enable_.store(false);
      CloseFile();
      return;
    }

    file_handle_->write(reinterpret_cast<const char*>(data_.data()),
                        static_cast<std::streamsize>(data_.size()));
    file_handle_->flush();
    if (!(*file_handle_)) {
      LOG_ERROR("failed to write debug point-cloud data {}", file_name_);
      data_.clear();
      enable_.store(false);
      CloseFile();
      return;
    }
    file_size_ += data_.size();
    data_.clear();
  }
}
"""
updated = replace_once(original, old, new, rel + " WriteData implementation")
changes.append(stage(rel, updated, original))

# Add a deterministic regression for failed-open recovery and fail-closed behavior.
rel = "sdk_core/tests/debug_point_cloud_lifecycle_test.cpp"
original = read(rel)
updated = replace_once(
    original,
    "#include <cstdio>\n",
    "#include <cstdio>\n#include <chrono>\n",
    rel + " chrono include",
)
test = """
bool WaitForHandlerToStop(livox::lidar::DebugPointCloudHandler& handler) {
  uint8_t byte = 0x5a;
  for (unsigned int i = 0; i < 2000; ++i) {
    if (!handler.StoreData(&byte, 1)) return true;
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  return false;
}

bool TestFailedOpenCanRetryAndFailsClosed() {
  // /proc/1 is present on Linux but cannot contain a newly created output file.
  livox::lidar::DebugPointCloudHandler handler(
      0x74000001, "TEST_IO_FAILURE", 1, "/proc/1");

  if (!Check(handler.Enable(true), "handler should start before lazy file open")) return false;
  if (!Check(WaitForHandlerToStop(handler),
             "failed file open should stop StoreData admission")) return false;

  // A second start must not reuse the failed, non-null ofstream object.
  if (!Check(handler.Enable(true), "handler should permit an explicit retry")) return false;
  if (!Check(WaitForHandlerToStop(handler),
             "retry should attempt file open again and fail closed")) return false;

  handler.Stop();
  return true;
}

"""
updated = replace_once(
    updated,
    "}  // namespace\n\nint main() {",
    test + "}  // namespace\n\nint main() {",
    rel + " failed-open regression insertion",
)
updated = replace_once(
    updated,
    "  if (!TestConcurrentManagerAccess()) return 3;\n",
    "  if (!TestConcurrentManagerAccess()) return 3;\n  if (!TestFailedOpenCanRetryAndFailsClosed()) return 4;\n",
    rel + " failed-open test invocation",
)
changes.append(stage(rel, updated, original))

# All anchors and backup conflicts are checked before any writes occur.
for path, backup, updated, original in changes:
    backup.write_text(original)
for path, backup, updated, original in changes:
    path.write_text(updated)

print("PATCH_0018_APPLIED")
for path, backup, updated, original in changes:
    print("UPDATED", path.relative_to(ROOT))
    print("BACKUP ", backup.relative_to(ROOT))
