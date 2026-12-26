#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <type_traits>
#include <utility>
#include <vector>

namespace robodog_livox_session {

// Fixed-capacity single-producer/single-consumer queue. The producer owns
// head_, the consumer owns tail_. A slot is published with release and read
// after acquire; volatile is deliberately not used for synchronization.
template <typename T>
class SpscRingQueue final {
 public:
  explicit SpscRingQueue(std::size_t capacity)
      : slots_(capacity), capacity_(capacity), mask_(capacity - 1U) {
    static_assert(std::is_default_constructible<T>::value,
                  "SpscRingQueue requires default-constructible slots");
    if (capacity < 2U || (capacity & (capacity - 1U)) != 0U) {
      throw std::invalid_argument("SpscRingQueue capacity must be a power of two >= 2");
    }
  }

  SpscRingQueue(const SpscRingQueue&) = delete;
  SpscRingQueue& operator=(const SpscRingQueue&) = delete;

  bool try_push(const T& value) {
    const std::uint64_t head = head_.load(std::memory_order_relaxed);
    const std::uint64_t tail = tail_.load(std::memory_order_acquire);
    if (head - tail >= capacity_) {
      return false;
    }
    slots_[static_cast<std::size_t>(head) & mask_] = value;
    head_.store(head + 1U, std::memory_order_release);
    return true;
  }

  bool try_push(T&& value) {
    const std::uint64_t head = head_.load(std::memory_order_relaxed);
    const std::uint64_t tail = tail_.load(std::memory_order_acquire);
    if (head - tail >= capacity_) {
      return false;
    }
    slots_[static_cast<std::size_t>(head) & mask_] = std::move(value);
    head_.store(head + 1U, std::memory_order_release);
    return true;
  }

  bool try_pop(T& output) {
    const std::uint64_t tail = tail_.load(std::memory_order_relaxed);
    const std::uint64_t head = head_.load(std::memory_order_acquire);
    if (tail == head) {
      return false;
    }
    output = std::move(slots_[static_cast<std::size_t>(tail) & mask_]);
    tail_.store(tail + 1U, std::memory_order_release);
    return true;
  }

  bool empty() const noexcept {
    return tail_.load(std::memory_order_acquire) ==
           head_.load(std::memory_order_acquire);
  }

  std::uint64_t approximate_size() const noexcept {
    const auto head = head_.load(std::memory_order_acquire);
    const auto tail = tail_.load(std::memory_order_acquire);
    return head - tail;
  }

  std::size_t capacity() const noexcept { return capacity_; }

 private:
  std::vector<T> slots_;
  const std::size_t capacity_;
  const std::size_t mask_;
  alignas(64) std::atomic<std::uint64_t> head_{0};
  alignas(64) std::atomic<std::uint64_t> tail_{0};
};

}  // namespace robodog_livox_session
