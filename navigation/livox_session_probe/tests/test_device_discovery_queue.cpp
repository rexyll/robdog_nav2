#include "robodog_livox_session/device_discovery_queue.hpp"

#include <atomic>
#include <cstdint>
#include <iostream>
#include <thread>

namespace {
using robodog_livox_session::BoundedDeviceDiscoveryQueue;
using robodog_livox_session::DeviceDiscoveryRecord;

int failures = 0;

#define CHECK(expr) do { \
  if (!(expr)) { \
    std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " #expr "\n"; \
    ++failures; \
  } \
} while (false)

DeviceDiscoveryRecord MakeRecord(std::uint32_t handle) {
  DeviceDiscoveryRecord record{};
  record.handle = handle;
  record.device_type = 9;
  for (std::size_t i = 0; i < record.serial_number.size(); ++i) {
    record.serial_number[i] = static_cast<std::uint8_t>(handle + i);
  }
  return record;
}

void TestBufferBeforeConsumerAndFifo() {
  BoundedDeviceDiscoveryQueue queue;
  queue.open();
  const auto first = MakeRecord(11);
  const auto second = MakeRecord(12);
  const auto third = MakeRecord(13);
  CHECK(queue.try_push(first));
  CHECK(queue.try_push(second));
  CHECK(queue.try_push(third));

  DeviceDiscoveryRecord output{};
  CHECK(queue.wait_pop(output));
  CHECK(output.handle == first.handle);
  CHECK(output.device_type == first.device_type);
  CHECK(output.serial_number == first.serial_number);
  CHECK(queue.wait_pop(output));
  CHECK(output.handle == second.handle);
  CHECK(output.serial_number == second.serial_number);
  CHECK(queue.wait_pop(output));
  CHECK(output.handle == third.handle);
  CHECK(output.serial_number == third.serial_number);
  CHECK(queue.close_and_discard() == 0);
}

void TestCapacityAndOverflowAccounting() {
  BoundedDeviceDiscoveryQueue queue;
  queue.open();
  for (std::size_t i = 0; i < BoundedDeviceDiscoveryQueue::kCapacity; ++i) {
    CHECK(queue.try_push(MakeRecord(static_cast<std::uint32_t>(100 + i))));
  }
  CHECK(!queue.try_push(MakeRecord(999)));
  CHECK(!queue.try_push(MakeRecord(1000)));
  CHECK(queue.overflow_count() == 2);
  CHECK(queue.close_and_discard() == BoundedDeviceDiscoveryQueue::kCapacity);
  CHECK(queue.overflow_count() == 2);
  CHECK(!queue.try_push(MakeRecord(1001)));
}

void TestCloseWakesWaiterAndReopen() {
  BoundedDeviceDiscoveryQueue queue;
  queue.open();
  std::atomic<bool> waiter_returned{false};
  std::thread waiter([&] {
    DeviceDiscoveryRecord output{};
    waiter_returned.store(!queue.wait_pop(output), std::memory_order_release);
  });

  while (queue.waiting_consumers() == 0) {
    std::this_thread::yield();
  }
  CHECK(queue.close_and_discard() == 0);
  waiter.join();
  CHECK(waiter_returned.load(std::memory_order_acquire));

  queue.open();
  const auto record = MakeRecord(77);
  CHECK(queue.try_push(record));
  DeviceDiscoveryRecord output{};
  CHECK(queue.wait_pop(output));
  CHECK(output.handle == record.handle);
  CHECK(output.serial_number == record.serial_number);
  CHECK(queue.close_and_discard() == 0);
}
}  // namespace

int main() {
  TestBufferBeforeConsumerAndFifo();
  TestCapacityAndOverflowAccounting();
  TestCloseWakesWaiterAndReopen();
  if (failures != 0) {
    std::cerr << failures << " device discovery queue checks failed\n";
    return 1;
  }
  std::cout << "All bounded device discovery queue checks passed.\n";
  return 0;
}
