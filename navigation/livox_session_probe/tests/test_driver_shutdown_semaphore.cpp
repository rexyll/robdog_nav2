#include "semaphore.h"

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <mutex>
#include <thread>
#include <vector>

namespace {

bool wait_for_ready(std::condition_variable& cv, std::mutex& mutex,
                    int& ready, int expected) {
  std::unique_lock<std::mutex> lock(mutex);
  return cv.wait_for(lock, std::chrono::seconds(2),
                     [&] { return ready == expected; });
}

int test_close_releases_waiters() {
  livox_ros::Semaphore semaphore;
  constexpr int kWaiters = 6;
  std::mutex mutex;
  std::condition_variable cv;
  int ready = 0;
  std::atomic<int> returned{0};
  std::atomic<int> closed{0};
  std::vector<std::thread> workers;
  for (int i = 0; i < kWaiters; ++i) {
    workers.emplace_back([&] {
      {
        std::lock_guard<std::mutex> lock(mutex);
        ++ready;
        cv.notify_all();
      }
      if (!semaphore.Wait()) closed.fetch_add(1);
      returned.fetch_add(1);
    });
  }
  const bool all_ready = wait_for_ready(cv, mutex, ready, kWaiters);
  semaphore.Close();
  for (auto& worker : workers) worker.join();
  if (!all_ready || returned.load() != kWaiters || closed.load() != kWaiters) {
    std::cerr << "Close did not release all actual driver Semaphore waiters\n";
    return 1;
  }
  if (semaphore.Wait()) {
    std::cerr << "Wait succeeded after terminal Close\n";
    return 2;
  }
  semaphore.Signal();
  if (semaphore.Wait()) {
    std::cerr << "Signal reopened a closed driver Semaphore\n";
    return 3;
  }
  return 0;
}

int test_signal_and_count() {
  livox_ros::Semaphore semaphore;
  semaphore.Signal();
  semaphore.Signal();
  if (semaphore.GetCount() != 2 || !semaphore.Wait() ||
      !semaphore.Wait() || semaphore.GetCount() != 0) {
    std::cerr << "driver Semaphore counting semantics changed\n";
    return 4;
  }
  semaphore.Close();
  return 0;
}

}  // namespace

int main() {
  const int close_rc = test_close_releases_waiters();
  if (close_rc != 0) return close_rc;
  const int count_rc = test_signal_and_count();
  if (count_rc != 0) return count_rc;
  std::cout << "actual pinned-driver Semaphore close/count tests passed\n";
  return 0;
}
