#pragma once

#include <array>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <mutex>

namespace robodog_livox_session {

constexpr std::size_t kDiscoverySerialNumberBytes = 16;

struct DeviceDiscoveryRecord {
  std::uint32_t handle{0};
  std::uint8_t device_type{0};
  std::array<std::uint8_t, kDiscoverySerialNumberBytes> serial_number{};
};

// Fixed-capacity queue for SDK discovery callbacks. try_push() allocates
// nothing and copies the bounded record under a short mutex critical section.
// Records can be buffered before the consumer worker starts.
class BoundedDeviceDiscoveryQueue final {
 public:
  static constexpr std::size_t kCapacity = 64;

  BoundedDeviceDiscoveryQueue() = default;
  BoundedDeviceDiscoveryQueue(const BoundedDeviceDiscoveryQueue&) = delete;
  BoundedDeviceDiscoveryQueue& operator=(const BoundedDeviceDiscoveryQueue&) = delete;

  void open() {
    std::lock_guard<std::mutex> lock(mutex_);
    head_ = 0;
    tail_ = 0;
    count_ = 0;
    overflow_count_ = 0;
    closed_ = false;
  }

  bool try_push(const DeviceDiscoveryRecord& record) {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if (closed_) return false;
      if (count_ == kCapacity) {
        ++overflow_count_;
        return false;
      }
      records_[tail_] = record;
      tail_ = (tail_ + 1U) % kCapacity;
      ++count_;
    }
    condition_.notify_one();
    return true;
  }

  // False means the queue is closed and no buffered record remains.
  bool wait_pop(DeviceDiscoveryRecord& output) {
    std::unique_lock<std::mutex> lock(mutex_);
    if (count_ == 0 && !closed_) {
      ++waiting_consumers_;
      condition_.wait(lock, [this] { return count_ != 0 || closed_; });
      --waiting_consumers_;
    }
    if (count_ == 0) return false;
    output = records_[head_];
    head_ = (head_ + 1U) % kCapacity;
    --count_;
    return true;
  }

  // Stop accepting, discard pending records, and wake a blocked consumer.
  std::size_t close_and_discard() {
    std::size_t discarded = 0;
    {
      std::lock_guard<std::mutex> lock(mutex_);
      closed_ = true;
      discarded = count_;
      head_ = 0;
      tail_ = 0;
      count_ = 0;
    }
    condition_.notify_all();
    return discarded;
  }

  std::uint64_t overflow_count() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return overflow_count_;
  }

  std::size_t waiting_consumers() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return waiting_consumers_;
  }

 private:
  mutable std::mutex mutex_;
  std::condition_variable condition_;
  std::array<DeviceDiscoveryRecord, kCapacity> records_{};
  std::size_t head_{0};
  std::size_t tail_{0};
  std::size_t count_{0};
  std::size_t waiting_consumers_{0};
  std::uint64_t overflow_count_{0};
  bool closed_{true};
};

}  // namespace robodog_livox_session
