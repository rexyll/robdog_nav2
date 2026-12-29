// The MIT License (MIT)
//
// Copyright 2026 RobDog Navigation Project contributors
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.
//
#include "comm/lidar_imu_data_queue.h"

#include <chrono>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include <gtest/gtest.h>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/header.hpp>

#include "lddc.h"
#include "robodog_livox_session/sample_association.hpp"

namespace livox_ros {

// Friend access is kept in this narrow shim. TEST_F bodies are generated in
// subclasses of the fixture, and friendship granted to the fixture itself
// does not extend to those generated subclasses.
class LddcRosPublishTestAccess {
 public:
  static PublisherPtr GetCurrentPublisher(Lddc& lddc, uint8_t index) {
    return lddc.GetCurrentPublisher(index);
  }

  static PublisherPtr GetCurrentLidarAssociationPublisher(Lddc& lddc,
                                                           uint8_t index) {
    return lddc.GetCurrentLidarAssociationPublisher(index);
  }

  static PublisherPtr GetCurrentImuPublisher(Lddc& lddc, uint8_t index) {
    return lddc.GetCurrentImuPublisher(index);
  }

  static PublisherPtr GetCurrentImuAssociationPublisher(Lddc& lddc,
                                                          uint8_t index) {
    return lddc.GetCurrentImuAssociationPublisher(index);
  }

  static void PublishPointcloud2Data(
      Lddc& lddc, uint8_t index, uint64_t timestamp,
      const PointCloud2& cloud, uint32_t expected_handle,
      const robodog_livox_session::SampleAssociation& association) {
    lddc.PublishPointcloud2Data(index, timestamp, cloud, expected_handle,
                                association);
  }

  static void PublishCustomPointData(
      Lddc& lddc, const CustomMsg& message, uint8_t index,
      uint32_t expected_handle,
      const robodog_livox_session::SampleAssociation& association) {
    lddc.PublishCustomPointData(message, index, expected_handle, association);
  }

  static void PublishImuData(Lddc& lddc, LidarImuDataQueue& queue,
                             uint8_t index) {
    lddc.PublishImuData(queue, index);
  }
};

class LddcRosPublishTest : public ::testing::Test {
 protected:
  static void SetUpTestSuite() {
    if (!rclcpp::ok()) {
      rclcpp::init(0, nullptr);
    }
  }

  static void TearDownTestSuite() {
    if (rclcpp::ok()) {
      rclcpp::shutdown();
    }
  }

  static std::shared_ptr<rclcpp::Node> MakeNode(const std::string& name_space) {
    rclcpp::NodeOptions options;
    options.arguments({"--ros-args", "-r", "__ns:=" + name_space});
    return std::make_shared<rclcpp::Node>("publisher_path_test", options);
  }

  template <typename Predicate>
  static bool SpinUntil(rclcpp::executors::SingleThreadedExecutor& executor,
                        Predicate predicate) {
    const auto deadline = std::chrono::steady_clock::now() +
                          std::chrono::seconds(3);
    while (std::chrono::steady_clock::now() < deadline) {
      executor.spin_some();
      if (predicate()) {
        return true;
      }
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    executor.spin_some();
    return predicate();
  }

  static void SpinFor(rclcpp::executors::SingleThreadedExecutor& executor,
                      std::chrono::milliseconds duration) {
    const auto deadline = std::chrono::steady_clock::now() + duration;
    while (std::chrono::steady_clock::now() < deadline) {
      executor.spin_some();
      std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    executor.spin_some();
  }

  static robodog_livox_session::SampleAssociation MakeAssociation(
      uint32_t handle, uint64_t sequence) {
    robodog_livox_session::SampleAssociation association;
    association.handle = handle;
    association.metadata_request_generation = 7;
    association.ingress_sequence = sequence;
    association.metadata_state =
        robodog_livox_session::MetadataState::QueryPending;
    association.serial_number = "MID360-SYNTHETIC";
    association.powerup_count = 19;
    association.time_sync_type = 2;
    association.metadata_validated = false;
    association.sample_admission_allowed = false;
    return association;
  }

  static void ExpectHeaderEqual(const std_msgs::msg::Header& lhs,
                                const std_msgs::msg::Header& rhs) {
    EXPECT_EQ(lhs.stamp.sec, rhs.stamp.sec);
    EXPECT_EQ(lhs.stamp.nanosec, rhs.stamp.nanosec);
    EXPECT_EQ(lhs.frame_id, rhs.frame_id);
  }

  static void ExpectAssociationFields(
      const livox_ros_driver2::msg::SampleAssociation& message,
      uint32_t handle, uint64_t sequence) {
    EXPECT_EQ(message.handle, handle);
    EXPECT_EQ(message.metadata_request_generation, 7u);
    EXPECT_EQ(message.ingress_sequence, sequence);
    EXPECT_EQ(message.metadata_state,
              livox_ros_driver2::msg::SampleAssociation::
                  METADATA_QUERY_PENDING);
    EXPECT_EQ(message.serial_number, "MID360-SYNTHETIC");
    EXPECT_EQ(message.powerup_count, 19u);
    EXPECT_EQ(message.time_sync_type, 2u);
    EXPECT_FALSE(message.metadata_validated);
    EXPECT_FALSE(message.sample_admission_allowed);
  }
};

TEST_F(LddcRosPublishTest, PointCloud2PublishesPairAndRejectsInvalid) {
  constexpr uint32_t kHandle = 0x1234;
  constexpr uint64_t kSequence = 42;
  auto node = MakeNode("/assoc_pointcloud2");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 0, kSourceRawLidar, kOutputToRos, 10.0, frame_id);
  lddc.SetRosNode(node.get());

  std::vector<sensor_msgs::msg::PointCloud2> data_messages;
  std::vector<livox_ros_driver2::msg::SampleAssociation> association_messages;
  auto data_sub = node->create_subscription<sensor_msgs::msg::PointCloud2>(
      "livox/lidar", 10,
      [&](sensor_msgs::msg::PointCloud2::ConstSharedPtr message) {
        data_messages.push_back(*message);
      });
  auto association_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          "livox/lidar_association", 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr
                  message) {
            association_messages.push_back(*message);
          });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  using PointCloudPublisher = Publisher<sensor_msgs::msg::PointCloud2>;
  auto data_publisher = std::dynamic_pointer_cast<PointCloudPublisher>(
      LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(lddc, 0));
  ASSERT_TRUE(data_publisher);
  ASSERT_TRUE(association_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_publisher->get_subscription_count() > 0 &&
           association_publisher->get_subscription_count() > 0;
  }));

  sensor_msgs::msg::PointCloud2 cloud;
  cloud.header.frame_id = "lidar_frame";
  cloud.header.stamp.sec = 123;
  cloud.header.stamp.nanosec = 456;
  const auto association = MakeAssociation(kHandle, kSequence);
  LddcRosPublishTestAccess::PublishPointcloud2Data(lddc, 0, 0, cloud, kHandle, association);

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_messages.size() == 1 && association_messages.size() == 1;
  }));
  ExpectHeaderEqual(data_messages.front().header,
                    association_messages.front().header);
  ExpectAssociationFields(association_messages.front(), kHandle, kSequence);

  auto mismatched = association;
  mismatched.handle = kHandle + 1;
  LddcRosPublishTestAccess::PublishPointcloud2Data(lddc, 0, 0, cloud, kHandle, mismatched);
  auto admission_enabled = association;
  admission_enabled.sample_admission_allowed = true;
  LddcRosPublishTestAccess::PublishPointcloud2Data(lddc, 0, 0, cloud, kHandle, admission_enabled);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(data_messages.size(), 1u);
  EXPECT_EQ(association_messages.size(), 1u);
}

TEST_F(LddcRosPublishTest, CustomMsgPublishesPairAndRejectsInvalid) {
  constexpr uint32_t kHandle = 0x2345;
  constexpr uint64_t kSequence = 84;
  auto node = MakeNode("/assoc_custom");
  std::string frame_id = "base_link";
  Lddc lddc(kLivoxCustomMsg, 0, kSourceRawLidar, kOutputToRos, 10.0, frame_id);
  lddc.SetRosNode(node.get());

  std::vector<livox_ros_driver2::msg::CustomMsg> data_messages;
  std::vector<livox_ros_driver2::msg::SampleAssociation> association_messages;
  auto data_sub = node->create_subscription<livox_ros_driver2::msg::CustomMsg>(
      "livox/lidar", 10,
      [&](livox_ros_driver2::msg::CustomMsg::ConstSharedPtr message) {
        data_messages.push_back(*message);
      });
  auto association_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          "livox/lidar_association", 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr
                  message) {
            association_messages.push_back(*message);
          });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  using CustomPublisher = Publisher<CustomMsg>;
  auto data_publisher = std::dynamic_pointer_cast<CustomPublisher>(
      LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(lddc, 0));
  ASSERT_TRUE(data_publisher);
  ASSERT_TRUE(association_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_publisher->get_subscription_count() > 0 &&
           association_publisher->get_subscription_count() > 0;
  }));

  livox_ros_driver2::msg::CustomMsg cloud;
  cloud.header.frame_id = "custom_lidar_frame";
  cloud.header.stamp.sec = 321;
  cloud.header.stamp.nanosec = 654;
  const auto association = MakeAssociation(kHandle, kSequence);
  LddcRosPublishTestAccess::PublishCustomPointData(lddc, cloud, 0, kHandle, association);

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_messages.size() == 1 && association_messages.size() == 1;
  }));
  ExpectHeaderEqual(data_messages.front().header,
                    association_messages.front().header);
  ExpectAssociationFields(association_messages.front(), kHandle, kSequence);

  auto invalid = association;
  invalid.sample_admission_allowed = true;
  LddcRosPublishTestAccess::PublishCustomPointData(lddc, cloud, 0, kHandle, invalid);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(data_messages.size(), 1u);
  EXPECT_EQ(association_messages.size(), 1u);
}

TEST_F(LddcRosPublishTest, ImuQueuePreservesPairAndRejectsInvalid) {
  constexpr uint32_t kHandle = 0x3456;
  constexpr uint64_t kSequence = 126;
  auto node = MakeNode("/assoc_imu");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 0, kSourceRawLidar, kOutputToRos, 10.0, frame_id);
  lddc.SetRosNode(node.get());

  std::vector<sensor_msgs::msg::Imu> data_messages;
  std::vector<livox_ros_driver2::msg::SampleAssociation> association_messages;
  auto data_sub = node->create_subscription<sensor_msgs::msg::Imu>(
      "livox/imu", 10,
      [&](sensor_msgs::msg::Imu::ConstSharedPtr message) {
        data_messages.push_back(*message);
      });
  auto association_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          "livox/imu_association", 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr
                  message) {
            association_messages.push_back(*message);
          });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  using ImuPublisher = Publisher<ImuMsg>;
  auto data_publisher = std::dynamic_pointer_cast<ImuPublisher>(
      LddcRosPublishTestAccess::GetCurrentImuPublisher(lddc, 0));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(lddc, 0));
  ASSERT_TRUE(data_publisher);
  ASSERT_TRUE(association_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_publisher->get_subscription_count() > 0 &&
           association_publisher->get_subscription_count() > 0;
  }));

  LidarImuDataQueue queue;
  ImuData sample{};
  sample.lidar_type = kLivoxLidarType;
  sample.handle = kHandle;
  sample.time_stamp = 9876543210ULL;
  sample.gyro_x = 0.1f;
  sample.gyro_y = 0.2f;
  sample.gyro_z = 0.3f;
  sample.acc_x = 1.1f;
  sample.acc_y = 1.2f;
  sample.acc_z = 1.3f;
  sample.association = MakeAssociation(kHandle, kSequence);
  queue.Push(&sample);
  LddcRosPublishTestAccess::PublishImuData(lddc, queue, 0);

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return data_messages.size() == 1 && association_messages.size() == 1;
  }));
  ExpectHeaderEqual(data_messages.front().header,
                    association_messages.front().header);
  ExpectAssociationFields(association_messages.front(), kHandle, kSequence);

  sample.association.sample_admission_allowed = true;
  queue.Push(&sample);
  LddcRosPublishTestAccess::PublishImuData(lddc, queue, 0);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(data_messages.size(), 1u);
  EXPECT_EQ(association_messages.size(), 1u);
}

}  // namespace livox_ros
