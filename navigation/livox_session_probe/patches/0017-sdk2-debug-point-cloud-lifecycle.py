#!/usr/bin/env python3
"""Apply SDK2 debug point-cloud recorder lifecycle hardening (patch 0017).

This script is intentionally additive and conservative:
- requires the expected SDK base revision;
- refuses to overwrite any pre-existing backup;
- validates every replacement anchor before writing;
- creates one immutable backup per modified existing file;
- does not reset, clean, stash, or remove anything.
"""
from pathlib import Path
import subprocess
import sys

if len(sys.argv) != 2:
    print("Usage: python3 0017-sdk2-debug-point-cloud-lifecycle.py /path/to/Livox-SDK2",
          file=sys.stderr)
    raise SystemExit(2)

ROOT = Path(sys.argv[1]).expanduser().resolve()
if not (ROOT / "sdk_core" / "CMakeLists.txt").is_file():
    print("ERROR: SDK root does not contain sdk_core/CMakeLists.txt: " + str(ROOT),
          file=sys.stderr)
    raise SystemExit(1)

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"
BACKUP_SUFFIX = ".0017_debug_point_cloud_lifecycle.bak"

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

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        fail("%s anchor count is %d, expected exactly 1" % (label, count))
    return source.replace(old, new, 1)

def ensure_include(source, include):
    if include in source:
        return source
    first_include = source.find("#include")
    if first_include < 0:
        fail("cannot find include insertion point for " + include)
    return source[:first_include] + include + "\n" + source[first_include:]

def stage(rel, updated, original):
    path = ROOT / rel
    backup = Path(str(path) + BACKUP_SUFFIX)
    if backup.exists():
        fail("backup already exists; refusing to overwrite: " + str(backup))
    if path.read_text() != original:
        fail("source changed while preparing patch: " + rel)
    return (path, backup, updated, original)

changes = []

# Manager header: serialize all maps, path, and global enable state.
rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_manager.h"
original = read(rel)
src = ensure_include(original, "#include <mutex>")
old = """ private:
  std::atomic<bool> enable_{false};
  std::string path_;
  std::map<uint32_t, LidarDeviceInfo> devices_info_;
  std::map<uint32_t, std::shared_ptr<DebugPointCloudHandler>> handlers_;
"""
new = """ private:
  // Protects enable_, path_, devices_info_, and handlers_ as one state set.
  std::mutex mutex_;
  bool enable_{false};
  std::string path_;
  std::map<uint32_t, LidarDeviceInfo> devices_info_;
  std::map<uint32_t, std::shared_ptr<DebugPointCloudHandler>> handlers_;
"""
updated = replace_once(src, old, new, rel + " members")
updated = replace_once(
    updated,
    "  bool SetStorePath(std::string path);\n",
    "  bool SetStorePath(std::string path);\n  void Shutdown();\n",
    rel + " Shutdown declaration",
)
changes.append(stage(rel, updated, original))

# Handler header: use an owned std::thread and explicit idempotent Stop().
rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_handler.h"
original = read(rel)
src = ensure_include(original, "#include <mutex>")
src2 = replace_once(
    src,
    "  bool Enable(bool enable);\n",
    "  bool Enable(bool enable);\n  void Stop();\n",
    rel + " Stop declaration",
)
src2 = replace_once(
    src2,
    "  std::shared_ptr<std::thread>    thread_ptr_{nullptr};\n",
    "  std::mutex lifecycle_mutex_;\n  std::thread thread_;\n",
    rel + " thread member",
)
changes.append(stage(rel, src2, original))

# Handler implementation: make stop/wakeup/join a single serialized lifecycle.
rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_handler.cpp"
src = read(rel)
src2 = replace_once(
    src,
    """  if (path.back() == '/') path.pop_back();
  file_path_ = path;
}

DebugPointCloudHandler::~DebugPointCloudHandler() {
  if (thread_ptr_) {
    enable_.store(false);
    thread_ptr_->join();
    thread_ptr_ = nullptr;
  }
}
""",
    """  if (path.size() > 1 && path[path.size() - 1] == '/') path.pop_back();
  file_path_ = path;
}

DebugPointCloudHandler::~DebugPointCloudHandler() {
  Stop();
}
""",
    rel + " constructor/destructor",
)
src2 = replace_once(
    src2,
    """bool DebugPointCloudHandler::StoreData(uint8_t* buf, uint32_t buf_size) {
  if (buf) {
    std::unique_lock<std::mutex> lock(data_mutex_);
    std::copy(buf, buf + buf_size, std::back_inserter(data_));
    lock.unlock();
    cv_.notify_one();
    return true;
  }
  return false;
}
""",
    """bool DebugPointCloudHandler::StoreData(uint8_t* buf, uint32_t buf_size) {
  if (buf == nullptr || buf_size == 0) return false;
  {
    std::lock_guard<std::mutex> lock(data_mutex_);
    if (!enable_.load()) return false;
    std::copy(buf, buf + buf_size, std::back_inserter(data_));
  }
  cv_.notify_one();
  return true;
}
""",
    rel + " StoreData",
)
src2 = replace_once(
    src2,
    """void DebugPointCloudHandler::WriteData() {
  while (enable_.load()) {
    std::unique_lock<std::mutex> lock(data_mutex_);
    cv_.wait_for(lock, std::chrono::seconds(1), [this]{return !data_.empty() || !enable_.load();});
    if (!enable_.load()) return;
    if (file_size_ >=  max_file_size_) {
      LOG_WARN("{} file size over 4 GB", file_name_);
      return;
    }
    if (!file_handle_) {
      file_handle_ = std::make_shared<std::ofstream>();
      file_name_ = fmt::format("lidar_{}_{}.LivoxDebugPointCloudData", handle_, GetCurrentSystemTime());
      file_handle_->open(fmt::format("{}/{}",file_path_, file_name_), std::ios::binary);
      if (!file_handle_->is_open()) {
        LOG_ERROR("filed to open {} path", file_path_);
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
    data_.resize(0);
  }
}

bool DebugPointCloudHandler::Enable(bool enable) {
  enable_.store(enable);
  if (enable) {
    thread_ptr_ = std::make_shared<std::thread>(&DebugPointCloudHandler::WriteData, this);
  }
  return true;
}
""",
    """void DebugPointCloudHandler::WriteData() {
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

bool DebugPointCloudHandler::Enable(bool enable) {
  if (!enable) {
    Stop();
    return true;
  }

  std::lock_guard<std::mutex> lifecycle_lock(lifecycle_mutex_);
  if (enable_.load()) return true;
  if (file_path_.empty()) return false;

  // A previous worker may have exited after an I/O error or size limit.
  // Join it before reusing the std::thread object.
  if (thread_.joinable()) thread_.join();

  {
    std::lock_guard<std::mutex> data_lock(data_mutex_);
    enable_.store(true);
  }
  try {
    thread_ = std::thread(&DebugPointCloudHandler::WriteData, this);
  } catch (...) {
    std::lock_guard<std::mutex> data_lock(data_mutex_);
    enable_.store(false);
    return false;
  }
  return true;
}

void DebugPointCloudHandler::Stop() {
  std::lock_guard<std::mutex> lifecycle_lock(lifecycle_mutex_);
  {
    std::lock_guard<std::mutex> data_lock(data_mutex_);
    enable_.store(false);
  }
  cv_.notify_all();
  if (thread_.joinable()) thread_.join();
}
""",
    rel + " worker lifecycle",
)
changes.append(stage(rel, src2, src))

# Manager implementation: never access containers outside mutex; never join under it.
rel = "sdk_core/debug_point_cloud_handler/debug_point_cloud_manager.cpp"
src = read(rel)
manager_new = """#include "debug_point_cloud_manager.h"

#include "spdlog/fmt/fmt.h"

#include <utility>

namespace livox {
namespace lidar {

DebugPointCloudManager::DebugPointCloudManager() {}

DebugPointCloudManager::~DebugPointCloudManager() {
  Enable(false);
}

DebugPointCloudManager& DebugPointCloudManager::GetInstance() {
  static DebugPointCloudManager singleton;
  return singleton;
}

void DebugPointCloudManager::AddDevice(const uint32_t handle, const DetectionData* detection_data) {
  if (detection_data == nullptr) return;

  std::string ip = fmt::format("{}.{}.{}.{}", detection_data->lidar_ip[0],
                                              detection_data->lidar_ip[1],
                                              detection_data->lidar_ip[2],
                                              detection_data->lidar_ip[3]);
  LidarDeviceInfo info{detection_data->sn, detection_data->dev_type,
                       ip, detection_data->cmd_port};
  std::lock_guard<std::mutex> lock(mutex_);
  if (devices_info_.find(handle) == devices_info_.end()) {
    devices_info_.emplace(handle, std::move(info));
  }
}

void DebugPointCloudManager::Handler(uint32_t handle, uint16_t lidar_port,
                                     uint8_t *buf, uint32_t buf_size) {
  (void)lidar_port;
  std::shared_ptr<DebugPointCloudHandler> handler;
  {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!enable_) return;

    std::map<uint32_t, LidarDeviceInfo>::const_iterator device =
        devices_info_.find(handle);
    if (device == devices_info_.end()) return;

    std::map<uint32_t, std::shared_ptr<DebugPointCloudHandler>>::iterator found =
        handlers_.find(handle);
    if (found == handlers_.end()) {
      handler.reset(new DebugPointCloudHandler(
          handle, device->second.sn, device->second.dev_type, path_));
      if (!handler->Enable(true)) return;
      handlers_.emplace(handle, handler);
    } else {
      handler = found->second;
      if (!handler) return;
    }
  }

  // Keep the object alive across a concurrent Disable(); StoreData will
  // reject the packet if Stop() has already linearized.
  handler->StoreData(buf, buf_size);
}

bool DebugPointCloudManager::Enable(bool enable) {
  std::map<uint32_t, std::shared_ptr<DebugPointCloudHandler>> retired;
  {
    std::lock_guard<std::mutex> lock(mutex_);
    if (enable) {
      enable_ = true;
      return true;
    }
    enable_ = false;
    retired.swap(handlers_);
  }

  // Do not hold the manager mutex while waiting for worker threads.
  for (std::map<uint32_t, std::shared_ptr<DebugPointCloudHandler>>::iterator it =
           retired.begin(); it != retired.end(); ++it) {
    if (it->second) it->second->Stop();
  }
  return true;
}

bool DebugPointCloudManager::SetStorePath(std::string path) {
  if (path.empty()) return false;
  if (path.size() > 1 && path[path.size() - 1] == '/') path.pop_back();
  std::lock_guard<std::mutex> lock(mutex_);
  path_.swap(path);
  return true;
}

void DebugPointCloudManager::Shutdown() {
  Enable(false);
  std::lock_guard<std::mutex> lock(mutex_);
  devices_info_.clear();
  handlers_.clear();
  path_.clear();
  enable_ = false;
}

} // namespace lidar
} // namespace livox
"""
changes.append(stage(rel, manager_new, src))


# SDK init-failure and normal shutdown must release debug recorder workers
# only after DeviceManager has drained all I/O callbacks.
rel = "sdk_core/livox_lidar_sdk.cpp"
src = read(rel)
src2 = replace_once(
    src,
    '#include "logger_handler/logger_manager.h"\n',
    '#include "logger_handler/logger_manager.h"\n#include "debug_point_cloud_handler/debug_point_cloud_manager.h"\n',
    rel + " manager include",
)
src2 = replace_once(
    src2,
    "static void CleanupSdkAfterInitFailure() {\n  DeviceManager::GetInstance().StopDetection();\n  LoggerManager::GetInstance().PrepareForShutdown();\n  DeviceManager::GetInstance().Destory();",
    "static void CleanupSdkAfterInitFailure() {\n  DeviceManager::GetInstance().StopDetection();\n  LoggerManager::GetInstance().PrepareForShutdown();\n  DeviceManager::GetInstance().Destory();\n  DebugPointCloudManager::GetInstance().Shutdown();",
    rel + " init-failure cleanup",
)
src2 = replace_once(
    src2,
    "void LivoxLidarSdkUninit() {\n  if (!is_initialized) {\n    return;\n  }\n\n  DeviceManager::GetInstance().StopDetection();\n  LoggerManager::GetInstance().PrepareForShutdown();\n  DeviceManager::GetInstance().Destory();",
    "void LivoxLidarSdkUninit() {\n  if (!is_initialized) {\n    return;\n  }\n\n  DeviceManager::GetInstance().StopDetection();\n  LoggerManager::GetInstance().PrepareForShutdown();\n  DeviceManager::GetInstance().Destory();\n  DebugPointCloudManager::GetInstance().Shutdown();",
    rel + " normal Uninit",
)
changes.append(stage(rel, src2, src))

# Regression test: public manager API and direct handler lifecycle, C++11 only.
rel = "sdk_core/tests/debug_point_cloud_lifecycle_test.cpp"
if (ROOT / rel).exists():
    fail("test file already exists; refusing to overwrite: " + rel)
test_source = r'''#include "debug_point_cloud_handler/debug_point_cloud_manager.h"

#include <atomic>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>

namespace {

bool Check(bool condition, const char* message) {
  if (!condition) std::fprintf(stderr, "FAIL: %s\n", message);
  return condition;
}

livox::lidar::DetectionData MakeDetection(const char* serial) {
  livox::lidar::DetectionData data = {};
  data.ret_code = 0;
  data.dev_type = 1;
  std::snprintf(data.sn, sizeof(data.sn), "%s", serial);
  data.lidar_ip[0] = 192;
  data.lidar_ip[1] = 168;
  data.lidar_ip[2] = 1;
  data.lidar_ip[3] = 10;
  data.cmd_port = 56000;
  return data;
}

bool TestDirectHandlerLifecycle() {
  livox::lidar::DebugPointCloudHandler empty_path_handler(
      0x71000000, "TEST000", 1, "");
  if (!Check(!empty_path_handler.Enable(true),
             "handler must reject an empty storage path")) return false;

  livox::lidar::DebugPointCloudHandler handler(
      0x71000001, "TEST001", 1, "/tmp");
  if (!Check(handler.Enable(true), "handler should start with a valid path")) return false;
  if (!Check(handler.Enable(true), "repeated Enable(true) should be idempotent")) return false;
  handler.Stop();
  handler.Stop();
  if (!Check(handler.Enable(true), "handler should restart after Stop")) return false;
  if (!Check(handler.Enable(false), "Enable(false) should stop the worker")) return false;
  if (!Check(!handler.StoreData(reinterpret_cast<uint8_t*>("x"), 1),
             "StoreData must reject data while stopped")) return false;
  return true;
}

bool TestManagerLifecycleAndUnknownHandles() {
  using namespace livox::lidar;
  DebugPointCloudManager& manager = DebugPointCloudManager::GetInstance();

  if (!Check(!manager.SetStorePath(""), "empty store path must be rejected")) return false;
  if (!Check(manager.SetStorePath("/tmp/"), "valid store path should be accepted")) return false;

  manager.AddDevice(0x72000001, nullptr);
  manager.Enable(true);
  manager.Handler(0x72ffffff, 44332, nullptr, 0);

  DetectionData detection = MakeDetection("TEST002");
  manager.AddDevice(0x72000002, &detection);
  manager.Handler(0x72000002, 44332, nullptr, 0);
  manager.Enable(true);
  manager.Enable(false);
  manager.Enable(false);
  manager.Enable(true);
  manager.Handler(0x72000002, 44332, nullptr, 0);
  manager.Enable(false);
  manager.Shutdown();
  if (!Check(manager.SetStorePath("/tmp"), "manager should accept a path after Shutdown")) return false;
  manager.AddDevice(0x72000002, &detection);
  manager.Enable(true);
  manager.Handler(0x72000002, 44332, nullptr, 0);
  manager.Shutdown();
  return true;
}

bool TestConcurrentManagerAccess() {
  using namespace livox::lidar;
  DebugPointCloudManager& manager = DebugPointCloudManager::GetInstance();
  if (!manager.SetStorePath("/tmp")) return false;

  const uint32_t first = 0x73000000;
  std::vector<DetectionData> devices(8);
  for (size_t i = 0; i < devices.size(); ++i) {
    char serial[16];
    std::snprintf(serial, sizeof(serial), "RACE%03lu",
                  static_cast<unsigned long>(i));
    devices[i] = MakeDetection(serial);
  }

  std::atomic<bool> failed(false);
  std::thread add_thread([&]() {
    for (size_t i = 0; i < devices.size(); ++i) {
      manager.AddDevice(first + static_cast<uint32_t>(i), &devices[i]);
    }
  });
  std::thread data_thread([&]() {
    for (unsigned int i = 0; i < 2000; ++i) {
      manager.Handler(first + (i % devices.size()), 44332, nullptr, 0);
      if ((i % 31) == 0) manager.SetStorePath("/tmp/");
    }
  });
  std::thread toggle_thread([&]() {
    for (unsigned int i = 0; i < 200; ++i) {
      if (!manager.Enable((i % 2) == 0)) failed.store(true);
    }
  });

  add_thread.join();
  data_thread.join();
  toggle_thread.join();
  manager.Enable(false);
  return Check(!failed.load(), "concurrent Enable should not fail");
}

}  // namespace

int main() {
  if (!TestDirectHandlerLifecycle()) return 1;
  if (!TestManagerLifecycleAndUnknownHandles()) return 2;
  if (!TestConcurrentManagerAccess()) return 3;
  std::puts("debug point-cloud lifecycle tests passed");
  return 0;
}
'''
changes.append((ROOT / rel, None, test_source, None))

# CMake: add test linked only to the isolated test library.
rel = "sdk_core/CMakeLists.txt"
src = read(rel)
anchor = """  if(UNIX)
    add_executable(livox_sdk_logger_abi_test
"""
insert = """  if(UNIX)
    add_executable(livox_sdk_debug_point_cloud_lifecycle_test
            tests/debug_point_cloud_lifecycle_test.cpp)
    target_include_directories(livox_sdk_debug_point_cloud_lifecycle_test
            PRIVATE . ../include ../3rdparty)
    target_link_libraries(livox_sdk_debug_point_cloud_lifecycle_test
            PRIVATE livox_lidar_sdk_test)
    add_test(NAME livox_sdk_debug_point_cloud_lifecycle_test
            COMMAND livox_sdk_debug_point_cloud_lifecycle_test)
    set_tests_properties(livox_sdk_debug_point_cloud_lifecycle_test
            PROPERTIES TIMEOUT 20)

    add_executable(livox_sdk_logger_abi_test
"""
updated = replace_once(src, anchor, insert, rel + " test target")
changes.append(stage(rel, updated, src))

# All validation is complete before any write. Back up first, then replace.
for path, backup, updated, original in changes:
    if backup is not None:
        backup.write_text(original)
for path, backup, updated, original in changes:
    path.write_text(updated)

print("PATCH_0017_APPLIED")
for path, backup, updated, original in changes:
    print("UPDATED", path.relative_to(ROOT))
    if backup is not None:
        print("BACKUP ", backup.relative_to(ROOT))
