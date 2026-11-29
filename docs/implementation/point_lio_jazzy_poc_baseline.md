# Point-LIO ROS 2 Jazzy POC 来源、补丁与验收基线

- 日期：2026-11-24
- 状态：Point-LIO 固定来源/P0、ROS 2 Jazzy x86_64 P1 构建已通过；用户提供的 standalone HK-Data20190117_0.db3 已通过存储文件/话题/INSPVAX CDR 诊断，但它不是 Intel 说明要求的原始 ROS 1 HK-Data20190117.bag，来源/转换链未证实，故 UrbanLoco P2 数据获取 Gate 仍阻塞；正式回放/evo APE-RPE、Orin 与 MID-360/Lite3 测试未完成
- 唯一进度台账：[TaskPlan.md](../../TaskPlan.md)
- 相关基线：[MID-360 Livox driver](livox_mid360_driver_baseline.md)、[odometry fallback strategy](odometry_fallback_strategy.md)

## 1. 固定来源（不得跟随浮动分支）

| 组件 | 精确来源 | 作用 | 状态 |
|---|---|---|---|
| Point-LIO upstream | https://github.com/hku-mars/Point-LIO.git，commit \`97b0042e397ec71c327966abebff9b4b7e2c154a\` | Intel Robotics AI Suite 当前 Point-LIO 子模块 gitlink 所指向的干净上游基线 | 固定 |
| Intel reference repo | \`open-edge-platform/edge-ai-suites\` commit \`decbb06fc1b746b229957b66b92ab972e1f05609\` | 保存 Point-LIO 的 ROS 2 Jazzy 参考移植及补丁 | 固定 |
| Patch 0001 | blob \`1adc74543fd2194997fd1971178055cd64aa7636\`；format-patch commit \`8bc6098ebf007aaf04c9a4c552916694d0bd34cd\` | ROS1/catkin → ROS2/ament_cmake；Livox ROS Driver2；MID-360 配置；profiling | 固定 |
| Patch 0002 | blob \`0f308178c88f10909e71be77fb91d24f8ec00207\`；format-patch commit \`c018b76643f94a52eeffde53946d5bf41f33d6cd\` | clang-format 格式化，无算法逻辑变化 | 固定 |
| Patch 0003 | blob \`c2881ad1d715bd8a6907a141c5ef210a2599be66\`；format-patch commit \`86c04405f88ef2f892142d1c12c2e97939bc92cc\` | 修复 IMU 初始化提前退出、距离阈值拼写和若干边界/异常处理 | 固定 |
| Livox ROS Driver2 | tag \`1.2.6\`，commit \`13eb05e4e6dd7a765b934d0c5fd6236676a57b49\` | ROS 2 Jazzy 驱动 | 固定 |
| Livox SDK2 | tag \`v1.3.1\`，commit \`f5d9375f84efe2b15bc0a052d3e18482ed13adf4\` | Driver2 依赖；GCC 13 下按 Intel 参考加 \`-include cstdint\` | 固定 |

**为什么使用 gitlink 的 97b... 而不是 Point-LIO 分支当前 HEAD：** Intel 的补丁是针对其 reference repo 的子模块精确 commit 制作的。直接把较新的分支 HEAD 当基线可能导致补丁上下文偏移或重复包含上游修改。项目先复现 Intel 锁定的基线，后续升级上游时另行做补丁迁移和回归。

固定来源：
- [Intel Point-LIO reference README at fixed repo commit](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/README.md)
- [Intel fixed .gitmodules](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/.gitmodules)
- [Point-LIO exact upstream base](https://github.com/hku-mars/Point-LIO/tree/97b0042e397ec71c327966abebff9b4b7e2c154a)
- [Patch 0001](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches/0001-Port-Point-LIO-to-ROS2-and-add-benchmarking-instrume.patch)
- [Patch 0002](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches/0002-Reformat-sources-to-match-the-project-s-real-clang-f.patch)
- [Patch 0003](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches/0003-Fix-early-loop-exit-and-a-distance-threshold-typo.patch)

## 2. 来源与许可证边界

- HKU-MARS Point-LIO 上游在该固定 commit 的 LICENSE 为 BSD-3-Clause；其 ROS 2 移植后的 package.xml 也声明 BSD-3-Clause。
- Intel reference repo 根 LICENSE 为 Apache-2.0；三份补丁由该仓库按固定 commit 发布。
- Livox Driver2 声明 MIT；Livox SDK2、PCL、Eigen、ROS 2 及其传递依赖仍需纳入完整 SBOM/notice 复核。
- 仅通过公开构建不等于项目已经完成商用分发合规。产品交付前，第三方清单应分别列出上游源码、补丁来源、SDK/驱动、模型/数据集（如使用）、构建二进制和修改文件；保留所有适用 copyright/license/NOTICE，并由项目法务/合规流程复核再分发方式。

## 3. 受控准备脚本

项目脚本：[scripts/prepare_point_lio_intel_ros2.sh](../../scripts/prepare_point_lio_intel_ros2.sh)

脚本行为：
1. 在指定 workspace 的 \`src/point_lio\` clone Point-LIO；
2. checkout 并验证精确 upstream base commit \`97b0042...\`；
3. 从 Intel fixed repo commit \`decbb06...\` 下载 3 个固定补丁；
4. 按 0001 → 0002 → 0003 顺序运行 \`git am --keep-cr\`；
5. 将固定来源标记写入 Point-LIO 仓库本地 \`.git/robodog-intel-patches.lock\`；
6. 已有补丁锁标记且匹配时幂等退出；基线不符、工作区 dirty 或 lock 不符时拒绝继续，避免覆盖用户修改。

执行例：
\`\`\`bash
bash scripts/prepare_point_lio_intel_ros2.sh ~/workspace/robodog_nav2_ws
\`\`\`

脚本只准备固定源码，不安装系统依赖、不 build、不下载数据集，也不启动机器人或发送运动命令。

## 4. MID-360 专用参数：禁止照抄参考外参

Intel patch 添加 \`config/mid360_ros2.yaml\`，参考参数使用：
- \`/livox/lidar\`、\`/livox/imu\`；
- Livox custom point type 输入；
- \`lidar_type: 1\`、\`scan_rate: 10\`、\`timestamp_unit: 2\`；
- sample \`extrinsic_T: [-0.011, -0.02329, 0.04412]\` 及 identity rotation。

这些值只是该参考配置，不是本项目机器狗安装值。特别是 sample LiDAR-IMU 平移外参不得直接复制。必须通过 MID-360 安装测量/标定确定：
- \`lidar_link ↔ imu_link\` 平移和旋转；
- timestamp_unit/timebase/offset_time 的实际单位；
- LiDAR/IMU 时间 offset、PTP 状态和 drift；
- IMU 输出率、量程、轴向、饱和阈值、噪声参数；
- 每点时间有效率与点云去畸变结果。

在上述项目验收前，不能将参考 YAML 作为本项目生产参数，也不能将 Point-LIO 输出接入 Nav2 实机运动链。

### 4.1 Livox CustomMsg 逐点时间语义核验

固定版本 Livox ROS Driver2 1.2.6 的 `src/lddc.cpp`：
- `pkg.base_time` 被写入 `CustomMsg.timebase`；
- 同一值被写入 ROS 2 `header.stamp`，使用 `rclcpp::Time(timestamp)`；
- 每个 `CustomPoint.offset_time` 由 SDK 点时间减去 `pkg.base_time` 得出。

`CustomMsg.msg` 将 `offset_time` 定义为相对 base time 的时间偏移；Driver2 的 ROS 2 header stamp 和 base time 使用纳秒时钟域。Point-LIO 固定 upstream 的 Livox CustomMsg 处理函数将 `offset_time / 1,000,000` 转换为内部毫秒（Point-LIO point curvature），用于逐点时间排序/去畸变。因此当前源码链条所需语义为：
- `timebase/header.stamp`：基准采样时间，ns；
- `offset_time`：逐点相对偏移，ns；
- Point-LIO 内部 per-point time：`offset_time_ns / 1e6`，ms。

**重要：** Intel `mid360_ros2.yaml` 中的 `preprocess.timestamp_unit: 2` 不是 Livox CustomMsg 的 offset_time 换算开关。固定 Point-LIO 源码只在标准 PointCloud2 preprocess 分支按 `timestamp_unit` 设置 `time_unit_scale`；Livox CustomMsg 分支使用独立的 `offset_time / 1e6` 硬编码换算。项目不能依靠改变该参数来修正 CustomMsg 时间单位。

源码定位：
- [Livox Driver2 v1.2.6 CustomMsg.msg](https://github.com/Livox-SDK/livox_ros_driver2/blob/13eb05e4e6dd7a765b934d0c5fd6236676a57b49/msg/CustomMsg.msg)
- [Livox Driver2 v1.2.6 CustomPoint.msg](https://github.com/Livox-SDK/livox_ros_driver2/blob/13eb05e4e6dd7a765b934d0c5fd6236676a57b49/msg/CustomPoint.msg)
- [Livox Driver2 v1.2.6 lddc.cpp (CustomMsg and ImuData timestamps)](https://github.com/Livox-SDK/livox_ros_driver2/blob/13eb05e4e6dd7a765b934d0c5fd6236676a57b49/src/lddc.cpp)
- [Point-LIO upstream preprocess.cpp pinned base](https://github.com/hku-mars/Point-LIO/blob/97b0042e397ec71c327966abebff9b4b7e2c154a/src/preprocess.cpp)
- [Intel Point-LIO ROS2 port patch](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/patches/0001-Port-Point-LIO-to-ROS2-and-add-benchmarking-instrume.patch)

Livox Driver2 v1.2.6 的 `InitImuMsg()` 同样将 `ImuData.time_stamp` 写入 IMU `header.stamp`，ROS 2 分支也用 `rclcpp::Time(timestamp)`。因此 driver source 中 LiDAR CustomMsg 的 `timebase/header.stamp` 与 IMU header 都以 ns 作为 ROS 时间输入单位；这提供了两路时间字段的可比较基础，但**不证明** MID-360 当前 PTP 模式已启用、设备时钟已对齐到主机、或实机 LiDAR/IMU offset 为零。

该源码核验不替代设备/主机时钟同步测试。实际 PTP offset/drift、LiDAR IMU 同时钟性、CustomMsg header stamp 单调性、offset_time 范围和丢点率仍须在真实 MID-360 bag 上测量。

## 5. 分层验收，避免把 Intel benchmark 误作实机证明

| 层级 | 测试 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| P0 | 检查上游 base SHA、patch source commit、patch 顺序、dirty-tree 拒绝和脚本幂等 | 源码准备可复现 | 编译成功或算法正确 |
| P1 | Ubuntu 24.04 / ROS 2 Jazzy x86_64 build | ROS2 移植与依赖在 x86_64 可编译 | ARM64 / Orin 可编译 |
| P2 | UrbanLoco \`ulhk_4\` bag replay + 独立 GT + evo APE/RPE | 在该历史 Velodyne 数据集上作算法回归 | MID-360 per-point time、四足振动、Jetson 性能 |
| P3 | Jetson AGX Orin aarch64 build + 资源测量 | Orin 工具链和依赖可用、CPU/RAM/热约束初步合格 | 实时 MID-360 时间同步和轨迹精度 |
| P4 | 真实 MID-360 静止/手持/装机受控采集、PTP/timebase/offset_time 检查 | 实际传感器时间链、消息与外参可审计 | 四足走动中连续定位可靠 |
| P5 | Lite3 抬起/静止/受控低速步态，独立真值对比 | 真实四足运动条件下的 APE/RPE、延迟、资源和失败行为 | 未覆盖地面/速度/载荷条件的普遍保证 |

Intel 公共 UrbanLoco 示例使用 2019 Velodyne 记录，该数据缺少每点 time 字段，Intel patch 有按扫描几何估算点时间的 fallback。此 fallback 仅用于兼容旧数据集，不允许作为实时 MID-360 数据输入的常规策略。实时 MID-360 POC 必须保留真实每点时间字段。

Intel README 所述 UrbanLoco \`ulhk_4\` 论文基线 RMSE 2.17m 和 20% 回归容差只用于该公开数据集回归，不能转为本项目机器狗导航准入门槛。Intel 参考性能平台为 Intel 平台，而不是 Jetson AGX Orin。

## 6. P1 构建脚本与工作流

项目已新增：
- [scripts/build_point_lio_jazzy.sh](../../scripts/build_point_lio_jazzy.sh)：校验 Point-LIO 锁定的 upstream/Intel patch series；固定 Livox Driver2 v1.2.6 和 SDK2 v1.3.1；SDK2 用 GCC 13 -include cstdint 参数构建安装；调用官方 Driver2 ./build.sh jazzy，在同一 workspace 中构建 Driver2 与 Point-LIO；最后核对两个 ROS package prefix 和 Point-LIO executable。
- [Point-LIO ROS 2 Jazzy Build](../../.github/workflows/point-lio-jazzy-build.yml)：使用官方预装镜像 `ros:jazzy-ros-base-noble`（Ubuntu 24.04），显式安装 native PCL/Eigen、colcon、rosdep、ament 依赖，先准备固定源码，再运行上述构建脚本；不再每次从裸 Noble 镜像安装整个 ROS distro。

### 6.1 P1 编译根因与修复

Point-LIO P1 run [45335424924](https://github.com/rexyll/robdog_nav2/actions/runs/45335424924) 已成功完成 ROS Jazzy 安装、原生 PCL/Eigen 依赖安装和固定源码/补丁准备；失败发生在 build step 的 Livox SDK2 编译。

日志显示同一个 P1 script 先从 workspace/src/Livox-SDK2 独立构建并安装 SDK2，使用 -include cstdint 成功；随后执行 Driver2 官方 ./build.sh jazzy，该脚本在整个 src/ workspace 中运行 colcon。Colcon 又将 src/Livox-SDK2 自动识别为 livox_sdk2 CMake package 并二次编译，但这次未继承 GCC 13 的 -include cstdint，因此在 SDK2 define.h 对 std::uint8_t/std::uint16_t 的使用处报错，Driver2 随后被 abort。

**修复：**
- 最终将 SDK2 源码 clone 到 `${WORKSPACE}_external/Livox-SDK2`，即整个 colcon workspace 根目录之外；仅放在 workspace/vendor 仍会被默认 colcon package discovery 递归发现；
- 保留 SDK2 独立构建并安装到 /usr/local；
- 在 colcon 前检查 /usr/local/lib/liblivox_lidar_sdk_shared.so 与 /usr/local/include/livox_lidar_api.h；
- 执行 `colcon list` 并显式要求仅发现 `livox_ros_driver2`、`point_lio` 目标包，若仍发现 `livox_sdk2` 则拒绝继续。

修复脚本 commits：e9601959（最初的 vendor source path）、26fa6597（安装产物检查）、c34975e5（最终将 SDK2 source 移到 workspace 外部并加入 colcon list gate）。Point-LIO P1 Jazzy x86_64 build 已通过：[run 45337200320](https://github.com/rexyll/robdog_nav2/actions/runs/45337200320)。运行顺序完成固定来源准备、SDK2 v1.3.1 独立 build/install、Driver2 v1.2.6、Point-LIO 两个 colcon packages build/install，以及 ROS package prefix/executable 验证；日志显示 Finished livox_ros_driver2、Finished point_lio、Summary: 2 packages finished，并发现 pointlio_mapping executable。P0 source preparation run 45336709339 也成功。Livox 独立构建 [run 45337301420](https://github.com/rexyll/robdog_nav2/actions/runs/45337301420) 同样成功，Driver2 prefix/executable 检查通过。

两条 build workflow 均已增加同分支 concurrency/cancel-in-progress，并将 docs-only push/PR 从触发路径移除，以避免无效重复编译。P1 pass 仅证明 Ubuntu 24.04/Jazzy x86_64 编译/安装，不证明 Orin ARM64 或实时传感器性能。

### 6.2 P3a：原生 ARM64 Ubuntu/Jazzy 构建预验证

新增 [Point-LIO ROS 2 Jazzy ARM64 Build workflow](../../.github/workflows/point-lio-jazzy-arm64-build.yml)，使用原生 ubuntu-24.04-arm runner 和多架构 ros:jazzy-ros-base-noble ARM64 容器：
- workflow 会断言 uname -m=aarch64 与 dpkg --print-architecture=arm64；
- 同一固定源码准备脚本和 build_point_lio_jazzy.sh 构建 SDK2/Driver2/Point-LIO；
- 构建后检查 SDK2 shared library、ROS package prefixes 和 pointlio_mapping executable。

ARM64 run [45339955465](https://github.com/rexyll/robdog_nav2/actions/runs/45339955465) 与 [45340700005](https://github.com/rexyll/robdog_nav2/actions/runs/45340700005) 的实际日志均显示 SDK2/Driver2/Point-LIO 编译和安装已成功；前两轮仅分别被后置环境检查的 `file` 命令缺失、独立 shell 未 source ROS 环境所阻断。修复后第三轮 [run 45341347087](https://github.com/rexyll/robdog_nav2/actions/runs/45341347087) **最终 success**：日志确认 ARM64 原生构建环境、colcon 仅发现 `livox_ros_driver2` 与 `point_lio` 两个包，二者均 Finished，汇总 `2 packages finished`；SDK2 构建/安装步骤成功；source ROS Jazzy 与 workspace `install/setup.bash` 后，两个 ROS package prefix、`pointlio_mapping` 可执行文件以及 `ros2 pkg executables` 后置检查全部通过。日志存在 PCL/CMake policy 与 Boost placeholder 开发警告，但不影响退出状态和检查结果。

GitHub 文档说明公开仓库可使用 ubuntu-24.04-arm 原生 ARM64 runner（4 vCPU/16 GB）；ROS Jazzy Noble base image 提供 linux/arm64 multi-platform variant。该 gate 即使通过，也只证明通用 Ubuntu 24.04/Jazzy aarch64 构建，不等价于 Jetson AGX Orin / JetPack 7.2.2 构建，更不测 CUDA/TensorRT、Jetson 内核、GPIO/网卡硬件时间戳或实际热/功耗。正式 P3 仍需在目标 Orin 设备上复测并采集 CPU/RAM/温度/功耗。

## 7. P2 UrbanLoco u l h k_4 离线回放工具

P2 目标：使用 Point-LIO 固定 ROS 2 Jazzy port，对 UrbanLoco 香港序列 \`ulhk_4\` / \`HK-Data20190117\` 进行**Velodyne 历史数据集兼容性回归**，把 Point-LIO odometry 与 NovAtel SPAN-CPT INSPVAX ground truth 统一为 TUM 轨迹，使用 evo APE 进行 Umeyama SE(3) 对齐。该数据集不是 MID-360 数据，也不验证 Livox per-point time。

### 7.1 数据许可和人工准备

- 官方数据许可为 CC BY-NC-SA 4.0，非商业、署名、相同方式共享条件；任何商业使用/再分发必须先确认权利人授权。
- 本 POC 仅选定 Intel Point-LIO `ulhk_4` 对应的 UrbanLoco session `HK-Data20190117`，不是同目录里其他几十 GB 的香港序列。UrbanLoco 官方 Hong Kong 页面标注该序列日期为 2019/01/17、总量 6.11 GB；其他序列分别可达 24.0/27.9/41.6/62.3 GB，不可替代。UrbanLoco GitHub README 该条目的日期列误写为 2019/03/16，因此以序列 ID 为准。
- Dropbox/Baidu 链接是包含全部香港序列的共享目录，而不是单文件直链；应在目录内找到 `HK-Data20190117` 条目。若看不到该条目，不要改下其他大文件，先提供当前目录名称/大小清单确认。Intel Point-LIO 复现文档把下载后的 ROS 1 文件命名/放置为 `datasets/ulhk_4/HK-Data20190117.bag`；若镜像提供压缩包或不同名称，先检查实际格式与内容，不要仅通过改名伪装成 `.bag`。
- 原始 ROS1 文件放置路径仍为 `datasets/ulhk_4/HK-Data20190117.bag`；本次用户直接提供 standalone ROS2 SQLite3 DB3，项目 P2 脚本已支持直接读取该文件，不需要重新转换。
- 下载镜像见 [UrbanLoco dataset preparation instructions](../../datasets/README.md)。整个 \`datasets/*\` 已加入 .gitignore，不得提交 raw bag、转换后的 db3、metadata、轨迹和 PCD/map。
- 已在 Intel 固定参考脚本中核对该序列的消息 topic：LiDAR \`/velodyne_points_0\`、IMU \`/imu/data\`、GT \`/novatel_data/inspvax\`。运行时仍由 \`ros2 bag info\` 检查，若实际 bag 不同必须以数据自身 metadata 为准，不静默替换。

### 7.2 INSPVAX CDR 字段偏移的来源核验

本项目 GT extractor 的 CDR byte offsets 不是通过自造 fixture 猜测：
- NovAtel 官方 ROS message definition 固定到 commit `0c0e135b71c5920b845982358f6c7ec71a952b5e`，`INSPVAX.msg` 依次声明 `latitude`、`longitude`、`height` 为 float64：[官方 INSPVAX.msg](https://github.com/novatel/novatel_oem7_driver/blob/0c0e135b71c5920b845982358f6c7ec71a952b5e/src/novatel_oem7_msgs/msg/INSPVAX.msg)。
- Intel Point-LIO reference repo 固定 commit `decbb06fc1b746b229957b66b92ab972e1f05609` 的 `extract_ulhk_gt.py` 明确使用 little-endian doubles，offsets 为 latitude=60、longitude=68、height=76：[Intel 固定提取脚本](https://github.com/open-edge-platform/edge-ai-suites/blob/decbb06fc1b746b229957b66b92ab972e1f05609/robotics-ai-suite/pipelines/point-lio-demo/scripts/extract_ulhk_gt.py)。
- 本项目的 `urbanloco_gt_helpers.py` 和 SQLite rosbag integration tests 使用相同的固定 offsets，并增加 payload 长度、有限值与地理范围检查。

**限制：** 该偏移映射仅适用于 UrbanLoco HK-Data20190117 中匹配的 `novatel_oem7_msgs/msg/INSPVAX` 序列化布局。实际 bag 下载后必须再次核对 SQLite topics.type、CDR payload 大小、首尾及抽样解码合理性；若 bag topic type 或 message schema 不一致，extractor 必须 fail closed，不可按相同 offset 强行输出 GT。

### 7.3 项目脚本

1. `scripts/prepare_urbanloco_ulhk4.sh`：支持原 ROS1 bag 转换或 standalone ROS2 DB3；校验三个核心 topic 和 INSPVAX CDR 全量载荷，记录 raw bag/DB3 SHA256 与 dataset_manifest.txt。
2. \`scripts/run_urbanloco_ulhk4.sh\`：加载已通过 P1 的 \`point_lio\` 安装空间，启动 \`pointlio_mapping\` 与 TUM recorder，确认 LiDAR subscription 和 odometry pub/sub ready 后，以 1x 播放 bag；完成后清理进程并检查有效轨迹样本数量。
3. \`scripts/extract_urbanloco_ulhk4_gt.py\`：从 rosbag2 sqlite3 的 INSPVAX CDR payload 提取固定 UrbanLoco session 中的 lat/lon/height 字段，按 bag timestamp 排序、去重并转换为 WGS84 ECEF→local ENU，输出 TUM + JSON provenance report。固定 byte offsets 只对该 session/type layout 有效，换数据版本前必须重新验证。
4. \`scripts/evaluate_urbanloco_ulhk4.sh\`：运行 \`evo_ape tum GT EST -a\`，将 2.17m（Point-LIO 论文该序列参考值）与 +20% 区间作为历史参考输出；它不是本项目导航验收阈值，不能用来判定 MID-360/Orin/Lite3 通过。
5. \`scripts/tests/test_urbanloco_ulhk4.py\`：对 CDR payload 范围检查、地理字段有效性、ENU 方向/高度和 bag timestamp 排序去重做纯 Python 回归。
6. \`.github/workflows/point-lio-urbanloco-p2-tests.yml\`：CI 运行 py_compile、bash -n、CLI help 和测试，无需下载或提交 UrbanLoco 数据。

**输入文件格式 Gate：** Intel 固定 Point-LIO UrbanLoco 复现说明要求手动下载 ROS 1 `HK-Data20190117.bag`，再执行 `rosbags-convert --src ... --dst ...`。用户目前提供的是 standalone ROS 2 SQLite3 storage `HK-Data20190117_0.db3`。ROS 2 Jazzy 的 rosbag2 player 确实支持独立 `.db3` storage 文件，因此它可以被 `ros2 bag info/play` 读取；但这只说明它是可读的 rosbag2 存储文件，不证明它来自指定 UrbanLoco 原始 ROS 1 bag。项目审计结果保留为 diagnostic-only。正式 P2 前必须取得原始 ROS 1 bag，或补齐可验证的下载来源、原始文件 SHA256 与转换链证据。单独设置 `URBANLOCO_DB3_PROVENANCE_CONFIRMED=1` 是显式责任确认，不会自动验证数据来源。

### 7.4 当前证据与下一步

用户已实际执行 standalone DB3 输入审计，完整结果见 [UrbanLoco HK 数据集审计报告](../testing/urbanloco_ulhk4_dataset_audit.md)。文件为 5,830,840,320 bytes，rosbag2 时长 321.550093281 s，41,817 条消息；核心流分别为 Velodyne 3,178 条（9.991215 Hz）、IMU 31,808 条（99.999299 Hz）、INSPVAX 318 条（0.999635 Hz）；三条流在 SQLite insertion-order 检查中均无重复/倒退 timestamp。INSPVAX 318/318 条 CDR 全量解析通过，lat/lon/height 数值范围合理。该结果仍未提供 DB3 SHA256 给对话，也未证明数据来源或统计精度。


- [x] P2 第一版脚本/CLI 静态检查和 8 项解析/ENU/排序测试通过：run 45339580363。
- [x] 增加 raw bag / DB3 SHA256 provenance、SQLite rosbag INSPVAX GT extraction integration tests 与 replay process-group cleanup 后，P2 语法/CLI/纯函数/SQLite integration 共 10 项测试通过：[run 45340287093](https://github.com/rexyll/robdog_nav2/actions/runs/45340287093)。
- [x] 将 NovAtel 官方 INSPVAX.msg（固定 commit 0c0e135b...）与 Intel 固定 POC 的 `extract_ulhk_gt.py`（固定 commit decbb06...）列为 CDR offsets 的上游依据；source-link/注释更新后再次运行 [P2 CI 45341097202](https://github.com/rexyll/robdog_nav2/actions/runs/45341097202)，10/10 tests passed。
- [~] 用户提供的 standalone DB3 核心 topic/type 与 318 条 INSPVAX CDR 诊断已通过；但未证明来源/转换链，不能计为原始 UrbanLoco ROS1 bag 获取完成。
- [ ] 获取并记录官方 UrbanLoco `HK-Data20190117.bag` ROS1 原始文件（或提交可验证的来源/转换证据和 SHA256），再打开 P2 正式回放 Gate。
- [~] 用户 standalone DB3 的 rosbag2 storage metadata、核心 topic/type、消息数、时长、时间戳和 INSPVAX CDR 诊断通过；但原始 ROS 1 bag 仍未取得/核实，不满足 P2 source acquisition Gate；摘要见 [DB3 存储文件诊断报告](../testing/urbanloco_ulhk4_dataset_audit.md)。
- [ ] 完成 Point-LIO 全量 DB3/bag playback，保存 TUM estimate、logs、manifest；P2 runner 会检查 Intel `velodyne_urbanloco.yaml` 中 LiDAR/IMU topic 与输入参数一致，过滤播放仅包含这两路传感器。
- [ ] 从 INSPVAX 提取 GT，核验 CDR offsets/时间基准，并完成 evo APE/RPE 与结果报告。
- [ ] 对结果做敏感性检查：起始时段、时间覆盖率、重复/倒退时间戳、有效轨迹比例；不得只依赖单一 RMSE。

**边界：** UrbanLoco 是 Velodyne 历史数据，因此即使 P2 全部通过，也只说明该公开数据集上的算法回归有效，不代表 MID-360 CustomMsg 每点时间、PTP/IMU 同步、Jetson Orin 性能或四足运动场景通过。

## 8. 当前状态

- [x] 上游子模块 commit、Intel reference commit 和三份 patch blob/commit 均已固定。
- [x] Point-LIO upstream BSD-3-Clause、Intel patch repository Apache-2.0 的来源边界已记录。
- [x] 固定源码准备脚本已创建并经 P0 GitHub Actions 实测成功。
- [~] Standalone DB3 storage audit/topic/type/INSPVAX CDR diagnostics passed locally; however, expected original ROS 1 `HK-Data20190117.bag` or a verified conversion chain is still missing. Formal P2 replay/evaluation is blocked. DB3 diagnostic and source-gate CI passed; Point-LIO full replay/GT/evo APE/RPE pending source gate.
- [x] 在 Jazzy x86_64 构建 Point-LIO（run 45337200320，2 个 ROS packages finished）。
- [~] Standalone DB3 storage audit/topic/type/INSPVAX CDR diagnostics passed locally; however, the expected original ROS 1 `HK-Data20190117.bag` or a verified conversion chain is still missing. Formal P2 replay/evaluation is blocked. DB3 diagnostic support CI passed; Point-LIO full replay/GT/evo APE/RPE pending source gate.
- [x] 通用原生 ARM64 Ubuntu 24.04/Jazzy 构建预验证通过：[run 45341347087](https://github.com/rexyll/robdog_nav2/actions/runs/45341347087) success；SDK2、Livox ROS Driver2、Point-LIO 编译/安装成功，两个 ROS package prefix、`pointlio_mapping` 与 `ros2 pkg executables` 后置检查全部通过。仅证明通用 aarch64 构建链可用，不代替 Jetson AGX Orin/JetPack 7.2.2 实机 build、CUDA/TensorRT、Jetson 内核、GPIO/硬件时间戳或 CPU/RAM/温度/功耗测试。
- [ ] 连接真实 MID-360，确认 CustomMsg 每点时间、IMU/PTP 时间一致性。
- [ ] 安装至 Lite3 后进行受控运动 POC 和真值评测。

**阶段判断：** 已达到固定来源、可复现 x86_64 软件构建和 P2 工具验证基线；未达到实际 UrbanLoco bag 回放、Orin ARM64、MID-360 时间链或 Lite3 四足实机定位验收。


## 9. 构建与轨迹采集脚本只读审计（2026-11-29）

本节为源码静态审计，不表示在用户 VM 或目标设备上运行过这些脚本。

### 9.1 `prepare_point_lio_intel_ros2.sh`

已确认行为：
- 默认 workspace 为 `$HOME/robodog_nav2_ws`，可由第一个参数覆盖；创建 `WORKSPACE/src`，在不存在时 clone Point-LIO，并 checkout 固定 upstream commit。
- 从固定 Intel raw URL 下载 3 个 patch 到 `mktemp` 目录，按顺序 `git am`；将 patch lock 写入 Point-LIO clone 的 `.git`。
- 不运行 apt/rosdep、不 build、不安装系统依赖、不启动 ROS 节点、不下载数据集、不发运动命令。
- 对 Point-LIO 现存 checkout 检查精确 HEAD、dirty worktree 和 lock 内容，拒绝 reset/覆盖未知源码。

静态风险/限制：
- `mkdir -p` 和首次 clone 会创建/写入 workspace；因此它不是纯只读命令。只允许在用户明确指定的隔离 POC workspace 使用。
- 首次 clone 中断可能留下不完整目录；重试会因缺少有效 `.git` checkout 而 fail closed，需要人工检查，不可自动删除后重试。
- 上游 branch 名仅用于 clone 初始获取，最终 HEAD 仍校验固定 commit；实际 patch 下载依赖 GitHub raw 可用性，lock 记录来源 commit 与 patch 名称，但未独立保存下载 patch SHA256。
- Point-LIO 之外的 workspace 内容不做全量审计；脚本不会清理它们。

### 9.2 `build_point_lio_jazzy.sh`

**不是只读/无副作用脚本，不应在用户 VM 上未经授权执行。** 静态可见操作：
- clone/checkout Livox ROS Driver2 与 Livox SDK2 固定版本；
- SDK2 source 放在 `${WORKSPACE}_external/Livox-SDK2`，但在该路径存在时会执行 `git checkout --detach <pin>`，没有先检查 dirty worktree；
- 使用 CMake build SDK2，安装到全局 `/usr/local`，并执行 `ldconfig`；非 root 时调用 `sudo`；
- 将 Driver2 的 `package_ROS2.xml` 复制覆盖其工作树的 `package.xml`；
- 执行 `rosdep init`（忽略 init 失败）、`rosdep update`、`apt-get update` 和 `rosdep install`，可能修改系统 apt/rosdep 状态并安装系统依赖；
- Driver2 的 `./build.sh jazzy` 会进一步构建/安装 ROS packages；脚本随后 source workspace install 并检查 package prefix/executable。
- SDK2 源码放在整个 colcon workspace 外、并检查 colcon 只发现两个目标 ROS packages，是已修复的 package-discovery 防护。

静态风险/待改进：
1. SDK2/Driver2 已存在时均缺少一致的 dirty-tree 拒绝策略；尤其 SDK2 checkout 可能切换 HEAD，不能把“有固定 commit 检查”误解为保护了本地修改。
2. Driver2 的 `package.xml` 是由 `package_ROS2.xml` 覆盖的 tracked file；当前脚本未保存原文件哈希/备份，也未在结束时校验修改范围。
3. `rosdep init` 使用 `|| true` 会掩盖失败原因；后续 rosdep install 可能才暴露问题。需要区分“已初始化”与“已存在 source list”。
4. `/usr/local` 安装与系统 apt/rosdep 修改是全局副作用，不适合直接在用户日常 VM 或已有工作空间执行；应改为隔离容器/显式安装前置授权，或提供完整 preflight/dry-run 和 uninstall/manifest。
5. 缺少构建产物/系统修改 manifest（SDK2 install files、apt packages、rosdep state、source SHA、compiler/CMake versions）；目前 CI job ephemeral 降低了持久污染风险，但不能外推为用户 VM 安全。
6. 未审计并固定 Driver2 内部 `build.sh` 的全部行为之前，不能承诺该脚本只做当前可见的 colcon build/install。

### 9.3 `record_point_lio_odometry_tum.py`

当前 recorder 只订阅默认 `/aft_mapped_to_init` 的 `nav_msgs/Odometry`，写出 TUM pose 七字段，并计数相邻 duplicate/backward stamps。它没有记录：
- `header.frame_id` / `child_frame_id`；
- pose/twist covariance、输入 topic/QoS、ROS time mode、source/session provenance；
- 零/非法时间戳、非有限 pose、非单位 quaternion、无效 covariance 的拒绝计数；
- 丢样估计、接收时刻与测量时刻差、bag/source manifest。

订阅使用 RELIABLE QoS；若 Point-LIO publisher 为 BEST_EFFORT，可能 QoS incompatible 而收不到数据。当前 recorder 不应作为正式评估采集器，须先通过发布端 QoS 与 frame/time/covariance 审计并增强 metadata/provenance。输出目录/文件由 `open(..., "w")` 创建或截断，使用前必须由操作者确认目标路径。

### 9.4 当前可声明的 POC 状态

- P1 x86_64 Jazzy 与通用原生 ARM64 Ubuntu 24.04/Jazzy CI build 已通过；不是用户 VM build，也不是 Jetson Orin/JetPack build。
- UrbanLoco standalone DB3 已做 storage/topic/CDR 诊断，但来源/原始 ROS1 转换链未证实；正式 P2 replay/APE/RPE 仍 blocked。
- 真实 MID-360 的 CustomMsg per-point time、LiDAR/IMU/PTP 对齐、外参、Orin 资源和 Lite3 运动场景均未验证。
- 因此当前状态仍是固定来源 + 通用架构 build baseline，不是可部署定位模块。

### 9.5 下一步准入顺序

1. 为 build 脚本增加独立 preflight：检查所有现存 repo 的 origin/HEAD/dirty 状态、目标目录、sudo/全局安装意图、apt/rosdep 状态；默认只报告、不修改。
2. 将 SDK2 安装前缀改为 workspace-local 或隔离容器优先；若必须 `/usr/local`，要求显式 opt-in 并生成安装 manifest。
3. 固定 Driver2 的 ROS2 manifest 变更（备份/哈希/patch），避免隐式覆盖；审计上游 `build.sh`。
4. 增强 TUM recorder 的 QoS 可配置/兼容检测、frame/time/covariance/finite-value 检查和 provenance sidecar。
5. 先解决 UrbanLoco 数据来源 Gate，再运行 P2 离线回放；之后才计划 Jetson + MID-360 L4 台架。



## 10. Livox Driver2 build entrypoint 与 Point-LIO ROS 接口语义复核（2026-11-29）

本节依据固定 commit 的上游源码及 Intel patch 静态核验；未执行上游脚本、未构建、未启动 ROS 节点。

### 10.1 Livox Driver2 `build.sh jazzy` 的破坏性工作区行为

固定 Driver2 commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的 `build.sh` 在脚本启动时切换到驱动包目录，然后执行：
- `rm -rf ../../build/`
- `rm -rf ../../devel/`
- `rm -rf ../../install/`
- 若存在则删除 `../CMakeLists.txt`
- ROS2 分支删除当前 `package.xml`，复制 `package_ROS2.xml` 为 `package.xml`，将 `launch_ROS2/` 复制为 `launch/`
- 从 workspace root 执行 `colcon build --cmake-args -DROS_EDITION=ROS2 -DDISTRO_ROS=jazzy`
- build 后删除临时 `launch/`，但不会恢复原始 `package.xml`。

**这是高风险的工作区级副作用。** 在常规布局 `<ws>/src/livox_ros_driver2` 下，`../../build`、`../../devel`、`../../install` 指向整个 workspace 的同名目录。因此该入口会递归删除已有 build/devel/install，而不仅是 Livox 包自身产物。它也会覆盖 package.xml 并删除同名 src/CMakeLists.txt（若存在）。在用户现有 workspace 中直接运行，可能破坏其他 ROS 包的构建/安装状态。

项目当前 build script 调用官方 `./build.sh jazzy`，所以即使本项目先前做了 SDK2/Driver2/Point-LIO pin 检查，也**不能**保证用户 workspace 安全。当前 CI 使用一次性临时 workspace，风险被隔离；这不能作为允许在用户 `~/workspace/robdog_nav2` 或其他长期 workspace 执行的依据。

**强制规则：** 不在用户现有 workspace 执行该入口。后续必须先提供专用 disposable workspace/container，并在执行前检查路径确实是专用 POC workspace、没有用户数据；或替换为经过审计的非破坏性 colcon 命令/独立 package build flow。禁止通过简单删除这几行后就假设其余脚本安全，需重新验证 manifest/launch 处理和 colcon package discovery。

### 10.2 Driver2 MID-360 launch 默认参数与运行 Gate

固定 `launch_ROS2/msg_MID360_launch.py`：
- `xfer_format=1`（Livox CustomMsg），`multi_topic=0`，`data_src=0`，`publish_freq=10.0`，`frame_id='livox_frame'`；
- 默认设备标识 `cmdline_bd_code='livox0000000001'`；
- 配置路径指向包内 `config/MID360_config.json`；
- 该 launch 创建 `livox_ros_driver2_node`，没有在 launch 中显式设置 ROS QoS profile。

这些是上游示例默认值，不是用户 MID-360 的已知 IP/BD code/安装 frame。不能直接运行默认 launch。项目必须先确认真实设备 BD code、网络/IP/端口、frame_id、xfer_format 和配置文件；启动 driver 会连接真实硬件并开始发布数据，必须单独获得设备接入授权。

Driver2 `lddc.cpp` 通过 `create_publisher(topic, queue_size)` 使用 ROS 2 默认 QoS；IMU header frame 固定为 `livox_frame`，CustomMsg frame 使用 launch 参数 frame_id。IMU 消息字段从 SDK gyro/acc 写入，但此源码路径没有给 angular_velocity_covariance、linear_acceleration_covariance 或 orientation_covariance 赋值，因此消息默认零协方差不能被当成已标定噪声。需要在适配层填入经测量/文档支持的协方差，且 orientation 未提供时必须明确 unavailable。

### 10.3 Point-LIO ROS2 patch 的 odometry/TF 输出

固定 Intel Patch 0001 将 Point-LIO odometry 发布改为：
- topic：`/aft_mapped_to_init`，类型 `nav_msgs/msg/Odometry`；
- `header.frame_id = "camera_init"`；
- `child_frame_id = "body"`；
- stamp 在 `publish_odometry_without_downsample` 时取 `time_current`，否则取 `lidar_end_time`；
- 同时广播 `camera_init → body` TF；
- 发布 QoS 由 `create_publisher(..., 1000)` 默认 profile 决定；输入订阅使用 `rclcpp::QoS(200000)`，也是默认可靠性/持久性 profile，不是 SensorDataQoS。

在该 patch 的 `publish_odometry()` 修改中，只调用 `set_posestamp(odomAftMapped.pose.pose)` 更新 pose 并发布 Odometry/TF。固定 upstream 的 `set_posestamp()` 只写 position 和 orientation；没有写 `twist.twist.linear` / `twist.twist.angular`，也没有填充 `pose.covariance` 或 `twist.covariance`。这些字段因此保持消息默认零值。固定 upstream 内部虽有 ESEKF velocity state 与 covariance，但当前 ROS 发布路径没有把它们映射到 Odometry twist 和 ROS 36 项 covariance。因此当前输出的零 twist 与零 covariance 不能作为可信速度/测量不确定度；不能直接交给 robot_localization 或 Nav2 当作完整高置信度状态。

当前输出 frame 是 `camera_init/body`，不是项目约定的 `odom/base_link`。需由单独 adapter/TF ownership 设计处理 frame 语义和 LIO sensor/body lever arm，不能在 launch 中仅改字符串。Point-LIO 同时广播 TF，若项目 local estimator/TF fixture 也发布同一 child `body` 或其重命名后的同一边，会形成双 authority。

### 10.4 对 recorder 的额外结论

`record_point_lio_odometry_tum.py` 的 RELIABLE QoS 与当前 Point-LIO odometry publisher 默认 RELIABLE profile 理论上兼容；但 recorder 不能由此被认定为完整评估工具，因为它仍不检查 frame、零 covariance、finite pose、quaternion norm、measurement-time 语义或接收延迟。其输出应只作为未经质量验证的轨迹候选，不得直接参与正式 APE/RPE acceptance。

### 10.5 阻断项更新

- [ ] 将 Driver2 `build.sh` 的工作区级 `rm -rf build/devel/install` 和 manifest/launch 替换副作用隔离；禁止在长期/用户 workspace 执行。
- [ ] 设计可复现且非破坏性的 Driver2 Jazzy build flow，并覆盖 ROS2 manifest 选择、launch 安装、colcon package discovery 与安装结果。
- [ ] 为 Livox IMU 明确 orientation unavailable 和真实噪声协方差；禁止默认零 covariance 进入估计器。
- [ ] 为 Point-LIO ROS2 输出定义经验证的 pose/twist/covariance 来源/映射；未解决前不接 robot_localization。
- [ ] 设计 `camera_init/body` 到项目 `odom/base_link` 的 frame adapter 和唯一 TF owner。
- [ ] 用真实 ROS graph/bag 验证发布 QoS、消息频率、stamp、frame、covariance 和数据年龄。


## 11. ESEKF 状态语义、SO(3) 误差与 Odometry 协方差映射审计（固定 upstream 97b0042e397ec71c327966abebff9b4b7e2c154a）

### 11.1 两种状态模型及其索引

固定 include/common_lib.h 定义两种 MTK manifold：

- state_input 字段顺序：pos、rot、offset_R_L_I、offset_T_L_I、vel、bg、ba、gravity；误差状态 DOF=24。
- state_output 字段顺序：pos、rot、offset_R_L_I、offset_T_L_I、vel、omg、acc、gravity、bg、ba；误差状态 DOF=30。
- src/Estimator.cpp 中 kf_input/kf_output 分别使用 24×24、30×30 covariance。parameters.cpp 默认 use_imu_as_input=false，但运行参数可覆盖；适配器必须读取并记录实际模式。
- 对应 3 维切片索引：
  - input：pos 0、rot 3、LiDAR→IMU rotation 6、LiDAR→IMU translation 9、vel 12、gyro bias 15、accel bias 18、gravity 21。
  - output：pos 0、rot 3、LiDAR→IMU rotation 6、LiDAR→IMU translation 9、vel 12、omg 15、acc 18、gravity 21、gyro bias 24、accel bias 27。
- 上述索引是该固定提交的 MTK 字段声明顺序推导结果，不是跨版本 ABI。升级 IKFoM/Point-LIO 后必须重新审计。

### 11.2 SO(3) 局部误差与速度参考系

- 固定 MTK SO3::boxplus() 实现为 R <- R * Exp(delta_theta)；boxminus() 为 Log(R_other^T * R)。因此姿态误差是右乘局部扰动，delta_theta 在当前 IMU/body 局部坐标表达，不是 ROS fixed-axis 旋转分量。
- Estimator.cpp::get_f_input/get_f_output 的位置导数为 pos_dot = vel；get_f_output 的旋转导数对应 omg 的右乘局部增量，平动加速度为 R * acc + gravity。故 vel 是 camera_init/世界参考系表达的平动速度；output 模式 omg 是 IMU/body 参考系角速度状态，acc 是 IMU/body 参考系加速度状态。
- h_model_IMU_output 使用 measured_gyro - omg - bg 和 measured_acc - acc - ba 构造 IMU 残差，支持上述 omg/acc 的传感器/body 语义；但实际 IMU 轴向、单位、frame、时间戳和校准仍需 MID-360 数据及设备证据确认。
- state_input 没有独立 omg 状态；角速度只能由当时 IMU gyro 与 bg 推得。其当前角速度不确定度还涉及 gyro 测量噪声、bias covariance 与相关项，不能只从 24×24 状态 covariance 直接切片得到。

### 11.3 Point-LIO 的 body 原点实际是 IMU 原点

- laserMapping.cpp::pointBodyToWorld 的几何链为 p_W = R_WI * (R_IL * p_L + t_IL) + p_WI；外参先把 LiDAR 点变换到 IMU frame，再由 rot 和 pos 变换到 camera_init。
- set_posestamp() 直接发布状态 pos/rot；publish_odometry() 设置 header.frame_id=camera_init、child_frame_id=body，并广播同一 camera_init→body TF。因此该固定实现中的 body 位姿参考点与姿态是 IMU 参考系，不应默认等同机器狗机械基座 base_link。
- 要输出 base_link，必须有经测量/标定验证的静态刚体变换 T^I_B（base 在 IMU 中的姿态/位置）。只改 child_frame_id 字符串不构成坐标变换。

### 11.4 Pose covariance 的可推导映射（仅状态 P 已正确实现且有效时）

- 对 IMU pose，ESEKF 局部误差向量前 6 维是 [delta_p_WI, delta_theta_I]。先提取完整 6×6 子块（含 position/rotation cross-covariance），再用 J_pose = diag(I_3, R_WI) 映射到 ROS fixed-axis 表示：P_pose_ROS = J_pose * P_[p,theta] * J_pose^T。不得只复制对角块或丢弃交叉协方差。
- ROS REP-103 的 PoseWithCovariance 旋转参数采用 fixed-axis X/Y/Z 表示；Point-LIO 的右乘 SO(3) 局部误差不能不经坐标变换就直接写入 ROS covariance。
- 对 base_link，令 r_IB 为 IMU 原点到 base_link 原点、在 IMU frame 表达，R_IB 为 base_link 到 IMU 的旋转，则 p_WB = p_WI + R_WI*r_IB、R_WB=R_WI*R_IB。对应局部误差到 ROS pose 的一阶 Jacobian 为 J_base_pose = [[I, -R_WI*[r_IB]_x], [0, R_WI]]；必须以完整的 [p,theta] 协方差计算 J P J^T。外参不确定度若不可忽略，还须纳入扩展状态/独立 calibration covariance 及 cross terms。

### 11.5 Twist 及其 covariance 映射

- ROS nav_msgs/Odometry 规定 twist 在 child_frame_id 表达。Point-LIO 的 vel 是世界系速度，不能原样放进 twist.linear。当 child=body=IMU 时，v_I=R_WI^T*vel_WI；output 模式 omega_I=omg。
- 对 base_link，令 r_IB 如上，则 v_B = R_IB^T * (R_WI^T*vel_WI + omg_I × r_IB)，omega_B=R_IB^T*omg_I。该式包含 IMU 原点到 base 原点的刚体速度项；不能仅旋转线速度而忽略 omega × r。
- output 模式可用完整 30×30 P 和 twist 对状态的 Jacobian 传播 6×6 covariance；至少要保留姿态、世界速度、角速度三者之间的 cross-covariance。对 base_link 的 Jacobian 还要包含 R_IB 和 lever arm 项。
- input 模式缺少独立 omg 状态；在 gyro measurement covariance、bias 与测量的相关性/时间同步没有被完整建模前，不能宣称已得到可信 angular twist covariance。
- 以上是从固定状态定义导出的数学适配路径，不代表现有 ROS2 patch 已实现它，也不代表 covariance 经数据集/真机校准验证。ROS2 Odometry 当前发布路径仍未写 twist 与 covariance；默认零值不代表零不确定度。

### 11.6 适配器准入结论与 Gate

- 数学上可设计，但当前不能直接把 Point-LIO Odometry 作为完整 Nav2/robot_localization 输入。
- 进入实现前必须冻结：实际 use_imu_as_input 模式；固定 upstream/Intel patch SHA；IMU/LiDAR 轴向和单位；IMU 与 LiDAR 时间对齐；外参 T^I_L；IMU→Lite3 base_link 实测刚体变换；协方差状态索引自动化断言；ROS fixed-axis covariance 变换单测；twist child-frame 和 lever-arm 单测；TF 单一 authority。
- 默认 output 模式可优先做 pose/twist/covariance adapter 原型，但必须先验证 P 的初始化、传播、更新、重置和有效性；不允许用常数、零值或经验小数填补缺失 covariance。
- 未通过上述 Gate 前，维持现有 fail-closed：不发布可被下游误认为完整可靠的 base_link odometry，不接 EKF/Nav2，不发布运动指令，不启动真实 MID-360 或 Lite3 控制接口。


### 11.7 Twist covariance Jacobian 与数值准入检查补充

令固定 output 模式状态误差顺序中的相关子向量为 [delta_theta_I, delta_v_W, delta_omega_I]，其中 delta_theta_I 是右乘局部姿态误差，v_W 是 camera_init 系速度，omega_I 是 IMU/body 系角速度。

- 对 child=body=IMU，定义 v_I=R_WI^T*v_W。twist 输出 y=[v_I, omega_I] 的一阶 Jacobian 非零块为：
  - J(v_I, delta_theta_I) = [v_I]_x；
  - J(v_I, delta_v_W) = R_WI^T；
  - J(omega_I, delta_omega_I) = I。
  因而从完整 30×30 P 计算 P_twist = J_twist * P * J_twist^T，必须保留姿态/速度/角速度的交叉协方差。
- 对 base_link，令 R_BI=R_IB^T，v_I=R_WI^T*v_W，r_IB 为 IMU 到 base 原点的 IMU 系向量。输出 y=[v_B,omega_B]，其中 v_B=R_BI*(v_I + omega_I×r_IB)，omega_B=R_BI*omega_I。对应 Jacobian 非零块为：
  - J(v_B, delta_theta_I)=R_BI*[v_I]_x；
  - J(v_B, delta_v_W)=R_BI*R_WI^T；
  - J(v_B, delta_omega_I)=-R_BI*[r_IB]_x；
  - J(omega_B, delta_omega_I)=R_BI。
  其余状态列为零（若外参/lever-arm 视为精确常量）；若其不确定度不可忽略，必须扩展 Jacobian 并加入对应 covariance/cross-covariance。
- 上述推导采用 Point-LIO 固定 SO(3) 右扰动和刚体速度关系；最终实现必须用有限差分/自动微分对 Jacobian 做独立数值核验，并测试零 lever arm、纯平移、纯旋转、非单位姿态、非零 IMU-base 平移等边界场景。
- ESEKF 的 covariance 是算法内部局部误差协方差，不是天然可信的传感器噪声模型。适配器每帧至少应拒绝非有限值、非对称超阈值、非半正定/显著负特征值、异常量级、时间戳倒退/过期、姿态非正交或四元数未归一化的输出；阈值必须有测试依据。固定代码的 ROS 发布路径没有完成这些校验。
- 固定 config/avia.yaml 是 Avia 示例配置，不是 MID-360 标定参数；其中过程噪声参数不可直接复制到目标硬件。目标 MID-360 的 IMU 噪声、bias random walk、LiDAR point covariance、外参、时间 offset 必须来自设备规格/标定和真实数据验证。


## 12. ESEKF covariance 生命周期与 reset 一致性审计（固定 upstream 97b0042e397ec71c327966abebff9b4b7e2c154a）

审计范围：固定 Point-LIO 源码的 covariance 初始化、IMU propagation、LiDAR/IMU measurement update、rosbag reset、噪声参数来源。只读静态审计；未运行或修改上游代码。

### 12.1 初始化协方差是硬编码先验，不是设备标定结果

- src/parameters.cpp::reset_cov() 将 24×24 P 初始化为 0.1*I，再将 gravity 的 3×3 block（索引 21）设为 1e-4，将 bg/ba 的 6×6 block（索引 15..20）设为 1e-3。
- reset_cov_output() 将 30×30 P 初始化为 0.01*I，将 gravity block（索引 21）设为 1e-4，将 bg/ba block（索引 24..29）设为 1e-3。position、rotation、LiDAR-IMU extrinsic、velocity、omg、acc 等其余状态都沿用 0.01 对角先验。
- 这两套初始化值是源码常量，不从传感器噪声标定、静止初始化窗口、MID-360 数据或 Lite3 机身状态推导。不能把它们当成目标设备经验证的不确定度。
- 启动时先调用 init_dyn_share_modified_*，再 change_P(P_init)。MTK manifold index 列表由 init 函数构建；后续 reset 若替换状态，应使用 ESEKF 的 change_x() 路径以确保状态和 manifold bookkeeping 同步。

### 12.2 预测阶段：Q 语义和离散化单位尚未闭合

- esekfom.hpp::predict() 在 prop_cov=true 时执行 P = F*P*F^T + Q*(dt*dt)。状态传播与协方差传播由独立 bool 参数控制，Point-LIO 主循环按 IMU 采样、点时间和 prop_at_freq_of_imu 组合调用。
- input 模式 Q 的非零块：rotation index 3 使用 gyr_cov_input；velocity index 12 使用 acc_cov_input；gyro bias index 15 使用 b_gyr_cov；accel bias index 18 使用 b_acc_cov。
- output 模式 Q 的非零块：velocity index 12 使用 vel_cov；omg index 15 使用 gyr_cov_output；acc index 18 使用 acc_cov_output；gyro/accel bias index 24/27 使用 b_gyr_cov/b_acc_cov。
- Q 采用 dt² 而非显式连续白噪声常见的 dt 离散项；这不应在未理解其“每区间等效噪声/输入噪声”建模假设前直接判定为错误，但当前参数名、配置注释和单位不足以确认 Q 的物理量纲。必须追溯模型推导，确定 Q 是噪声方差、噪声密度还是离散输入方差，再做 dt 扫描与 Monte Carlo covariance consistency 验证。
- process_noise_cov_input/output 只设置上述对角块；没有参数合法性检查，也没有对 Q 的有限值、对称性、半正定性或数值量级进行 Gate。
- predict() 使用当前状态计算过程模型 Jacobian，并用 F*P*F^T + Q*dt² 更新；源码没有在每次传播后执行 P 对称化或 PSD 检查。若 dt 非有限、负值或过大，调用端也没有统一 covariance fail-closed guard。

### 12.3 测量更新：单次线性化、简化协方差更新和数值检查缺口

- init_dyn_share_modified_2h() 与 init_dyn_share_modified_3h() 都将 maximum_iter 固定为 1。因此 update_iterated_dyn_share_modified() 与 update_iterated_dyn_share_IMU() 名称虽含 iterated，固定提交实际每次只执行一次更新，不是多次重线性化迭代。
- LiDAR update 从 P 的前 12 维相关块构造 PHT/HPHT/K，采用标量 M_Noise，并以 P = P - K*H*P 的形式更新协方差。该形式在精确算术、对称 P 和正定 measurement noise 下可与标准 Kalman covariance update 等价；但实现直接使用矩阵 inverse，没有检查 HPHT 可逆性、条件数、有限值或噪声正值，也没有 Joseph form、更新后对称化和 PSD 检查。
- LiDAR h_model_input/output 将 M_Noise 设为统一 laser_point_cov 标量。传入的 cov_p/cov_R 相关测量不确定度权重代码在固定源码中被注释；因此当前有效点残差没有按点距离、点云测量协方差和姿态/位置不确定度动态调整 measurement noise。
- output 模式 IMU update 使用 H 对 omg/bg 与 acc/ba 的组合关系构造 PHT、HP、HPHT，再执行 P -= K*HP；HPHT 直接 inverse，无 singular/finite/PSD guard，也没有 Joseph form 或更新后 covariance health check。
- 两种 update 在状态 manifold 注入 x_.boxplus(dx_) 后，没有看到对 SO(3) 局部误差协方差执行显式 reset Jacobian/coordinate reset。由于 SO3::boxplus 是右乘重traction，必须按该误差定义推导注入后的 tangent covariance reset 变换，并用数值实验验证；在这项核验完成前，不能默认长期累积的姿态 cross-covariance 始终处于一致切空间。
- P update 后没有统一的 finite/symmetric/PSD/condition-number validation。即使某一帧更新返回成功，也不代表 P 已满足可发布的数值质量要求。

### 12.4 rosbag reset 路径存在状态与协方差不一致（高优先级）

- src/laserMapping.cpp reset 分支在 flg_reset 时调用 p_imu->Reset()，清理点云并执行 kf_input.change_P(P_init) 或 kf_output.change_P(P_init_output)。
- 同一分支将全局临时变量 state_in/state_out 赋为默认构造状态，但没有将其传给 kf_input.change_x() / kf_output.change_x()；固定源码全仓 src 文件检索未发现 state_in/state_out 被用于其他状态回写，也未发现 reset 路径调用 change_x()。
- 因此实际 filter 内部 kf_input.x_ / kf_output.x_ 没有被完整恢复为默认状态，而 P_ 已被恢复为全新先验。后续首帧初始化只重设 rot/gravity（output 模式还会在 IMU 初始化分支重设 acc），不能据此证明旧 pos、vel、omg、bg、ba 及估计外参都已清零。
- 这会产生“旧状态 + 新先验协方差”的不一致，可能让 reset 后状态沿用上一段 bag 的位置/速度/偏置，同时 covariance 却假定状态刚刚重新初始化。该路径是源码可见的高优先级 reset correctness defect，不是单纯缺少日志。
- 修复前置条件：reset 应原子化地重置活动滤波器的 x 与 P，使用 kf_input.change_x(fresh_state_input) / kf_output.change_x(fresh_state_output)（或经过验证的等价实现），然后重新应用 gravity、LiDAR-IMU extrinsic、IMU 初始化结果；同时重置 IMU input_in、时间游标、初始化窗口和 map/scan 状态。未活动滤波器也应明确保持/重置策略，避免切换 use_imu_as_input 时带入旧状态。
- 该修复尚未实施；本轮只记录缺陷，不改动 Point-LIO 上游代码或用户仓库运行代码。

### 12.5 参数配置不能作为 MID-360 的 covariance profile

- parameters.cpp 默认 use_imu_as_input=false；默认 vel_cov=20、gyr_cov_output=0.1、acc_cov_output=0.1、bias covariance=1e-4、imu measurement covariance=0.1、laser_point_cov=0.1。
- 固定 config/avia.yaml 示例将 gyr_cov_output 设为 1000、acc_cov_output 设为 500，b_gyr_cov/b_acc_cov 为 0.0001，imu_meas_acc_cov/imu_meas_omg_cov 为 0.1，laser_meas_cov 为 0.01；该 YAML 未显式提供 vel_cov，因此由参数默认值补足。
- 同一参数在默认值与 Avia 示例 YAML 中可相差多个数量级；这说明运行时参数来源必须完整归档，不能只看源码默认值或只看某个示例 YAML。Avia 示例不是 MID-360 标定 profile。
- 这些 covariance/noise 参数的单位和统计含义未由配置完整说明。必须通过传感器数据手册、实测 Allan variance/静止数据、LiDAR 残差统计、bag 时间间隔和 NEES/NIS/Monte Carlo 检验建立目标设备 profile；不得直接沿用 Avia 数值。

### 12.6 当前准入结论

- 当前 ESEKF P 有固定初始化值、可追踪的传播和更新公式，但其物理噪声单位/离散化假设、SO(3) 注入后的 covariance reset、数值稳定性检查、measurement noise 统计模型均未闭合。
- rosbag reset 路径的 filter state/P 不一致属于必须先修复并回归验证的缺陷。
- 因此现阶段不能把内部 P 作为经过验证的 Pose/Twist covariance，更不能据此发布可信 base_link Odometry 或连接 robot_localization/Nav2。
- 下一阶段顺序：先设计 reset atomicity 修复与测试；再推导并实现 SO(3) covariance reset Jacobian；再补 covariance health checks 和稳定更新；最后才做 noise calibration / consistency validation 与 adapter prototype。
- 上游来源固定为 Point-LIO commit 97b0042e397ec71c327966abebff9b4b7e2c154a，重点文件：src/parameters.cpp、src/laserMapping.cpp、src/Estimator.cpp、include/common_lib.h、include/IKFoM/IKFoM_toolkit/esekfom/esekfom.hpp、include/IKFoM/IKFoM_toolkit/mtk/types/SOn.hpp。


## 13. Reset atomicity contract 与验证设计（本项目受控 adapter/fork 边界）

本节把 §12.4 的固定上游缺陷转化为可实现、可故障注入的契约。当前仓库尚无 Point-LIO estimator adapter / ESEKF reset implementation；本节是设计与测试规范，不表示修复已经实现或测试通过。固定第三方 pin 不修改。

### 13.1 Reset 的状态边界与成功条件

一次 reset 必须被视为 estimator epoch 的整体切换，而不是若干互不相关的赋值。至少包含：

- 活动滤波器完整状态 x 与完整协方差 P：input 模式 24 DOF / 24×24，output 模式 30 DOF / 30×30；不得只清零位置、速度或姿态子块。
- 与状态相关的初始化/传播上下文：IMU processor 内部状态、IMU 输入缓存与时间游标、初始化样本窗口/标志、LiDAR/IMU 时间对齐状态、当前 scan 与点云队列、局部 map/ikd-tree 或等效地图状态、首帧/首包标志、累计计数器和输出节流状态。
- estimator epoch/generation 与输出有效性：reset 前已排队的旧 epoch 数据不能在 reset 后重新进入新 epoch；reset 完成前不得发布任何估计输出。
- 模式策略：use_imu_as_input 当前值必须在一次 reset 事务内固定。活动 filter 必须重置；非活动 filter 必须明确采取“同步重置”或“标记 invalid，切换前强制完整初始化”之一，禁止保留旧状态并在模式切换时静默复用。

只有在上述状态全部进入同一个新 epoch、所有必需初始化完成且质量检查通过后，reset 才能返回成功并允许发布。重置后首帧初始化所需的 gravity、LiDAR-IMU extrinsic、IMU bias 等配置/估计量必须有明确来源：经批准的静态标定可按配置重新应用；从上一 epoch 学得的量不得无说明地继承。不能把默认构造值自动视为设备正确标定值。

### 13.2 事务边界与并发可见性

推荐在项目自己的 adapter 中实现 reset coordinator，而不是散落调用 filter API：

1. 进入 reset barrier：暂停输入消费与输出发布；取得覆盖 filter 状态、P、缓存、时间游标和 map/scan 的同一生命周期锁，或采用等价的单线程 executor/barrier 保证。增加 epoch generation，并使旧 generation 的回调/队列项失效。
2. 构造 candidate reset context：按固定模式创建完整 fresh state、P prior 和空的 ancillary context；校验维度、有限值、对称性、PSD、参数来源与模式一致性。不要先修改活动对象再做可能失败的配置解析。
3. 在 barrier 内提交：调用活动 filter 的完整 state reset（固定上游 API 候选为 change_x(fresh_state)）和 covariance reset（change_P(fresh_P)），同时替换/清空 ancillary context。两者必须对外不可分割；不能让 publisher、callback 或其他线程观察到只完成一半的中间态。
4. 完成后校验：读取回状态与 P（或通过受控接口验证），逐字段/逐元素与 candidate 比对容差；验证 ancillary context 为空且时间/epoch 已更新；验证输出有效标志仍为 false，直到新 epoch 初始化 Gate 通过。
5. 释放 barrier 并进入 WAITING_FOR_INITIALIZATION。只有初始化完成、状态/P 健康检查通过后才进入 TRACKING 并重新允许发布。

重要边界：如果 Point-LIO filter 的 change_x() / change_P() 本身没有提供强异常保证，不能宣称两次 API 调用构成底层原子事务。原子性由外层 barrier + “发布关闭”实现；任一步骤失败都转入 FAULTED/INVALID，保持输出关闭并要求完整重新初始化。不要通过恢复旧 P 或继续使用旧状态来“回滚”，因为其内部一致性此时未被证明。

### 13.3 Reset 状态机与失败语义

最小状态机：

- TRACKING：当前 epoch 已初始化且输出有效。
- RESETTING：barrier 已建立，输入/发布关闭，正在构造/提交 reset context。
- WAITING_FOR_INITIALIZATION：reset commit 完成，x/P/context 属于新 epoch，但新数据初始化尚未通过；输出仍关闭。
- FAULTED：reset 中任一步失败、超时、校验失败或无法确认状态；输出永久关闭，直到显式执行受控 recovery/reinitialize。

合法主路径：TRACKING → RESETTING → WAITING_FOR_INITIALIZATION → TRACKING。任何 RESETTING 失败都进入 FAULTED，不得返回旧 TRACKING。重复 reset 在 RESETTING / FAULTED 中应被拒绝或按明确的 generation-fenced restart policy 处理；不得并发执行两个 reset。WAITING_FOR_INITIALIZATION 中再次 reset 可以开始新的 generation，但必须先使前一 generation 的输入/初始化样本全部失效。

输出接口应携带 epoch/generation 或在 adapter 内部严格过滤旧 epoch；若 ROS 消息本身不承载 generation，则发布端必须在同一 barrier/单线程 executor 内确保旧回调不会越过 reset 边界。

### 13.4 可执行测试矩阵（实现 adapter 后的强制 Gate）

测试 harness 必须是纯逻辑、无 ROS graph、无传感器、无 Lite3 SDK、无运动命令依赖；使用 fake filter / fake IMU processor / fake map context 和确定性输入。对 input 与 output 两种状态模型分别执行，不可只测一种。

| ID | 场景 | 注入/断言 |
|---|---|---|
| RST-01 | 完整状态清零/重建 | 将每个 state 分量设为不同非零哨兵值（含 pos、SO3、LiDAR-IMU extrinsic、vel、omg/acc、gravity、bg、ba）；reset 后检查所有字段与 fresh-state policy 一致 |
| RST-02 | 完整 P 重建 | 将 P 每个对角与可用交叉项设为非零哨兵值；reset 后逐元素检查与对应 input/output prior 一致，维度正确、finite、symmetric、PSD |
| RST-03 | x/P 一致性 | 旧 x 与旧 P 均非零；检查 reset 后不可能出现旧 x + 新 P、新 x + 旧 P，且新 epoch 不可在 commit 前输出 |
| RST-04 | 提交步骤故障注入 | 在 change_x 前/后、change_P 前/后、IMU reset、queue clear、map reset、epoch commit 每个边界注入失败；每次都必须进入 FAULTED 且输出为零 |
| RST-05 | 并发/排队旧数据 | reset barrier 前排队的 IMU/LiDAR/callback 在新 epoch 被丢弃；reset 与 publish/input 竞争时无半状态可见 |
| RST-06 | 重复与并发 reset | 连续 reset、同时触发 reset、reset 期间再次请求；只允许一个提交者，generation 单调且无旧 generation 泄漏 |
| RST-07 | 首帧初始化 | reset 后在 initialization Gate 通过前不发布；Gate 通过后只用新 epoch 样本初始化，并验证必要 gravity/bias/extrinsic policy |
| RST-08 | 模式切换 | use_imu_as_input=false/true 分别 reset；模式切换后非活动 filter 不得复用旧状态，维度/状态字段/P prior 必须匹配目标模式 |
| RST-09 | 时间与缓存清理 | IMU input_in、时间游标、同步缓存、scan queue、点云队列、map、初始化窗口全部清空；旧时间戳/旧 generation 数据被拒绝 |
| RST-10 | Reset 后健康检查 | 注入 NaN/Inf、非对称/非 PSD prior、错误维度、非法参数；在提交前拒绝或进入 FAULTED，不得开启输出 |
| RST-11 | 失败后恢复 | FAULTED 不能直接恢复 TRACKING；只有完整重新构造新 epoch、校验并重新初始化才恢复 |
| RST-12 | 两种状态模型回归 | input 24D 与 output 30D 的字段映射、P 维度、默认/标定字段策略均逐项断言，避免只覆盖默认 output 模式 |

测试需报告每个 case 的模式、epoch、注入点、旧/新 x/P 摘要、输出计数和失败原因；禁止仅用“函数返回 true”作为原子性证据。

### 13.5 当前仓库测试基础与实现边界

- 当前 navigation/ubx_rtcm_stream 是独立 C++17/CMake/CTest 工程，已具备 fake transport、生命周期状态机、并发竞争和故障边界测试模式；它可作为测试组织方式参考，但不应把定位 reset 代码塞入 GNSS transport 库。
- src/robodog_gnss_transport 使用 ament_cmake_gtest；GNSS quality/time 包有 pytest 测试目录。这说明仓库有 CTest、GTest 与 pytest 的既有测试经验。
- 目前树中没有 Point-LIO estimator adapter、ESEKF 类型封装或 localization reset implementation；现阶段不能写出会真实调用 change_x/change_P 的集成测试，也不能把 fake filter 测试误称为 Point-LIO regression test。
- 推荐在未来受控 adapter package 中把状态重建/epoch 状态机做成独立 C++17 纯逻辑单元，使用 fake filter seam + CTest/GTest 验证 RST-01..RST-12；Point-LIO 类型映射另设 compile-time/contract tests；固定 upstream integration test 仅在隔离、固定 pin 的 disposable workspace 中运行。
- 本轮只完成契约与测试设计；没有新增测试代码、没有执行 build/CTest/pytest、没有修改固定 Point-LIO 源码、没有启动 ROS/传感器/运动控制。测试 Gate 状态为 **未实现 / 未运行**。

### 13.6 后续顺序与准入 Gate

1. 在受控 adapter 实现前先冻结 fresh-state policy：哪些状态回默认、哪些标定参数从可信配置重载、哪些必须重新初始化；分别明确 input/output 模式。
2. 定义可注入的 filter seam（reset_state、reset_covariance、readback、generation）与 ancillary context reset seam；实现 reset coordinator 和故障注入。
3. 先通过 RST-01..RST-12 的纯逻辑测试，再在固定 Point-LIO pin 的隔离工作区做编译/集成测试；任何失败保持输出关闭。
4. 完成 reset 之后，再推进 SO(3) covariance tangent reset Jacobian 推导/数值测试；随后 covariance health checks 与噪声一致性工作。
5. 在 reset Gate 通过前，不发布可信 Odometry covariance，不接 robot_localization/Nav2，不启动 MID-360/Lite3 设备链，不发布运动指令。
