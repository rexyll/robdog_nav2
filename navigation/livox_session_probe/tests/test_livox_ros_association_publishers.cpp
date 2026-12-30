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
#include <gtest/gtest.h>

#include <chrono>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/imu.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/header.hpp>

#include "../src/lddc.h"
#include "comm/comm.h"
#include "comm/lidar_imu_data_queue.h"
#include "robodog_livox_session/sample_association.hpp"

namespace livox_ros {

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
      LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0, kHandle));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(lddc, 0, kHandle));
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
      LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0, kHandle));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(lddc, 0, kHandle));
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
      LddcRosPublishTestAccess::GetCurrentImuPublisher(lddc, 0, kHandle));
  using AssociationPublisher = Publisher<SampleAssociationMsg>;
  auto association_publisher = std::dynamic_pointer_cast<AssociationPublisher>(
      LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(lddc, 0, kHandle));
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


TEST_F(LddcRosPublishTest, MultiTopicPublishersAreIsolatedPerDevice) {
  const uint32_t handle_a = IpStringToNum("192.168.10.11");
  const uint32_t handle_b = IpStringToNum("192.168.10.12");
  ASSERT_NE(handle_a, handle_b);

  auto node = MakeNode("/assoc_multi_topic");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 1, kSourceRawLidar, kOutputToRos, 10.0, frame_id);
  lddc.SetRosNode(node.get());

  const auto topic = [](const std::string& stream, uint32_t handle,
                        bool association) {
    std::string name = "livox/" + stream + "_" +
        ReplacePeriodByUnderline(IpNumToString(handle));
    if (association) {
      name += "_association";
    }
    return name;
  };

  std::vector<sensor_msgs::msg::PointCloud2> lidar_a_messages;
  std::vector<sensor_msgs::msg::PointCloud2> lidar_b_messages;
  std::vector<livox_ros_driver2::msg::SampleAssociation> lidar_a_associations;
  std::vector<livox_ros_driver2::msg::SampleAssociation> lidar_b_associations;
  std::vector<sensor_msgs::msg::Imu> imu_a_messages;
  std::vector<sensor_msgs::msg::Imu> imu_b_messages;
  std::vector<livox_ros_driver2::msg::SampleAssociation> imu_a_associations;
  std::vector<livox_ros_driver2::msg::SampleAssociation> imu_b_associations;

  auto lidar_a_sub = node->create_subscription<sensor_msgs::msg::PointCloud2>(
      topic("lidar", handle_a, false), 10,
      [&](sensor_msgs::msg::PointCloud2::ConstSharedPtr message) {
        lidar_a_messages.push_back(*message);
      });
  auto lidar_b_sub = node->create_subscription<sensor_msgs::msg::PointCloud2>(
      topic("lidar", handle_b, false), 10,
      [&](sensor_msgs::msg::PointCloud2::ConstSharedPtr message) {
        lidar_b_messages.push_back(*message);
      });
  auto lidar_a_assoc_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          topic("lidar", handle_a, true), 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr message) {
            lidar_a_associations.push_back(*message);
          });
  auto lidar_b_assoc_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          topic("lidar", handle_b, true), 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr message) {
            lidar_b_associations.push_back(*message);
          });
  auto imu_a_sub = node->create_subscription<sensor_msgs::msg::Imu>(
      topic("imu", handle_a, false), 10,
      [&](sensor_msgs::msg::Imu::ConstSharedPtr message) {
        imu_a_messages.push_back(*message);
      });
  auto imu_b_sub = node->create_subscription<sensor_msgs::msg::Imu>(
      topic("imu", handle_b, false), 10,
      [&](sensor_msgs::msg::Imu::ConstSharedPtr message) {
        imu_b_messages.push_back(*message);
      });
  auto imu_a_assoc_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          topic("imu", handle_a, true), 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr message) {
            imu_a_associations.push_back(*message);
          });
  auto imu_b_assoc_sub =
      node->create_subscription<livox_ros_driver2::msg::SampleAssociation>(
          topic("imu", handle_b, true), 10,
          [&](livox_ros_driver2::msg::SampleAssociation::ConstSharedPtr message) {
            imu_b_associations.push_back(*message);
          });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);

  using PointCloudPublisher = Publisher<sensor_msgs::msg::PointCloud2>;
  using ImuPublisher = Publisher<sensor_msgs::msg::Imu>;
  using AssociationPublisher =
      Publisher<livox_ros_driver2::msg::SampleAssociation>;
  auto lidar_a_pub =
      std::dynamic_pointer_cast<PointCloudPublisher>(
          LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0, handle_a));
  auto lidar_b_pub =
      std::dynamic_pointer_cast<PointCloudPublisher>(
          LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 1, handle_b));
  auto lidar_a_assoc_pub =
      std::dynamic_pointer_cast<AssociationPublisher>(
          LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(
              lddc, 0, handle_a));
  auto lidar_b_assoc_pub =
      std::dynamic_pointer_cast<AssociationPublisher>(
          LddcRosPublishTestAccess::GetCurrentLidarAssociationPublisher(
              lddc, 1, handle_b));
  auto imu_a_pub = std::dynamic_pointer_cast<ImuPublisher>(
      LddcRosPublishTestAccess::GetCurrentImuPublisher(lddc, 0, handle_a));
  auto imu_b_pub = std::dynamic_pointer_cast<ImuPublisher>(
      LddcRosPublishTestAccess::GetCurrentImuPublisher(lddc, 1, handle_b));
  auto imu_a_assoc_pub =
      std::dynamic_pointer_cast<AssociationPublisher>(
          LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(
              lddc, 0, handle_a));
  auto imu_b_assoc_pub =
      std::dynamic_pointer_cast<AssociationPublisher>(
          LddcRosPublishTestAccess::GetCurrentImuAssociationPublisher(
              lddc, 1, handle_b));

  ASSERT_TRUE(lidar_a_pub);
  ASSERT_TRUE(lidar_b_pub);
  ASSERT_TRUE(lidar_a_assoc_pub);
  ASSERT_TRUE(lidar_b_assoc_pub);
  ASSERT_TRUE(imu_a_pub);
  ASSERT_TRUE(imu_b_pub);
  ASSERT_TRUE(imu_a_assoc_pub);
  ASSERT_TRUE(imu_b_assoc_pub);

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return lidar_a_pub->get_subscription_count() > 0 &&
           lidar_b_pub->get_subscription_count() > 0 &&
           lidar_a_assoc_pub->get_subscription_count() > 0 &&
           lidar_b_assoc_pub->get_subscription_count() > 0 &&
           imu_a_pub->get_subscription_count() > 0 &&
           imu_b_pub->get_subscription_count() > 0 &&
           imu_a_assoc_pub->get_subscription_count() > 0 &&
           imu_b_assoc_pub->get_subscription_count() > 0;
  }));

  sensor_msgs::msg::PointCloud2 cloud_a;
  cloud_a.header.frame_id = "lidar_a_frame";
  cloud_a.header.stamp.sec = 111;
  cloud_a.header.stamp.nanosec = 222;
  sensor_msgs::msg::PointCloud2 cloud_b;
  cloud_b.header.frame_id = "lidar_b_frame";
  cloud_b.header.stamp.sec = 333;
  cloud_b.header.stamp.nanosec = 444;

  const auto association_a = MakeAssociation(handle_a, 1001);
  const auto association_b = MakeAssociation(handle_b, 2002);
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 0, cloud_a, handle_a, association_a);
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 1, 0, cloud_b, handle_b, association_b);

  LidarImuDataQueue imu_queue_a;
  LidarImuDataQueue imu_queue_b;
  ImuData imu_sample_a{};
  imu_sample_a.lidar_type = kLivoxLidarType;
  imu_sample_a.handle = handle_a;
  imu_sample_a.time_stamp = 1234567890ULL;
  imu_sample_a.gyro_x = 0.1f;
  imu_sample_a.acc_x = 1.1f;
  imu_sample_a.association = MakeAssociation(handle_a, 1002);
  ImuData imu_sample_b{};
  imu_sample_b.lidar_type = kLivoxLidarType;
  imu_sample_b.handle = handle_b;
  imu_sample_b.time_stamp = 2234567890ULL;
  imu_sample_b.gyro_x = 0.2f;
  imu_sample_b.acc_x = 2.1f;
  imu_sample_b.association = MakeAssociation(handle_b, 2003);
  imu_queue_a.Push(&imu_sample_a);
  imu_queue_b.Push(&imu_sample_b);
  LddcRosPublishTestAccess::PublishImuData(lddc, imu_queue_a, 0);
  LddcRosPublishTestAccess::PublishImuData(lddc, imu_queue_b, 1);

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return lidar_a_messages.size() == 1 && lidar_b_messages.size() == 1 &&
           lidar_a_associations.size() == 1 &&
           lidar_b_associations.size() == 1 &&
           imu_a_messages.size() == 1 && imu_b_messages.size() == 1 &&
           imu_a_associations.size() == 1 && imu_b_associations.size() == 1;
  }));

  EXPECT_EQ(lidar_a_messages.size(), 1u);
  EXPECT_EQ(lidar_b_messages.size(), 1u);
  EXPECT_EQ(lidar_a_associations.size(), 1u);
  EXPECT_EQ(lidar_b_associations.size(), 1u);
  EXPECT_EQ(imu_a_messages.size(), 1u);
  EXPECT_EQ(imu_b_messages.size(), 1u);
  EXPECT_EQ(imu_a_associations.size(), 1u);
  EXPECT_EQ(imu_b_associations.size(), 1u);

  ExpectHeaderEqual(lidar_a_messages.front().header,
                    lidar_a_associations.front().header);
  ExpectHeaderEqual(lidar_b_messages.front().header,
                    lidar_b_associations.front().header);
  ExpectHeaderEqual(imu_a_messages.front().header,
                    imu_a_associations.front().header);
  ExpectHeaderEqual(imu_b_messages.front().header,
                    imu_b_associations.front().header);
  ExpectAssociationFields(lidar_a_associations.front(), handle_a, 1001);
  ExpectAssociationFields(lidar_b_associations.front(), handle_b, 2002);
  ExpectAssociationFields(imu_a_associations.front(), handle_a, 1002);
  ExpectAssociationFields(imu_b_associations.front(), handle_b, 2003);
}

}  // namespace livox_ros
