#include "robodog_livox_session/shutdown_semaphore.hpp"

#include <atomic>
#include <chrono>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

using robodog_livox_session::ShutdownSemaphore;

void require(bool condition, const char* message) {
  if (!condition) throw std::runtime_error(message);
}

void test_signal_and_counting() {
  ShutdownSemaphore semaphore;
  std::atomic<bool> woke{false};
  std::thread waiter([&] { woke.store(semaphore.wait()); });
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
  while (semaphore.waiting_count() != 1U &&
         std::chrono::steady_clock::now() < deadline) {
    std::this_thread::yield();
  }
  require(semaphore.waiting_count() == 1U,
          "worker did not reach the blocking wait");
  semaphore.signal();
  waiter.join();
  require(woke.load(), "signal did not release waiter");
}

void test_close_wakes_all_blocked_waiters() {
  ShutdownSemaphore semaphore;
  constexpr int kWaiters = 6;
  std::atomic<int> returned{0};
  std::atomic<int> accepted{0};
  std::vector<std::thread> waiters;
  for (int i = 0; i < kWaiters; ++i) {
    waiters.emplace_back([&] {
      if (semaphore.wait()) accepted.fetch_add(1);
      returned.fetch_add(1);
    });
  }

  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
  while (semaphore.waiting_count() != kWaiters &&
         std::chrono::steady_clock::now() < deadline) {
    std::this_thread::yield();
  }
  require(semaphore.waiting_count() == kWaiters,
          "not all workers reached the blocking wait");
  semaphore.close();
  for (auto& waiter : waiters) waiter.join();

  require(returned.load() == kWaiters, "close failed to wake every waiter");
  require(accepted.load() == 0, "closed semaphore admitted a waiter");
  require(semaphore.closed(), "closed state not observable");
  semaphore.signal();
  require(!semaphore.wait(), "signal reopened a closed semaphore");
}

int main() {
  try {
    test_signal_and_counting();
    test_close_wakes_all_blocked_waiters();
    std::cout << "2 shutdown semaphore test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
