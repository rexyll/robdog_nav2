#include "robodog_livox_session/mutex_ring_queue.hpp"

#include <atomic>
#include <cstdint>
#include <exception>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

using robodog_livox_session::MutexRingQueue;

void require(bool condition, const char* message) {
  if (!condition) throw std::runtime_error(message);
}

struct Sample {
  std::uint32_t producer{0};
  std::uint32_t sequence{0};
  std::uint32_t handle{0};
};

void test_capacity_fifo_and_wraparound() {
  MutexRingQueue<Sample> queue(3);
  require(queue.try_push(Sample{0, 1, 42}), "push 1 failed");
  require(queue.try_push(Sample{0, 2, 42}), "push 2 failed");
  require(queue.try_push(Sample{0, 3, 42}), "push 3 failed");
  require(!queue.try_push(Sample{0, 4, 42}), "full queue accepted another item");

  Sample out;
  for (std::uint32_t i = 1; i <= 2; ++i) {
    require(queue.try_pop(out), "pop failed");
    require(out.sequence == i, "FIFO order mismatch");
  }
  require(queue.try_push(Sample{0, 4, 42}), "wraparound push failed");
  for (std::uint32_t i = 3; i <= 4; ++i) {
    require(queue.try_pop(out), "wraparound pop failed");
    require(out.sequence == i && out.handle == 42, "wraparound payload mismatch");
  }
  require(queue.empty(), "queue should be empty");
}

void test_multiple_producers_single_consumer() {
  constexpr std::uint32_t kProducers = 8;
  constexpr std::uint32_t kPerProducer = 5000;
  constexpr std::uint32_t kTotal = kProducers * kPerProducer;
  MutexRingQueue<Sample> queue(256);
  std::atomic<std::uint32_t> produced{0};
  std::atomic<std::uint32_t> consumed{0};
  std::atomic<bool> consumer_ok{true};
  std::vector<std::thread> producers;

  for (std::uint32_t producer = 0; producer < kProducers; ++producer) {
    producers.emplace_back([&, producer] {
      for (std::uint32_t sequence = 1; sequence <= kPerProducer; ++sequence) {
        Sample sample{producer, sequence, 100U + producer};
        while (!queue.try_push(std::move(sample))) {
          std::this_thread::yield();
        }
        produced.fetch_add(1);
      }
    });
  }

  std::thread consumer([&] {
    std::vector<std::uint32_t> last_seen(kProducers, 0U);
    Sample sample;
    while (consumed.load() < kTotal) {
      if (!queue.try_pop(sample)) {
        std::this_thread::yield();
        continue;
      }
      if (sample.producer >= kProducers ||
          sample.sequence != last_seen[sample.producer] + 1U ||
          sample.handle != 100U + sample.producer) {
        consumer_ok.store(false);
      } else {
        last_seen[sample.producer] = sample.sequence;
      }
      consumed.fetch_add(1);
    }
    for (const auto last : last_seen) {
      if (last != kPerProducer) consumer_ok.store(false);
    }
  });

  for (auto& producer : producers) producer.join();
  consumer.join();
  require(produced.load() == kTotal && consumed.load() == kTotal,
          "producer/consumer count mismatch");
  require(consumer_ok.load(), "MPSC payload or per-producer order corrupted");
  require(queue.empty(), "queue not empty after drain");
}

int main() {
  try {
    test_capacity_fifo_and_wraparound();
    test_multiple_producers_single_consumer();
    std::cout << "2 mutex ring queue test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
