//
// The MIT License (MIT)
//
// Copyright (c) 2022 Livox. All rights reserved.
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

#include <stdio.h>
#include <string.h>
#include <mutex>

#include "ldq.h"

namespace livox_ros {

/* for pointcloud queue process */
namespace {
bool CopyFrontLocked(LidarDataQueue *queue, StoragePacket *storage_packet) {
  if (!queue->storage_packet || queue->size == 0 || queue->rd_idx == queue->wr_idx) return false;
  const StoragePacket &source = queue->storage_packet[queue->rd_idx & queue->mask];
  storage_packet->lidar_type = source.lidar_type;
  storage_packet->handle = source.handle;
  storage_packet->base_time = source.base_time;
  storage_packet->points_num = source.points_num;
  storage_packet->points = source.points;
  return true;
}
}  // namespace

bool InitQueue(LidarDataQueue *queue, uint32_t queue_size) {
  if (!queue || queue_size == 0) return false;
  if (!IsPowerOf2(queue_size)) queue_size = RoundupPowerOf2(queue_size);
  if (queue_size == 0) return false;
  std::lock_guard<std::mutex> lock(queue->mutex);
  delete[] queue->storage_packet;
  queue->storage_packet = new StoragePacket[queue_size];
  queue->rd_idx = queue->wr_idx = 0;
  queue->size = queue_size;
  queue->mask = queue_size - 1;
  return queue->storage_packet != nullptr;
}
bool DeInitQueue(LidarDataQueue *queue) {
  if (!queue) return false;
  std::lock_guard<std::mutex> lock(queue->mutex);
  delete[] queue->storage_packet;
  queue->storage_packet = nullptr;
  queue->rd_idx = queue->wr_idx = queue->size = queue->mask = 0;
  return true;
}
void ResetQueue(LidarDataQueue *queue) {
  if (!queue) return;
  std::lock_guard<std::mutex> lock(queue->mutex);
  queue->rd_idx = queue->wr_idx = 0;
}
bool QueuePrePop(LidarDataQueue *queue, StoragePacket *out) {
  if (!queue || !out) return false;
  std::lock_guard<std::mutex> lock(queue->mutex);
  return CopyFrontLocked(queue, out);
}
void QueuePopUpdate(LidarDataQueue *queue) {
  if (!queue) return;
  std::lock_guard<std::mutex> lock(queue->mutex);
  if (queue->storage_packet && queue->rd_idx != queue->wr_idx) ++queue->rd_idx;
}
bool QueuePop(LidarDataQueue *queue, StoragePacket *out) {
  if (!queue || !out) return false;
  std::lock_guard<std::mutex> lock(queue->mutex);
  if (!CopyFrontLocked(queue, out)) return false;
  ++queue->rd_idx;
  return true;
}
uint32_t QueueUsedSize(LidarDataQueue *queue) {
  if (!queue) return 0;
  std::lock_guard<std::mutex> lock(queue->mutex);
  return queue->storage_packet ? queue->wr_idx - queue->rd_idx : 0;
}
uint32_t QueueUnusedSize(LidarDataQueue *queue) {
  if (!queue) return 0;
  std::lock_guard<std::mutex> lock(queue->mutex);
  if (!queue->storage_packet || queue->size == 0) return 0;
  const uint32_t used = queue->wr_idx - queue->rd_idx;
  return used >= queue->size ? 0 : queue->size - used;
}
bool QueueIsFull(LidarDataQueue *queue) {
  if (!queue) return true;
  std::lock_guard<std::mutex> lock(queue->mutex);
  return !queue->storage_packet || queue->size == 0 ||
         queue->wr_idx - queue->rd_idx >= queue->size;
}
bool QueueIsEmpty(LidarDataQueue *queue) {
  if (!queue) return true;
  std::lock_guard<std::mutex> lock(queue->mutex);
  return !queue->storage_packet || queue->rd_idx == queue->wr_idx;
}
uint32_t QueuePushAny(LidarDataQueue *queue, uint8_t *data, const uint64_t base_time) {
  if (!queue || !data) return 0;
  PointPacket *source = reinterpret_cast<PointPacket *>(data);
  if (source->points_num > kMaxPointPerEthPacket ||
      (source->points_num != 0 && source->points == nullptr)) return 0;
  std::lock_guard<std::mutex> lock(queue->mutex);
  if (!queue->storage_packet || queue->size == 0 ||
      queue->wr_idx - queue->rd_idx >= queue->size) return 0;
  StoragePacket &dest = queue->storage_packet[queue->wr_idx & queue->mask];
  dest.lidar_type = static_cast<LidarProtoType>(source->lidar_type);
  dest.handle = source->handle;
  dest.base_time = base_time;
  dest.points_num = source->points_num;
  dest.points.resize(source->points_num);
  if (source->points_num) {
    memcpy(dest.points.data(), source->points, sizeof(PointXyzlt) * source->points_num);
  }
  ++queue->wr_idx;
  return 1;
}

}  // namespace livox_ros
