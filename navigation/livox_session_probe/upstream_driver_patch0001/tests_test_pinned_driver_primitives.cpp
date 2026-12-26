#include <atomic>
#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <mutex>
#include <thread>
#include <unordered_set>
#include <vector>
#include "comm/comm.h"
#include "comm/ldq.h"
#include "comm/semaphore.h"
using namespace livox_ros;
#define CHECK(condition) do { if (!(condition)) { \
  std::cerr << "CHECK failed: " #condition << " at " << __FILE__ << ':' << __LINE__ << '\\n'; \
  std::abort(); \
} } while (false)
namespace {
void TestIdentityAndCapacity() {
  LidarDataQueue queue{};
  CHECK(InitQueue(&queue, 2));
  PointXyzlt point{};
  point.x = 1.25F;
  PointPacket packet{};
  packet.handle = 0x1234;
  packet.lidar_type = kLivoxLidarType;
  packet.points_num = 1;
  packet.points = &point;
  assert(QueuePushAny(&queue, reinterpret_cast<uint8_t *>(&packet), 111) == 1);
  assert(QueuePushAny(&queue, reinterpret_cast<uint8_t *>(&packet), 222) == 1);
  assert(QueueIsFull(&queue));
  assert(QueuePushAny(&queue, reinterpret_cast<uint8_t *>(&packet), 333) == 0);
  StoragePacket out{};
  assert(QueuePop(&queue, &out));
  assert(out.handle == packet.handle);
  assert(out.lidar_type == static_cast<LidarProtoType>(packet.lidar_type));
  assert(out.base_time == 111 && out.points_num == 1 && out.points.size() == 1);
  assert(out.points[0].x == point.x);
  assert(QueuePushAny(&queue, reinterpret_cast<uint8_t *>(&packet), 444) == 1);
  assert(QueuePop(&queue, &out) && out.base_time == 222);
  assert(QueuePop(&queue, &out) && out.base_time == 444);
  assert(!QueuePop(&queue, &out) && QueueIsEmpty(&queue));
  assert(DeInitQueue(&queue) && queue.storage_packet == nullptr);
}
void TestConcurrentProducersAndConsumer() {
  constexpr uint32_t kProducers = 4, kPerProducer = 2500;
  constexpr uint64_t kTotal = static_cast<uint64_t>(kProducers) * kPerProducer;
  LidarDataQueue queue{};
  assert(InitQueue(&queue, 64));
  std::atomic<uint32_t> producers_done{0};
  std::atomic<uint64_t> consumed{0};
  std::mutex seen_mutex;
  std::unordered_set<uint64_t> seen;
  seen.reserve(static_cast<size_t>(kTotal));
  std::thread consumer([&] {
    StoragePacket out{};
    while (consumed.load(std::memory_order_relaxed) < kTotal) {
      if (!QueuePop(&queue, &out)) { std::this_thread::yield(); continue; }
      assert(out.points_num == 1 && out.points.size() == 1);
      assert(out.lidar_type == kLivoxLidarType && out.handle < kProducers);
      std::lock_guard<std::mutex> lock(seen_mutex);
      assert(seen.insert(out.base_time).second);
      consumed.fetch_add(1, std::memory_order_relaxed);
    }
  });
  std::vector<std::thread> producers;
  for (uint32_t producer = 0; producer < kProducers; ++producer) {
    producers.emplace_back([&, producer] {
      PointXyzlt point{};
      point.x = static_cast<float>(producer);
      PointPacket packet{};
      packet.handle = producer;
      packet.lidar_type = kLivoxLidarType;
      packet.points_num = 1;
      packet.points = &point;
      for (uint32_t seq = 0; seq < kPerProducer; ++seq) {
        const uint64_t id = static_cast<uint64_t>(producer) * kPerProducer + seq + 1;
        while (QueuePushAny(&queue, reinterpret_cast<uint8_t *>(&packet), id) == 0)
          std::this_thread::yield();
      }
      producers_done.fetch_add(1, std::memory_order_release);
    });
  }
  for (auto &producer : producers) producer.join();
  consumer.join();
  assert(producers_done.load(std::memory_order_acquire) == kProducers);
  assert(consumed.load() == kTotal && seen.size() == kTotal);
  assert(QueueIsEmpty(&queue));
  assert(DeInitQueue(&queue));
}
void TestCloseWakesAllWaiters() {
  Semaphore semaphore(0);
  constexpr uint32_t kWaiters = 6;
  std::atomic<uint32_t> entered{0}, released{0};
  std::vector<std::thread> waiters;
  for (uint32_t i = 0; i < kWaiters; ++i) waiters.emplace_back([&] {
    entered.fetch_add(1, std::memory_order_release);
    if (!semaphore.Wait()) released.fetch_add(1, std::memory_order_relaxed);
  });
  while (entered.load(std::memory_order_acquire) != kWaiters) std::this_thread::yield();
  semaphore.Close();
  for (auto &waiter : waiters) waiter.join();
  assert(released.load() == kWaiters);
  assert(!semaphore.Wait());
  semaphore.Signal();
  assert(!semaphore.Wait());
}
void TestBinarySignal() {
  Semaphore semaphore(0);
  semaphore.Signal();
  semaphore.Signal();
  assert(semaphore.GetCount() == 1);
  assert(semaphore.Wait() && semaphore.GetCount() == 0);
  semaphore.Close();
  assert(!semaphore.Wait());
}
}
int main() {
  TestIdentityAndCapacity();
  TestConcurrentProducersAndConsumer();
  TestCloseWakesAllWaiters();
  TestBinarySignal();
  std::cout << "pinned driver queue/semaphore tests passed\n";
  return 0;
}
