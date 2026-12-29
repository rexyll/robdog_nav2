#include "comm/ldq.h"
#include "robodog_livox_session/sample_association.hpp"

#include <atomic>
#include <cstdint>
#include <iostream>
#include <set>
#include <string>
#include <thread>
#include <vector>

namespace {
using livox_ros::ImuData;
using livox_ros::LidarDataQueue;
using livox_ros::LidarImuDataQueue;
using livox_ros::PointPacket;
using livox_ros::PointXyzlt;
using livox_ros::StoragePacket;
using robodog_livox_session::MetadataState;
using robodog_livox_session::SampleAssociation;

int failures = 0;

#define CHECK(expr) do { \
  if (!(expr)) { \
    std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " #expr "\n"; \
    ++failures; \
  } \
} while (false)

SampleAssociation MakeAssociation(std::uint32_t handle, std::uint64_t sequence) {
  SampleAssociation a;
  a.handle = handle;
  a.metadata_request_generation = 17;
  a.ingress_sequence = sequence;
  a.metadata_state = MetadataState::MetadataValidated;
  a.serial_number = "3JEDH760010001";
  a.powerup_count = 0x10203040U;
  a.time_sync_type = 2;
  a.metadata_validated = true;
  a.sample_admission_allowed = false;
  return a;
}

bool SameAssociation(const SampleAssociation& a, const SampleAssociation& b) {
  return a.handle == b.handle &&
      a.metadata_request_generation == b.metadata_request_generation &&
      a.ingress_sequence == b.ingress_sequence &&
      a.metadata_state == b.metadata_state &&
      a.serial_number == b.serial_number &&
      a.powerup_count == b.powerup_count &&
      a.time_sync_type == b.time_sync_type &&
      a.metadata_validated == b.metadata_validated &&
      a.sample_admission_allowed == b.sample_admission_allowed;
}

bool TestPointQueueRoundTripAndWrap() {
  LidarDataQueue queue{};
  CHECK(livox_ros::InitQueue(&queue, 4));
  for (std::uint64_t seq = 1; seq <= 40; ++seq) {
    PointXyzlt point{};
    point.x = static_cast<float>(seq);
    point.y = static_cast<float>(seq * 2);
    point.z = -static_cast<float>(seq);
    point.intensity = static_cast<float>(seq % 255);
    point.tag = static_cast<std::uint8_t>(seq % 16);
    point.line = static_cast<std::uint8_t>(seq % 4);
    point.offset_time = seq * 1000;
    PointPacket packet{};
    packet.handle = 7;
    packet.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
    packet.points_num = 1;
    packet.points = &point;
    const auto association = MakeAssociation(7, seq);
    CHECK(livox_ros::QueuePushAny(
        &queue, reinterpret_cast<std::uint8_t*>(&packet), seq * 10000, association) == 1);

    StoragePacket out{};
    CHECK(livox_ros::QueuePop(&queue, &out));
    CHECK(out.handle == packet.handle);
    CHECK(out.lidar_type == livox_ros::kLivoxLidarType);
    CHECK(out.base_time == seq * 10000);
    CHECK(out.points_num == 1);
    CHECK(out.points.size() == 1);
    if (out.points.size() == 1) {
      CHECK(out.points[0].x == point.x);
      CHECK(out.points[0].y == point.y);
      CHECK(out.points[0].z == point.z);
      CHECK(out.points[0].intensity == point.intensity);
      CHECK(out.points[0].tag == point.tag);
      CHECK(out.points[0].line == point.line);
      CHECK(out.points[0].offset_time == point.offset_time);
    }
    CHECK(SameAssociation(out.association, association));
    CHECK(livox_ros::QueueIsEmpty(&queue));
  }
  CHECK(livox_ros::DeInitQueue(&queue));
  return failures == 0;
}

bool TestPointQueueCapacityAndInputGuards() {
  LidarDataQueue queue{};
  CHECK(livox_ros::InitQueue(&queue, 2));
  PointXyzlt point{};
  PointPacket packet{};
  packet.handle = 9;
  packet.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
  packet.points_num = 1;
  packet.points = &point;
  const auto a1 = MakeAssociation(9, 1);
  const auto a2 = MakeAssociation(9, 2);
  const auto a3 = MakeAssociation(9, 3);
  CHECK(livox_ros::QueuePushAny(&queue, reinterpret_cast<std::uint8_t*>(&packet), 1, a1) == 1);
  CHECK(livox_ros::QueuePushAny(&queue, reinterpret_cast<std::uint8_t*>(&packet), 2, a2) == 1);
  CHECK(livox_ros::QueueIsFull(&queue));
  CHECK(livox_ros::QueuePushAny(&queue, reinterpret_cast<std::uint8_t*>(&packet), 3, a3) == 0);
  CHECK(livox_ros::QueueUsedSize(&queue) == 2);

  StoragePacket out{};
  CHECK(livox_ros::QueuePop(&queue, &out));
  CHECK(SameAssociation(out.association, a1));
  CHECK(livox_ros::QueuePop(&queue, &out));
  CHECK(SameAssociation(out.association, a2));
  CHECK(livox_ros::QueueIsEmpty(&queue));

  // PubHandler aggregates a whole publish interval into PointPacket. The
  // legacy kMaxPointPerEthPacket constant is not a cap on this vector.
  std::vector<PointXyzlt> aggregated_points(
      static_cast<std::size_t>(livox_ros::kMaxPointPerEthPacket) + 1U);
  for (std::size_t i = 0; i < aggregated_points.size(); ++i) {
    aggregated_points[i].x = static_cast<float>(i);
    aggregated_points[i].offset_time = static_cast<std::uint64_t>(i + 1000U);
  }
  packet.points_num = static_cast<std::uint32_t>(aggregated_points.size());
  packet.points = aggregated_points.data();
  CHECK(livox_ros::QueuePushAny(
      &queue, reinterpret_cast<std::uint8_t*>(&packet), 30000, a3) == 1);
  CHECK(livox_ros::QueuePop(&queue, &out));
  CHECK(out.points_num == aggregated_points.size());
  CHECK(out.points.size() == aggregated_points.size());
  CHECK(out.handle == packet.handle);
  CHECK(out.lidar_type == livox_ros::kLivoxLidarType);
  CHECK(out.base_time == 30000);
  CHECK(SameAssociation(out.association, a3));
  if (out.points.size() == aggregated_points.size()) {
    CHECK(out.points.front().offset_time == 1000);
    CHECK(out.points.back().offset_time ==
          static_cast<std::uint64_t>(aggregated_points.size() - 1U + 1000U));
  }

  packet.points_num = 1;
  packet.points = nullptr;
  CHECK(livox_ros::QueuePushAny(
      &queue, reinterpret_cast<std::uint8_t*>(&packet), 4, a3) == 0);
  packet.points = &point;
  packet.points_num = 0;
  CHECK(livox_ros::QueuePushAny(
      &queue, reinterpret_cast<std::uint8_t*>(&packet), 5, a3) == 0);
  packet.points_num = 1;

  auto mismatched_association = a3;
  mismatched_association.handle = packet.handle + 1;
  CHECK(livox_ros::QueuePushAny(
      &queue, reinterpret_cast<std::uint8_t*>(&packet), 6,
      mismatched_association) == 0);

  auto admission_enabled_association = a3;
  admission_enabled_association.sample_admission_allowed = true;
  CHECK(livox_ros::QueuePushAny(
      &queue, reinterpret_cast<std::uint8_t*>(&packet), 7,
      admission_enabled_association) == 0);
  CHECK(livox_ros::QueuePushAny(&queue, nullptr, 8, a3) == 0);
  CHECK(livox_ros::QueuePushAny(
      nullptr, reinterpret_cast<std::uint8_t*>(&packet), 9, a3) == 0);
  CHECK(livox_ros::QueueIsEmpty(&queue));
  CHECK(!livox_ros::QueuePop(&queue, &out));
  CHECK(livox_ros::DeInitQueue(&queue));
  return failures == 0;
}

bool TestImuQueueRoundTripAndFifo() {
  LidarImuDataQueue queue;
  for (std::uint64_t seq = 1; seq <= 64; ++seq) {
    ImuData in{};
    in.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
    in.handle = 11;
    in.slot = 3;
    in.time_stamp = seq * 1000000;
    in.gyro_x = static_cast<float>(seq);
    in.gyro_y = static_cast<float>(seq + 1);
    in.gyro_z = static_cast<float>(seq + 2);
    in.acc_x = static_cast<float>(seq + 3);
    in.acc_y = static_cast<float>(seq + 4);
    in.acc_z = static_cast<float>(seq + 5);
    in.association = MakeAssociation(11, seq);
    queue.Push(&in);
  }

  for (std::uint64_t seq = 1; seq <= 64; ++seq) {
    ImuData out{};
    CHECK(queue.Pop(out));
    CHECK(out.handle == 11);
    CHECK(out.lidar_type == static_cast<std::uint8_t>(livox_ros::kLivoxLidarType));
    CHECK(out.slot == 3);
    CHECK(out.time_stamp == seq * 1000000);
    CHECK(out.gyro_x == static_cast<float>(seq));
    CHECK(out.gyro_y == static_cast<float>(seq + 1));
    CHECK(out.gyro_z == static_cast<float>(seq + 2));
    CHECK(out.acc_x == static_cast<float>(seq + 3));
    CHECK(out.acc_y == static_cast<float>(seq + 4));
    CHECK(out.acc_z == static_cast<float>(seq + 5));
    CHECK(SameAssociation(out.association, MakeAssociation(11, seq)));
  }
  ImuData empty{};
  CHECK(!queue.Pop(empty));
  return failures == 0;
}

bool TestSharedTrackerAcrossPointAndImuQueues() {
  robodog_livox_session::DeviceMetadataRegistry registry;
  registry.observe_device(42);
  registry.observe_device(43);
  robodog_livox_session::SampleAssociationTracker tracker(registry);

  SampleAssociation point_association;
  SampleAssociation imu_association;
  SampleAssociation other_handle_association;
  CHECK(tracker.capture(42, point_association).accepted);
  CHECK(tracker.capture(42, imu_association).accepted);
  CHECK(tracker.capture(43, other_handle_association).accepted);
  CHECK(point_association.handle == 42);
  CHECK(imu_association.handle == 42);
  CHECK(point_association.ingress_sequence == 1);
  CHECK(imu_association.ingress_sequence == 2);
  CHECK(other_handle_association.handle == 43);
  CHECK(other_handle_association.ingress_sequence == 1);
  CHECK(point_association.metadata_state == MetadataState::Unknown);
  CHECK(!point_association.metadata_validated);
  CHECK(!point_association.sample_admission_allowed);

  LidarDataQueue point_queue{};
  CHECK(livox_ros::InitQueue(&point_queue, 2));
  PointXyzlt point{};
  PointPacket packet{};
  packet.handle = 42;
  packet.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
  packet.points_num = 1;
  packet.points = &point;
  CHECK(livox_ros::QueuePushAny(&point_queue,
      reinterpret_cast<std::uint8_t*>(&packet), 123, point_association) == 1);
  StoragePacket point_out{};
  CHECK(livox_ros::QueuePop(&point_queue, &point_out));
  CHECK(SameAssociation(point_out.association, point_association));
  CHECK(livox_ros::DeInitQueue(&point_queue));

  LidarImuDataQueue imu_queue;
  ImuData imu{};
  imu.handle = 42;
  imu.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
  imu.time_stamp = 456;
  imu.association = imu_association;
  imu_queue.Push(&imu);
  ImuData imu_out{};
  CHECK(imu_queue.Pop(imu_out));
  CHECK(SameAssociation(imu_out.association, imu_association));
  CHECK(imu_out.association.ingress_sequence != point_out.association.ingress_sequence);
  CHECK(imu_out.association.handle == point_out.association.handle);
  return failures == 0;
}

bool TestObserveDevicePreservesQueryStateAcrossSampleIngress() {
  robodog_livox_session::DeviceMetadataRegistry registry;
  constexpr std::uint32_t kHandle = 73;
  constexpr std::uint8_t kDeviceType = 9;
  const std::string kSerial = "3JEDH760010001";

  // A first sample may create the diagnostic entry before discovery metadata
  // has been queried. Starting a query must then survive later sample-side
  // observe_device() calls without resetting its pending generation.
  registry.observe_device(kHandle);
  const auto begin = registry.begin_mid360_query(kHandle, kSerial, kDeviceType);
  CHECK(begin.accepted);
  registry.observe_device(kHandle);

  robodog_livox_session::MetadataSnapshot snapshot{};
  CHECK(registry.snapshot(kHandle, snapshot));
  CHECK(snapshot.state == MetadataState::QueryPending);
  CHECK(snapshot.request_generation == begin.request_generation);
  CHECK(snapshot.expected_serial_number == kSerial);

  robodog_livox_session::SampleAssociationTracker tracker(registry);
  SampleAssociation pending{};
  CHECK(tracker.capture(kHandle, pending).accepted);
  CHECK(pending.metadata_state == MetadataState::QueryPending);
  CHECK(pending.metadata_request_generation == begin.request_generation);
  CHECK(!pending.metadata_validated && !pending.sample_admission_allowed);

  // A failed query is also sticky across subsequent sample observations.
  const auto failed = registry.fail_query(
      kHandle, begin.request_generation,
      robodog_livox_session::RegistryError::InvalidResponse,
      "synthetic query timeout");
  CHECK(failed.accepted);
  registry.observe_device(kHandle);
  CHECK(registry.snapshot(kHandle, snapshot));
  CHECK(snapshot.state == MetadataState::Faulted);
  CHECK(snapshot.detail == "synthetic query timeout");

  SampleAssociation faulted{};
  CHECK(tracker.capture(kHandle, faulted).accepted);
  CHECK(faulted.metadata_state == MetadataState::Faulted);
  CHECK(!faulted.metadata_validated && !faulted.sample_admission_allowed);
  CHECK(faulted.ingress_sequence == pending.ingress_sequence + 1);
  return failures == 0;
}

bool TestConcurrentQueueRetention() {
  constexpr std::uint32_t kProducers = 4;
  constexpr std::uint32_t kPerProducer = 1500;
  constexpr std::uint32_t kTotal = kProducers * kPerProducer;

  // The pinned driver's point ring queue has no internal mutex and is fed by
  // the SDK's single data IO worker. Exercise it serially; do not invent a
  // multi-producer contract that the upstream queue does not provide.
  LidarDataQueue point_queue{};
  CHECK(livox_ros::InitQueue(&point_queue, 8192));
  for (std::uint64_t seq = 1; seq <= kTotal; ++seq) {
    const std::uint32_t producer =
        static_cast<std::uint32_t>((seq - 1) / kPerProducer);
    PointXyzlt point{};
    point.x = static_cast<float>(producer);
    point.offset_time = seq;
    PointPacket packet{};
    packet.handle = 100 + producer;
    packet.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
    packet.points_num = 1;
    packet.points = &point;
    const auto association = MakeAssociation(packet.handle, seq);
    CHECK(livox_ros::QueuePushAny(
        &point_queue, reinterpret_cast<std::uint8_t*>(&packet), seq,
        association) == 1);
  }
  CHECK(livox_ros::QueueUsedSize(&point_queue) == kTotal);

  std::set<std::uint64_t> point_sequences;
  for (std::uint32_t i = 0; i < kTotal; ++i) {
    StoragePacket out{};
    CHECK(livox_ros::QueuePop(&point_queue, &out));
    CHECK(out.points_num == 1);
    CHECK(out.points.size() == 1);
    CHECK(out.handle == out.association.handle);
    CHECK(out.points.size() == 1 &&
          out.points[0].offset_time == out.association.ingress_sequence);
    CHECK(point_sequences.insert(out.association.ingress_sequence).second);
  }
  CHECK(point_sequences.size() == kTotal);
  CHECK(livox_ros::DeInitQueue(&point_queue));

  // The association tracker itself is shared by point and IMU ingress. Its
  // per-handle sequence assignment must remain unique under concurrent calls.
  robodog_livox_session::DeviceMetadataRegistry registry;
  registry.observe_device(500);
  robodog_livox_session::SampleAssociationTracker tracker(registry);
  std::vector<std::vector<std::uint64_t>> tracker_sequences(kProducers);
  std::atomic<bool> tracker_failed{false};
  std::vector<std::thread> producers;
  for (std::uint32_t producer = 0; producer < kProducers; ++producer) {
    producers.emplace_back([&, producer]() {
      auto& local_sequences = tracker_sequences[producer];
      local_sequences.reserve(kPerProducer);
      for (std::uint32_t i = 0; i < kPerProducer; ++i) {
        SampleAssociation association;
        const auto result = tracker.capture(500, association);
        if (!result.accepted || association.handle != 500 ||
            association.sample_admission_allowed) {
          tracker_failed.store(true, std::memory_order_relaxed);
          continue;
        }
        local_sequences.push_back(association.ingress_sequence);
      }
    });
  }
  for (auto& producer : producers) producer.join();
  CHECK(!tracker_failed.load(std::memory_order_relaxed));
  std::set<std::uint64_t> tracker_sequence_set;
  for (const auto& local_sequences : tracker_sequences) {
    for (const auto sequence : local_sequences) {
      CHECK(tracker_sequence_set.insert(sequence).second);
    }
  }
  CHECK(tracker_sequence_set.size() == kTotal);
  if (tracker_sequence_set.size() == kTotal) {
    CHECK(*tracker_sequence_set.begin() == 1);
    CHECK(*tracker_sequence_set.rbegin() == kTotal);
  }

  LidarImuDataQueue imu_queue;
  producers.clear();
  for (std::uint32_t producer = 0; producer < kProducers; ++producer) {
    producers.emplace_back([&, producer]() {
      for (std::uint32_t i = 0; i < kPerProducer; ++i) {
        const std::uint64_t seq =
            static_cast<std::uint64_t>(producer) * kPerProducer + i + 1;
        ImuData in{};
        in.handle = 200 + producer;
        in.lidar_type = static_cast<std::uint8_t>(livox_ros::kLivoxLidarType);
        in.time_stamp = seq;
        in.gyro_x = static_cast<float>(seq);
        in.association = MakeAssociation(in.handle, seq);
        imu_queue.Push(&in);
      }
    });
  }
  for (auto& producer : producers) producer.join();

  std::set<std::uint64_t> imu_sequences;
  for (std::uint32_t i = 0; i < kTotal; ++i) {
    ImuData out{};
    CHECK(imu_queue.Pop(out));
    CHECK(out.handle == out.association.handle);
    CHECK(out.time_stamp == out.association.ingress_sequence);
    CHECK(out.gyro_x == static_cast<float>(out.association.ingress_sequence));
    CHECK(imu_sequences.insert(out.association.ingress_sequence).second);
  }
  CHECK(imu_sequences.size() == kTotal);
  ImuData empty{};
  CHECK(!imu_queue.Pop(empty));
  return failures == 0;
}
}  // namespace

int main() {
  TestPointQueueRoundTripAndWrap();
  TestPointQueueCapacityAndInputGuards();
  TestImuQueueRoundTripAndFifo();
  TestSharedTrackerAcrossPointAndImuQueues();
  TestObserveDevicePreservesQueryStateAcrossSampleIngress();
  TestConcurrentQueueRetention();
  if (failures != 0) {
    std::cerr << failures << " driver queue association checks failed\n";
    return 1;
  }
  std::cout << "All pinned-driver queue association checks passed.\n";
  return 0;
}
