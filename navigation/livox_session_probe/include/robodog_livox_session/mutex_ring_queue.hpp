#pragma once

#include <cstddef>
#include <mutex>
#include <stdexcept>
#include <utility>
#include <vector>

namespace robodog_livox_session {

// Bounded multi-producer / single-consumer queue. A mutex is intentional:
// the pinned Livox SDK/driver callback threading model has not yet been
// proven to provide exactly one producer per device handle.
template <typename T>
class MutexRingQueue final {
 public:
  explicit MutexRingQueue(std::size_t capacity)
      : slots_(capacity), capacity_(capacity) {
    if (capacity == 0U) {
      throw std::invalid_argument("MutexRingQueue capacity must be non-zero");
    }
  }

  MutexRingQueue(const MutexRingQueue&) = delete;
  MutexRingQueue& operator=(const MutexRingQueue&) = delete;

  bool try_push(const T& value) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (size_ == capacity_) return false;
    slots_[write_index_] = value;
    write_index_ = (write_index_ + 1U) % capacity_;
    ++size_;
    return true;
  }

  bool try_push(T&& value) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (size_ == capacity_) return false;
    slots_[write_index_] = std::move(value);
    write_index_ = (write_index_ + 1U) % capacity_;
    ++size_;
    return true;
  }

  bool try_pop(T& output) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (size_ == 0U) return false;
    output = std::move(slots_[read_index_]);
    read_index_ = (read_index_ + 1U) % capacity_;
    --size_;
    return true;
  }

  bool empty() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return size_ == 0U;
  }

  std::size_t size() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return size_;
  }

  std::size_t capacity() const noexcept { return capacity_; }

 private:
  mutable std::mutex mutex_;
  std::vector<T> slots_;
  const std::size_t capacity_;
  std::size_t read_index_{0U};
  std::size_t write_index_{0U};
  std::size_t size_{0U};
};

}  // namespace robodog_livox_session
