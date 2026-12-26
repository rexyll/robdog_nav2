#pragma once

#include <cstddef>
#include <condition_variable>
#include <mutex>

namespace robodog_livox_session {

// Counting semaphore with an explicit terminal close state. close() wakes
// every blocked waiter; wait() returns false after close rather than hanging
// indefinitely. Calls after close cannot reopen the semaphore.
class ShutdownSemaphore final {
 public:
  explicit ShutdownSemaphore(unsigned int initial_count = 0U)
      : count_(initial_count) {}

  ShutdownSemaphore(const ShutdownSemaphore&) = delete;
  ShutdownSemaphore& operator=(const ShutdownSemaphore&) = delete;

  void signal() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (closed_) return;
    ++count_;
    condition_.notify_one();
  }

  bool wait() {
    std::unique_lock<std::mutex> lock(mutex_);
    ++waiters_;
    condition_.wait(lock, [this] { return closed_ || count_ > 0U; });
    --waiters_;
    if (closed_) return false;
    --count_;
    return true;
  }

  void close() {
    std::lock_guard<std::mutex> lock(mutex_);
    closed_ = true;
    condition_.notify_all();
  }

  std::size_t waiting_count() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return waiters_;
  }

  bool closed() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return closed_;
  }

 private:
  mutable std::mutex mutex_;
  std::condition_variable condition_;
  unsigned int count_{0U};
  std::size_t waiters_{0U};
  bool closed_{false};
};

}  // namespace robodog_livox_session
