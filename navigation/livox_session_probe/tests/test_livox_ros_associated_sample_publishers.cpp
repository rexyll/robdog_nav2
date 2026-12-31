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

namespace livox_ros {

class AssociatedSamplePublisherTest : public ::testing::Test {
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

  static std::shared_ptr<rclcpp::Node> MakeNode(const std::string& ns) {
    rclcpp::NodeOptions options;
    options.arguments({"--ros-args", "-r", "__ns:=" + ns});
    return std::make_shared<rclcpp::Node>("associated_sample_test", options);
  }

  template <typename Predicate>
  static bool SpinUntil(rclcpp::executors::SingleThreadedExecutor& executor,
                        Predicate predicate) {
    const auto deadline =
        std::chrono::steady_clock::now() + std::chrono::seconds(3);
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
    association.metadata_request_generation = 23;
    association.ingress_sequence = sequence;
    association.metadata_state =
        robodog_livox_session::MetadataState::QueryPending;
    association.serial_number = "SYNTHETIC-ASSOCIATED-SAMPLE";
    association.powerup_count = 31;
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

  static void ExpectAssociation(
      const livox_ros_driver2::msg::SampleAssociation& association,
      uint32_t handle, uint64_t sequence) {
    EXPECT_EQ(association.handle, handle);
    EXPECT_EQ(association.metadata_request_generation, 23u);
    EXPECT_EQ(association.ingress_sequence, sequence);
    EXPECT_EQ(
        association.metadata_state,
        livox_ros_driver2::msg::SampleAssociation::METADATA_QUERY_PENDING);
    EXPECT_EQ(association.serial_number, "SYNTHETIC-ASSOCIATED-SAMPLE");
    EXPECT_EQ(association.powerup_count, 31u);
    EXPECT_EQ(association.time_sync_type, 2u);
    EXPECT_FALSE(association.metadata_validated);
    EXPECT_FALSE(association.sample_admission_allowed);
  }
};

TEST_F(AssociatedSamplePublisherTest, PointCloud2WrapperIsOneSampleAndFailsClosed) {
  constexpr uint32_t kHandle = 0x10203040;
  constexpr uint64_t kSequence = 701;
  auto node = MakeNode("/associated_pointcloud2_test");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 0, kSourceRawLidar, kOutputToRos, 10.0,
            frame_id);
  lddc.SetRosNode(node.get());

  std::vector<AssociatedPointCloud2Msg> received;
  auto subscription =
      node->create_subscription<AssociatedPointCloud2Msg>(
          "livox/associated_pointcloud2", 10,
          [&](AssociatedPointCloud2Msg::ConstSharedPtr message) {
            received.push_back(*message);
          });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  auto wrapper_publisher =
      std::dynamic_pointer_cast<Publisher<AssociatedPointCloud2Msg>>(
          LddcRosPublishTestAccess::GetCurrentAssociatedPointCloud2Publisher(
              lddc, kHandle));
  auto legacy_publisher =
      std::dynamic_pointer_cast<Publisher<sensor_msgs::msg::PointCloud2>>(
          LddcRosPublishTestAccess::GetCurrentPublisher(lddc, 0, kHandle));
  ASSERT_TRUE(wrapper_publisher);
  ASSERT_TRUE(legacy_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return wrapper_publisher->get_subscription_count() > 0;
  }));

  sensor_msgs::msg::PointCloud2 cloud;
  cloud.header.frame_id = "mid360_lidar";
  cloud.header.stamp.sec = 171;
  cloud.header.stamp.nanosec = 987654321;
  cloud.height = 1;
  cloud.width = 2;
  cloud.point_step = 16;
  cloud.row_step = 32;
  cloud.data = {1, 2, 3, 4, 5, 6};

  const auto association = MakeAssociation(kHandle, kSequence);
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 171987654321ULL, cloud, kHandle, association);
  ASSERT_TRUE(SpinUntil(executor, [&]() { return received.size() == 1; }));

  const auto& wrapper = received.front();
  ExpectHeaderEqual(wrapper.data.header, cloud.header);
  ExpectHeaderEqual(wrapper.association.header, wrapper.data.header);
  ExpectAssociation(wrapper.association, kHandle, kSequence);
  EXPECT_EQ(wrapper.data.height, cloud.height);
  EXPECT_EQ(wrapper.data.width, cloud.width);
  EXPECT_EQ(wrapper.data.point_step, cloud.point_step);
  EXPECT_EQ(wrapper.data.row_step, cloud.row_step);
  EXPECT_EQ(wrapper.data.data, cloud.data);

  auto invalid = association;
  invalid.sample_admission_allowed = true;
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 171987654321ULL, cloud, kHandle, invalid);
  invalid = association;
  invalid.ingress_sequence = 0;
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 171987654321ULL, cloud, kHandle, invalid);
  invalid = association;
  invalid.handle = kHandle + 1;
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 171987654321ULL, cloud, kHandle, invalid);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(received.size(), 1u);
}

TEST_F(AssociatedSamplePublisherTest, CustomMsgWrapperPreservesOriginalPayload) {
  constexpr uint32_t kHandle = 0x22334455;
  constexpr uint64_t kSequence = 802;
  auto node = MakeNode("/associated_custom_test");
  std::string frame_id = "base_link";
  Lddc lddc(kLivoxCustomMsg, 0, kSourceRawLidar, kOutputToRos, 10.0,
            frame_id);
  lddc.SetRosNode(node.get());

  std::vector<AssociatedCustomMsg> received;
  auto subscription = node->create_subscription<AssociatedCustomMsg>(
      "livox/associated_custom", 10,
      [&](AssociatedCustomMsg::ConstSharedPtr message) {
        received.push_back(*message);
      });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  auto wrapper_publisher =
      std::dynamic_pointer_cast<Publisher<AssociatedCustomMsg>>(
          LddcRosPublishTestAccess::GetCurrentAssociatedCustomPublisher(
              lddc, kHandle));
  ASSERT_TRUE(wrapper_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return wrapper_publisher->get_subscription_count() > 0;
  }));

  CustomMsg cloud;
  cloud.header.frame_id = "mid360_custom";
  cloud.header.stamp.sec = 222;
  cloud.header.stamp.nanosec = 333;
  cloud.timebase = 222000000333ULL;
  cloud.point_num = 2;
  cloud.lidar_id = 7;
  CustomPoint first;
  first.x = 1.25f;
  first.y = -2.5f;
  first.z = 3.75f;
  first.reflectivity = 88;
  first.tag = 9;
  first.line = 2;
  first.offset_time = 1234;
  cloud.points.push_back(first);

  const auto association = MakeAssociation(kHandle, kSequence);
  LddcRosPublishTestAccess::PublishCustomPointData(
      lddc, cloud, 0, kHandle, association);
  ASSERT_TRUE(SpinUntil(executor, [&]() { return received.size() == 1; }));

  const auto& wrapper = received.front();
  ExpectHeaderEqual(wrapper.data.header, cloud.header);
  ExpectHeaderEqual(wrapper.association.header, wrapper.data.header);
  ExpectAssociation(wrapper.association, kHandle, kSequence);
  EXPECT_EQ(wrapper.data.timebase, cloud.timebase);
  EXPECT_EQ(wrapper.data.point_num, cloud.point_num);
  EXPECT_EQ(wrapper.data.lidar_id, cloud.lidar_id);
  ASSERT_EQ(wrapper.data.points.size(), cloud.points.size());
  EXPECT_FLOAT_EQ(wrapper.data.points.front().x, first.x);
  EXPECT_FLOAT_EQ(wrapper.data.points.front().y, first.y);
  EXPECT_FLOAT_EQ(wrapper.data.points.front().z, first.z);
  EXPECT_EQ(wrapper.data.points.front().offset_time, first.offset_time);

  auto invalid = association;
  invalid.sample_admission_allowed = true;
  LddcRosPublishTestAccess::PublishCustomPointData(
      lddc, cloud, 0, kHandle, invalid);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(received.size(), 1u);
}

TEST_F(AssociatedSamplePublisherTest, ImuWrapperPreservesQueuedAssociation) {
  constexpr uint32_t kHandle = 0x33445566;
  constexpr uint64_t kSequence = 903;
  auto node = MakeNode("/associated_imu_test");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 0, kSourceRawLidar, kOutputToRos, 10.0,
            frame_id);
  lddc.SetRosNode(node.get());

  std::vector<AssociatedImuMsg> received;
  auto subscription = node->create_subscription<AssociatedImuMsg>(
      "livox/associated_imu", 10,
      [&](AssociatedImuMsg::ConstSharedPtr message) {
        received.push_back(*message);
      });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  auto wrapper_publisher =
      std::dynamic_pointer_cast<Publisher<AssociatedImuMsg>>(
          LddcRosPublishTestAccess::GetCurrentAssociatedImuPublisher(
              lddc, kHandle));
  ASSERT_TRUE(wrapper_publisher);
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return wrapper_publisher->get_subscription_count() > 0;
  }));

  LidarImuDataQueue queue;
  ImuData sample{};
  sample.lidar_type = kLivoxLidarType;
  sample.handle = kHandle;
  sample.time_stamp = 333444555666ULL;
  sample.gyro_x = 0.11f;
  sample.gyro_y = 0.22f;
  sample.gyro_z = 0.33f;
  sample.acc_x = 1.11f;
  sample.acc_y = 1.22f;
  sample.acc_z = 1.33f;
  sample.association = MakeAssociation(kHandle, kSequence);
  queue.Push(&sample);
  LddcRosPublishTestAccess::PublishImuData(lddc, queue, 0);
  ASSERT_TRUE(SpinUntil(executor, [&]() { return received.size() == 1; }));

  const auto& wrapper = received.front();
  ExpectHeaderEqual(wrapper.data.header, wrapper.association.header);
  ExpectAssociation(wrapper.association, kHandle, kSequence);
  EXPECT_EQ(wrapper.data.header.stamp.sec, 333);
  EXPECT_EQ(wrapper.data.header.stamp.nanosec, 444555666u);
  EXPECT_FLOAT_EQ(wrapper.data.angular_velocity.x, sample.gyro_x);
  EXPECT_FLOAT_EQ(wrapper.data.angular_velocity.y, sample.gyro_y);
  EXPECT_FLOAT_EQ(wrapper.data.angular_velocity.z, sample.gyro_z);
  EXPECT_FLOAT_EQ(wrapper.data.linear_acceleration.x, sample.acc_x);
  EXPECT_FLOAT_EQ(wrapper.data.linear_acceleration.y, sample.acc_y);
  EXPECT_FLOAT_EQ(wrapper.data.linear_acceleration.z, sample.acc_z);

  sample.association.sample_admission_allowed = true;
  queue.Push(&sample);
  LddcRosPublishTestAccess::PublishImuData(lddc, queue, 0);
  SpinFor(executor, std::chrono::milliseconds(150));
  EXPECT_EQ(received.size(), 1u);
}

TEST_F(AssociatedSamplePublisherTest, MultiTopicWrapperRoutingUsesSampleHandle) {
  const uint32_t handle_a = IpStringToNum("192.168.10.21");
  const uint32_t handle_b = IpStringToNum("192.168.10.22");
  ASSERT_NE(handle_a, handle_b);

  auto node = MakeNode("/associated_multi_topic_test");
  std::string frame_id = "base_link";
  Lddc lddc(kPointCloud2Msg, 1, kSourceRawLidar, kOutputToRos, 10.0,
            frame_id);
  lddc.SetRosNode(node.get());

  const auto topic = [](uint32_t handle) {
    return "livox/associated_pointcloud2_" +
           ReplacePeriodByUnderline(IpNumToString(handle));
  };
  std::vector<AssociatedPointCloud2Msg> received_a;
  std::vector<AssociatedPointCloud2Msg> received_b;
  auto sub_a = node->create_subscription<AssociatedPointCloud2Msg>(
      topic(handle_a), 10,
      [&](AssociatedPointCloud2Msg::ConstSharedPtr message) {
        received_a.push_back(*message);
      });
  auto sub_b = node->create_subscription<AssociatedPointCloud2Msg>(
      topic(handle_b), 10,
      [&](AssociatedPointCloud2Msg::ConstSharedPtr message) {
        received_b.push_back(*message);
      });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  auto pub_a =
      std::dynamic_pointer_cast<Publisher<AssociatedPointCloud2Msg>>(
          LddcRosPublishTestAccess::GetCurrentAssociatedPointCloud2Publisher(
              lddc, handle_a));
  auto pub_b =
      std::dynamic_pointer_cast<Publisher<AssociatedPointCloud2Msg>>(
          LddcRosPublishTestAccess::GetCurrentAssociatedPointCloud2Publisher(
              lddc, handle_b));
  ASSERT_TRUE(pub_a);
  ASSERT_TRUE(pub_b);
  ASSERT_NE(pub_a.get(), pub_b.get());
  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return pub_a->get_subscription_count() > 0 &&
           pub_b->get_subscription_count() > 0;
  }));

  sensor_msgs::msg::PointCloud2 cloud_a;
  cloud_a.header.frame_id = "device_a";
  cloud_a.header.stamp.sec = 44;
  sensor_msgs::msg::PointCloud2 cloud_b;
  cloud_b.header.frame_id = "device_b";
  cloud_b.header.stamp.sec = 55;

  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 0, 44000000000ULL, cloud_a, handle_a,
      MakeAssociation(handle_a, 4401));
  LddcRosPublishTestAccess::PublishPointcloud2Data(
      lddc, 1, 55000000000ULL, cloud_b, handle_b,
      MakeAssociation(handle_b, 5501));

  ASSERT_TRUE(SpinUntil(executor, [&]() {
    return received_a.size() == 1 && received_b.size() == 1;
  }));
  ExpectHeaderEqual(received_a.front().data.header,
                    received_a.front().association.header);
  ExpectHeaderEqual(received_b.front().data.header,
                    received_b.front().association.header);
  ExpectAssociation(received_a.front().association, handle_a, 4401);
  ExpectAssociation(received_b.front().association, handle_b, 5501);
  EXPECT_EQ(received_a.front().data.header.frame_id, "device_a");
  EXPECT_EQ(received_b.front().data.header.frame_id, "device_b");
}

}  // namespace livox_ros
