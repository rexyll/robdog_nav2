#include "robodog_livox_session/spsc_ring_queue.hpp"

#include <atomic>
#include <cstdint>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

using robodog_livox_session::SpscRingQueue;

void require(bool condition, const char* message) {
  if (!condition) throw std::runtime_error(message);
}

struct Sample {
  std::uint64_t sequence{0};
  std::uint32_t handle{0};
  std::uint32_t point_count{0};
};

void test_capacity_and_fifo() {
  SpscRingQueue<Sample> queue(4);
  require(queue.capacity() == 4, "capacity mismatch");
  require(queue.empty(), "new queue not empty");
  require(queue.try_push(Sample{1, 17, 10}), "push 1 failed");
  require(queue.try_push(Sample{2, 17, 20}), "push 2 failed");
  require(queue.try_push(Sample{3, 17, 30}), "push 3 failed");
  require(queue.try_push(Sample{4, 17, 40}), "push 4 failed");
  require(!queue.try_push(Sample{5, 17, 50}), "full queue accepted a fifth item");
  Sample out;
  for (std::uint64_t i = 1; i <= 4; ++i) {
    require(queue.try_pop(out), "pop unexpectedly failed");
    require(out.sequence == i && out.handle == 17 &&
                out.point_count == i * 10,
            "FIFO sample contents were corrupted");
  }
  require(!queue.try_pop(out), "empty queue returned an item");
}

void test_concurrent_spsc_order_and_payload_integrity() {
  constexpr std::uint64_t kItems = 200000;
  SpscRingQueue<Sample> queue(1024);
  std::atomic<bool> producer_ok{true};
  std::atomic<bool> consumer_ok{true};

  std::thread producer([&] {
    for (std::uint64_t i = 1; i <= kItems; ++i) {
      Sample sample{i, 0x1234U, static_cast<std::uint32_t>(i % 65521U)};
      while (!queue.try_push(std::move(sample))) {
        std::this_thread::yield();
      }
    }
  });

  std::thread consumer([&] {
    Sample sample;
    for (std::uint64_t expected = 1; expected <= kItems; ++expected) {
      while (!queue.try_pop(sample)) {
        std::this_thread::yield();
      }
      if (sample.sequence != expected || sample.handle != 0x1234U ||
          sample.point_count != static_cast<std::uint32_t>(expected % 65521U)) {
        consumer_ok.store(false);
      }
    }
  });

  producer.join();
  consumer.join();
  require(producer_ok.load(), "producer failed");
  require(consumer_ok.load(), "consumer observed ordering/payload corruption");
  require(queue.empty(), "queue not empty after drain");
}

int main() {
  try {
    test_capacity_and_fifo();
    test_concurrent_spsc_order_and_payload_integrity();
    std::cout << "2 SPSC queue test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
