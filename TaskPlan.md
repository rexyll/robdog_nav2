# RobDog 完整导航模块项目总任务计划（唯一进度台账）

- 文档版本：v0.3.674
- 更新日期：2026-12-31

## verify26 associated-sample overlay anchor mismatch and regression triage（2026-12-31 / v0.3.674）

- 用户在全新 `livox_driver2_associated_publishers_verify26_20261231` 使用 pinned Driver HEAD `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。Overlay 1–8 已执行；9 个 overlay 的 Python `py_compile` 通过，overlay 1–8 输出显示应用成功；ROS2 staging 已按前序流程完成。
- Overlay 9 首次与重复应用均失败，错误为 `exported wrapper publisher test bridge declarations` 的 `lddc.h` 锚点期望 1 个、实际 0 个。检查确认 overlay 6 已将 bridge 的参数行格式化为 4 空格缩进，而 overlay 9 锚点错误要求 6 空格。失败发生在 lddc.h 已部分写入 wrapper aliases、声明和 handle-keyed maps 之后；未写入 lddc.cpp wrapper publisher marker/方法、CMake v2 GTest registration。
- 已修正 overlay 9 bridge declaration anchor，按 overlay 6 实际生成的 4 空格缩进匹配；修正已提交到 `nav`。尚待全新 verify27 首次/重复应用确认。verify26 已被 overlay9 部分修改，必须保留作故障证据，不得继续当作干净 overlay9/build 验证目录。
- verify26 Jazzy Release build 返回 `DRIVER_RELEASE_BUILD_RC=0`，三个 v2 ROSIDL wrapper 类型均生成/安装；但由于 overlay9 未完成，构建没有包含 v2 publisher methods 或 associated-sample GTest。CTest discovery 只有 10 项，未注册 `livox_ros_associated_sample_publishers_test`；按该名称执行显示 `No tests were found`，不能记作通过。
- v1 `livox_ros_association_publishers_test` 在第一个 PointCloud2 test 以 signal 11 / return code -11 退出；verify25 的同项曾通过。当前未有 backtrace 或 clean `LD_LIBRARY_PATH` 的重跑结果，根因未确定，不能归类为确定的代码回归或环境问题。下一步用 verify26 已构建二进制先执行隔离库路径下的 `ldd -r` 与 v1 CTest；若仍崩溃，再用 GDB 收集 backtrace。no-device SIGINT CTest 仍 1/1 PASS；CRLF-aware `git diff --check` 返回 0。
- 下一轮新建 verify27，从 pinned Driver HEAD 开始完整应用 overlays 1–9；验证 overlay9 首次/重复 rc=0、v2 marker/发布调用/CTest registration 唯一存在、Release build、v2 四项 GTests、v1 回归测试和 no-device SIGINT。不得复用 verify26。安全边界不变：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不连接真实 MID-360、不发设备控制命令、不启动 Nav2 motion；x86_64 VM 结果不替代 ARM64/Orin/真实硬件验证。


## Driver atomic associated-sample publisher overlay implementation staged（2026-12-31 / v0.3.673）

- 新增 `tests/test_livox_ros_associated_sample_publishers.cpp`，独立覆盖 AssociatedPointCloud2 / AssociatedCustomMsg / AssociatedImu 单消息发布、嵌入 association 的字段和 Header 一致性、原始 data payload 不变，以及 multi-topic 根据 handle 路由到不同 wrapper topic。PointCloud2 case 还覆盖零 handle、零 sequence、handle mismatch、admission=true 的 fail-closed 拒绝；CustomMsg / IMU case 覆盖 admission=true 拒绝。
- 新增固定 pin overlay `tools/apply_driver_associated_sample_publishers_overlay.py`，要求 v2 ROSIDL interface overlay 已应用；为三个类型各加发布者，单 topic 模式分别使用 `/livox/associated_custom`、`/livox/associated_pointcloud2`、`/livox/associated_imu`，multi-topic 模式按 sample handle 派生 IP suffix 并以 handle 为 map key 缓存 publisher。现有标准 data topics 与 v1 companion topics 保留。
- 三条现有发布路径在同一个 queue-dequeued data object 上复制构造 wrapper；wrapper association Header 从同一 data Header 复制，不进行时间戳 join 或二次 ingress capture。发布前复用现有 `ValidateSampleAssociation`，并新增 expected handle 非零检查；生产 `sample_admission_allowed` 仍必须 false。
- **本次只有仓库实现提交，尚未在 VM 应用 overlay9、尚未编译或运行新增 GTests。** 当前脚本/代码不应记录为已经通过。下一步在全新 verify26 中应用 overlays 1–8 后应用 overlay9，检查首次/重复应用、diff check、Jazzy Release build、新增 associated-sample GTest，以及 v1 publisher / no-device SIGINT 回归。
- 安全边界保持不变：不连接 MID-360、不发送设备控制命令、不准入传感器样本、不打开 Point-LIO OutputGate、不自动 reset/re-arm、不启动 Nav2 motion。当前为 x86_64 VM 软件合成验证，不代表 ARM64/Orin/真实硬件。


## Associated-sample ROSIDL v2 interfaces staged（2026-12-31 / v0.3.672）

- 新增三个 wrapper message source：`navigation/livox_session_probe/ros2_msgs/AssociatedCustomMsg.msg`、`AssociatedPointCloud2.msg`、`AssociatedImu.msg`。每个消息把原始 payload 与同一个 `SampleAssociation` 放在单个 ROS/DDS 样本内；PointCloud2/IMU 使用 sensor_msgs payload，CustomMsg 使用 Driver 包内类型。
- 新增固定 Driver pin overlay `tools/apply_driver_associated_sample_interfaces_overlay.py`。要求先完成现有 overlay 1–7，确认 v1 `SampleAssociation.msg` 存在；将三个 wrapper 消息复制到 Driver `msg/`，注册到 `rosidl_generate_interfaces`，声明 sensor_msgs interface dependency，并加入生成头文件 include。脚本对 pin、锚点唯一性、重复运行、冲突文件和 `git diff --check` 做 fail-closed 检查。
- 当前只完成 ROSIDL interface source 与 overlay 脚本提交；**尚未在 VM 应用、尚未 ROSIDL build，也尚未添加 wrapper publishers / GTests / Point-LIO subscriptions**。因此不能声称 v2 transport 已经可用。下一步在全新 verify workspace 应用 overlay 1–7 后应用此 interface overlay，先做 py_compile、首次/重复应用检查和 Jazzy Release build，检查三个生成类型；通过后再做三条 publisher path 和 synthetic GTest。
- 消息接口使用 package-local `CustomMsg` 与 `SampleAssociation` 字段类型；sensor_msgs 外部类型显式声明依赖。若 ROSIDL generator 对 package-local field resolution 或生成 namespace 报错，应停止 publisher 层工作，先修复接口层，不得用手工生成头文件或绕开 rosidl。
- 安全边界保持不变：`sample_admission_allowed=false`、Point-LIO OutputGate Closed、不自动 reset/re-arm、不连接 MID-360、不发送设备控制命令、不启动 Nav2 motion；本阶段没有任何设备交互或硬件验证。


## Associated-sample ROS contract v2 定义（2026-12-31 / v0.3.671）

- 新增 `navigation/livox_session_probe/ASSOCIATED_SAMPLE_ROS_CONTRACT_V2.md`，提交 `a190726578d1b4d0fd8aea1c863da13a66c78d96`。该文档明确 supersede Point-LIO 对 v1 两个独立 DDS topic 做 join 的方案；v1 companion topics 保留作兼容/诊断，但 Point-LIO 不得订阅 legacy data + companion 进行时间戳或 FIFO 配对。
- 规定三个 wrapper interface：`AssociatedCustomMsg`（CustomMsg + SampleAssociation）、`AssociatedPointCloud2`（PointCloud2 + SampleAssociation）、`AssociatedImu`（sensor_msgs/Imu + SampleAssociation）。每个 wrapper 是单一 ROS/DDS 样本，data 与 association 同一不可拆分 payload；既有数据 topic 名称/类型继续兼容。
- wrapper publisher 必须复用同一队列项的确切 data message 和 immutable association，并检查 handle、sequence、metadata state consistency、Header stamp/frame 完全一致及 `sample_admission_allowed` 不得为 true。Point-LIO 必须在 LiDAR preprocessing / IMU enqueue 之前重复验证，并跨 LiDAR/IMU stream 检查重复 `(handle, ingress_sequence)`。
- 由于两个 wrapper topic 仍可能被 DDS 分别延迟/重排，消费者不能要求跨 topic 到达严格单调；协议要求 bounded per-handle replay window，拒绝重复及窗口外 stale sequence，不做时间配对。sequence、handle、metadata generation、serial、powerup_count、timestamp 均不是可信 session epoch。
- 这是协议设计提交，尚未添加 ROSIDL interfaces、Driver wrapper publishers、Point-LIO subscriptions/patch 0011、构建或运行测试。下一步按文档第 Required implementation and verification order，从 Driver ROS2 overlay 的三个 wrapper interfaces 和 publisher path 开始；然后再做 Point-LIO patch 0011。生产 admission 仍永久 false，所有样本应被拒绝；OutputGate Closed，不自动 reset/re-arm，不连接 MID-360、不发送设备控制命令、不启动 Nav2 motion。


## verify24 Driver SIGINT pass 与 Point-LIO association ingress / output gate 审计（2026-12-30 / v0.3.670）

- **更正并 supersede v0.3.667 的“待 VM 验证”状态：** 用户 verify24 全新固定 pin Driver 工作树应用 overlay 1–7 首次/重复检查通过，ROS 2 Jazzy Release build 返回 0，生成 `livox_ros_driver2_node`，CTest discovery 找到 `livox_driver_no_device_sigint_shutdown`；该进程级测试 1/1 PASS，约 5.22 s，`NO_DEVICE_SIGINT_CTEST_RC=0`。测试以 `lidar_type=0` 启动真实 Driver ROS2 node，不调用 SDK Init/Uninit，不运行设备发现，不连接 MID-360；只能证明 x86_64 VM 的 no-device ROS node + poller/semaphore shutdown/SIGINT path。
- 用户确认 Point-LIO 源码目录 `$HOME/workspace/pointlio_patch0010_clean_20261226/src/point_lio` 存在，HEAD 为 `8c847eb`（Bind live Point-LIO filters to owner-thread facade），`git status --short` 无输出。只读审计了 `li_initialization.cpp`、`li_initialization.h`、`common_lib.h`、`laserMapping.cpp`、`robodog_point_lio_output_gate.hpp` 与 `robodog_point_lio_runtime_facade.hpp`。
- 当前 LiDAR 输入在 `livox_pcl_cbk(CustomMsg)` 中先进行预处理，再经 `enqueue_lidar_frame()` 写入 `lidar_buffer`；IMU 输入在 `imu_cbk(sensor_msgs/Imu)` 中复制消息、调整时间戳后直接进入 `imu_deque`。AVIA 订阅仍为 `livox_ros_driver2::msg::CustomMsg`，其他 LiDAR 类型为 `sensor_msgs::msg::PointCloud2`，IMU 为标准 `sensor_msgs::msg::Imu`。现有 Point-LIO 未订阅 `livox/lidar_association` / `livox/imu_association`，未发现 `SampleAssociation` 或 `sample_admission_allowed` 消费代码；`LidarFrame` 与 IMU queue item 也未携带 association。故当前 `sample_admission_allowed=false` **尚未在 Point-LIO ingress 执行拒绝**：原始 data topic 的回调仍会处理/入队；OutputGate 关闭只抑制 ROS 输出，不等于输入门已接通。
- `mtx_buffer` 在相关头文件中声明，但此次检查覆盖的 LiDAR enqueue、IMU enqueue、`sync_packages()` 及 estimator-loop 出队路径没有使用锁。经 ROS 2 Jazzy `rclcpp` 实现核对，`MultiThreadedExecutor` 只覆写 `spin()`；此源码只从 estimator 主循环调用继承的 `spin_some()`，后者在调用线程同步执行 ready work。因此当前 callback enqueue 与之后的 estimator dequeue/processing 按现有控制流串行；没有证据表明当前存在这些队列的并发数据竞争。若改为后台 `spin()`、独立 executor 或异步 worker，必须重新设计全队列同步与 reset barrier；显式采用 `SingleThreadedExecutor` 可使 owner-thread 约束更清楚。
- OutputGate 构造时为 `Closed`；本轮全源码检索只发现 `open_after_quality_gate()` 的类内定义，没有任何实际调用点。live process 中只看到 `fault()`，没有 `Enabled` 转换。已接线的 init/world/body cloud、odometry、TF 和 path 发布函数均由 Gate 阻止，因此当前进程不会输出定位 ROS 消息；这是 fail-closed，但并非已实现的 quality-gate enable path。不得为恢复输出而增加临时 open 调用。
- **发现 Driver ROS contract 的消费者 join-key 缺口：** `SampleAssociation.msg` 单独携带 `handle` 和 `ingress_sequence`，而固定 Driver 的 `CustomMsg.msg` 只有 Header、timebase、point_num、lidar_id、points；Point-LIO IMU 类型为标准 `sensor_msgs/Imu`。二者 data payload 均没有 `ingress_sequence`，IMU 也没有 SDK handle。虽 companion Header 与 data Header 精确相同，但当前 ROS contract 明确规定时间戳不能作为 join key，且 data/companion 是非原子 DDS 双发布。因此 Point-LIO 只增加两个 companion subscriptions，仍不能在所有重复 Header / 丢失 / 延迟情况下严格验证 `(handle, ingress_sequence)` 一一配对。不得用时间戳近似同步或只靠两个 topic 的 FIFO 假设来伪造该保证。
- 下一阶段先修正端到端 ROS data contract，再编写 Point-LIO patch 0011：优先新增单一 DDS 样本封装消息（例如 `AssociatedCustomMsg` 与 `AssociatedImu`，内含原始 payload + 完整 association/key），驱动同时保留既有标准数据 topic 供兼容订阅者使用，另在一个 wrapper topic 中发布不可拆分的 data+association pair；Point-LIO 只订阅 wrapper topic，并在预处理/入队之前检查 handle、sequence 非零及唯一性、metadata 状态、Header 一致、`sample_admission_allowed`。若消息结构/兼容策略需要变化，先在契约文档中明确，再同步 driver overlay 与 Point-LIO patch，不得先实现时间戳 join。
- Point-LIO 新 ingress consumer 应把通过校验的 association 与 `LidarFrame` / IMU queue item 一起保留，拒绝缺失、无效、重复 key、错流/错 handle、Header mismatch、`sample_admission_allowed=false`；异常应保持输入与输出关闭且不得自动 reset/re-arm。metadata parser 的 `metadata_validated` 不能冒充传感器 reboot/session epoch；目前 admission flag 仍必须保持 false，故生产数据不会被准入。
- 当前结果均为源码审计/协议设计发现；没有对该 Point-LIO 外部 checkout 做修改、构建或运行时测试，没有真实 MID-360 数据、ARM64/Orin 或 Lite3 证据。不连接设备、不发送设备控制命令、不启动 Nav2 motion；OutputGate 继续 Closed。

## Livox Driver 无设备 SIGINT 生命周期集成测试已实现，待 VM 验证（2026-12-30 / v0.3.667）

- 在 `navigation/livox_session_probe/tests/test_driver_no_device_sigint.py` 新增真实 ROS 2 Driver 可执行文件的进程级测试 harness。测试写入最小配置 `{"lidar_summary_info":{"lidar_type":0}}`，直接启动构建生成的 `livox_ros_driver2_node`，等待 `Init lds lidar success!` 启动标记，再等待 4.5 秒（覆盖 Driver poller 的 3 秒初始延迟），确认进程仍存活后发送 SIGINT；要求 12 秒内退出且返回码为 0，并检查异常终止/崩溃标记。
- harness 将 ROS_DOMAIN_ID 限定到测试进程独立的高位区间，并设置 localhost-only；测试不传入真实设备配置。根据固定 Driver pin 的 `ParseSummaryInfo()` / `InitLivoxLidar()` 分支，`lidar_type=0` 会跳过 `LivoxLidarSdkInit()` 和设备发现，因此该测试只覆盖实际 DriverNode、两个 poller 线程、关闭 semaphore 唤醒及节点销毁路径，不覆盖 SDK Init/Uninit 或设备网络行为。
- 新增固定 pin overlay `tools/apply_driver_no_device_sigint_overlay.py`：要求 Driver HEAD 精确为 `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，将 harness 复制到 Driver `test/`，并在 ROS 2 component executable 注册之后注册 CTest `livox_driver_no_device_sigint_shutdown`，调用生成的真实 executable target，CTest timeout 35 秒。overlay 支持重复应用，并执行 py_compile 与 diff --check。
- 为避免进程输出重定向到文件时日志缓冲延迟 startup marker 可见性，harness 将 `RCUTILS_LOGGING_BUFFERED_STREAM` 明确设为 `0`；修正提交 `7e653975ae81ef10ec6942164f93c3d05ea26e5d`。
- GitHub nav 提交：harness `32e45fe8f9c3ceedaf958a2465aace462ef795c0`；overlay 初版 `9397ef23dcdbb5131887d5ce732ace46ce1f39cf`；随后修复 overlay 重复应用分支 `40bbc02688b094b095f0b65a205e8764219b8745`。当前仅完成仓库源码提交；尚无用户 VM overlay 应用、Driver CMake configure/build、CTest 注册或实际 SIGINT 运行证据。
- 下一步在全新 Driver verify workspace 按顺序应用 overlay 1–7（含已有 association/multi-topic、shutdown、lifecycle diagnostics overlays），确认 overlay7 首次/重复运行均成功，确认 CMake 只注册一个目标；随后用 ROS 2 Jazzy + SDK prefix 做 Release build，检查生成 executable 和 CTest 项，再单独运行该 SIGINT CTest。若测试失败，保留完整 log，不要连接真实 MID-360。
- 本测试的成功结果最多证明 x86_64 VM 上固定 Driver 构建的无设备节点启动/终止路径；不能称为 SDK Init/Uninit lifecycle pass，也不覆盖真实 SDK callback drain、设备 discovery callback、传感器热插拔或 ARM64/Orin。Point-LIO `sample_admission_allowed=false`、OutputGate Closed，不自动 reset/re-arm；不发送设备控制命令、不启动 Nav2 motion。


## verify23 multi-topic association publisher overlay/build/GTest pass（2026-12-30 / v0.3.666）

- 用户快进至最新 `nav` HEAD `b3d2c8b49`。在既有 verify23（仅用于收敛此前 Overlay6 部分失败状态）中，Overlay6 Python syntax 通过，首次与重复应用均返回 `RC=0`。脚本对测试源执行 ament_uncrustify 时首次报告格式差异并自动重写；重复运行仍报告差异后再次规范化，最终均输出 No code style divergence / No problems found，说明 overlay 可重复收敛。
- 用户检查确认四个 `LddcRosPublishTestAccess` getter declarations/definitions 均显式接收 `uint32_t device_handle`；两个 association publisher 函数体分别使用 `IpNumToString(device_handle)` 生成 per-device lidar/IMU companion topic；两个 overlay marker 各出现一次；CRLF-aware `git diff --check` 返回 0。
- ROS 2 Jazzy Release build 成功（`DRIVER_RELEASE_BUILD_RC=0`）。`ldd -r` 使用隔离 BUILD/INSTALL/SDK/ROS library path 后返回 0，没有 unresolved symbol。测试程序列出四个 GoogleTest case：PointCloud2 paired publish/reject invalid、CustomMsg paired publish/reject invalid、IMU queue pair preservation/reject invalid、MultiTopic publishers isolated per device。定向 CTest `livox_ros_association_publishers_test` 通过（1/1，约 1.03 s）。
- 因此，verify23 已验证 Overlay6 首次/重复应用、当前源码的 ROS2 Jazzy x86_64 Release 编译、动态链接，以及四类合成 publisher-path 行为；多设备 topic 隔离已获得 synthetic GTest 证据。没有连接真实 MID-360，也没有运行设备 discovery、设备控制或 Nav2 motion。
- 此前 overlay6 declaration validator 对跨行 C++ 声明的匹配存在空白/换行敏感问题，已在 nav 修正为容忍换行的声明检查；最新 Overlay6 的两次成功运行覆盖了该修正。此次 Overlay6 对测试源的 uncrustify 收敛输出不应与上游全量 lint baseline 混为一谈。
- 下一阶段按既定计划推进 Driver 无设备 Init/Uninit 与 SIGINT clean-shutdown 验证。优先设计独立、可重复的 synthetic lifecycle tests：不需要 Lds/真实传感器；明确 SDK init/uninit 的单线程调用约束；覆盖正常 shutdown、重复/异常退出、SIGINT 路径及 callback drain/quiesce。先做源码/测试设计审查，再提供用户全新 verify workspace 的验证步骤。不得仅凭当前 publisher-path GTest 推断 Driver lifecycle 已安全。
- 安全边界不变：`sample_admission_allowed=false`、Point-LIO OutputGate Closed、不自动 reset/re-arm、不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不替代 ARM64/Orin/真实硬件验证。

- 当前工作分支：`nav`（本专项仅在 nav 推进；不创建分支、不合并 main）
- 仓库：https://github.com/rexyll/robdog_nav2
- 项目目标：以四足机器人为载体，研究、设计并最终集成完整的 ROS 2 导航模块，覆盖任务管理、传感器接入与时间同步、定位/状态估计/SLAM、环境感知、地图与地形表达、可通行性、全局/局部规划、动态避障、Nav2（仅为其中一个子系统）、四足运动接口、独立安全、运行时部署、监控和分层验证。
- **本体技术预选：DEEP Robotics Lite3 Venture**（未采购，待供应商确认）。
- **传感器预选：Livox MID-360；2 × e-con Systems See3CAM_50CUG_CXXCC_BX_H01R1（Color，无镜头）；ArduSimple simpleRTK2B Budget / u-blox ZED-F9P。**
- **机载计算预选：NVIDIA Jetson AGX Orin Developer Kit。**
- 当前专项阶段：**整体导航系统设计、代码实现与分层验证（仅 nav 分支）**。N0 架构基线已完成；N1 保留为按实现需要关闭接口问题的持续工作，不再要求先完成全部源码审计才进入实现。当前首要目标是形成可构建、可启动、可测试的最小导航闭环；硬件采购与真机适配仍受阶段 A 的供应商/安全 Gate 约束。
- 当前状态：**工作重心已从 Linux 内核专项审计转向完整导航系统的设计、代码实现和分层验证**。已完成 `nav` 分支代码资产首轮盘点：原先源码审查确认 5 个 ROS 2 包集中在 GNSS 与 Lite3 mock/只读监测；用户 VM 实际 `colcon list` 后发现 7 个可识别构建单元，其中新增 description/bringup 两个 ROS 2 包，另有 `navigation/ubx_rtcm_stream` 独立 CMake 工程（需纳入统一构建/测试，但不应误称为 ROS 2 节点包）。系统骨架正在建立，后续按 VM 实际发现结果校正资产清单。VM 结果只证明对应 VM 环境中的软件行为，不作为 ARM64、真实传感器、Lite3 运动性能或真机安全的替代证据。




## verify23 multi-topic overlay anchor failure, partial header mutation, and scoped-anchor correction（2026-12-30 / v0.3.664）

- 用户在全新 livox_driver2_m1_ros_assoc_verify23_20261230 中确认固定 Driver pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49。Python syntax、overlay 1–5 首次/重复应用、ROS2 staging 与 CRLF-aware git diff --check 均通过。
- 第六层 multi-topic overlay 首次与重复应用均失败：脚本对 src/lddc.cpp 中 std::string ip_string = IpNumToString(lds_->lidars_[index].handle); 使用全文件 count=2，实际命中 3 次。脚本此前已先修改 src/lddc.h 的 handle-explicit bridge declarations，随后在此 anchor 检查失败，留下部分修改的 verify23 工作树；不能将该目录视为 overlay6 成功或完整构建验证。
- 用户随后继续执行 build，编译器报告 LddcRosPublishTestAccess 四个 publisher getter 的定义仍为 (Lddc&, uint8_t)，而头文件声明已变成 (Lddc&, uint8_t, uint32_t)。该错误是 overlay6 部分应用造成的 declaration/definition mismatch；构建失败后 install setup 文件与测试可执行文件不存在，随后的 source install/setup.bash、ldd 与 CTest Not Run 均为构建未完成的连带结果，不是独立运行时故障。DRIVER_RELEASE_BUILD_RC=2；没有 GTest 执行证据。
- 已修正 apply_driver_multi_topic_association_overlay.py：新增 edit_function()，将设备 handle 来源替换限定在 GetCurrentLidarAssociationPublisher() 与 GetCurrentImuAssociationPublisher() 各自函数体，避免误命中同文件的第三处同形代码；该 helper 先检查函数签名唯一性、函数体结束位置与函数体内 anchor 唯一性。提交 b89c64278fb0da794df5cd69c8eff868ee60ecc2；随后修正 helper 的换行边界字符串，使其实际查找函数末尾换行-右花括号-换行，提交 c1d85abc5db1949611eb944a86eb4886a18671fd。
- **上述 overlay6 修复尚未由用户 VM py_compile、verify23 重跑、Release build 或 GTest 验证。** 下一步先快进 nav，在现有 verify23（仅用于修复刚才失败的 overlay6 步骤）运行更新后的 overlay6；要求首次/重复均 rc=0，四个 bridge getter declarations/definitions 参数一致，marker 唯一、IpNumToString(device_handle) 分别位于两个 association publisher 函数内，且 CRLF-aware diff check 通过。若无法确认该部分工作树已被脚本完整收敛，则停止并改用全新 verify24。
- overlay6 完成后再运行增量 Release build；只有 build rc=0、测试二进制存在、清洁 LD_LIBRARY_PATH 下 ldd -r 通过后，才运行 publisher GTest。预期四个用例，但不得预先将其记录为通过。继续保持 sample_admission_allowed=false、Point-LIO OutputGate Closed，不自动 reset/re-arm，不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion；x86_64 VM 证据不替代 ARM64/Orin/真实硬件验证。

## Livox per-sample association ingress integration script prepared（2026-12-27 / v0.3.577）

- 已新增 `navigation/livox_session_probe/tools/apply_driver_sample_association_overlay.py`，用于将下一层关联传递改动应用到**全新且 HEAD 精确匹配** `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的独立 driver verify clone。脚本拒绝错误 pin；不触碰两个既有 driver checkout。
- 脚本把现有 parser/metadata registry/sample-association core 复制到 driver，并在 ROS2 编译目标加入对应 sources/includes；增加 registry Unknown handle observation；在 point-cloud 与 IMU ingress 共享同一个 per-driver tracker 捕获关联记录；分别通过 StoragePacket point queue 和 ImuData IMU queue 保存、复制关联记录；最后执行 `git diff --check`。
- 关联记录中的 Unknown/QueryPending/Faulted 只用于诊断，sequence 仅为 per-handle process-local ingress order，不是设备 reboot epoch，也不能 fence delayed UDP/DDS。脚本不接入 SDK internal-info query callback，不发布 ROS companion topic，`sample_admission_allowed` 保持 false；Point-LIO OutputGate 继续 Closed。
- **脚本尚未在用户 VM 执行，代码应用、编译和测试均待验证。** 先前完整 driver build 只验证旧 queue/shutdown/queued-identity overlay，不覆盖本脚本所加关联传递。
- 下一步：用户在独立 verify clone 对已应用 patch0001 的工作树先运行 `python3 -m py_compile` 和该脚本，再执行完整 ROS2 Jazzy driver build。旧 primitive harness 尚未更新 QueuePushAny 新签名，暂不能作为本层测试门禁；待同步更新 harness 后再恢复该测试。通过完整 build 后再实现 ROS companion association message 与 SDK metadata query adapter。

## Livox SDK2 callback-drain Patch 0002 lifecycle second-pass audit（2026-12-27 / v0.3.542）

- 针对固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 逐项复核 Patch 0002 与原始实现：`IOLoop::Loop()` 先执行 poll，再交换并执行 pending tasks；`RemoveDelegate()` 只是 PostTask；`IOThread::ThreadFunc()` 在每轮结束后检查 quit。Patch 0002 的实际屏障是 StopAndJoin 设置 quit 并 join worker，因此正在执行的 OnData/OnTimer callback 返回后才会 join 完成；最多约一个 50ms poll timeout 后 worker 可退出。待处理 RemoveDelegate task 在退出前的本轮 poll 返回后仍会被执行。
- **修正前一轮对 Init 失败资源泄漏的初步判断：** 固定 pin 的 Linux epoll backend 中，`PollCreate()` 唯一显式 false 路径是 `epoll_create()` 失败，此时尚未分配 pollset 或创建 wake pipe；kqueue backend 的两个 fcntl 失败路径会先 close kqueue fd 再返回 false；select/poll backend 的 PollCreate 不返回 false。因此不能仅凭 `IOThread::Uninit()` 在 `initialized_ == false` 时跳过清理，就断言当前这些 backend 存在已证实的部分资源泄漏。仍需注意 `MultipleIOBase::WakeUpInit()` 忽略 `WakeUpPipe::PipeCreate()` 与 `PollSetAdd()` 的失败结果；该问题会使 wakeup 通道退化/失效，而非本轮证明的 callback drain 失败。当前 Poll timeout 为 50ms，PostTask 仍可在下一轮 poll 后被处理。此路径没有故障注入测试。
- `DeviceManager::StopDetection()` 设置 stop flag 并 join detection thread；DetectionLidars 每轮调用 Detection 后 sleep 1s，因此 shutdown 可能等待当前轮结束及 sleep，随后才关闭 detection sockets。Patch 0002 将两个 Init overload 的 stop flag 初始化移到 detection thread 创建之前，避免新线程先读到旧 stop 状态。显式 Uninit 中 StopDetection 与 Destory 内再次 StopDetection 是串行调用，第一次 reset thread pointer 后第二次为空操作。
- `DeviceManager::Destory()` 在关闭 sockets、清空 command/data maps 与销毁 handlers 前，先对 detection/cmd/data 三个 IOThread 执行 StopAndJoin；部分 CreateIOThread/CreateChannel 失败的路径需保持指针/已创建 socket 一致。按当前源码顺序，IO thread 初始化失败时尚未创建 channels；CreateChannel 部分失败时三个 IO thread 已经成功创建。当前测试尚未覆盖这些逐阶段注入失败分支。
- `LoggerManager::handlers_` 本身没有 mutex。进一步沿固定 pin 调用路径核对：`LoggerManager::Handler()` 由 `DeviceManager::OnData()` 的 log-port 分支调用；log sockets 通过 `CreateCmdSocketAndAddDelegate()` 注册到单一 `cmd_io_thread_`，所以 OnLoggerCreate/Stopped/Transfer 的正常 SDK 收包路径由同一个 worker 串行执行。正常显式 `LivoxLidarSdkUninit()` 在 LoggerManager::Destory 前已 join 三个 IO worker，故此路径不会与这些 callback 并发访问 handlers_。因此目前没有证据证明正常 API Uninit 路径存在 handlers_ map 数据竞争；但若应用跳过 LivoxLidarSdkUninit()，依赖静态对象析构顺序清理，LoggerManager 可能先于 DeviceManager 的 IO worker 销毁，仍不能保证安全。调用方必须显式 Uninit。
- `ThreadBase::Join()` 仍不支持并发 Join 或 worker 自身调用 Join（self-join）；`IOThread::StopAndJoin()` 也没有并发调用序列化。当前 SDK Uninit 假设由外部控制线程单次、串行调用，不能从 SDK callback 内调用 Uninit，也不能让多个应用线程并发调用 Uninit。该 API 使用前置条件应写入 patch README/SDK wrapper contract，并由调用方遵守；当前合成测试只覆盖顺序重复 StopAndJoin。
- `livox_sdk_io_thread_shutdown_test` 的 50ms observation 是时序回归检查，不是形式证明：stopper 线程在调用 StopAndJoin 前发出 started 通知，理论上可能在通知后被调度器暂停，测试主线程观察到 stop_done=false 后释放 callback。因此测试能提供实际回归信号，但不能单独证明每次调度下 join 已进入阻塞状态。
- 当前第二轮审计没有证明必须立即改写 `initialized_` 清理逻辑或给 `handlers_` 加全局锁；避免为了消除表面风险而引入更大改动。仍需补充的高价值验证是：可控故障注入覆盖 epoll/wake pipe/channel 创建失败和各 IO worker 分阶段创建失败；调用约束文档；更确定性的 callback-drain 测试；Linux TSan（SDK 和测试目标均启用）以及真实设备停止数据流压力测试。
- 验证边界：verify8 Release 与 Debug ASan/UBSan 均已完整构建，3 项 CTest 每项重复 20 次通过；尚无 TSan、故障注入、真实 MID-360、Windows 或 ARM64/Orin 证据。此补丁仅能作为 x86 Linux SDK callback-drain 候选。Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 callback-drain verify8 Debug ASan/UBSan verification pass（2026-12-27 / v0.3.541）

- 用户在 verify8 现有隔离工作树上确认 Patch 0002 reverse-check rc=0；Debug sanitizer 构建目录独立于 Release 构建目录。配置参数启用 AddressSanitizer 与 UndefinedBehaviorSanitizer，CMake configure rc=0。
- Debug ASan/UBSan 完整 SDK 构建成功（rc=0），包含 shared/static SDK、samples，以及三个测试可执行文件：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`。
- Debug build 根目录 `ctest -N` 正确发现 3 项测试。随后 `ctest --output-on-failure --repeat until-fail:20` **3/3 测试全部通过，每项重复 20 次，共 60 次成功执行**；总耗时约 3.28 秒，CTest rc=0。日志未出现 ASan、LeakSanitizer 或 UBSan 报告。
- 结合上一轮 verify8 Release 证据：固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，Patch 0001 + Patch 0002 应用后的 Release 完整构建成功，三项 CTest 各重复 20 次通过；当前又完成独立 Debug ASan/UBSan 完整构建与 60 次测试通过。补丁 reverse-check 和 `git diff --check` 均通过。
- 证据范围仍是 x86-64 VM 上的 SDK 编译和合成测试。IO-thread shutdown 测试使用 socketpair 模拟阻塞 `OnData()` callback，证明该单一测试场景中 `StopAndJoin()` 等待当前 callback 返回；不证明所有 SDK callback、所有 IO/backend、外部 API 与 Uninit 并发、初始化故障回滚或 Windows 行为无竞态。尚无 TSan、真实 MID-360 UDP/设备关机循环、Orin/ARM64 或 Windows 验证。
- 先前源码审计保留的风险仍有效：`powerup_cnt` 固件跨重启语义未获厂商确认；metadata query/ingress association 不是可信设备 epoch；SDK response callback 生命周期虽已做 size-aware deep-copy 设计，但真实设备路径未验证。不得将本次 shutdown 合成测试扩展解释为设备 session 可信或传感器样本可 admission。
- 下一步：审阅 Patch 0002 的完整生命周期/失败初始化路径，重点核对 IOThread/IOLoop 部分初始化失败清理、DeviceManager 多次 StopDetection/Destroy、LoggerManager callback 与 handler map 的线程所有权；随后在可用时增加 TSan 与初始化故障注入。Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox per-sample metadata association core added（2026-12-26 / v0.3.517）

- 在 `navigation/livox_session_probe` 新增 `SampleAssociationTracker`：在 driver 的点云/IMU ingress storage callback 分别调用 `capture(handle, out)`，把同一 per-handle registry 的 metadata request generation、状态、SN、powerup counter、time-sync type 复制进各自样本关联记录，并分配 process-local 单调 ingress sequence。
- 新增测试覆盖点云/IMU 两种样本捕获同一 metadata generation/字段、未知 handle 拒绝、query fault 状态传播，以及 8 线程共 2000 次 capture 的 sequence 唯一性/连续性。CMake 新增第三个 CTest target，并显式链接 `Threads::Threads`。
- 重要语义边界：ingress sequence 只表示本 driver 进程内该 handle 的 callback/storage 次序；query generation 只关联异步查询。两者均不是设备 reboot epoch/session ID，不能识别 delayed UDP/DDS stale sample；metadata validated 仍不授权 admission，`sample_admission_allowed=false`。Point-LIO OutputGate 不变，继续 Closed。
- 当前新增代码尚未由用户 VM 构建或测试。此前 parser/registry 的 2/2 normal 与 2/2 ASan/UBSan 证据不覆盖本次新增文件。
- 下一步：先在独立普通与 ASan/UBSan build dir 验证三个测试目标；通过后，才将该关联记录嵌入固定 driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的 `ImuData` 与 `StoragePacket`，并在 ROS2 点云/IMU envelope 中分别暴露同样的 association fields。driver patch 必须保留旧 ROS message/API 兼容路径，避免把 ROS1 构建无意破坏；还需设计明确的 ingress flush/quiesce 屏障，不能用本 tracker 伪造 session trust。

## Livox metadata registry VM build + ASan/UBSan verification pass（2026-12-26 / v0.3.516）

- 用户已将 `nav` 快进至 `9687b5612664f96c59e17d3535db7bb148ba0a30`，确认修复后的 `navigation/livox_session_probe/CMakeLists.txt` 配置成功，registry source 正确加入独立静态库，两个 CTest target 均注册。
- 普通独立构建：CMake configure `0`、build `0`；`livox_internal_info_parser_tests` 与 `livox_device_metadata_registry_tests` **2/2 PASS**。
- 独立 ASan/UBSan 构建：configure `0`、build `0`；在 `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1` 与 `UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1` 下两个 CTest **2/2 PASS**，未见 sanitizer 报告。`ctest -N` 在两个 build dir 均确认注册 2 项测试。
- 这验证的是 x86 VM 上 ROS-independent C++17 parser/registry 合成测试；未验证真实 MID-360、真实 SDK query callback/driver 集成、固件 `powerup_cnt` 跨重启语义、数据包/IMU ingress epoch 原子性或 Point-LIO re-arm。`sample_admission_allowed` 仍固定为 false；Point-LIO OutputGate 继续 Closed。
- 下一步：实现针对固定 Livox ROS2 driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的独立 adapter/消息契约与可审阅 patch。SDK callback 必须在回调内按 size-aware API 的确切长度深拷贝 response；异步 query pending/failure/timeout 一律 fail-closed。点云与 IMU 必须携带同一明确的 metadata/session association，不能把查询 generation 或 `powerup_cnt` 当作已证明的 ingress epoch。先在全新 driver clone + patched SDK prefix 验证，不修改两个原始 driver checkout 或原始 SDK checkout；不纳入主 colcon。

## Livox per-device metadata registry and callback-owned response core（2026-12-26 / v0.3.515）

- 在 `navigation/livox_session_probe` 已有 ROS-independent TLV parser 上新增 `device_metadata_registry.hpp/.cpp`：per-handle mutex-protected state、异步 query generation、MID-360 dev_type=9 限定、discovered serial 与 response SN 精确比对、过期 completion 拒绝、查询失败/错误响应/设备 fault fail-closed。
- 新增 `copy_callback_response(ptr,size)`，限定最大 64 KiB，拒绝 null/empty/oversized response，并在 SDK callback 动态范围内复制 SDK 提供的确切 response length 到自有 vector。Registry completion 只接受 owned vector；未来 driver callback 必须先调用该 copy helper，再把 owned bytes 交给 registry。
- MetadataValidated 仅表示内部信息 response 成功解析且 SN 与 discovery info 匹配。明确将 `sample_admission_allowed` 固定为 false；query response 不构成点云/IMU ingress 原子屏障，不能证明排队/在途 UDP 样本同属新 epoch。该 registry 不提供 reset/re-arm 或 sample admission authority。
- 新增 `test_device_metadata_registry.cpp`，覆盖 callback buffer deep-copy、null/empty/oversized response、pending/validated/faulted、powerup/time 字段保存、serial mismatch、MID360s dev_type=35 拒绝、stale completion、malformed response、query timeout/failure。CMake 已把 registry source 和第二个 CTest target 接入 standalone C++17 工程；README 已记录安全边界与测试内容。
- **当前状态：仅已提交 GitHub nav 的源码/测试/文档，尚未由用户 VM 构建或运行。** 新增 registry 测试组数为 7；既有 parser 测试组数为 10。不得把源码提交描述为 compile/test pass。
- 最新连续实现提交：`ccbb8a9a10fb75abda7a32dc7b3ca346b5e862e7`、`5c74e065f00ec48d3ed3a792c11ba13bc91e977a`、`b5c9b7f636f22d690d8bfde5c4357490e207001a`、`d76f22eef2b3724b3a5cec3ed6005ea7032b872e`、`17aa726b69590fde1ec98fd892e6ff529b84b61d`、`9a728c2e8b7278bfc9c490ca015b4c4311d52869`、`b9f784de3b7f45f4d0a95360c76e7456d93898b4`、`fe0e7d548f07de1e4f0f89ea07de79611b5629c0`、`04cb73f7ea0f890da9dad69fe13486213948bf1a`（均为 `nav` 连续提交）。
- 下一步：用户先安全快进主仓库 `nav`，在 `/tmp` 独立 build dir 对 standalone parser+registry 执行 CMake build、CTest，再执行 ASan/UBSan CTest。若通过，再写固定 driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的 size-aware callback adapter/metadata topic patch；不能把当前 metadata query 误称为已建立真实 sensor stream epoch。原始 driver checkout、SDK checkout 不修改；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox ROS2 driver pinned-source audit and session propagation design（2026-12-26 / v0.3.514）

- 用户只读定位确认实际驱动仓库为官方 `https://github.com/Livox-SDK/livox_ros_driver2.git`；两个源码 checkout（`pointlio_raii_runtime_20261223_P0A6Pi/src/livox_ros_driver2` 与 `robodog_pointlio_workspace/src/livox_ros_driver2`）均为 commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，`git status --short` 均无输出。搜索结果还包含大量 build/install/log 生成目录，均不是源码基线，不得误用。用户对 SDK checkout 执行了 `git status --short`，输出为空；该条命令没有打印 SDK HEAD，因此本轮不新增 SDK HEAD 证明，仍以 Verify18 已记录的固定 pin 证据为准。
- 已通过 GitHub 固定 commit 源码审计 ROS2 driver：`src/driver_node.h/.cpp`、`src/livox_ros_driver2.cpp`、`src/lds_lidar.cpp/.h`、`src/lddc.cpp/.h`、`src/call_back/livox_lidar_callback.cpp`、`src/call_back/lidar_common_callback.cpp`、`src/lds.cpp/.h`、`src/comm/lidar_imu_data_queue.*`、`CMakeLists.txt`、`package_ROS2.xml` 与 ROS2 message definitions。
- SDK discovery callback `LivoxLidarCallback::LidarInfoChangeCallback(handle, info, client_data)` 是触发设备内部信息异步查询的自然接入点；必须先核对 `info`、已配置设备与 handle，再发起查询。设备身份/会话状态只能在查询回调成功、立即深拷贝 borrowed response bytes、TLV 完整校验后提交；异步 query pending、失败、超时、格式错误、重复 key、缺失 key、错误长度都必须保持该设备 session untrusted/closed。不能在 discovery callback 中把设备直接标为可信。
- 驱动 ROS2 的点云与 IMU 分别由独立 poll thread 分发。SDK callback 经 `LidarCommonCallback` 进入 `Lds::StoragePointData` / `StorageImuData`；点云缓存为 `StoragePacket`，IMU 缓存为 `ImuData`，二者均已有设备 handle。当前 `CustomMsg.lidar_id` 被赋值为 SDK handle，但 IMU 发布转换 `InitImuMsg()` 未把 `ImuData.handle` 带入标准 `sensor_msgs/Imu`；ROS2 IMU topic 也没有可与点云消息直接关联的显式 session id。标准消息时间戳与 frame_id 不能替代设备会话身份。
- 当前 `CustomMsg.msg` 包含 Header、timebase、point_num、lidar_id、reserved 与 points；没有 device serial、powerup counter、SDK handle 语义标记或 session generation。新增 session 元数据必须显式定义 ID/来源/可信状态/设备 handle/serial/epoch marker 与有效性边界，不能复用 `lidar_id` 或 timestamp 假装 session ID。点云与 IMU 应在 SDK 数据入队时读取同一 per-device immutable session snapshot，并通过一致的 session envelope/side-channel 发布；若只扩展点云 CustomMsg，IMU 仍需独立关联元数据。
- 驱动关闭路径源码顺序：`DriverNode::~DriverNode()` 请求 LDS 退出、设置 exit promise 并 join 两个 poll threads；随后成员析构使 `Lddc::~Lddc()` 调用 `PrepareExit()`，再到 `LdsLidar::PrepareExit()/DeInitLdsLidar()` 执行 `LivoxLidarSdkUninit()`。这是源码静态顺序，不是并发/关闭压力测试。需进一步检查 semaphore wait 是否可被 RequestExit 唤醒、SDK Uninit 对 callback drain/join 的保证，以及失败初始化路径的资源回收；在确认前不得宣称 shutdown 无竞态。
- 驱动 CMake ROS2 分支通过 `find_library(liblivox_lidar_sdk_shared.so /usr/local/lib)` 和 `find_path(livox_lidar_api.h)` 链接 SDK；ROS2 message 由 `rosidl_generate_interfaces(livox_interfaces2 ...)` 生成。SDK2 新增 size-aware API 需要对应 patched SDK headers + shared library，故 driver integration patch 必须显式检查 API availability/version，并保持 SDK2 独立可选依赖，不污染主导航 colcon 或原始 SDK checkout。
- 当前状态：完成 pinned driver source audit 与 session propagation design；尚未修改 driver repo、尚未新增 driver adapter/ROS messages、尚未集成 patched SDK API、尚未运行 driver build/CTest/ROS graph、没有 MID-360 实机。SDK2 Verify18 的 synthetic tests 与符号验证不能替代 driver integration 验证。
- 下一步：先在项目仓库 `navigation/livox_session_probe` 中实现可独立单测的 TLV parser/session-state core 和 ROS message/interface contract，再生成针对精确 driver commit 的可审阅 patch；先验证 parser/session state，随后在全新 driver clone + Verify18 SDK install prefix 上构建/测试。原始 driver 两个 checkout 与 SDK checkout保持 clean；Point-LIO OutputGate 继续 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 handler ACK dispatch tests: Verify18 Release + ASan/UBSan pass（2026-12-26 / v0.3.512）

- 用户在全新目录 `livox_sdk2_patch0001_verify18_20261226` 对固定 SDK2 v1.3.1 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 完成 fresh-clone patch 验证。Release configure/full SDK build 成功，`livox_sdk_protocol_bounds_test` 与 `livox_sdk_command_handler_ack_test` 两项 CTest **2/2 PASS**；具体修正 Verify17 的 16-bit `seq_num` fixture 为 `0x2468`，timeout fixture 使用后继序号。
- 随后在同一 fresh checkout 的独立 `build-asan` 目录完成 Debug sanitizer configure（`configure_rc=0`），两个测试目标构建成功（`build_rc=0`），并在 `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`、`UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1` 下运行 sdk_core CTest：**2/2 PASS，`ctest_rc=0`**。测试运行没有报告 AddressSanitizer、LeakSanitizer 或 UndefinedBehaviorSanitizer 错误。
- 构建日志仍有 bundled spdlog/rapidjson 与当前 GCC 的兼容性 warnings，以及 CMake minimum-version deprecation warnings；这些 warning 未阻止构建或测试。用户粘贴的命令片段在终端回显中间有截断/拼接，但最终完整出现 sanitizer CTest 的两个测试、100% pass 和 `ctest_rc=0`，因此以实际构建/测试结果为准。
- 这是固定 SDK2 v1.3.1 补丁在当前 x86 VM 上的 fresh-clone Release build、synthetic handler/protocol CTest、ASan/UBSan CTest 证据。没有真实 UDP/device ACK、MID-360 实机查询、response callback 深拷贝集成、并发/重入压力测试、`powerup_cnt` 跨重启语义或 LiDAR/IMU 同 session 绑定证据；不能据此宣称设备 session 识别或硬件行为已验证。
- Verify18 Release 符号检查已由用户实际执行：`build-release/sdk_core/liblivox_lidar_sdk_shared.so` 的 `nm -D -C` 找到公开 `QueryLivoxLidarInternalInfoWithSize` 与内部 `CommandImpl::QueryLivoxLidarInternalInfoWithSize(...)`，`shared_nm_rc=0`；`liblivox_lidar_sdk_static.a` 的 `nm -C` 同样找到公开符号和内部实现（含对象未定义引用及定义），`static_nm_rc=0`。因此 Verify18 已完成 fresh-clone patch apply/build、Release CTest 2/2、ASan/UBSan CTest 2/2、shared/static 符号检查。
- 当前证据仍限于 SDK2 v1.3.1 固定源码在 x86 VM 的构建、合成测试和符号导出；不代表 ROS driver 已集成此 API，也不代表真实 MID-360 查询、borrowed response 生命周期、TLV 解析、设备 session 或 LiDAR/IMU 同源绑定已验证。
- 下一步：从实际使用的 Livox ROS driver 源码开始审计集成边界，先确认 driver 仓库/固定 commit 与 SDK 链接方式，再设计独立的 query callback adapter：回调内立即深拷贝 response bytes，之后在拥有数据的上下文解析 TLV，并对 ret_code、param_num、每个 key/length/value 边界、重复/缺失/错误长度键执行 fail-closed 校验。不要在尚未定位并固定 driver 源码前臆造文件修改。SDK2 继续作为独立可选依赖，不加入主 colcon；Point-LIO OutputGate 继续 Closed，不 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 handler ACK 测试：修正测试序列号宽度（2026-12-26 / v0.3.508）

- 用户在全新 Verify17 checkout 上确认固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 的当前补丁可干净应用（`apply --check=0`、`apply=0`、`diff --check=0`），新增 handler 测试源文件为完整 151 行；Release 全 SDK build 成功，两个 CTest 均已注册。
- Verify17 运行结果：`livox_sdk_protocol_bounds_test` 通过；`livox_sdk_command_handler_ack_test` 失败，日志为 `Handle cmd ack failed, can not find command`，CTest 1/2。失败不是编译问题，也不是 HAP/MID360 callback 断言失败。
- 已对照 SDK2 固定 pin 的 `GeneralCommandHandler::AddCommand()` 与 `Handler()` 源码定位原因：pending command map 使用 `command.packet.seq_num` 作 key；协议 `CommPacket::seq_num` 为 16-bit，而测试使用 `uint32_t sequence = 0x13572468`，ACK 经过 `CommPort::Pack/ParseCommStream` 后序列号被截断，导致 map key 与 ACK seq 不匹配。已将测试序列号改为 16-bit 范围内的 `0x2468`，timeout case 仍使用后继序号。
- 已在 `nav` 分支更新 SDK patch 文件；该修复尚未由用户 VM 重新应用、构建或运行。下一步使用全新 Verify18 目录从同一固定 pin clone，应用最新 patch，先核对测试源码的 `sequence = 0x2468`，再执行完整 Release build 和两个 CTest。只有两项均通过后才进入 ASan/UBSan 验证。
- Verify17 的全量构建警告来自 SDK bundled spdlog/rapidjson 与当前 GCC 的兼容性提示；构建最终成功，当前失败的直接原因是测试序列号超出协议字段宽度。未连接真实 MID-360；未验证真实 UDP/设备响应；Point-LIO 输出 gate 继续保持 Closed，不开放定位/TF/路径输出或自动 re-arm。

## Livox SDK2 handler ACK 测试目标 opt-in 范围修正（2026-12-26 / v0.3.507）

- 用户在 Verify14 隔离 checkout 上确认：SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，补丁应用检查与 `git diff --check` 通过，完整 SDK 静态/动态库及 samples 构建成功；CTest 仅注册并通过 `livox_sdk_protocol_bounds_test`（1/1）。
- 关键反证：`sdk_core/tests/command_handler_ack_dispatch_test.cpp` 不存在，`sdk_core/CMakeLists.txt` 未注册 `livox_sdk_command_handler_ack_test`。因此 Verify14 使用的是用户本地较旧 patch 文件，不能作为新 handler ACK 测试的应用、编译或运行证据；不能把 1/1 描述为两项回归测试通过。Verify14 configure/build 成功只覆盖当时实际存在的旧 patch 内容。
- 已核对 GitHub `nav` 当前 patch：handler ACK 测试源文件确实已包含，但其 CMake target 原先落在 `if(LIVOX_SDK_BUILD_TESTS)` 之外，违反 opt-in 约定。已将该 target 移入同一条件块，并将选项描述改为 SDK regression tests；修正提交 `e58372cdf80f5862709a6a4b2ffaa03ad12f258f`。README 状态同步提交 `b946cf08bb5ecd3b6e4cfb1039e4388713d32935`。
- **当前验证状态：handler 测试仍未验证。** 远端 patch 已修正，但用户本地 `robdog_nav2` 工作树尚未证明包含上述提交；Verify14 也不能通过重新 configure/build 自动获得缺失的补丁文件，因为其 SDK checkout 已经应用了旧版 patch。不得在 Verify14 手工补文件或编辑 SDK 源码来伪造当前补丁验证。
- 下一步：用户先只读检查 `robdog_nav2` 分支、工作树状态与 patch 文件中是否包含 `command_handler_ack_dispatch_test.cpp` 及 CMake opt-in 块；确认本地工作树可安全快进后，拉取 `nav`。随后使用一个全新、未存在的 SDK verify 目录，重新从固定 pin clone，应用当前 patch，检查新增源文件与 CMake 注册，执行完整 normal build 和两个 CTest；通过后再对两个测试执行 ASan/UBSan。原始 SDK checkout 必须保持 clean。
- 本轮没有修改原始 Livox SDK checkout、Point-LIO、ROS driver 或输出 gate；没有连接 MID-360、没有真实 UDP 传输测试，也没有开放任何输出或自动 re-arm。

## Point-LIO 固定源码状态布局与 reset 缺口审计（2026-12-22 / v0.3.445）

- 已直接核对 HKU-MARS Point-LIO 固定上游 `97b0042e397ec71c327966abebff9b4b7e2c154a` 的 `include/common_lib.h`、`src/Estimator.cpp`、`src/IMU_Processing.{h,cpp}`、`src/parameters.cpp`、IKFoM/MTK manifold 与 ESEKF API，并对照 Intel ROS 2 patch 0001–0003。没有修改用户生成的外部 Point-LIO checkout；源码审计已转化为独立项目 patch 0004，具体实现与验证边界见本节后续增补。
- 已确认 24D tangent layout：pos[0:3]、rot[3:6]、offset_R_L_I[6:9]、offset_T_L_I[9:12]、vel[12:15]、bg[15:18]、ba[18:21]、gravity[21:24]。30D layout：pos[0:3]、rot[3:6]、offset_R_L_I[6:9]、offset_T_L_I[9:12]、vel[12:15]、omg[15:18]、acc[18:21]、gravity[21:24]、bg[24:27]、ba[27:30]。SO3 与 vect3 在该 pin 中均为 3 tangent DOF；这些索引属于 ESEKF covariance/tangent space，不应当作通用序列化布局。
- 已确认 ESEKF 正确读写 API 为 `change_x(state&)` / `get_x()` 与 `change_P(cov&)` / `get_P()`。现有 reset block 只将独立 scratch globals `state_in` / `state_out` 赋为默认对象，并未将它们写入 live `kf_input` / `kf_output`；现有代码随后只修改活动 filter 的 P，故 live x 实际没有被完整重置。这一发现进一步确认旧 `flg_reset` 不能作为 ResetBackend。
- 已列出未被现有 reset block 完整清理的上下文：`Measures`、IMU deque/last/next、LiDAR/IMU timestamp cursors、scan/map staging、IVox 外的 init-map staging、邻域/特征缓存、Path/history/output staging 等。IVox 当前没有 public Clear()，重建实例是该 pin 中的地图清空方式，但仍须清空其他 map staging。
- `ImuProcess::Reset()` 当前清除均值、初始化标志/计数和 last-scan 时间，但没有将 `b_first_frame_` 恢复为 true，也没有重置 `state_cov`；后续实现需重建 processor 或提供完整且经过测试的 epoch reset，同时保留冻结的传感器静态配置。
- 上游 `reset_cov` / `reset_cov_output` 的数值仅为 POC 默认值，尚非 MID-360/Lite3 的经标定生产先验。不能因其有限、正定或现有软件测试通过就作为生产 covariance profile。
- 详细索引、API、遗漏清单和验收测试已补入 [Point-LIO Same-Process Runtime Facade Contract §9](docs/localization/point_lio_runtime_facade_contract.md)。该文档包含设计/源码审计及 patch 0004 的局部实现记录；完整 facade 仍未实现，本轮没有生产 backend、可信 Odometry/TF 或硬件验证。
- 下一步先在用户 VM 验证 patch 0004 可应用、可构建及 CTest 通过，再实现同线程 reset transaction 与 context-generation test。不可直接手改 VM 生成的 Point-LIO checkout。生产 output gate 继续关闭。


## Point-LIO patch 0004：typed state layout 与 live ESEKF readback（2026-12-22 / v0.3.446）

- 新增项目独立补丁 `patches/point_lio/0004-Add-typed-state-layout-and-filter-readback-test.patch`，固定补丁文件来源于本仓库提交 `206f15aad3ae14296ce6e63f160d49bd5aced59c`。该补丁排在 Intel 0001–0003 之后，不修改用户生成的外部 Point-LIO checkout。
- 新增 `include/robodog_point_lio_state_layout.hpp`：直接以 MTK `SubManifold::IDX` / `DOF` 元数据对 24D/30D 每个状态字段做编译期断言，并断言 manifold 总维度、SO3/vect3 tangent DOF。该头文件已加入 `laserMapping.cpp`，因此生产目标正常编译也会检查布局漂移。
- 新增 `tests/pointlio_state_layout_test.cpp` 与 CTest target `pointlio_state_layout_test`：分别实例化真实 24D / 30D `esekfom::esekf`，对所有命名状态字段写入不同向量值/非平凡 SO3 旋转，通过 `change_x` 后 `get_x` 逐字段读回；协方差通过 `change_P` / `get_P` 做精确传输读回检查。测试 covariance 是传输哨兵矩阵，不是生产先验，也不验证 estimator quality。
- `scripts/prepare_point_lio_intel_ros2.sh` 已将 patch 0004 以不可变提交 SHA 固定，并支持只对带有精确旧三补丁 lock、三提交且 clean 的既有 checkout 安全升级；未知 lock、dirty checkout 或 commit count 不符会拒绝操作。新 lock 记录四补丁系列和项目 patch 来源提交。
- `scripts/build_point_lio_jazzy.sh` 已要求四补丁 lock、项目 patch 来源 SHA 和 upstream 之后恰好四个提交。
- Runtime Facade Contract 已更新：patch 0004 是局部源码实现，不代表 reset backend、context clear、time fence 或 production output gate 已实现。尚无可信 Odometry/TF，生产输出继续关闭。
- **验证状态：未通过/未执行，不作成功声明。** 已做静态审阅与补丁 hunk 计数核对；本轮隔离容器无网络，未能 clone 固定上游并真实应用 patch 0001–0004，也未能 ROS 2 编译/运行 CTest。下一步必须由用户 VM 拉取后执行准备脚本、构建和指定 CTest，回传结果再修正。不要把 patch 应用或测试标记为 PASS。

## Guide：GitHub-first 协作与 VM 验证工作流（长期执行约定 / v0.3.380）

- **GitHub 是代码与文档修改的主工作区**：固定仓库为 https://github.com/rexyll/robdog_nav2/tree/nav。后续代码、配置、测试和文档修改由协作方直接在 GitHub 仓库完成，不要求用户在 VM 中手工编辑文件或粘贴补丁。
- **只允许操作 `nav` 分支**：所有 GitHub 文件读取、创建提交和更新均明确指定 `nav`；不得创建新分支，不得切换、更新、提交、合并或推送到 `main` 或其他分支。未经用户明确要求，不发起 PR、合并或其他分支操作。
- **VM 仅作为按需验证环境**：只有当某项改动需要 Ubuntu/ROS 2 本地构建、pytest/CTest、Launch、ROS Graph 或运行时行为验证时，才通知用户从 GitHub 的 `nav` 分支拉取代码并执行指定验证命令。无需本地验证的文档整理、静态代码修改和其他仓库工作，直接在 GitHub 完成，不要求用户额外操作 VM。
- **拉取前保护用户工作树**：要求用户先检查 `git status --short`、当前分支和相关目标文件差异。只有确认可以安全快进且不会覆盖本地未提交修改时，才使用 `git pull --ff-only origin nav`。若工作树存在冲突风险、分支不符或本地修改与远端变更重叠，先停止拉取并制定保留、备份和协调方案；禁止使用 `reset --hard`、强制覆盖、无确认的 stash、`clean` 或其他破坏性清理命令。
- **验证闭环**：每次需要 VM 验证时，提供明确的提交/变更范围、精确命令、测试目标、隔离 ROS Domain 和预期结果；用户执行后回传完整输出。根据实际结果在 GitHub 的 `nav` 分支修复或推进，并更新本台账。未在用户环境实际执行的测试不得标记为通过；静态审查、CI、VM 软件测试和真机测试必须区分证据边界。
- **GitHub 连接异常重试规则**：如 GitHub 连接、读取或写入发生异常，先等待 30 秒再重试；总尝试次数最多 5 次（包含首次尝试）。每次重试前重新读取目标分支和文件状态并核对 SHA，避免重复提交或覆盖并发更新。达到上限仍失败时，停止写入并报告错误，不转而要求用户在 VM 手动编辑。
- **保护用户本地资料**：不得擅自清理、覆盖或提交 VM 中的未提交代码、日志、构建产物、审计资料和其他未跟踪文件。除非用户明确要求，不上传本地日志、截图、审计文件或临时产物到 GitHub。
- **台账同步**：每次实质代码、配置、测试或架构工作完成后，在 GitHub 的 `nav` 分支更新 `TaskPlan.md`，记录版本、日期、修改内容、实际验证结果、未验证事项、风险和下一步。只记录有证据支持的结果，不把 VM 或 mock 结果表述为真机安全结论。
- **默认安全边界**：Mock/仿真验证与真实底盘控制隔离；未经用户明确授权，不向真实机器人发送运动命令，不启动可能导致底盘运动的 Goal，不擅自重启用户长期运行的 ROS Domain。


## Limit：终端命令不得主动结束用户终端（长期约束 / v0.3.435）

- 助手提供给用户在交互式终端执行的命令，**不得包含会主动结束当前 shell、终端会话或 SSH 会话的命令/控制流**。禁止使用 exit、logout、exec、顶层 return，以及 exit "$RC"、|| exit 等变体；也不得通过 set -e 等可能因命令失败而直接终止交互 shell 的方式实现错误处理。
- 命令块应在完成检查/构建后自然返回提示符。需要报告状态时使用 RC=$?、echo "command_rc=$RC" 或条件分支显示结果；不要为了传递退出码而结束用户 shell。错误处理优先使用 if ...; then ...; else ...; fi，并让用户保留终端现场与后续查看日志的机会。
- 对可能长时间运行或可能失败的构建/测试，优先把完整输出保存到明确的日志文件并在命令结束后显示摘要/日志尾部；不要把关闭终端作为成功/失败信号。若用户报告终端意外关闭，先通过现有 build/install 产物与日志只读恢复状态，不要立即重复完整构建。
- 本约束适用于所有后续 VM 命令块，包括构建、测试、Launch、日志检查和清理建议；除非用户明确要求关闭会话，否则不得提供主动退出终端的命令。



## Gateway 心跳丢失与授权恢复 ROS 集成测试（2026-12-21 / v0.3.439）

- 用户 VM 在 Domain 99 的 Mock Bringup 运行中完成只读图与生命周期核验：10 个 Nav2 lifecycle nodes 全部为 `active [3]`；`/map_lifecycle_manager/is_active` 与 `/lifecycle_manager_navigation/is_active` 均返回 `success=True`。两个管理器均存在，提供 `is_active` / `manage_nodes` 服务并连接对应 lifecycle nodes；此前对管理器使用 `ros2 lifecycle get` 得到 Node not found，是查询类型不适用，不是管理器缺失。
- 运行时图确认公共 Navigate/Dock/Undock Action server 由 Gateway 提供，内部 Action server/client 归属正确；Coordinator status/protocol、Arbiter、Nav/Docking Twist、Velocity Smoother、Collision Monitor、Footprint、Map 与 TF 链路均已接通。Mock 空闲时 Arbiter 状态为 `active_source=none`、`output_enabled=false`、Footprint valid/fresh/ready，符合无授权 fail-closed 状态。
- 本次 Mock 未发送任何 Action goal，`enable_motion=False`；不构成实际导航/运动 E2E，也不代表真机安全验证。CLI `ros2 node list --no-daemon` 曾出现不稳定部分列表，但 daemon-backed `ros2 node list` 与逐节点 `ros2 node info` 能发现完整 graph；没有据此修改业务代码。
- 现有 ROS 集成测试已覆盖导航、Dock 与 Undock 的授权、速度选择及取消前撤销。新增 `test_gateway_heartbeat_loss_integration.py`，使用隔离 ROS Domain 89 的合成 Gateway status publisher，连接真实 `CommandCoordinator` 与 `CmdVelArbiter`，验证 Gateway 心跳中断后 Coordinator 超时撤销、Arbiter 输出归零；恢复心跳后必须先收到新 Twist 才能恢复输出，防止旧速度缓存复用。该测试不启动 Action goal、不连接底盘，也不依赖 Nav2 Mock 运动。
- 已在 `CMakeLists.txt` 注册该集成测试，PYTHONPATH 包含 scripts/tests，Domain 固定为 89。测试将 Arbiter `input_timeout_sec` 设为 1.0s（长于 Coordinator 0.35s Gateway timeout），并在 Gateway 心跳中断期间继续发送 Twist，直到确认撤权后才停止；这样在心跳恢复时旧 Twist 的时间戳仍然新鲜，测试才能真正检出 operation identity/cache 清理失效，而不是仅依赖输入超时自然过期。代码已提交至 `nav`；**尚未在用户 VM 执行 py_compile、构建或测试，当前只属于代码静态审阅完成，不能标记测试通过。**
- 下一步：用户先保护本地工作树并确认分支为 `nav`，快进拉取；只运行新测试 `test_gateway_heartbeat_loss_integration`，通过后再运行完整 `robodog_bringup` CTest。保持 Domain 99 Mock 不发 Goal、不发送运动命令。

## Nav2 Action Gateway 首轮 Launch 接线与 Dock feedback 状态快照（2026-12-09 / v0.3.373）

- 已在 `nav` 分支修改 `navigation_launch_robodog.py`：BT Navigator 的 NavigateToPose/NavigateThroughPoses 服务端重映射到 `/nav2_internal/*`；Docking Server 的 Dock/Undock 服务端重映射到 `/docking_server_internal/*`，并将其内部 NavigateToPose client 指向 `/nav2_internal/navigate_to_pose`。组合与非组合 Launch 分支保持相同的 Action endpoint remap。
- 从自定义 Nav2 lifecycle list 与两种 Launch 分支中移除未纳入本轮控制链的 `waypoint_follower`，避免生命周期管理器等待不存在/未启动的节点。
- `nav2_mock_bringup.launch.py` 改为加载项目自定义 `navigation_launch_robodog.py`，并启动 `action_gateway.py`。Gateway 对外保留四个公共 Action endpoint，Nav2 BT Navigator 与 Docking Server 使用内部 endpoint。
- `action_gateway.py` 现在缓存当前 DockRobot goal 的真实 feedback `state` 与 `num_retries`，并将 `docking_feedback` 连同 action type、public goal UUID、phase、cancel 状态发布到 `/action_gateway/active_operation`；idle 或非 Dock goal 时为 null。状态快照在 Gateway 锁内读取，避免 context/UUID 不一致。
- 新增 Gateway 集成测试，检查 DockRobot feedback 状态快照包含非空 goal UUID、executing phase、实际 feedback enum 和 retry 数。
- 本次四个代码/测试文件与本任务台账均已写入 GitHub `nav` 分支。**尚未在用户 VM 执行 py_compile、colcon build、pytest 或 Launch graph 验证；不得标记构建/测试通过。** 本轮未发送任何 Navigate/Dock/Undock goal，未执行运动测试。
- 下一步：用户 VM 拉取最新 `nav` 后先运行 `py_compile` 与 `colcon build --packages-select robodog_bringup --symlink-install`，再运行该包全部 pytest；通过后启动 Mock Bringup，仅检查 Action server/client owner 与 velocity topic publisher/subscriber graph，不发送 Goal。Coordinator ROS adapter、Gateway status freshness/UUID validation、heartbeat publisher 与 Arbiter lease integration 尚未完成，因此暂不启动 `cmd_vel_arbiter`，也不进行 Dock/Undock 运动测试。

## Action Gateway ROS Domain 隔离配置完成 VM 回归（2026-12-09 / v0.3.375）

- 用户 VM 已通过 `git pull --ff-only origin nav` 拉取提交 `edd76bdb0`；本地仍保留未提交的 `log/latest`、`log/latest_build`、`log/latest_test`、`log/latest_test-result` 四个日志文件，均未覆盖或清理。
- 用户执行 `colcon build --packages-select robodog_bringup --symlink-install` 成功。
- 用户在 `unset ROS_DOMAIN_ID` 后执行 `ctest --test-dir build/robodog_bringup -N -V -R '^test_action_gateway$'`，CTest 注册命令明确显示 `--env ROS_DOMAIN_ID=91`；随后运行测试日志也确认 run_test.py 实际注入该环境变量。原 `PYTHONPATH` 仍通过 `APPEND_ENV` 保留。
- 单测：`test_action_gateway` **9/9 passed**。完整包测试：**7/7 CTest passed**；pytest 汇总 **131 tests, 0 errors, 0 failures, 0 skipped**。
- 因此，Action Gateway 集成测试 ROS Domain 自动隔离已在用户 VM 验证通过。此前与 Domain 0 常驻 Mock Nav2 的 Action 名称冲突已通过测试进程隔离解决；没有修改 Gateway Action 转发业务逻辑。
- 下一步进入 Mock Bringup **只读运行时图验证**：启动自定义 `nav2_mock_bringup.launch.py`，检查公开 Action endpoint 是否仅由 Gateway 提供、内部 endpoint 是否分别由 BT Navigator / Docking Server 提供，以及速度话题 remap。此阶段不发送任何 Navigate/Dock/Undock Goal，不启动 Arbiter 运动闭环；Coordinator ROS heartbeat/adapter 与 Arbiter lease 集成尚未完成，禁止进行运动验证。

## Action Gateway 集成测试 ROS Domain 隔离与 VM 验证（2026-12-09 / v0.3.374）

- 用户 VM 初次执行完整 `robodog_bringup` 测试时，`test_action_gateway` 9 项中 2 项失败；日志出现同名 Action 多 Server 警告（`/navigate_to_pose`、`/dock_robot`、`/undock_robot`），同时 Domain 0 正运行 Mock Nav2（BT Navigator、Docking Server、Waypoint Follower 等），说明集成测试与常驻 Nav2 ROS graph 发生 DDS endpoint 冲突。
- 用户将测试进程切换到独立 `ROS_DOMAIN_ID=91` 后，单独重跑 `test_action_gateway`：**9/9 passed**；对应包测试汇总 **131 tests, 0 errors, 0 failures, 0 skipped**。因此本轮两个 Gateway ROS 集成测试失败属于 ROS Domain 隔离不足导致的环境冲突；没有证据要求修改 Gateway Action 转发逻辑。
- 已在 `src/robodog_bringup/CMakeLists.txt` 仅为 `test_action_gateway` 增加 `ENV "ROS_DOMAIN_ID=91"`，精确覆盖测试进程的 Domain ID，保留原 `APPEND_ENV` 对 `PYTHONPATH` 的处理。其他 core/pytest 不改变 Domain；该修改已提交 `cb2958f`。
- **待用户 VM 拉取并验证固化后的测试隔离配置**：`git pull --ff-only origin nav`，重新 configure/build（CMakeLists 变更会触发 CMake regeneration），再在不手动 export ROS_DOMAIN_ID 的情况下运行 Gateway 集成测试及完整包测试。确认测试命令实际注入 `ROS_DOMAIN_ID=91`，且 9/9 通过后，才将自动隔离标记为 VM 验证通过。
- 用户 VM 当前工作树有 `log/latest*` 四个文件的未提交修改；不得覆盖、清理或提交这些日志。此前 Domain 0 的 Mock Nav2 保持独立运行；本轮没有发送导航、Dock 或 Undock Goal，也没有进行运动测试。

## Point-LIO Jazzy Docker 合成输入 Runtime POC 通过；转入同进程 Facade 工程化（2026-11-30 / v0.3.372）

- 用户在隔离 Docker `robodog-pointlio-jazzy-build-20261130`（`ros:jazzy-ros-base`、x86_64）中完成固定来源 Point-LIO + Livox Driver2 的 Jazzy 构建与安装；colcon 仅构建 `livox_ros_driver2`、`point_lio` 两个目标包，两个 package prefix 与 `pointlio_mapping` executable 检查通过。Livox SDK2 在 GCC 13 环境以 O1 单独 build/install 成功；O3 曾触发 GCC ICE，不是 OOM。日志：`log28`、`log29`。
- MID-360 静态接口与时钟链审计确认 CustomMsg header/timebase 与 per-point offset_time 的 ns 语义、Point-LIO 转换到内部 ms；Driver2 IMU 原始单位源码注释为 gyro rad/s、acc g；Point-LIO MID360 config 必须显式指定，launch 默认 Avia。固定 Point-LIO 中 YAML `time_diff_lidar_to_imu` 未接入实际补偿变量，实际 offset 仍为零；示例 MID-360 IP 不在 VM 网段，未对示例地址启动驱动，也未更改 VM 网络。日志：`log30`–`log36`。
- Point-LIO no-sensor 启动/ROS graph smoke 通过；确认订阅 `/livox/lidar` CustomMsg 与 `/livox/imu`，发布 Odometry/Cloud/Path endpoints。合成约 200 Hz IMU + 10 Hz Livox CustomMsg 驱动后，Odometry、非空 Cloud、Path 均约 10 Hz；静止合成位姿接近零。消息 pose/twist covariance 为未赋值默认零，不能解释为零不确定度。日志：`log37`–`log65`。
- 隔离容器中对 `laserMapping.cpp` 做了两组**尚未导出/提交**的局部修改：安全信号退出与显式 ROS entity teardown；Path 外层 header stamp/frame 更新与长度上限 2000。补丁构建通过；SIGINT/SIGTERM 6/6 no-sensor 回归 exit 0；合成运行中直接终止 node PID 也 exit 0。Path 运行检查 104 条消息、header/pose stamp/frame 一致、无时间倒退、约 10 Hz。注意一次 kill launch parent 的测试返回 143 并留下孤儿，不计为 graceful shutdown pass。日志：`log49`、`log50b`、`log66`–`log68`。
- 遗留 PID 13165 已收到 SIGTERM，`log71` 确认无活跃 Point-LIO 进程；仅剩 PPID 1 的 Z 僵尸记录，容器 PID 1 为 `sleep infinity`。僵尸已不执行代码，不为清除它而重建容器。
- 完整证据边界、补丁内容概述与后续 Gate 记录在 [Point-LIO Jazzy Runtime POC 实测记录](docs/implementation/point_lio_runtime_poc_20261130.md)。目前补丁只存在隔离容器工作区，尚未导出、固化到仓库 patch chain 或通过 nav 分支提交；同进程 Runtime Facade、双模式完整 x/P/context reset/readback、old-message fencing 和真实初始化质量证据仍未实现。
- **架构决定不变：最终 Runtime Facade 必须与 Point-LIO estimator 同进程。** 独立进程监督器不能完成 ESEKF x/P、IMU/scan queues、time cursors、map/context 的完整 reset/readback，不作为最终 ResetBackend。下一步先导出并审阅 lifecycle/Path diff，确认补丁范围和 SHA256，再加入仓库受控 patch chain；随后拆分 Point-LIO process entry / estimator loop / ROS ingress / output，显式采用 SingleThreadedExecutor，并用 callback-processing ordering tests 锁定线程所有权。之后才实现同进程 facade 与 reset barrier。
- 合成输入 POC 只验证接口、消息处理路径、输出节奏与软件生命周期；不证明真实 MID-360、PTP、LiDAR-IMU 标定、算法精度/收敛、生产 covariance 或真机安全。生产 output gate 继续关闭，不发布可信 Odometry covariance、TF 或 Nav2 定位输入。
- 仅 `nav` 分支；不创建分支、不合并 `main`；不修改固定 Point-LIO upstream pin；保留用户 VM 未提交文件、kernel audit 资产和既有构建目录。

## 固定 Intel ROS 2 patch 的 executor/thread ownership 审计（2026-11-29 / v0.3.371）

- 已审查固定 Intel Patch 0001 的 `laserMapping.cpp`：创建 `MultiThreadedExecutor`，但没有调用 `spin()` 或启动后台 executor，而是在 500Hz estimator main loop 内调用 `executor->spin_some()`，随后才运行 `sync_packages` 与 ESEKF 更新。
- 同时审查 ROS 2 Jazzy `rclcpp` 源码：`Executor::spin_some_impl()` 在调用线程同步执行 `execute_any_executable()`；真正创建 worker threads 的代码位于 `MultiThreadedExecutor::spin()`。因此按当前固定 patch 的调用方式，sensor callbacks 和未来 service callbacks 在 estimator main-loop thread 串行执行。不能仅根据类型名误判当前已使用后台多线程。
- Patch 中 callback 的 buffer lock 代码仍为注释状态，当前安全性依赖 `spin_some()` 与 estimator processing loop 的串行调用顺序；若后续改为后台 `spin()` 或独立 executor thread，就必须为所有队列/上下文加统一锁和 reset barrier。建议显式改用 SingleThreadedExecutor，或为多线程模式另行设计完整同步。
- Reset service 应在同一 serialized estimator thread 内关闭输出、执行 x/P/context reset、readback 后再返回；不得创建 detached reset worker。另需注意：DDS middleware 已排队的旧 IMU/LiDAR 消息可能在 reset callback 后才被交付；回调执行时的 host receive timestamp 不能证明测量发生在 reset 之后。必须实现连接代次/epoch fence、预 reset 队列清空或订阅重建、原始 measurement stamp 严格后于 reset barrier 等机制。
- 详细证据与设计约束已补入 [Point-LIO backend evidence mapping §9](docs/localization/point_lio_backend_evidence_mapping.md)；本轮仍为只读源码审计，未运行 Point-LIO POC 或修改第三方 pin。
- 下一步：在固定 ROS 2 port 上设计并实现同进程 runtime facade；先显式化单线程 executor 约束与 callback/reset ordering test，再实现两种模式完整 x/P/context reset/readback 和 old-message fencing。用户 VM 尚无 POC workspace；需要在独立 disposable POC workspace 中验证，不能在用户常规工作区执行会清理 workspace build/install 的 Livox 官方 `build.sh`。
- 仅 `nav` 分支；不创建分支、不合并 `main`；不修改 Point-LIO upstream pin；保留用户 VM 未提交资料、kernel audit 资产及既有验证目录。

## 固定 Point-LIO backend 真实证据字段映射审计（2026-11-29 / v0.3.370）

- 已按固定 upstream `hku-mars/Point-LIO@97b0042e397ec71c327966abebff9b4b7e2c154a` 只读核对 `common_lib.h`、`Estimator.cpp`、`laserMapping.cpp`、`IMU_Processing.h/.cpp`、`parameters.cpp` 和 IKFoM `esekfom.hpp`；来源、字段和接口映射详见 [Point-LIO backend evidence mapping](docs/localization/point_lio_backend_evidence_mapping.md)。
- 已确认同进程 ESEKF 对象有 `get_x/get_P/change_x/change_P`，分别支持 24D input 与 30D output 状态；没有 ROS 外部可直接读取的 epoch/snapshot API，未来 collector/reset facade 必须位于 Point-LIO 同一进程并受统一处理/输出 barrier 保护。
- 实际 IMU 初始化只有固定 `MAX_INI_COUNT=100` 样本计数，内部累计 mean_acc/mean_gyr；没有公开窗口方差/静止检测/偏置质量报告，`after_imu_init_` 不能解释为质量门通过；mean_gyr 与 init_iter_num 为 private，且审计路径未发现将 mean_gyr 写入 gyro-bias state 的初始化动作。
- 实际 LiDAR 路径提供 map point-count 条件、measurement update accepted/invalid 与 transient effective correspondence count；`init_map` 不等于收敛，`update_iterated_dyn_share_modified()` 仅执行一次且 true 只代表 measurement callback valid，不是 convergence。没有可直接使用的已验证 estimator convergence/inlier ratio/residual summary。
- 固定 upstream rosbag reset 路径存在 x/P 不一致：重置 P 但没有调用 active filter `change_x()`；此外 queues/time cursors/map staging/IMU context 的全量 epoch reset 尚未证明。此前 §12.4 的缺陷由本轮源码映射再次确认，必须通过同进程 facade 完整重置并逐项 readback。
- 重要决策：不将 100-sample IMU flag、map initialized、单次 update success 冒充生产质量证据；不臆造 Point-LIO 不存在的 convergence 字段/阈值。host monotonic receive time、设备身份/session、clock domain、calibration hash 和 evidence sequence 由可信项目 adapter 负责采集/绑定。
- 当前仍没有用户 VM 的 Point-LIO POC workspace 或真实传感器数据；本轮仅为固定源码静态审计。Intel ROS 2 patch 的实际 executor/thread ownership 仍待只读审查后才能选择 mutex/callback-group 方案。
- 下一步：审查固定 Intel ROS 2 patch 的 main-loop/executor/publisher lifecycle；随后在 Point-LIO 同进程内建立 runtime facade，先实现 24D/30D x+P+context 原子 reset/readback 与逐阶段故障注入，输出保持关闭。再增加 adapter-side sample counters/monotonic timestamps 和真实 update metrics instrumentation；生产 covariance/calibration/quality thresholds 未获实测批准前不开放 TRACKING/Odometry/TF/Nav2。
- 本轮只在 `nav` 分支新增文档，不修改 Point-LIO pin，不创建分支、不合并 `main`；保留 VM 未提交资料、kernel audit 资产与既有验证目录。

## Localization reset epoch fencing：补齐 covariance PSD 测试 backend 接口（2026-12-22 / v0.3.444）

- 用户 VM 已快进至 `2f8cd7ec33912c7b23579f1c159a58eb1f8cf629`（TaskPlan v0.3.443）；原有五个 `log/latest*` symlink 本地修改均保留。
- 首轮 `colcon build --packages-up-to robodog_localization_ros` 失败于 `test_covariance_psd.cpp`：`AcceptingBackend::reset_context(std::uint64_t)` 仍是旧接口，未实现新纯虚函数 `reset_context(std::uint64_t, std::uint64_t&)`。依赖包随后 aborted；测试未启动。
- 已在 `nav` 分支提交 `903a2d82b232cb9f0d72dae089c0d999546fc9a3`：更新 `AcceptingBackend` 以返回非零 synthetic reset barrier，并为 PSD test candidate 补齐非空 synthetic IMU/LiDAR session IDs 与 clock domain，满足新 candidate validation contract。该 barrier 仅为测试替身值，不代表真实 CLOCK_MONOTONIC backend 实现。
- **修复尚未在用户 VM 构建或测试**。下一步用户快进拉取后重跑 localization build；构建成功再运行 core CTest、ROS adapter tests。VM 验证不代表真实 estimator backend 或硬件传感器集成。

## Typed gate 防重放/新鲜度强化：CI + 用户 VM 验证通过（2026-11-29 / v0.3.369）

- 用户在 Ubuntu 24.04 / ROS 2 Jazzy VM 将 `nav` 快进到 `a73db88` 后，完成本轮加固代码的独立验证：
  - core 独立目录 `/tmp/robodog_nav2_quality_gate_hardened_core_20261129`：CMake configure/build 成功，CTest 2/2 passed。
  - ROS 独立目录 `/tmp/robodog_nav2_quality_gate_hardened_ros_20261129`：core、interfaces、ROS adapter 三包构建成功；四个 launch tests 均通过，且每个主测试实际执行 `Ran 1 test / OK`；CTest 4/4 passed；colcon test-result 汇总 8 tests、0 errors、0 failures、0 skipped。
  - 用户工作区状态显示既有 `.gitignore` 修改、`kernel-source-audit/linux-hwe-7.0-44/` 未跟踪审计资产与 `log/` 文件仍保留；没有执行清理、覆盖或提交。
- 加固提交 `102662c` 的 GitHub Actions 已确认成功：
  - [Localization ROS adapter CI #38](https://github.com/rexyll/robdog_nav2/actions/runs/46266989275)：success。
  - [ROS 2 package CI #714](https://github.com/rexyll/robdog_nav2/actions/runs/46266989226)：success。
- 证据边界：这轮 CI + VM 结果验证 ROS-independent core、ROS interfaces 与 test-only fake backend 的构建和测试，包括 epoch 内 evidence sequence 防重放、A→B→A 重放拒绝、可信 evaluation timestamp 派生 sample age、clock domain/time reversal 检查，以及 sensor identity mismatch fail-closed。仍不代表真实 Point-LIO backend、MID-360/IMU 数据采集、硬件时间同步、标定、生产 covariance profile 或真机定位已验证。
- 下一阶段转向固定 Point-LIO pin（`97b0042e397ec71c327966abebff9b4b7e2c154a`）的真实接口盘点与内部 evidence collector 设计：先只读审查实际源码，确定 IMU/LiDAR 时间戳、初始化/收敛状态、状态向量/协方差、reset/context/readback 可用接口及其线程/生命周期语义；建立“实际字段—质量门字段—来源/时钟域—可验证测试”的映射表。不得臆造 Point-LIO 不存在的字段或阈值，不修改 pin，不开放生产 TRACKING/Odometry/TF/Nav2 输出。
- 仅 `nav` 分支；不创建分支、不合并 `main`；继续保留用户 VM 未提交资料、kernel audit 资产和所有既有验证目录。

## Typed gate 防重放/新鲜度边界强化（2026-11-29 / v0.3.368）

- 基于 v0.3.367 VM/CI 通过后的代码审查，发现此前仅记忆最近一个 evidence window ID，存在 A→B→A 旧窗口重放可能；同时仅依赖 evidence 上报的 `maximum_sample_age_ns`，没有由可信时钟直接计算 age。
- 已改为每个 reset epoch 内由内部 adapter 赋值的严格递增 `evidence_window_sequence`，coordinator 只接受大于上次已消费序号的窗口；任何已消费窗口（包括曾被拒绝的窗口）都不能通过后续重放。新 reset epoch 才清零序号。
- evidence 新增 `evaluation_stamp_ns`，policy 固定预期 `clock_domain_id`。evaluator 直接验证 `evaluation_stamp_ns >= last_sample_stamp_ns`，并计算两者差值与最大样本 age 比较；不同 clock domain 拒绝。移除依赖 evidence 声称的最大样本 age。
- 传感器身份不匹配现已与 calibration hash、covariance health、readback mismatch 一样触发 FAULTED/output disabled；普通数据不足或未收敛仍停留等待态。
- 新增测试覆盖 A→B→A 乱序重放、单调序号递增、evaluation time 派生样本 age、时间倒退、clock domain mismatch。代码提交：`7e61ae8`、`fb33516`、`c041506`、`a57bef3`、`102662c`；契约更新 `4d4498a`。
- 本轮强化代码**尚未由用户 VM 验证**；部分 CI 在运行中，后续须以最新 head 的 Humble/Jazzy CI 和新的独立 VM 构建/测试结果为准。此前 v0.3.367 的 VM/CI 结果仅覆盖当时的 `7400eb6`。
- 仅 `nav` 分支；不创建分支、不合并 `main`；固定 Point-LIO pin 不变；不触碰 VM 未提交资料、kernel audit 资产和既有验证目录。

## Typed initialization quality gate 首轮 CI + VM 验证通过（2026-11-29 / v0.3.367）

- 用户上传的 `log/log7.txt` 已审阅。VM 在 `nav` 快进到 `7400eb6` 后执行：
  - 独立 core 构建目录 `/tmp/robodog_nav2_quality_gate_core_20261129`：CMake configure/build 成功，CTest 2/2 passed（`reset_coordinator_tests`、`covariance_psd_oracle_tests`）。
  - 独立 ROS 构建目录 `/tmp/robodog_nav2_quality_gate_ros_20261129`：`robodog_localization_core`、`robodog_localization_interfaces`、`robodog_localization_ros` 三包构建成功；ROS adapter CTest 4/4 passed；colcon test-result 8 tests、0 errors、0 failures、0 skipped。四个 launch tests 均显示 `Ran 1 test / OK`，不是空跑。
- GitHub Actions 对提交 `7400eb6` 的 CI 均成功：
  - [Localization ROS adapter CI #36](https://github.com/rexyll/robdog_nav2/actions/runs/46265927192)：Humble/Jammy 与 Jazzy/Noble 均成功。
  - [ROS 2 package CI #712](https://github.com/rexyll/robdog_nav2/actions/runs/46265927183)：成功。
- VM 日志显示工作区原有未提交资产仍存在：`.gitignore` 修改、kernel-source-audit 文件/目录以及 `log/` 下其他文件；全部保留，未清理、覆盖或纳入提交。
- 证据边界：以上仅证明 ROS-independent core、ROS interface 与 test-only adapter/fake backend 在 Ubuntu 24.04 / ROS 2 Jazzy VM 的构建和测试；不代表真实 Point-LIO backend、MID-360、时钟同步、标定、生产 covariance profile 或真机定位质量已验证。
- 下一步先做 typed gate 安全审查和边界测试补强，再接入真实 backend：当前 evidence window 防重放状态只保存最近一个 ID，需改为 epoch 内单调序号/等效不可回退机制，避免 A→B→A 旧窗口重放；样本新鲜度需由同一可信 monotonic clock 的 evaluation timestamp 与 last sample timestamp 直接核验，不能仅相信 collector 上报的 `maximum_sample_age_ns` 汇总值。还需确认 sample gap、clock domain、传感器 session identity 和标定 hash 均由可信 adapter 实际观测/绑定。
- 仅 `nav` 分支；不创建分支、不合并 `main`；固定 Point-LIO pin 不变；不触碰 VM 未提交资料、kernel audit 资产或已验证构建目录。

## Typed quality gate 首轮 CI 编译错误定位与修复（2026-11-29 / v0.3.366）

- 首轮 CI：ROS 2 package CI run 46265606372 success；Localization ROS adapter CI run 46265606388 failure（Humble/Jammy 与 Jazzy/Noble 均在 core 编译阶段失败）。
- 日志已定位为 header 声明中误写入字面量 `\\n`，导致编译器报告 stray '\\'，不是质量门 evaluator 的类型/算法错误。
- 已在 `reset_coordinator.hpp` 修正为真实换行，提交 `43b2749`。本轮尚未获得修复后的 CI 结果，也尚未由用户 VM 编译/运行；不能标记 typed gate 通过。
- 下一步检查修复提交触发的 Humble/Jazzy adapter CI；若仍失败，依据两套 job 的真实编译/测试日志继续修复。通过后用户 VM 在新独立目录完成 standalone core CMake/CTest 和 ROS 三包 colcon build/test。
- 仅 `nav` 分支；不创建分支、不合并 `main`；不触碰用户 VM 未提交资料、kernel audit 资产和旧构建目录。

## Typed initialization quality gate core prototype（2026-11-29 / v0.3.365）

- 已在 `robodog_localization_core` 增加 `InitializationQualityPolicy`、`InitializationEvidence`、`InitializationGateResult/Code` 与确定性 evaluator；policy 与 evidence 分离，policy 由本地可信 bringup 解析，evidence 由内部 active adapter/backend 采集，ROS client 不获得直接写入这些字段的接口。
- gate 当前校验：policy 完整性与 test/production 标记隔离；epoch；IMU/LiDAR 设备身份与 calibration hash；证据窗口/时钟域；IMU/LiDAR 样本与点数；sample age、IMU gap、clock uncertainty；IMU gyro/加速度统计；LiDAR convergence/residual/inlier ratio；estimator convergence；24/30 DOF state/covariance dimension 与 covariance health；backend readback epoch。
- `ResetCoordinator::complete_initialization(epoch, bool)` 已替换为 typed policy + evidence 输入；仅 evaluator 接受当前 epoch 的完整 evidence 才会进入 TRACKING。普通 not-ready/invalid evidence 保持 WAITING_FOR_INITIALIZATION；校准身份、协方差健康或 readback 完整性失败转 FAULTED；输出门默认关闭。
- 测试增加 typed evidence 成功、epoch mismatch、calibration hash mismatch、IMU 样本不足、clock unsynchronized、非有限 IMU 指标、production policy 拒绝 synthetic evidence、policy 缺项等断言，并将既有 core 测试从裸 bool 改为 typed evidence fixture。
- 代码提交：header/API `7928790`；evaluator/coordinator `dd1c4a4`；typed gate tests `63407a2`。以上为 GitHub 已写入状态，**尚未完成 CI 或用户 VM 编译/运行验证**；不得标记为通过。
- 重要边界：当前 evidence 结构是内部契约原型，尚无真实传感器 collector；多个质量字段由 adapter/backend 报告，尚未与固定 Point-LIO 实际输出字段映射；没有批准的 MID-360/Lite3 生产阈值或 covariance profile。测试 fixture 的通过只验证 evaluator 逻辑，不允许作为生产输出许可。
- 下一步：先审查编译/API 兼容性并触发 CI；用户 VM 在新独立 `/tmp` 路径执行 core standalone build/CTest 以及 ROS 三包 colcon build/test。通过后，再把质量证据采集接口放在内部 adapter/backend 边界，并只依据固定 Point-LIO pin 实际暴露的指标实现 collector；不增加 ROS client quality-complete service，不发布 Odometry/TF/Nav2。
- 仅 `nav` 分支；不创建分支、不合并 `main`；固定 Point-LIO pin 不变；不触碰 VM 未提交审计资料、kernel audit 资产和现有构建目录。

## 成功路径 readback 正向断言 VM 验证通过；受控初始化质量门契约冻结（2026-11-29 / v0.3.364）

- 用户在 Ubuntu 24.04 / ROS 2 Jazzy VM 的独立构建目录 `/tmp/robodog_nav2_reset_success_trace_20261129` 执行 `robodog_localization_ros` 测试：CTest 4/4 passed；colcon test-result 汇总 8 tests、0 errors、0 failures、0 skipped。
- 四个 launch tests 均实际执行主测试并显示 `Ran 1 test / OK`。FakeBackend 正常 reset 测试通过新增的成功路径断言：operation trace 精确为 `state,covariance,context,readback`，`test_readback_matches=true`；reset 后 phase 仍为 WAITING_FOR_INITIALIZATION，output gate 仍关闭。此前五类失败矩阵亦再次通过。
- 该证据仅适用于 Jazzy VM 与 test-only FakeBackend；不代表 Point-LIO 真后端、MID-360 标定/协方差或真实传感器初始化已验证。
- 新增并冻结 `docs/localization/initialization_quality_gate_contract.md`：规定 epoch/session 绑定、传感器新鲜度与时钟同步、IMU 窗口质量、LiDAR 初始化/收敛质量、状态/协方差健康、backend readback、静态标定设备身份/hash 等证据组；区分本地不可由 client 覆盖的版本化 policy 与由 active adapter 实际采集的 evidence；定义等待、拒绝、FAULTED 与输出门控语义。
- 重要约束：当前 `ResetCoordinator::complete_initialization(epoch, bool)` 只是临时 core test seam，不得接入 ROS client 或生产 adapter。下一步在 ROS-independent core 中以 typed policy/evidence/result 替代裸 bool，并测试 epoch、freshness、policy/provenance、数值边界、replay 与 test-only/production 隔离；未完成前不增加生产 TRACKING/输出开放入口。
- 生产阈值不臆造：MID-360/Lite3 的 IMU stationarity、时间同步、LiDAR 收敛与 covariance health 阈值必须来自设备/算法实测和审批策略；先检查固定 Point-LIO pin 实际暴露的初始化指标，再实现具体 collector。
- 仅 `nav` 分支；不创建分支、不合并 `main`；固定 Point-LIO pin 不变；不触碰 VM 未提交审计资料、kernel audit 资产或现有构建目录。

## ResetCoordinator ROS adapter 故障矩阵 VM 验证通过与成功路径 readback 正向断言（2026-11-29 / v0.3.363）

- 用户 VM 在 Ubuntu 24.04 / ROS 2 Jazzy 对提交 1991dfc 执行独立路径 /tmp/robodog_nav2_reset_matrix_20261129 的全新 colcon build，robodog_localization_core、robodog_localization_interfaces、robodog_localization_ros 三个包全部构建成功。
- robodog_localization_ros CTest 4/4 passed；colcon test-result 汇总 8 tests、0 errors、0 failures、0 skipped。四个 launch tests 均实际执行各自主测试（Ran 1 test / OK），包括新增 reset failure matrix。
- failure matrix 一次启动五个隔离 fake backend 节点，验证 state/covariance/context/readback backend failure/readback mismatch 五种场景；完整日志确认主测试 Ran 1 test / OK，四阶段调用轨迹按失败阶段停止，五种部分失败均保持 epoch=0、FAULTED、output_enabled=false。此结论仅适用于 test-only FakeBackend。
- 用户工作区 git status 显示 .gitignore 已修改，以及 kernel-source-audit/linux-hwe-7.0-44 下多个未跟踪源码/patch/log 资产和仓库 log/ 文件；这些均为用户本地资产，不得清理、覆盖或纳入本专项提交。旧构建目录 /tmp/robodog_nav2_reset_coordinator_20261129 也保留。
- 新增成功路径正向断言：在 test_localization_adapter_fake_backend.launch.py 订阅 diagnostics，要求成功 reset 后 operation trace 精确为 state,covariance,context,readback 且 test_readback_matches=true；并继续断言 reset 成功后停留 WAITING_FOR_INITIALIZATION、output gate 关闭。代码提交 f9722c1（仅 nav）。
- 新成功路径断言已由后续 v0.3.364 的用户 VM 独立构建/测试实际通过；详见该版本记录。不要覆盖已验证的 /tmp/robodog_nav2_reset_matrix_20261129 与 /tmp/robodog_nav2_reset_success_trace_20261129。
- 若正向断言通过，下一步设计并实现受控 initialization quality-gate 输入契约：质量门必须绑定当前 epoch，区分数据就绪、时间同步、IMU/LiDAR 初始化质量、协方差健康和静态标定资格；不得由 ROS client 提交任意布尔值直接开放 TRACKING。当前不增加生产输出开放入口。
- 当前无真实 Point-LIO ResetBackend、MID-360 设备标定/传感器队列清理/readback、Odometry/TF/Nav2 输出；fake backend 的正向 readback 只证明测试替身契约，不代表真实估计器。
- 仅 nav 分支；不创建新分支、不合并 main；固定 Point-LIO upstream pin 不变；不触碰 VM 未提交审计资料、Linux kernel audit 资产和现有构建目录。

## ROS Reset adapter 故障阶段矩阵与 operation trace（2026-11-29 / v0.3.362）

- 在 src/robodog_localization_ros/src/localization_adapter_node.cpp 为 BUILD_TESTING 专用 fake backend 增加内部 operation trace 与 readback 结果诊断字段：test_operation_trace、test_readback_matches。生产 executable 不编译这些诊断接口，生产 ROS service/消息接口没有增加可注入状态或故障的客户端字段。
- fake backend 增加 test-only 故障编译变体：state 写入失败、covariance 写入失败、readback backend failure、readback state mismatch；既有 context failure 变体保留。
- 新增 test_localization_adapter_reset_failure_matrix.launch.py，在隔离 service/status/diagnostics topic 下启动五个测试节点，逐个发起 reset 并断言：
  - state failure 的 trace 仅为 state；
  - covariance failure 的 trace 为 state,covariance；
  - context failure 的 trace 为 state,covariance,context；
  - readback backend failure 和 readback mismatch 的 trace 均完整到 readback；
  - 每种部分失败均返回 RESET_BACKEND_FAILURE、epoch=0、phase=FAULTED、output_enabled=false；
  - readback backend failure 区分读回值相符但 backend 返回失败，readback mismatch 则必须报告值不匹配。
- 代码提交：fake backend trace/readback diagnostics d3b3ada；CMake test-only failure variants 0226df3；ROS failure matrix launch test e15f43a。均仅提交到 nav。
- 验证状态：本条仅记录 GitHub 写入，不代表编译或测试通过。需要检查 Humble/Jazzy CI 是否实际运行 matrix launch test（Ran 1 test 且所有断言通过），随后用户 VM 在新的独立 /tmp 构建目录执行 build/test。不得覆盖或清理此前的 /tmp/robodog_nav2_reset_coordinator_20261129。
- 若 matrix 通过，再补 operation trace 的正向成功路径断言（准确顺序 state,covariance,context,readback 且 readback_matches=true），随后设计受控 initialization quality-gate 输入契约；在质量门未完成前，不增加生产 TRACKING/输出开放入口。
- 当前仍无真实 Point-LIO ResetBackend、真实 MID-360 标定/传感器队列清理/readback、Odometry/TF/Nav2 输出；test-only fake backend 不构成真实估计器证据。
- 仅 nav 分支；不创建新分支、不合并 main；不修改 Point-LIO 固定 upstream pin；不触碰 VM 未提交审计文件与 Linux kernel audit 资产。

## ResetCoordinator ROS adapter fake backend 集成 Humble/Jazzy CI 通过（2026-11-29 / v0.3.361）

- 专用 Localization ROS adapter CI run 46262561629（run #25）最终 success；Humble/Ubuntu 22.04 与 Jazzy/Ubuntu 24.04 两个 job 均 success。通用 ROS 2 package CI run 46262561600（run #701）也 success。
- 两个发行版均成功构建 production localization_adapter_node、test-only localization_adapter_fake_backend_test_node、test-only localization_adapter_fake_context_failure_test_node，以及 core/interfaces/ROS adapter 包。C++ 编译无错误。
- Humble 与 Jazzy 的 robodog_localization_ros CTest 均为 3/3 passed、0 failed；colcon test-result 对 fake backend 与 fake context failure 两个新 launch test 均明确报告 1 test、0 errors、0 failures。launch 日志分别实际执行 TestInjectedFakeBackend.test_reset_coordinator_is_called_and_output_stays_gated 与 TestInjectedBackendFailure.test_partial_context_failure_faults_closed，均显示 Ran 1 test、OK。既有 no-backend lifecycle test 也实际执行 Ran 1 test、OK。
- 正常 fake backend 测试证据：Reset service 调用 coordinator 后 accepted=true、epoch=1、phase=WAITING_FOR_INITIALIZATION、output_enabled=false；重复 request ID 命中缓存；pending initialization 阶段第二次 reset 被拒绝；测试 profile 不匹配和 stale epoch 被拒绝；status 仍保持输出关闭。
- context failure 测试证据：backend reset_context 返回 false 后，service 返回 RESET_BACKEND_FAILURE；epoch 仍为 0、phase=FAULTED、output_enabled=false；LocalizationStatus 同样报告 FAULTED/输出关闭。故障发生在 context 阶段，未将部分提交误报为成功。
- CI 链接：Localization ROS adapter CI https://github.com/rexyll/robdog_nav2/actions/runs/46262561629；通用 ROS 2 package CI https://github.com/rexyll/robdog_nav2/actions/runs/46262561600。
- **结论：ResetCoordinator 到 ROS Reset service 的注入调用路径、成功等待初始化门控，以及 context 阶段部分失败 fail-closed，已在 Humble/Jazzy CI 获得实际集成测试证据。** 这不是用户 VM 验证，也不代表真实 Point-LIO backend 或真实 sensor/map context 已实现。
- 下一步用户 VM 拉取 nav 后，在独立构建目录进行全新 colcon build/test（不得清理仓库工作区或 kernel audit 资产），确认三个 launch tests 均实际执行。随后补 ROS 层 state/covariance/readback 各阶段失败注入、完整 operation trace/readback 断言；再设计 initialization quality-gate 的受控输入接口。只有这些通过后，才进入固定 Point-LIO pin 的具体 backend 设计。
- 仅 nav 分支；不创建新分支、不合并 main；不修改固定 Point-LIO upstream pin；不触碰 VM 未提交审计资料及 Linux kernel audit 资产。

## ROS adapter 注入 ResetCoordinator 与 test-only FakeBackend（2026-11-29 / v0.3.360）

- 已在 robodog_localization_ros 生命周期节点构造边界增加内部 backend + candidate resolver 注入 seam。生产入口仍使用默认空 backend/resolver；没有增加 ROS 参数或服务字段来传入 filter state、covariance、provenance、test-only 标志或审批布尔值，因此生产节点在未显式组装真实 backend 时仍 fail-closed，合法 Reset 请求继续返回 BACKEND_UNAVAILABLE。
- 当内部组装 coordinator 时，Reset service 已实际调用 ResetCoordinator::reset(candidate)，并将 core snapshot 映射到 LocalizationStatus/Reset response：成功只表示 reset 提交完成，phase 为 WAITING_FOR_INITIALIZATION、output_enabled=false；coordinator 拒绝/部分失败则读取其状态，FAULTED 映射为 RESET_BACKEND_FAILURE，输出门控保持关闭。reset response 在 coordinator 同步后回填 epoch/phase/output，避免返回旧快照。
- 新增仅在 BUILD_TESTING 下编译/安装的 test-only fake backend executable；其 candidate resolver 只接受固定 synthetic-test-profile + synthetic-test-policy，在进程内部构造 24/30 DOF 测试向量与单位对角协方差，标记 SyntheticTestFixture / test_only=true。该 resolver 不进入生产 executable 编译分支，fake backend 不由 ROS client 控制。
- 新增 ROS launch integration test：验证 fake backend 请求实际推进 epoch=1、状态停留在 WAITING_FOR_INITIALIZATION、output gate 仍关闭；重复 request ID 返回缓存成功结果；等待初始化期间第二次 reset 被 core 拒绝；不匹配测试 profile 被拒绝；stale epoch 被拒绝；status 反映当前 epoch/phase/backend flags。
- 新增 test-only context-failure executable 与 launch test：FakeBackend 在 context reset 阶段注入失败，验证 service 返回 RESET_BACKEND_FAILURE、epoch 不提交（仍为 0）、phase=FAULTED、output_enabled=false，且 status 保持 FAULTED。该故障路径仍只是 fake seam，不代表真实 Point-LIO context 清理验证。
- Diagnostics/status 现区分 backend disconnected、coordinator 可用和 coordinator FAULTED；FAULTED 时 reset_backend_available=false，diagnostic level=ERROR。未新增 Odometry、TF、Twist、Nav2 输入或运动命令发布器；当前仍只发布 diagnostics/status。
- 代码提交链（均在 nav）：adapter 注入 a6909bc，服务响应与类型修正 40f8593，test-only fake target 6e64860，安装规则 77516bf，FakeBackend reset launch test 38a4c64，context failure 注入 7a994e5，failure target/test 95bfbc4、8132a0d，FAULTED diagnostics/status 映射 b1948e4。
- 验证状态：本轮只写入 GitHub，尚未由 CI 或用户 VM 构建/运行。不得将新 fake-backend launch tests 标记为通过；下一个 Gate 是检查 Humble/Jazzy CI 是否真正运行两个新增 launch tests（含 Ran 1 test）并修复编译/测试问题，然后由用户 VM 在独立 build 路径重新 build/test。若 CI/VM 编译成功，再补 state/covariance/readback 阶段 ROS 故障注入与更完整 status 断言。
- 重要边界：目前没有 ROS service 完成初始化质量 Gate 的接口；fake 测试明确验证 output 仍关闭。没有真实 Point-LIO backend、profile database、MID-360 calibration、sensor/IMU/scan queues、Odometry/TF、robot_localization 或 Nav2 集成。不能把 fake backend 的提交成功/故障行为当作真实估计器验证。
- 仅 nav 分支；不创建新分支、不合并 main；不修改固定 Point-LIO upstream pin；不触碰 VM 未提交审计资料及 Linux kernel audit 资产。

## Jazzy VM Reset service/status 实际运行验证通过（2026-11-29 / v0.3.359）

- 用户 VM 已从隔离安装空间 `/tmp/robodog_nav2_reset_ctrl_build/install` source 并启动 `robodog_localization_ros`。本次消息未附 colcon build/test 完整日志，因此本条只记录实际可观察到的运行时验证，不补记本轮 VM build/test 结果；此前 CI Humble/Jazzy 的构建与 launch integration test 通过记录仍有效。
- Lifecycle 初始状态为 `unconfigured [1]`；configure、activate 均返回 `Transitioning successful`。激活后 `/localization/status` 实际输出：epoch=0、mode=0（UNSPECIFIED）、phase=0（UNINITIALIZED）、output_enabled=false、backend_connected=false、reset_backend_available=false。
- 服务类型可被 ROS graph 发现：`robodog_localization_interfaces/srv/ResetEstimator`。调用 `/robodog_localization_adapter/reset_estimator`，request_id=`vm-reset-check-001`、expected_epoch=0、target_mode=1，实际 response：accepted=false、current_epoch=0、phase=0、output_enabled=false、reason=`BACKEND_UNAVAILABLE`。
- 请求后再次读取 `/localization/status`，epoch/mode/phase/output/backend flags 均未变化，`last_error_code=BACKEND_UNAVAILABLE`。证明当前 no-backend service 的拒绝路径在 Jazzy VM 上可运行，并且没有因请求而打开输出门控或推进 epoch。
- `ros2 node info` 确认业务 publishers 仅为 `/diagnostics/robodog_localization` 与 `/localization/status`；其余为 ROS 参数事件、lifecycle transition、rosout 基础设施。service server 列表包含 reset_estimator 与标准 lifecycle/parameter/type-description 服务。未观察到 Odometry、TF 或 motion command publisher/action。
- 用户随后执行 deactivate 与 cleanup，两次均返回 `Transitioning successful`。
- 终端粘贴中 reset service 命令与后续 `ros2 node info` 命令有字符拼接/显示错乱，但 service request/response 和 node info 均有完整有效输出；不影响以上证据。请求返回前的 “waiting for service to become available...” 是 ROS CLI 等待服务发现，不是请求失败。
- **结论：Jazzy VM 上 lifecycle + LocalizationStatus + Reset service 的 no-backend fail-closed 运行路径已得到用户实机（VM）证据。** 尚未证明真实 estimator backend、ResetCoordinator 端到端接入、profile/policy resolver、serialized reset barrier、Point-LIO state/covariance/context reset/readback、generation fencing、初始化门控、Odometry/TF、ARM64 或真机安全。
- 下一步进入 test-only fake backend 集成：先在 adapter 中建立明确的 backend 注入边界与测试替身，不让 ROS client 传入 state/covariance/审批字段；覆盖 coordinator reset 顺序、部分失败转 FAULTED、output gate 保持关闭、generation stale rejection、成功 reset 后仍需 initialization gate 才能 TRACKING。完成 fake backend 证据后，再设计 pinned Point-LIO backend。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 未提交审计资产。

## ROS Reset Interfaces/服务端 Humble 与 Jazzy CI 实际断言通过（2026-11-29 / v0.3.358）

- 修正 publisher graph 检查后，专用 `Localization ROS adapter CI` run `46260836849`（run #16）最终 conclusion=success；Humble/Ubuntu 22.04 与 Jazzy/Ubuntu 24.04 两个 job 均 success。
- 两个 matrix job 均从 colcon 依赖顺序构建成功：`robodog_localization_core`、`robodog_localization_interfaces`、`robodog_localization_ros`，共 3 packages。
- Humble launch test 日志明确：`Ran 1 test in 0.130s`、`OK`，CTest 1/1 passed，colcon test-result 2 tests, 0 errors, 0 failures。Jazzy 明确：`Ran 1 test in 0.494s`、`OK`，CTest 1/1 passed，colcon test-result 2 tests, 0 errors, 0 failures。
- 该测试实际执行 lifecycle configure/activate/deactivate/cleanup；诊断和 transient-local status 发布；epoch=0、mode=UNSPECIFIED、phase=UNINITIALIZED、output=false；Reset 请求的空/超长 ID、未知 mode、旧 epoch、合法但 backend unavailable、同 ID 同 payload 去重、同 ID 不同 payload conflict；publisher graph 必须存在 diagnostics 和 LocalizationStatus publisher，并禁止 Odom/Pose/Twist/TF/运动命令输出 topic/type。
- 追溯并修复了两类测试问题：先将测试 class 改为 unittest.TestCase，确保 launch_testing 真正发现并执行测试；随后把 publisher graph 断言从“严格等于两项”改为“必需发布器存在且定位/运动输出明确禁止”，避免将 ROS infrastructure publisher 错当业务输出。Run #13 虽然 green 但实际 Ran 0 tests；run #14/#15 因严格 graph 断言失败；这些都不计入本次通过证据。
- 主要修复提交：测试发现机制 `26492a8f8b941d810fefd098c05896a84f2a13fa`；publisher graph 断言 `0c0115c62b66e56eeb76e299d87cb7a44a42e00d`。CI 结果链接：`https://github.com/rexyll/robdog_nav2/actions/runs/46260836849`。
- **当前结论：ROS Reset wire interface + no-backend fail-closed service/status shell 在 Humble/Jazzy CI 中构建和 launch integration test 通过。用户 VM 验证尚未执行。** 该结果不证明真实 Point-LIO/backend reset、profile resolver、serialized reset barrier、generation fencing、真实状态 readback、传感器融合、Odometry/TF、ARM64 或真机安全已实现/验证。
- 下一步由用户 VM fast-forward 更新 `nav` 后，在隔离 `/tmp/robodog_nav2_build` 路径重建并运行 colcon test，再运行节点检查 LocalizationStatus 和 Reset service；预期合法 reset request 返回 `BACKEND_UNAVAILABLE` 且 epoch/phase/output gate 保持原状。保留 VM 仓库内未提交文件与 kernel audit 资产，不使用 git clean/reset，不清理现有临时构建目录。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin。

## launch_testing 实际断言执行与 publisher graph 断言修正（2026-11-29 / v0.3.357）

- 将 launch test 类改为 `unittest.TestCase` 后，run `46260583225`（Humble/Jazzy）已实际执行 `test_lifecycle_reset_control_and_fail_closed_status`，日志各显示 `Ran 1 test`。接口包与 core/ROS adapter 三包构建均成功。
- 两个发行版实际测试均在最后的 publisher graph 严格等值断言失败（源文件 line 198），此前 lifecycle、diagnostics/status、Reset service 返回、epoch/phase/output gate、request ID 长度、unsupported mode、stale epoch、backend unavailable、duplicate response 和 ID conflict 断言均已通过并推进至 publisher 检查。
- 原断言要求节点 publisher map **仅且恰好等于** diagnostics 与 LocalizationStatus 两项；但 ROS 2 节点图可能包含参数事件、生命周期转换、rosout 等 infrastructure endpoints。用户先前实际 `ros2 node info` 已观察到这些基础设施项，因此不应将它们误判为定位输出，也不应依赖 graph 中只有业务 publisher 的假设。
- 已将测试改为：必须存在 diagnostics 和 LocalizationStatus 两个准确 topic/type；同时显式拒绝 `/odom`、`/tf`、`/cmd_vel` 等约定 topic，以及 `nav_msgs/Odometry`、Pose/Twist、`tf2_msgs/TFMessage` 等输出类型。修正提交 `0c0115c62b66e56eeb76e299d87cb7a44a42e00d`。
- 本次调整还未得到新 CI 结果；上轮 CI 失败不能标为通过。新的 push 已再次触发 Humble/Jazzy adapter CI，必须以该轮实际 `Ran 1 test` 且测试通过为准。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO pin，不触碰 VM 未提交审计资产。

## launch_testing 测试发现问题识别与修正（2026-11-29 / v0.3.356）

- 第一轮 Reset service/status ROS adapter CI（run `46260392483`）Humble 与 Jazzy 两边构建步骤启动；Humble 日志确认 `robodog_localization_interfaces` 与 adapter/core 共 3 packages 编译完成，CTest 报告 launch test target 1/1 Passed。
- 进一步检查真实 launch_testing 日志时发现 pytest 输出为 `Ran 0 tests`，节点启动后立即收到 SIGINT。故此前 CTest 1/1 仅证明 runner 命令结束码为 0，**没有执行 TestCase 中的实际断言**；该轮不能作为 reset service/status 行为测试通过证据。CI run 的总体绿色结论不代表 launch assertions 已执行。
- 已将 `src/robodog_localization_ros/test/test_localization_adapter.launch.py` 的测试类改为继承 `unittest.TestCase`，并把 setup/teardown hooks 改为 unittest 标准的 `setUpClass/tearDownClass/setUp/tearDown`，确保 launch_testing 可收集测试方法。修正提交 `26492a8f8b941d810fefd098c05896a84f2a13fa`。
- 修正后新触发 Localization ROS adapter CI run `46260583225`（run number 14）与通用 ROS 2 package CI run `46260583254`；写入本条时 adapter CI 两发行版 job 仍在 queued。必须检查日志确实显示 `Ran 1 test`（或等价的单个 unittest 执行证据）和所有 reset/status assertions 执行，再记录通过。
- 本轮只确认接口生成与 C++ adapter 在 Humble 上编译成功；Jazzy 新轮及实际 test assertion 执行仍未确认。用户 VM 尚未拉取新 service/status 实现。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不改动固定 Point-LIO pin，不触碰 VM 未提交审计文件。

## ROS 2 Reset Interfaces 与无 Backend Fail-Closed 服务端第一版实现（2026-11-29 / v0.3.355）

- 新增 ROSIDL 包 `src/robodog_localization_interfaces`：
  - `srv/ResetEstimator.srv`：request_id、expected_epoch、target_mode、calibration_profile_id、initialization_policy_id；response 提供 accepted、request_id、current_epoch、phase、output_enabled、reason。请求不接受客户端写入 filter state/covariance 或标定/初始化审批布尔值。
  - `msg/LocalizationStatus.msg`：固定 mode/phase 数值常量、stamp、epoch、mode、phase、output_enabled、backend_connected、reset_backend_available、active_request_id、last_error_code。
- `robodog_localization_ros` 已依赖接口包并新增 reset service server（默认 `/robodog_localization_adapter/reset_estimator`）和 transient-local status publisher（默认 `/localization/status`）。Reset service 在 lifecycle configure 时创建，cleanup 时销毁；diagnostics/status publisher 在 activate 时启用，deactivate 时关闭。
- 当前 no-backend shell 将 epoch 固定为 0、mode=UNSPECIFIED、phase=UNINITIALIZED、output_enabled=false。服务依次校验 request ID（1–128 bytes）、target mode、expected epoch；格式/模式/epoch 错误分别返回 `INVALID_REQUEST_ID`、`UNSUPPORTED_MODE`、`STALE_EPOCH`，其余合法请求返回 `BACKEND_UNAVAILABLE`。所有拒绝均不修改 epoch/phase/output gate，不创建 candidate、不调用 ResetCoordinator/backend。
- 实现进程内 request ID 去重缓存：最多保留 256 个最近插入的不同 ID；同 ID 同 payload 返回缓存 response；同 ID 不同 payload 返回 `IDEMPOTENCY_CONFLICT`。缓存不跨进程重启，不等同 durable exactly-once。当前 SingleThreadedExecutor 且无 reset transaction，因此尚未实现 backend 场景下的 BUSY 队列/serialized reset barrier。
- 扩展 launch integration test，覆盖 diagnostics/status、初始 epoch/mode/phase/output gate、empty/oversized ID、未知 mode、stale epoch、backend unavailable、duplicate/idempotency conflict，以及 publisher graph 只包含 diagnostics 和 LocalizationStatus（不含 Odometry/TF/motion publisher）。具体代码已提交，测试结果以 CI 为准。
- 专用 `Localization ROS adapter CI` 已将接口包路径纳入 push/PR trigger；由 adapter 包依赖自动纳入接口包构建，继续在 Ubuntu 22.04/Humble 和 Ubuntu 24.04/Jazzy 双矩阵运行。当前这轮 CI 对提交 `5ff53a59` 的两个 job 曾观测为 in_progress，尚未取得最终结论；不能标记为 CI 通过。
- 关键代码/接口提交：service shell `a641eb6`；依赖/CMake `da81fbc`、`9bf6555`；integration tests `ba7bbb2`、参数修正 `a8719ad`；CI/launch/README `5ff53a5`、`f5e0a9a`、`ba28c61`；接口定义文件已分别创建于同一提交链。契约与包目录说明已同步更新。
- **尚未由用户 VM 拉取、重新构建或运行新 service/status 集成**；此前通过的 VM 证据仅覆盖旧 diagnostics-only 节点。下一步先检查本轮 Humble/Jazzy CI；通过后让用户在隔离 build 目录重新 build/test 并验证 service/status topic。若 CI 失败，先按首个真实编译/测试错误修复，再要求 VM 验证。
- 下一阶段（待本版验证通过）再实现 test-only fake backend adapter：把 ResetCoordinator 注入生命周期服务端，验证 state→covariance→context→readback 层次、失败 FAULTED、output gate、generation fencing 与 initialization gate。真实 Point-LIO backend 仍后置，生产输出保持关闭。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 仓库内未提交文件及 kernel audit 资产。

## ROS 2 Reset 控制面契约设计基线建立（2026-11-29 / v0.3.354）

- 基于 diagnostics-only adapter 的用户 Jazzy VM 生命周期/诊断验证通过结果，新增设计文档 `docs/localization/ros_estimator_reset_control_contract.md`。
- 确立 ROS 控制面不得允许任意客户端直接写入 24/30 DOF state、covariance、标定有效布尔值或初始化通过标志；这些必须由 backend candidate factory 与本地经过 hash/设备身份校验的 profile/policy 提供。现有 C++ `ResetCandidate` 继续作为内部接口。
- 拟新增独立 `robodog_localization_interfaces` rosidl 包，提供 ResetEstimator.srv（request_id、expected_epoch、target_mode、calibration_profile_id、initialization_policy_id）和 LocalizationStatus.msg。服务 accepted 只代表请求进入串行 reset executor，不代表 TRACKING；状态消息不暴露原始 state/covariance。
- 明确 compare-and-swap epoch、request id 幂等、重复请求冲突、并发 BUSY、FAULTED 拒绝、profile/policy 本地解析、backend unavailable fail-closed 等语义；任何部分 reset/readback/context 清理失败都进入 FAULTED，输出关闭。
- 当前 ROS adapter 没有真实 backend，故首个服务端实现只能拒绝请求并报告 BACKEND_UNAVAILABLE，不改变 epoch/phase/output gate；fake backend 仅进入测试 target，不进入生产 bringup。
- 文档提交：`1eadfb5cc00e2a9742a826119a99cee8d562da82`。**本条为接口设计基线，不代表 rosidl package、service server 或测试代码已实现。**
- 下一步按契约实现 interfaces 包并纳入 Humble/Jazzy CI；随后实现无 backend 的 fail-closed service server，再增加 request validation、幂等、并发、status 与 lifecycle teardown 测试。之后通过 test-only fake backend 验证 coordinator 集成，再设计固定 Point-LIO pin 的具体 backend。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 仓库内未提交文件及 kernel audit 资产。

## ROS 2 定位适配器 Lifecycle/Diagnostics 用户 Jazzy VM 验证通过（2026-11-29 / v0.3.353）

- 用户在保持 launch 进程运行的第二个终端，source Jazzy 与 `/tmp/robodog_nav2_build/install/setup.bash` 后执行生命周期验证。初始状态为 `unconfigured [1]`；configure 与 activate 均返回 `Transitioning successful`。
- 收到 `/diagnostics/robodog_localization` 的 DiagnosticArray：status level 为 `\x01`（WARN），name 为 `robodog_localization_ros/backend`，message 为 `backend_not_connected; estimator_output_disabled`，hardware_id 为 `not_connected`。
- 字段实测值：`backend_connected=false`、`reset_backend_available=false`、`estimator_output_enabled=false`、`odometry_published=false`、`tf_published=false`、`motion_commands_published=false`、`core_linked=true`、`integration_stage=lifecycle_diagnostics_shell`。符合无真实 backend 时保持 fail-closed 的预期。
- `ros2 node info` 显示 diagnostics publisher，以及 ROS 2 基础设施 publisher `/parameter_events`、`/robodog_localization_adapter/transition_event`、`/rosout`；没有 Odometry、TF 或运动命令 publisher。参数事件、生命周期转换事件和日志 publisher 不属于定位输出。
- deactivate 与 cleanup 均返回 `Transitioning successful`。结合此前本地 Jazzy VM colcon 两包构建、install setup source、package discovery 和 launch 启动成功，**定位适配器 diagnostics shell 的第一阶段用户 VM 验证通过**。
- 用户粘贴的 DIAGNOSTICS 段命令文本显示为 `ros2 lifecycle set ... cleanupate`，与其后 DiagnosticArray 输出不一致，疑似复制/粘贴文本错位；以实际收到的消息内容作为诊断发布证据，但不把该命令行文本视为可靠命令记录。
- 验证范围仅限 ROS 2 lifecycle shell 和 diagnostics，不代表 ROS reset service/action contract、epoch/generation barrier、真实 backend、Point-LIO reset/readback、传感器融合、Odometry/TF、ARM64 或真机验证已完成。
- 下一阶段进入 ROS reset contract 与 epoch/generation 控制面设计和实现：先定义消息/服务契约、状态机与拒绝条件，再加入 executor/barrier、输入输出 gate、backend injection seam 和故障测试；生产估计器输出继续关闭。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 仓库内未提交文件及 kernel audit 资产。

## ROS 2 定位适配器在用户 Jazzy VM 构建与 launch 启动通过（2026-11-29 / v0.3.352）

- 用户在 Ubuntu 24.04 / ROS 2 Jazzy VM 使用隔离目录 `/tmp/robodog_nav2_build`，权限检查通过：`/tmp` 为标准 1777 sticky directory，构建目录由普通用户 `earl` 拥有，写入测试通过；无需 sudo。
- 首次构建命令因 `--log-base` 放在 `build` 子命令之后而被 colcon 参数解析器拒绝；调整为全局参数位于 `colcon` 后、`build` 前后，随后构建成功。该错误与文件权限无关。
- 用户实际执行：`colcon --log-base "$BUILD_ROOT/log" build --packages-up-to robodog_localization_ros --build-base "$BUILD_ROOT/build" --install-base "$BUILD_ROOT/install"`；结果 `robodog_localization_core` 与 `robodog_localization_ros` 均 Finished，Summary: 2 packages finished。
- `$BUILD_ROOT/install/setup.bash` 存在且 source 成功；`ros2 pkg prefix robodog_localization_ros` 返回 `/tmp/robodog_nav2_build/install/robodog_localization_ros`。
- 用户实际运行 `ros2 launch robodog_localization_ros localization_adapter.launch.py`，launch 正常启动并报告 `localization_adapter_node` process started（PID 91195）。这证明当前 VM 的构建、安装空间加载、包发现和 launch 启动链路通过。
- **尚未验证 lifecycle configure/activate/deactivate/cleanup、diagnostics 内容及 publisher graph。** launch 进程仍需保持运行；下一步在第二个终端重新 source Jazzy 与 `/tmp/robodog_nav2_build/install/setup.bash`（shell 环境变量不跨终端继承），执行 lifecycle 和 diagnostics 验证。预期只发布 DiagnosticArray，不得出现 Odometry、TF 或运动命令 publisher。
- 该 VM 证据仅覆盖 Jazzy x86 VM 软件构建与节点启动，不代表 Point-LIO backend、真实传感器、Lite3 SDK、ARM64 或真机行为已验证。临时构建位于 /tmp，系统重启或清理后可能消失；不将其作为长期产物。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 仓库内未提交文件及 kernel audit 资产。

## ROS 2 定位适配层第一阶段骨架已建立（2026-11-29 / v0.3.350）

- 新增独立 ROS 2 包 `src/robodog_localization_ros`，采用 `rclcpp_lifecycle::LifecycleNode`，提供可配置 diagnostics topic 和 lifecycle configure/activate/deactivate/cleanup 生命周期。
- 新节点激活后以 1 Hz 发布 `diagnostic_msgs/DiagnosticArray`，明确报告 `backend_connected=false`、`reset_backend_available=false`、`estimator_output_enabled=false`、`odometry_published=false`、`tf_published=false`、`motion_commands_published=false`。WARN 是当前未接入后端的预期状态，不是定位算法运行失败。
- 保持 `robodog_localization_core` ROS-independent：新增 standalone CMake install/export package config，ROS 包通过导出的 `robodog_localization_core::robodog_localization_core` target 链接，不向核心引入 ROS 头文件或运行时依赖。
- 新增 launch 与 README，说明 lifecycle 手动转换、诊断观察方法和明确安全边界。该节点不创建 Odometry/Pose/Twist/TF/Nav2 输入，不产生合成测量，不启动 Point-LIO/传感器/Gazebo，不发布运动命令。
- **CI 验证：** GitHub Actions `Localization ROS adapter CI` 在 Ubuntu 22.04/ROS 2 Humble 与 Ubuntu 24.04/ROS 2 Jazzy 两个矩阵均成功；从 colcon 依赖顺序构建并安装 `robodog_localization_core`（含导出的 CMake target/config）和 `robodog_localization_ros`，随后 lifecycle launch test **1/1 passed**。测试实际执行 configure→activate，收到 WARN 诊断并逐项检查 backend/reset/output/Odometry/TF/motion-command 标志，确认节点唯一 publisher 是 diagnostics topic，再执行 deactivate→cleanup。运行记录：`https://github.com/rexyll/robdog_nav2/actions/runs/46257345322`。
- **用户 VM 验证仍待执行：** CI 不替代用户 Jazzy VM 的独立构建/运行。下一步由用户在 VM 拉取 `nav`，使用隔离的 `/tmp` build/install/log 路径执行 `colcon build`、`colcon test`，再实际启动 lifecycle 节点核对 diagnostics 和 publisher graph；不清理仓库现有 build/log，也不启动传感器或运动节点。
- 后续实现顺序：定义 ROS reset 请求/响应契约与 epoch/generation 状态消息；实现 executor/barrier 与输入/输出 gate；实现可注入的 backend seam 和故障/读回测试；再只读审计固定 Point-LIO pin 的真实对象/队列/锁结构，设计具体 backend。生产 backend 未实现前保持输出关闭。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不修改固定 Point-LIO upstream pin；不触碰 VM 未提交文件和内核审计资产。

## Point-LIO 默认 POC 工作区确认不存在（2026-11-29 / v0.3.331）

- 用户 VM 实测 `$HOME/robodog_nav2_ws`（即 `/home/earl/robodog_nav2_ws`）不存在；因此默认 Point-LIO POC 工作区、其源码 checkout 和本地构建结果均未建立/未能确认。
- 与此前 `src/`、`navigation/` 下无 Point-LIO/Livox 源码目录及 `ros2 pkg prefix point_lio` 返回 Package not found 的结果一致：当前 VM 不具备可直接运行的本地 Point-LIO POC。
- 仓库保留准备/构建/轨迹记录脚本及既有 CI/设计文档证据，但它们不能替代 VM 本地源码、构建、MID-360 数据回放或真实设备验证。
- 用户粘贴的检查命令末尾有终端粘贴损坏，但核心 `if [ -d "$WS" ]` 检查输出明确为 `DEFAULT POC WORKSPACE DOES NOT EXIST`，该结论可采信。
- 不自动创建工作区、不 clone、不安装 SDK、不调用 apt/rosdep、不构建 Point-LIO；需等输入契约和 POC 复现 Gate 定义完成后再单独批准。
- 定位架构阶段暂以 Point-LIO 为候选研究路径而非已具备依赖；局部状态估计接口先保持算法无关，不能因当前未安装而将 Point-LIO 从长期候选中删除。
- 下一步从仓库已有 `frames_and_localization.md`、ADR-0001、GNSS interfaces/quality/time、Lite3 telemetry contract 和 Point-LIO POC 文档整理统一输入契约矩阵，明确每路输入的测量语义、时间域、frame、单位、covariance、质量门控、更新率、dropout/recovery、TF authority、证据等级及未决项；再设计 estimator adapter 边界。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；保留所有工作区未提交文件。

## Point-LIO POC 本地路径盘点（2026-11-29 / v0.3.330）

- 用户 VM 的 `find src navigation -maxdepth 4` 未发现名称匹配 `*point*lio*` 或 `*livox*` 的源码目录。
- 仓库中存在 `scripts/prepare_point_lio_intel_ros2.sh`、`scripts/build_point_lio_jazzy.sh` 和 `scripts/record_point_lio_odometry_tum.py`；定位设计文档 `docs/localization/frames_and_localization.md` 与 ADR-0001 均存在。
- 已审阅构建脚本：Point-LIO 工作区默认路径是 `$HOME/robodog_nav2_ws`（可通过第一个参数覆盖）；Livox SDK2 源码默认放在工作区外的 `$HOME/robodog_nav2_ws_external`。准备脚本会 clone 固定 upstream 并应用 Intel 三个 patch；构建脚本会构建/安装 SDK2 到系统路径、执行 rosdep/apt update 并构建 Livox ROS Driver2 与 Point-LIO。**这些脚本具有网络、文件系统和系统级副作用，本轮未执行，也不得仅为盘点而执行。**
- 用户本轮检查的候选目录为 `~/workspace/robodog_nav2_ws`、`~/workspace/point_lio_ws`、`~/workspace/robodog_nav2_ws`，未发现已显示的 POC 工作区；但未检查脚本真正默认的 `~/robodog_nav2_ws`。此外，用户粘贴的 shell 循环末尾有明显粘贴/语法损坏，故不能据该输出确认全部候选路径均已检查。
- 下一步只读检查 `$HOME/robodog_nav2_ws` 的目录、Git 状态、Point-LIO/Livox checkout 与 lock file；如果不存在，记录为未准备，而不是自动 clone/build。随后审阅 POC README/CI workflow 和录制脚本，明确当前 POC 输出 topic、frame、covariance 与数据采集边界。
- 现有 ADR-0001 仍为 Proposed；不得在缺少 Lite3 真机里程计、真实 MID-360 数据、双目标定和 GNSS handoff 证据时升级为 Accepted。
- 仅 `nav` 分支；不创建新分支、不合并 `main`。保留工作区所有既有未提交文件和审计目录。

## 本轮定位相关仓库资产与 VM 软件盘点（2026-11-29 / v0.3.329）

### VM 基线（用户实测）

- 分支 `nav`，HEAD 与 `origin/nav` 同为 `7fe419e`（本轮盘点时）；工作区存在既有 `.gitignore` 修改、kernel-source-audit 未跟踪目录/文件和 log 证据。均保留，不执行 reset/clean/覆盖。
- `colcon list` 共发现 9 个构建单元：8 个 ROS 2 包（bringup、description、GNSS interfaces/quality/time/transport、Lite3 bridge、TF fixture）+ 1 个独立 CMake 工程 `navigation/ubx_rtcm_stream`。后者不是 ROS 2 节点包。
- 用户 VM 已安装并由 `ros2 pkg prefix` 确认位于 `/opt/ros/jazzy`：`robot_localization`、`nav2_bringup`、`slam_toolbox`。Nav2 核心包亦出现在 `ros2 pkg list`。
- `point_lio` 未出现在 `ros2 pkg list`，`ros2 pkg prefix point_lio` 返回 Package not found。此结果只说明当前 VM ROS 环境未发现已安装/overlay 的 point_lio package，不否定仓库已有 POC 设计/脚本或 GitHub Actions 的构建证据。
- 用户粘贴的末尾 shell 命令在反斜线空格与终端粘贴处损坏（`doneros2 ...`），但前面的 Git、colcon、package list 和四个 prefix 结果可独立采信；无需重做已成功部分。

## GNSS ROS 运行时链路源码复核（2026-11-29 / v0.3.332）

- 用户 VM `ros2 pkg executables` 已确认以下 ROS 2 可执行入口已安装/可发现：`gnss_usb_transport_node`、`gnss_receiver_time_node`、`gnss_observation_node`、`gnss_rtk_quality_node`、`host_time_sync_node`。这仅证明安装的 entry point 可发现，不证明节点当前运行、设备已连接或数据流已通过。
- `robodog_gnss_time/setup.py` 将 receiver-time、observation、RTK quality、host-time sync 节点注册为 console scripts；`robodog_gnss_transport` 构建 USB ingress 节点。
- 首选 raw ingress 链路（源码/README 复核）：USB transport 发布 `/gnss/ingress`；`gnss_receiver_time_node` 消费 ingress，维护 receiver time mapping，并发布 `/gnss/receiver_time` 与完整 epoch observation `/gnss/observation`；`gnss_rtk_quality_node` 默认订阅 `/gnss/observation` 并逐 observation 发布 `/gnss/quality`。解码流备用节点 `gnss_observation_node` 订阅四类 NAV topic + receiver time，默认发布 `/gnss/observation_decoded`，不应与首选 raw path 混用为双重 authority。
- `GnssObservation` 字段包含 GPS week/iTOW、process session、USB connection generation、receiver GPST source timestamp/source clock ID、host monotonic receive timestamp、位置、NAV status、carrier solution、position covariance 和 UTC/leap 可选元数据；`GnssQualityStatus` 复用完整 observation identity，支持精确 epoch join。
- `gnss_rtk_quality_node` 对无数据先发布 identity-free `no_data` sentinel；每个 observation 发布带身份的质量决策。质量 Gate 默认要求固定解连续样本、freshness、坐标/协方差合法性和跳变合理性；当前参数阈值仍是开发默认值，需实测标定。
- `RosObservationQualityJoinAdapter` 已实现 observation/quality 精确身份 join，但 README 明确尚未接入 NavSatFix publisher；当前无 NavSatFix 输出、无 robot_localization 输入连接、无 GNSS 驱动到定位 TF 的闭环。Host clock policy、trusted leap source、UTC 映射、天线 frame/lever-arm TF readiness 等仍是 NavSatFix handoff 前置 Gate。trusted leap source 默认 allowlist 为空，必须保持 fail-closed。
- `host_time_sync_node` 发布 `/gnss/host_time_sync` 的只读主机时钟证据；不能据此推断真实 PHC/PTP/Chrony 配置已验证。
- `mock_bringup.launch.py` 是 mock bringup；当前未发现统一 GNSS hardware bringup launch 将上述节点参数化、按依赖顺序启动并检查设备身份/连接状态。VM 本轮仅检查可执行文件和接口，未启动 GNSS 节点、未连接 F9P、未采集真实 UBX/RTCM 数据。
- 下一步只做只读 ROS graph/runtime 盘点：检查当前 node/topic graph、节点是否已运行、各 GNSS topic 类型及 publisher/subscriber count；不启动 USB transport（避免无设备时启动失败或误触发设备生命周期），不更改 trusted leap allowlist，不发布 NavSatFix，不接入 EKF。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；保留 VM 未提交文件和审计目录。

## GNSS / 定位 ROS Graph 运行态核查（2026-11-29 / v0.3.333）

- 用户 VM 本轮 `ros2 node list` 输出为空；`ros2 topic list -t | grep -E 'gnss|NavSatFix'` 无匹配；`/gnss/ingress`、`/gnss/receiver_time`、`/gnss/observation`、`/gnss/observation_decoded`、`/gnss/quality`、`/gnss/host_time_sync` 均返回 Unknown topic；定位节点 grep 无匹配。
- 因此目前只能确认 GNSS console entry points 和 ROSIDL interfaces 已安装/可发现；本轮没有任何可见 ROS 节点或 GNSS graph endpoint，不能声称 GNSS 节点正在运行、USB 数据链路已建立、质量 Gate 已执行或 GNSS 已接入 robot_localization。
- 该结果是空闲 ROS graph 的运行态快照，不是 GNSS 算法、驱动、设备或质量 Gate 的失败测试；用户没有启动节点，本轮也未尝试启动。
- 下一阶段先建立统一定位输入契约和架构边界，不通过启动设备节点来“制造”运行态证据。设计按局部连续状态（odom→base_link）、全局修正（map→odom）、观测源与质量/时间 Gate 分层；明确唯一 TF authority、禁止 mock 与真实数据混用、禁止相关估计量重复融合。
- 对每路输入建立矩阵：传感器/数据源、测量物理量、measurement timestamp 与 clock domain、host monotonic receive time、frame/外参、单位、协方差/不确定度、质量状态、更新频率、延迟/乱序、dropout/reconnect、authority、下游消费方、证据等级与待确认项。
- GNSS 继续保持 fail-closed：trusted leap source allowlist 为空；没有 NavSatFix publisher 和 EKF handoff；没有 F9P 实物/真实 UBX/RTCM 数据；不启动 USB transport、不发布定位输入、不接入 EKF。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；保留 VM 未提交文件和审计目录。

## Point-LIO Odometry twist/covariance 发布缺口补充（2026-11-29 / v0.3.339）

- 进一步检查固定 Point-LIO upstream `97b0042e397ec71c327966abebff9b4b7e2c154a` 的 `set_posestamp()` 和 Intel ROS2 patch `0001`：`set_posestamp()` 只写 pose.position 与 pose.orientation；没有写 Odometry twist.linear/angular，也没有写 pose/twist covariance。发布的 `/aft_mapped_to_init` 因此包含默认零 twist 和零 covariance。
- Point-LIO 内部 ESEKF 有速度状态和 covariance，不代表 ROS Odometry 已导出；当前 ROS 发布链未做内部速度/协方差到 ROS 消息的映射。禁止把该 topic 当作完整可信 Nav2 odometry 或 robot_localization 输入。
- 已修订 `docs/implementation/point_lio_jazzy_poc_baseline.md` §10.3/§10.5，明确 pose/twist/covariance 全部要单独审计/映射。
- 后续若要使用 Point-LIO 输出，需要独立设计状态适配器：核对内部状态变量定义/坐标系/参考点/误差状态协方差排列，完成 body/base_link lever arm Jacobian 与 covariance 传播，填入合理 twist 和 pose/twist covariance；若无法从当前实现可靠取得，不得猜测常数或填零掩盖未知。
- 本轮只读固定 upstream 源码与 patch；未运行构建/测试/ROS 节点，未改变用户 VM。
- 仅 `nav` 分支；不创建分支、不合并 `main`；实机运动保持 fail-closed。

## Livox Driver2 build.sh 与 Point-LIO ROS 输出契约审计（2026-11-29 / v0.3.338）

- 对固定 Livox Driver2 commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的 `build.sh` 做了源码级审计：从 `<ws>/src/livox_ros_driver2` 执行时，`../../build`、`../../devel`、`../../install` 对应整个 workspace 的同名目录，脚本会 `rm -rf` 删除；同时删除/替换 `src/CMakeLists.txt`（若存在）、覆盖 Driver2 `package.xml`、临时复制 `launch_ROS2` 到 `launch`，build 后删除 `launch`，不恢复原 package.xml。属于高风险 destructive workspace script。CI 的 disposable workspace 不代表用户长期 workspace 安全。禁止在用户已有 workspace 执行该上游入口。
- 当前项目 `build_point_lio_jazzy.sh` 调用上述入口，故即使 P1 CI 已通过，也不得在用户 VM 的长期 workspace 直接执行。下一步必须提供 disposable workspace/container 隔离或实现经验证的非破坏性 Driver2 build flow，并验证 ROS2 manifest/launch/install 行为。
- 固定 MID-360 launch 示例默认 xfer_format=1、10Hz、frame_id=livox_frame、默认 BD code livox0000000001；均是上游示例值，不能直接用于实机。Driver2 publisher 使用默认 QoS；IMU frame 固定 livox_frame，IMU covariance 字段未在源码路径填充，零值不是真实噪声模型。
- 固定 Intel Point-LIO Patch 0001 的 ROS2 odometry 输出为 `/aft_mapped_to_init`，frame `camera_init`、child `body`；stamp 为 time_current 或 lidar_end_time，并广播同一 `camera_init→body` TF。ROS Odometry publish path 没有填充 pose/twist covariance，尽管内部 ESEKF covariance 存在；不得把 ROS 输出零 covariance 当可信估计不确定度。
- Point-LIO 输入 subscription 使用默认可靠 QoS（depth 200000）；odometry publisher 默认 QoS depth 1000。TUM recorder 的 RELIABLE QoS 与该 odom publisher 默认 profile 理论兼容，但 recorder 仍缺少 frame/covariance/finite pose/quaternion/measurement-age/provenance 验证。
- 详细源码审计见 `docs/implementation/point_lio_jazzy_poc_baseline.md` 第 10 节。
- 阻断项：Driver2 build destructive behavior 隔离；Livox IMU covariance/方向/单位确认；Point-LIO ROS covariance 映射；`camera_init/body` 到项目 `odom/base_link` frame adapter；唯一 TF authority；真实 bag/ROS graph QoS、stamp、frame、数据年龄验证。
- 本轮只读取固定上游 raw source 与 patch；没有执行脚本、build、apt/rosdep、启动驱动/节点或连接传感器；无 VM 文件变更。
- 仅 `nav` 分支；不创建分支、不合并 `main`；真机控制继续 fail-closed。

## Point-LIO 构建脚本与轨迹采集器静态审计（2026-11-29 / v0.3.337）

- 已只读审计 `scripts/prepare_point_lio_intel_ros2.sh`、`scripts/build_point_lio_jazzy.sh`、`scripts/record_point_lio_odometry_tum.py`、x86/ARM64/P0/P2 workflows 与 POC baseline。
- 固定来源已记录：Point-LIO upstream `97b0042e397ec71c327966abebff9b4b7e2c154a`；Intel reference `decbb06fc1b746b229957b66b92ab972e1f05609`；3 个 patch；Livox Driver2 `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`；Livox SDK2 `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`。
- prepare 脚本会创建 workspace/clone/download/apply patches，但不安装系统依赖或 build；Point-LIO checkout 有 HEAD/dirty/lock 检查。它不是纯只读操作，首次 clone 中断会留下待人工检查的目录；patch lock 没有独立 patch SHA256。
- build 脚本具有明显系统副作用：clone/checkout Driver2/SDK2；SDK2 CMake install 到全局 `/usr/local` 并运行 `ldconfig`；覆盖 Driver2 tracked `package.xml`；运行 rosdep init/update/install、apt-get update；调用 Driver2 `build.sh jazzy`。现存 SDK2/Driver2 checkout 缺少一致 dirty-tree guard，SDK2 checkout 会切换 HEAD。未执行此脚本，未对用户 VM 做任何修改。
- build workflow 在临时 CI 环境中 x86_64 Jazzy P1 和通用原生 ARM64 Ubuntu 24.04/Jazzy build 已通过；ARM64 CI 不等于 Jetson AGX Orin/JetPack 实机验证。Livox Driver2 内部 `build.sh` 尚需单独审计，不能过度承诺脚本副作用边界。
- TUM recorder 目前只输出 pose 七字段，未记录 frame/child_frame、covariance、time mode、source provenance、接收延迟和丢样；固定 RELIABLE QoS 可能与 BEST_EFFORT publisher 不兼容；未检查时间戳/pose/quaternion/covariance 有效性。输出文件以 `w` 模式创建/截断。
- 详细审计与改进要求见 `docs/implementation/point_lio_jazzy_poc_baseline.md` 第 9 节。
- 下一步：先静态审计 Livox Driver2 的 `build.sh`、launch/config 与 Point-LIO 输出 QoS/frame/covariance/TF/时间戳；随后设计 build preflight/dry-run、SDK2 workspace-local/隔离安装、manifest 变更保护和 recorder metadata/QoS 改进。不得在未授权前运行安装脚本、apt/rosdep、构建或启动节点。
- P2 UrbanLoco DB3 来源 Gate 仍阻塞；不得把用户 DB3 诊断当作官方原始 ROS1 bag 或完整回放通过。MID-360 L4 和 Lite3 L5 未完成。
- 仅 `nav` 分支；无 VM 命令、无安装、无系统修改、无真机接入、无运动命令；不创建分支、不合并 `main`。

## Lite3 公开 SDK 能力边界与本体里程计准入结论（2026-11-29 / v0.3.336）

- 复核既有固定版本公开接口审计：`docs/implementation/lite3_public_sdk_field_audit.md`、`docs/implementation/lite3_vendor_sdk_integration_assessment.md`、`docs/interfaces/lite3_vendor_confirmation_matrix.md`、ADR-0003/0004。
- 当前公开 sdk_deploy/Motion SDK 可确认 IMU、12 个关节状态、足端接触力和 RobotStatus 部分机身状态；公开 DRDDS `RobotStatus` 有 `base_rpy`、`base_angular_velocity`、joint/IMU stamp、telemetry_fresh、状态机/安全/timeout 诊断字段，10Hz；没有 base xyz、base linear velocity 或 pose/twist covariance。不能把它视为完整 `nav_msgs/Odometry`。
- DRDDS `ImuData` 包含 RPY、角速度和加速度候选字段；实际目标固件的单位、轴向、frame、采样时刻/clock domain、协方差/质量仍待确认。DRDDS `JointsData` 公开结构含 16 项数组，不能猜测它与运动关节数量/URDF 名称的映射。Motion SDK 公开接口描述的 12 个关节与 DRDDS 数组结构需按目标 SKU/固件核对，不得混为一谈。
- 接触力可作为独立原始观测，未来用于 contact/slip 研究；不等于足端位置/速度或机身里程计。厂商是否提供 contact confidence/slip indicator、接触力坐标/单位/零点/足序仍由 V-29 确认。
- Legacy Lite3_ROS Foxy 的 `/leg_odom2` 仅是历史接口参考；steady-clock stamp、child_frame_id 和 covariance 语义有风险，不能推断当前 Venture sdk_deploy 固件支持该接口。
- 更新 `docs/localization/input_contract_matrix.md` 第 7 节，明确 source capability、禁止伪造 odometry、IMU 重复融合风险、SDK_MODE/lite3_transfer 非默认只读安全边界。
- 结论：当前公开证据不足以将 Lite3 作为已验证 local odom 来源。V-06/V-07/V-08/V-10/V-11/V-12/V-28/V-29/V-32 保持开放；公开消息未定义不等于厂商私有固件绝对不存在。没有厂商书面只读 bring-up SOP 与安全流程时，不启动真实 transfer、不调用 SDK_MODE、不切换控制状态、不发运动命令。
- 如果厂商确认无可信 legged odometry，Point-LIO + MID-360 同设备 IMU 仍是首选备用 POC，但 VM 未安装、POC workspace 不存在、Orin/MID-360 实测未完成，不能作为现成定位源。
- 仅 `nav` 分支；无真机接入、无 SDK 启动、无安装或命令发布；不创建分支、不合并 `main`；保留 VM 未提交文件与审计目录。

## robot_localization VM 安装与仓库配置审计（2026-11-29 / v0.3.335）

- 用户 VM 实测：ROS Jazzy 下 `robot_localization` 位于 `/opt/ros/jazzy`，Debian 包版本 `3.8.3-1noble.20260915.182602`；`ekf_node`、`ukf_node`、`navsat_transform_node`、`robot_localization_listener_node` 均可被 ROS package index 发现。这只证明包安装/可执行入口存在，不证明节点已运行或功能配置有效。
- 用户执行的 `navsat_transform_node --help` 没有产生可用输出，后续终端粘贴出现命令拼接损坏；不把这次命令当成运行验证，也不据此判定节点失败。
- 对 `nav` 分支完整 Git tree（525 paths）只读审计：无项目 EKF/UKF/navsat YAML 参数文件；无 EKF 或 navsat 专用 launch；仅有 `mock_bringup.launch.py`、description/mock-state/mock-TF launch。Mock bringup 明确不启动 Nav2、localization、SLAM、运动控制器或命令发布器。
- 已有 `doc/Navigation/40_gnss_navsatfix_localization_handoff_contract.md` 明确记录 GNSS observation/quality 到 NavSatFix 的时钟、frame、covariance、质量与故障契约，但明确尚未实现 NavSatFix publisher、robot_localization launch、EKF 参数、TF broadcaster 或机器人控制集成。
- 已有 `docs/architecture/sensor_fusion.md`、`docs/implementation/odometry_fallback_strategy.md` 规定：可信 Lite3 legged odometry 优先；缺失时 Point-LIO + MID-360 内置 IMU 是备用 POC；若 LIO 已提供有效连续 odometry，不应为使用 robot_localization 而重复滤波；Global EKF/GNSS 方案须在时间、heading、天线杆臂和质量 Gate 通过后再实现。
- 因此当前状态：robot_localization 软件依赖已具备；项目尚无可运行的定位融合配置。ADR-0001、ADR-0004 保持 Proposed。不得因 VM 包已安装就直接创建参数、启动空 EKF 或开放 NavSatFix。
- 下一步转为输入选择与最小状态估计架构设计：先向 Lite3 当前固件接口取得证据，确认是否存在可用 legged odometry、它是否已融合 IMU、时间/frame/covariance/contact 语义；并保留 Point-LIO 为独立备选。随后基于实际来源确定 local odom owner，再单独设计 global GNSS handoff。无厂商实物证据时仅做契约/模拟测试。
- 仅 `nav` 分支；未修改 VM 工作区、未启动节点、未安装软件、未创建 EKF 配置；保留所有未提交文件与审计目录。

## 统一定位输入契约矩阵初稿（2026-11-29 / v0.3.334）

- 新增 `docs/localization/input_contract_matrix.md`，覆盖 Lite3 base/leg odometry、Lite3 IMU/joint/contact、MID-360 LiDAR/IMU、双目 RGB、ZED-F9P GNSS、host clock evidence 的测量语义、ROS 表达、时间域、frame、协方差/质量、当前证据和未决 Gate。
- 该矩阵是 Working Draft，不冻结任何未经设备资料/实测确认的 topic 名、更新率、单位、frame、协方差或驱动版本。
- 源码复核：Lite3 mock publisher 只发布 synthetic Odometry/Imu/空 JointState，协方差置大且 frame 为 mock_*；只读 topic monitor 仅测消息新鲜度，不接厂商 SDK、不发运动命令。telemetry_contract 只验证 envelope metadata/sequence，不解码厂商 payload，不能视为 Lite3 驱动。
- 源码复核：GNSS 有 raw ingress→receiver time/observation→RTK quality 的首选路径及精确 identity join；尚无 NavSatFix publisher/EKF handoff。UTC/host time/leap-source allowlist 和 antenna extrinsic 仍是关闭状态。
- 源码复核：现有架构文档明确建议厂商可信 legged odometry 优先；缺失时 Point-LIO+MID-360 内置 IMU 为候选 POC。当前 VM 的 `$HOME/robodog_nav2_ws` 不存在，VM 未安装 Point-LIO，且没有 MID-360 实物/bag/PTP 证据。Point-LIO 仍是候选，不是已部署定位源。
- 现有 ADR-0001 仍为 Proposed，ADR-0004 仍为 Proposed；本轮不升级为 Accepted。
- TF ownership 暂定为 global authority 唯一发布 `map→odom`、local estimator 唯一发布 `odom→base_link`、URDF/robot_state_publisher 唯一发布 base_link 到传感器 frame。真实定位切换时必须关闭同 child frame mock TF authority。
- 不把 `robot_localization` 预设为最终四足状态估计器。先确认各输入统计独立性、测量语义和 covariance；其 EKF/UKF 不替代足端接触/滑移识别、步态与落足规划。Nav2 Jazzy 官方指南说明 robot_localization 可融合 Odometry/Imu/PoseWithCovariance/TwistWithCovariance，navsat_transform 可转换 GNSS；这只是组件能力，不是本项目选型验收。
- 下一步核对 VM 安装的 `robot_localization` 版本、可执行程序和 navsat_transform 可用性，并审计仓库是否存在实际 EKF 参数/launch 配置；只读，不启动、不创建配置、不发布数据。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；保留 VM 未提交文件和审计目录。

### 仓库已有 GNSS 资产：能力与边界

1. `robodog_gnss_interfaces` 已定义 generation-fenced ingress、receiver time、UBX decoded NAV-PVT/HPPOSLLH/COV/STATUS、joined `GnssObservation`、`GnssQualityStatus`、`HostTimeSyncStatus` 等接口。
   - Observation 同时携带 GPS week/iTOW、process session、USB connection generation、receiver GPST source timestamp/source clock ID 和 host monotonic receive timestamp。
   - 真实 ROS `Header.stamp` 不可替代 receiver GPST 或 host monotonic freshness；iTOW 是周内计数，不能独立构造全局时间。
   - UBX 四消息要求 exact iTOW + generation/week/session 一致，并限制 host monotonic callback skew；NAV-COV NED covariance 转 ENU 时包含 Down cross-term 符号变换。
2. `robodog_gnss_quality` 有 transport-independent pure Python RTK quality gate：要求 GNSS fix valid + 明确 carrier solution Fixed；fresh/monotonic source epoch；坐标/有限值；已知且非退化 covariance，检查对称、PSD、水平/垂直标准差；位置跳变合理；连续 Fixed 样本恢复；长时间断档重新进入 qualification。阈值必须由实机数据与运行包线确定。
   - 该包尚无 ROS quality node/receiver subscription/NavSatFix publisher；没有接入 `robot_localization`、EKF 或 TF。
   - RTK Float、Single、unknown、stale/unqualified 均不得进入全局定位输入。
3. `robodog_gnss_time` 已有 receiver-time、clock-domain 和 ROS adapter/policy 代码；UTC 与 GPST 分离。NavSatFix handoff contract 要求 exact observation-quality identity join、可信 leap/UTC mapping、`use_sim_time=false`、可信 host SystemTime↔UTC monitor、antenna frame/lever-arm TF readiness。当前 trusted leap-source allowlist 为空；NavSatFix 必须保持 suppressed，不能绕过 Gate。
4. `robodog_gnss_transport` 是 C++ ROS USB ingress transport slice；`navigation/ubx_rtcm_stream` 是 ROS-independent C++17 UBX/RTCM/NMEA parser/queue/USB lifecycle slice。README 明确真实 F9P 与 ROS runtime/driver integration、hotplug/reconnect 和物理 receiver validation 尚未完成。不能把 parser/transport unit tests 等同于真实 ZED-F9P 已接入。
5. GNSS 当前主要定位价值在于未来全局位置约束与地理航点；不是近距离避障输入，也不能假定单天线 GNSS 给出静止航向。

### Lite3 状态输入现状

- `robodog_lite3_bridge` 中 `telemetry_contract.py` 定义的是通用 telemetry envelope/sequence/frame/unit/time metadata validation seam（含 imu、joint_state、contact_state、robot_status、base_odometry 等类型），不是已验证的 Lite3 厂商 SDK/协议驱动。
- 当前实际 publisher 是 `mock_state_publisher.py`：发布 synthetic `/mock/lite3/leg_odom2`、`/mock/lite3/imu/data`、`/mock/lite3/joint_states`；odom frame 为 `mock_odom/mock_base_link` 且 pose/twist covariance 对角线 1e6；IMU orientation covariance[0]=-1 表示 orientation unavailable，angular velocity/accel covariance 1e6；JointState 数组为空，不猜测关节名/位置。
- 因此当前 bridge 不提供可融合的真实腿式里程计、接触状态或 IMU。不得把 mock topic remap 成真实定位输入。Lite3 厂商接口、时间戳、frame、单位、协方差、接触/滑移状态和估计器内部语义仍需书面资料/真实数据确认。

### Point-LIO / 定位资产审计发现

- 仓库已有固定来源 Point-LIO ROS 2 Jazzy POC 基线文档和受控准备/构建脚本；文档记录 GitHub Actions x86_64 Jazzy build 与通用 ARM64 Ubuntu/Jazzy build 已通过。用户当前 VM 没有发现安装的 `point_lio` ROS package；不得将 CI 构建通过描述为用户 VM 已安装或已运行。
- POC 定义的后续门槛仍未完成：真实 MID-360 bag/timebase/PTP/offset_time/外参验证、Orin JetPack 目标环境、四足运动条件测试、APE/RPE 真值对比、Lite3 融合验证。
- POC 上游 Point-LIO 的 ESEKF 内部维护 covariance（`get_P()` 可访问），但现有 ROS Odometry 发布路径没有把内部 covariance 导出；默认 IMU-input 模式下发布函数也未填 angular twist。不得直接把当前 Point-LIO Odometry 当作完整可信的 `base_link` 状态送入 EKF。需要版本锁定状态快照 API、误差状态索引/局部切空间映射、IMU 到 base_link lever-arm Jacobian/cross-covariance 传播和发布有效性验证。
- 现有 ADR-0001（传感器职责与定位融合架构）状态为 Proposed（待硬件基线确认），建议 LiDAR 作为第一几何避障源、双目 RGB 作为独立深度/语义源、RTK 作为全局约束，local/global EKF 分离，Nav2 不替代四足步态/落足规划。此 ADR 尚未 Accepted，需在真实传感器/时间/状态估计证据和阶段指标完成后再批准。

### 当前设计判断与下阶段 Gate

- 先保持分层职责：局部连续 `odom -> base_link` 与全局校正 `map -> odom` 分离；每个 child frame 在运行时只允许一个 authority。
- 不直接宣布 `robot_localization` 双 EKF + `navsat_transform_node` 为最终方案。它是可用的软件基线，但 GNSS quality/UTC/antenna handoff、Point-LIO covariance、Lite3 真实里程计输入都尚未满足。先补齐输入契约和输出状态语义，再用 bag/replay 比较。
- 下一步先做 POC 资产位置/状态确认，并形成统一输入契约矩阵（来源、测量时刻、接收时刻、clock ID、frame、单位、covariance、quality、更新率、dropout/reconnect、authority、验证等级）；然后设计 local estimator 输出与 global correction handoff。
- 用户 VM 当前只需做只读文件/目录盘点，不安装依赖、不运行 POC 构建、不启动传感器/运动命令。真实硬件候选仍未采购；所有硬件相关字段标记待确认。
- 仅 `nav` 分支推进，不创建新分支、不合并 `main`。

## 本轮 TF fixture runtime Gate 关闭与真实定位设计启动（2026-11-29 / v0.3.328）

### TF fixture 验收结论

- 用户 VM opt-in 实测 `/tf` 中存在且仅针对本 fixture 的两条 edge：`map -> odom` 与 `odom -> base_link`；两者 translation 均为零、rotation 为单位四元数，时间戳持续更新。
- `ros2 topic hz /tf --window 20` 连续测得 19.996、20.003、19.999 Hz，与两个 10 Hz publisher 合并到同一 topic 的预期相符。
- 已有证据：opt-in 节点与 publisher topology 正确；`tf2_echo map base_link` 最终解析成功；默认模式两个 mock TF 节点均不启动，`/tf` 仅有 RSP 一个 publisher endpoint 且无 transform 样本。
- 因此 `robodog_tf_fixture` 的 VM runtime connectivity / identity data / frequency / default-off Gate 关闭。此结论限于 Ubuntu 24.04.5、ROS 2 Jazzy、x86_64 VM 的 ROS 软件连通性验证。完整 `colcon build` 原始日志与退出码仍未归档，不将其声称为独立 build-log Gate 通过。
- fixture 保留为显式 opt-in 软件测试工具；后续真实定位/里程计 authority 上线前，必须关闭相应 mock broadcaster，禁止相同 child frame 的双重 TF authority。

### 真实定位与状态估计：架构基线（设计阶段，尚未选定最终算法）

依据 ROS REP-105 与 Nav2 Jazzy state-estimation / transform setup 文档，导航 TF 责任分离为：

1. `odom -> base_link`：连续、局部平滑的运动估计，由腿式/厂商里程计、IMU、VIO/LIO 等经明确融合策略提供；允许随时间漂移，不允许离散跳变。
2. `map -> odom`：全局定位/建图校正，由 SLAM、地图定位或 GNSS/全局融合定位提供；允许全局校正引起相对 map 的离散变化。
3. `base_link -> sensor frames`：由真实机器人 URDF/Xacro 和经测量/厂商确认的外参发布静态/刚性关系；当前单 link mock description 不满足此条件。

初步候选输入（全部待设备/SDK/数据验证，不预设已存在）：

- Lite3 腿式里程计/机体状态：首要待确认项。需要厂商明确 SDK/DRDDS/UDP/ROS 接口、frame、单位、坐标约定、时间戳来源、更新率、协方差/质量字段、是否为闭环估计及是否含接触状态；现有 `/mock/lite3/leg_odom2` 是高协方差 synthetic fixture，不可当真实输入。
- IMU：需要真实 driver、轴向/单位、硬件时间戳、bias/noise、orientation 是否有效、协方差和标定。仅在确认独立性与时间对齐后用于融合。
- MID-360 LiDAR + IMU/LIO：候选用于局部 scan matching、建图或定位；现有 Point-LIO POC 不等同于集成运行时。需验证驱动、固件/SDK、时间同步、外参、点云去畸变和动态场景鲁棒性。
- 双目相机/VIO：候选辅助短时运动估计或视觉定位；需确认相机镜头/基线/曝光/同步、标定、光照与运动退化边界。
- ZED-F9P RTK/GNSS：候选提供全球位置约束；需验证 fix/RTK 状态、基站/改正数据、天线杆臂、坐标基准、heading 可用性、时间与协方差。GNSS 不应直接替代连续局部里程计。

算法选择原则：

- 不直接假定 `robot_localization` EKF/UKF 能替代四足接触感知状态估计。它可作为标准 ROS 测量融合候选，但必须先确认输入 topic 语义、协方差、相关性和运动模型适配性；不能把同一底层 IMU/里程计的重复派生输出当作独立观测重复融合。
- 若 Lite3 厂商提供可信的 contact-aided body state/leg odometry，优先评估其作为局部状态估计基线，再决定是否由 `robot_localization` 融合独立 IMU/VIO 输入。
- 若无可信腿式里程计，则比较 LIO/VIO/视觉惯性或自研接触辅助惯性估计作为 `odom -> base_link` 来源；不在缺少真实数据前锁定算法。
- 全局定位另行提供 `map -> odom`，可由 LiDAR SLAM/map localization 或 GNSS 融合路径实现；任何方案都必须与局部 odometry TF authority 分离。
- 所有输入建立 freshness、timestamp monotonicity、frame、covariance、quality、innovation/outlier、sensor dropout 和 recovery 门控；数据失效时显式降级/停止导航，不发布伪造的高置信度状态。

### 下一步执行顺序

1. 完成当前 TF fixture 后停止 opt-in bringup，避免测试数据残留在 ROS graph。
2. 在用户 VM 做一次只读软件能力盘点：workspace 实际 `colcon list`；`robot_localization`、Nav2、SLAM Toolbox、Point-LIO、相关 GNSS 包的 ROS package 是否已安装/可发现；记录当前分支、commit、工作区状态。不得因此自动安装系统包。
3. 盘点仓库已有 GNSS 接口/质量门控/transport 与 Point-LIO POC 的真实 topic/message/frame/时间语义，形成输入契约表；将 mock 和真实来源严格区分。
4. 取得 Lite3 供应商关于状态估计/腿里程计/IMU 数据接口的书面资料或实机样本；未取得前标记 `待供应商确认`，不虚构 topic 或 SDK 能力。
5. 基于证据决定 local estimator 和 global localization 的实现组合，再实现 ROS adapter、参数、诊断与 bag replay tests；在 estimator 选型 Gate 关闭前不接 Nav2 controller 或真实运动命令链。
6. 仅 `nav` 分支推进；不创建分支、不合并 `main`。硬件候选仍未采购，VM 软件测试不得外推到 ARM64 或真机。

### 参考规范与官方文档

- ROS REP-105, Coordinate Frames for Mobile Platforms: https://www.ros.org/reps/rep-0105.html
- Nav2 Jazzy State Estimation: https://docs.nav2.org/jazzy/getting_started/navigation_concepts/state_estimation/
- Nav2 Jazzy Transform Setup: https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/transformation/setup_transforms/
- Nav2 Jazzy Robot Localization Setup: https://docs.nav2.org/jazzy/configuration_and_development/first_time_robot_setup_guide/odom/setup_robot_localization/

## 本轮 synthetic TF 内容与频率验收完成（2026-11-29 / v0.3.327）

### 用户 VM 实测结果（opt-in 模式）

- 用户在 `start_mock_tf:=true` 的 bringup 下运行 `ros2 topic echo /tf --field transforms`，实际捕获两类 TransformStamped：
  - `header.frame_id=map`、`child_frame_id=odom`；
  - `header.frame_id=odom`、`child_frame_id=base_link`。
- 两条 edge 的 translation 均为 (0, 0, 0)，rotation 均为 quaternion (0, 0, 0, 1)，即 identity transform；消息时间戳持续变化。
- 用户运行 `ros2 topic hz /tf --window 20`，连续得到 average rate 19.996 Hz、20.003 Hz、19.999 Hz；符合两个独立 10 Hz broadcaster 合并到同一 `/tf` topic 的预期。采样中 min=0.000s / max≈0.100s 反映两个发布源在同一 topic 上交错到达，不应误读为单节点 20 Hz。
- 结合此前实测：opt-in 节点列表包含两个 mock broadcaster；`/tf` publisher count=3；`tf2_echo map base_link` 最终成功解析；默认模式两个 mock broadcaster 均不存在且 `/tf` publisher count=1（仅 RSP）。由此确认 synthetic TF 的 opt-in/默认关闭、两条 frame edge、identity 内容、合并频率和 TF consumer 连通性。
- 默认模式 `/tf` 无消息与孤立单-link URDF 相符；RSP endpoint 存在但不发布 transform。

### Gate 状态

- `robodog_tf_fixture` 的 **VM runtime TF connectivity/data/frequency/default-off Gate 通过**（Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64）。
- 此 Gate 仅验证 ROS 2 TF 软件链路与静止 identity fixture，不验证定位、里程计、姿态/运动估计、时间同步精度、真实传感器、机器人几何或导航能力。
- 当前工作区此前已能启动新 launch 并执行上述节点/话题命令；但本轮对话未收到完整 `colcon build` 原始输出和退出码，故不把独立 build log archival gate 标记为已完成。后续全 workspace build/test 基线仍需按统一测试阶段完成。
- 下一阶段转入真实定位与状态估计架构设计，不继续扩展 synthetic TF：明确四足腿式里程计/厂商状态估计接口、IMU、GNSS、双目/VIO 的可用性与时间语义；定义状态融合、covariance/quality gating、TF authority、初始化、退化、lost/recovery 和故障 fail-safe。真实系统必须由唯一 authority 接管对应 frame，关闭 mock broadcaster。
- 本体 Lite3 Venture、MID-360、双目相机、RTK、Jetson 仍为预选，尚未采购/确认；不把任何 VM mock 结果外推为 ARM64、真机性能或运动安全证据。
- 仅 `nav` 分支；不创建新分支、不合并 `main`。

## 本轮 mock TF 默认关闭行为复核（2026-11-29 / v0.3.326）

### 用户 VM 实测结果

- 用户在停止 opt-in bringup 后，以默认参数启动 `robodog_bringup mock_bringup.launch.py`，检查节点列表仅有 `/lite3_topic_contract_monitor`、`/mock_lite3_state_publisher`、`/robot_state_publisher`；`mock_map_odom_tf_publisher` 与 `mock_odom_base_tf_publisher` 均不存在。
- `ros2 topic info /tf --verbose` 显示 Publisher count = 1，唯一 endpoint 为 `robot_state_publisher`。相较 opt-in 模式的 3 个 endpoint，两个 synthetic TF broadcaster 已退出。
- `timeout 3s ros2 topic echo /tf --once` 未捕获消息，与当前 URDF 只有孤立 `base_link`、没有 joint 的模型结构一致。
- 结论：`start_mock_tf` 默认关闭行为在用户 VM（Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64）验证通过；默认 bringup 不会隐式注入 synthetic `map -> odom` 或 `odom -> base_link`。

### 当前 Gate 状态

- 默认关闭 / publisher isolation：通过。
- opt-in 节点启动与 TF consumer 最终解析 `map -> base_link`：已有用户实测证据。
- opt-in 模式的 transform 字段、两条 edge 的实际内容及合并发布频率：尚未收到实测输出，仍待补齐。
- `robodog_tf_fixture` 完整 L2 Gate 暂不整体标记完成；待补齐 opt-in 内容/频率证据后再关闭。
- 仅 `nav` 分支，不创建新分支、不合并 `main`。identity transform 仍仅是静止软件连通性 fixture，不代表真实定位或里程计；真实定位/里程计上线前必须关闭对应 mock authority。

## 本轮 synthetic TF opt-in 运行时连通性实测（2026-11-29 / v0.3.325）

### 用户 VM 实测结果

- 用户在 opt-in bringup 运行期间执行 `ros2 node list`，观察到：
  - `/lite3_topic_contract_monitor`
  - `/mock_lite3_state_publisher`
  - `/mock_map_odom_tf_publisher`
  - `/mock_odom_base_tf_publisher`
  - `/robot_state_publisher`
- `ros2 topic info /tf --verbose` 显示 Publisher count = 3，分别为 `robot_state_publisher`、`mock_map_odom_tf_publisher`、`mock_odom_base_tf_publisher`；每个 endpoint 的 GID 不同，符合当前三个独立 ROS publisher endpoint 的预期。RSP 因单 link、无 joint URDF 而没有实际 transform 数据；其 endpoint 存在不代表它发布了 transform。
- `timeout 3s ros2 topic echo /tf --once` 未在该采样窗口捕获到消息。此结果仅表示该次 echo 未收到样本，不能单独推翻后续 TF buffer 的解析证据；需要继续用持续采样核验消息内容和频率。
- `timeout 5s ros2 run tf2_ros tf2_echo map base_link` 初期报告 map frame 尚未出现，随后成功输出零平移、单位四元数，且正常退出前收到 SIGINT。最终成功解析证明当时 TF buffer 已建立 `map -> odom -> base_link` 连通链路；启动初期的 Invalid frame ID 是数据尚未到达时的暂态提示。
- 本次用户输出证明 opt-in 模式下两个 mock broadcaster 节点已运行，TF endpoint 拓扑符合预期，且 TF consumer 最终能解析端到端 frame chain。

### Gate 状态与边界

- `robodog_tf_fixture`：**TF frame-connectivity runtime Gate 部分通过**（用户 VM / Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64）。当前证据不包括独立的构建退出码/完整构建日志、默认 `start_mock_tf=false` 模式复核、每条 transform 的实际消息字段与发布频率；这些不能标记为已完成。
- 下一步在当前 opt-in bringup 仍运行时，另开终端持续采样：
  1. `timeout 4s ros2 topic echo /tf --field transforms`，确认出现两个 child frame：`odom` 与 `base_link`，parent 分别为 `map` 与 `odom`，并检查平移/旋转是 identity。
  2. `timeout 5s ros2 topic hz /tf --window 20`，记录合并后的 /tf 频率；两个 10 Hz broadcaster 共用 /tf，合并频率预期约为 20 Hz（实际以实测为准，启动抖动/调度会影响结果）。
  3. 停止 opt-in bringup 后，再用默认参数启动一次，确认两个 mock TF 节点消失且默认 bringup 不发布 synthetic `map -> odom` / `odom -> base_link`。
- 若以上检查通过，再将 fixture 的 L2 connectivity/frequency/default-off Gate 标记完成，并开始设计真实定位与状态估计模块：明确腿式里程计、IMU、VIO、GNSS 的来源/时间语义/covariance/quality gate，定义唯一 TF authority 与 lost/recovery 行为。真实定位/里程计 publisher 接管时必须关闭对应 mock publisher，禁止相同 child frame 双重发布。
- 所有 identity transforms 仅为静止软件连通性 fixture，不代表定位或运动估计；当前 URDF 仍只有孤立 `base_link`，不包含真实 Lite3 几何、关节或传感器外参。硬件未采购、厂商接口未验证；不得外推到真机、ARM64 或运动安全。
- 仅更新 `nav` 分支；不创建分支、不合并 `main`。

## 本轮 TF 实际内容核验与 opt-in synthetic TF fixture（2026-11-29 / v0.3.324）

### 用户 VM 实测结论

- 用户检查 Xacro 源文件，确认当前 `robodog_mock.urdf.xacro` 只有一个 `base_link`，没有 joint 或其他 link。
- `/tf` 在 3 秒采样窗口内没有收到消息；`/tf_static` 返回 `transforms: []`。
- `/robot_state_publisher` 的 `frame_prefix` 为空字符串。
- `/tf`、`/tf_static` 各有一个 RSP publisher endpoint，但没有 transform 数据。该行为符合单孤立 link、无 joint 的描述模型，不是 RSP 故障。
- 当前模型仍只是软件集成 fixture，不是 Lite3 真实 URDF；不能用于 footprint、传感器外参、运动学、动力学或真机导航。

### 已新增实现（nav 分支，尚待用户 VM 验证）

- 新增独立 ament_python 包 `src/robodog_tf_fixture`，只用于 TF frame-connectivity 软件测试。
- 两个 transform edge 由两个独立 ROS 节点分别发布，明确 TF authority：
  - `mock_map_odom_tf_publisher`：合成静止 identity `map -> odom`。
  - `mock_odom_base_tf_publisher`：合成静止 identity `odom -> base_link`。
- 两节点均以 10 Hz 在 `/tf` 发布带当前时间戳的 TransformStamped；不订阅传感器、不估计位姿/运动，不代表真实定位或里程计。
- `robodog_bringup/mock_bringup.launch.py` 增加 `start_mock_tf` 参数，默认 false；仅显式设为 true 才启用 synthetic TF fixture。现有默认 bringup 行为不变。
- `robodog_bringup/package.xml` 增加 `robodog_tf_fixture` runtime dependency；README 明确 fixture 的身份、用途和不可与真实 TF authority 并行运行的边界。
- 代码已写入 `nav` 分支；尚未在用户 VM 执行 colcon build、launch 或 TF connectivity 验证，不得标记为 L2 通过。

### 下一步

1. 用户同步 `nav` 后执行 `colcon list`，确认新包被发现；然后 `colcon build --packages-up-to robodog_bringup --event-handlers console_direct+`。
2. 先用默认参数启动 bringup，确认 `start_mock_tf=false` 时没有额外 TF broadcaster，默认行为不变。
3. 关闭默认 bringup 后，使用 `start_mock_tf:=true` 启动；核验两个 fixture 节点各自唯一发布一个 TF edge，`ros2 run tf2_ros tf2_echo map base_link` 能解析链路，`ros2 run tf2_tools view_frames`（若已安装）生成的树为 `map -> odom -> base_link`。
4. 检查 `/tf` endpoint/GID、节点列表、消息时间戳和频率；确认没有其他节点重复发布相同 child frame。
5. 此 fixture 仅通过 TF 连通性/consumer wiring Gate，不代表定位精度、运动估计或 Nav2 导航能力。后续生产架构必须由真实定位模块发布 `map -> odom`、真实里程计/状态估计发布 `odom -> base_link`，并在切换时确保 synthetic publisher 已关闭。

## 本轮 bringup runtime 验证与重复节点清理完成（2026-11-29 / v0.3.323）

### 已验证（用户 VM，Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64）

- 用户同步 `nav` 分支至 `1cfa69f` 后，执行 `colcon build --packages-up-to robodog_bringup`，`robodog_description`、`robodog_lite3_bridge`、`robodog_bringup` 三个包全部完成，退出码 0；此前 `setuptools tests_require` warning 未再出现。
- `ros2 launch robodog_bringup mock_bringup.launch.py` 成功启动 `robot_state_publisher`、`lite3_state_mock`、`lite3_topic_contract_monitor`；日志确认 mock publisher 为 synthetic neutral state，monitor 只读且不创建 `cmd_vel` publisher。
- 运行时检查发现三个预期 mock topics：`/mock/lite3/leg_odom2`、`/mock/lite3/imu/data`、`/mock/lite3/joint_states`，以及 `/diagnostics/robodog_lite3`。
- 三个状态流诊断均为 `fresh`，样本 `age_sec=0.099`，配置 freshness timeout 为 1.0 秒。
- Odometry frame 为 `mock_odom` / `mock_base_link`，pose/twist covariance 为 1e6；IMU frame 为 `mock_imu_link`，orientation covariance 首项为 -1（方向估计不可用）；JointState 的 name/position/velocity/effort 均为空。这些是当前 synthetic fixture 的显式特征，不是可用于 Nav2/真实机器人定位的输入。
- `ros2 node info` 显示 mock state publisher 只发布三个 mock 状态 topic；contract monitor 只订阅它们并发布 diagnostics。Topic inventory 未发现 `cmd_vel`、`command`、`motion`、`sport` 等运动命令 topic。
- 用户上传的运行时检查记录：`log/mock_bringup_runtime_check_20261129.txt`。

### 已解决项与剩余验证边界

- 重复 `/robot_state_publisher` 已通过正常关闭旧的独立 description launch 实例解决；本次 bringup 无需修改 launch。
- 用户复查 `ros2 node list` 仅有一个 `/robot_state_publisher`；`/tf` 与 `/tf_static` 的 Publisher count 均为 1，GID 分别为 `...14.03` 与 `...15.03`，确认 ROS graph 中唯一 RSP 与唯一 TF publisher endpoint。
- 当前仍未验证 TF 实际消息内容、frame 连通性、TF authority 与导航 frame contract；不得将 mock topic freshness 或 publisher 唯一性等同于定位/导航链路通过。

### 当前状态与下一步

- `robodog_bringup`：L2 build + launch + mock topic/diagnostics + read-only command isolation + ROS graph 节点唯一性验证通过。
- 下一步先盘点当前 URDF 实际 link/joint 与 `/tf`、`/tf_static` 消息内容，明确当前 description fixture 的 frame 能力；随后定义并实现独立 mock localization/TF fixture，明确 `map`、`odom`、`base_link` 的唯一发布者、frame 与时间语义、静止测试假设及失效行为。不要把当前 `mock_odom` 或空 JointState 接入 Nav2。
- 真实运动输出继续保持禁用；本轮结果只适用于当前 x86_64 VM，不外推到目标 ARM64 平台或真机。

### 重复 robot_state_publisher 根因确认（2026-11-29）

- 用户提供 `pgrep -af robot_state_publisher`，确认有两个真实 OS 进程：PID `40228`（较早启动，params file `/tmp/launch_params_fkfo6brb`）与 PID `43082`（本轮 mock_bringup 启动，params file `/tmp/launch_params_llf9jwa3`）。
- `/tf` 和 `/tf_static` 的 publisher count 均为 2；每个 topic 上两个 endpoint 的 GID 分别对应不同进程实例。故重复节点不是单纯 ROS graph 缓存；两个实例在同一默认 ROS domain（`ROS_DOMAIN_ID` 未设置）中运行。
- 当前 bringup launch 只声明一次 description include，暂不修改 launch。最可能原因是先前独立启动的 description launch 未关闭，但仍需查看父进程/launch 进程关系后再安全停止旧 launch。
- 下一步：用户先在原先独立启动 description 的终端按 Ctrl-C 正常关闭旧 launch（如果该终端仍可用）；若无法定位原终端，先提供 `ps -o pid,ppid,pgid,sid,lstart,etime,stat,args -p 40228,43082`、`pstree -aps 40228` 与 `pgrep -af 'ros2 launch.*(description|mock_bringup)' ` 输出，再决定只终止旧 launch 父进程。不要直接 kill 当前 bringup 的 PID 43082。
- 用户已关闭旧实例并完成复查：`ros2 node list` 只剩一个 `/robot_state_publisher`，`/tf` 与 `/tf_static` publisher count 均为 1；本项 Gate 通过。当前唯一实例为 mock_bringup 所属进程，不再需要停止进程。

### 重复节点清理后的复核结果（2026-11-29）

- 用户实际输出的节点列表为 `/lite3_topic_contract_monitor`、`/mock_lite3_state_publisher`、`/robot_state_publisher`，不再出现同名重复节点警告。
- `/tf` Publisher count = 1，Node name = `robot_state_publisher`，GID `01.0f.8f.c0.4a.a8.89.60.00.00.00.00.00.00.14.03`，QoS RELIABLE / VOLATILE。
- `/tf_static` Publisher count = 1，Node name = `robot_state_publisher`，GID `01.0f.8f.c0.4a.a8.89.60.00.00.00.00.00.00.15.03`，QoS RELIABLE / TRANSIENT_LOCAL。
- 以上证明当前 graph 中 RSP 与两个 TF topic 的 publisher endpoint 唯一；尚不证明实际 transform 存在或 TF 树连通。下一步只读检查 `/tf`、`/tf_static` 内容和 URDF link/joint 列表，再决定 mock localization fixture 的最小边界。


## 本轮进展：bringup 依赖构建通过与 setuptools 警告清理（2026-11-29 / v0.3.320）

- 用户 VM 执行 `colcon build --packages-up-to robodog_bringup`，退出码 0；`robodog_description`、`robodog_lite3_bridge`、`robodog_bringup` 三个包均完成构建和安装。
- 构建输出中的 `UserWarning: Unknown distribution option: 'tests_require'` 来自 `robodog_lite3_bridge/setup.py` 的旧式 setuptools 配置，不是编译失败；未导致本次构建失败。
- 已在 `nav` 分支删除 `setup.py` 中过时的 `tests_require=["pytest"]` 参数；保留 `extras_require={"test": ["pytest"]}`，测试依赖声明继续通过 extras 保留。修复提交：`e3584d335918648c02eb37f989a4589f730c0579`。
- bringup runtime 尚未验证；下一步同步该修复后重建，再启动 `mock_bringup.launch.py` 检查节点、mock topics、diagnostics 和无运动命令发布者。
- 本次只构建了 bringup 的依赖链（3 个包），不代表全 workspace 的 7 个构建单元全部构建/测试通过。

## 本轮进展：description runtime 验证、workspace 扫描隔离与 bringup 骨架（2026-11-29 / v0.3.319）

### 已完成

- 用户 VM 验证 `robodog_description`：
  - `colcon build --packages-up-to robodog_description` 退出码 0。
  - Xacro 展开成功。
  - `ros2 launch robodog_description description.launch.py use_sim_time:=false` 成功启动 `/robot_state_publisher`。
  - `robot_description` 参数可读，内容包含单根 link `base_link`。
  - 证据适用范围：Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64 VM；不代表真机模型或运动学验证。
- 用户在本地 `kernel-source-audit/COLCON_IGNORE` 标记整个非 ROS 内核审计目录，colcon 不再扫描其中的 Linux perf `setup.py`；标记通过 `.git/info/exclude` 本地排除，不影响审计文件，也不提交用户本地排除规则。
- 用户 VM 的 `colcon list` 实际识别 7 个构建单元：
  - `robodog_description`
  - `robodog_gnss_interfaces`
  - `robodog_gnss_quality`
  - `robodog_gnss_time`
  - `robodog_gnss_transport`
  - `robodog_lite3_bridge`
  - `robodog_ubx_rtcm_stream`（位于 `navigation/ubx_rtcm_stream` 的独立 CMake/CTest 工程，不应混称为 ROS 2 节点包）
- 新增 `src/robodog_bringup` ament_cmake 包：
  - `launch/mock_bringup.launch.py` 组合 description 与可选 Lite3 mock state/只读 diagnostics。
  - `start_mock_state:=false` 可只启动 description。
  - 明确不启动 Nav2、定位、SLAM、感知、Gazebo、步态控制器或任何运动命令发布器。
  - 不发布 `map -> odom` 或 `odom -> base_link`；Lite3 mock 仍保留 `/mock/lite3/*` 隔离命名空间及高协方差，不作为导航定位输入。
- 新包代码已提交 `nav` 分支；尚待用户 VM 构建和 launch 验证。

### 当前验证状态

- `robodog_description`：L2 build + Xacro parse + launch/node/parameter 验证通过（用户 VM 输出）。
- `robodog_bringup`：L0，代码已提交，待 VM build/launch。
- 其余原有包及独立 CMake 工程：用户先前报告原 workspace build 无报错，但全量原始日志和测试结果尚未核验。
- `colcon list` 结果已实证 7 个构建单元；全量 build/test 基线仍待在排除内核审计目录后重新运行。

### 下一步

1. 用户同步 `nav` 后，运行 `colcon build --packages-up-to robodog_bringup`；验证 `mock_bringup.launch.py`、`/robot_state_publisher`、mock topics 与 diagnostics。
2. 执行全 workspace build/test，包含 6 个 ROS 2 包及 `robodog_ubx_rtcm_stream` 独立 CMake 工程；保存原始日志，逐项诊断失败。
3. 在 bringup 稳定后，设计独立 mock localization/TF fixture；先定义 TF 唯一发布者、frame contract、静止假设和故障行为，再接 Nav2。
4. 任何 mock TF/pose 均显式标识为测试数据，不接入真实运动输出；命令安全门控先于 Nav2 控制链。

## 本轮进展：description 构建与 Xacro 解析（2026-11-29 / v0.3.318）

### 已完成

- 用户反馈当前 VM 中原有 workspace 构建完成且无报错；环境基线为 Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64（见 `log/nav_vm_inventory_20261129_163054.txt`）。该构建结果暂按用户报告记录；对应 colcon build/test 日志尚未提交到仓库，测试是否通过仍待日志核验。
- 在 `nav` 分支新增 `src/robodog_description` ament_cmake 包：
  - `urdf/robodog_mock.urdf.xacro`：仅定义 `base_link` 的软件集成 fixture。
  - `launch/description.launch.py`：启动 `robot_state_publisher` 并加载 Xacro。
  - `README.md`：明确模型没有真实尺寸、惯量、碰撞几何、关节和传感器外参，不可用于动力学仿真、Nav2 footprint/clearance 推导或真机控制。
- 新包已提交到 `nav` 分支，并在用户 VM（Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64）执行 `colcon build --packages-up-to robodog_description` 成功，退出码 `0`；安装前缀为 `install/robodog_description`。
- 用户终端输出显示 Xacro 展开步骤到达 `DESCRIPTION PARSE COMPLETE`；后续仍需通过 launch 验证 `robot_state_publisher` 启动和 `robot_description` 参数。

### 验证边界

- 用户报告的既有五包 workspace 构建成功：暂记为当前 Ubuntu 24.04.5 / ROS 2 Jazzy / x86_64 的 L2 build feedback；由于日志未入库，需补充命令输出和测试结果。
- 新增 `robodog_description` 已达到 L2 build / Xacro parse（用户终端反馈，原始日志尚未提交）；launch/runtime 验证尚未完成。
- 单根 link 模型不发布定位 TF，也不代表 Lite3 真实结构；后续必须基于确切本体 SKU、结构资料和实测安装外参扩展。

### 下一步

1. 启动 `description.launch.py`，核验 `robot_state_publisher` 启动和 `robot_description` 参数。
2. colcon 全工作区扫描时进入 `kernel-source-audit/.../tools/perf/util/setup.py` 并因未设置 `CC` 触发包识别错误；该目录不是 ROS package。通过本地 `COLCON_IGNORE` 标记排除整个 `kernel-source-audit/`，不修改/删除其中审计材料，也不为此设置全局 `CC`。
3. 构建/启动通过后，建立明确隔离的 mock localization/TF fixture；在有明确静止测试假设时才发布 mock `odom -> base_link`，不把 mock Lite3 高协方差 odometry 当作可信定位。
4. 建立 `robodog_bringup`，组合 description、mock state、diagnostics 和后续 safety monitor；再接入 Nav2 数据链。
5. 将本次 colcon build/test 的原始日志提交到 `log/`，核验现有五包测试结果。

## 首轮代码资产盘点（2026-11-29 / v0.3.316）

### 已确认的仓库事实（GitHub `nav` 分支）

- 根目录没有 ROS 2 `package.xml`；ROS 2 源码包位于 `src/`，可由 colcon 从仓库根目录发现。根目录当前没有项目自有 robot description / URDF/Xacro 目录。
- 当前 `src/` 中确认 5 个 ROS 2 包：
  - `robodog_gnss_interfaces`：GNSS/接收机时间/观测/质量等自定义消息接口。
  - `robodog_gnss_quality`：GNSS UBX epoch、质量门控、时间映射和 ROS adapter 核心及单元测试。
  - `robodog_gnss_time`：GNSS receiver-time、observation、RTK quality、host time sync 等 ROS runtime；其中存在 Linux/PTP 证据采集工具代码，但不再作为导航主线扩展。
  - `robodog_gnss_transport`：libusb GNSS USB ingress ROS 2 节点及 C++ 测试。
  - `robodog_lite3_bridge`：仅有隔离命名空间的 synthetic state publisher、只读 telemetry/topic freshness contract monitor；不连接真实厂商 SDK/DRDDS/UDP，不发布运动命令。
- `launch/README.md` 与 `config/README.md` 目前只是规划说明，未发现顶层可组合导航 launch 或可运行 Nav2 参数配置。
- 当前未发现项目自有 `robodog_description`、`robodog_bringup`、`robodog_localization`、`robodog_stereo_perception`、`robodog_obstacle_perception`、`robodog_nav2_bringup`、`robodog_cmd_adapter` 或独立 safety supervisor 包。
- 已有 Point-LIO Jazzy POC 构建/数据集回放脚本与大量传感器时间审计工具；这些是专项工具和 POC 基础，不等同于集成到机器狗导航运行时。
- `ros2-package-ci.yml` 当前只选择 `robodog_lite3_bridge`；GNSS runtime、transport、interfaces/quality 等另有分立 workflow。已见最近的 Lite3 package CI 与 GNSS runtime CI 于 2026-11-27 成功，但它们不构成整个 workspace 的统一构建/集成验收。

### 当前判断

- 已有代码基础主要集中在 GNSS 数据链与 GNSS 时间/质量处理，Lite3 侧目前是安全隔离的 mock/只读契约层；导航核心系统骨架尚未形成。
- 当前最大的工程缺口不是继续补充源码审计，而是统一 workspace 构建基线、机器人状态/TF 基础、可组合 bringup、障碍物输入、Nav2 数据链和命令安全门控。
- 在真实 Lite3 运动学/URDF/厂商接口未确认前，第一轮 mock 只用于验证 ROS 消息、TF/launch、Nav2 数据流和 fail-safe 软件行为；不得声称模拟真实四足运动。

### 下一步执行 Gate

1. 用户在当前 VM 执行只读环境盘点，记录 OS/架构/ROS_DISTRO、当前分支/commit/工作区改动、colcon 发现的包，以及 Nav2、robot_localization、robot_state_publisher、xacro、Gazebo/SIM 相关 ROS 包是否已安装。
2. 对当前 `src/` 下全部 5 个包做统一 colcon build/test 基线；先记录缺失依赖和失败，不直接修改系统环境或安装软件。
3. 根据实际 VM 已有仿真能力，确定 mock robot state + TF + sensor source 的最小 bringup 方案；若缺少仿真器，先做软件接口/数据流闭环，不把缺少 Gazebo 当作阻塞。
4. 实现顺序优先为 `robodog_description`（明确标记为非真机模型）与 `robodog_bringup`，随后是独立命令安全门控/状态监测，再接入 Nav2 最小闭环；真实运动输出保持禁用。

本盘点仅基于 GitHub `nav` 分支源码树；用户 VM 的 checkout、未提交修改、安装依赖和运行状态尚未核验。

## 总体执行策略调整：从专项审计转入导航系统实现（2026-11-29 / v0.3.315）

### 1. 总体目标与执行原则

- 本项目最终交付目标仍是完整四足机器狗导航模块，不以 Nav2 单体或源码研究文档作为交付终点。
- 后续工作以**整体系统设计、代码实现、集成和可重复验证**为主线。N1 数据流/接口审计改为伴随实现按需推进，不再要求先完成所有上游源码审计才允许编码。
- 当前 Ubuntu 24.04 + ROS 2 Jazzy VM 是研发环境，不是最终部署环境。真机本体、机载计算平台、传感器 SKU/固件、厂商 SDK、驱动和 ROS 发行版尚未最终冻结；任何 VM 通过结果不得外推为真机兼容、实时性能或运动安全结论。
- 保持硬件选择为候选，不将未采购/未确认的 Lite3、MID-360、双目、ZED-F9P、Jetson AGX Orin 写成已部署事实。硬件 Gate 和供应商确认任务继续有效。
- 采用硬件无关核心 + ROS 2 适配层 + 设备/厂商适配器的结构；不确定接口先以显式 mock、fake transport 或配置化 adapter 开发，禁止把猜测的设备行为固化进算法核心。
- 设计、代码、VM 验证、目标硬件验证、真机验证分别记录；每项结论标注证据等级和适用环境。

### 2. 工作主线与优先级

**P0 — 可运行系统骨架与最小导航闭环（立即执行）**

1. 盘点现有 ROS 2 workspace、package、依赖、launch、参数、URDF/TF、测试和 CI；识别可复用代码、空壳、重复实现和阻塞项，不先重写已有模块。
2. 建立统一的 robot description/TF/state 接口；在真实 Lite3 模型或厂商接口不可用时，采用独立命名空间的 mock/simulation 模型，并明确其运动学简化边界。
3. 建立可组合 bringup：description/TF、mock 或仿真传感器、state estimation、perception、Nav2、safety/command gateway、diagnostics；支持单模块启动和组合启动。
4. 形成最小闭环：机器人状态与 TF → 定位输入 → 障碍物观测 → Costmap → Planner → Controller → 命令仲裁/安全门控 → mock 运动执行与反馈。
5. 实现 launch/startup/shutdown、Lifecycle、TF 连通性、消息 freshness、QoS、数据断流、定位失效、Costmap stale、规划失败、命令超时和 fail-safe stop 的自动化测试。
6. 输出可重复的 VM 构建、测试、启动、回放和日志采集步骤；以真实执行结果作为完成依据。

**P1 — 核心导航模块实现（与 P0 交错推进）**

- 传感器接入与时钟/标定：MID-360、双目、IMU、GNSS、关节/足端状态；实现统一时间戳、frame、QoS、freshness、diagnostics 和设备断连语义。
- 定位与状态估计：优先核实厂商腿式 odometry 的真实性和接口；并行集成/评估 Point-LIO、FAST-LIO2、VIO、robot_localization、GNSS quality gate；落实唯一 TF authority、covariance、validity、epoch/reset 和失效门控。
- 环境感知与表达：点云/深度预处理、地面/障碍/动态目标/负障碍；Costmap 与 elevation/traversability 分层，不能用二维 Costmap 代替四足地形风险判断。
- 规划与任务：任务状态机/BT、全局规划、局部控制、动态避障、恢复策略；显式纳入四足运动能力和未知能力的禁用策略。
- 命令执行与安全：平台 adapter、命令仲裁、限速/加速度限制、Collision Monitor、watchdog、状态反馈和独立急停边界；Nav2 Twist 仅为高层运动意图，不直接映射关节命令。
- 运维与部署：diagnostics、rosbag2、指标、故障事件、资源监控、配置管理和可复现部署。

**P2 — VM 软件验证与仿真/数据回放**

- 当前 VM 主要用于 ROS 2 软件构建、单元/组件/集成测试、接口合同、算法回放、仿真和故障注入。
- 简化差速/全向模型只能验证部分 Nav2 数据流与命令链，不得宣称等效 Lite3 动力学、步态、接触或地形能力。
- 优先使用可信公开数据集和可追溯 rosbag；数据集来源、时间戳、坐标系、真值质量和转换损失必须记录。
- 对定位误差、障碍检测漏检/误检、规划成功率、路径跟踪误差、端到端延迟、数据 stale 检出时间、停止链响应等建立指标；阈值必须有来源或标记为待实测，不凭空设定。
- 每次验证记录 commit、依赖版本、OS/ROS、架构、命令、测试结果、日志和证据等级；失败先诊断原因再继续。

**P3 — 真机环境确认与适配（硬件可用后）**

- 在采购/接触设备前完成供应商接口、电源、载荷、安装、网络、控制权、急停和安全 SOP Gate。
- 取得真实 SKU、固件、SDK、驱动、标定、接口定义后建立硬件兼容矩阵；对目标 ARM64/JetPack/Ubuntu/ROS 组合做独立构建和运行验证。
- 在真实传感器台架验证设备发现、数据格式、硬件时间戳、PTP/PPS/触发同步、外参、频率、带宽、丢包、温度和长时稳定性。
- 在真机运动前完成只读状态接入、遥控/急停验证、厂商 watchdog 语义确认、低风险封闭场地测试计划和风险评审；未经授权不得启动会获取控制权的 SDK 或发送运动命令。
- 真机验证分阶段进行：只读台架 → 静态/支撑状态 → 低速直行/转向/停车 → 简单障碍 → 动态障碍 → 坡度/台阶/复杂地形；每阶段设置明确的准入/退出条件。

### 3. 环境证据等级（强制标注）

| 等级 | 证据环境 | 可支持的结论 | 不可外推的结论 |
|---|---|---|---|
| L0 | 文档、接口、源码审查 | 设计依据、已知接口和风险 | 运行正确性 |
| L1 | 单元/算法/静态测试 | 局部逻辑在测试条件下成立 | ROS 集成、硬件行为 |
| L2 | 当前 VM 的 ROS 2 构建与集成 | 当前 OS/ROS/CPU 环境下节点和接口可用 | ARM64、真实驱动、设备时序 |
| L3 | VM 仿真、公开数据集/rosbag 回放 | 指定模型/数据集下的算法和系统行为 | 真实传感器噪声、四足动力学和真机安全 |
| L4 | 目标计算平台与真实传感器台架 | 指定硬件/固件/驱动组合的构建、接入和资源表现 | 实际运动安全和未覆盖工况 |
| L5 | 真机封闭场地验证 | 已覆盖工况下的运动、避障、停车和故障响应证据 | 未测试环境的普遍安全性 |

所有测试结果必须附带适用环境；VM 的成功不得计入 L4/L5。

### 4. Linux 内核与底层系统风险处理边界

- 停止将 Linux 内核/BPF 深度审计作为独立长期主线；当前 Task Storage/TCP 销毁上下文审计以已有证据收束，未决边界保留，不为追求理论穷尽而继续扩张。
- 仅当导航模块实现/测试出现具体关联问题时，才开展定向内核研究，例如 UDP/socket 接收与缓冲、调度延迟、时间同步、驱动中断/软中断、内存压力、进程退出与资源释放。
- 风险写入对应模块文档，不另起与导航需求脱节的研究任务。每条风险至少记录：触发条件、影响链、证据/不确定性、规避或修复方案、VM 可执行验证步骤、目标真机必须补做的验证。
- VM 上的内核版本、配置、BPF 能力和驱动路径不代表未来真机；真机环境确定后重新核对适用性，不直接移植 VM 结论。
- 内核层研究不得阻塞硬件无关算法、接口适配层、仿真和软件集成工作，除非存在明确且可复现的安全/正确性阻断。

### 5. 近期执行顺序与完成定义

1. **第一项：workspace/package/launch/config/test 现状盘点**，给出实际文件、构建入口、依赖图、已有测试和缺口，不以文档推测代码状态。
2. **第二项：最小可运行 bringup 设计与实现**，先确保 description/TF、mock state/sensor、diagnostics 和 safety command gateway 能独立启动/关闭。
3. **第三项：接通 Nav2 最小闭环**，使用明确标记的仿真/虚拟机器人状态与障碍物输入，验证规划、控制、命令门控和反馈链。
4. **第四项：建立自动化故障注入与回归**，覆盖传感器断流、TF 丢失、定位跳变、Costmap stale、Nav2 节点退出、命令超时和停止链。
5. **第五项：把已有 MID-360、GNSS、LIO、双目和 Lite3 研究转成实际 ROS adapter/算法模块**，按接口依赖排序，避免重复实现已存在的核心算法。
6. 并行维护硬件 Gate、风险登记和真机待验证清单；不因硬件未知而停止硬件无关软件开发。

阶段完成必须同时给出：代码/配置路径、可复现命令、实际构建/测试结果、日志/CI 证据、环境等级、已知限制和下一 Gate。只有设计文档而无实现的项目不得标为代码完成；只有 VM 通过不得标为真机完成。

### 6. 项目进度统计口径调整

- 不再以源码审计篇数、内核研究深度或 CI 测试数量单独代表项目完成百分比。
- 分别统计：系统设计、代码实现、VM 集成/仿真、目标硬件台架、真机封闭场地验证；同时给出完整导航闭环已实现/已验证的能力清单。
- 组件按“未开始 / 设计中 / 已实现未验证 / L1 / L2 / L3 / L4 / L5”标记；不把不同证据等级混为一个完成状态。
- 本次调整不追溯性修改既有历史完成记录；既有记录继续保留其当时环境和证据边界。

### 7. 当前明确不做

- 不继续无明确导航用例的 Linux 内核/BPF 深挖。
- 不等待 N1 所有源码审计完成才开始编码。
- 不把 VM 简化机器人模型当作 Lite3 真机动力学模型。
- 不在真机接口、控制权和安全 SOP 未确认时发送运动/关节命令。
- 不擅自创建新分支；本导航专项继续只在 nav 分支推进，达到 N9 验收后再审查是否合并 main。
- 本轮增量（2026-11-26 / v0.3.146）：依据 Livox 官方 MID-360 HMS 文档补齐 key 0x8011 诊断码解析。确认 HMS 为设备周期性主动推送；每个 uint32 编码由 abnormal ID（Byte[3:2]）、reserved（Byte[1]）、level（Byte[0]）组成，等级 1=Info、2=Warning、3=Error、4=Fatal；key 0x8011 固定 32 bytes / 8 个 uint32 槽。解析器现严格校验长度、过滤零槽，输出原始值/slot/ID/reserved/level/目录匹配/建议；未知 ID 与未知等级不猜测；为 0x021C（MID-360L）和 0x0401（MID-360S）保留型号范围。已录入官方 0x0102–0x040A 公开诊断目录，重点覆盖 0x0402 PTP 停止/时间差大、0x0403 不支持 1588v2.1、0x0404/0x0407/0x0408/0x0409 PPS/GPS 异常、0x0405 同步异常、0x0406 精度低、0x040A PTP/gPTP 同时存在。PCAP 审计器将 HMS 纳入同一控制诊断快照；新增 8 槽/零槽/未知码/错误长度测试及 HMS+time_offset 集成测试；更新 doc/Navigation/09 §19、Navigation README 与 P2 workflow。代码提交：HMS parser `dbe84e30c702ef55d22dad4ac6c54e1f004edbcc`；parser tests `754344a1b46918fe2b10a674f3c660690cae4c70`；PCAP HMS extraction `11982cd1568d8c7b79e84506ea4901845922860e`；PCAP integration tests `b85499bfe656e05be6d6e4076e5619481a9c9826`；workflow duplicate cleanup `5be34d92e96f676c2b455759d2038d35d2ab29fd`；doc09 §19 `c0208b54e002c2a7333e17ce82c637d5caee870c`；README `90307678eee64e0c1532ce1c3269c028c0c5c558`。GitHub Actions run `45734674926` success（job `139624911411`，head `5be34d92e96f676c2b455759d2038d35d2ab29fd`）：MID-360 control parser **8/8**（含 HMS 编码/未知码/长度用例）、MID-360 capture integration **10/10**、PCAPNG **16/16**、network decoder **13/13**、UDP sequence **8/8**、PTP correlation **19/19**，其余工作流测试组与 py_compile/bash -n 均通过；此前被后续 push 取消的 run 不作为验证依据。验证边界：HMS 码表是静态官方文档映射，测试为合成 payload；尚无真实设备 HMS push、故障注入、固件型号核验或厂商诊断工具输出，仍“需要实物/授权，未完成”。HMS 不得直接驱动机器人运动、重启传感器或切换时钟源，安全降级策略须经系统安全分析批准。

- 本轮增量（2026-11-26 / v0.3.145）：依据 Livox MID-360 官方协议 v1.4.12 完成控制面时间诊断协议闭环：确认控制 UDP 56100、状态推送 56200，0x0101 查询 ACK 与 0x0102 主动推送的 TLV 布局、24-byte 控制头及 CRC16/CRC32 合同；新增严格解析器解码 0x8009 local_time_now、0x800A last_sync_time、0x800B signed time_offset=t0−t1、0x800C time_sync_type、0x800E lidar_diag_status，并把 control/push 诊断快照接入 PCAP 审计，默认最多保留 4096 项。特别区分点云 time_type=1（PTP/gPTP）与控制诊断 time_sync_type=1（仅 IEEE 1588v2.0 PTP），官方 key 0x800C 没有单独 gPTP 枚举；last_sync_time 与 time_offset 均为设备报告快照，不代表实时锁定或精度。新增 parser、capture integration 合成测试，更新 doc/Navigation/09 §18、Navigation README 和 P2 workflow。代码提交：control parser `0acc2a0161affa8e39343392f0baede666ca5446`；control parser tests `6ce56f8094ab83cedbfe7bd219d711b5998a7d15`；control port classifier `9508c8601c321cef2d30951a826b7e54d9ca8830`；capture audit integration `e5618677314630078464a93fc7527c8af88d35e5`；integration tests `f7e6e92ab1e956267ec74030f7a0c911a05d129e`（测试 fixture byte 修正）；workflow `28d86285bc43ecc52281b3123683002660c24d79`；doc09 §18 `4ef7f20e58468f30dc53975c6453ccf96d89c68f`；README `a47ab80b9d5b05e75183d2916b4a458adca999b9`。GitHub Actions run `45733929076` success（job `139622468770`，head `0c5b523dec5c28de387b0400ed40960cb4cf825a`）：MID-360 control parser **5/5**、MID-360 capture integration **10/10**（含 control port 诊断集成）、PCAPNG **16/16**、network decoder **13/13**、UDP sequence **8/8**、PTP correlation **19/19**，其余工作流测试组及 py_compile/bash -n 均通过；前序 run `45733828589` 因后续 push 触发 concurrency 取消，不作为验证依据。验证边界：当前只有协议源码与合成数据；没有真实 MID-360 0x0101 ACK/0x0102 push 抓包、设备固件行为、Orin PHC/ptp4l/pmc 联合证据，均“需要实物/授权，未完成”。

- 本轮增量（2026-11-26 / v0.3.144）：进一步核对 Livox gPTP 专属 profile 后发现：其 gPTP 说明采用 AUTOSAR Time Sync over Ethernet 对 IEEE 802.1AS 的车载要求，取消 Announce、不支持 BMCA，master 侧不发送 Delay_Req，由 domain controller 担任 master、MID-360 担任 slave；其链路延迟/offset 交换不能套用 PTPv2.0 UDP/IP E2E Delay_Req/Delay_Resp 语义。PTP 审计器新增 `ethernet_l2_sync_source_observations`，按 section/interface/domain/sourcePortIdentity 统计 L2 Sync/Follow_Up 来源；多个 L2 source 只标记为多个报文发送者，不推断多个 active GM 或选中源。`multiple_gm_candidates_by_domain` 解释中明确其仅适用于 Announce-based PTP profile，不适用于该 gPTP AUTOSAR profile。新增两项合成测试，doc/Navigation/09 §17.5 记录 profile-specific 边界。提交：L2 Sync source audit `b712d754adbccc7ee13ed6b2f0ef0c9876034341`；测试 `a984bf277c2baf86d7fb14bfdb4ccc9f50d8236c`；doc09 §17.5 `c815a38de7b4ac8d4fbe9e333e56f82720590b92`；TaskPlan 本轮状态 `1fcc0cc71a8a619921fa9a8d0e4884b30c0a3161`。GitHub Actions run `45733219425` success（job `139620148299`）：PTP parser/correlation **19/19**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组与 shell syntax 均通过。较早 run `45733206210` 因后续 push 触发 concurrency 取消，不作为验证依据。验证仅为 Python 3.12 合成测试和脚本语法；真实 domain controller / gPTP profile 状态仍需设备/交换机证据。

- 本轮增量（2026-11-26 / v0.3.143）：依据 Livox MID-360 官方时间同步文档补充协议部署风险：设备支持 IEEE 1588v2.0 UDP/IP PTP、gPTP L2、GPS；PTP 不支持 IEEE 1588v2.1；不建议 IEEE 1588v2.0 与 gPTP 同时存在；多 Master Clock 网络不受支持；Livox PTP 使用 two-step E2E Sync/Follow_Up/Delay_Req/Delay_Resp。PTP 审计器新增有界 `ptp_transport_observations`，按 section/interface/transport 汇总 UDP/IP 与 Ethernet-L2 PTP；同一接口同时出现两类传输时输出 `mixed_ptp_transport_interfaces` 风险提示，但不把 L2 PTP 自动判定为 gPTP profile，也不宣称传感器实际使用其中任何一种。新增 `multiple_gm_candidates_by_domain`，同一 domain 的 Announce 宣告多个不同 GM identity 时报告候选冲突风险，不推断 BMCA 选举结果。新增两项 PTP 合成测试，更新 doc/Navigation/09 §17 与 Navigation README。提交：PTP transport/multi-GM audit `785e7b5903d171102bcf3a56430dac743f81cfbf`；测试 `3fd6298c3514e29a7bcb5093282ce07ba29f1770`；doc09 §17 `2d1017e2eadfceca03cec8e7432295d5a28ca637`；README `d4f3b51acbff05f59d35721afa4145b25e5628b4`；TaskPlan 状态回填 `903ce3e3d105b44648fdb742f1729afa676f6c98`。GitHub Actions run `45733060826` success（job `139619614898`）：PTP parser/correlation **17/17**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组和 shell syntax 均通过。较早 run `45733048214` 因后续 push 触发 concurrency 取消，不作为验证依据。验证仅为 Python 3.12 合成测试和脚本语法；真实网络中多 GM、PTP/gPTP 共存、实际 profile 和传感器同步模式仍需设备/网络抓包及运行态证据。

- 本轮增量（2026-11-26 / v0.3.142）：对本轮新增的时间关联元数据实施有界保护：PTP capture windows 默认最多 4096 组，MID-360 sensor-time observations 默认最多 4096 组，PTP↔sensor co-observation 样本默认最多 4096 组；超限时显式输出 eviction/truncation 计数和上限，避免长 PCAP 或异常多接口/端点使审计器元数据无界增长。新增 PTP capture-window bound 与 MID-360 sensor observation bound 合成测试，更新 doc/Navigation/09 §16.4。提交：PTP capture-window bound `eb4ae545b41b67eedb2f947f1dba48c9f3d69e5c`；PTP bound test `d3c0a48ed56c968a976f811e128ebe736ba5d514`；MID-360 observation/co-observation bounds `ac116f00f5f2f5879dfb608749eca139e93e0cfe`；MID-360 bound test `22989156144bcddaf89f6eecf79f15bf056d18c7`；doc09 update `1e90fb215da7665d8794e4e456825b5dd8f87bcb`；TaskPlan 本轮记录 `b22befb1c411c47ab7dc30f3e0e08824e01bbb89`。GitHub Actions run `45732630991` success（job `139618140837`）：PTP parser/correlation **15/15**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组与 shell syntax 均通过。run `45732621533`、`45732610924`、`45732602923` 因同一 workflow concurrency 下后续 push 触发取消，不是测试失败；最终 run `45732630991` 完整成功。验证仅为 Python 3.12 合成测试和脚本语法；真实 MID-360 PCAP、Orin PHC/ptp4l/pmc 状态、sensor domain binding 仍需实物/授权，未完成。

- 本轮增量（2026-11-26 / v0.3.141）：加固 PTP Pdelay 三消息关联：`Pdelay_Resp_Follow_Up.sourcePortIdentity` 必须与对应 `Pdelay_Resp.sourcePortIdentity` 一致；错误 responder 不消费 pending response，允许后续正确 Follow_Up 完成关联，并新增 mismatch 计数。`PtpCorrelationAudit` 增加按 PCAP section/interface/domain 分区的 PTP capture 时间窗口。`audit_mid360_pcap.py` 新增按 stream/endpoint/time_type 汇总的 sensor timestamp 与 capture timestamp min/max，并只在同一 section/interface 且 capture 时间窗口重叠时生成 PTP↔MID-360 共观测候选；明确 `time_type=1` 与同期 PTP domain 的共现不等于传感器实际绑定该 domain，更不证明 PTP lock/精度。新增 PTP responder mismatch、capture window partition、MID-360 time_type 分离和非绑定共观测合成测试；更新 doc/Navigation/09 §16 与 Navigation README。提交：PTP correlator `9b458574dcc0fa69f962759a2c8a89f9f4f3037b`；PTP tests `cd0099b3ee1967b8f639816556d5e153aa6ee9a5`；MID-360 capture CLI `7135a081d5b411c7281bc4fb347b86db59f3108f`；capture tests `2580a988d6c35d01b319c3d965659fb0d67b0e56`；doc09 §16 `d3b19d5948d98392dd85ffa397fbf2f0f93c92dd`；README index `72c104c863a03689a5c6856214842d43207c6209`；TaskPlan 本轮记录 `e107cb7a574fb378a974d6ce77be6b6648ace15a`。GitHub Actions run `45732445141` success（job `139617550277`）：PTP parser/correlation **14/14**、MID-360 capture integration **8/8**、PCAPNG **16/16**、network decoder **13/13**，其余工作流测试组与 shell syntax 均通过。较早 run `45732421643` 因同一 workflow concurrency 下后续 push 触发取消，不是测试失败；最终 run `45732445141` 完整成功。验证仅为 Python 3.12 合成测试和脚本语法；真实 MID-360 PCAP、Orin PHC/ptp4l/pmc 状态、sensor domain binding 仍需实物/授权，未完成。
- 本轮增量（2026-11-26 / v0.3.140）：扩展 `scripts/ptp_packet_audit.py` 的 `PtpCorrelationAudit`，pending exchange 由布尔标记改为保留完整 PTP message；新增最多 32 组 timestamp exchange 样本，分别保存 two-step Sync/Follow_Up 的 originTimestamp/preciseOriginTimestamp、双方 signed correctionField、sourcePortIdentity/sequenceId/domain、capture timestamp、transport/interface；E2E Delay_Req/Delay_Resp 保留请求 originTimestamp、响应 receiveTimestamp 与双方 correctionField；Pdelay 在 Follow_Up 到达时保留 Req/Resp/Follow_Up 三消息完整样本。仍不使用 PCAP capture timestamp 作为 NIC event timestamp，不计算 offset、meanPathDelay、asymmetry 或时钟精度。依据 IEEE 1588-2008 §9.5、§11.2–11.4 的事件时间戳/修正字段计算合同（doc09 §15.5），以及 LinuxPTP PMC management IDs 文档（doc09 §15.6），补充 Orin `ethtool -T`、网卡↔PHC 映射、ptp4l、pmc `PORT_DATA_SET/PARENT_DATA_SET/CURRENT_DATA_SET/TIME_STATUS_NP`、phc2sys 与同一 UTC 时刻 PCAP 的联合取证清单。新增合成测试验证 Sync/FU 时间戳与正负 correctionField、E2E timestamp/capture timestamp 分离和 Pdelay 三消息完整样本；待 Actions 确认。更新 doc09 §15.5–15.6 与 Navigation README。代码提交 `ef5f5eb63a0da07010444dccbe13fd65125571d6`、`34cda17dfa24207418d187e7ad564f960595abc1`、类型标注修正 `807175a2fa789e9dee1f20d24490027f66c6b9ab`；测试提交 `0d5b4dd52818da68b630f7582e3b0f78f4229cdf`、`f6e528e3c838ef25946d66ce2a46229ba6e44bcf`；专题文档提交 `fc67c71403eb995ab3eb5b69c1c0292ff226be4a`；README 提交 `7d735c9e2a0900fb11f7b6372ffea3fa5b0090bf`；扩展只读 `tools/collect_ptp_host_inventory.sh`，增加 `pmc -u -b 0 -d $PTP_DOMAIN` 的 PORT_DATA_SET/PARENT_DATA_SET/CURRENT_DATA_SET/TIME_PROPERTIES_DATA_SET/TIME_STATUS_NP GET 查询和 ptp4l/phc2sys journal 采集，不修改服务或时钟；CI 将其纳入 bash -n，脚本提交 `5d38d28d7ada75d737dde13ab0377117763cca72`、workflow 提交 `2648bb11e47632e8052258633926b69772263c48`，Actions run `45731729018` 因 workflow 的 bash -n 命令列表缺少前一行续行符，导致 collector 路径被 shell 当作命令执行（exit 126），并非脚本语法错误；已在 workflow commit `e448b8077c8db2feff4240b4253a3bb393f8a607` 修复续行符，修复后 Actions run `45731808015` success（job success，PTP parser tests 12/12、MID-360 capture integration tests 6/6；新增 collector shell syntax 检查通过）。doc09 §15.3–15.6 已按编号整理，最终文档排序提交 `82e79a808dc2b29e010f323172547c1c9f6035f1`。实机 Orin/PHC/ptp4l、真实 MID-360 PTP PCAP、PTP profile 和硬件事件时间戳仍未验证。
- 本轮增量（2026-11-26 / v0.3.139）：扩展 `scripts/ptp_packet_audit.py`，新增有界 `PtpAnnounceAudit`：按 `(domainNumber, sourcePortIdentity)` 独立追踪 Announce 16-bit sequenceId 的连续、前向 gap、重复与迟到/乱序观察；按 `(domainNumber, grandmasterIdentity)` 汇总观察到的 GM 候选声明及 priority1、clockClass、clockAccuracy、offsetScaledLogVariance、priority2、stepsRemoved、timeSource、announcing source；记录同一宣告源的 GM identity 变化及 capture timestamp。候选/source 状态与变化样本有界并报告 eviction。新增合成测试覆盖竞争 GM、跨 domain 隔离、来源 GM 变化、sequence gap/late、状态有界；PTP parser 测试预期由 9 项增至 11 项，待 GitHub Actions 实际运行确认。更新 `doc/Navigation/09` §15.4 与 Navigation README。依据 IEEE 1588 默认 BMCA、IEEE 802.1AS gPTP 及 LinuxPTP profile 参数资料，明确本实现只观测 Announce，不执行 BMCA、不推断 active GM；不根据无配置 interval 的抓包缺口判定 announce timeout。gPTP profile/version、接收端 foreign-master records/port state、ptp4l/pmc 运行状态、实际 GM failover 均未验证；真实 MID-360/Orin PCAP 仍未取得。首次 Actions run `45731282482` 发现测试暴露一个真实审计器缺陷：迟到 sequenceId 会回退 high-water mark，导致后续产生重复 gap 计数；已修正为仅按前向半区间推进 high-water mark，迟到/乱序包只计数、不回退状态。修正代码提交 `8bcf7d3a1e823058190fd44b60e38a5df1d27dba`，修正后的 Actions run `45731346391` success：PTP parser tests 11/11、MID-360 capture integration tests 6/6，整项 job success；前一次 run `45731282482` 的失败原因与修复均保留在记录中。代码提交 `fb766720c1a8530cd85a9f0755b2eab6312b5a2d`；测试提交 `f56de966f7027dbdf5cdf73d23148deda727bb4f`；文档提交 `1314682525bd25424c4b66f3cf5362316c723057`；README 提交 `9ff5834fcc8017c6a1ffedf145631fa7119698e0`。
- 本轮增量（2026-11-25 / v0.3.138）：新增 `scripts/ptp_packet_audit.py`，对 PCAP/PCAPNG 中 PTPv2.0 UDP/IP（319/320）与 Ethernet L2（EtherType 0x88F7）报文进行流式提取；解析 34-byte common header、timestamp、correctionField、sourcePortIdentity、domain、sequence、twoStepFlag 和 Announce 的 currentUtcOffset/GM identity/priority/clockQuality/stepsRemoved/timeSource；实现 two-step Sync↔Follow_Up、Delay_Req↔Delay_Resp、Pdelay_Req↔Pdelay_Resp↔Follow_Up 有界配对。`audit_mid360_pcap.py` 增加 `ptp_audit` 报告，与 MID-360 UDP 数据流同次遍历完成，不缓存整份 pcap。依据 MID-360 官方 v1.4.12 对 IEEE1588v2.0 UDP/IP 与 gPTP L2 的支持，区分两种 transport；PTP parser 严格拒绝 minorVersionPTP 非零（IEEE1588-2019 v2.1 字段布局），gPTP profile 版本/设备行为仍待实机 pcap 证实。新增 PTP 合成测试和 CLI 集成测试；Actions run `45643176003` success，PTP parser/correlation tests 9/9、capture audit tests 6/6，其他 parser/network/sequence 测试组亦通过。报告仅证明报文存在与消息配对，不证明 GM selection、PTP lock、PHC hardware timestamp、offset/path delay 或同步精度。关键提交：PTP parser `f5b9807df01eaa01548b75c3f35e8b9346925090`；streaming audit `72a47222f3cd676746312b09719f14c7ea5acf8e`；CLI 集成 `690b34ddfbe97f6515cf6b99708dde373454a52c`；Announce parser `7c16e0d1c497914dbbc7505f5ba92371f757a030`；PTPv2.1 fence `b76e4818dce8ca0c452a0de8ffeebc4fc0a039ba`；测试 `c4c398d815ec049cbd18bdf53f9d404c6411df2f` / `0e2ad97f76f440c561cc3d6c0bff18d1820aac12` / `5d8e1615ec9f62ce02be7a52484e056e59f62669`；CI `dce1f979f50ecb9482d4c7a97de28c2e811adcf5`；doc09 §15 `40d816b0efa668ea6ffcdb5af40b34d2237094a6` / `0a962ada8c4e18f98c20e4958d37f2bdf0fc5731`；README `22afb30c8a0cadd3380256662a2b21eaf93b5e6d`。
- 本轮增量（2026-11-25 / v0.3.137）：新增 `scripts/livox_udp_sequence_audit.py`，按 section/interface/IP/port flow 隔离点云流，使用 16-bit `udp_cnt` 跟踪连续序号、前向缺口估计、迟到补齐、重复、乱序和有界 pending gap；处理 uint16 wrap；对 `udp_cnt=0` 仅报告 `frame_reset_candidate`，不将 `frame_cnt` 作为通用帧真值，因为官方协议明确其在 non-repetitive scan 无效。CLI `scripts/audit_mid360_pcap.py` 输出 `point_cloud_sequence_audits`、`sequence_event_counts` 和样本 udp_cnt/frame_cnt；不对 IMU 使用点云计数规则。文档 doc09 §14、Navigation README、CI 已更新。CI Actions run `45642338867` success：序号审计单测 5/5、集成 capture audit 5/5，其他原有 parser/network 测试组亦通过。缺口只表示抓包遍历顺序观察到的 counter gap，不证明网络丢包；NIC/kernel/capture drops、过滤、抓包接口、文件截断与乱序均可能影响结果。真实 MID-360 pcap、设备 pattern_mode/firmware、网络与 Orin 实机验证仍未完成。 关键提交：sequence auditor `177e7579c2d19a23b7fad99867068937e110679e`；CLI 集成 `d40a2ce82540c7e44d56846ec1be45c083ec7a73` / `36de64ca02491b96e38719c1d3747ce44f227f83`；序号语义修正 `ce8ed3b50b8dc2e28112f58010b556ad9065641e` / `41698929e43d9b7897aa6fde170fb7b79cb85c7b` / `05f9b5252bb9e2985fe6b6b600c226e26fe4448a`；测试 `1c064d75194d99f35d51cca1fba41623d561e416` / `8bb9202350dc69fb99b954dfefefd553956d3c6f`；CI `c9d8afa6e597ccbfd2e2c160ac90357a77ab6c57` / `2ba7448817443d6a12c4f0b3ae8b2931b150257c`；doc09 §14 `0e1bd6876d5e3030e343653a5cef9fb70306a00f` / `712e5aa38a5de0118864e7bc470ed3d357c3783a`；README `2a4d3d4ac9dda8b8eae9e5389c5d24fa088583a1`。
- 本轮增量（2026-11-25 / v0.3.136）：新增 `scripts/network_packet_decoder.py`，支持 Ethernet/VLAN、Linux cooked v1/v2、Raw IP、IPv4/IPv6/UDP 解码；校验 IP/UDP 长度边界、IPv4 options、IPv6 扩展头链，标记 IPv4/IPv6 分片而不把首片误认完整 UDP；截断 capture record 跳过；保留 capture timestamp/interface/section metadata。新增 `scripts/audit_mid360_pcap.py`，流式读取 PCAP/PCAPNG、按 Livox 官方设备侧端口 56200/56300/56400/56500 分类，并将点云/IMU UDP payload 接入既有 MID-360 v1.4.12 CRC/布局解析器；host receive port 仅通过参数配置，56000 仅 discovery 不计入数据流。新增网络解码与 capture audit 合成测试，PCAP/PCAPNG reader 增加 auto-detect；doc09 §13、Navigation README 和 CI 已更新。CI 中先后发现 workflow py_compile 续行符、unittest 命令插入位置和测试文件 import 换行错误；均根据 Actions 日志定位并修复。最终 Actions run `45641354918` success：PCAP/PCAPNG 16 项、网络解码 13 项、MID-360 capture audit 3 项测试全部通过；原有相关测试组也通过。真实设备 pcap、IP fragment reassembly、NIC checksum offload、Orin capture、Wireshark/tcpdump interoperability 仍未验证。 关键提交：network decoder `2b42cfaee3bbde30ac9f017c6e2da69fc1bb23b7`；capture CLI `965346dd6b60e65289ebe600d0cf5315bdac1091`；network tests `6bd0d7f2ee0ac1ff4e71807ed9ebfb98a8851d94` / `d7a0abed16958d778fb24917cf3b36cac21e09d4`；workflow 修正 `26e1dc6d2548ed19e7dc45349bf8da81bf390dc7`；最终测试 import 修正 `414d3c8517a356ac3e4be4cd6580a3d2d5ad8c23`；doc09 §13 `17913e0635e25be9730e888738a8de2b23900548`；README `5e95f6ea12df50b16f682c40200e7b860143be8b`。
- 本轮增量（2026-11-25 / v0.3.135）：新增 scripts/pcapng_reader.py，支持 classic PCAP（四种 endian/微秒/纳秒 magic）及 PCAPNG SHB/IDB/EPB/SPB，保留 section/interface/link_type/snaplen/captured-vs-original length/raw ticks/capture_timestamp_ns；实现 IDB if_tsresol（十进制/二进制）与 if_tsoffset 换算，SPB 明确无时间戳。新增 scripts/tests/test_pcapng_reader.py 合成测试，CI push/PR path、py_compile、unittest 已接入；doc09 §12 与 Navigation README 已更新。未实现 Ethernet/VLAN/IP/UDP 解码、IP 分片、PCAPNG 其他扩展 block，也未完成真实 Orin/MID-360 抓包互操作验证。所有时间字段仅代表抓包时间，禁止与 LiDAR sensor timestamp/时钟偏差混同。 CI 首次 run `45640029235` 在 py_compile 因新增 parser 行缺少 shell 续行符失败（Permission denied: scripts/pcapng_reader.py），已在 workflow commit `bf2f74706976487f4c46a622cf9f3b4290486af9` 修复；随后发现 classic PCAP 合成测试 magic fixture 多写了一层反斜杠，已修复于测试 commit `9099b86cb2ef2eec2facad724eaef18621c1a6a2`；Actions run `45640254475` success，PCAP/PCAPNG 专项测试 12/12 通过，整体 job success。前两次失败分别是 workflow 续行符和测试 fixture 编码问题，均已修复。 后续代码审查补正 PCAPNG 可重复 IPv4/IPv6 interface options（仅对标准 singleton option 拒绝重复），并增加跨 section endian/interface reset 测试；最终 Actions run `45640385176` success，PCAP/PCAPNG 专项测试 **14/14** 通过。
- 本轮实施记录（2026-11-25 / v0.3.134）：MID-360 parser `7e4495c93f10b9c9e7dda68d5b70eb86cd5def62`；synthetic tests `2c52e6e13be19c85928125ee7222997459e7fe2b`；doc09 §11 `754b80bb0b8523599cb4e37b68a85486e07e6a49`；README index `4fe04f7613f0b26f2c1636c9c8ee41c65d108ac7`；workflow 初版 `2afdbe2e5015103c156407c76c08b84c0757c3ad` 因 py_compile 行续行符错误失败，已修正 workflow commit `ccfc54fd9b0266b0e81e76eca654da80142c94c1`，修正后 Actions run `45639669329` success，MID-360 parser 单测 12/12 通过，workflow 全部步骤成功；TaskPlan 本轮提交 `16d1de44822e40a1e77ce7c2ae70f068ed3837b6`。真实设备 pcap 与 PCAP 解析仍未完成。
- 本轮增量（2026-11-25）：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，完成 GNSS 驯服 PTP GM 与 PPS+历元标签扇出两种器件级拓扑的误差链、设备接口、失锁/holdover、冗余和采购 Gate 比较。依据 Livox 官方资料，MID-360 支持 IEEE 1588v2.0 UDP/IP、gPTP L2、PPS+GPRMC，明确不支持 IEEE 1588v2.1，并不建议 PTP v2.0 与 gPTP 混用；PTP 优先于 GPS，故必须实测 PTP 失锁/恢复切换，不得预设无缝 fallback。u-blox ZED-F9P 有可配置 TIMEPULSE 与 UBX-TIM-TP 脉冲时间标签能力，但不是 PTP GM；标签必须与具体 PPS 边沿精确关联。比较 Microchip TimeProvider 4100 与 Safran SecureSync 2400/1204-32 公开能力，指出产品指标依型号/选件/振荡器/测试条件，不能当作本项目端到端误差保证。形成 ADR 候选结论：A（独立 GNSS-disciplined PTP GM）优先进入下一轮设计，B（PPS+label fanout）作为备选/独立验证路径，C（NTP/software）仅降级；ADR 状态 PROPOSED / NOT DECIDED。新增 TIME-022..032 测试合同。GM 采购型号、价格/交期、F9P 实际输出、Orin PHC/交换机、MID-360 失锁行为、Color H01R1 电气与曝光同步、Lite3 本体时钟及误差预算均未验收；需要实物/授权，未完成。无代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续核对器件级接口后修订 doc/Navigation/16 §11–12。确认 Safran SecureSync 2400 主机内置 ETH0/ETH1 PTP（双端口、Master/Slave、IEEE 1588-2008、多个 profiles）与 1204-32 选件（单 SFP、PTP Ordinary Clock、Master-only、独立 1PPS BNC）是两套不同实现；30 ns（3σ）仅适用于 1204-32 crossover cable 条件，禁止外推到交换机网络。补齐 Microchip TimeProvider 4100 Release 2.2 的系列级平台接口摘要（8 Ethernet、2×1PPS/ToD、2×1PPS/10MHz、mini OCXO/Super OCXO/Rb 选项等），但完整 SKU/许可/选件仍需书面报价确认。进一步核对 ZED-F9P Integration Manual R16 §3.13：UBX-TIM-TP 是 next-pulse 标签，建议 TIM-TP 与 TIMEPULSE 都为 1Hz；T1 后消息标记 T2，NAV-PVT 可能对应上一历元，禁止按串口批次/接收时刻配对；未锁定时 1Hz 脉冲可能仍输出，但 TOW 对齐仅在 GPS time locked 时维持。明确 pulse edge、week/TOW、timeBase、validity、receiver generation 和校准延迟的关联键；新增 TIME-033..036（next-pulse/off-by-one、unlocked pulse、SecureSync 实现区分、完整订货编码审计）。ADR 仍 PROPOSED / NOT DECIDED；无设备、代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续审计 PTP 网络交换设备与 NIC 兼容性，扩展 doc/Navigation/16 §13–14。核对 Cisco IE3x00/IE3400/IE3500/IE9300 官方 PTP 限制：multicast-only；BC only two-step；TC 将 one-step Sync 转为 two-step；Default Profile 使用 delay_request，Power Profile 使用 peer_delay 并要求特定 Announce TLV；QinQ 不支持；IE9300/IE3500 的 BC/TC per-hop 数值仅作平台参考，SFP/拓扑/配置会改变精度。核对 Microchip LAN9668/EVB-LAN9668：支持 BC/TC/Master/Slave、PHY hardware timestamp 与 1PPS/DPLL，但 EVB 是开发评估板，不是量产采购定案。新增 TIME-037..040，要求先从 MID-360 实际报文确认 multicast/unicast、delay mechanism、one/two-step、VLAN，再判断 Cisco Default Profile 或 LAN9668 台架兼容性。当前不批准交换机采购；Orin 实际 NIC PHC、MID-360 报文、交换机端到端误差和路径切换均需实物/授权，未完成。无代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续审计 See3CAM_50CUG 彩色目标 SKU 与 Jetson AGX Orin PTP。e-con 官方产品页已明确列出预选 Color SKU See3CAM_50CUG_CXXCC_BX_H01R1、外部 Trigger、6-pin GPIO 和 Color Datasheet/Getting Started/Extension Unit SDK 文档入口；但本轮可实际读取的完整电气手册是单色 50CUGM Rev1.1（H02R1），其中 Trigger/Strobe 电气数值仅可作为同系列参考，禁止迁移到 Color H01R1。官方产品页说明 software-trigger 模式下相机等待 HID 命令且不会持续 stream，故不能将其当作连续双目硬触发同步。NVIDIA AGX Orin Developer Kit 32GB 的官方论坛实测展示 hardware TX/RX timestamp 与 PHC 0；平台指南确认 P3737 carrier 有 MGBE 端口，自定义载板仍须单独核验；HTE 文档提供部分 AON GPIO/LIC IRQ 硬件时间戳能力，可列为 Strobe 回采候选。更新 doc/Navigation/15 §12–13，新增 TIME-017..021。方案 A 获得平台可行性证据但未在本项目目标板验收；Color H01R1 电气/连续触发、目标载板 PHC/HTE、PTP servo/偏差仍需正式手册/实物验证；无代码、接线、构建、仿真或硬件测试。
- 本轮新增（2026-11-25）：建立 GLONASS CDMA ICD 官方受控版本来源链。Roscosmos Order No.324 指定 RKS 保存并官方发布 FDMA L1/L2 Edition 5.1 与 CDMA L1/L2/L3 Edition 1.0 受控版本；GLONASS-SVO EVI 公开目录列出四份 2016 CDMA Edition 1.0 文档，GPS World/UNOOSA 可交叉追溯其历史 RKS 原始 URL。但 RKS PDF 直连本轮超时/不可访问，尚无受控原件、修订/签章/哈希回读，因此状态为 PUBLIC_CATALOG_LISTED / OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED；continuous UTC 新字段仍 UNSPECIFIED_IN_VERIFIED_CONTROLLED_ICD。新增 doc/Navigation/14 §4.19.9 与官方受控文件获取门禁；本轮进一步识别公开材料年份差异：GPS World 2016-12 报道称 RKS 发布的是 draft versions，GLONASS-SVO EVI 目录将四份文件列为 Edition 1.0/2016，而 UNOOSA/ICG 2019 状态表记录 ICD 1.0 (2017)；Roscosmos Order No.324 确认 Edition 1.0 受控版本由 RKS 管理但未给出批准日期。故 2016 暂为历史草案公开年份、2017 为 ICG 状态表记录年份，二者关系未由受控原件证明；四份 RKS 历史 URL 本轮均无法通过 Web 访问层打开，不代表文件已删除。新增 doc/Navigation/14 §4.19.10，保持 OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，不推断新版/批准日期；未修改代码、未实现/运行测试、未进行硬件验证。
- 本轮新增（2026-11-25）：完成全系统传感器时钟域与时间同步首轮审计，新增 doc/Navigation/15。明确 GPST、PTP/gPTP/PHC、CLOCK_REALTIME、CLOCK_MONOTONIC、ROS Time、MID-360 三类 time_type、相机曝光/USB 接收时间和本体控制器时钟必须分域管理；提出 source→target 分段映射、uncertainty、mapping_generation 与 LOCKED/HOLDOVER/DEGRADED/LOST/INVALID 状态合同。核对 MID-360 官方协议：time_type 0/1/2、time_interval、首点 timestamp、PTP 优先级、PTP/GPS 同时可用时优先 PTP、time_offset=t0−t1 诊断字段；核对 See3CAM_50CUG 官方产品页，确认 Global Shutter/USB3.2/外部 trigger/GPIO，但连续双机触发的 sensor exposure 语义、电气参数和 UVC timestamp 仍未验证。定义方案 A（GNSS-disciplined PTP GM）/B（PPS+time-label fanout）/C（NTP/software 降级）及 TIME-001..016 测试合同。Jetson NIC/PHC、相机具体硬件/固件/trigger、F9P 实物输出、本体时钟均需实物/供应商证据；无代码/构建/测试/仿真/实机验证。


- 本轮增量（2026-11-25）：新增 MID-360 原始 UDP payload parser（scripts/livox_mid360_udp_parser.py）及独立单元测试（scripts/tests/test_livox_mid360_udp_parser.py），按 Livox 官方 MID-360 protocol v1.4.12 固定 36-byte header、小端序、time_type 0/1/2、data_type 0–3 sample layout、100 ns time_interval 单位与 CRC-32/ISO-HDLC 覆盖范围 timestamp+data；严格拒绝版本/长度/点数/类型/数据区长度/CRC 错误。测试向量全部为 synthetic，不是设备 golden capture。更新 doc/Navigation/09 §11、Navigation README 索引及 P2 workflow push/PR path、py_compile、unittest。当前没有实现 PCAP/PCAPNG 解析，没有真实 MID-360 pcap、固件行为、CRC 字段或 Orin capture 验证；必须保留该证据边界。后续先本地/CI 运行纯 Python 单测，再实现 PCAP 容器读取与真实抓包关联；仍仅在 nav 分支。

---

## 0. TaskPlan 管理规则（必须遵守）

1. **根目录 `TaskPlan.md` 是项目唯一进度真源。** 所有任务状态、阶段进度、完成证据、阻塞项、决策变更、测试结果和下一步动作必须写入本文件。
2. 其他文档只保存详细设计、接口说明、ADR、测试报告和稳定参考资料；不得只更新其他文档或对话而不回写本文件。
3. 每次推进必须更新本文件中的：当前阶段、变更任务状态、完成证据、Git commit SHA、测试/验证方式、风险/未决项、下一步动作。
4. 文档/设计完成不等于代码实现；仿真通过不等于真实机器狗通过；只有证据足够才标记任务完成。
5. **导航模块专项分支纪律（用户明确要求）：完整导航模块的研究、文档、代码、测试、CI 和相关决策只在 `nav` 分支进行。专项完成并通过 N9 验收前，不得将专项中间成果合并/复制到 `main`，不得在 `main` 上继续本专项。完成后先汇总差异、审查风险、形成回归证据和合并方案，再回到 `main`；是否合并以专项验收结论和用户既定主线治理规则执行。** 其他非导航专项仍按各自约定执行。
6. 状态标记：`[ ]` 未开始；`[~]` 实施中/部分完成；`[x]` 已完成且有证据；`[!]` 阻塞或风险。
7. 本文件超过约 30 KB 时按主题拆成 `TaskPlan_Part-*.md`。**拆分后仍必须把所有进度状态保留在本根文件**；分册只放详细设计，不放需要维护的重复进度清单。
8. 未知传感器参数、供电电流、质量、时延、速度、协方差和准确度一律标“待确认/待测”，不猜测、不照抄示例参数。

## 1. 项目目标、硬件基线与系统决策

### 1.1 完整导航模块目标
使用四足机器狗 + 3D LiDAR + 两台普通 RGB 相机（被动双目）+ RTK GNSS，结合机器人 IMU、经验证的本体状态估计和必要的外部定位/感知组件，构建从任务目标到安全运动执行反馈的完整导航闭环。Nav2 是候选导航框架/子系统，不是完整导航模块本身。

完整范围至少包括：任务/航点/区域管理；设备驱动、时间同步和标定；腿式 odometry/LIO/VIO/GNSS/SLAM 与融合定位；动态环境感知和目标跟踪；2D/3D/语义/拓扑/高程地图；地形可通行性与四足约束；全局路线、全局路径、局部轨迹和动态避障；Nav2 任务/规划/控制/Costmap/恢复；四足步态和厂商 SDK 适配；命令仲裁、watchdog、Collision Monitor 与独立急停；ROS 2 runtime、Jetson 部署、可观测性、数据记录和分层验收。

导航模块必须同时闭合“感知/定位→环境表达→规划决策”和“命令→安全仲裁→平台执行→真实反馈”两条链路。不得以 Nav2 action 成功、cmd_vel 已发布或仿真通过替代真实执行反馈与安全验收。

### 1.2 技术预选 BOM（未采购、待供应商确认）
- **本体：** DEEP Robotics Lite3 Venture；公开标称载荷 4.5 kg，具备外部 Ethernet 和 24V/12V/5V 扩展供电，但各路持续/峰值电流、安装 CAD、质心限制均待书面确认。
- **LiDAR：** Livox MID-360，3D、Ethernet/PointCloud2，主要几何避障传感器。
- **双目：** 2 × e-con Systems See3CAM_50CUG_CXXCC_BX_H01R1 Color（无镜头），配两只同型号匹配广角 C-mount 镜头和共同硬件 trigger。
- **RTK：** ArduSimple simpleRTK2B Budget / u-blox ZED-F9P + ANN-MB 天线；需要 NTRIP 或自建基站。
- **计算：** NVIDIA Jetson AGX Orin Developer Kit（64GB 开发配置）；另需工业 Ethernet switch、相机触发分配、电源/DC-DC/保险和定制安装板。
- **载荷预算：** 内部目标外设总质量 ≤3.6 kg（不是厂商认证上装值）。已核实设备小计约 1.330 kg；若采用两只 CIL530 镜头，候选小计约 1.664 kg，仍未包含相机本体与全部附件。已知设备端功率估算约 22.8–69.4 W，转换损耗/启动峰值待测；禁止未经厂商确认直接用 Lite3 24V 给 AGX 供电。
- 详细规格/风险/供电图见 [TaskPlan Part 1](TaskPlan_Part-01_ArchitectureAndHardware.md)、[ADR-0002](docs/decisions/ADR-0002-hardware-platform.md) 和 [power/mass budget](docs/implementation/power_mass_budget.md)。

### 1.3 软件版本策略
- 首轮按云深处公开方案复现 Ubuntu 22.04 + JetPack 6.1 + ROS 2 Humble。
- Orin 长期目标为 Ubuntu 24.04 + ROS 2 Jazzy；AGX Orin Developer Kit 使用 JetPack 7.2.1 base ISO 后按 NVIDIA 指引升级至 7.2.2。
- ROS 2 Lyrical（Ubuntu 26.04）待 Orin BSP/驱动支持成熟后再评估。
- 自研包保持 Humble/Jazzy 可移植；Lite3 厂商 SDK 与 Nav2 标准消息层隔离，不默认让 Foxy 与 Jazzy DDS 节点共享 domain。

### 1.4 系统分工与定位边界
- **定位：** 厂商可信腿式 odometry 若存在并通过时间/坐标/covariance 验证，优先作为 local odom；否则第一备用评估 Point-LIO + MID-360 内置 IMU。FAST-LIO2 为对照，Stereo VIO/FAST-LIVO2 后续评估。禁止用 IMU-only 积分伪造位置。
- **全局：** RTK 经 navsat_transform 和 quality gate 提供 map 位置约束；单天线 GNSS 静止时不能提供机身 yaw。
- **障碍物：** MID-360 为主几何源；双目深度云为补充观测；RGB 语义负责类别/跟踪，不替代几何测距。两路 observation source 保持独立。
- **Nav2：** Global/Local Costmap、Planner、Controller、BT、Velocity Smoother、Collision Monitor，再经 Lite3 安全 command adapter 和厂商步态控制器。
- **四足限制：** 2D costmap 不能替代落足点规划、坡度/台阶/沟坎/悬崖的 traversability。Collision Monitor 是软件防护，不是安全认证急停。
- **重要 Lite3 Gate：** 新版 sdk_deploy 的 DRDDS /IMU_DATA、/JOINTS_DATA 和 RobotStatus 不等于 nav_msgs/Odometry。正式 legged odometry、motion-host/AGX-host 分工及跨 Foxy/Jazzy 数据路径仍待厂商确认。见 [ADR-0003](docs/decisions/ADR-0003-lite3-ros-integration.md)、[vendor SDK assessment](docs/implementation/lite3_vendor_sdk_integration_assessment.md) 和 [supplier matrix](docs/interfaces/lite3_vendor_confirmation_matrix.md)。

---

## 2. 阶段任务清单（所有状态只在本节维护）

详细技术方案和实施说明见：
- [TaskPlan_Part-01：系统架构与硬件设计](TaskPlan_Part-01_ArchitectureAndHardware.md)
- [TaskPlan_Part-02：测试、风险与参考资料](TaskPlan_Part-02_TestingAndGovernance.md)
- [ADR-0002：硬件平台选型](docs/decisions/ADR-0002-hardware-platform.md)
- [ADR-0003：Lite3 ROS 集成路径](docs/decisions/ADR-0003-lite3-ros-integration.md)
- [ADR-0004：本体 odometry 缺失时的 LIO/VIO 备用方案](docs/decisions/ADR-0004-local-odometry-fallback.md)
- [Odometry fallback strategy](docs/implementation/odometry_fallback_strategy.md)
- [Lite3 厂商 SDK 集成评估](docs/implementation/lite3_vendor_sdk_integration_assessment.md)
- [硬件接口确认清单](docs/interfaces/hardware_interface_checklist.md)
- [Lite3 Venture 供应商技术确认矩阵](docs/interfaces/lite3_vendor_confirmation_matrix.md)

### 导航模块专项深研计划 N0–N9（仅在 nav 分支执行）

> 本专项覆盖完整导航模块；Nav2 对应 N6，不再作为全部研究对象。详细目录和专题交付物见 [doc/Navigation/README.md](doc/Navigation/README.md)。

- [x] N0 研究基线与范围冻结：已创建 nav 分支；研究目标已纠正为完整导航模块；已建立总体目录、系统架构与数据流框架、术语基线、证据等级和首轮上游仓库/commit 锚点。完成证据见 doc/Navigation/README.md、00_system_architecture_and_scope.md、01_end_to_end_dataflow_and_interfaces.md、02_subsystem_inventory_and_evidence_register.md。此状态仅表示研究范围/治理基线冻结，不代表各子系统源码研究完成。
- [~] N1 端到端数据流与接口审计：已建立系统级 producer/consumer 清单与 ROS 2 Jazzy 消息/action 契约；完成 Nav2 bringup→BT→Planner/Controller→Smoother→Collision Monitor 主链源码审计。Costmap 输入链详见 `doc/Navigation/05_sensor_to_costmap_observation_audit.md`；Costmap current 到 Planner/Controller 的等待/超时消费闭环详见 `doc/Navigation/06_costmap_health_and_consumers_audit.md`（Planner 默认 1.0s，Controller 默认 0.30s；超时路径已源码核验）。本轮增加 MID-360→deskew→elevation/grid_map→traversability 的跨子系统接口审计，详见 `doc/Navigation/07_mid360_elevation_traversability_audit.md`：固定 Livox Driver 2、elevation_mapping_cupy ROS2 branch、grid_map Jazzy 与传统 traversability_estimation 参考版本；识别出 elevation_mapping_cupy 默认 XYZ 输入会丢弃 Livox per-point timestamp/tag/line，且整帧按 header stamp 查询一次 TF，因此必须先完成逐点时间补偿再输入；Jetson Orin + MID-360 FPS 下降 issue #137 仍 open，v2.2.0 RTX 4090 性能数据不能外推到 Orin。仍未完成项目实际 adapter、驱动/SDK/ARM64 构建、运行 QoS/频率/延迟、LIO/deskew、Lite3 执行反馈与实机验证；当前证据为 E1/E2 上游资料/源码，不是项目运行证据。 本轮新增 `doc/Navigation/08_point_lio_fast_lio2_audit.md`：固定审计 CTU Point-LIO ROS2 fork 与 HKU FAST-LIO2 官方实现。Point-LIO ROS2 fork 已接入 Livox CustomMsg/逐点 offset_time，并按点时间推进状态、将点投影到 world；但 body cloud 不是 deskewed，world cloud 输出丢失逐点时间；`time_lag_imu_to_lidar` 疑似仅用于回退检查而未作用于同步消费端，且 parser 未显式读取 CustomMsg.timebase。FAST-LIO2 官方代码有 IMU 前向传播+反向 scan-end deskew，但官方仓库仍为 ROS1/catkin，不能直接用于 Jazzy。两者 LICENSE 文件均 GPL-2.0、package.xml 均写 BSD，许可证声明冲突，已列为冻结依赖前阻断 Gate。CTU fork 还依赖 MRS libs，仓库 CI 未证明 Jazzy/ARM64。仍未完成项目 adapter、构建、bag A/B、Orin soak、Lite3 执行反馈与实机验证；当前证据为 E1/E2 上游资料/源码，不是项目运行证据。 本轮新增 `doc/Navigation/09_mid360_timestamp_and_point_lio_integration_audit.md`：固定 Livox Driver 2 commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf`，确认 ROS2 Driver 生成 CustomMsg 时 `header.stamp` 与 `timebase` 均来自 `pkg.base_time`，每点 `offset_time` 是相对首点的纳秒偏移，因此 `header.stamp + offset_time` 可重建点时间；PointXYZRTLT PointCloud2 的 timestamp 则是每点绝对时间，格式间不可混用。进一步定位 Point-LIO `time_lag_imu_to_lidar`：修正时间用于 last_timestamp_imu gate，但队列保存原始 IMU 消息，sync/integration 仍消费原始 header stamp，形成 gate 与积分时间轴不一致。MRS Point-LIO Core `ef9de2a55b43e492aec6e20bcab113973b9390a2` 是 ament metapackage，但 gitman 对 Point-LIO、Estimator Plugin、Livox Driver 使用浮动 ros2 branch；workflow 委托外部 reusable workflow；已追踪到 `ctumrs/ros_jazzy:latest` 容器中的 AMD64/ARM64 jobs，Point-LIO 固定 commit `e7ff034...` 与 Estimator Plugin `b43af573...` 的两架构 Actions build 均成功，MRS core 较早 commit `0f3e329...` 的两架构 build 也成功；当前 core HEAD `ef9de2a...` 尚无同 SHA CI 证据，ARM64 CI 不等于 Jetson Orin 硬件验证。明确 Driver `xfer_format=1` 才对应 Point-LIO CustomMsg 输入。仍未取得实际 MID-360/IMU bag，未运行时间同步单测、Jazzy/ARM64 构建、Orin 测试或实机验证；当前为 E1/E2 上游证据。 本轮追加 CI 核验：Point-LIO run `24843451862`、Estimator Plugin run `21216131865` 均在 AMD64/ARM64 jobs 成功；MRS core run `33400579110` 的 AMD64/ARM64 成功对应较早 SHA `0f3e329...`，不是当前 core HEAD。已将“Jazzy/ARM64 matrix 未证实”修正为“上游有明确 Jazzy AMD64/ARM64 成功证据，但当前 core HEAD 和 Orin 实机仍待验证”。详见 09 §6.1。
- [~] N1 本轮追加 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md`：固定审计 Point-LIO `e7ff034...`、MRS Estimator Plugin `b43af573...`、MRS UAV State Estimators `1ccd728...`、MRS UAV Managers `75d897...` 与 robot_localization Jazzy `fea7fc3...`。源码显示 Point-LIO 算法核心只通过 `mrs_lib` 使用 Node/ParamLoader/pub-sub/ThreadTimer/TF wrappers，原则上可用原生 rclcpp/tf2_ros 去 MRS 化；MRS estimator plugin 是 UAV StateGeneric plugin，订阅 MRS Hardware API 姿态/角速度并加载 lateral/altitude/heading 子估计器，未见其把 Point-LIO Odometry 接入状态输出，因此不是四足项目必需依赖。Point-LIO `publish_odometry()` 未写 pose/twist covariance；进一步确认默认 `use_imu_as_input=true` 时内部使用 24 维 `kf_input`，IKFoM 提供 `get_P()` 但 publisher 未导出，不能误判为算法没有 covariance；状态字段顺序显示位置/姿态在前 6 个误差维度、速度候选索引为 12–14，精确 SO(3) tangent/误差 reset 映射待单测。默认 IMU-input 分支 `set_odomtwist()` 不赋值 angular twist；输出 frame 为 `uav_name/point_lio_world` 与 `uav_name/point_lio_body`，TF 默认关闭，child frame 不能直接视为 Lite3 `base_link`。robot_localization Jazzy EKF 对小于 `1e-9` 的 measurement covariance 对角元素作下限处理，因此全零 covariance 可能造成过度信任；`sensor_timeout` 不是传感器健康/RTK质量门控，lagged data 可通过 `smooth_lagged_data/history_length` 回滚重放。navsat_transform 仅排除 `STATUS_NO_FIX` 与 NaN，直接复制 NavSatFix covariance，不能区分接收机 RTK FIX/FLOAT 或 covariance_type unknown；须由现有 `robodog_gnss_quality` 核心与后续 ROS adapter 在 navsat_transform 前执行质量/协方差 Gate。双 EKF `odom`/`map` 分工保留为候选，必须避免同一 MID-360 IMU 被 LIO 与 EKF 当作独立信息重复融合，并确保 TF 唯一权威。以上仅 E1/E2 上游源码证据，未在本项目构建、bag 回放或硬件运行。
- [x] N1 本轮继续补齐定位健康与时间异常接口审计（追加至 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §12–15）：固定 CTU Point-LIO `e7ff034...`，确认 `is_initialized_` 只是一次性初始化标志，没有 tracking health/validity 状态机、持续 freshness/退化诊断或失效协方差门控；LiDAR/IMU 时间回退回调只记录并 return，未实际清空队列；`flg_reset` 在固定源码中仅初始化/读取、未发现置位点，IMU reset 仅重置 IMU 初始化统计，不重置 ESEKF/map/TF/时间 epoch。固定 robot_localization Jazzy `fea7fc3...`，确认每 topic 旧时间戳被拒绝、重复 stamp 可进入队列，跨 topic lag 才走 history revert/replay；history 不足时 `revertTo()` 返回 false 后处理循环仍继续，`sensor_timeout` 只触发预测而不使输出失效；`reset_on_time_jump` 仅声明且 callback 分支被注释，不能依赖其自动处理时钟回退。核对现有 `robodog_gnss_quality`，确认已有 fail-closed gate 与四路 UBX 精确 iTOW bounded joiner，但仍无 ROS adapter/time mapper/diagnostics/NavSatFix publisher；后续在现有 core 上补 adapter，不重复造核心。仅 E1/E2 固定上游源码与本仓库代码静态证据，未做本项目新增构建、bag 或硬件运行。
- [~] N1 本轮新增定位有效性到 Nav2 消费端故障传播审计（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §19）：固定 Navigation2 Jazzy `c704655...`，确认 `Costmap2DROS::updateMap()` 在 `getRobotPose()` 失败时仅跳过本周期地图更新，并不显式将 `LayeredCostmap::isCurrent()` 置 false；因此 Costmap plugin current 与定位 TF validity 是两个独立 Gate。Planner 在默认 TF 起点获取失败时以 TF_ERROR 终止规划；Controller 获取 pose 失败时以 TF_ERROR 发布零速度并终止 FollowPath，但零速度不等于 Lite3 已停车。Nav2 原生接口不消费 Point-LIO health、EKF measurement age/covariance、GNSS generation 或 estimator epoch，需项目级 navigation health supervisor/reset coordinator 显式管理。新增故障传播矩阵及 INITIALIZING/RESETTING、NOMINAL、DEGRADED、POSE_INVALID/MAP_INVALID、STOP_REQUESTED、RECOVERY 状态合同；不预设时间阈值。`robodog_gnss_quality` 的 `UNSPECIFIED` license 与示例 maintainer 邮箱已通过 `main`/`nav`/共同基点文件 Blob 对比确认为 main 基线遗留（非 nav 分支引入）；仍须用户/项目治理确认后才可 ROS 化发布，本专项不擅自修改。仅固定上游源码 E2 与本项目静态核验，无新增构建、bag、仿真、HIL 或实机验证。\n- [~] N1 本轮继续审计现有 `robodog_gnss_quality` 核心及测试（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §20）：确认 `RtkQualityGate` 已实现 fail-closed RTK Fixed、host monotonic freshness、source epoch 单调性、坐标/covariance/水平垂直不确定度/3D jump gate 和恢复滞回；`UbxFourMessageEpochJoiner` 已实现四路 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS 精确 iTOW 配对、有界缓存、receive-skew/stale/late/conflict/duplicate/显式 generation reset，且 NED covariance→ENU 的 Down cross-term 变号已实现。静态枚举已有 30 个 quality gate 测试与 17 个 joiner 测试；本轮未重新运行。仍缺 GPS-week/receiver-time mapper、joiner+gate+global EKF 的原子 reset coordinator、ROS diagnostics/quality status、NavSatFix 与 ACCEPTED epoch 原子关联、组合级 property/fuzz 与真实接收机时钟测试。未改包 metadata；`UNSPECIFIED` license 和占位 maintainer 仍需确认。仅本项目源码/测试静态证据，无新增测试运行或设备验证。\n- [~] N1 新增跨组件 Epoch/Reset Coordinator 设计合同（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §21）：明确区分 `estimator_epoch`、`local_odom_epoch`、`gnss_receiver_generation`、`map_epoch` 和 `reset_transaction_id`，定义各组件唯一 reset owner、GNSS-only/LIO/local EKF/global datum/ROS clock rewind 等触发事件的最小影响范围，以及 DETECTED→QUIESCING→INVALIDATING→DRAINING→RESETTING_COMPONENTS→REBASING→WARMING_UP→COMMITTING→COMMITTED/ABORTED_FAIL_CLOSED 事务流程。定义跨节点 generation fencing、旧数据拒绝、逻辑可见性原子提交、独立 local/global validity 与纯算法测试矩阵。明确当前为 E3 项目设计合同，非实现；未增加 ROS 依赖、未修改算法核心或 metadata，未进行 build/bag/HIL/实机验证。\n- [~] N1 新增逐事件 Epoch/Reset Transition Table 与 GNSS reset API 对照（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §22）：源码确认 `RtkQualityGate.reset()` 清除 recovery counter 与 jump reference；`UbxFourMessageEpochJoiner.reset()` 清除 pending/retired/epoch ordering 并要求显式 `begin_generation()`，但保留 lifetime eviction/rejection counters；`begin_generation()` 不验证 GPS week/reboot 证据。发现 Gate 可在 source_clock_id 改变时自行 reset，而 Joiner 对 clock ID 改变会拒绝并要求显式 generation，因此 coordinator/adapter 必须以 Joiner generation fence 为唯一入口，避免两组件 generation 分歧。新增 FIX→FLOAT、receiver reboot、week rollover、clock ambiguous、LIO lost/reset、local EKF reset、global datum change、ROS clock rewind、Costmap stale 的 precondition/epoch/reset order/ACK/failure 表；定义 GNSS 子事务 barrier→停 callback→joiner.reset→gate.reset→time mapper 重建→显式 begin_generation→exactly-once gate→NavSatFix/quality status 同 epoch 发布。仅静态源码核验和 E3 设计，无测试重跑/ROS 实现/硬件验证。\n- [~] N1 新增 GNSS core 工程化前置审计（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §23）：确认现有包为 ament_python、默认仅 setuptools runtime、测试使用 unittest.TestCase 并由 setup.cfg 配置 pytest 收集；未发现 pyproject.toml/requirements.txt，Python 最低版本矩阵未声明。package.xml/setup.py 均为 `UNSPECIFIED` license，maintainer email 为 `maintainers@example.invalid`。现有结构可容纳 transport-independent coordinator，但正式实现/发布前需确认 SPDX license 与维护者元数据；本轮不擅自更改，不引入 ROS runtime dependencies，不创建代码。仅静态文件审计，无 colcon/pytest/unittest 运行。\n- [~] N1 为现有 GNSS core 补充 reset 语义回归测试（`test/test_quality_gate.py`、`test/test_ubx_epoch_joiner.py`）：新增 Gate 显式 reset 后恢复计数归零、旧 source timestamp/远距离位置按新 epoch 首样本处理；新增 Joiner reset 清空 pending/retired 但保留 lifetime eviction counter、显式 begin 新 generation 后拒绝旧 generation callback 且不污染新缓存。现有 Joiner reset 强制 begin_generation 的测试继续保留。本轮仅提交测试代码，尚未运行 pytest/colcon；需由 GNSS quality CI 的 Humble/Jazzy jobs 验证。\n- [~] N1 时间同步器件级 ADR 候选：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，形成方案 A/B/C 的误差链、接口、失锁/保持、冗余与采购门禁；已核对 TP4100 平台级接口、SecureSync 两套 PTP 实现、F9P TIM-TP next-pulse/失锁脉冲，以及 Cisco IE3x00 与 LAN9668 的 PTP switch 限制；新增 TIME-022..040。当前仅完成上游规格研究与 E3 设计，ADR 未批准、未形成采购 BOM；下一步获取 MID-360 实际 PTP 报文合同、Orin NIC PHC 与交换机 SKU/固件，再进行端到端台架误差/故障测试。
- [ ] N2 传感器驱动、时钟同步与标定：MID-360、双目、IMU、ZED-F9P、Lite3 遥测；驱动源码/协议、PTP/PPS/硬件触发、时钟域转换、外参/内参、数据记录与健康监测。
- [ ] N3 定位、状态估计、SLAM 与地图：腿式 odom、Point-LIO/FAST-LIO2、VIO、GNSS quality gate、robot_localization、SLAM、重定位、地图坐标注册和不确定度管理。
- [ ] N4 环境感知、地形表达与可通行性：点云/深度预处理、地面/障碍/动态目标/负障碍、elevation/grid_map、坡度/粗糙度/台阶/沟坎/落足风险。
- [ ] N5 任务管理、规划与动态避障：任务状态机/BT、拓扑路线、全局规划、局部轨迹优化、动态目标预测、恢复行为、四足运动学/步态约束。
- [ ] N6 Nav2 子系统源码级深研：固定 Jazzy tag/commit；追踪 NavigateToPose Action→BT Navigator→Blackboard/BT tick→Planner Server→Controller Server→速度输出→反馈/结果；研究 Costmap、Lifecycle、插件、Behavior、Smoother、Collision Monitor 和 Nav2 外围接口。
- [ ] N7 四足运动执行、安全和 ROS 2 运行时：Lite3 命令语义/能力边界、adapter、SDK 控制权、反馈、命令仲裁、watchdog、物理急停、DDS/QoS/Executor/Lifecycle、Jetson 资源和部署。
- [ ] N8 系统验证与架构收敛：单元/集成/仿真/真实 bag 回放/硬件只读台架/HIL/封闭场地分层；算法对照、量化指标、故障注入、ADR、部署拓扑与完整集成方案。
- [ ] N9 专项验收与回归：文档覆盖完整、源码/接口证据可追溯、风险和未决项闭环或显式保留、CI/测试可复现；输出 nav→main 差异审查和合并建议。N9 完成前不得将本专项合并回 main。

**N0 首轮已完成的文件基线：**
- [总体导航模块目录](doc/Navigation/README.md)
- [完整导航模块架构与边界](doc/Navigation/00_system_architecture_and_scope.md)
- [端到端数据流与接口审计框架](doc/Navigation/01_end_to_end_dataflow_and_interfaces.md)
- [Nav2 子系统目录](doc/Nav2/README.md)（原有 8 篇 Nav2 文档继续保留）

**N0 尚未完成：** 上游仓库/tag/commit 固定、术语表、组件/接口证据矩阵、源码级调用链、ROS 集成和运行验证。当前文档是研究框架，不得标记为系统深研完成。

### 阶段 A — 硬件基线与接口冻结（既有硬件 Gate；当前导航专项阶段见 N1）

- [x] A1. 完成本体和外置导航传感器技术预选：Lite3 Venture、MID-360、双 See3CAM_50CUG_CXXCC_BX_H01R1、simpleRTK2B/ZED-F9P、AGX Orin。
- [x] A2. 核对云深处 Lite3 Venture + AGX Orin + MID-360 官方扩展示例与初始软件版本。
- [ ] A3. 向云深处确认 Venture 当前 SKU、交付件、固件/SDK、安装 CAD、外设接口持续/峰值电流、载荷与重心限制。
- [~] A4. 已建立初步供电/质量预算：已核实器件 1.330 kg；若采用 CIL530 双镜头，候选小计约 1.664 kg，余 1.936 kg 供相机本体和附件。两台相机本体、交换机、触发板、支架/线束、DC/DC 尚未称重/测功；Lite3 各路电源额定仍待书面确认。
- [~] A5. 已核对 MID-360 公开规格，并锁定驱动候选 livox_ros_driver2 v1.2.6 commit 13eb05e4e6dd7a765b934d0c5fd6236676a57b49、Livox-SDK2 release v1.3.1 commit f5d9375f84efe2b15bc0a052d3e18482ed13adf4（GCC 13 使用 -include cstdint）；实际设备 revision、SDK/driver ARM64 构建、线束与网络参数仍待确认。
- [~] A6. 已锁定 See3CAM 彩色无镜头 SKU；新增 6mm C-Mount 镜头候选 CIL530、120mm 双目基线和 5MP@20fps 初始测试配置。镜头暗角/MTF、GPIO 电气时序、双机曝光同步与 Jetson USB 带宽待样品验证。
- [~] A7. 已核对 simpleRTK2B Budget / ZED-F9P 当前 SKU 与最高 10Hz RTK 输出；板卡不含天线，目标场地及 NTRIP/自建基站尚未确定。
- [~] A8. 已审计 current sdk_deploy 公共 RobotStatus：包含 base_rpy/base_angular_velocity、joint/status/timeout/freshness，但不含 base xyz/linear velocity/covariance；不能据此发布 Odometry。Motion SDK 可读 IMU/12 joints/contact force；lite3_transfer 启动可能获取 SDK 控制权，实机 bring-up 前必须有厂商 SOP。见 [公开 SDK 字段与安全审计](docs/implementation/lite3_public_sdk_field_audit.md)。
- [~] A9. 已形成候选 Topic/TF 与命令安全链设计；真实 frame_id、时间同步误差、运动学和 USB/Ethernet/电源布局待硬件资料确认后冻结。
- [~] A10. 已建立定位、感知、端到端时延、停车距离、Nav2 路径跟踪、RTK 降级、地形和长时运行的指标定义与测量方法；最终数值阈值待 Lite3 实际速度/制动能力、部署场地和风险等级确定。见 [验收指标框架](docs/testing/acceptance_metrics_and_scenarios.md)。
- [~] A11. 已核实 ROS 发行版与 Jetson 组合：首轮复现厂商 Humble 栈，同时评估 AGX Orin DevKit JetPack 7.2.1 ISO base → 7.2.2 apt upgrade / Ubuntu 24.04 / Jazzy；ROS Lyrical（Ubuntu 26.04）暂不纳入当前 Orin 正式基线。完成实际兼容性矩阵后冻结版本；采购前风险评审作为后续 A12。
- [ ] A12. 完成采购前风险评审；无供电/载荷/接口重大风险后批准采购与进入阶段 B。
- [ ] A13. 向云深处确认当前 Venture 固件/SDK 的推荐 ROS 路径、motion host / AGX Orin host 分工、正式 legged odometry/body velocity（含时间戳/frame/covariance）、contact force 语义、SDK_MODE 是否获取控制权及物理急停/驱动禁能方案；问题扩展至供应商矩阵 V-32。

**阶段 A 准入：** 厂商接口、电源、质量、安装和软件兼容均有资料或测量支持；形成 BOM、CAD、网络/电源拓扑和验收阈值。

### 阶段 B — 驱动、时间同步和标定

- [x] B0. 已建立 robodog_lite3_bridge ROS 2 Python 包骨架，包含隔离在 /mock/lite3 namespace 和 mock_* frames 的合成状态发布、只读 topic 新鲜度诊断和 pytest 单元测试；GitHub Actions 在 Humble/Jammy 与 Jazzy/Noble 均成功构建，每个发行版 6/6 测试通过。未接入真实 Lite3 SDK，不发布运动命令。
- [ ] B1. 建立厂商兼容性矩阵：Legacy Lite3_ROS Foxy、Current sdk_deploy/Foxy motion-host、AGX Orin JetPack 6.1/Humble 参考环境，以及 JetPack 7.2.2/Ubuntu 24.04/Jazzy 项目环境；禁止默认使用跨发行版 DDS。
- [ ] B2. 依据 A13 厂商答复选择 SDK 路线；先只读读取厂商 IMU/joint/status 和所有可用 odometry；禁止启动运动状态或发布关节命令。
- [~] B3. 已实现 transport-agnostic envelope/sequence 基础校验，并新增只读 contact_state 消息类型；IMU/contact_state/base_odometry 等空间消息必须带 frame_id；ROS 3x3/6x6 covariance 已增加矩阵对称性与 PSD 结构校验，新增 5 项边界测试，Humble/Jammy 与 Jazzy/Noble CI run 45377526595 均通过。仍未实现编码器、UDP/TCP socket、vendor mapping 或 real gateway。
- [x] B4. 已在 Ubuntu 24.04 + ROS 2 Jazzy x86_64 完成 Livox SDK2 v1.3.1 与 livox_ros_driver2 v1.2.6 的构建/安装；CI run 45337301420 成功。仅为 x86_64 编译证据，Orin aarch64、真实 MID-360 设备发现/数据采集、PTP 和 60 分钟稳定性仍未验收。CustomMsg/timebase/offset_time ns 语义已源码核验。
- [ ] B5. 接入左右 UVC 相机和 GPIO 硬件触发，验证双路 USB3 带宽。
- [~] B6. 已完成 ZED-F9P ROS 2 驱动候选审查并固定 `aussierobots/ublox_dgnss` 0.7.6 commit `9d4f5addbc72d092c57dde99b20712258e96e81e`（Apache-2.0）；`rtcm_msgs` 1.1.6 源码依赖固定 commit `8d27ab5f4d4a581e1bb9c87d572994c25197f6d4`（BSD-3-Clause）。Humble/Jammy 和 Jazzy/Noble 两套 CI [run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856) 均完整 success：7 个包 colcon build/install 完成，UBXNavPVT/HPPosLLH/COV 所需 iTOW 和质量字段检查通过。评估文档记录 header stamp=主机 USB 收包时间、不可直接信任上游 NavSatFix converter 的跨 topic 状态/协方差匹配。**真实 ZED-F9P USB/固件/UBX输出、NTRIP/RTK Fixed/PPS 和 qualified NavSatFix ROS adapter 尚未接入，B6 仍为部分完成。**
- [ ] B7. 建立 URDF/TF，完成相机内外参、双目基线、LiDAR/GNSS 外参。
- [ ] B8. 测量 PTP/GPS/相机触发/UDP 的同步误差、时延和抖动。
- [ ] B9. 录制完整 rosbag2，建立回放和 diagnostics。
- [ ] B10. 所有 topic、frame_id、QoS、频率、数据年龄和 TF 检查通过。
- [~] B11. Point-LIO P0/P1 与 P3a ARM64 build 已通过；UrbanLoco `HK-Data20190117_0.db3` 仅完成 rosbag2/topic/318 条 INSPVAX CDR 诊断，来源不明，不能代替指定 ROS1 原始 bag。UrbanLoco P2 replay/evo 仍被 provenance gate 阻塞（CI [45394849538](https://github.com/rexyll/robdog_nav2/actions/runs/45394849538) success），但不再作为整个项目唯一数据入口；并行替代基准转入 B13。
- [~] B12. MID-360 rosbag 时间审计 CLI 已完成：读取 CustomMsg.timebase/header.stamp/逐点 offset_time 与 IMU header.stamp，统计频率、非单调时间、offset 分布和 LiDAR-IMU 最近样本差；CLI 阈值现在拒绝负数、NaN 与 ±Inf，并在打开 rosbag 前失败退出，0 与未指定阈值保持合法；新增 8 项参数/helper 和 CLI 前置校验测试，Python compile、CLI --help、21/21 项测试 CI [run 45384314282](https://github.com/rexyll/robdog_nav2/actions/runs/45384314282) success。代码提交：b2e44f7d5eb23f886f569e49a506fee22f742522、e3403fd8746c808e4b956f8da0b64256b242af62、afe8207d3f0310326e0736d1cec17e9e46b0072f、4b2e089f7206a639b8dadf7f150200d58bff1a6c。真实 MID-360 rosbag 尚未采集/审计，最近邻消息差不是 PTP 同步精度证明。
- [~] B13. Dynamic03 原始 bag 官方 SHA256、结构 audit、真实 ROS1→ROS2 转换和 ros2 bag info 均通过；输出 59,749 条 CDR 消息，LiDAR 2,846、IMU 56,903，类型/计数正确。原始 GT 4,269 行有 1,675 duplicate + 728 backwards timestamp；pose-run candidate 2,594 行虽通过 TUM parser，但非权威。新线索：原始 GT 行数恰与 /mavros/global_position/raw/fix 4,269 条消息相同；M3DGR Dynamic 场景 GT 类型为 RTK/Mocap、平台 RTK 标称 15Hz，但逐行对应和 RTK/Mocap 类型未证实。来源关联审计待本地执行，evo 阻塞。详情见 [替代数据集策略 §6](docs/datasets/alternative_dataset_strategy.md)。
- [~] B14. Dynamic03 真实 bag 已完成只读审计、ROS1→ROS2 Livox 转换和 ros2 bag info；未执行 Point-LIO replay。GT/raw-fix 4,269 条逐行时间差全部 <1ms，诊断 SE(3) RMSE 0.044mm，强烈支持同源但非独立精度验证。raw-fix status=0 仅普通 STATUS_FIX，covariance_type=1 approximate；receiver_lla 无有效 covariance 元数据。receiver_pvt 全量 2,845 条：valid_fix 仅865（30.4%），diff_soln=false 及 carr_soln=0 均为 100%；h_acc 中位31.381m/P95 224.992m，v_acc 中位32.408m/P95 327.376m，排除其作为 RTK Fixed 真值。新增 raw GNSS topic/观测审计（commit 08051e3），文档记录质量结论（commit 1d1ae96）；CI 尚待验证。下一步审查 range_meas 载波相位/LLI/CN0、ephemeris/PPS/RTCM 及 raw-fix MAVLink 物理来源。GT Gate 仍阻塞，不运行/宣称 APE/RPE 精度验收通过。

### 阶段 C — 状态估计与 RTK 全局定位

- [ ] C1. 核实当前 sdk_deploy 是否提供可信 legged odometry/body velocity；若只提供 IMU/joint/status，启动 Point-LIO + MID-360 内置 IMU 备用 POC；不得用 IMU-only 积分冒充可信位置。
- [ ] C2. 标定 MID-360 LiDAR/内置 IMU 外参、设备时间戳/PTP 和每点 offset_time；验证 Point-LIO 所需点云与 IMU 同步。
- [ ] C3. 比较 vendor legged odom（若有）与 Point-LIO 的位置/航向误差、漂移、更新频率、延迟和资源开销；选定唯一主要 local odom 来源。
- [ ] C4. 将通过验收的 local odom 表达为 `odom→base_link`；仅在有额外独立观测且 covariance 合理时再配置 local EKF，避免重复融合同一 IMU/LIO 信息。
- [ ] C5. 配置 navsat_transform（ENU/UTM、datum、yaw offset、磁偏角、GNSS 天线杆臂）。
- [~] C6. 已实现 `robodog_gnss_quality` RTK Fixed 质量门控、NAV-PVT flags 解码、四路原始 UBX 精确历元组装函数 `build_observation_from_ubx_epochs()` 和 `UbxFourMessageEpochJoiner` 有界缓存器。严格要求 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS 的 iTOW 完全相等、四路 host monotonic receive skew 在配置范围、PVT/STATUS 质量字段一致、HPPOSLLH 无 invalid flags、NAV-COV `pos_cor_valid=true`；完整 NED covariance 转 ENU（包括 Down 轴相关交叉项符号）。缓存器按 iTOW + 单一 source_clock_id 汇合，提供 LRU 容量、pending-age 淘汰、receive-watermark/最大乱序窗口、重复冲突检测和 bounded retired tombstone，禁止被淘汰/过期/迟到历元重新拼接；receiver generation 变化需显式 begin_generation，reset 后不自动接受新时钟域。最新 GNSS CI [run 45389178931](https://github.com/rexyll/robdog_nav2/actions/runs/45389178931) 在 Humble/Jammy、Jazzy/Noble 各 73/73 passed。u-blox 驱动跨发行版 7 包 build/install/接口验证 [run 45388253243](https://github.com/rexyll/robdog_nav2/actions/runs/45388253243) success。**仍缺 ROS subscription adapter 将实际 ROS 消息映射进四类 record、receiver GPS week/boot-generation 检测与 source-time mapper、实际接收机数据、qualified NavSatFix 发布、navsat_transform/global EKF 接线；C6 保持部分完成。**
- [ ] C7. 测试 Fixed/Float/Single、遮挡、多路径、断改正和恢复。
- [ ] C8. 测试静止、直行、转弯、横移（若支持）、步态切换和机身振动。
- [ ] C9. 完成 GNSS 降级、超时、跳变剔除和恢复策略。

### 阶段 D — LiDAR/双目障碍物感知

- [ ] D1. 完成 MID-360 点云 deskew、自体过滤、地面分割和障碍物提取。
- [ ] D2. 完成双目硬同步、rectification、disparity、depth 和 PointCloud2。
- [ ] D3. 完成深度置信度/无效视差/范围/高度过滤。
- [ ] D4. 关联 RGB 语义检测与三维几何，形成动态目标跟踪。
- [ ] D5. 绘制 LiDAR 与相机盲区覆盖图，确定互补范围。
- [ ] D6. 测试墙/箱/人/细杆/玻璃/反光/无纹理/弱光/逆光/运动模糊。
- [ ] D7. 输出深度误差、检测召回率、首次发现距离和端到端延迟报告。

### 阶段 E — Nav2 导航框架、平地导航和实时避障（完整导航模块中的一个子系统）

- [ ] E1. 明确室内 SLAM 地图与室外 RTK 地图/航点模式。
- [ ] E2. 建立 global costmap 与 local rolling costmap。
- [ ] E3. 将 MID-360 与 stereo cloud 作为独立 observation source。
- [ ] E4. 配置 obstacle/voxel、footprint、inflation、clearing、range 和 timeout。
- [ ] E5. 实测选择 Planner/Controller/BT，匹配 Lite3 实际步态与运动能力。
- [ ] E6. 串接 velocity smoother、Collision Monitor、Lite3 adapter 和 watchdog。
- [ ] E7. 台架/静止验证命令链后，在封闭区域进行受控低速测试。
- [ ] E8. 完成突然出现障碍、动态行人、窄通道、转弯、倒退（若支持）和传感器断流测试。
- [ ] E9. 完成停车距离、响应时延、误停/漏停和异常停止回归。

### 阶段 F — 四足地形感知和鲁棒性

- [ ] F1. 建立 3D 地面高程/坡度/粗糙度表示。
- [ ] F2. 检测台阶、路沿、沟槽、负障碍和悬空障碍。
- [ ] F3. 实现 traversability layer 并与 Nav2/底层落足规划协作。
- [ ] F4. 加入动态行人预测和速度约束。
- [ ] F5. 故障注入：RTK 丢失、LiDAR 停止、双目退化、TF 断链、计算机重启、控制器断线。
- [ ] F6. 测试振动、热、续航、线缆和长时间稳定性。

### 阶段 G — Jazzy 迁移、端到端验收与部署

- [ ] G1. 自研包在 Ubuntu 24.04 + JetPack 7.x + ROS 2 Jazzy 构建，并保留厂商 Humble bridge 的兼容性验证。
- [ ] G2. 分别验证 Lite3 bridge、Livox、camera、robot_localization、Nav2 Jazzy 兼容性。
- [ ] G3. 不兼容厂商组件以 UDP/标准消息 bridge 隔离，不默认混用不同 distro DDS。
- [ ] G4. 在 Humble 2027-05 EOL 前退出长期运行基线；持续评估 ROS 2 Lyrical（Ubuntu 26.04 / May 2031 LTS），待 Jetson Orin 官方 BSP 和整套驱动可用时再启动迁移。
- [ ] G5. 完成仿真、rosbag、HIL、封闭场地和受控户外验收。
- [ ] G6. 输出安装、标定、启动、监控、故障恢复和维护手册。
- [ ] G7. 冻结软件/固件/驱动/地图/模型/标定版本并发布可复现版本。

---

## 3. 当前进度（由每轮执行持续更新）

### 已完成
- [x] 新增 u-blox 四路原始消息有界历元缓存 `UbxFourMessageEpochJoiner`：按 iTOW 聚合 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS；加入 host monotonic receive watermark、显式 expire-stale、容量/时效淘汰和 bounded retired tombstone，防止 incomplete/late/conflicting epochs 复活；receiver generation 变化需显式 begin_generation。Humble/Jammy、Jazzy/Noble 各 73/73 passed（run 45389178931）。模块：`src/robodog_gnss_quality/robodog_gnss_quality/ubx_epoch_joiner.py`；测试：`src/robodog_gnss_quality/test/test_ubx_epoch_joiner.py`。此为纯算法缓存核心，不含 ROS subscriptions、GPS week mapper 或实际设备接入。
- [x] 完成 ZED-F9P ROS 2 驱动候选评估与来源固定：`aussierobots/ublox_dgnss` 0.7.6 (`9d4f5add...`, Apache-2.0)；`rtcm_msgs` 1.1.6 (`8d27ab5f...`, BSD-3-Clause)。静态审查记录 header stamp=主机 USB 收包时间、上游 NavSatFix converter 未按 iTOW 配对、NAV-COV 为 NED covariance；严格 join/时钟 epoch/NED→ENU 适配边界见 `docs/implementation/zed_f9p_driver_evaluation.md`。跨 Humble/Jazzy 的 7 个包 build/install 均已成功（run 45386892781），但 CLI message-field check 因 BrokenPipeError 失败；修复后 [run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856) 仍在执行，暂不记录为完整 CI pass。
- [x] 仓库初始化，默认分支 main。
- [x] 补充多传感器时间同步方案：区分双目共触发、LiDAR PTP/GPS、Lite3 SDK 时钟、GNSS PPS 和 host monotonic freshness。
- [x] 建立 robodog_lite3_bridge 只读软件骨架：隔离 mock odom/IMU/joint topics、DiagnosticArray topic freshness monitor、单元测试和双发行版 CI workflow 文件；Humble 与 Jazzy 构建和各 6 项测试均通过。
- [x] 完成系统架构、数据流、RTK/双 EKF、双目、Nav2、Collision Monitor 和四足地形设计。
- [x] 完成 Point-LIO 去 MRS 化可行性与 Odometry/TF 输出源码审计；已识别 covariance 缺失、默认 IMU-input 分支 angular twist 未赋值、非 base_link frame 和 TF 默认关闭等接口 Gate。详见 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md`。
- [x] 完成 Point-LIO ESEKF covariance 与 robot_localization Jazzy / navsat_transform 源码行为审计：确认默认 `use_imu_as_input=true` 时 Point-LIO 使用 24 维 `kf_input`，内部 covariance 可由 IKFoM `get_P()` 读取，但 publisher 未导出；位置/姿态误差在前 6 维、速度位于 12–14；MTK SO(3) 使用右乘局部误差，S2 gravity 为 DOF2/DIM3 且 P 使用 24 维 ambient 表达，需将 gravity covariance 投影到当前切平面；全部索引与线程安全仍需项目单测锁定。确认 robot_localization EKF 将小于 `1e-9` 的测量 covariance 对角元素提升到 `1e-9`，全零 covariance 会导致过度信任风险；navsat_transform 只拒绝 `STATUS_NO_FIX`/NaN，并直接使用 NavSatFix covariance，需在其前置 RTK quality adapter 检查解状态、龄期和 covariance type。详见 10 §8–11；仅 E1/E2 源码证据。
- [x] 完成 A–G 阶段拆分和测试/风险基线。
- [x] 完成 Lite3 厂商 ROS 2 路线源码评估与 ADR-0003，明确 Foxy/Jazzy 不共享默认 DDS，且 new sdk_deploy 的 DRDDS status 不等于完整 Odometry。
- [x] 建立 odometry fallback strategy 和 ADR-0004，将 Point-LIO 作为缺失厂商 odometry 时的首选备用 POC，并记录 FAST-LIO2/FAST-LIVO2 许可、per-point time 和 Orin 实机验证边界。
- [x] 设计本体 odometry 缺失时的备用路线：Point-LIO + MID-360 内置 IMU 首选 POC，FAST-LIO2 对照，Stereo VIO/FAST-LIVO2 暂缓；尚未在 Orin/MID-360 上实测。
- [x] 建立 Lite3 SDK/UDP bridge 与 Nav2 速度命令安全适配器接口契约。
- [x] 完成 Lite3 Legacy Lite3_ROS Foxy 与 current sdk_deploy 路线源码核验，发现两者消息/状态接口不同，并明确不能假设跨 Foxy/Jazzy DDS 互通。
- [x] 建立多传感器时间同步和标定方案，区分双目曝光同步、设备时钟对齐、运动补偿和 ROS 时间戳。
- [x] 建立机载供电与载荷预算：已知设备质量小计约 1.330 kg，已知负载约 22.8–69.4 W；所有未知项保留待称重/待测。
- [x] 将 mock 数据限定在 /mock/lite3 topic 与 mock_* TF frame，避免污染真实机器人数据流。
- [x] 完成网关协议 v0.1 语义草案及 envelope/sequence/消息类型/frame/数值/covariance 检查；新增 contact_state 必须携带 frame_id 的验证和 2 个单元测试，Humble/Jazzy 双发行版 37 项测试均通过（run 45332714322、45332706824、45332702335）。
- [x] 完成 Lite3 遥测协方差矩阵结构校验：在原长度/有限值/非负对角检查上增加对称性与 3x3/6x6 正半定（PSD）检查，使用无 NumPy 依赖的 Jacobi 特征值算法；保留 sensor_msgs/Imu covariance[0] == -1 未知估计标记的 allow_unknown 语义。新增 5 项边界测试；ROS 2 package CI run 45377526595 的 Humble/Jammy、Jazzy/Noble 两个 job 均 success。代码提交 df302eb6b767bc8dd521ac7fd121b6cf38fef645。
- [x] Point-LIO P0 来源准备 CI 通过：checkout 上游 gitlink SHA 97b0042...，按顺序应用 Intel 3 份固定补丁，校验 patch commit subjects、lock marker 和 clean worktree（run 45334159646）。只证明源码准备可复现，不代表 build/replay 或硬件验收。
- [x] 建立供电/载荷初步预算，依据厂商公开功率/质量列出已知小计和未确认项目。
- [x] 完成本体和传感器技术预选。
- [x] 核对云深处 Lite3 Venture + AGX Orin + MID-360 的官方参考配置。
- [x] 核对 e-con Systems See3CAM 彩色无镜头 SKU 与官方 Trigger / Global Shutter / USB3 规格。
- [x] 核对 JetPack 7.2.2 对 Jetson Orin 的 Ubuntu 24.04 基线，并据此将 Jazzy 设为 Orin 当前长期目标；记录 Lyrical 的 Ubuntu 26.04 前置条件。
- [x] 创建 ADR-0002 硬件选型记录和更新硬件接口清单。
- [x] TaskPlan 拆分为根目录进度台账 + 两份设计分册。
- [x] 更新 Lite3 bridge 接口契约，区分 Legacy standard ROS topics 与 current DRDDS / rl_deploy interfaces；记录 vendor odometry availability 为待确认。
- [x] 新增 `robodog_gnss_quality` 独立 ament_python 包与 Humble/Jazzy CI：显式 FIXED carrier-solution gate、receiver GNSS-fix flag、NavSatStatus 合法值、源时钟 epoch reset、host freshness、位置范围、NavSatFix covariance 类型/PSD/不确定度、haversine 3D jump gate 与连续 Fixed 恢复滞回；最终 30/30 tests 在 Humble/Jammy 和 Jazzy/Noble 均通过（GNSS CI run 45378893084）。仅完成纯算法核心，不含 ROS driver adapter、epoch pairing、NavSatFix 发布或 EKF 集成。
- [x] 扩展 `robodog_gnss_quality`：新增 UBX-NAV-PVT flags 解码，按 GNSSFixOK 与 carrSoln 0/1/2/3 映射 NO_SOLUTION/FLOAT/FIXED/UNKNOWN；新增 NavSatFix 位置记录与 NAV-PVT 的 iTOW 严格配对和接收时间偏差 Gate，拒绝历元不匹配而不做 nearest-time 猜配；补充 receiver clock epoch/周内 iTOW 边界说明。最终 CI run 45379297789：Humble/Jammy 与 Jazzy/Noble 各 42/42 passed。仍未实现具体 ROS driver adapter 或真实串口/接收机运行。
- [x] 将此前生成的 R3–R5 通用算法原型作为实验参考归档保存至 docs/experimental/assistant_r5_reference/；仅保存选定纯 Python 核心/测试/报告，不并入正式 src/。原型报告的 102/102 是离线单测/配置/源码契约检查，不是 ROS 构建、pluginlib、Nav2 运行或实机验证；集成边界见归档 README。归档提交 73c7996ac8d06e3a71a2288a0e6be50504018303。

- [x] Livox SDK2 v1.3.1 + livox_ros_driver2 v1.2.6 在 Jazzy/Noble x86_64 编译与安装通过：[run 45337301420](https://github.com/rexyll/robdog_nav2/actions/runs/45337301420)。
- [x] 固定 Point-LIO Intel Jazzy port 在 Jazzy/Noble x86_64 编译与安装通过：[run 45337200320](https://github.com/rexyll/robdog_nav2/actions/runs/45337200320)；colcon 2 packages finished，`pointlio_mapping` executable 被找到。
- [x] MID-360 rosbag 时间审计工具已增加 CLI 质量阈值参数防护（负数、NaN、±Inf 拒绝；0/未设置接受），并加入“校验先于 rosbag 打开”的端到端测试；最终 CI [run 45384314282](https://github.com/rexyll/robdog_nav2/actions/runs/45384314282) 的 Python 3.12 编译、CLI help 与 21/21 项测试通过。真实 MID-360 bag/时钟同步仍未验证。
- [x] 完成 ZED-F9P ROS 2 驱动候选评估与固定：`aussierobots/ublox_dgnss` 0.7.6 (`9d4f5add...`, Apache-2.0) 和源码依赖 `rtcm_msgs` 1.1.6 (`8d27ab5f...`, BSD-3-Clause)。Humble/Jammy 与 Jazzy/Noble 两 CI job 均通过：7 packages finished、安装完成并通过 UBXNavPVT/HPPosLLH/COV iTOW/quality field 验证：[run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856)。仅为跨发行版软件构建/接口证据，不代表实机 USB、NTRIP、RTK Fixed 或 PPS 验收。
- [x] 扩展 GNSS 纯算法 core 以适配固定 u-blox 原始 UBX topic：新增 PVT/HPPOSLLH/NAV-COV/NAV-STATUS 四路精确 iTOW join、接收单调时差 gate、质量字段一致性、位置有效标志检查和完整 NED→ENU covariance 矩阵转换；新增 14 项测试，最终 GNSS CI [run 45388146723](https://github.com/rexyll/robdog_nav2/actions/runs/45388146723) 在 Humble/Jammy 与 Jazzy/Noble 各 56/56 passed。该函数仍是纯算法，不含实际 ROS topic subscriber、bounded cache、receiver time mapper 或 NavSatFix publisher。
### 未完成 / 阻塞
- [x] ROS 2 package CI 最新复跑：[run 45328982630](https://github.com/rexyll/robdog_nav2/actions/runs/45328982630)，Humble/Jammy 与 Jazzy/Noble 均 build 成功、35 passed，0 errors/failures/skipped；仅覆盖 mock/契约逻辑，不覆盖真实 SDK/传感器。
- [x] 已在本地 Python 环境对纯 freshness helper 的 6 个单元用例运行 unittest，6/6 通过；这不替代 ROS 2 package CI 或真实硬件验证。
- [ ] 未采购设备，未接收实物。
- [!] UrbanLoco 专项 P2 仍被原始 ROS1 bag/可验证转换来源缺失阻塞；现有 standalone DB3 仅为诊断样本，来源不能推定。该阻塞不再暂停整体 LIO/四足验证：按 B13 使用替代数据集分别建立证据，UrbanLoco 保留为可选复现任务。
- [ ] 质量预算中仍有相机/镜头、网络交换机、触发板、DC/DC、支架和线束未称重；3.6 kg 内部载荷目标尚未验证。
- [ ] 尚未获得 Lite3 Venture 电源额定、载荷/重心和安装 CAD 的书面确认；因此不能批准从机器人 24V 辅助口直接给 AGX Orin 供电。
- [!] 当前公开 RobotStatus 不含 base xyz/linear velocity/covariance；尚不能排除厂商存在未公开 estimator channel，需书面确认正式腿式 odometry/body velocity。Foxy/Jazzy 仍须隔离。
- [ ] 双目精确 SKU 已明确，但 GPIO 触发电压/极性/时序、镜头、双机硬件同步和 Jetson 双路 USB3 带宽尚待供应商确认。
- [ ] RTK NTRIP 改正服务或基站尚未确定；ZED-F9P ROS 驱动候选及跨 Humble/Jazzy 软件构建已通过，但真实板卡 USB/固件配置、UBX topic/频率/丢包/iTOW 匹配、ROS subscription adapter、PPS/timebase 和 Fixed/Float 现场状态仍待实测。
- [ ] 载荷、供电、热设计、质心和续航未实测；质量预算还缺相机本体、交换机、触发板、DC/DC、支架和线束，功率预算还缺转换损耗与峰值测量。
- [ ] 厂商 Lite3 SDK、MID-360 驱动、双目相机驱动和 RTK 驱动尚未在 Jetson 真实硬件上编译；尚无传感器 rosbag 和 Nav2 实机结果。
- [ ] Lite3 mock topic 骨架不是实际 SDK bridge，不可接入 robot_localization 或运动控制；真实 SDK/UDP 数据适配仍待目标固件验证。
- [ ] gateway wire codec、UDP/TCP、vendor source mapping 均未实现；42 项纯逻辑测试通过及双发行版 CI 成功仍不代表实际网络链路/厂商 SDK 验证。Covariance validator 已增加矩阵对称性和 PSD 结构检查，但不证明来源协方差经过统计标定或真实可信；全零矩阵虽为数学 PSD，仍须由来源质量策略决定是否可接受。
- [x] 新增消息类型/frame/covariance 检查后的最终 CI 已通过；失败 run 45328900700 根因为 `status` 未加入 message_type 白名单，修复后 45328937159 与 45328982630 双发行版均通过。
- [ ] 未确认的 legged odometry 是定位架构的实质性阻塞项：如果 vendor SDK 不提供可信本体 odom，需转向经验证的 LiDAR odometry/SLAM 或 stereo VIO。
- [ ] Dynamic03 GNSS Gate：range_meas 1054信号载波相位有效0、PVT全量diff_soln=false/carr_soln=0，当前bag不足以重建RTK Fixed。M3DGR SPP源码默认订阅raw/fix；MAVROS源码确认其来自MAVLink GPS_RAW_INT，covariance_type=1为eph/epv近似协方差分支，但物理接收机映射/RTK改正状态仍未闭环。需作者提供飞控参数/接线/RTCM证据；GT禁用于APE/RPE。详见策略§6.15–6.16。
- [!] lite3_transfer 启动/SDK_MODE 可能获取 SDK 控制权；未获得厂商只读 bring-up SOP、物理急停及遥控接管说明前，不在实机启动 SDK mode、不发送关节/速度命令。
- [ ] 时间同步方案已文档化；双目硬件触发、MID-360 PTP/内置 IMU 时钟、Lite3 UDP 时间戳、ZED-F9P PPS 均未测量。
- [~] N1 时间同步接口继续细化（doc/Navigation/16 §13–15）：Livox 官方资料已明确 MID-360 PTP v2.0 为 UDP/IP、two-step Sync/Follow_Up、E2E Delay_Req/Delay_Resp，设备为 slave；PTP/gPTP 不应混用，且多 GM 环境不支持。补充 time_sync_type、last_sync_time、time_offset=t0−t1、powerup_cnt、HMS 0x0402/0403/0405/0406/040A 健康诊断合同。LinuxPTP UDPv4/E2E/two-step/hardware timestamp 作为 Orin 实验起始配置；NVIDIA 载板约束及 32GB/64GB DevKit 社区案例表明必须区分 PHC 声明能力与 ptp4l 实际工作。PTP multicast/unicast、端口/domain/profile/VLAN/interval、目标 NIC PHC、phc2sys、故障切换仍待抓包与实物验证；新增 TIME-041..046，新增 §16 LinuxPTP/Orin 可执行 runbook：Orin 固定 clientOnly=1，PTP4L 用 UDPv4/E2E/hardware timestamp；禁止 Auto P2P、serverOnly 和 phc2sys -rr；phc2sys -a -r 负责 PHC→CLOCK_REALTIME 并由 ptp4l 自动提供 time properties，明示 PTP timescale 与 UTC 的偏移关系及 chrony/systemd-timesyncd 唯一时钟纪律；增加启动 step/re-lock generation、pmc 查询和 udp/Layer2 抓包步骤。Livox Wiki 已 pin 到 2026-09-21 commit 6b030b73a7fa1e035e44bf1b262d7a9cbebe0728，并回读三份源文件 blob SHA。新增 TIME-047..052；未采购/未接线/新增 §17 只读主机/NIC 基线采集工具 `tools/collect_ptp_host_inventory.sh`：收集 JetPack/L4T/kernel/device-tree、NIC driver/firmware、ethtool -T、PHC/sysfs、linuxptp 版本、时钟服务/进程、内核日志和 offload/IRQ；输出目录 0700、SHA256SUMS，不修改网络或系统时钟。增加平台身份、硬件 timestamp、driver/runtime、唯一时钟纪律和数据完整性 Gate。脚本已提交，未在真实 Orin、CI 或容器执行，等待目标板首次运行。

- 2026-11-25 / v0.3.117：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.19，审计 GPS L1 C/A LNAV（IS-GPS-200N）、GPS L1C CNAV-2（IS-GPS-800J）与 GLONASS legacy/CDMA 时间接口。GPS LNAV UTC 参数为 A0/A1、8-bit WN_t/WN_LSF，控制段可上传时至少六日更新；L1C 为 A0-n/A1-n/A2-n、13-bit week，UTC(USNO) 参数至少三日更新，并独立广播 GGTO/EOP。核对 GPS.gov 2026-06 IRN-IS-200N-004 为 ISM 变更，未发现 UTC 字段修改。GLONASS 初审识别 τC/τGPS/N4/NA/B1/B2/KP 与 UTC(SU)/UT1/TAI/GPS 转换关系，但 ICD 5.1 PDF 附件读取失败、CDMA 2016 资料未从官方渠道取得，故明确标注为初审线索而非完整官方审计。新增 GNSS-UTC-IF-009..016，尤其要求 continuous UTC 后 GLONASS UTC(SU)/KP 缺乏权威迁移证据时返回 POLICY_UNVERIFIED。未实现代码、未采集实时电文、未运行测试。
- 2026-11-25 / v0.3.116 补充校正：复核 §4.18 的 UTC realization 表述，GPS L5 Type 33 明确指向 UTC(USNO)，但本轮所审 Galileo OS SIS 与 BDS B3I ICD 未在已核验字段中充分确认其 UTC(k) 具体名称/溯源；已删除未经该两份 ICD 支持的 UTC(NTSC) 断言，并将 Galileo/BeiDou realization 标识列为待权威时间服务文件确认。避免把常见外部知识误写成当前规范证据。
- 2026-11-25 / v0.3.116：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.18，基于 USCG NAVCEN IS-GPS-705J（2022-08）、Galileo OS SIS ICD Issue 2.2（2025-11）、CSNO BDS-SIS-ICD-B3I-1.0（2018-02）建立 GPS L5 CNAV / Galileo GST / BeiDou BDT 的 UTC 广播接口首轮对照。审计各自 A0/A1/A2 多项式、ΔtLS/ΔtLSF、WNLSF/DN、截断周数、闰秒窗口算法、GST-GPS GGTO、BDS BDT-GPS 参数状态及 GPS Type 32 EOP。新增按星座/信号/消息类型隔离 parser、UTC reference realization 隔离、UT1/EOP 独立数据面、接收机 raw-message 映射 Gate 和 GNSS-UTC-IF-001..008 验证合同。明确所审 ICD 均早于 CGPM Resolution 5，不能证明 2027-05-20 后的广播语义；GPS L1/L1C、BDS-3 CNAV、GLONASS 和 ZED-F9P 实际原始导航输出仍待审计。仅静态规范审计与设计更新，未实现代码、未抓取实时导航电文、未运行测试。
- 2026-11-25 / v0.3.115 补充校正：复核 Resolution 5 原文仅规定生效日期 2027-05-20，未在当前审计文本中给出该日内精确 UTC 时刻；因此 §4.17 将制度边界字段修正为先记录 `regime_effective_date`，只有后续权威实施文件明确时刻后才设置 `regime_effective_instant_utc`，并修正 UTC-REGIME-001 禁止未经来源确认就假定 00:00:00Z。避免将日期级决议过度解释为精确时刻。
- 2026-11-25 / v0.3.115：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.17，审计 2026-10-15 第 28 届 CGPM Resolution 5 (2026)。确认 continuous UTC 自 2027-05-20 生效、长期允许 |UT1−UTC| 最大 3600 s；将 mapper 时间政策分为历史/过渡 `LEAP_STEP_REGIME` 与新 `CONTINUOUS_UTC_REGIME`，明确制度生效日不是 GPS−UTC ±1 s 闰秒事件，保留历史 leap-second 支持；要求 UT1/EOP 另设数据链，禁止把 UTC 继续视为长期紧贴 UT1 的代理。将 Bulletin C 72 的 2026-12-31 no-leap 结论限制在其公告窗口，增加 policy artifact/regime/capability matrix 与 6 个验证合同。明确 Resolution 5 不等于目标 ZED-F9P 固件已兼容；post-transition GNSS/NAV-TIMELS 接口、具体 offset 策略与设备证据仍待官方实施说明和实机验证。未改生产代码、未实现 parser/artifact、未运行测试。
- 2026-11-25 / v0.3.114：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.16，审计 NIST 官方机器可读 `leap-seconds.list`。核对其 NTP epoch seconds→TAI−UTC offset 生效区间语义、1972-01-01/1980-01-01/2015-07-01/2017-01-01 关键值，与 USNO `tai-utc.dat` 的对应分段交叉一致；明确 NIST 文件的 SHA-1 是按其专用规范忽略注释/空白并纳入更新/过期元数据计算，不是原始字节 SHA-256/SHA-512。记录 NIST 数据表 last-value-update=2016-07-08 与 Bulletin C72 expiry=2027-06-28 的区别，并确认 USNO 公告 2026 年 12 月底不引入闰秒。固化 IERS Bulletin C/USNO/NIST/NAV-TIMELS 四层来源职责、冲突 fail-closed 和 supported_until 不得由 NIST expiry 自动延长的规则。仅新增来源交叉审计与设计合同；USNO 原始字节快照/hash 仍 pending，未生成 VERIFIED artifact，未实现 parser/generator，未运行测试或硬件验证。
- 2026-11-25 / v0.3.104：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.9–4.10 补齐 NAV-PVT 与 NAV-TIMEUTC byte-level parser fixtures。按 ZED-F9P R07 固定 NAV-PVT 92-byte 布局（UTC civil fields、valid byte offset 11、signed nano offset 16、flags2 offset 22）及 NAV-TIMEUTC 20-byte 布局（signed nano offset 8、UTC civil offsets 12–18、valid byte offset 19）；分别定义 PVT validDate/validTime/fullyResolved 与 confirmedAvail/confirmedDate/confirmedTime 的独立组合、TIMEUTC validTOW/validWKN/validUTC/utcStandard mask、负 nano、sec=60、reserved bits、payload 长度和日历边界测试。补充说明 parser 结构解码与 mapper policy 必须分层，确认元数据缺失只能进入 UNCONFIRMED。静态核对现有包仍为 `UNSPECIFIED` license 与 `maintainers@example.invalid` 占位 maintainer；不擅自修改 metadata、不创建生产代码、不运行测试/CI、不宣称接收机兼容。证据为官方 R07 协议 E1/E2 + 本项目静态结构与 E3 合成测试规格；目标 F9P MON-VER 和真实输出仍待用户提供/设备采集。

- 2026-11-25 / v0.3.111：在 §4.14.3 补充 BIPM 对 TAI−GPS 的关系为 19s + C₀（C₀ 为随时间变化、量级数十纳秒），明确 USNO 整秒 TAI−UTC 历史表减 19s 仅能得到整秒 GPS−UTC leap offset，不能证明纳秒级 GPS/TAI realization。将 §4.13 输出定位为 nominal integer timeline，要求另行保留 receiver tAcc/时间实现不确定度；纳秒级溯源若成为需求，需另引入 BIPM/UTC(k)−GPS C₀ 数据及独立精度合同。仅修订设计边界，无代码、artifact、测试或硬件验证。
- 2026-11-25 / v0.3.110：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.14 定义 leap-transition evidence 数据模型与来源策略。区分 IERS Bulletin C 事件公告、USNO tai-utc.dat 历史 TAI−UTC 表、接收机 NAV-TIMELS 事件字段与项目冻结离线 transition artifact；记录 F9 HPG 1.30/R01 的 24-byte NAV-TIMELS 字段、validCurrLs/validTimeToLsEvent 独立性、timeToLsEvent 正负语义及 GPS week/day 锚点，并明确 lsChange=0 不等于无历史事件。定义 canonical transition record（前后 GPS−UTC offset、delta、GPS effective week/TOW、来源版本/URL/hash、发布时间/获取时间、parser version、review status、coverage），规定 TAI−UTC 不能直接当 GPS−UTC、TAI−GPS=19s 关系需单独来源核验；新增 receiver current-offset/event-evidence 双路径、冲突 fail-closed、离线 artifact 更新治理及 14 项测试合同。未生成生产 artifact、未写代码/依赖、未运行测试/硬件验证；目标 F9P MON-VER 与 raw TIMELS 帧仍待采集。
- 2026-11-25 / v0.3.109：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.13 固化 UTC civil label→GPS integer timeline 数学合同。定义 Gregorian 名义 UTC 纳秒坐标 + 同历元可信 NAV-TIMELS.currLs 得到 GPS absolute ns，再以整数 divmod 计算 week/TOW；明确 GPS epoch、604800s week、整数/溢出/负周边界。用 2016 正闰秒 23:59:59 / 23:59:60 / 次日 00:00:00 分别使用 L=17/17/18，证明 GPS 时间线连续且不得折叠 sec=60；signed nano 需 leap-aware 借位/进位。补充 iTOW 毫秒与 TOW 纳秒 sub-ms 精度合同和 12 项数学测试向量。审查发现 sec=60 的合法日期/事件边界无法仅由当前 currLs 证明，P1 前需设计 transition evidence API；相关来源/精度阈值保持未冻结。仅更新设计文档，无代码/依赖/测试运行/硬件验证。
- 2026-11-25 / v0.3.108：对 §4.12 source policy/status contract 与文档前文进行交叉一致性审查，修正 §2.1 输出状态枚举与 §4.12.4 不一致的问题；将旧草案 VALID_CONFIRMED/VALID_UNCONFIRMED 统一映射为 VALID/UNCONFIRMED。同步修正 §4.6 VALID-009/010：NAV-TIMEUTC validWKN 或 NAV-STATUS towSet/wknSet 不满足时，不得把仅由 UTC+leap offset 算出的时间当作导航消费的 VALID；缺失/false 归 AMBIGUOUS_INVALID，gpsFixOK=false/no-fix 才归 NO_FIX。进一步限定 DEGRADED 仅用于四类必需输入均完整有效、可选附加核验（如 NAV-TIMEGPS）缺失的诊断状态，不能绕过必需源。仅文档合同修订，无代码/测试运行。
- 2026-11-25 / v0.3.107：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.12 完成 UTC→GPS mapper source-policy table 与纯算法 property-style test contract。明确 PVT 主候选、TIMEUTC 同历元核验、TIMELS current offset/source allowlist、STATUS fix/time validity 的职责边界；规定四消息按 exact iTOW 且同 process session/connection generation 配对，禁止 nearest-neighbor/interpolation，并以 monotonic receive time、sequence fence 和 bounded cache 隔离周回绕与旧 generation。补充 signed nano、sec=60、PVT/TIMEUTC 冲突、TIMELS stale/unknown source、STATUS validity 与 fail-closed 状态机（NO_FIX/UNCONFIRMED/VALID/DEGRADED/AMBIGUOUS_INVALID/STALE/RESETTING）；仅 VALID 默认允许进入导航消费通道。定义 12 组属性测试不变量，覆盖 Gregorian/nano、2016 闰秒连续性、GPS week 边界 ±1ns、乱序/重复/错配、source/validity 枚举、generation flush、bounded cache 与状态输出。静态检查现有包仅声明 pytest，测试使用 unittest；未发现 Hypothesis 声明，因此不擅自增加依赖。所有 age/skew/tAcc/tolerance/cache/allowlist/hysteresis 数值保持 unset，未运行测试/CI，未新增生产代码；目标设备 MON-VER/原始帧仍待采集。
- 2026-11-25 / v0.3.106：完成 `robodog_gnss_quality` 包元数据问题的分支来源核验。GitHub compare 显示 `nav` 相对 `main` ahead 93 / behind 0，merge-base 为 `07a740711783c219f3c091a5c8e9f2fecc71cbc3`；本轮核验起始 `main` HEAD 为该 SHA，`nav` HEAD 为 `81eafa858b18778d351c8db4d65378972c6d8340`。在 `main`、`nav` 和共同基点分别读取 `src/robodog_gnss_quality/package.xml` 与 `setup.py`，三处 Blob SHA 完全一致：package.xml `88917287fe25064b6b64b4dda2cc9a18edff87c4`，setup.py `1459b8f56f57b2dbb15ecfd6c43633d5083e87f9`；内容均含 `UNSPECIFIED` license 与 `maintainers@example.invalid`。因此可确认这是分支创建时已存在的 main 基线遗留项，不是 nav 专项引入或修改。未更改两个文件、未填写未经确认的 SPDX/maintainer，不影响其他 GNSS 算法研究；仅在进入正式实现/发布 Gate 时仍需治理确认。证据为 GitHub 分支/compare 元数据与三个 ref 的文件内容/Blob SHA 静态核验，无构建/运行/硬件测试。
- 2026-11-25 / v0.3.105：固定审计 aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e 的 NAV-PVT/TIMEUTC/STATUS payload、ROSIDL 与发布链，在 doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md §4.11 记录字段映射、原始 validity/reserved byte 丢失、STATUS 仅输出 wkn_set/tow_set 而无 week 数值，以及 NAV-TIMELS transport/message 缺失。发现固定 offset 的 payload constructor 与 buf_offset helper 未在已审计路径实施 exact-length guard；将 P0 设为字段读取前 class/id/exact length validation，并要求 malformed payload tests。现有 PVT/TIMEUTC/STATUS 可复用已有 UBX dispatch 与 ROS topics；NAV-TIMELS 仍需 ROSIDL、payload、dispatch、publisher。仅静态审计，无编译/畸形帧注入/实机测试；metadata license/maintainer Gate 未通过，不修改生产代码。

- 2026-11-25 / v0.3.112：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.15 固化 USNO TAI−UTC 历史分段解析与离线 artifact 生成规格：定义原始记录 grammar/字段保真、GPS epoch 1980-01-06 clipping（1980-01-01 TAI−UTC=19s，推得 GPS−UTC=0s）、整秒/零 drift 准入、JD 日期交叉校验、严格排序/连续性/±1s transition 约束，以及 2016-12-31 23:59:60 与 2017-01-01 effective midnight 的独立语义；新增 USNO-PARSE-001..008 与 USNO-GEN-009..016 测试合同。IERS 历史表/BIPM 表已交叉确认 2015-07-01 TAI−UTC=36s、2017-01-01=37s，减去 19s 后 GPS−UTC 为 17s/18s。当前未获取 USNO 原始文件字节/hash，未实现 parser/generator、未生成 VERIFIED artifact、未运行测试；来源快照 Gate 保持打开。

- 2026-11-25 / v0.3.113：直接检查 USNO 官方 ser7 目录与 tai-utc.dat 文本响应，发现并修正 §4.15.1 初稿 grammar 错误：真实记录无 record-number 前缀，空格宽度可变，需完整行锚定解析 date/JD/TAI−UTC/reference MJD/drift；确认 41 行数据覆盖 1961-01-01 至 2017-01-01，1972 年前含非零 drift，1972 起可见 drift 为 0.0。检查官方 checksums.sha512 未列出 tai-utc.dat；容器无法下载原始字节，因此未取得可独立复算的文件 hash，不生成 artifact。补充真实格式/空格变化/1972–1979 连续性测试要求。仅文档修订，未实现 parser 或运行测试。

### 下一步（按顺序执行）
1. 已核验 reset 测试提交 `33919e40cd2e586ec850379e767e835ad8ea8ff8`（GNSS run `45574153276`）与 `7a001103a8e368f6eed1e8dd225e174e71465277`（GNSS run `45574226464`）的 Humble/Jammy、Jazzy/Noble jobs 均成功；并已静态核对新增测试调用的 Gate/Joiner API 与实现一致。已新增 `doc/Navigation/11_gnss_generation_and_reset_coordinator_design.md`，定义 ReceiverClockEvidence/generation 判定、ResetCoordinator 事务、EpochFence 与测试矩阵。固定 ZED-F9P driver `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 已审计：当前接口没有 NAV-TIMEGPS week 数值、持久 receiver boot/session ID 或 ROS connection-generation event；NAV-STATUS `msss` 是 uint32 startup/reset 毫秒计数，不能单独区分自然回绕与 reboot。进一步协议审计已修正时间主链：以 NAV-PVT UTC validity/confirmation + NAV-TIMEUTC 同历元核验 + NAV-TIMELS 当前 leap-second offset + NAV-STATUS tow/week validity 构建 UTC→GPS mapper；NAV-TIMEGPS 仅作为可选交叉校验。固定驱动缺 NAV-TIMELS 与 connection-generation event，下一步评估这两项最小扩展并等待用户提供目标 F9P MON-VER/固件协议版本；已进一步固定 driver 代码插入点：NAV-TIMELS 需新增 ROSIDL msg、payload parser、ubx_nav dispatch 与 node publisher；USB generation 需与 libusb hotplug/UBX ingress queue 共用 sequence fence，并审查不同 callback groups 在 MultiThreadedExecutor 下的并发安全。UTC mapper source-policy table 与 12 组纯算法 property-style 测试合同已写入 doc/Navigation/14 §4.12；本轮一致性复核统一 §2.1 与 §4.12 的状态枚举，修正 VALID-009/010 的 STATUS validity 规则，并明确 NO_FIX 与 AMBIGUOUS_INVALID 的区别、DEGRADED 不得绕过四类必需输入；设计未实现，现有 package 只声明 pytest/unittest，未引入 Hypothesis。已完成 §4.13 UTC civil label→GPS integer timeline 数学定义：明确普通秒公式、GPS epoch/周长/divmod、不使用 POSIX timestamp、2016 闰秒前/中/后分别采用 L=17/17/18、signed nano 的 leap-aware 归一化、iTOW 毫秒与 TOW 纳秒精度边界及 12 项数学测试合同；同时识别出 sec=60 还需要 transition evidence API，§4.12 的 current-offset policy 单独不足。已完成 §4.14 leap-transition evidence 数据模型与来源策略：区分 IERS Bulletin C 公告、USNO TAI−UTC 历史表、接收机 NAV-TIMELS 事件字段和项目冻结离线 artifact；定义 canonical transition record/provenance/hash/review status/coverage、TAI−GPS=19s 转换审计边界、receiver current-offset 与 event-evidence 双路径、来源冲突 fail-closed、运行时无网络更新及 14 项测试合同。已用 BIPM 年报交叉核验 TAI−GPS 关系应写为 19s + C₀（C₀ 为随时间变化、量级数十纳秒），因此 USNO 整秒 TAI−UTC 表减 19s 只能生成整秒 GPS−UTC leap offset，不能声称纳秒级时间实现精度；§4.14.3 已增加 nominal integer timeline 与 receiver uncertainty 的边界。下一步获取并归档 USNO 原始 tai-utc.dat 字节快照与 SHA-256，逐行核验 §4.15 parser grammar/日期/JD/drift/offset；再生成仅 DRAFT 的离线 transition artifact，并用 IERS/BIPM 独立向量审核；driver P0 exact-length hardening、raw validity observability 和 NAV-TIMELS ROSIDL/dispatch/publisher 作为独立补丁 Gate，待 package license/maintainer 获确认后再实施；真实 mapper/硬件验证仍受目标 firmware 和设备日志 Gate 阻塞。transport-independent GNSS mapper、epoch fence 与 libusb ingress event API 已实现并有纯算法/合成 transport CI 证据；新增 ROS runtime package、rclcpp/rclpy node、ROSIDL 接口和正式发布仍等待用户/项目维护者确认 package SPDX license 与 maintainer，不擅自修改元数据。
2. 严格在 `nav` 分支执行 N0→N9：N0 范围/架构/术语/证据基线已冻结；N1 已完成 Nav2 主任务链首轮源码审计（NavigateToPose→BT→ComputePathToPose/Planner→FollowPath/Controller→Smoother→Collision Monitor），继续追踪 Costmap 观测源和非 Nav2 上下游接口；Nav2 的完整内部深研仍归 N6。
3. N1 将系统级 Producer/Consumer 清单细化为源码/消息定义可验证的接口矩阵，优先检查传感器→定位/感知→地图/Costmap→规划→命令仲裁→四足执行反馈，避免只研究孤立软件包。
4. 并行保留原硬件 Gate：推进 ZED-F9P ROS adapter/UBX 时钟与质量 gate、Lite3 正式 odometry/运动接口/急停/SDK 权限确认、双目同步/镜头/USB 带宽、载荷/供电/热设计。
5. 保持 Dynamic03 GT provenance gate：不排序/去重原始 GT，不将 2,594 行候选用于 APE/RPE；在 RTK/GT 来源、时钟、天线杆臂和 frame semantics 证据闭环前，不运行或宣称精度验收。
6. 保持 x86_64、通用 ARM64 build、Jetson Orin 实机 build、仿真、真实 bag 回放、HIL、真实机器狗验证分级；不得混称。
7. N9 专项验收前不回 main、不合并本专项成果；完成后先做差异/风险/CI/回归审查，再形成回 main 的提案。
8. GNSS raw-time ingress 下一切片：在 C++ `GnssIngressEvent` 上游建立严格 UBX frame envelope decoder，校验 protocol/class/id/declared length/checksum，并把 NAV-TIMEGPS/NAV-TIMELS frame payload 与 event 的 process_session_id、connection_generation、ingress_sequence、receive_monotonic_ns 一起转换为 typed time records；Python mapper 增加可选但在 raw ingress 路径必需的 ingress_sequence monotonic fence，测试乱序 callback、重复 sequence、跨 generation stale callback。此后才设计 ROSIDL/rclcpp component；package SPDX license/maintainer 未经治理确认前，不增加 ROS runtime package/dependencies。

---

## 4. 进度变更记录

- 2026-11-25 / v0.3.133：审查现有 MID-360 rosbag 审计工具，发现 `SequentialReader.read_next()` 返回的 bag receive timestamp 被丢弃；扩展 `audit_livox_rosbag_timing.py`，分别统计 LiDAR/IMU bag receive timestamp、单调性及 receive-minus-sensor 的描述性差值，明确其不等于网络延迟/时钟偏差，除非时钟域映射已证实。固定 Driver 2 CustomMsg/CustomPoint 消息定义审计确认 CustomMsg 不含原始 UDP 的 time_type/time_interval/udp_cnt/frame_cnt/CRC；新增 doc/Navigation/09 §10，规定原始 UDP pcap、ROS bag、PTP pcap、HMS 诊断双轨采集与证据边界。新增配对统计纯算法单测，并修正 P2 script workflow：允许 nav 分支触发，纳入本工具及测试文件的 py_compile/unittest。CI 尚未取得运行结果；未运行 ROS 2 Jazzy/rosbag2_py 真实 bag 测试，未取得设备 pcap；N1 继续。

- 2026-11-25 / v0.3.132：新增 doc/Navigation/16 §18，形成 GM/交换机/Orin/MID-360 三观察面 PTP 抓包矩阵、UDP 319/320 与 L2 0x88f7 宽过滤、TShark 本机字段枚举与逐包解码流程、sourcePortIdentity/domain/sequenceId 关联规则、Livox time_type/HMS 同 run_id 跨层核验，以及 pcap capture timestamp 与 NIC raw hardware timestamp 的证据隔离。新增 TIME-053..056。核对 Livox 官方 MID-360 two-step/E2E 机制、Wireshark PTP 当前字段表及 Linux kernel SO_TIMESTAMPING 文档。尚无项目设备 pcap；未在目标机运行 tshark，字段名需按目标版本枚举；未完成硬件验证，N1 继续。\n\n- 2026-11-25 / v0.3.131：新增 `tools/collect_ptp_host_inventory.sh`，作为 TIME-045/TIME-052 的只读目标机基线采集器；收集 JetPack/L4T、kernel、device-tree、NIC driver/firmware、ethtool timestamp capability、PHC/sysfs、linuxptp/ethtool 包版本、clock discipline services/processes、PTP 相关内核日志、IRQ/offload。脚本不改网卡、不操作 PTP daemon、不调系统时钟，输出目录 0700 并生成 SHA256SUMS；新增 `doc/Navigation/16` §17，定义执行方法、采集字段、平台/NIC/时钟纪律 Gate 和人工判读要求。已提交并回读；尚未在真实 Orin、CI 或容器执行 bash -n/shellcheck，故状态为待目标环境首次运行验证。N1 继续。


- 2026-11-25 / v0.3.130：继续深化 `doc/Navigation/16` §16，将 LinuxPTP 从原则性建议推进为 Jetson 可执行 PTP client runbook。核对 LinuxPTP `ptp4l(8)`：Orin 应显式 `clientOnly=1`；UDPv4/E2E/hardware timestamp 可与 MID-360 已知 PTP v2.0 合同一致；LinuxPTP 的 `twoStepFlag` 是本机作为 server/GM 时的输出设置，不能强制或证明远端 GM 发送 two-step；`delay_mechanism Auto` 可能因 Pdelay 切换到 P2P，不适合作为 MID-360 当前合同。核对 `phc2sys(8)`：`-a` 随 ptp4l port state 自动选择方向，单次 `-r` 将 CLOCK_REALTIME 作为 sink；双 `-rr` 会允许 system clock 成为 source，不符合 Orin client-only 角色。补充 PTP timescale/PHC 与 UTC/CLOCK_REALTIME 的 offset 处理，禁止硬编码 `-O 0/37`；审计 chrony/systemd-timesyncd 的竞争式 system clock discipline。提供 ethtool/ptp4l/pmc/phc2sys/tcpdump 命令模板、启动 step/re-lock 和 mapping_generation 验收、TIME-047..052。Livox-SDK Wiki 固定至 commit `6b030b73a7fa1e035e44bf1b262d7a9cbebe0728`（2026-09-21），并回读确认 time_sync.rst、MID-360 protocol v1.4.12、HMS 三文件 blob SHA 与当前 master 一致。LinuxPTP 手册仍为滚动文档，目标 JetPack 安装版本未采集，必须在目标板记录 `ptp4l -v`/`phc2sys -v`。本轮只新增设计/runbook；未在目标 Orin 执行命令、未抓包、未构建/测试/仿真/实机验证，N1 继续进行。


- 2026-11-25 / v0.3.129：深化 doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md §13–15。Livox 官方 MID-360 通信协议与 Time Synchronization 文件确认 PTP v2.0 UDP/IP 路径采用 two-step Sync/Follow_Up + E2E Delay_Req/Delay_Resp，MID-360 为 PTP Slave；PTP 优先于 GPS、多 master 不支持，gPTP 是独立 L2/802.1AS 模式且设备状态无法区分 PTP/gPTP，官方不建议两者同时存在。同步源状态字段包括 time_sync_type、last_sync_time、time_offset=t0−t1、local_time_now、powerup_cnt；HMS 0x0402/0403/0405/0406/040A 可用于识别 PTP 停止、版本错误、同步异常、精度低和 PTP+gPTP 并存。重要修正：点云/IMU UDP 数据流默认 Unicast 且可 Multicast，不代表 PTP 同步报文同样采用 Unicast/Multicast；PTP 寻址、UDP 端口、domain/profile、VLAN、TTL 和 interval 仍必须抓包确认。基于已知 E2E 合同，Cisco Default Profile 可作为条件性兼容候选，Power Profile peer_delay 不匹配当前 PTP 路径。补充 NVIDIA AGX Orin P3737/MGBE 载板边界、32GB DevKit PHC 可用案例与 64GB DevKit ptp4l TX timestamp timeout 单案例，明确 ethtool 能力声明不等于实际 ptp4l 运行成功；以 LinuxPTP UDPv4/E2E/two-step/hardware timestamp 建立实验起始配置，新增 TIME-041..046。仍未取得 PTP packet capture，未在本项目 64GB 目标板运行 ethtool/ptp4l/phc2sys，未做同步失锁/恢复或交换机实验；无代码、接线、构建、测试、仿真或实机验证，N1 继续进行。

- 2026-11-25 / v0.3.128：扩展 doc/Navigation/16 §13–14，完成 PTP 网络交换设备初审。Cisco 官方资料确认 IE3x00/IE3400/IE3500/IE9300 的 multicast-only、BC two-step、TC one-step→two-step 转换、Default Profile delay_request 与 Power Profile peer_delay/TLV 约束；Cisco 公布的 BC/TC per-hop 指标仅作为对应平台参考。Microchip LAN9668/EVB-LAN9668 可配置 BC/TC/Master/Slave，PHY 支持 PTP hardware timestamp，评估板提供 DPLL/1PPS 接口，但评估板不等于量产交换机。新增 TIME-037..040，要求先确认 MID-360 实际 multicast/unicast、delay mechanism、one/two-step、VLAN，再决定交换机兼容路线；不批准采购。实际 NIC PHC、MID-360 报文、交换机端到端误差和路径切换均未实测；无代码、接线、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.127：在 doc/Navigation/16 §11–12 完成器件级规格二次核验。将 SecureSync 2400 内置双端口 PTP（Master/Slave）与 1204-32 单端口 Master-only PTP 选件分开；30 ns（3σ）仅限 crossover cable 条件。补充 TimeProvider 4100 Release 2.2 系列级接口/振荡器摘要，明确不能据此假设某个 SKU 含全部选件。按 ZED-F9P Integration Manual R16 纠正 TIM-TP 是 next-pulse label 的时序：T1 后发出的 TIM-TP 指向 T2，NAV-PVT 可能对应 T1；1Hz TIMEPULSE 在失锁时仍可输出但 TOW alignment 不再保证。补充 epoch/pulse/validity/generation/calibration 关联键与 TIME-033..036。ADR 仍 PROPOSED / NOT DECIDED；无设备、接线、代码、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.126：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，比较 GNSS-disciplined PTP Grandmaster 与 PPS+epoch/time-label fanout 的器件级架构。核对 MID-360 PTP v2.0 UDP/IP、gPTP L2、PPS+GPRMC、PTP 优先级和 v2.1/混用限制；核对 ZED-F9P TIMEPULSE/UBX-TIM-TP 与完整系统校准建议；对照 Microchip TimeProvider 4100 和 Safran SecureSync 2400/1204-32 的 PTP profile、冗余与 oscillator-dependent holdover 条件，避免把单机/选件指标外推为端到端保证。候选建议 A 优先进入下一轮设计、B 保留独立备选/测量路径、C 仅降级；ADR 仍 PROPOSED / NOT DECIDED。新增 TIME-022..032。目标 GM 选型/报价、F9P 实际输出、Orin PHC/交换机、MID-360 失锁切换、Color H01R1 trigger/strobe、本体时钟与量化误差预算均待实物/授权；无代码、接线、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.98：在 `doc/Navigation/13_zed_f9p_utc_gps_time_mapping_audit.md` §10 进一步追踪固定 driver 的实际扩展路径：NAV-TIMEUTC 当前采用 header payload parser、ubx_nav.hpp FrameComms/dispatch、ublox_dgnss_node.cpp publisher 三层；新增 NAV-TIMELS 还必须登记显式 ROSIDL message list。确认 libusb hotplug callback 由 10ms handle_usb_events timer 的 event processing 路径调用，attach/detach 会同步调用 node callback；UBX ingress callback 记录 rclcpp::Clock().now() 并向 ubx_queue_ push，UBX consumer 属于另一 callback group，且当前 size/front 读取未持有 queue mutex。指出不同 MutuallyExclusive callback groups 在 MultiThreadedExecutor 下不自动互斥，裸共享状态和 queue 读取需线程安全 Gate；提出 process_session_id、connection_generation、每帧 generation/sequence、同序 lifecycle event queue、detach invalid barrier 和 snapshot+event stream 设计。未确认实际 deployment 使用多线程 executor，也未运行 TSAN/USB stress；风险仅静态条件性证据，不宣称复现 bug。更新 TaskPlan 下一步。
- 2026-11-25 / v0.3.97：进一步对照固定驱动消息定义与 u-blox ZED-F9P Interface Description UBX-18010854 R07 / Integration Manual UBX-18010802 R12，纠正 §12 原先将 NAV-TIMEGPS 作为优先时间映射方案的表述。确认 NAV-PVT 已提供 valid_date/valid_time/fully_resolved、confirmed_avail/date/time 和 nano；NAV-TIMEUTC 提供 valid_tow/valid_wkn/valid_utc/utc_std 但 valid_wkn 只是标志、没有 week 数值；NAV-TIMELS 提供 currLs/validCurrLs/srcOfCurrLs，可作为当前 GPS−UTC offset 候选，但默认来源可能过期且 unknown 不可信；NAV-TIMEGPS 在 u-blox 9 protocol 27.11 定义 week/fTOW/leapS，但 Integration Manual 推荐 UTC 时间作为可靠绝对时间来源。固定驱动已支持 PVT/TIMEUTC/STATUS，但缺 TIMELS 与 connection-generation event。新增 `doc/Navigation/13_zed_f9p_utc_gps_time_mapping_audit.md`，明确 UTC+leap-second→GPS week/TOW 算法边界、精确 iTOW join、负 nano/sec=60 处理、source validity、驱动最小扩展和测试矩阵；并在 §12 增加修正说明、更新 Navigation README 和 TaskPlan 下一步。证据为固定上游源码与公开协议/集成手册 E1/E2，设计为 E3；目标板卡 firmware/protocol、真实设备日志、mapper 实现与测试均未完成。
- 2026-11-25 / v0.3.96：固定审计 ZED-F9P 候选驱动 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的 NAV-STATUS/NAV-TIMEUTC/NAV-PVT 消息、NAV parser registrations、USB input callback 与 hotplug attach/detach。确认 NAV-STATUS 提供 uint32 `msss`（milliseconds since Startup/Reset）但没有持久 boot/session ID；NAV-TIMEUTC 有 `valid_wkn` 标志和 UTC calendar 字段但没有 GPS week 数值；固定驱动未发现 NAV-TIMEGPS message/parser/publisher；USB detach/attach 只更新内部 readiness/parameter state，没有向 ROS adapter 发布 connection generation event；UBX ROS header.stamp 来自 USB 输入回调的 `rclcpp::Clock().now()`，不是 receiver time 或 steady freshness。新增 `doc/Navigation/12_zed_f9p_receiver_generation_evidence_audit.md`，明确不能用 msss 下降单独判定 reboot，提出驱动扩展 NAV-TIMEGPS + connection lifecycle interface 或验证 UTC/leap-second-aware mapper 两条路线；在真实设备证据前 generation mapper 必须 fail-closed。更新 Navigation README 与 TaskPlan。固定源码 E1/E2、设计建议 E3；未连接真实接收机、未运行 bag/HIL/实机测试。
- 2026-11-25 / v0.3.95：新增 `doc/Navigation/11_gnss_generation_and_reset_coordinator_design.md`，把 GNSS generation 判定与跨组件 reset 设计细化为可实施合同：ReceiverClockEvidence 输入、CONTINUOUS/NEW_GENERATION/AMBIGUOUS 决策、week rollover 与 reboot 区分、generation controller 状态机、ResetCoordinator 串行事务/ACK/idempotency/fail-closed、EpochFence 消费规则及确定性测试矩阵。特别规定连续 GPS week rollover 不应无故重置 Joiner/Gate generation；iTOW 倒退单独不足以判定 reboot；平台物理停车 ACK 与 ROS reset ACK 分离。更新 Navigation README 索引与 TaskPlan 下一步。仅 E3 设计规格，未实现 coordinator/mapper/adapter，未修改 package metadata；真实 ZED-F9P 时间映射与 boot evidence 仍待驱动源码和设备日志验证。
- 2026-11-25 / v0.3.94：完成 v0.3.93 新增 Gate/Joiner reset 测试的源码 API 交叉核对；Gate 的 `reset()`、recovery counter、`RECOVERING` reason 与 observation 字段，Joiner 的 `reset()`、`begin_generation()`、generation fence、pending/retired/lifetime eviction counter 均与实际实现吻合。通过 GitHub Actions API 精确查询 push run，确认 GNSS quality gate CI：commit `33919e40cd2e586ec850379e767e835ad8ea8ff8` run `45574153276`、commit `7a001103a8e368f6eed1e8dd225e174e71465277` run `45574226464`，两次均由 Humble/Jammy 与 Jazzy/Noble 两个 job 成功完成（Build and test GNSS quality package step success）；相应 ROS 2 package CI 两次亦成功。此为 CI 证据，不等于 Jetson Orin、真实 ZED-F9P、bag/HIL 或实机验证。更新下一步为设计 generation controller / ResetCoordinator / EpochFence 的纯算法边界；正式代码仍受 SPDX license 与 maintainer metadata 确认 Gate 约束，未修改 package metadata、未增加 ROS 依赖。
- 2026-11-25 / v0.3.93：为 GNSS core 的 Gate/Joiner reset 行为补充两组 unittest 回归测试。Gate 测试覆盖显式 reset 清除 recovery counter 与 jump reference，并确认新 generation 的低 source timestamp/位置不会被旧 reference 错误拒绝；Joiner 测试覆盖 reset 清空 pending/retired、保留 lifetime eviction counter、显式 begin 新 generation 后拒绝旧 generation callback 且不污染新 cache。提交时测试尚未运行；其后 Humble/Jammy 与 Jazzy/Noble CI 结果见 v0.3.94 记录。未改 package metadata、未实现 coordinator、未增加 ROS dependencies。\n\n- 2026-11-25 / v0.3.92：追加 10 专题文档 §23，静态核对 GNSS core 的 ament_python packaging 与测试工程。确认默认 runtime 仅 setuptools、测试采用 unittest.TestCase 并由 setup.cfg 配置 pytest 收集；无 pyproject.toml/requirements.txt，Python 版本矩阵未声明；package.xml/setup.py license=UNSPECIFIED，maintainer email 为示例占位。确定现有 core 可容纳 transport-independent coordinator，但正式代码/发布前需治理确认；本轮不更改 metadata、不引入 ROS runtime dependencies、不创建代码。无 colcon/pytest/unittest 执行证据。\n\n- 2026-11-25 / v0.3.91：追加 10 专题文档 §22，完成 GNSS/LIO/EKF/Nav2 逐事件 reset transition table 与 GNSS core reset API 对照。源码确认 Gate.reset 清除恢复/跳变参考；Joiner.reset 清空 epoch cache/order 并要求显式 begin_generation，但累计 diagnostics counters 保留；begin_generation 不负责验证 GPS week/reboot。识别 Gate source_clock_id 自动 reset 与 Joiner 显式 generation fence 的行为差异，规定 coordinator 必须统一 generation 权威。定义 FIX→FLOAT、receiver reboot、week rollover、clock ambiguous、LIO/local EKF reset、global datum、ROS clock rewind、Costmap stale 的前置条件、epoch 变化、reset 顺序、ACK 与失败动作，并给出 GNSS 子事务的 exactly-once 发布合同。仅静态源码与 E3 设计证据，未重跑测试、未实现 ROS adapter/coordinator、无硬件验证。\n\n- 2026-11-25 / v0.3.90：新增 10 专题文档 §21，形成跨组件 Epoch/Reset Coordinator 设计合同。区分 estimator_epoch、local_odom_epoch、gnss_receiver_generation、map_epoch 与 reset_transaction_id；明确 UBX joiner/RTK gate/time mapper、Point-LIO、local/global EKF、地图层、Nav2 与平台安全层的 reset ownership；定义 GNSS quality downgrade、receiver reboot/week remap、LIO reset、local odom discontinuity、global datum change、ROS clock rewind 的最小影响范围；设计串行事务状态机、跨节点 generation fencing、logical atomic visibility、ack/drain/warm-up/commit 与 fail-closed abort；给出 transport-independent 数据契约和 10 类纯算法测试。仅 E3 项目设计合同，未实现 coordinator/ROS adapter，未新增构建、bag、HIL 或实机证据。\n\n- 2026-11-25 / v0.3.89：继续静态审计本项目 `robodog_gnss_quality` 的 `quality_gate.py`、`ubx_epoch_joiner.py`、`ubx_nav_pvt.py` 与测试。确认现有 core 已覆盖 RTK Fixed fail-closed、host freshness、source monotonicity、坐标/covariance/uncertainty/3D jump 与恢复滞回；四路 UBX exact-iTOW pairing、bounded cache、stale/late/conflict/duplicate 防复活、显式 receiver generation/reset 和 NED→ENU covariance cross-term 变换。枚举现有 30 个 Gate tests + 17 个 joiner tests（本轮未重新运行）。识别缺口：GPS-week/receiver time mapper、跨 joiner+gate+EKF 的原子 reset coordinator、ROS diagnostics/quality status、NavSatFix 与 ACCEPTED epoch 原子关联、组合级 property/fuzz/设备时钟测试。追加 10 专题文档 §20，未修改 package license/maintainer 占位信息。仅静态源码/测试证据，无新增 CI、设备或 bag 验证。\n\n
- 2026-11-25 / v0.3.88：固定 Navigation2 Jazzy `c704655...` 的 Costmap2DROS、PlannerServer、ControllerServer 与 robot_utils 源码，追踪 pose/TF lookup 失败传播。发现 Costmap `updateMap()` 获取 robot pose 失败时只跳过当前更新周期，不会显式把 LayeredCostmap current 置 false，因此 plugin current 不能代表定位有效；Planner TF 起点失败映射为 TF_ERROR 并终止规划，Controller pose 失败映射为 TF_ERROR、发布零速度并终止 FollowPath，但零速度不构成底层停车确认。Nav2 不原生消费 LIO health、EKF measurement age/covariance、GNSS receiver generation 或 estimator epoch。向 10 专题文档追加 §19，形成故障传播矩阵与项目级 validity/动作状态机；并确认 GNSS core 包 license/maintainer metadata 仍需项目治理确认。仅 E2 固定源码与本仓库静态证据，无新增构建、bag、仿真、HIL 或实机验证。\n\n2026-11-25 / v0.3.87：继续固定 robot_localization Jazzy `fea7fc3...` 源码，追踪双 EKF TF 生成与 reset 实现。确认 `world_frame=odom` 直接发布 `odom→base_link`；`world_frame=map` 需在同一时间查询 local `odom→base_link`，再计算 `map→odom`，global EKF 不应与 local EKF争抢同一 TF。显式 reset 清理本实例 measurement queue/history、TF buffer、per-topic timestamps 和 filter state，但不协调另一个 EKF、LIO/GNSS epoch 或 Nav2 状态。`reset_on_time_jump` 参数虽声明，回调 reset 分支仍注释；重复 stamp 可接受、旧 stamp 丢弃。发现 `validateFilterOutput()` 检出 NaN 后当前周期仍未通过该返回值阻止发布，且 sensor-timeout prediction 的输出 stamp 不能证明有新传感器观测。核对 `robodog_gnss_quality` package metadata：仍是纯 ament_python core，无 ROS dependencies/entry point，license=UNSPECIFIED、maintainer email 为示例占位值；ROS adapter 前必须补齐可核验许可/维护者信息与实际驱动消息契约。追加 10 专题文档 §16–18。仅 E1/E2 固定源码与本仓库静态证据，无新增构建、bag 或硬件验证。

- 2026-11-25 / v0.3.86：固定 Point-LIO 与 robot_localization Jazzy 源码继续审计 tracking health/reset/lagged data。Point-LIO `is_initialized_` 不代表 tracking valid；LiDAR/IMU 时间回退仅 log+return，队列未清理；`flg_reset` 在固定文件中未见置位，`ImuProcess::Reset()` 不重置 ESEKF/map/TF/时间 epoch。robot_localization 对每 topic 旧 stamp 丢弃、duplicate stamp 接受；跨 topic lag 可 history replay，但 history 不足时失败后仍继续处理；`sensor_timeout` 只预测不失效；`reset_on_time_jump` 当前仅声明且处理分支注释。确认项目已有 `robodog_gnss_quality` 纯算法 core 和 UBX 四路精确 iTOW joiner，缺 ROS adapter/time mapper/diagnostics/NavSatFix publisher。追加专题文档 §12–15，定义 health/reset contract 与新增验证 Gate。证据仅固定源码静态审计，未新增项目构建、bag 或硬件验证。
- 2026-11-25 / v0.3.85：继续深入固定 Point-LIO vendored IKFoM MTK manifold，确认 SO(3) `boxplus/oplus` 使用右乘 `R·Exp(δθ)`，`boxminus` 使用 `Log(R_otherᵀ·R)`，旋转 covariance 因而处于右侧局部切空间；gravity S2 为 DOF=2、DIM=3，而 ESEKF covariance 使用 24 维 ambient 表达。结合 state field 顺序与 `P_init` block offsets，进一步固定 `kf_input` 的候选索引：position 0–2、rotation 3–5、LiDAR-IMU extrinsic rotation 6–8、translation 9–11、velocity 12–14、gyro bias 15–17、accel bias 18–20、gravity ambient block 21–23。明确 gravity covariance 必须按 S2 约束投影到当前切平面，不能直接当作普通三维向量 covariance；所有索引仍须以项目 adapter 编译期/运行期断言和单测最终验收。更新 10 专题文档；仅固定上游源码证据，不代表项目已实现或验证。

- 2026-11-25 / v0.3.84：继续 N1/N3 状态估计接口审计，固定检查 Point-LIO `e7ff034...` 的 `estimator.h`、`laser_mapping.cpp`、默认 YAML 与 vendored IKFoM ESEKF，以及 `robot_localization jazzy-devel` SHA `fea7fc3...` 的 EKF/navsat_transform 实现。确认默认 `use_imu_as_input=true` 时 Point-LIO 使用 24 维 `kf_input`；IKFoM 有 `get_P()` covariance accessor，内部状态字段顺序为 pos/rot/extrinsic rot/extrinsic trans/vel/bg/ba/gravity，publisher 未导出 P；默认 IMU-input 分支 angular twist 保持消息默认值。确认 robot_localization EKF 对 measurement covariance 小于 `1e-9` 的对角元素设下限，故零 covariance 会带来过度信任风险；sensor_timeout 只预测、不提供传感器健康门控；smooth_lagged_data 可回滚重放延迟观测。navsat_transform `gpsFixCallback()` 只拒绝 STATUS_NO_FIX 和 NaN，直接复制 position covariance，未执行接收机 RTK FIX/FLOAT、差分龄期或 covariance_type 质量分级，必须由 GNSS adapter 前置门控。补充 covariance 的 SE(3)/SO(3) 映射、lever-arm、IMU 信息相关性、3D EKF 和双滤波 TF ownership Gate。更新 10 专题文档；仅 E1/E2 源码审计，无本项目构建、bag 或硬件验证。

- 2026-11-25 / v0.3.83：继续 N1，固定审计 CTU-MRS Point-LIO、MRS estimator plugin、MRS UAV StateGeneric/StateEstimator 与 robot_localization Jazzy。确认 Point-LIO 算法核心对 MRS 的依赖集中在节点/参数/pub-sub/timer/TF 等 middleware wrapper，原则上可用原生 rclcpp/tf2_ros 替换；MRS plugin 本身是 MRS UAV StateGeneric 插件，订阅硬件 API 姿态/角速度并组合 lateral/altitude/heading 子估计器，不是 Point-LIO Odometry adapter。源码审计发现 Point-LIO Odometry 未写 pose/twist covariance；默认 `use_imu_as_input=true` 时 angular twist 未由 `set_odomtwist()` 赋值；输出 child frame 为 `uav_name/point_lio_body`，不能未经外参验证等同 `base_link`，TF 默认关闭。确认 robot_localization Jazzy 是候选 EKF/UKF + navsat_transform 融合基线，但需处理 RTK quality/heading、协方差、IMU 相关性和 TF ownership。新增 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` 并更新导航索引。仅 E1/E2 上游证据；未运行项目构建、bag 回放、Orin 或实机测试。

- 2026-11-25 / v0.3.82：补充追踪 CTU MRS reusable CI，确认下游 workflow 使用 `ctumrs/ros_jazzy:latest`，分别运行 AMD64 与 ARM64 build。Point-LIO 固定 commit `e7ff034328b263ab92b06252d91acba1dd969b6d` 的 run `24843451862` 两架构均成功；Estimator Plugin `b43af57300b43a29ab6bfa1c68a9442fb869cea1` 的 run `21216131865` 两架构均成功；MRS core run `33400579110` 两架构均成功，但其测试 SHA `0f3e329...` 早于当前审计头 `ef9de2a...`。修正先前“Jazzy/ARM64 matrix 未证实”的表述：上游已有 Jazzy AMD64/ARM64 CI 成功证据，但不是 Orin 实机，也不能证明当前 MRS core HEAD 的全部依赖树通过。进一步固定审计 Estimator Plugin CMake/package.xml，确认其依赖 `mrs_uav_managers`、`mrs_uav_state_estimators`、`mrs_lib`，证实与 MRS UAV estimator plugin 接口耦合。更新 09 审计文档和 TaskPlan。

- 2026-11-25 / v0.3.81：继续 N1，固定审计 Livox Driver 2 `21445540f0d100dc86a7e6df312dd70bbdb4afdf` 的 `lddc.cpp`，确认 CustomMsg `header.stamp` 与 `timebase` 同源于 `pkg.base_time`，每点 `offset_time` 为相对首点的纳秒偏移；PointXYZRTLT PointCloud2 timestamp 则写入每点绝对时间值，不能混用。进一步追踪 Point-LIO `callbackIMU()` / `sync_packages()`，确认 `time_lag_imu_to_lidar` 修正值用于 last_timestamp_imu gate，但入队和积分消费仍是原始消息时间戳，存在时间轴不一致风险。审计 MRS Point-LIO Core `ef9de2a55b43e492aec6e20bcab113973b9390a2`：ament metapackage 依赖 point_lio 与 estimator plugin；gitman 对 Point-LIO/Plugin/Driver 使用浮动 ros2 branch；CI 委托 reusable workflow，尚未确认 Jazzy/ARM64 matrix。明确 Point-LIO CustomMsg 输入需 Driver `xfer_format=1`。新增 `doc/Navigation/09_mid360_timestamp_and_point_lio_integration_audit.md` 并更新索引。未取得项目实际 bag，未运行构建/回放/Orin/实机验证；证据限 E1/E2。

- 2026-11-25 / v0.3.80：继续 N1，固定审计 `ctu-mrs/point-lio @ e7ff034328b263ab92b06252d91acba1dd969b6d` 与 `hku-mars/FAST_LIO @ 7cc4175de6f8ba2edf34bab02a42195b141027e9`。确认 CTU ROS2 Point-LIO 将 Livox CustomMsg offset_time 转为毫秒，按点时间推进/更新状态并将点变换到 world；其 body cloud 未做 scan-end deskew，world cloud 输出不保留逐点时间；IMU lag 参数疑似未贯穿同步消费端，CustomMsg.timebase 未显式读取。FAST-LIO2 官方实现执行 IMU 前向传播与反向逐点 scan-end deskew，但其官方仓库为 ROS1/catkin，不可直接用于 Jazzy。两项目 LICENSE 文件为 GPL-2.0 而 package.xml 声明 BSD，形成许可冲突；Point-LIO ROS2 fork 另依赖 MRS libs，Jazzy/ARM64 构建未证实。新增 `doc/Navigation/08_point_lio_fast_lio2_audit.md` 并更新专题索引。上述均为 E1/E2 上游证据；本项目未编译、未回放、未在 Orin/实机验证。

- 2026-11-25 / v0.3.79：继续在 nav 分支开展跨子系统数据链审计。固定 Livox ROS Driver 2 commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf`，确认 MID-360 CustomMsg 含 timebase/逐点 offset_time，PointXYZRTLT PointCloud2 含逐点 timestamp；固定 elevation_mapping_cupy ROS2 branch commit `d9e1c9fe42ea3d463519333a443da99f680adde8`，追踪 PointCloud2 parser、整帧 header stamp TF 查询、XYZ-only 融合与 GridMap 发布，确认默认路径不会保留 Livox 逐点时间且本节点不做逐点 deskew；审计 grid_map Jazzy `d9614992e36c66d3fe67d9125ca105a0a47676fe` 的多层 2.5D 容器与转换能力，以及 legacy traversability_estimation `14d24c059e1c43466aadf328280adf6394d78039` 的 slope/roughness/step/normal/footprint 过滤概念。识别 Jetson Orin AGX + MID-360 的 elevation_mapping_cupy FPS 下降 issue #137 仍 open；v2.2.0 性能验证使用 RTX 4090，不能外推为 Orin 通过。新增 `doc/Navigation/07_mid360_elevation_traversability_audit.md` 并更新专题索引。仅 E1/E2 上游证据，未在本项目编译/运行/实机验证。

- 2026-11-25 / v0.3.78：继续 N1，固定 Navigation2 Jazzy commit `c7046550547d382a5186d106b0895eda02485d7c`，完成 Costmap current 状态从 LayeredCostmap 到 PlannerServer/ControllerServer 的消费端追踪。Planner 默认 `costmap_update_timeout=1.0s`，规划 Action 入口等待 global_costmap current，超时返回 TIMEOUT；Controller 默认 0.30s，在每个控制循环计算前等待 local_costmap current，超时发布零速度并以 CONTROLLER_TIMED_OUT 终止 FollowPath。明确 current Gate 不等于逐消息 freshness、动态障碍质量或实际底层停车确认；仿真时钟暂停/跳变仍需运行验证。新增 `doc/Navigation/06_costmap_health_and_consumers_audit.md`。仅 E2 上游源码证据，未运行 ROS/仿真/实机。

- 2026-11-25 / v0.3.77：继续 N1，追踪 Costmap2DROS 与 LayeredCostmap：Costmap2DROS 通过独立 std::thread + WallRate 更新；getRobotPose 失败时本周期不更新；update_frequency 与 publish_frequency 分离；LayeredCostmap 按配置顺序执行 plugin updateBounds/updateCosts，filters 在 plugin 之后处理；isCurrent() 对所有启用 plugins/filters 做 AND 聚合。补充指出 current 聚合存在不等于 Planner/Controller 每次决策都会检查，消费端调用点仍需源码核验。审计追加至 doc/Navigation/05_sensor_to_costmap_observation_audit.md，提交 6421d3d1。仅 E2 源码证据，未运行验证。

- 2026-11-25 / v0.3.76：继续 N1，固定 Navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c，审计 ObstacleLayer/VoxelLayer/ObservationBuffer：确认 PointCloud2 原生输入、x/y/z 字段读取、TF MessageFilter、sensor-data QoS depth 50、marking/clearing、height/range filtering；确认 expected_update_rate=0 时 ObservationBuffer 不检查 stale；VoxelLayer 有限 z_voxels 最终仍投影为二维 Costmap；默认 YAML 的 local/global Costmap 和 Collision Monitor 仍使用 LaserScan /scan。新增 doc/Navigation/05_sensor_to_costmap_observation_audit.md，提交 834136a2。结论仅为 E1/E2 源码审计，不代表 MID-360/双目接入或运行验收。

- 2026-11-25 / v0.3.75：继续 N1，固定 Navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c，源码追踪 NavigateToPoseNavigator、goal_pose 订阅、BT XML 选择、ComputePathToPose/FollowPath BT action client、PlannerServer 的 compute_path_to_pose/compute_path_through_poses action server、Global/Local Costmap2DROS 和独立 NodeThread；确认 FollowPath BT 节点可根据 blackboard path/plugin ID 变化更新 action goal。审计追加至 doc/Navigation/04_nav2_bringup_interface_audit.md，提交 f9d42d4a。仍属 E1/E2，不代表运行图或机器人执行验收。

- 2026-11-25 / v0.3.74：在 nav 分支完成 N1 中 Nav2 bringup 与运动命令链首轮源码审计：固定 navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c；追踪 navigation_launch lifecycle nodes、controller/behavior→cmd_vel_nav→velocity_smoother→cmd_vel_smoothed→collision_monitor→cmd_vel；核验 Controller Server FollowPath server、odom/TF、costmap update timeout 和失败零速度路径；核验 Velocity Smoother 双 Twist 输入、OPEN_LOOP/CLOSED_LOOP 与 velocity timeout；核验 Collision Monitor source timeout 触发 STOP 及 LaserScan 示例源限制。新增 doc/Navigation/04_nav2_bringup_interface_audit.md，提交 4298dd67。只属于 E1/E2 源码证据，未运行 ROS 集成或实机测试。

- 2026-11-25 / v0.3.69：用户纠正研究目标，正式将范围从“Nav2 专项”扩展为“完整机器人导航模块”；Nav2 明确降为 N6 子系统。固定专项纪律：研究/文档/代码/测试仅在 nav 分支开展，N9 验收前不合并 main。新增 doc/Navigation/README.md、00_system_architecture_and_scope.md、01_end_to_end_dataflow_and_interfaces.md；重写 doc/Nav2/README.md 明确其子系统定位。当前属于 N0 研究框架，尚未完成源码级深研、ROS 集成或硬件验证。首轮提交：Nav2 README 042f4000；Navigation README 7234a0ae；架构文档 d4e862df；数据流文档 8db9087f；TaskPlan 目标纠正 a3dffc63、回填 291ee40f；N0 上游基线/术语/证据登记 424317c3；N1 ROS 接口契约 10b0bbd6；Navigation 目录索引更新后续提交。

- v0.1–v0.3.54：见 [TaskPlan-History-2026-11-24.md](docs/history/TaskPlan-History-2026-11-24.md)。
- v0.3.55–v0.3.66 完整快照：见 [TaskPlan-Snapshot-v0.3.66-2026-11-25.md](docs/history/TaskPlan-Snapshot-v0.3.66-2026-11-25.md)。
- 2026-11-25 / v0.3.68：Nav2 专项首轮研究文档已写入 doc/Nav2/（架构、生命周期/任务流、生产者消费者矩阵、Costmap、算法、硬件软件模块、四足安全、验证路线）；属于设计文档，不代表 ROS 集成/仿真/实机验收。提交：archive 5c7bc4b6；TaskPlan 初始保存 080d3931；Nav2 文档 commits 11d97882、98dba2c4、1ce5231a、41bad402、65290550、60342d48、b6034826、a53b5ea3、3c38c112。

---


- 2026-11-25 / v0.3.70–v0.3.72：完成 N0 范围/架构/术语/证据基线并进入 N1。新增上游仓库基线登记（Nav2 Jazzy c7046550、robot_localization jazzy-devel fea7fc3d、slam_toolbox Jazzy f84dad92、image_pipeline Jazzy 6c3df309、grid_map ROS 2 0ece1b53、ros2_control Jazzy c3f7a299）；记录 elevation_mapping 仓库归档状态、traversability_estimation 404 等风险，不将未验证项目列为依赖。固定 common_interfaces Jazzy commit a941f14b，核验 Imu/Odometry/PointCloud2/TwistStamped，以及 Nav2 NavigateToPose/FollowPath Action 字段与语义。新增 doc/Navigation/02_subsystem_inventory_and_evidence_register.md、03_ros_interface_contracts.md；README 索引提交 8a06637e；TaskPlan 本轮更新提交 09d21408。以上是源码/接口研究证据，不代表节点运行、构建或硬件验证。


- [~] N1 本轮新增 ZED-F9P UTC→GPS mapper 工程化设计（`doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md`）：将实现拆分为纯算法层（UTC civil/nano、GPS epoch/week、NAV-TIMELS typed model、exact-epoch mapper、clock identity）与后续 ROS driver adapter；明确 NAV-TIMELS 24-byte parser/ROSIDL/dispatch/publisher 插入点、process session/connection generation/queue sequence 有序 lifecycle fence、跨 callback group 线程安全和 fail-closed 条件。定义 GPS epoch/week 边界、负 nano 跨日历借位、2016 正闰秒连续性、NAV-TIMELS validity/source、PVT/TIMEUTC flags、exact iTOW/session join、reconnect/sequence gap/monotonicity 等 synthetic test vectors；二次核对 R07 原始 bitfield 图后确认 NAV-TIMELS bit 0=validCurrLs、bit 1=validTimeToLsEvent，bit 2..7 reserved；补充 flags=0x00/0x01/0x02/0x03 语义及 signed currLs/timeToLsEvent 的 byte-level raw fixtures；锁定 NAV-TIMEUTC valid flags mask 0x01/0x02/0x04、reserved 0x08、utcStandard 高四位；并按现有 frozen dataclass/显式异常风格定义纯算法 API 草案与 parser/normalizer/mapper 职责边界；新增 NAV-TIMEUTC byte 19 的 validTOW/validWKN/validUTC/utcStandard 独立 mask vectors，明确 raw decoder 与 source policy 分层。向量为规格，不是测试运行结果；未修改代码、未运行单测/CI、未读取真实接收机。目标 F9P MON-VER、NAV 输出配置、leap-second source allowlist/staleness 阈值和 package license/maintainer 仍为 Gate。
- 2026-11-25 / v0.3.118：继续 N1 的 GLONASS UTC 时间接口审计。读取 GLONASS ICD L1/L2 Edition 5.1 (2008) 的 UNAVCO PDF 镜像，核验 §3.3.3、§4.5、Appendix 2：旧 FDMA 时间与 UTC(SU) 关系、τc/τGPS、B1/B2 符号约定、KP 季度闰秒通知，以及闰秒切换期间旧/新 UTC 与星历并用要求。发现俄罗斯工业和贸易部 2026-01-30 №362《俄罗斯联邦无线电导航计划》公开文本明确提出双尺度迁移/兼容路线：现有 FDMA 保留旧“可校正秒”时间信息，新 CDMA 信号需传递旧尺度和连续 UTC 两套时间信息，时间频率保障体系也需同时支持两种尺度。该计划早于 CGPM Resolution 5 (2026)，当前通过 Garant 副本读取，尚未完成官方门户原件回读；因此将结论从“迁移政策未知”修正为“国家规划路线已公开，但 CDMA ICD 字段映射、控制段实施时序、UTC(SU) realization 和接收机行为仍未验收”。Rosstandart 官方页面确认 ГОСТ Р 8.930-2016 当前仍标记有效，但其 2016 年版本不能证明新制度实现。新增 GNSS-UTC-IF-017..020，覆盖 FDMA legacy-only、CDMA dual-scale schema、迁移边界连续性与 receiver capability fence。更新 doc/Navigation/14 §4.19.6 和 TaskPlan；仅静态资料审计，无代码/测试实现、无 ZED-F9P raw frame、无仿真或实机验证。

- 2026-11-25 / v0.3.119：深化 GLONASS CDMA 时间字段审计。UNOOSA/ICG《GLONASS Timescale Description》给出 L1/L3 CDMA Type 10 的卫星时间→GLONASS 系统时间参数 τj/γj/βj 与 GLONASS 系统时间→UTC(SU) 参数 τc/τ̇c 的独立位段；Roscosmos 核准签字的 SHD ECD (2020) §5.5、§7.6 明确旧 UTC(SU)/GLONASS TSSS 为 stepped/correctable time scale，并描述闰秒期间 old/new ephemeris 与时间并用。进一步读取 Russian Space Systems CDMA L1 ICD Edition 1.0 (2016) 可访问副本，核验 Type 25 具有 B0/B1/B2（UT1−UTC(SU)）和 UTC−TAI（UTC(SU)−TAI）字段；KP/A 与 Type 1/2 anomalous strings 仍定义旧 ±1 s 闰秒校正。由此明确 2016 CDMA ICD 不等于 2026 国家规划提出的未来 CDMA 双时间尺度实现；新版 continuous UTC 字段/版本/历元/有效标志仍未知，禁止复用旧 UTC−TAI。新增 GNSS-UTC-IF-021..026。资料来源包括 UNOOSA/ICG 官方公开文件、Roscosmos 核准签字的 2020 SHD ECD PDF，以及非官方托管的 2016 L1 ICD 副本（原 RKS 发布线索可追溯但未完成官方原件哈希/签章回读）。未实现代码/测试，未取得原始导航比特流或 ZED-F9P 接收机证据。

- 2026-11-25 / v0.3.120：完成 ZED-F9P 对 GLONASS CDMA 能力的厂商规格核验。u-blox ZED-F9P-01B Data sheet UBX-17051259 R09（2023-03-24）与 ZED-F9P-05B Data sheet UBXDOC-963802114-12824 R02（2024-10-16）均只列 GLONASS L1OF/L2OF，未列 L1OC/L2OC/L3OC；01B §1.5 说明 UBX-RXM-SFRBX 输出已跟踪且已解码的受支持信号导航数据，结合 Integration Manual 的完整子帧/字符串校验输出规则，确认 SFRBX 不是 RF/IQ 捕获接口，不能补足 CDMA 信号跟踪能力。明确 ZED-F9P 仍可用于 RTK/FDMA legacy 时间证据，但不能提供俄罗斯国家规划中未来 CDMA 双时间尺度广播；新增 GNSS-UTC-IF-027..030，冻结 FDMA/CDMA parser 边界并要求实际板卡 MON-VER、NAV-SIG、RXM-SFRBX、配置和 RF 链路证据。当前实际采购 SKU/固件未知；未连接硬件、未取得 raw frame；无代码、测试、仿真或实机验证。文档更新 `doc/Navigation/14` §4.19.8。

- 2026-11-25 / v0.3.121：追溯 GLONASS CDMA ICD 的官方受控版本责任链。Roscosmos Order No.324（2017-09-12，2018-01-09 登记）第 1–3 条指定 RKS 保存、发布 FDMA L1/L2 Edition 5.1 与 CDMA L1/L2/L3 Edition 1.0 受控 ICD；GLONASS-SVO EVI 目录列出 2016 年 CDMA L1/L2/L3/General Description 四份 Edition 1.0 文档，GPS World 2016 报道及 UNOOSA/ICG 资料列出 RKS 历史原始 URL。直接访问 RKS PDF 本轮超时/不可用，因此只确认责任机构和历史发布 URL，不宣称已取得受控原件；当前版本、修订日期、签章和 SHA-256 未验证。明确证据状态 PUBLIC_CATALOG_LISTED / OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，continuous UTC 新字段仍 UNSPECIFIED_IN_VERIFIED_CONTROLLED_ICD。新增 doc/Navigation/14 §4.19.9，规定四份受控文件获取、哈希/签章核验、L1/L2/L3 分别审计和向 RKS 确认双尺度修订状态的 Gate。无代码/测试/仿真/实机变更。

- 2026-11-25 / v0.3.122：进一步审计 GLONASS CDMA ICD 年份差异。GPS World 2016-12-14 报道描述 RKS 发布 draft versions 并列出四份原始 URL；GLONASS-SVO EVI 目录将 CDMA L1/L2/L3/General Description 列为 Edition 1.0 (2016)；UNOOSA/ICG 2019 WG-S 状态表则记录 ICD 1.0 for L1/L2/L3 CDMA (2017)。Roscosmos Order No.324 只确认 RKS 管理 Edition 1.0 受控版本，未写明批准日期。严谨区分 2016 历史草案公开年份与 2017 ICG 状态表记录年份；没有受控原件封面、批准/签署页、revision history 或官方哈希，不能证明两者文本相同或不同版本。对 RKS L1/L2/L3/General Description 四份历史 URL 均进行访问尝试，Web 访问层均返回不可访问/内部错误；这不证明服务器已删除或文件不存在。更新 doc/Navigation/14 §4.19.10，维持 OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，等待 RKS 受控副本或授权答复。无代码/测试/仿真/硬件变更。

- 2026-11-25 / v0.3.123：在回读 §4.19.9 时发现此前记录的英文文件名 RKS URL 并非 GPS World 2016 报道实际列出的原始下载路径；已更正为报道逐字列出的四个俄文文件名 URL（CDMA General、L1、L2、L3），并明确此前英文路径记录作废。该修正仅纠正历史链接，不代表 URL 当前可访问或受控原件已取得。无代码/测试/仿真/硬件变更。

- 2026-11-25 / v0.3.124：新增 doc/Navigation/15 全系统时钟域与传感器时间同步审计，并加入 Navigation README 索引。基于 ROS 2 Clock and Time、Linux PTP/Socket timestamping、chrony、Livox MID-360 协议/时间同步说明及 e-con See3CAM_50CUG 官方产品页，建立 GPST、PHC/PTP、CLOCK_REALTIME、CLOCK_MONOTONIC、ROS Time、LiDAR、Camera、Robot MCU 时间域边界；核实 MID-360 time_type 0/1/2、包内首点 timestamp、time_interval、PTP 优先级及诊断 offset 符号；确认 See3CAM_50CUG 产品页列出 global shutter、外部 trigger 和 6-pin GPIO，但连续双机曝光同步、触发电气参数及驱动 timestamp 语义仍未验收。提出 GNSS-disciplined PTP GM、PPS/time-label fanout、NTP 降级三类拓扑，映射 generation/uncertainty/state 模型与 TIME-001..016 测试合同。未选定最终同步拓扑；Jetson PHC、相机硬触发/时间戳、本体控制器时钟和 F9P 实际输出均需实物/授权证据。无生产代码、构建、测试、仿真或实机变更。

- 2026-11-25 / v0.3.125：深化 doc/Navigation/15 §12–13 的 See3CAM_50CUG Color H01R1 与 Jetson AGX Orin PTP 证据审计。确认 e-con 官方产品页列出目标 Color SKU、外部 Trigger、6-pin GPIO 和彩色 Datasheet/Getting Started/Extension Unit SDK 下载入口；但实际可读取电气 Datasheet 是单色 50CUGM Rev1.1/H02R1，Trigger/Strobe 数值只标注为同系列参考，不得外推到 Color H01R1。产品页说明 software-trigger 等待 HID 命令且触发前不 stream，不能替代连续双目硬件触发。NVIDIA AGX Orin 32GB Developer Kit 官方论坛用户提供 hardware TX/RX timestamp、PHC 0 的 ethtool 证据；官方平台指南说明 P3737 有 MGBE，第三方载板仍须单独适配；HTE 文档支持部分 LIC IRQ/AON GPIO 硬件时间戳，列为 Strobe 回采候选。新增 TIME-017..021。方案 A（AGX Orin MGBE + PTP GM）获得公开可行性证据，但本项目目标板/网口/JetPack/PTP servo 未验收；Color H01R1 电气与双机连续曝光同步未验收。无代码、接线、构建、仿真或硬件测试。
- 2026-11-26 / v0.3.147：继续 MID-360 HMS 深研，区分官方协议合同与第三方固件观测。官方 Livox HMS 文档仅定义码格式/等级并说明周期推送；0x0102 协议定义主动信息 push 和 TLV key 列表，但未规定槽位分配、同码重复占槽、清除时刻或“码消失=恢复”。第三方 livox-mid360-core 实现按活动 HMS 集合变化发事件并忽略槽位顺序；其单台 MID-360 固件 13.18.0244 观测到每秒 push、健康状态八槽零值、同一原因多槽、码出现/消失等现象，明确不作为厂商保证。PCAP 审计新增按 capture section/interface 与 UDP tuple 隔离的 0x0102 HMS 快照差分：raw uint32 为身份、槽位/multiplicity 独立记录；输出 appeared/no_longer_observed/slot changes；缺少 0x8011 key 不产生空快照；消失只标记“本快照不再观测到”，不宣称 cleared/recovered；同一快照附带设备时间同步诊断字段；生命周期输出上限 4096。新增合成测试覆盖重复多槽、槽位移动、码消失与 key 缺失。更新 doc/Navigation/09 §20、索引与本 TaskPlan。GitHub Actions run 45735678110（head fd8013b0e74273b8b04cddcc8ad9609373c75b79）已成功；PCAP 审计新增 HMS 生命周期 2 项测试，PCAP 审计套件 12/12、控制解析器 8/8、PCAPNG 16/16、网络解码 13/13、UDP 序号 8/8、PTP 关联 19/19，workflow 全部步骤成功。TaskPlan/专题文档随后更新至最终 nav HEAD 554faebd6552aa025b1e7ac1ded49e1f7aa63a27；这些纯文档提交不在 workflow 路径触发列表中。真实 MID-360 连续 push、故障注入和固件差异仍为“需要实物/授权，未完成”。

## 5. 文档索引

- [TaskPlan Part 1 — 架构与硬件完整设计](TaskPlan_Part-01_ArchitectureAndHardware.md)
- [TaskPlan Part 2 — 测试、风险与参考资料](TaskPlan_Part-02_TestingAndGovernance.md)
- [ADR-0001 — 传感器职责与定位架构](docs/decisions/ADR-0001-sensor-roles-and-localization.md)
- [ADR-0002 — 硬件平台选型](docs/decisions/ADR-0002-hardware-platform.md)
- [硬件接口确认清单](docs/interfaces/hardware_interface_checklist.md)
- [ROS 2 package 规划](docs/implementation/ros2_workspace_and_packages.md)
- [Lite3 bridge 接口契约](docs/implementation/lite3_bridge_interface.md)
- [Lite3 跨发行版遥测网关协议提案](docs/implementation/lite3_gateway_protocol.md)
- [R3–R5 实验原型归档与集成边界](docs/experimental/assistant_r5_reference/README.md)
- [Telemetry envelope validator](src/robodog_lite3_bridge/robodog_lite3_bridge/telemetry_contract.py)
- [Telemetry validator tests](src/robodog_lite3_bridge/tests/test_telemetry_contract.py)
- [GNSS RTK quality gate package](src/robodog_gnss_quality/README.md)
- [GNSS RTK quality gate core](src/robodog_gnss_quality/robodog_gnss_quality/quality_gate.py)
- [GNSS RTK quality gate tests](src/robodog_gnss_quality/test/test_quality_gate.py)
- [UBX-NAV-PVT 解码与 GNSS 历元配对](src/robodog_gnss_quality/robodog_gnss_quality/ubx_nav_pvt.py)
- [UBX-NAV-PVT 配对测试](src/robodog_gnss_quality/test/test_ubx_nav_pvt.py)
- [GNSS quality gate CI](.github/workflows/gnss-quality-ci.yml)
- [u-blox 四路 UBX 有界历元缓存器](src/robodog_gnss_quality/robodog_gnss_quality/ubx_epoch_joiner.py)
- [u-blox 四路 UBX 缓存器测试](src/robodog_gnss_quality/test/test_ubx_epoch_joiner.py)
- [ZED-F9P ROS 驱动评估与 iTOW 适配契约](docs/implementation/zed_f9p_driver_evaluation.md)
- [u-blox ZED-F9P driver Humble/Jazzy build CI](.github/workflows/ublox-dgnss-driver-ci.yml)
- [Lite3 厂商 SDK 集成路径评估](docs/implementation/lite3_vendor_sdk_integration_assessment.md)
- [ADR-0003：Lite3 ROS 集成路径](docs/decisions/ADR-0003-lite3-ros-integration.md)
- [机载供电与载荷预算](docs/implementation/power_mass_budget.md)
- [双目光学、同步与 RTK 接入基线](docs/implementation/stereo_optics_and_rtk_baseline.md)
- [Lite3 公开 SDK 字段与安全审计](docs/implementation/lite3_public_sdk_field_audit.md)
- [MID-360 Livox 驱动锁定基线](docs/implementation/livox_mid360_driver_baseline.md)
- [MID-360 rosbag 时间审计 CLI](scripts/audit_livox_rosbag_timing.py)
- [MID-360 rosbag 时间审计 helper/单测](scripts/livox_time_audit_helpers.py)
- [Point-LIO Jazzy POC 来源与验收基线](docs/implementation/point_lio_jazzy_poc_baseline.md)
- [Point-LIO 固定源准备脚本](scripts/prepare_point_lio_intel_ros2.sh)
- [Point-LIO Jazzy 构建脚本](scripts/build_point_lio_jazzy.sh)
- [UrbanLoco P2 数据准备说明](datasets/README.md)
- [外部公开数据集 SHA256 清单](datasets/external_sha256.txt)
- [外部数据集文件 SHA256 验证脚本](scripts/verify_public_dataset_checksum.sh)
- [外部数据集 SHA256 验证测试](scripts/tests/test_verify_public_dataset_checksum.sh)
- [M3DGR Dynamic03 ROS1 bag 只读审计工具](scripts/audit_m3dgr_ros1_bag.py)- [数据集审计工具依赖](requirements-dataset-tools.txt)- [M3DGR ROS1 bag 审计测试](scripts/tests/test_m3dgr_ros1_bag.py)
- [M3DGR ROS1→ROS2 显式 Livox 类型转换器](scripts/convert_m3dgr_dynamic03_to_ros2.py)
- [M3DGR ROS1→ROS2 转换集成测试](scripts/tests/test_convert_m3dgr_dynamic03_to_ros2.py)
- [M3DGR TUM GT 只读审计工具](scripts/audit_tum_trajectory.py)
- [M3DGR TUM GT 审计测试](scripts/tests/test_tum_trajectory_audit.py)
- [外部公开数据集替代路线（GrandTour / QuadSLAM / M3DGR）](docs/datasets/alternative_dataset_strategy.md)
- [UrbanLoco GT 提取脚本](scripts/extract_urbanloco_ulhk4_gt.py)
- [UrbanLoco P2 回放脚本](scripts/run_urbanloco_ulhk4.sh)
- [UrbanLoco P2 evo 评测脚本](scripts/evaluate_urbanloco_ulhk4.sh)
- [UrbanLoco P2 测试工作流](.github/workflows/point-lio-urbanloco-p2-tests.yml)
- [导航与避障验收指标框架](docs/testing/acceptance_metrics_and_scenarios.md)
- [Lite3 bridge package 说明](src/robodog_lite3_bridge/README.md)
- [多传感器时间同步与标定](docs/implementation/time_sync_and_calibration.md)
- [验收测试矩阵](docs/testing/acceptance_test_matrix.md)
- [完整导航模块专项研究总目录](doc/Navigation/README.md)
- [传感器时钟域与全系统时间同步架构审计](doc/Navigation/15_sensor_clock_domains_and_sync_architecture.md)
- [GNSS PTP Grandmaster 与 PPS 时间标签分发 ADR 候选](doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md)
- [完整导航模块总体架构与边界](doc/Navigation/00_system_architecture_and_scope.md)
- [Nav2 bringup 到运动命令链接口审计](doc/Navigation/04_nav2_bringup_interface_audit.md)
- [传感器观测到 Nav2 Costmap 输入链审计](doc/Navigation/05_sensor_to_costmap_observation_audit.md)\n- [Costmap 健康状态与 Planner/Controller 消费端审计](doc/Navigation/06_costmap_health_and_consumers_audit.md)
- [端到端数据流与接口审计框架](doc/Navigation/01_end_to_end_dataflow_and_interfaces.md)
- [导航子系统清单、上游基线与证据登记](doc/Navigation/02_subsystem_inventory_and_evidence_register.md)
- [ROS 2 核心接口契约与数据语义](doc/Navigation/03_ros_interface_contracts.md)
- [Nav2 子系统研究总目录](doc/Nav2/README.md)
- [系统架构](docs/architecture/system_architecture.md)
- [传感器融合](docs/architecture/sensor_fusion.md)
- [Nav2 导航和避障](docs/navigation/nav2_navigation.md)
- [四足地形/安全验证](docs/validation/safety_and_validation.md)
- [双目 RGB 深度感知](docs/perception/stereo_obstacle_perception.md)

- [TaskPlan v0.3.66 基线快照](docs/history/TaskPlan-Snapshot-v0.3.66-2026-11-25.md)
进一步核对 Livox gPTP 专属 profile 后发现：其 gPTP 说明采用 AUTOSAR Time Sync over Ethernet 对 IEEE 802.1AS 的车载要求，取消 Announce、不支持 BMCA，master 侧不发送 Delay_Req，由 domain controller 担任 master、MID-360 担任 slave；其链路延迟/offset 交换不能套用 PTPv2.0 UDP/IP E2E Delay_Req/Delay_Resp 语义。PTP 审计器新增 `ethernet_l2_sync_source_observations`，按 section/interface/domain/sourcePortIdentity 统计 L2 Sync/Follow_Up 来源；多个 L2 source 只标记为多个报文发送者，不推断多个 active GM 或选中源。`multiple_gm_candidates_by_domain` 解释中明确其仅适用于 Announce-based PTP profile，不适用于该 gPTP AUTOSAR profile。新增两项合成测试，doc/Navigation/09 §17.5 记录 profile-specific 边界。提交：L2 Sync source audit `b712d754adbccc7ee13ed6b2f0ef0c9876034341`；测试 `a984bf277c2baf86d7fb14bfdb4ccc9f50d8236c`；doc09 §17.5 `c815a38de7b4ac8d4fbe9e333e56f82720590b92`；TaskPlan 本轮状态 `1fcc0cc71a8a619921fa9a8d0e4884b30c0a3161`。GitHub Actions run `45733219425` success（job `139620148299`）：PTP parser/correlation **19/19**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组与 shell syntax 均通过。较早 run `45733206210` 因后续 push 触发 concurrency 取消，不作为验证依据。验证仅为 Python 3.12 合成测试和脚本语法；真实 domain controller / gPTP profile 状态仍需设备/交换机证据。

- 本轮增量（2026-11-26 / v0.3.143）：依据 Livox MID-360 官方时间同步文档补充协议部署风险：设备支持 IEEE 1588v2.0 UDP/IP PTP、gPTP L2、GPS；PTP 不支持 IEEE 1588v2.1；不建议 IEEE 1588v2.0 与 gPTP 同时存在；多 Master Clock 网络不受支持；Livox PTP 使用 two-step E2E Sync/Follow_Up/Delay_Req/Delay_Resp。PTP 审计器新增有界 `ptp_transport_observations`，按 section/interface/transport 汇总 UDP/IP 与 Ethernet-L2 PTP；同一接口同时出现两类传输时输出 `mixed_ptp_transport_interfaces` 风险提示，但不把 L2 PTP 自动判定为 gPTP profile，也不宣称传感器实际使用其中任何一种。新增 `multiple_gm_candidates_by_domain`，同一 domain 的 Announce 宣告多个不同 GM identity 时报告候选冲突风险，不推断 BMCA 选举结果。新增两项 PTP 合成测试，更新 doc/Navigation/09 §17 与 Navigation README。提交：PTP transport/multi-GM audit `785e7b5903d171102bcf3a56430dac743f81cfbf`；测试 `3fd6298c3514e29a7bcb5093282ce07ba29f1770`；doc09 §17 `2d1017e2eadfceca03cec8e7432295d5a28ca637`；README `d4f3b51acbff05f59d35721afa4145b25e5628b4`；TaskPlan 状态回填 `903ce3e3d105b44648fdb742f1729afa676f6c98`。GitHub Actions run `45733060826` success（job `139619614898`）：PTP parser/correlation **17/17**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组和 shell syntax 均通过。较早 run `45733048214` 因后续 push 触发 concurrency 取消，不作为验证依据。验证仅为 Python 3.12 合成测试和脚本语法；真实网络中多 GM、PTP/gPTP 共存、实际 profile 和传感器同步模式仍需设备/网络抓包及运行态证据。

- 本轮增量（2026-11-26 / v0.3.142）：对本轮新增的时间关联元数据实施有界保护：PTP capture windows 默认最多 4096 组，MID-360 sensor-time observations 默认最多 4096 组，PTP↔sensor co-observation 样本默认最多 4096 组；超限时显式输出 eviction/truncation 计数和上限，避免长 PCAP 或异常多接口/端点使审计器元数据无界增长。新增 PTP capture-window bound 与 MID-360 sensor observation bound 合成测试，更新 doc/Navigation/09 §16.4。提交：PTP capture-window bound `eb4ae545b41b67eedb2f947f1dba48c9f3d69e5c`；PTP bound test `d3c0a48ed56c968a976f811e128ebe736ba5d514`；MID-360 observation/co-observation bounds `ac116f00f5f2f5879dfb608749eca139e93e0cfe`；MID-360 bound test `22989156144bcddaf89f6eecf79f15bf056d18c7`；doc09 update `1e90fb215da7665d8794e4e456825b5dd8f87bcb`；TaskPlan 本轮记录 `b22befb1c411c47ab7dc30f3e0e08824e01bbb89`。GitHub Actions run `45732630991` success（job `139618140837`）：PTP parser/correlation **15/15**、MID-360 capture integration **9/9**、PCAPNG **16/16**、network decoder **13/13**，其他工作流测试组与 shell syntax 均通过。run `45732621533`、`45732610924`、`45732602923` 因同一 workflow concurrency 下后续 push 触发取消，不是测试失败；最终 run `45732630991` 完整成功。验证仅为 Python 3.12 合成测试和脚本语法；真实 MID-360 PCAP、Orin PHC/ptp4l/pmc 状态、sensor domain binding 仍需实物/授权，未完成。

- 本轮增量（2026-11-26 / v0.3.141）：加固 PTP Pdelay 三消息关联：`Pdelay_Resp_Follow_Up.sourcePortIdentity` 必须与对应 `Pdelay_Resp.sourcePortIdentity` 一致；错误 responder 不消费 pending response，允许后续正确 Follow_Up 完成关联，并新增 mismatch 计数。`PtpCorrelationAudit` 增加按 PCAP section/interface/domain 分区的 PTP capture 时间窗口。`audit_mid360_pcap.py` 新增按 stream/endpoint/time_type 汇总的 sensor timestamp 与 capture timestamp min/max，并只在同一 section/interface 且 capture 时间窗口重叠时生成 PTP↔MID-360 共观测候选；明确 `time_type=1` 与同期 PTP domain 的共现不等于传感器实际绑定该 domain，更不证明 PTP lock/精度。新增 PTP responder mismatch、capture window partition、MID-360 time_type 分离和非绑定共观测合成测试；更新 doc/Navigation/09 §16 与 Navigation README。提交：PTP correlator `9b458574dcc0fa69f962759a2c8a89f9f4f3037b`；PTP tests `cd0099b3ee1967b8f639816556d5e153aa6ee9a5`；MID-360 capture CLI `7135a081d5b411c7281bc4fb347b86db59f3108f`；capture tests `2580a988d6c35d01b319c3d965659fb0d67b0e56`；doc09 §16 `d3b19d5948d98392dd85ffa397fbf2f0f93c92dd`；README index `72c104c863a03689a5c6856214842d43207c6209`；TaskPlan 本轮记录 `e107cb7a574fb378a974d6ce77be6b6648ace15a`。GitHub Actions run `45732445141` success（job `139617550277`）：PTP parser/correlation **14/14**、MID-360 capture integration **8/8**、PCAPNG **16/16**、network decoder **13/13**，其余工作流测试组与 shell syntax 均通过。较早 run `45732421643` 因同一 workflow concurrency 下后续 push 触发取消，不是测试失败；最终 run `45732445141` 完整成功。验证仅为 Python 3.12 合成测试和脚本语法；真实 MID-360 PCAP、Orin PHC/ptp4l/pmc 状态、sensor domain binding 仍需实物/授权，未完成。
- 本轮增量（2026-11-26 / v0.3.140）：扩展 `scripts/ptp_packet_audit.py` 的 `PtpCorrelationAudit`，pending exchange 由布尔标记改为保留完整 PTP message；新增最多 32 组 timestamp exchange 样本，分别保存 two-step Sync/Follow_Up 的 originTimestamp/preciseOriginTimestamp、双方 signed correctionField、sourcePortIdentity/sequenceId/domain、capture timestamp、transport/interface；E2E Delay_Req/Delay_Resp 保留请求 originTimestamp、响应 receiveTimestamp 与双方 correctionField；Pdelay 在 Follow_Up 到达时保留 Req/Resp/Follow_Up 三消息完整样本。仍不使用 PCAP capture timestamp 作为 NIC event timestamp，不计算 offset、meanPathDelay、asymmetry 或时钟精度。依据 IEEE 1588-2008 §9.5、§11.2–11.4 的事件时间戳/修正字段计算合同（doc09 §15.5），以及 LinuxPTP PMC management IDs 文档（doc09 §15.6），补充 Orin `ethtool -T`、网卡↔PHC 映射、ptp4l、pmc `PORT_DATA_SET/PARENT_DATA_SET/CURRENT_DATA_SET/TIME_STATUS_NP`、phc2sys 与同一 UTC 时刻 PCAP 的联合取证清单。新增合成测试验证 Sync/FU 时间戳与正负 correctionField、E2E timestamp/capture timestamp 分离和 Pdelay 三消息完整样本；待 Actions 确认。更新 doc09 §15.5–15.6 与 Navigation README。代码提交 `ef5f5eb63a0da07010444dccbe13fd65125571d6`、`34cda17dfa24207418d187e7ad564f960595abc1`、类型标注修正 `807175a2fa789e9dee1f20d24490027f66c6b9ab`；测试提交 `0d5b4dd52818da68b630f7582e3b0f78f4229cdf`、`f6e528e3c838ef25946d66ce2a46229ba6e44bcf`；专题文档提交 `fc67c71403eb995ab3eb5b69c1c0292ff226be4a`；README 提交 `7d735c9e2a0900fb11f7b6372ffea3fa5b0090bf`；扩展只读 `tools/collect_ptp_host_inventory.sh`，增加 `pmc -u -b 0 -d $PTP_DOMAIN` 的 PORT_DATA_SET/PARENT_DATA_SET/CURRENT_DATA_SET/TIME_PROPERTIES_DATA_SET/TIME_STATUS_NP GET 查询和 ptp4l/phc2sys journal 采集，不修改服务或时钟；CI 将其纳入 bash -n，脚本提交 `5d38d28d7ada75d737dde13ab0377117763cca72`、workflow 提交 `2648bb11e47632e8052258633926b69772263c48`，Actions run `45731729018` 因 workflow 的 bash -n 命令列表缺少前一行续行符，导致 collector 路径被 shell 当作命令执行（exit 126），并非脚本语法错误；已在 workflow commit `e448b8077c8db2feff4240b4253a3bb393f8a607` 修复续行符，修复后 Actions run `45731808015` success（job success，PTP parser tests 12/12、MID-360 capture integration tests 6/6；新增 collector shell syntax 检查通过）。doc09 §15.3–15.6 已按编号整理，最终文档排序提交 `82e79a808dc2b29e010f323172547c1c9f6035f1`。实机 Orin/PHC/ptp4l、真实 MID-360 PTP PCAP、PTP profile 和硬件事件时间戳仍未验证。
- 本轮增量（2026-11-26 / v0.3.139）：扩展 `scripts/ptp_packet_audit.py`，新增有界 `PtpAnnounceAudit`：按 `(domainNumber, sourcePortIdentity)` 独立追踪 Announce 16-bit sequenceId 的连续、前向 gap、重复与迟到/乱序观察；按 `(domainNumber, grandmasterIdentity)` 汇总观察到的 GM 候选声明及 priority1、clockClass、clockAccuracy、offsetScaledLogVariance、priority2、stepsRemoved、timeSource、announcing source；记录同一宣告源的 GM identity 变化及 capture timestamp。候选/source 状态与变化样本有界并报告 eviction。新增合成测试覆盖竞争 GM、跨 domain 隔离、来源 GM 变化、sequence gap/late、状态有界；PTP parser 测试预期由 9 项增至 11 项，待 GitHub Actions 实际运行确认。更新 `doc/Navigation/09` §15.4 与 Navigation README。依据 IEEE 1588 默认 BMCA、IEEE 802.1AS gPTP 及 LinuxPTP profile 参数资料，明确本实现只观测 Announce，不执行 BMCA、不推断 active GM；不根据无配置 interval 的抓包缺口判定 announce timeout。gPTP profile/version、接收端 foreign-master records/port state、ptp4l/pmc 运行状态、实际 GM failover 均未验证；真实 MID-360/Orin PCAP 仍未取得。首次 Actions run `45731282482` 发现测试暴露一个真实审计器缺陷：迟到 sequenceId 会回退 high-water mark，导致后续产生重复 gap 计数；已修正为仅按前向半区间推进 high-water mark，迟到/乱序包只计数、不回退状态。修正代码提交 `8bcf7d3a1e823058190fd44b60e38a5df1d27dba`，修正后的 Actions run `45731346391` success：PTP parser tests 11/11、MID-360 capture integration tests 6/6，整项 job success；前一次 run `45731282482` 的失败原因与修复均保留在记录中。代码提交 `fb766720c1a8530cd85a9f0755b2eab6312b5a2d`；测试提交 `f56de966f7027dbdf5cdf73d23148deda727bb4f`；文档提交 `1314682525bd25424c4b66f3cf5362316c723057`；README 提交 `9ff5834fcc8017c6a1ffedf145631fa7119698e0`。
- 本轮增量（2026-11-25 / v0.3.138）：新增 `scripts/ptp_packet_audit.py`，对 PCAP/PCAPNG 中 PTPv2.0 UDP/IP（319/320）与 Ethernet L2（EtherType 0x88F7）报文进行流式提取；解析 34-byte common header、timestamp、correctionField、sourcePortIdentity、domain、sequence、twoStepFlag 和 Announce 的 currentUtcOffset/GM identity/priority/clockQuality/stepsRemoved/timeSource；实现 two-step Sync↔Follow_Up、Delay_Req↔Delay_Resp、Pdelay_Req↔Pdelay_Resp↔Follow_Up 有界配对。`audit_mid360_pcap.py` 增加 `ptp_audit` 报告，与 MID-360 UDP 数据流同次遍历完成，不缓存整份 pcap。依据 MID-360 官方 v1.4.12 对 IEEE1588v2.0 UDP/IP 与 gPTP L2 的支持，区分两种 transport；PTP parser 严格拒绝 minorVersionPTP 非零（IEEE1588-2019 v2.1 字段布局），gPTP profile 版本/设备行为仍待实机 pcap 证实。新增 PTP 合成测试和 CLI 集成测试；Actions run `45643176003` success，PTP parser/correlation tests 9/9、capture audit tests 6/6，其他 parser/network/sequence 测试组亦通过。报告仅证明报文存在与消息配对，不证明 GM selection、PTP lock、PHC hardware timestamp、offset/path delay 或同步精度。关键提交：PTP parser `f5b9807df01eaa01548b75c3f35e8b9346925090`；streaming audit `72a47222f3cd676746312b09719f14c7ea5acf8e`；CLI 集成 `690b34ddfbe97f6515cf6b99708dde373454a52c`；Announce parser `7c16e0d1c497914dbbc7505f5ba92371f757a030`；PTPv2.1 fence `b76e4818dce8ca0c452a0de8ffeebc4fc0a039ba`；测试 `c4c398d815ec049cbd18bdf53f9d404c6411df2f` / `0e2ad97f76f440c561cc3d6c0bff18d1820aac12` / `5d8e1615ec9f62ce02be7a52484e056e59f62669`；CI `dce1f979f50ecb9482d4c7a97de28c2e811adcf5`；doc09 §15 `40d816b0efa668ea6ffcdb5af40b34d2237094a6` / `0a962ada8c4e18f98c20e4958d37f2bdf0fc5731`；README `22afb30c8a0cadd3380256662a2b21eaf93b5e6d`。
- 本轮增量（2026-11-25 / v0.3.137）：新增 `scripts/livox_udp_sequence_audit.py`，按 section/interface/IP/port flow 隔离点云流，使用 16-bit `udp_cnt` 跟踪连续序号、前向缺口估计、迟到补齐、重复、乱序和有界 pending gap；处理 uint16 wrap；对 `udp_cnt=0` 仅报告 `frame_reset_candidate`，不将 `frame_cnt` 作为通用帧真值，因为官方协议明确其在 non-repetitive scan 无效。CLI `scripts/audit_mid360_pcap.py` 输出 `point_cloud_sequence_audits`、`sequence_event_counts` 和样本 udp_cnt/frame_cnt；不对 IMU 使用点云计数规则。文档 doc09 §14、Navigation README、CI 已更新。CI Actions run `45642338867` success：序号审计单测 5/5、集成 capture audit 5/5，其他原有 parser/network 测试组亦通过。缺口只表示抓包遍历顺序观察到的 counter gap，不证明网络丢包；NIC/kernel/capture drops、过滤、抓包接口、文件截断与乱序均可能影响结果。真实 MID-360 pcap、设备 pattern_mode/firmware、网络与 Orin 实机验证仍未完成。 关键提交：sequence auditor `177e7579c2d19a23b7fad99867068937e110679e`；CLI 集成 `d40a2ce82540c7e44d56846ec1be45c083ec7a73` / `36de64ca02491b96e38719c1d3747ce44f227f83`；序号语义修正 `ce8ed3b50b8dc2e28112f58010b556ad9065641e` / `41698929e43d9b7897aa6fde170fb7b79cb85c7b` / `05f9b5252bb9e2985fe6b6b600c226e26fe4448a`；测试 `1c064d75194d99f35d51cca1fba41623d561e416` / `8bb9202350dc69fb99b954dfefefd553956d3c6f`；CI `c9d8afa6e597ccbfd2e2c160ac90357a77ab6c57` / `2ba7448817443d6a12c4f0b3ae8b2931b150257c`；doc09 §14 `0e1bd6876d5e3030e343653a5cef9fb70306a00f` / `712e5aa38a5de0118864e7bc470ed3d357c3783a`；README `2a4d3d4ac9dda8b8eae9e5389c5d24fa088583a1`。
- 本轮增量（2026-11-25 / v0.3.136）：新增 `scripts/network_packet_decoder.py`，支持 Ethernet/VLAN、Linux cooked v1/v2、Raw IP、IPv4/IPv6/UDP 解码；校验 IP/UDP 长度边界、IPv4 options、IPv6 扩展头链，标记 IPv4/IPv6 分片而不把首片误认完整 UDP；截断 capture record 跳过；保留 capture timestamp/interface/section metadata。新增 `scripts/audit_mid360_pcap.py`，流式读取 PCAP/PCAPNG、按 Livox 官方设备侧端口 56200/56300/56400/56500 分类，并将点云/IMU UDP payload 接入既有 MID-360 v1.4.12 CRC/布局解析器；host receive port 仅通过参数配置，56000 仅 discovery 不计入数据流。新增网络解码与 capture audit 合成测试，PCAP/PCAPNG reader 增加 auto-detect；doc09 §13、Navigation README 和 CI 已更新。CI 中先后发现 workflow py_compile 续行符、unittest 命令插入位置和测试文件 import 换行错误；均根据 Actions 日志定位并修复。最终 Actions run `45641354918` success：PCAP/PCAPNG 16 项、网络解码 13 项、MID-360 capture audit 3 项测试全部通过；原有相关测试组也通过。真实设备 pcap、IP fragment reassembly、NIC checksum offload、Orin capture、Wireshark/tcpdump interoperability 仍未验证。 关键提交：network decoder `2b42cfaee3bbde30ac9f017c6e2da69fc1bb23b7`；capture CLI `965346dd6b60e65289ebe600d0cf5315bdac1091`；network tests `6bd0d7f2ee0ac1ff4e71807ed9ebfb98a8851d94` / `d7a0abed16958d778fb24917cf3b36cac21e09d4`；workflow 修正 `26e1dc6d2548ed19e7dc45349bf8da81bf390dc7`；最终测试 import 修正 `414d3c8517a356ac3e4be4cd6580a3d2d5ad8c23`；doc09 §13 `17913e0635e25be9730e888738a8de2b23900548`；README `5e95f6ea12df50b16f682c40200e7b860143be8b`。
- 本轮增量（2026-11-25 / v0.3.135）：新增 scripts/pcapng_reader.py，支持 classic PCAP（四种 endian/微秒/纳秒 magic）及 PCAPNG SHB/IDB/EPB/SPB，保留 section/interface/link_type/snaplen/captured-vs-original length/raw ticks/capture_timestamp_ns；实现 IDB if_tsresol（十进制/二进制）与 if_tsoffset 换算，SPB 明确无时间戳。新增 scripts/tests/test_pcapng_reader.py 合成测试，CI push/PR path、py_compile、unittest 已接入；doc09 §12 与 Navigation README 已更新。未实现 Ethernet/VLAN/IP/UDP 解码、IP 分片、PCAPNG 其他扩展 block，也未完成真实 Orin/MID-360 抓包互操作验证。所有时间字段仅代表抓包时间，禁止与 LiDAR sensor timestamp/时钟偏差混同。 CI 首次 run `45640029235` 在 py_compile 因新增 parser 行缺少 shell 续行符失败（Permission denied: scripts/pcapng_reader.py），已在 workflow commit `bf2f74706976487f4c46a622cf9f3b4290486af9` 修复；随后发现 classic PCAP 合成测试 magic fixture 多写了一层反斜杠，已修复于测试 commit `9099b86cb2ef2eec2facad724eaef18621c1a6a2`；Actions run `45640254475` success，PCAP/PCAPNG 专项测试 12/12 通过，整体 job success。前两次失败分别是 workflow 续行符和测试 fixture 编码问题，均已修复。 后续代码审查补正 PCAPNG 可重复 IPv4/IPv6 interface options（仅对标准 singleton option 拒绝重复），并增加跨 section endian/interface reset 测试；最终 Actions run `45640385176` success，PCAP/PCAPNG 专项测试 **14/14** 通过。
- 本轮实施记录（2026-11-25 / v0.3.134）：MID-360 parser `7e4495c93f10b9c9e7dda68d5b70eb86cd5def62`；synthetic tests `2c52e6e13be19c85928125ee7222997459e7fe2b`；doc09 §11 `754b80bb0b8523599cb4e37b68a85486e07e6a49`；README index `4fe04f7613f0b26f2c1636c9c8ee41c65d108ac7`；workflow 初版 `2afdbe2e5015103c156407c76c08b84c0757c3ad` 因 py_compile 行续行符错误失败，已修正 workflow commit `ccfc54fd9b0266b0e81e76eca654da80142c94c1`，修正后 Actions run `45639669329` success，MID-360 parser 单测 12/12 通过，workflow 全部步骤成功；TaskPlan 本轮提交 `16d1de44822e40a1e77ce7c2ae70f068ed3837b6`。真实设备 pcap 与 PCAP 解析仍未完成。
- 本轮增量（2026-11-25）：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，完成 GNSS 驯服 PTP GM 与 PPS+历元标签扇出两种器件级拓扑的误差链、设备接口、失锁/holdover、冗余和采购 Gate 比较。依据 Livox 官方资料，MID-360 支持 IEEE 1588v2.0 UDP/IP、gPTP L2、PPS+GPRMC，明确不支持 IEEE 1588v2.1，并不建议 PTP v2.0 与 gPTP 混用；PTP 优先于 GPS，故必须实测 PTP 失锁/恢复切换，不得预设无缝 fallback。u-blox ZED-F9P 有可配置 TIMEPULSE 与 UBX-TIM-TP 脉冲时间标签能力，但不是 PTP GM；标签必须与具体 PPS 边沿精确关联。比较 Microchip TimeProvider 4100 与 Safran SecureSync 2400/1204-32 公开能力，指出产品指标依型号/选件/振荡器/测试条件，不能当作本项目端到端误差保证。形成 ADR 候选结论：A（独立 GNSS-disciplined PTP GM）优先进入下一轮设计，B（PPS+label fanout）作为备选/独立验证路径，C（NTP/software）仅降级；ADR 状态 PROPOSED / NOT DECIDED。新增 TIME-022..032 测试合同。GM 采购型号、价格/交期、F9P 实际输出、Orin PHC/交换机、MID-360 失锁行为、Color H01R1 电气与曝光同步、Lite3 本体时钟及误差预算均未验收；需要实物/授权，未完成。无代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续核对器件级接口后修订 doc/Navigation/16 §11–12。确认 Safran SecureSync 2400 主机内置 ETH0/ETH1 PTP（双端口、Master/Slave、IEEE 1588-2008、多个 profiles）与 1204-32 选件（单 SFP、PTP Ordinary Clock、Master-only、独立 1PPS BNC）是两套不同实现；30 ns（3σ）仅适用于 1204-32 crossover cable 条件，禁止外推到交换机网络。补齐 Microchip TimeProvider 4100 Release 2.2 的系列级平台接口摘要（8 Ethernet、2×1PPS/ToD、2×1PPS/10MHz、mini OCXO/Super OCXO/Rb 选项等），但完整 SKU/许可/选件仍需书面报价确认。进一步核对 ZED-F9P Integration Manual R16 §3.13：UBX-TIM-TP 是 next-pulse 标签，建议 TIM-TP 与 TIMEPULSE 都为 1Hz；T1 后消息标记 T2，NAV-PVT 可能对应上一历元，禁止按串口批次/接收时刻配对；未锁定时 1Hz 脉冲可能仍输出，但 TOW 对齐仅在 GPS time locked 时维持。明确 pulse edge、week/TOW、timeBase、validity、receiver generation 和校准延迟的关联键；新增 TIME-033..036（next-pulse/off-by-one、unlocked pulse、SecureSync 实现区分、完整订货编码审计）。ADR 仍 PROPOSED / NOT DECIDED；无设备、代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续审计 PTP 网络交换设备与 NIC 兼容性，扩展 doc/Navigation/16 §13–14。核对 Cisco IE3x00/IE3400/IE3500/IE9300 官方 PTP 限制：multicast-only；BC only two-step；TC 将 one-step Sync 转为 two-step；Default Profile 使用 delay_request，Power Profile 使用 peer_delay 并要求特定 Announce TLV；QinQ 不支持；IE9300/IE3500 的 BC/TC per-hop 数值仅作平台参考，SFP/拓扑/配置会改变精度。核对 Microchip LAN9668/EVB-LAN9668：支持 BC/TC/Master/Slave、PHY hardware timestamp 与 1PPS/DPLL，但 EVB 是开发评估板，不是量产采购定案。新增 TIME-037..040，要求先从 MID-360 实际报文确认 multicast/unicast、delay mechanism、one/two-step、VLAN，再判断 Cisco Default Profile 或 LAN9668 台架兼容性。当前不批准交换机采购；Orin 实际 NIC PHC、MID-360 报文、交换机端到端误差和路径切换均需实物/授权，未完成。无代码、接线、构建、测试、仿真或实机验证。
- 本轮增量（2026-11-25）：继续审计 See3CAM_50CUG 彩色目标 SKU 与 Jetson AGX Orin PTP。e-con 官方产品页已明确列出预选 Color SKU See3CAM_50CUG_CXXCC_BX_H01R1、外部 Trigger、6-pin GPIO 和 Color Datasheet/Getting Started/Extension Unit SDK 文档入口；但本轮可实际读取的完整电气手册是单色 50CUGM Rev1.1（H02R1），其中 Trigger/Strobe 电气数值仅可作为同系列参考，禁止迁移到 Color H01R1。官方产品页说明 software-trigger 模式下相机等待 HID 命令且不会持续 stream，故不能将其当作连续双目硬触发同步。NVIDIA AGX Orin Developer Kit 32GB 的官方论坛实测展示 hardware TX/RX timestamp 与 PHC 0；平台指南确认 P3737 carrier 有 MGBE 端口，自定义载板仍须单独核验；HTE 文档提供部分 AON GPIO/LIC IRQ 硬件时间戳能力，可列为 Strobe 回采候选。更新 doc/Navigation/15 §12–13，新增 TIME-017..021。方案 A 获得平台可行性证据但未在本项目目标板验收；Color H01R1 电气/连续触发、目标载板 PHC/HTE、PTP servo/偏差仍需正式手册/实物验证；无代码、接线、构建、仿真或硬件测试。
- 本轮新增（2026-11-25）：建立 GLONASS CDMA ICD 官方受控版本来源链。Roscosmos Order No.324 指定 RKS 保存并官方发布 FDMA L1/L2 Edition 5.1 与 CDMA L1/L2/L3 Edition 1.0 受控版本；GLONASS-SVO EVI 公开目录列出四份 2016 CDMA Edition 1.0 文档，GPS World/UNOOSA 可交叉追溯其历史 RKS 原始 URL。但 RKS PDF 直连本轮超时/不可访问，尚无受控原件、修订/签章/哈希回读，因此状态为 PUBLIC_CATALOG_LISTED / OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED；continuous UTC 新字段仍 UNSPECIFIED_IN_VERIFIED_CONTROLLED_ICD。新增 doc/Navigation/14 §4.19.9 与官方受控文件获取门禁；本轮进一步识别公开材料年份差异：GPS World 2016-12 报道称 RKS 发布的是 draft versions，GLONASS-SVO EVI 目录将四份文件列为 Edition 1.0/2016，而 UNOOSA/ICG 2019 状态表记录 ICD 1.0 (2017)；Roscosmos Order No.324 确认 Edition 1.0 受控版本由 RKS 管理但未给出批准日期。故 2016 暂为历史草案公开年份、2017 为 ICG 状态表记录年份，二者关系未由受控原件证明；四份 RKS 历史 URL 本轮均无法通过 Web 访问层打开，不代表文件已删除。新增 doc/Navigation/14 §4.19.10，保持 OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，不推断新版/批准日期；未修改代码、未实现/运行测试、未进行硬件验证。
- 本轮新增（2026-11-25）：完成全系统传感器时钟域与时间同步首轮审计，新增 doc/Navigation/15。明确 GPST、PTP/gPTP/PHC、CLOCK_REALTIME、CLOCK_MONOTONIC、ROS Time、MID-360 三类 time_type、相机曝光/USB 接收时间和本体控制器时钟必须分域管理；提出 source→target 分段映射、uncertainty、mapping_generation 与 LOCKED/HOLDOVER/DEGRADED/LOST/INVALID 状态合同。核对 MID-360 官方协议：time_type 0/1/2、time_interval、首点 timestamp、PTP 优先级、PTP/GPS 同时可用时优先 PTP、time_offset=t0−t1 诊断字段；核对 See3CAM_50CUG 官方产品页，确认 Global Shutter/USB3.2/外部 trigger/GPIO，但连续双机触发的 sensor exposure 语义、电气参数和 UVC timestamp 仍未验证。定义方案 A（GNSS-disciplined PTP GM）/B（PPS+time-label fanout）/C（NTP/software 降级）及 TIME-001..016 测试合同。Jetson NIC/PHC、相机具体硬件/固件/trigger、F9P 实物输出、本体时钟均需实物/供应商证据；无代码/构建/测试/仿真/实机验证。


- 本轮增量（2026-11-25）：新增 MID-360 原始 UDP payload parser（scripts/livox_mid360_udp_parser.py）及独立单元测试（scripts/tests/test_livox_mid360_udp_parser.py），按 Livox 官方 MID-360 protocol v1.4.12 固定 36-byte header、小端序、time_type 0/1/2、data_type 0–3 sample layout、100 ns time_interval 单位与 CRC-32/ISO-HDLC 覆盖范围 timestamp+data；严格拒绝版本/长度/点数/类型/数据区长度/CRC 错误。测试向量全部为 synthetic，不是设备 golden capture。更新 doc/Navigation/09 §11、Navigation README 索引及 P2 workflow push/PR path、py_compile、unittest。当前没有实现 PCAP/PCAPNG 解析，没有真实 MID-360 pcap、固件行为、CRC 字段或 Orin capture 验证；必须保留该证据边界。后续先本地/CI 运行纯 Python 单测，再实现 PCAP 容器读取与真实抓包关联；仍仅在 nav 分支。

---

## 0. TaskPlan 管理规则（必须遵守）

1. **根目录 `TaskPlan.md` 是项目唯一进度真源。** 所有任务状态、阶段进度、完成证据、阻塞项、决策变更、测试结果和下一步动作必须写入本文件。
2. 其他文档只保存详细设计、接口说明、ADR、测试报告和稳定参考资料；不得只更新其他文档或对话而不回写本文件。
3. 每次推进必须更新本文件中的：当前阶段、变更任务状态、完成证据、Git commit SHA、测试/验证方式、风险/未决项、下一步动作。
4. 文档/设计完成不等于代码实现；仿真通过不等于真实机器狗通过；只有证据足够才标记任务完成。
5. **导航模块专项分支纪律（用户明确要求）：完整导航模块的研究、文档、代码、测试、CI 和相关决策只在 `nav` 分支进行。专项完成并通过 N9 验收前，不得将专项中间成果合并/复制到 `main`，不得在 `main` 上继续本专项。完成后先汇总差异、审查风险、形成回归证据和合并方案，再回到 `main`；是否合并以专项验收结论和用户既定主线治理规则执行。** 其他非导航专项仍按各自约定执行。
6. 状态标记：`[ ]` 未开始；`[~]` 实施中/部分完成；`[x]` 已完成且有证据；`[!]` 阻塞或风险。
7. 本文件超过约 30 KB 时按主题拆成 `TaskPlan_Part-*.md`。**拆分后仍必须把所有进度状态保留在本根文件**；分册只放详细设计，不放需要维护的重复进度清单。
8. 未知传感器参数、供电电流、质量、时延、速度、协方差和准确度一律标“待确认/待测”，不猜测、不照抄示例参数。

## 1. 项目目标、硬件基线与系统决策

### 1.1 完整导航模块目标
使用四足机器狗 + 3D LiDAR + 两台普通 RGB 相机（被动双目）+ RTK GNSS，结合机器人 IMU、经验证的本体状态估计和必要的外部定位/感知组件，构建从任务目标到安全运动执行反馈的完整导航闭环。Nav2 是候选导航框架/子系统，不是完整导航模块本身。

完整范围至少包括：任务/航点/区域管理；设备驱动、时间同步和标定；腿式 odometry/LIO/VIO/GNSS/SLAM 与融合定位；动态环境感知和目标跟踪；2D/3D/语义/拓扑/高程地图；地形可通行性与四足约束；全局路线、全局路径、局部轨迹和动态避障；Nav2 任务/规划/控制/Costmap/恢复；四足步态和厂商 SDK 适配；命令仲裁、watchdog、Collision Monitor 与独立急停；ROS 2 runtime、Jetson 部署、可观测性、数据记录和分层验收。

导航模块必须同时闭合“感知/定位→环境表达→规划决策”和“命令→安全仲裁→平台执行→真实反馈”两条链路。不得以 Nav2 action 成功、cmd_vel 已发布或仿真通过替代真实执行反馈与安全验收。

### 1.2 技术预选 BOM（未采购、待供应商确认）
- **本体：** DEEP Robotics Lite3 Venture；公开标称载荷 4.5 kg，具备外部 Ethernet 和 24V/12V/5V 扩展供电，但各路持续/峰值电流、安装 CAD、质心限制均待书面确认。
- **LiDAR：** Livox MID-360，3D、Ethernet/PointCloud2，主要几何避障传感器。
- **双目：** 2 × e-con Systems See3CAM_50CUG_CXXCC_BX_H01R1 Color（无镜头），配两只同型号匹配广角 C-mount 镜头和共同硬件 trigger。
- **RTK：** ArduSimple simpleRTK2B Budget / u-blox ZED-F9P + ANN-MB 天线；需要 NTRIP 或自建基站。
- **计算：** NVIDIA Jetson AGX Orin Developer Kit（64GB 开发配置）；另需工业 Ethernet switch、相机触发分配、电源/DC-DC/保险和定制安装板。
- **载荷预算：** 内部目标外设总质量 ≤3.6 kg（不是厂商认证上装值）。已核实设备小计约 1.330 kg；若采用两只 CIL530 镜头，候选小计约 1.664 kg，仍未包含相机本体与全部附件。已知设备端功率估算约 22.8–69.4 W，转换损耗/启动峰值待测；禁止未经厂商确认直接用 Lite3 24V 给 AGX 供电。
- 详细规格/风险/供电图见 [TaskPlan Part 1](TaskPlan_Part-01_ArchitectureAndHardware.md)、[ADR-0002](docs/decisions/ADR-0002-hardware-platform.md) 和 [power/mass budget](docs/implementation/power_mass_budget.md)。

### 1.3 软件版本策略
- 首轮按云深处公开方案复现 Ubuntu 22.04 + JetPack 6.1 + ROS 2 Humble。
- Orin 长期目标为 Ubuntu 24.04 + ROS 2 Jazzy；AGX Orin Developer Kit 使用 JetPack 7.2.1 base ISO 后按 NVIDIA 指引升级至 7.2.2。
- ROS 2 Lyrical（Ubuntu 26.04）待 Orin BSP/驱动支持成熟后再评估。
- 自研包保持 Humble/Jazzy 可移植；Lite3 厂商 SDK 与 Nav2 标准消息层隔离，不默认让 Foxy 与 Jazzy DDS 节点共享 domain。

### 1.4 系统分工与定位边界
- **定位：** 厂商可信腿式 odometry 若存在并通过时间/坐标/covariance 验证，优先作为 local odom；否则第一备用评估 Point-LIO + MID-360 内置 IMU。FAST-LIO2 为对照，Stereo VIO/FAST-LIVO2 后续评估。禁止用 IMU-only 积分伪造位置。
- **全局：** RTK 经 navsat_transform 和 quality gate 提供 map 位置约束；单天线 GNSS 静止时不能提供机身 yaw。
- **障碍物：** MID-360 为主几何源；双目深度云为补充观测；RGB 语义负责类别/跟踪，不替代几何测距。两路 observation source 保持独立。
- **Nav2：** Global/Local Costmap、Planner、Controller、BT、Velocity Smoother、Collision Monitor，再经 Lite3 安全 command adapter 和厂商步态控制器。
- **四足限制：** 2D costmap 不能替代落足点规划、坡度/台阶/沟坎/悬崖的 traversability。Collision Monitor 是软件防护，不是安全认证急停。
- **重要 Lite3 Gate：** 新版 sdk_deploy 的 DRDDS /IMU_DATA、/JOINTS_DATA 和 RobotStatus 不等于 nav_msgs/Odometry。正式 legged odometry、motion-host/AGX-host 分工及跨 Foxy/Jazzy 数据路径仍待厂商确认。见 [ADR-0003](docs/decisions/ADR-0003-lite3-ros-integration.md)、[vendor SDK assessment](docs/implementation/lite3_vendor_sdk_integration_assessment.md) 和 [supplier matrix](docs/interfaces/lite3_vendor_confirmation_matrix.md)。

---

## 2. 阶段任务清单（所有状态只在本节维护）

详细技术方案和实施说明见：
- [TaskPlan_Part-01：系统架构与硬件设计](TaskPlan_Part-01_ArchitectureAndHardware.md)
- [TaskPlan_Part-02：测试、风险与参考资料](TaskPlan_Part-02_TestingAndGovernance.md)
- [ADR-0002：硬件平台选型](docs/decisions/ADR-0002-hardware-platform.md)
- [ADR-0003：Lite3 ROS 集成路径](docs/decisions/ADR-0003-lite3-ros-integration.md)
- [ADR-0004：本体 odometry 缺失时的 LIO/VIO 备用方案](docs/decisions/ADR-0004-local-odometry-fallback.md)
- [Odometry fallback strategy](docs/implementation/odometry_fallback_strategy.md)
- [Lite3 厂商 SDK 集成评估](docs/implementation/lite3_vendor_sdk_integration_assessment.md)
- [硬件接口确认清单](docs/interfaces/hardware_interface_checklist.md)
- [Lite3 Venture 供应商技术确认矩阵](docs/interfaces/lite3_vendor_confirmation_matrix.md)

### 导航模块专项深研计划 N0–N9（仅在 nav 分支执行）

> 本专项覆盖完整导航模块；Nav2 对应 N6，不再作为全部研究对象。详细目录和专题交付物见 [doc/Navigation/README.md](doc/Navigation/README.md)。

- [x] N0 研究基线与范围冻结：已创建 nav 分支；研究目标已纠正为完整导航模块；已建立总体目录、系统架构与数据流框架、术语基线、证据等级和首轮上游仓库/commit 锚点。完成证据见 doc/Navigation/README.md、00_system_architecture_and_scope.md、01_end_to_end_dataflow_and_interfaces.md、02_subsystem_inventory_and_evidence_register.md。此状态仅表示研究范围/治理基线冻结，不代表各子系统源码研究完成。
- [~] N1 端到端数据流与接口审计：已建立系统级 producer/consumer 清单与 ROS 2 Jazzy 消息/action 契约；完成 Nav2 bringup→BT→Planner/Controller→Smoother→Collision Monitor 主链源码审计。Costmap 输入链详见 `doc/Navigation/05_sensor_to_costmap_observation_audit.md`；Costmap current 到 Planner/Controller 的等待/超时消费闭环详见 `doc/Navigation/06_costmap_health_and_consumers_audit.md`（Planner 默认 1.0s，Controller 默认 0.30s；超时路径已源码核验）。本轮增加 MID-360→deskew→elevation/grid_map→traversability 的跨子系统接口审计，详见 `doc/Navigation/07_mid360_elevation_traversability_audit.md`：固定 Livox Driver 2、elevation_mapping_cupy ROS2 branch、grid_map Jazzy 与传统 traversability_estimation 参考版本；识别出 elevation_mapping_cupy 默认 XYZ 输入会丢弃 Livox per-point timestamp/tag/line，且整帧按 header stamp 查询一次 TF，因此必须先完成逐点时间补偿再输入；Jetson Orin + MID-360 FPS 下降 issue #137 仍 open，v2.2.0 RTX 4090 性能数据不能外推到 Orin。仍未完成项目实际 adapter、驱动/SDK/ARM64 构建、运行 QoS/频率/延迟、LIO/deskew、Lite3 执行反馈与实机验证；当前证据为 E1/E2 上游资料/源码，不是项目运行证据。 本轮新增 `doc/Navigation/08_point_lio_fast_lio2_audit.md`：固定审计 CTU Point-LIO ROS2 fork 与 HKU FAST-LIO2 官方实现。Point-LIO ROS2 fork 已接入 Livox CustomMsg/逐点 offset_time，并按点时间推进状态、将点投影到 world；但 body cloud 不是 deskewed，world cloud 输出丢失逐点时间；`time_lag_imu_to_lidar` 疑似仅用于回退检查而未作用于同步消费端，且 parser 未显式读取 CustomMsg.timebase。FAST-LIO2 官方代码有 IMU 前向传播+反向 scan-end deskew，但官方仓库仍为 ROS1/catkin，不能直接用于 Jazzy。两者 LICENSE 文件均 GPL-2.0、package.xml 均写 BSD，许可证声明冲突，已列为冻结依赖前阻断 Gate。CTU fork 还依赖 MRS libs，仓库 CI 未证明 Jazzy/ARM64。仍未完成项目 adapter、构建、bag A/B、Orin soak、Lite3 执行反馈与实机验证；当前证据为 E1/E2 上游资料/源码，不是项目运行证据。 本轮新增 `doc/Navigation/09_mid360_timestamp_and_point_lio_integration_audit.md`：固定 Livox Driver 2 commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf`，确认 ROS2 Driver 生成 CustomMsg 时 `header.stamp` 与 `timebase` 均来自 `pkg.base_time`，每点 `offset_time` 是相对首点的纳秒偏移，因此 `header.stamp + offset_time` 可重建点时间；PointXYZRTLT PointCloud2 的 timestamp 则是每点绝对时间，格式间不可混用。进一步定位 Point-LIO `time_lag_imu_to_lidar`：修正时间用于 last_timestamp_imu gate，但队列保存原始 IMU 消息，sync/integration 仍消费原始 header stamp，形成 gate 与积分时间轴不一致。MRS Point-LIO Core `ef9de2a55b43e492aec6e20bcab113973b9390a2` 是 ament metapackage，但 gitman 对 Point-LIO、Estimator Plugin、Livox Driver 使用浮动 ros2 branch；workflow 委托外部 reusable workflow；已追踪到 `ctumrs/ros_jazzy:latest` 容器中的 AMD64/ARM64 jobs，Point-LIO 固定 commit `e7ff034...` 与 Estimator Plugin `b43af573...` 的两架构 Actions build 均成功，MRS core 较早 commit `0f3e329...` 的两架构 build 也成功；当前 core HEAD `ef9de2a...` 尚无同 SHA CI 证据，ARM64 CI 不等于 Jetson Orin 硬件验证。明确 Driver `xfer_format=1` 才对应 Point-LIO CustomMsg 输入。仍未取得实际 MID-360/IMU bag，未运行时间同步单测、Jazzy/ARM64 构建、Orin 测试或实机验证；当前为 E1/E2 上游证据。 本轮追加 CI 核验：Point-LIO run `24843451862`、Estimator Plugin run `21216131865` 均在 AMD64/ARM64 jobs 成功；MRS core run `33400579110` 的 AMD64/ARM64 成功对应较早 SHA `0f3e329...`，不是当前 core HEAD。已将“Jazzy/ARM64 matrix 未证实”修正为“上游有明确 Jazzy AMD64/ARM64 成功证据，但当前 core HEAD 和 Orin 实机仍待验证”。详见 09 §6.1。
- [~] N1 本轮追加 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md`：固定审计 Point-LIO `e7ff034...`、MRS Estimator Plugin `b43af573...`、MRS UAV State Estimators `1ccd728...`、MRS UAV Managers `75d897...` 与 robot_localization Jazzy `fea7fc3...`。源码显示 Point-LIO 算法核心只通过 `mrs_lib` 使用 Node/ParamLoader/pub-sub/ThreadTimer/TF wrappers，原则上可用原生 rclcpp/tf2_ros 去 MRS 化；MRS estimator plugin 是 UAV StateGeneric plugin，订阅 MRS Hardware API 姿态/角速度并加载 lateral/altitude/heading 子估计器，未见其把 Point-LIO Odometry 接入状态输出，因此不是四足项目必需依赖。Point-LIO `publish_odometry()` 未写 pose/twist covariance；进一步确认默认 `use_imu_as_input=true` 时内部使用 24 维 `kf_input`，IKFoM 提供 `get_P()` 但 publisher 未导出，不能误判为算法没有 covariance；状态字段顺序显示位置/姿态在前 6 个误差维度、速度候选索引为 12–14，精确 SO(3) tangent/误差 reset 映射待单测。默认 IMU-input 分支 `set_odomtwist()` 不赋值 angular twist；输出 frame 为 `uav_name/point_lio_world` 与 `uav_name/point_lio_body`，TF 默认关闭，child frame 不能直接视为 Lite3 `base_link`。robot_localization Jazzy EKF 对小于 `1e-9` 的 measurement covariance 对角元素作下限处理，因此全零 covariance 可能造成过度信任；`sensor_timeout` 不是传感器健康/RTK质量门控，lagged data 可通过 `smooth_lagged_data/history_length` 回滚重放。navsat_transform 仅排除 `STATUS_NO_FIX` 与 NaN，直接复制 NavSatFix covariance，不能区分接收机 RTK FIX/FLOAT 或 covariance_type unknown；须由现有 `robodog_gnss_quality` 核心与后续 ROS adapter 在 navsat_transform 前执行质量/协方差 Gate。双 EKF `odom`/`map` 分工保留为候选，必须避免同一 MID-360 IMU 被 LIO 与 EKF 当作独立信息重复融合，并确保 TF 唯一权威。以上仅 E1/E2 上游源码证据，未在本项目构建、bag 回放或硬件运行。
- [x] N1 本轮继续补齐定位健康与时间异常接口审计（追加至 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §12–15）：固定 CTU Point-LIO `e7ff034...`，确认 `is_initialized_` 只是一次性初始化标志，没有 tracking health/validity 状态机、持续 freshness/退化诊断或失效协方差门控；LiDAR/IMU 时间回退回调只记录并 return，未实际清空队列；`flg_reset` 在固定源码中仅初始化/读取、未发现置位点，IMU reset 仅重置 IMU 初始化统计，不重置 ESEKF/map/TF/时间 epoch。固定 robot_localization Jazzy `fea7fc3...`，确认每 topic 旧时间戳被拒绝、重复 stamp 可进入队列，跨 topic lag 才走 history revert/replay；history 不足时 `revertTo()` 返回 false 后处理循环仍继续，`sensor_timeout` 只触发预测而不使输出失效；`reset_on_time_jump` 仅声明且 callback 分支被注释，不能依赖其自动处理时钟回退。核对现有 `robodog_gnss_quality`，确认已有 fail-closed gate 与四路 UBX 精确 iTOW bounded joiner，但仍无 ROS adapter/time mapper/diagnostics/NavSatFix publisher；后续在现有 core 上补 adapter，不重复造核心。仅 E1/E2 固定上游源码与本仓库代码静态证据，未做本项目新增构建、bag 或硬件运行。
- [~] N1 本轮新增定位有效性到 Nav2 消费端故障传播审计（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §19）：固定 Navigation2 Jazzy `c704655...`，确认 `Costmap2DROS::updateMap()` 在 `getRobotPose()` 失败时仅跳过本周期地图更新，并不显式将 `LayeredCostmap::isCurrent()` 置 false；因此 Costmap plugin current 与定位 TF validity 是两个独立 Gate。Planner 在默认 TF 起点获取失败时以 TF_ERROR 终止规划；Controller 获取 pose 失败时以 TF_ERROR 发布零速度并终止 FollowPath，但零速度不等于 Lite3 已停车。Nav2 原生接口不消费 Point-LIO health、EKF measurement age/covariance、GNSS generation 或 estimator epoch，需项目级 navigation health supervisor/reset coordinator 显式管理。新增故障传播矩阵及 INITIALIZING/RESETTING、NOMINAL、DEGRADED、POSE_INVALID/MAP_INVALID、STOP_REQUESTED、RECOVERY 状态合同；不预设时间阈值。`robodog_gnss_quality` 的 `UNSPECIFIED` license 与示例 maintainer 邮箱已通过 `main`/`nav`/共同基点文件 Blob 对比确认为 main 基线遗留（非 nav 分支引入）；仍须用户/项目治理确认后才可 ROS 化发布，本专项不擅自修改。仅固定上游源码 E2 与本项目静态核验，无新增构建、bag、仿真、HIL 或实机验证。\n- [~] N1 本轮继续审计现有 `robodog_gnss_quality` 核心及测试（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §20）：确认 `RtkQualityGate` 已实现 fail-closed RTK Fixed、host monotonic freshness、source epoch 单调性、坐标/covariance/水平垂直不确定度/3D jump gate 和恢复滞回；`UbxFourMessageEpochJoiner` 已实现四路 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS 精确 iTOW 配对、有界缓存、receive-skew/stale/late/conflict/duplicate/显式 generation reset，且 NED covariance→ENU 的 Down cross-term 变号已实现。静态枚举已有 30 个 quality gate 测试与 17 个 joiner 测试；本轮未重新运行。仍缺 GPS-week/receiver-time mapper、joiner+gate+global EKF 的原子 reset coordinator、ROS diagnostics/quality status、NavSatFix 与 ACCEPTED epoch 原子关联、组合级 property/fuzz 与真实接收机时钟测试。未改包 metadata；`UNSPECIFIED` license 和占位 maintainer 仍需确认。仅本项目源码/测试静态证据，无新增测试运行或设备验证。\n- [~] N1 新增跨组件 Epoch/Reset Coordinator 设计合同（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §21）：明确区分 `estimator_epoch`、`local_odom_epoch`、`gnss_receiver_generation`、`map_epoch` 和 `reset_transaction_id`，定义各组件唯一 reset owner、GNSS-only/LIO/local EKF/global datum/ROS clock rewind 等触发事件的最小影响范围，以及 DETECTED→QUIESCING→INVALIDATING→DRAINING→RESETTING_COMPONENTS→REBASING→WARMING_UP→COMMITTING→COMMITTED/ABORTED_FAIL_CLOSED 事务流程。定义跨节点 generation fencing、旧数据拒绝、逻辑可见性原子提交、独立 local/global validity 与纯算法测试矩阵。明确当前为 E3 项目设计合同，非实现；未增加 ROS 依赖、未修改算法核心或 metadata，未进行 build/bag/HIL/实机验证。\n- [~] N1 新增逐事件 Epoch/Reset Transition Table 与 GNSS reset API 对照（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §22）：源码确认 `RtkQualityGate.reset()` 清除 recovery counter 与 jump reference；`UbxFourMessageEpochJoiner.reset()` 清除 pending/retired/epoch ordering 并要求显式 `begin_generation()`，但保留 lifetime eviction/rejection counters；`begin_generation()` 不验证 GPS week/reboot 证据。发现 Gate 可在 source_clock_id 改变时自行 reset，而 Joiner 对 clock ID 改变会拒绝并要求显式 generation，因此 coordinator/adapter 必须以 Joiner generation fence 为唯一入口，避免两组件 generation 分歧。新增 FIX→FLOAT、receiver reboot、week rollover、clock ambiguous、LIO lost/reset、local EKF reset、global datum change、ROS clock rewind、Costmap stale 的 precondition/epoch/reset order/ACK/failure 表；定义 GNSS 子事务 barrier→停 callback→joiner.reset→gate.reset→time mapper 重建→显式 begin_generation→exactly-once gate→NavSatFix/quality status 同 epoch 发布。仅静态源码核验和 E3 设计，无测试重跑/ROS 实现/硬件验证。\n- [~] N1 新增 GNSS core 工程化前置审计（`doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` §23）：确认现有包为 ament_python、默认仅 setuptools runtime、测试使用 unittest.TestCase 并由 setup.cfg 配置 pytest 收集；未发现 pyproject.toml/requirements.txt，Python 最低版本矩阵未声明。package.xml/setup.py 均为 `UNSPECIFIED` license，maintainer email 为 `maintainers@example.invalid`。现有结构可容纳 transport-independent coordinator，但正式实现/发布前需确认 SPDX license 与维护者元数据；本轮不擅自更改，不引入 ROS runtime dependencies，不创建代码。仅静态文件审计，无 colcon/pytest/unittest 运行。\n- [~] N1 为现有 GNSS core 补充 reset 语义回归测试（`test/test_quality_gate.py`、`test/test_ubx_epoch_joiner.py`）：新增 Gate 显式 reset 后恢复计数归零、旧 source timestamp/远距离位置按新 epoch 首样本处理；新增 Joiner reset 清空 pending/retired 但保留 lifetime eviction counter、显式 begin 新 generation 后拒绝旧 generation callback 且不污染新缓存。现有 Joiner reset 强制 begin_generation 的测试继续保留。本轮仅提交测试代码，尚未运行 pytest/colcon；需由 GNSS quality CI 的 Humble/Jazzy jobs 验证。\n- [~] N1 时间同步器件级 ADR 候选：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，形成方案 A/B/C 的误差链、接口、失锁/保持、冗余与采购门禁；已核对 TP4100 平台级接口、SecureSync 两套 PTP 实现、F9P TIM-TP next-pulse/失锁脉冲，以及 Cisco IE3x00 与 LAN9668 的 PTP switch 限制；新增 TIME-022..040。当前仅完成上游规格研究与 E3 设计，ADR 未批准、未形成采购 BOM；下一步获取 MID-360 实际 PTP 报文合同、Orin NIC PHC 与交换机 SKU/固件，再进行端到端台架误差/故障测试。
- [ ] N2 传感器驱动、时钟同步与标定：MID-360、双目、IMU、ZED-F9P、Lite3 遥测；驱动源码/协议、PTP/PPS/硬件触发、时钟域转换、外参/内参、数据记录与健康监测。
- [ ] N3 定位、状态估计、SLAM 与地图：腿式 odom、Point-LIO/FAST-LIO2、VIO、GNSS quality gate、robot_localization、SLAM、重定位、地图坐标注册和不确定度管理。
- [ ] N4 环境感知、地形表达与可通行性：点云/深度预处理、地面/障碍/动态目标/负障碍、elevation/grid_map、坡度/粗糙度/台阶/沟坎/落足风险。
- [ ] N5 任务管理、规划与动态避障：任务状态机/BT、拓扑路线、全局规划、局部轨迹优化、动态目标预测、恢复行为、四足运动学/步态约束。
- [ ] N6 Nav2 子系统源码级深研：固定 Jazzy tag/commit；追踪 NavigateToPose Action→BT Navigator→Blackboard/BT tick→Planner Server→Controller Server→速度输出→反馈/结果；研究 Costmap、Lifecycle、插件、Behavior、Smoother、Collision Monitor 和 Nav2 外围接口。
- [ ] N7 四足运动执行、安全和 ROS 2 运行时：Lite3 命令语义/能力边界、adapter、SDK 控制权、反馈、命令仲裁、watchdog、物理急停、DDS/QoS/Executor/Lifecycle、Jetson 资源和部署。
- [ ] N8 系统验证与架构收敛：单元/集成/仿真/真实 bag 回放/硬件只读台架/HIL/封闭场地分层；算法对照、量化指标、故障注入、ADR、部署拓扑与完整集成方案。
- [ ] N9 专项验收与回归：文档覆盖完整、源码/接口证据可追溯、风险和未决项闭环或显式保留、CI/测试可复现；输出 nav→main 差异审查和合并建议。N9 完成前不得将本专项合并回 main。

**N0 首轮已完成的文件基线：**
- [总体导航模块目录](doc/Navigation/README.md)
- [完整导航模块架构与边界](doc/Navigation/00_system_architecture_and_scope.md)
- [端到端数据流与接口审计框架](doc/Navigation/01_end_to_end_dataflow_and_interfaces.md)
- [Nav2 子系统目录](doc/Nav2/README.md)（原有 8 篇 Nav2 文档继续保留）

**N0 尚未完成：** 上游仓库/tag/commit 固定、术语表、组件/接口证据矩阵、源码级调用链、ROS 集成和运行验证。当前文档是研究框架，不得标记为系统深研完成。

### 阶段 A — 硬件基线与接口冻结（既有硬件 Gate；当前导航专项阶段见 N1）

- [x] A1. 完成本体和外置导航传感器技术预选：Lite3 Venture、MID-360、双 See3CAM_50CUG_CXXCC_BX_H01R1、simpleRTK2B/ZED-F9P、AGX Orin。
- [x] A2. 核对云深处 Lite3 Venture + AGX Orin + MID-360 官方扩展示例与初始软件版本。
- [ ] A3. 向云深处确认 Venture 当前 SKU、交付件、固件/SDK、安装 CAD、外设接口持续/峰值电流、载荷与重心限制。
- [~] A4. 已建立初步供电/质量预算：已核实器件 1.330 kg；若采用 CIL530 双镜头，候选小计约 1.664 kg，余 1.936 kg 供相机本体和附件。两台相机本体、交换机、触发板、支架/线束、DC/DC 尚未称重/测功；Lite3 各路电源额定仍待书面确认。
- [~] A5. 已核对 MID-360 公开规格，并锁定驱动候选 livox_ros_driver2 v1.2.6 commit 13eb05e4e6dd7a765b934d0c5fd6236676a57b49、Livox-SDK2 release v1.3.1 commit f5d9375f84efe2b15bc0a052d3e18482ed13adf4（GCC 13 使用 -include cstdint）；实际设备 revision、SDK/driver ARM64 构建、线束与网络参数仍待确认。
- [~] A6. 已锁定 See3CAM 彩色无镜头 SKU；新增 6mm C-Mount 镜头候选 CIL530、120mm 双目基线和 5MP@20fps 初始测试配置。镜头暗角/MTF、GPIO 电气时序、双机曝光同步与 Jetson USB 带宽待样品验证。
- [~] A7. 已核对 simpleRTK2B Budget / ZED-F9P 当前 SKU 与最高 10Hz RTK 输出；板卡不含天线，目标场地及 NTRIP/自建基站尚未确定。
- [~] A8. 已审计 current sdk_deploy 公共 RobotStatus：包含 base_rpy/base_angular_velocity、joint/status/timeout/freshness，但不含 base xyz/linear velocity/covariance；不能据此发布 Odometry。Motion SDK 可读 IMU/12 joints/contact force；lite3_transfer 启动可能获取 SDK 控制权，实机 bring-up 前必须有厂商 SOP。见 [公开 SDK 字段与安全审计](docs/implementation/lite3_public_sdk_field_audit.md)。
- [~] A9. 已形成候选 Topic/TF 与命令安全链设计；真实 frame_id、时间同步误差、运动学和 USB/Ethernet/电源布局待硬件资料确认后冻结。
- [~] A10. 已建立定位、感知、端到端时延、停车距离、Nav2 路径跟踪、RTK 降级、地形和长时运行的指标定义与测量方法；最终数值阈值待 Lite3 实际速度/制动能力、部署场地和风险等级确定。见 [验收指标框架](docs/testing/acceptance_metrics_and_scenarios.md)。
- [~] A11. 已核实 ROS 发行版与 Jetson 组合：首轮复现厂商 Humble 栈，同时评估 AGX Orin DevKit JetPack 7.2.1 ISO base → 7.2.2 apt upgrade / Ubuntu 24.04 / Jazzy；ROS Lyrical（Ubuntu 26.04）暂不纳入当前 Orin 正式基线。完成实际兼容性矩阵后冻结版本；采购前风险评审作为后续 A12。
- [ ] A12. 完成采购前风险评审；无供电/载荷/接口重大风险后批准采购与进入阶段 B。
- [ ] A13. 向云深处确认当前 Venture 固件/SDK 的推荐 ROS 路径、motion host / AGX Orin host 分工、正式 legged odometry/body velocity（含时间戳/frame/covariance）、contact force 语义、SDK_MODE 是否获取控制权及物理急停/驱动禁能方案；问题扩展至供应商矩阵 V-32。

**阶段 A 准入：** 厂商接口、电源、质量、安装和软件兼容均有资料或测量支持；形成 BOM、CAD、网络/电源拓扑和验收阈值。

### 阶段 B — 驱动、时间同步和标定

- [x] B0. 已建立 robodog_lite3_bridge ROS 2 Python 包骨架，包含隔离在 /mock/lite3 namespace 和 mock_* frames 的合成状态发布、只读 topic 新鲜度诊断和 pytest 单元测试；GitHub Actions 在 Humble/Jammy 与 Jazzy/Noble 均成功构建，每个发行版 6/6 测试通过。未接入真实 Lite3 SDK，不发布运动命令。
- [ ] B1. 建立厂商兼容性矩阵：Legacy Lite3_ROS Foxy、Current sdk_deploy/Foxy motion-host、AGX Orin JetPack 6.1/Humble 参考环境，以及 JetPack 7.2.2/Ubuntu 24.04/Jazzy 项目环境；禁止默认使用跨发行版 DDS。
- [ ] B2. 依据 A13 厂商答复选择 SDK 路线；先只读读取厂商 IMU/joint/status 和所有可用 odometry；禁止启动运动状态或发布关节命令。
- [~] B3. 已实现 transport-agnostic envelope/sequence 基础校验，并新增只读 contact_state 消息类型；IMU/contact_state/base_odometry 等空间消息必须带 frame_id；ROS 3x3/6x6 covariance 已增加矩阵对称性与 PSD 结构校验，新增 5 项边界测试，Humble/Jammy 与 Jazzy/Noble CI run 45377526595 均通过。仍未实现编码器、UDP/TCP socket、vendor mapping 或 real gateway。
- [x] B4. 已在 Ubuntu 24.04 + ROS 2 Jazzy x86_64 完成 Livox SDK2 v1.3.1 与 livox_ros_driver2 v1.2.6 的构建/安装；CI run 45337301420 成功。仅为 x86_64 编译证据，Orin aarch64、真实 MID-360 设备发现/数据采集、PTP 和 60 分钟稳定性仍未验收。CustomMsg/timebase/offset_time ns 语义已源码核验。
- [ ] B5. 接入左右 UVC 相机和 GPIO 硬件触发，验证双路 USB3 带宽。
- [~] B6. 已完成 ZED-F9P ROS 2 驱动候选审查并固定 `aussierobots/ublox_dgnss` 0.7.6 commit `9d4f5addbc72d092c57dde99b20712258e96e81e`（Apache-2.0）；`rtcm_msgs` 1.1.6 源码依赖固定 commit `8d27ab5f4d4a581e1bb9c87d572994c25197f6d4`（BSD-3-Clause）。Humble/Jammy 和 Jazzy/Noble 两套 CI [run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856) 均完整 success：7 个包 colcon build/install 完成，UBXNavPVT/HPPosLLH/COV 所需 iTOW 和质量字段检查通过。评估文档记录 header stamp=主机 USB 收包时间、不可直接信任上游 NavSatFix converter 的跨 topic 状态/协方差匹配。**真实 ZED-F9P USB/固件/UBX输出、NTRIP/RTK Fixed/PPS 和 qualified NavSatFix ROS adapter 尚未接入，B6 仍为部分完成。**
- [ ] B7. 建立 URDF/TF，完成相机内外参、双目基线、LiDAR/GNSS 外参。
- [ ] B8. 测量 PTP/GPS/相机触发/UDP 的同步误差、时延和抖动。
- [ ] B9. 录制完整 rosbag2，建立回放和 diagnostics。
- [ ] B10. 所有 topic、frame_id、QoS、频率、数据年龄和 TF 检查通过。
- [~] B11. Point-LIO P0/P1 与 P3a ARM64 build 已通过；UrbanLoco `HK-Data20190117_0.db3` 仅完成 rosbag2/topic/318 条 INSPVAX CDR 诊断，来源不明，不能代替指定 ROS1 原始 bag。UrbanLoco P2 replay/evo 仍被 provenance gate 阻塞（CI [45394849538](https://github.com/rexyll/robdog_nav2/actions/runs/45394849538) success），但不再作为整个项目唯一数据入口；并行替代基准转入 B13。
- [~] B12. MID-360 rosbag 时间审计 CLI 已完成：读取 CustomMsg.timebase/header.stamp/逐点 offset_time 与 IMU header.stamp，统计频率、非单调时间、offset 分布和 LiDAR-IMU 最近样本差；CLI 阈值现在拒绝负数、NaN 与 ±Inf，并在打开 rosbag 前失败退出，0 与未指定阈值保持合法；新增 8 项参数/helper 和 CLI 前置校验测试，Python compile、CLI --help、21/21 项测试 CI [run 45384314282](https://github.com/rexyll/robdog_nav2/actions/runs/45384314282) success。代码提交：b2e44f7d5eb23f886f569e49a506fee22f742522、e3403fd8746c808e4b956f8da0b64256b242af62、afe8207d3f0310326e0736d1cec17e9e46b0072f、4b2e089f7206a639b8dadf7f150200d58bff1a6c。真实 MID-360 rosbag 尚未采集/审计，最近邻消息差不是 PTP 同步精度证明。
- [~] B13. Dynamic03 原始 bag 官方 SHA256、结构 audit、真实 ROS1→ROS2 转换和 ros2 bag info 均通过；输出 59,749 条 CDR 消息，LiDAR 2,846、IMU 56,903，类型/计数正确。原始 GT 4,269 行有 1,675 duplicate + 728 backwards timestamp；pose-run candidate 2,594 行虽通过 TUM parser，但非权威。新线索：原始 GT 行数恰与 /mavros/global_position/raw/fix 4,269 条消息相同；M3DGR Dynamic 场景 GT 类型为 RTK/Mocap、平台 RTK 标称 15Hz，但逐行对应和 RTK/Mocap 类型未证实。来源关联审计待本地执行，evo 阻塞。详情见 [替代数据集策略 §6](docs/datasets/alternative_dataset_strategy.md)。
- [~] B14. Dynamic03 真实 bag 已完成只读审计、ROS1→ROS2 Livox 转换和 ros2 bag info；未执行 Point-LIO replay。GT/raw-fix 4,269 条逐行时间差全部 <1ms，诊断 SE(3) RMSE 0.044mm，强烈支持同源但非独立精度验证。raw-fix status=0 仅普通 STATUS_FIX，covariance_type=1 approximate；receiver_lla 无有效 covariance 元数据。receiver_pvt 全量 2,845 条：valid_fix 仅865（30.4%），diff_soln=false 及 carr_soln=0 均为 100%；h_acc 中位31.381m/P95 224.992m，v_acc 中位32.408m/P95 327.376m，排除其作为 RTK Fixed 真值。新增 raw GNSS topic/观测审计（commit 08051e3），文档记录质量结论（commit 1d1ae96）；CI 尚待验证。下一步审查 range_meas 载波相位/LLI/CN0、ephemeris/PPS/RTCM 及 raw-fix MAVLink 物理来源。GT Gate 仍阻塞，不运行/宣称 APE/RPE 精度验收通过。

### 阶段 C — 状态估计与 RTK 全局定位

- [ ] C1. 核实当前 sdk_deploy 是否提供可信 legged odometry/body velocity；若只提供 IMU/joint/status，启动 Point-LIO + MID-360 内置 IMU 备用 POC；不得用 IMU-only 积分冒充可信位置。
- [ ] C2. 标定 MID-360 LiDAR/内置 IMU 外参、设备时间戳/PTP 和每点 offset_time；验证 Point-LIO 所需点云与 IMU 同步。
- [ ] C3. 比较 vendor legged odom（若有）与 Point-LIO 的位置/航向误差、漂移、更新频率、延迟和资源开销；选定唯一主要 local odom 来源。
- [ ] C4. 将通过验收的 local odom 表达为 `odom→base_link`；仅在有额外独立观测且 covariance 合理时再配置 local EKF，避免重复融合同一 IMU/LIO 信息。
- [ ] C5. 配置 navsat_transform（ENU/UTM、datum、yaw offset、磁偏角、GNSS 天线杆臂）。
- [~] C6. 已实现 `robodog_gnss_quality` RTK Fixed 质量门控、NAV-PVT flags 解码、四路原始 UBX 精确历元组装函数 `build_observation_from_ubx_epochs()` 和 `UbxFourMessageEpochJoiner` 有界缓存器。严格要求 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS 的 iTOW 完全相等、四路 host monotonic receive skew 在配置范围、PVT/STATUS 质量字段一致、HPPOSLLH 无 invalid flags、NAV-COV `pos_cor_valid=true`；完整 NED covariance 转 ENU（包括 Down 轴相关交叉项符号）。缓存器按 iTOW + 单一 source_clock_id 汇合，提供 LRU 容量、pending-age 淘汰、receive-watermark/最大乱序窗口、重复冲突检测和 bounded retired tombstone，禁止被淘汰/过期/迟到历元重新拼接；receiver generation 变化需显式 begin_generation，reset 后不自动接受新时钟域。最新 GNSS CI [run 45389178931](https://github.com/rexyll/robdog_nav2/actions/runs/45389178931) 在 Humble/Jammy、Jazzy/Noble 各 73/73 passed。u-blox 驱动跨发行版 7 包 build/install/接口验证 [run 45388253243](https://github.com/rexyll/robdog_nav2/actions/runs/45388253243) success。**仍缺 ROS subscription adapter 将实际 ROS 消息映射进四类 record、receiver GPS week/boot-generation 检测与 source-time mapper、实际接收机数据、qualified NavSatFix 发布、navsat_transform/global EKF 接线；C6 保持部分完成。**
- [ ] C7. 测试 Fixed/Float/Single、遮挡、多路径、断改正和恢复。
- [ ] C8. 测试静止、直行、转弯、横移（若支持）、步态切换和机身振动。
- [ ] C9. 完成 GNSS 降级、超时、跳变剔除和恢复策略。

### 阶段 D — LiDAR/双目障碍物感知

- [ ] D1. 完成 MID-360 点云 deskew、自体过滤、地面分割和障碍物提取。
- [ ] D2. 完成双目硬同步、rectification、disparity、depth 和 PointCloud2。
- [ ] D3. 完成深度置信度/无效视差/范围/高度过滤。
- [ ] D4. 关联 RGB 语义检测与三维几何，形成动态目标跟踪。
- [ ] D5. 绘制 LiDAR 与相机盲区覆盖图，确定互补范围。
- [ ] D6. 测试墙/箱/人/细杆/玻璃/反光/无纹理/弱光/逆光/运动模糊。
- [ ] D7. 输出深度误差、检测召回率、首次发现距离和端到端延迟报告。

### 阶段 E — Nav2 导航框架、平地导航和实时避障（完整导航模块中的一个子系统）

- [ ] E1. 明确室内 SLAM 地图与室外 RTK 地图/航点模式。
- [ ] E2. 建立 global costmap 与 local rolling costmap。
- [ ] E3. 将 MID-360 与 stereo cloud 作为独立 observation source。
- [ ] E4. 配置 obstacle/voxel、footprint、inflation、clearing、range 和 timeout。
- [ ] E5. 实测选择 Planner/Controller/BT，匹配 Lite3 实际步态与运动能力。
- [ ] E6. 串接 velocity smoother、Collision Monitor、Lite3 adapter 和 watchdog。
- [ ] E7. 台架/静止验证命令链后，在封闭区域进行受控低速测试。
- [ ] E8. 完成突然出现障碍、动态行人、窄通道、转弯、倒退（若支持）和传感器断流测试。
- [ ] E9. 完成停车距离、响应时延、误停/漏停和异常停止回归。

### 阶段 F — 四足地形感知和鲁棒性

- [ ] F1. 建立 3D 地面高程/坡度/粗糙度表示。
- [ ] F2. 检测台阶、路沿、沟槽、负障碍和悬空障碍。
- [ ] F3. 实现 traversability layer 并与 Nav2/底层落足规划协作。
- [ ] F4. 加入动态行人预测和速度约束。
- [ ] F5. 故障注入：RTK 丢失、LiDAR 停止、双目退化、TF 断链、计算机重启、控制器断线。
- [ ] F6. 测试振动、热、续航、线缆和长时间稳定性。

### 阶段 G — Jazzy 迁移、端到端验收与部署

- [ ] G1. 自研包在 Ubuntu 24.04 + JetPack 7.x + ROS 2 Jazzy 构建，并保留厂商 Humble bridge 的兼容性验证。
- [ ] G2. 分别验证 Lite3 bridge、Livox、camera、robot_localization、Nav2 Jazzy 兼容性。
- [ ] G3. 不兼容厂商组件以 UDP/标准消息 bridge 隔离，不默认混用不同 distro DDS。
- [ ] G4. 在 Humble 2027-05 EOL 前退出长期运行基线；持续评估 ROS 2 Lyrical（Ubuntu 26.04 / May 2031 LTS），待 Jetson Orin 官方 BSP 和整套驱动可用时再启动迁移。
- [ ] G5. 完成仿真、rosbag、HIL、封闭场地和受控户外验收。
- [ ] G6. 输出安装、标定、启动、监控、故障恢复和维护手册。
- [ ] G7. 冻结软件/固件/驱动/地图/模型/标定版本并发布可复现版本。

---

## 3. 当前进度（由每轮执行持续更新）

### 已完成
- [x] 新增 u-blox 四路原始消息有界历元缓存 `UbxFourMessageEpochJoiner`：按 iTOW 聚合 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS；加入 host monotonic receive watermark、显式 expire-stale、容量/时效淘汰和 bounded retired tombstone，防止 incomplete/late/conflicting epochs 复活；receiver generation 变化需显式 begin_generation。Humble/Jammy、Jazzy/Noble 各 73/73 passed（run 45389178931）。模块：`src/robodog_gnss_quality/robodog_gnss_quality/ubx_epoch_joiner.py`；测试：`src/robodog_gnss_quality/test/test_ubx_epoch_joiner.py`。此为纯算法缓存核心，不含 ROS subscriptions、GPS week mapper 或实际设备接入。
- [x] 完成 ZED-F9P ROS 2 驱动候选评估与来源固定：`aussierobots/ublox_dgnss` 0.7.6 (`9d4f5add...`, Apache-2.0)；`rtcm_msgs` 1.1.6 (`8d27ab5f...`, BSD-3-Clause)。静态审查记录 header stamp=主机 USB 收包时间、上游 NavSatFix converter 未按 iTOW 配对、NAV-COV 为 NED covariance；严格 join/时钟 epoch/NED→ENU 适配边界见 `docs/implementation/zed_f9p_driver_evaluation.md`。跨 Humble/Jazzy 的 7 个包 build/install 均已成功（run 45386892781），但 CLI message-field check 因 BrokenPipeError 失败；修复后 [run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856) 仍在执行，暂不记录为完整 CI pass。
- [x] 仓库初始化，默认分支 main。
- [x] 补充多传感器时间同步方案：区分双目共触发、LiDAR PTP/GPS、Lite3 SDK 时钟、GNSS PPS 和 host monotonic freshness。
- [x] 建立 robodog_lite3_bridge 只读软件骨架：隔离 mock odom/IMU/joint topics、DiagnosticArray topic freshness monitor、单元测试和双发行版 CI workflow 文件；Humble 与 Jazzy 构建和各 6 项测试均通过。
- [x] 完成系统架构、数据流、RTK/双 EKF、双目、Nav2、Collision Monitor 和四足地形设计。
- [x] 完成 Point-LIO 去 MRS 化可行性与 Odometry/TF 输出源码审计；已识别 covariance 缺失、默认 IMU-input 分支 angular twist 未赋值、非 base_link frame 和 TF 默认关闭等接口 Gate。详见 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md`。
- [x] 完成 Point-LIO ESEKF covariance 与 robot_localization Jazzy / navsat_transform 源码行为审计：确认默认 `use_imu_as_input=true` 时 Point-LIO 使用 24 维 `kf_input`，内部 covariance 可由 IKFoM `get_P()` 读取，但 publisher 未导出；位置/姿态误差在前 6 维、速度位于 12–14；MTK SO(3) 使用右乘局部误差，S2 gravity 为 DOF2/DIM3 且 P 使用 24 维 ambient 表达，需将 gravity covariance 投影到当前切平面；全部索引与线程安全仍需项目单测锁定。确认 robot_localization EKF 将小于 `1e-9` 的测量 covariance 对角元素提升到 `1e-9`，全零 covariance 会导致过度信任风险；navsat_transform 只拒绝 `STATUS_NO_FIX`/NaN，并直接使用 NavSatFix covariance，需在其前置 RTK quality adapter 检查解状态、龄期和 covariance type。详见 10 §8–11；仅 E1/E2 源码证据。
- [x] 完成 A–G 阶段拆分和测试/风险基线。
- [x] 完成 Lite3 厂商 ROS 2 路线源码评估与 ADR-0003，明确 Foxy/Jazzy 不共享默认 DDS，且 new sdk_deploy 的 DRDDS status 不等于完整 Odometry。
- [x] 建立 odometry fallback strategy 和 ADR-0004，将 Point-LIO 作为缺失厂商 odometry 时的首选备用 POC，并记录 FAST-LIO2/FAST-LIVO2 许可、per-point time 和 Orin 实机验证边界。
- [x] 设计本体 odometry 缺失时的备用路线：Point-LIO + MID-360 内置 IMU 首选 POC，FAST-LIO2 对照，Stereo VIO/FAST-LIVO2 暂缓；尚未在 Orin/MID-360 上实测。
- [x] 建立 Lite3 SDK/UDP bridge 与 Nav2 速度命令安全适配器接口契约。
- [x] 完成 Lite3 Legacy Lite3_ROS Foxy 与 current sdk_deploy 路线源码核验，发现两者消息/状态接口不同，并明确不能假设跨 Foxy/Jazzy DDS 互通。
- [x] 建立多传感器时间同步和标定方案，区分双目曝光同步、设备时钟对齐、运动补偿和 ROS 时间戳。
- [x] 建立机载供电与载荷预算：已知设备质量小计约 1.330 kg，已知负载约 22.8–69.4 W；所有未知项保留待称重/待测。
- [x] 将 mock 数据限定在 /mock/lite3 topic 与 mock_* TF frame，避免污染真实机器人数据流。
- [x] 完成网关协议 v0.1 语义草案及 envelope/sequence/消息类型/frame/数值/covariance 检查；新增 contact_state 必须携带 frame_id 的验证和 2 个单元测试，Humble/Jazzy 双发行版 37 项测试均通过（run 45332714322、45332706824、45332702335）。
- [x] 完成 Lite3 遥测协方差矩阵结构校验：在原长度/有限值/非负对角检查上增加对称性与 3x3/6x6 正半定（PSD）检查，使用无 NumPy 依赖的 Jacobi 特征值算法；保留 sensor_msgs/Imu covariance[0] == -1 未知估计标记的 allow_unknown 语义。新增 5 项边界测试；ROS 2 package CI run 45377526595 的 Humble/Jammy、Jazzy/Noble 两个 job 均 success。代码提交 df302eb6b767bc8dd521ac7fd121b6cf38fef645。
- [x] Point-LIO P0 来源准备 CI 通过：checkout 上游 gitlink SHA 97b0042...，按顺序应用 Intel 3 份固定补丁，校验 patch commit subjects、lock marker 和 clean worktree（run 45334159646）。只证明源码准备可复现，不代表 build/replay 或硬件验收。
- [x] 建立供电/载荷初步预算，依据厂商公开功率/质量列出已知小计和未确认项目。
- [x] 完成本体和传感器技术预选。
- [x] 核对云深处 Lite3 Venture + AGX Orin + MID-360 的官方参考配置。
- [x] 核对 e-con Systems See3CAM 彩色无镜头 SKU 与官方 Trigger / Global Shutter / USB3 规格。
- [x] 核对 JetPack 7.2.2 对 Jetson Orin 的 Ubuntu 24.04 基线，并据此将 Jazzy 设为 Orin 当前长期目标；记录 Lyrical 的 Ubuntu 26.04 前置条件。
- [x] 创建 ADR-0002 硬件选型记录和更新硬件接口清单。
- [x] TaskPlan 拆分为根目录进度台账 + 两份设计分册。
- [x] 更新 Lite3 bridge 接口契约，区分 Legacy standard ROS topics 与 current DRDDS / rl_deploy interfaces；记录 vendor odometry availability 为待确认。
- [x] 新增 `robodog_gnss_quality` 独立 ament_python 包与 Humble/Jazzy CI：显式 FIXED carrier-solution gate、receiver GNSS-fix flag、NavSatStatus 合法值、源时钟 epoch reset、host freshness、位置范围、NavSatFix covariance 类型/PSD/不确定度、haversine 3D jump gate 与连续 Fixed 恢复滞回；最终 30/30 tests 在 Humble/Jammy 和 Jazzy/Noble 均通过（GNSS CI run 45378893084）。仅完成纯算法核心，不含 ROS driver adapter、epoch pairing、NavSatFix 发布或 EKF 集成。
- [x] 扩展 `robodog_gnss_quality`：新增 UBX-NAV-PVT flags 解码，按 GNSSFixOK 与 carrSoln 0/1/2/3 映射 NO_SOLUTION/FLOAT/FIXED/UNKNOWN；新增 NavSatFix 位置记录与 NAV-PVT 的 iTOW 严格配对和接收时间偏差 Gate，拒绝历元不匹配而不做 nearest-time 猜配；补充 receiver clock epoch/周内 iTOW 边界说明。最终 CI run 45379297789：Humble/Jammy 与 Jazzy/Noble 各 42/42 passed。仍未实现具体 ROS driver adapter 或真实串口/接收机运行。
- [x] 将此前生成的 R3–R5 通用算法原型作为实验参考归档保存至 docs/experimental/assistant_r5_reference/；仅保存选定纯 Python 核心/测试/报告，不并入正式 src/。原型报告的 102/102 是离线单测/配置/源码契约检查，不是 ROS 构建、pluginlib、Nav2 运行或实机验证；集成边界见归档 README。归档提交 73c7996ac8d06e3a71a2288a0e6be50504018303。

- [x] Livox SDK2 v1.3.1 + livox_ros_driver2 v1.2.6 在 Jazzy/Noble x86_64 编译与安装通过：[run 45337301420](https://github.com/rexyll/robdog_nav2/actions/runs/45337301420)。
- [x] 固定 Point-LIO Intel Jazzy port 在 Jazzy/Noble x86_64 编译与安装通过：[run 45337200320](https://github.com/rexyll/robdog_nav2/actions/runs/45337200320)；colcon 2 packages finished，`pointlio_mapping` executable 被找到。
- [x] MID-360 rosbag 时间审计工具已增加 CLI 质量阈值参数防护（负数、NaN、±Inf 拒绝；0/未设置接受），并加入“校验先于 rosbag 打开”的端到端测试；最终 CI [run 45384314282](https://github.com/rexyll/robdog_nav2/actions/runs/45384314282) 的 Python 3.12 编译、CLI help 与 21/21 项测试通过。真实 MID-360 bag/时钟同步仍未验证。
- [x] 完成 ZED-F9P ROS 2 驱动候选评估与固定：`aussierobots/ublox_dgnss` 0.7.6 (`9d4f5add...`, Apache-2.0) 和源码依赖 `rtcm_msgs` 1.1.6 (`8d27ab5f...`, BSD-3-Clause)。Humble/Jammy 与 Jazzy/Noble 两 CI job 均通过：7 packages finished、安装完成并通过 UBXNavPVT/HPPosLLH/COV iTOW/quality field 验证：[run 45387577856](https://github.com/rexyll/robdog_nav2/actions/runs/45387577856)。仅为跨发行版软件构建/接口证据，不代表实机 USB、NTRIP、RTK Fixed 或 PPS 验收。
- [x] 扩展 GNSS 纯算法 core 以适配固定 u-blox 原始 UBX topic：新增 PVT/HPPOSLLH/NAV-COV/NAV-STATUS 四路精确 iTOW join、接收单调时差 gate、质量字段一致性、位置有效标志检查和完整 NED→ENU covariance 矩阵转换；新增 14 项测试，最终 GNSS CI [run 45388146723](https://github.com/rexyll/robdog_nav2/actions/runs/45388146723) 在 Humble/Jammy 与 Jazzy/Noble 各 56/56 passed。该函数仍是纯算法，不含实际 ROS topic subscriber、bounded cache、receiver time mapper 或 NavSatFix publisher。
### 未完成 / 阻塞
- [x] ROS 2 package CI 最新复跑：[run 45328982630](https://github.com/rexyll/robdog_nav2/actions/runs/45328982630)，Humble/Jammy 与 Jazzy/Noble 均 build 成功、35 passed，0 errors/failures/skipped；仅覆盖 mock/契约逻辑，不覆盖真实 SDK/传感器。
- [x] 已在本地 Python 环境对纯 freshness helper 的 6 个单元用例运行 unittest，6/6 通过；这不替代 ROS 2 package CI 或真实硬件验证。
- [ ] 未采购设备，未接收实物。
- [!] UrbanLoco 专项 P2 仍被原始 ROS1 bag/可验证转换来源缺失阻塞；现有 standalone DB3 仅为诊断样本，来源不能推定。该阻塞不再暂停整体 LIO/四足验证：按 B13 使用替代数据集分别建立证据，UrbanLoco 保留为可选复现任务。
- [ ] 质量预算中仍有相机/镜头、网络交换机、触发板、DC/DC、支架和线束未称重；3.6 kg 内部载荷目标尚未验证。
- [ ] 尚未获得 Lite3 Venture 电源额定、载荷/重心和安装 CAD 的书面确认；因此不能批准从机器人 24V 辅助口直接给 AGX Orin 供电。
- [!] 当前公开 RobotStatus 不含 base xyz/linear velocity/covariance；尚不能排除厂商存在未公开 estimator channel，需书面确认正式腿式 odometry/body velocity。Foxy/Jazzy 仍须隔离。
- [ ] 双目精确 SKU 已明确，但 GPIO 触发电压/极性/时序、镜头、双机硬件同步和 Jetson 双路 USB3 带宽尚待供应商确认。
- [ ] RTK NTRIP 改正服务或基站尚未确定；ZED-F9P ROS 驱动候选及跨 Humble/Jazzy 软件构建已通过，但真实板卡 USB/固件配置、UBX topic/频率/丢包/iTOW 匹配、ROS subscription adapter、PPS/timebase 和 Fixed/Float 现场状态仍待实测。
- [ ] 载荷、供电、热设计、质心和续航未实测；质量预算还缺相机本体、交换机、触发板、DC/DC、支架和线束，功率预算还缺转换损耗与峰值测量。
- [ ] 厂商 Lite3 SDK、MID-360 驱动、双目相机驱动和 RTK 驱动尚未在 Jetson 真实硬件上编译；尚无传感器 rosbag 和 Nav2 实机结果。
- [ ] Lite3 mock topic 骨架不是实际 SDK bridge，不可接入 robot_localization 或运动控制；真实 SDK/UDP 数据适配仍待目标固件验证。
- [ ] gateway wire codec、UDP/TCP、vendor source mapping 均未实现；42 项纯逻辑测试通过及双发行版 CI 成功仍不代表实际网络链路/厂商 SDK 验证。Covariance validator 已增加矩阵对称性和 PSD 结构检查，但不证明来源协方差经过统计标定或真实可信；全零矩阵虽为数学 PSD，仍须由来源质量策略决定是否可接受。
- [x] 新增消息类型/frame/covariance 检查后的最终 CI 已通过；失败 run 45328900700 根因为 `status` 未加入 message_type 白名单，修复后 45328937159 与 45328982630 双发行版均通过。
- [ ] 未确认的 legged odometry 是定位架构的实质性阻塞项：如果 vendor SDK 不提供可信本体 odom，需转向经验证的 LiDAR odometry/SLAM 或 stereo VIO。
- [ ] Dynamic03 GNSS Gate：range_meas 1054信号载波相位有效0、PVT全量diff_soln=false/carr_soln=0，当前bag不足以重建RTK Fixed。M3DGR SPP源码默认订阅raw/fix；MAVROS源码确认其来自MAVLink GPS_RAW_INT，covariance_type=1为eph/epv近似协方差分支，但物理接收机映射/RTK改正状态仍未闭环。需作者提供飞控参数/接线/RTCM证据；GT禁用于APE/RPE。详见策略§6.15–6.16。
- [!] lite3_transfer 启动/SDK_MODE 可能获取 SDK 控制权；未获得厂商只读 bring-up SOP、物理急停及遥控接管说明前，不在实机启动 SDK mode、不发送关节/速度命令。
- [ ] 时间同步方案已文档化；双目硬件触发、MID-360 PTP/内置 IMU 时钟、Lite3 UDP 时间戳、ZED-F9P PPS 均未测量。
- [~] N1 时间同步接口继续细化（doc/Navigation/16 §13–15）：Livox 官方资料已明确 MID-360 PTP v2.0 为 UDP/IP、two-step Sync/Follow_Up、E2E Delay_Req/Delay_Resp，设备为 slave；PTP/gPTP 不应混用，且多 GM 环境不支持。补充 time_sync_type、last_sync_time、time_offset=t0−t1、powerup_cnt、HMS 0x0402/0403/0405/0406/040A 健康诊断合同。LinuxPTP UDPv4/E2E/two-step/hardware timestamp 作为 Orin 实验起始配置；NVIDIA 载板约束及 32GB/64GB DevKit 社区案例表明必须区分 PHC 声明能力与 ptp4l 实际工作。PTP multicast/unicast、端口/domain/profile/VLAN/interval、目标 NIC PHC、phc2sys、故障切换仍待抓包与实物验证；新增 TIME-041..046，新增 §16 LinuxPTP/Orin 可执行 runbook：Orin 固定 clientOnly=1，PTP4L 用 UDPv4/E2E/hardware timestamp；禁止 Auto P2P、serverOnly 和 phc2sys -rr；phc2sys -a -r 负责 PHC→CLOCK_REALTIME 并由 ptp4l 自动提供 time properties，明示 PTP timescale 与 UTC 的偏移关系及 chrony/systemd-timesyncd 唯一时钟纪律；增加启动 step/re-lock generation、pmc 查询和 udp/Layer2 抓包步骤。Livox Wiki 已 pin 到 2026-09-21 commit 6b030b73a7fa1e035e44bf1b262d7a9cbebe0728，并回读三份源文件 blob SHA。新增 TIME-047..052；未采购/未接线/新增 §17 只读主机/NIC 基线采集工具 `tools/collect_ptp_host_inventory.sh`：收集 JetPack/L4T/kernel/device-tree、NIC driver/firmware、ethtool -T、PHC/sysfs、linuxptp 版本、时钟服务/进程、内核日志和 offload/IRQ；输出目录 0700、SHA256SUMS，不修改网络或系统时钟。增加平台身份、硬件 timestamp、driver/runtime、唯一时钟纪律和数据完整性 Gate。脚本已提交，未在真实 Orin、CI 或容器执行，等待目标板首次运行。

- 2026-11-25 / v0.3.117：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.19，审计 GPS L1 C/A LNAV（IS-GPS-200N）、GPS L1C CNAV-2（IS-GPS-800J）与 GLONASS legacy/CDMA 时间接口。GPS LNAV UTC 参数为 A0/A1、8-bit WN_t/WN_LSF，控制段可上传时至少六日更新；L1C 为 A0-n/A1-n/A2-n、13-bit week，UTC(USNO) 参数至少三日更新，并独立广播 GGTO/EOP。核对 GPS.gov 2026-06 IRN-IS-200N-004 为 ISM 变更，未发现 UTC 字段修改。GLONASS 初审识别 τC/τGPS/N4/NA/B1/B2/KP 与 UTC(SU)/UT1/TAI/GPS 转换关系，但 ICD 5.1 PDF 附件读取失败、CDMA 2016 资料未从官方渠道取得，故明确标注为初审线索而非完整官方审计。新增 GNSS-UTC-IF-009..016，尤其要求 continuous UTC 后 GLONASS UTC(SU)/KP 缺乏权威迁移证据时返回 POLICY_UNVERIFIED。未实现代码、未采集实时电文、未运行测试。
- 2026-11-25 / v0.3.116 补充校正：复核 §4.18 的 UTC realization 表述，GPS L5 Type 33 明确指向 UTC(USNO)，但本轮所审 Galileo OS SIS 与 BDS B3I ICD 未在已核验字段中充分确认其 UTC(k) 具体名称/溯源；已删除未经该两份 ICD 支持的 UTC(NTSC) 断言，并将 Galileo/BeiDou realization 标识列为待权威时间服务文件确认。避免把常见外部知识误写成当前规范证据。
- 2026-11-25 / v0.3.116：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.18，基于 USCG NAVCEN IS-GPS-705J（2022-08）、Galileo OS SIS ICD Issue 2.2（2025-11）、CSNO BDS-SIS-ICD-B3I-1.0（2018-02）建立 GPS L5 CNAV / Galileo GST / BeiDou BDT 的 UTC 广播接口首轮对照。审计各自 A0/A1/A2 多项式、ΔtLS/ΔtLSF、WNLSF/DN、截断周数、闰秒窗口算法、GST-GPS GGTO、BDS BDT-GPS 参数状态及 GPS Type 32 EOP。新增按星座/信号/消息类型隔离 parser、UTC reference realization 隔离、UT1/EOP 独立数据面、接收机 raw-message 映射 Gate 和 GNSS-UTC-IF-001..008 验证合同。明确所审 ICD 均早于 CGPM Resolution 5，不能证明 2027-05-20 后的广播语义；GPS L1/L1C、BDS-3 CNAV、GLONASS 和 ZED-F9P 实际原始导航输出仍待审计。仅静态规范审计与设计更新，未实现代码、未抓取实时导航电文、未运行测试。
- 2026-11-25 / v0.3.115 补充校正：复核 Resolution 5 原文仅规定生效日期 2027-05-20，未在当前审计文本中给出该日内精确 UTC 时刻；因此 §4.17 将制度边界字段修正为先记录 `regime_effective_date`，只有后续权威实施文件明确时刻后才设置 `regime_effective_instant_utc`，并修正 UTC-REGIME-001 禁止未经来源确认就假定 00:00:00Z。避免将日期级决议过度解释为精确时刻。
- 2026-11-25 / v0.3.115：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.17，审计 2026-10-15 第 28 届 CGPM Resolution 5 (2026)。确认 continuous UTC 自 2027-05-20 生效、长期允许 |UT1−UTC| 最大 3600 s；将 mapper 时间政策分为历史/过渡 `LEAP_STEP_REGIME` 与新 `CONTINUOUS_UTC_REGIME`，明确制度生效日不是 GPS−UTC ±1 s 闰秒事件，保留历史 leap-second 支持；要求 UT1/EOP 另设数据链，禁止把 UTC 继续视为长期紧贴 UT1 的代理。将 Bulletin C 72 的 2026-12-31 no-leap 结论限制在其公告窗口，增加 policy artifact/regime/capability matrix 与 6 个验证合同。明确 Resolution 5 不等于目标 ZED-F9P 固件已兼容；post-transition GNSS/NAV-TIMELS 接口、具体 offset 策略与设备证据仍待官方实施说明和实机验证。未改生产代码、未实现 parser/artifact、未运行测试。
- 2026-11-25 / v0.3.114：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` 新增 §4.16，审计 NIST 官方机器可读 `leap-seconds.list`。核对其 NTP epoch seconds→TAI−UTC offset 生效区间语义、1972-01-01/1980-01-01/2015-07-01/2017-01-01 关键值，与 USNO `tai-utc.dat` 的对应分段交叉一致；明确 NIST 文件的 SHA-1 是按其专用规范忽略注释/空白并纳入更新/过期元数据计算，不是原始字节 SHA-256/SHA-512。记录 NIST 数据表 last-value-update=2016-07-08 与 Bulletin C72 expiry=2027-06-28 的区别，并确认 USNO 公告 2026 年 12 月底不引入闰秒。固化 IERS Bulletin C/USNO/NIST/NAV-TIMELS 四层来源职责、冲突 fail-closed 和 supported_until 不得由 NIST expiry 自动延长的规则。仅新增来源交叉审计与设计合同；USNO 原始字节快照/hash 仍 pending，未生成 VERIFIED artifact，未实现 parser/generator，未运行测试或硬件验证。
- 2026-11-25 / v0.3.104：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.9–4.10 补齐 NAV-PVT 与 NAV-TIMEUTC byte-level parser fixtures。按 ZED-F9P R07 固定 NAV-PVT 92-byte 布局（UTC civil fields、valid byte offset 11、signed nano offset 16、flags2 offset 22）及 NAV-TIMEUTC 20-byte 布局（signed nano offset 8、UTC civil offsets 12–18、valid byte offset 19）；分别定义 PVT validDate/validTime/fullyResolved 与 confirmedAvail/confirmedDate/confirmedTime 的独立组合、TIMEUTC validTOW/validWKN/validUTC/utcStandard mask、负 nano、sec=60、reserved bits、payload 长度和日历边界测试。补充说明 parser 结构解码与 mapper policy 必须分层，确认元数据缺失只能进入 UNCONFIRMED。静态核对现有包仍为 `UNSPECIFIED` license 与 `maintainers@example.invalid` 占位 maintainer；不擅自修改 metadata、不创建生产代码、不运行测试/CI、不宣称接收机兼容。证据为官方 R07 协议 E1/E2 + 本项目静态结构与 E3 合成测试规格；目标 F9P MON-VER 和真实输出仍待用户提供/设备采集。

- 2026-11-25 / v0.3.111：在 §4.14.3 补充 BIPM 对 TAI−GPS 的关系为 19s + C₀（C₀ 为随时间变化、量级数十纳秒），明确 USNO 整秒 TAI−UTC 历史表减 19s 仅能得到整秒 GPS−UTC leap offset，不能证明纳秒级 GPS/TAI realization。将 §4.13 输出定位为 nominal integer timeline，要求另行保留 receiver tAcc/时间实现不确定度；纳秒级溯源若成为需求，需另引入 BIPM/UTC(k)−GPS C₀ 数据及独立精度合同。仅修订设计边界，无代码、artifact、测试或硬件验证。
- 2026-11-25 / v0.3.110：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.14 定义 leap-transition evidence 数据模型与来源策略。区分 IERS Bulletin C 事件公告、USNO tai-utc.dat 历史 TAI−UTC 表、接收机 NAV-TIMELS 事件字段与项目冻结离线 transition artifact；记录 F9 HPG 1.30/R01 的 24-byte NAV-TIMELS 字段、validCurrLs/validTimeToLsEvent 独立性、timeToLsEvent 正负语义及 GPS week/day 锚点，并明确 lsChange=0 不等于无历史事件。定义 canonical transition record（前后 GPS−UTC offset、delta、GPS effective week/TOW、来源版本/URL/hash、发布时间/获取时间、parser version、review status、coverage），规定 TAI−UTC 不能直接当 GPS−UTC、TAI−GPS=19s 关系需单独来源核验；新增 receiver current-offset/event-evidence 双路径、冲突 fail-closed、离线 artifact 更新治理及 14 项测试合同。未生成生产 artifact、未写代码/依赖、未运行测试/硬件验证；目标 F9P MON-VER 与 raw TIMELS 帧仍待采集。
- 2026-11-25 / v0.3.109：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.13 固化 UTC civil label→GPS integer timeline 数学合同。定义 Gregorian 名义 UTC 纳秒坐标 + 同历元可信 NAV-TIMELS.currLs 得到 GPS absolute ns，再以整数 divmod 计算 week/TOW；明确 GPS epoch、604800s week、整数/溢出/负周边界。用 2016 正闰秒 23:59:59 / 23:59:60 / 次日 00:00:00 分别使用 L=17/17/18，证明 GPS 时间线连续且不得折叠 sec=60；signed nano 需 leap-aware 借位/进位。补充 iTOW 毫秒与 TOW 纳秒 sub-ms 精度合同和 12 项数学测试向量。审查发现 sec=60 的合法日期/事件边界无法仅由当前 currLs 证明，P1 前需设计 transition evidence API；相关来源/精度阈值保持未冻结。仅更新设计文档，无代码/依赖/测试运行/硬件验证。
- 2026-11-25 / v0.3.108：对 §4.12 source policy/status contract 与文档前文进行交叉一致性审查，修正 §2.1 输出状态枚举与 §4.12.4 不一致的问题；将旧草案 VALID_CONFIRMED/VALID_UNCONFIRMED 统一映射为 VALID/UNCONFIRMED。同步修正 §4.6 VALID-009/010：NAV-TIMEUTC validWKN 或 NAV-STATUS towSet/wknSet 不满足时，不得把仅由 UTC+leap offset 算出的时间当作导航消费的 VALID；缺失/false 归 AMBIGUOUS_INVALID，gpsFixOK=false/no-fix 才归 NO_FIX。进一步限定 DEGRADED 仅用于四类必需输入均完整有效、可选附加核验（如 NAV-TIMEGPS）缺失的诊断状态，不能绕过必需源。仅文档合同修订，无代码/测试运行。
- 2026-11-25 / v0.3.107：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.12 完成 UTC→GPS mapper source-policy table 与纯算法 property-style test contract。明确 PVT 主候选、TIMEUTC 同历元核验、TIMELS current offset/source allowlist、STATUS fix/time validity 的职责边界；规定四消息按 exact iTOW 且同 process session/connection generation 配对，禁止 nearest-neighbor/interpolation，并以 monotonic receive time、sequence fence 和 bounded cache 隔离周回绕与旧 generation。补充 signed nano、sec=60、PVT/TIMEUTC 冲突、TIMELS stale/unknown source、STATUS validity 与 fail-closed 状态机（NO_FIX/UNCONFIRMED/VALID/DEGRADED/AMBIGUOUS_INVALID/STALE/RESETTING）；仅 VALID 默认允许进入导航消费通道。定义 12 组属性测试不变量，覆盖 Gregorian/nano、2016 闰秒连续性、GPS week 边界 ±1ns、乱序/重复/错配、source/validity 枚举、generation flush、bounded cache 与状态输出。静态检查现有包仅声明 pytest，测试使用 unittest；未发现 Hypothesis 声明，因此不擅自增加依赖。所有 age/skew/tAcc/tolerance/cache/allowlist/hysteresis 数值保持 unset，未运行测试/CI，未新增生产代码；目标设备 MON-VER/原始帧仍待采集。
- 2026-11-25 / v0.3.106：完成 `robodog_gnss_quality` 包元数据问题的分支来源核验。GitHub compare 显示 `nav` 相对 `main` ahead 93 / behind 0，merge-base 为 `07a740711783c219f3c091a5c8e9f2fecc71cbc3`；本轮核验起始 `main` HEAD 为该 SHA，`nav` HEAD 为 `81eafa858b18778d351c8db4d65378972c6d8340`。在 `main`、`nav` 和共同基点分别读取 `src/robodog_gnss_quality/package.xml` 与 `setup.py`，三处 Blob SHA 完全一致：package.xml `88917287fe25064b6b64b4dda2cc9a18edff87c4`，setup.py `1459b8f56f57b2dbb15ecfd6c43633d5083e87f9`；内容均含 `UNSPECIFIED` license 与 `maintainers@example.invalid`。因此可确认这是分支创建时已存在的 main 基线遗留项，不是 nav 专项引入或修改。未更改两个文件、未填写未经确认的 SPDX/maintainer，不影响其他 GNSS 算法研究；仅在进入正式实现/发布 Gate 时仍需治理确认。证据为 GitHub 分支/compare 元数据与三个 ref 的文件内容/Blob SHA 静态核验，无构建/运行/硬件测试。
- 2026-11-25 / v0.3.105：固定审计 aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e 的 NAV-PVT/TIMEUTC/STATUS payload、ROSIDL 与发布链，在 doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md §4.11 记录字段映射、原始 validity/reserved byte 丢失、STATUS 仅输出 wkn_set/tow_set 而无 week 数值，以及 NAV-TIMELS transport/message 缺失。发现固定 offset 的 payload constructor 与 buf_offset helper 未在已审计路径实施 exact-length guard；将 P0 设为字段读取前 class/id/exact length validation，并要求 malformed payload tests。现有 PVT/TIMEUTC/STATUS 可复用已有 UBX dispatch 与 ROS topics；NAV-TIMELS 仍需 ROSIDL、payload、dispatch、publisher。仅静态审计，无编译/畸形帧注入/实机测试；metadata license/maintainer Gate 未通过，不修改生产代码。

- 2026-11-25 / v0.3.112：在 `doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md` §4.15 固化 USNO TAI−UTC 历史分段解析与离线 artifact 生成规格：定义原始记录 grammar/字段保真、GPS epoch 1980-01-06 clipping（1980-01-01 TAI−UTC=19s，推得 GPS−UTC=0s）、整秒/零 drift 准入、JD 日期交叉校验、严格排序/连续性/±1s transition 约束，以及 2016-12-31 23:59:60 与 2017-01-01 effective midnight 的独立语义；新增 USNO-PARSE-001..008 与 USNO-GEN-009..016 测试合同。IERS 历史表/BIPM 表已交叉确认 2015-07-01 TAI−UTC=36s、2017-01-01=37s，减去 19s 后 GPS−UTC 为 17s/18s。当前未获取 USNO 原始文件字节/hash，未实现 parser/generator、未生成 VERIFIED artifact、未运行测试；来源快照 Gate 保持打开。

- 2026-11-25 / v0.3.113：直接检查 USNO 官方 ser7 目录与 tai-utc.dat 文本响应，发现并修正 §4.15.1 初稿 grammar 错误：真实记录无 record-number 前缀，空格宽度可变，需完整行锚定解析 date/JD/TAI−UTC/reference MJD/drift；确认 41 行数据覆盖 1961-01-01 至 2017-01-01，1972 年前含非零 drift，1972 起可见 drift 为 0.0。检查官方 checksums.sha512 未列出 tai-utc.dat；容器无法下载原始字节，因此未取得可独立复算的文件 hash，不生成 artifact。补充真实格式/空格变化/1972–1979 连续性测试要求。仅文档修订，未实现 parser 或运行测试。

### 下一步（按顺序执行）
1. 已核验 reset 测试提交 `33919e40cd2e586ec850379e767e835ad8ea8ff8`（GNSS run `45574153276`）与 `7a001103a8e368f6eed1e8dd225e174e71465277`（GNSS run `45574226464`）的 Humble/Jammy、Jazzy/Noble jobs 均成功；并已静态核对新增测试调用的 Gate/Joiner API 与实现一致。已新增 `doc/Navigation/11_gnss_generation_and_reset_coordinator_design.md`，定义 ReceiverClockEvidence/generation 判定、ResetCoordinator 事务、EpochFence 与测试矩阵。固定 ZED-F9P driver `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 已审计：当前接口没有 NAV-TIMEGPS week 数值、持久 receiver boot/session ID 或 ROS connection-generation event；NAV-STATUS `msss` 是 uint32 startup/reset 毫秒计数，不能单独区分自然回绕与 reboot。进一步协议审计已修正时间主链：以 NAV-PVT UTC validity/confirmation + NAV-TIMEUTC 同历元核验 + NAV-TIMELS 当前 leap-second offset + NAV-STATUS tow/week validity 构建 UTC→GPS mapper；NAV-TIMEGPS 仅作为可选交叉校验。固定驱动缺 NAV-TIMELS 与 connection-generation event，下一步评估这两项最小扩展并等待用户提供目标 F9P MON-VER/固件协议版本；已进一步固定 driver 代码插入点：NAV-TIMELS 需新增 ROSIDL msg、payload parser、ubx_nav dispatch 与 node publisher；USB generation 需与 libusb hotplug/UBX ingress queue 共用 sequence fence，并审查不同 callback groups 在 MultiThreadedExecutor 下的并发安全。UTC mapper source-policy table 与 12 组纯算法 property-style 测试合同已写入 doc/Navigation/14 §4.12；本轮一致性复核统一 §2.1 与 §4.12 的状态枚举，修正 VALID-009/010 的 STATUS validity 规则，并明确 NO_FIX 与 AMBIGUOUS_INVALID 的区别、DEGRADED 不得绕过四类必需输入；设计未实现，现有 package 只声明 pytest/unittest，未引入 Hypothesis。已完成 §4.13 UTC civil label→GPS integer timeline 数学定义：明确普通秒公式、GPS epoch/周长/divmod、不使用 POSIX timestamp、2016 闰秒前/中/后分别采用 L=17/17/18、signed nano 的 leap-aware 归一化、iTOW 毫秒与 TOW 纳秒精度边界及 12 项数学测试合同；同时识别出 sec=60 还需要 transition evidence API，§4.12 的 current-offset policy 单独不足。已完成 §4.14 leap-transition evidence 数据模型与来源策略：区分 IERS Bulletin C 公告、USNO TAI−UTC 历史表、接收机 NAV-TIMELS 事件字段和项目冻结离线 artifact；定义 canonical transition record/provenance/hash/review status/coverage、TAI−GPS=19s 转换审计边界、receiver current-offset 与 event-evidence 双路径、来源冲突 fail-closed、运行时无网络更新及 14 项测试合同。已用 BIPM 年报交叉核验 TAI−GPS 关系应写为 19s + C₀（C₀ 为随时间变化、量级数十纳秒），因此 USNO 整秒 TAI−UTC 表减 19s 只能生成整秒 GPS−UTC leap offset，不能声称纳秒级时间实现精度；§4.14.3 已增加 nominal integer timeline 与 receiver uncertainty 的边界。下一步获取并归档 USNO 原始 tai-utc.dat 字节快照与 SHA-256，逐行核验 §4.15 parser grammar/日期/JD/drift/offset；再生成仅 DRAFT 的离线 transition artifact，并用 IERS/BIPM 独立向量审核；driver P0 exact-length hardening、raw validity observability 和 NAV-TIMELS ROSIDL/dispatch/publisher 作为独立补丁 Gate，待 package license/maintainer 获确认后再实施；真实 mapper/硬件验证仍受目标 firmware 和设备日志 Gate 阻塞。正式 coordinator/mapper 代码仍等待用户/项目维护者确认 package SPDX license 与 maintainer，不引入 ROS runtime dependencies。
2. 严格在 `nav` 分支执行 N0→N9：N0 范围/架构/术语/证据基线已冻结；N1 已完成 Nav2 主任务链首轮源码审计（NavigateToPose→BT→ComputePathToPose/Planner→FollowPath/Controller→Smoother→Collision Monitor），继续追踪 Costmap 观测源和非 Nav2 上下游接口；Nav2 的完整内部深研仍归 N6。
3. N1 将系统级 Producer/Consumer 清单细化为源码/消息定义可验证的接口矩阵，优先检查传感器→定位/感知→地图/Costmap→规划→命令仲裁→四足执行反馈，避免只研究孤立软件包。
4. 并行保留原硬件 Gate：推进 ZED-F9P ROS adapter/UBX 时钟与质量 gate、Lite3 正式 odometry/运动接口/急停/SDK 权限确认、双目同步/镜头/USB 带宽、载荷/供电/热设计。
5. 保持 Dynamic03 GT provenance gate：不排序/去重原始 GT，不将 2,594 行候选用于 APE/RPE；在 RTK/GT 来源、时钟、天线杆臂和 frame semantics 证据闭环前，不运行或宣称精度验收。
6. 保持 x86_64、通用 ARM64 build、Jetson Orin 实机 build、仿真、真实 bag 回放、HIL、真实机器狗验证分级；不得混称。
7. N9 专项验收前不回 main、不合并本专项成果；完成后先做差异/风险/CI/回归审查，再形成回 main 的提案。

---

## 4. 进度变更记录

- 2026-11-25 / v0.3.133：审查现有 MID-360 rosbag 审计工具，发现 `SequentialReader.read_next()` 返回的 bag receive timestamp 被丢弃；扩展 `audit_livox_rosbag_timing.py`，分别统计 LiDAR/IMU bag receive timestamp、单调性及 receive-minus-sensor 的描述性差值，明确其不等于网络延迟/时钟偏差，除非时钟域映射已证实。固定 Driver 2 CustomMsg/CustomPoint 消息定义审计确认 CustomMsg 不含原始 UDP 的 time_type/time_interval/udp_cnt/frame_cnt/CRC；新增 doc/Navigation/09 §10，规定原始 UDP pcap、ROS bag、PTP pcap、HMS 诊断双轨采集与证据边界。新增配对统计纯算法单测，并修正 P2 script workflow：允许 nav 分支触发，纳入本工具及测试文件的 py_compile/unittest。CI 尚未取得运行结果；未运行 ROS 2 Jazzy/rosbag2_py 真实 bag 测试，未取得设备 pcap；N1 继续。

- 2026-11-25 / v0.3.132：新增 doc/Navigation/16 §18，形成 GM/交换机/Orin/MID-360 三观察面 PTP 抓包矩阵、UDP 319/320 与 L2 0x88f7 宽过滤、TShark 本机字段枚举与逐包解码流程、sourcePortIdentity/domain/sequenceId 关联规则、Livox time_type/HMS 同 run_id 跨层核验，以及 pcap capture timestamp 与 NIC raw hardware timestamp 的证据隔离。新增 TIME-053..056。核对 Livox 官方 MID-360 two-step/E2E 机制、Wireshark PTP 当前字段表及 Linux kernel SO_TIMESTAMPING 文档。尚无项目设备 pcap；未在目标机运行 tshark，字段名需按目标版本枚举；未完成硬件验证，N1 继续。\n\n- 2026-11-25 / v0.3.131：新增 `tools/collect_ptp_host_inventory.sh`，作为 TIME-045/TIME-052 的只读目标机基线采集器；收集 JetPack/L4T、kernel、device-tree、NIC driver/firmware、ethtool timestamp capability、PHC/sysfs、linuxptp/ethtool 包版本、clock discipline services/processes、PTP 相关内核日志、IRQ/offload。脚本不改网卡、不操作 PTP daemon、不调系统时钟，输出目录 0700 并生成 SHA256SUMS；新增 `doc/Navigation/16` §17，定义执行方法、采集字段、平台/NIC/时钟纪律 Gate 和人工判读要求。已提交并回读；尚未在真实 Orin、CI 或容器执行 bash -n/shellcheck，故状态为待目标环境首次运行验证。N1 继续。


- 2026-11-25 / v0.3.130：继续深化 `doc/Navigation/16` §16，将 LinuxPTP 从原则性建议推进为 Jetson 可执行 PTP client runbook。核对 LinuxPTP `ptp4l(8)`：Orin 应显式 `clientOnly=1`；UDPv4/E2E/hardware timestamp 可与 MID-360 已知 PTP v2.0 合同一致；LinuxPTP 的 `twoStepFlag` 是本机作为 server/GM 时的输出设置，不能强制或证明远端 GM 发送 two-step；`delay_mechanism Auto` 可能因 Pdelay 切换到 P2P，不适合作为 MID-360 当前合同。核对 `phc2sys(8)`：`-a` 随 ptp4l port state 自动选择方向，单次 `-r` 将 CLOCK_REALTIME 作为 sink；双 `-rr` 会允许 system clock 成为 source，不符合 Orin client-only 角色。补充 PTP timescale/PHC 与 UTC/CLOCK_REALTIME 的 offset 处理，禁止硬编码 `-O 0/37`；审计 chrony/systemd-timesyncd 的竞争式 system clock discipline。提供 ethtool/ptp4l/pmc/phc2sys/tcpdump 命令模板、启动 step/re-lock 和 mapping_generation 验收、TIME-047..052。Livox-SDK Wiki 固定至 commit `6b030b73a7fa1e035e44bf1b262d7a9cbebe0728`（2026-09-21），并回读确认 time_sync.rst、MID-360 protocol v1.4.12、HMS 三文件 blob SHA 与当前 master 一致。LinuxPTP 手册仍为滚动文档，目标 JetPack 安装版本未采集，必须在目标板记录 `ptp4l -v`/`phc2sys -v`。本轮只新增设计/runbook；未在目标 Orin 执行命令、未抓包、未构建/测试/仿真/实机验证，N1 继续进行。


- 2026-11-25 / v0.3.129：深化 doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md §13–15。Livox 官方 MID-360 通信协议与 Time Synchronization 文件确认 PTP v2.0 UDP/IP 路径采用 two-step Sync/Follow_Up + E2E Delay_Req/Delay_Resp，MID-360 为 PTP Slave；PTP 优先于 GPS、多 master 不支持，gPTP 是独立 L2/802.1AS 模式且设备状态无法区分 PTP/gPTP，官方不建议两者同时存在。同步源状态字段包括 time_sync_type、last_sync_time、time_offset=t0−t1、local_time_now、powerup_cnt；HMS 0x0402/0403/0405/0406/040A 可用于识别 PTP 停止、版本错误、同步异常、精度低和 PTP+gPTP 并存。重要修正：点云/IMU UDP 数据流默认 Unicast 且可 Multicast，不代表 PTP 同步报文同样采用 Unicast/Multicast；PTP 寻址、UDP 端口、domain/profile、VLAN、TTL 和 interval 仍必须抓包确认。基于已知 E2E 合同，Cisco Default Profile 可作为条件性兼容候选，Power Profile peer_delay 不匹配当前 PTP 路径。补充 NVIDIA AGX Orin P3737/MGBE 载板边界、32GB DevKit PHC 可用案例与 64GB DevKit ptp4l TX timestamp timeout 单案例，明确 ethtool 能力声明不等于实际 ptp4l 运行成功；以 LinuxPTP UDPv4/E2E/two-step/hardware timestamp 建立实验起始配置，新增 TIME-041..046。仍未取得 PTP packet capture，未在本项目 64GB 目标板运行 ethtool/ptp4l/phc2sys，未做同步失锁/恢复或交换机实验；无代码、接线、构建、测试、仿真或实机验证，N1 继续进行。

- 2026-11-25 / v0.3.128：扩展 doc/Navigation/16 §13–14，完成 PTP 网络交换设备初审。Cisco 官方资料确认 IE3x00/IE3400/IE3500/IE9300 的 multicast-only、BC two-step、TC one-step→two-step 转换、Default Profile delay_request 与 Power Profile peer_delay/TLV 约束；Cisco 公布的 BC/TC per-hop 指标仅作为对应平台参考。Microchip LAN9668/EVB-LAN9668 可配置 BC/TC/Master/Slave，PHY 支持 PTP hardware timestamp，评估板提供 DPLL/1PPS 接口，但评估板不等于量产交换机。新增 TIME-037..040，要求先确认 MID-360 实际 multicast/unicast、delay mechanism、one/two-step、VLAN，再决定交换机兼容路线；不批准采购。实际 NIC PHC、MID-360 报文、交换机端到端误差和路径切换均未实测；无代码、接线、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.127：在 doc/Navigation/16 §11–12 完成器件级规格二次核验。将 SecureSync 2400 内置双端口 PTP（Master/Slave）与 1204-32 单端口 Master-only PTP 选件分开；30 ns（3σ）仅限 crossover cable 条件。补充 TimeProvider 4100 Release 2.2 系列级接口/振荡器摘要，明确不能据此假设某个 SKU 含全部选件。按 ZED-F9P Integration Manual R16 纠正 TIM-TP 是 next-pulse label 的时序：T1 后发出的 TIM-TP 指向 T2，NAV-PVT 可能对应 T1；1Hz TIMEPULSE 在失锁时仍可输出但 TOW alignment 不再保证。补充 epoch/pulse/validity/generation/calibration 关联键与 TIME-033..036。ADR 仍 PROPOSED / NOT DECIDED；无设备、接线、代码、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.126：新增 `doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md`，比较 GNSS-disciplined PTP Grandmaster 与 PPS+epoch/time-label fanout 的器件级架构。核对 MID-360 PTP v2.0 UDP/IP、gPTP L2、PPS+GPRMC、PTP 优先级和 v2.1/混用限制；核对 ZED-F9P TIMEPULSE/UBX-TIM-TP 与完整系统校准建议；对照 Microchip TimeProvider 4100 和 Safran SecureSync 2400/1204-32 的 PTP profile、冗余与 oscillator-dependent holdover 条件，避免把单机/选件指标外推为端到端保证。候选建议 A 优先进入下一轮设计、B 保留独立备选/测量路径、C 仅降级；ADR 仍 PROPOSED / NOT DECIDED。新增 TIME-022..032。目标 GM 选型/报价、F9P 实际输出、Orin PHC/交换机、MID-360 失锁切换、Color H01R1 trigger/strobe、本体时钟与量化误差预算均待实物/授权；无代码、接线、构建、测试、仿真或实机验证。
- 2026-11-25 / v0.3.98：在 `doc/Navigation/13_zed_f9p_utc_gps_time_mapping_audit.md` §10 进一步追踪固定 driver 的实际扩展路径：NAV-TIMEUTC 当前采用 header payload parser、ubx_nav.hpp FrameComms/dispatch、ublox_dgnss_node.cpp publisher 三层；新增 NAV-TIMELS 还必须登记显式 ROSIDL message list。确认 libusb hotplug callback 由 10ms handle_usb_events timer 的 event processing 路径调用，attach/detach 会同步调用 node callback；UBX ingress callback 记录 rclcpp::Clock().now() 并向 ubx_queue_ push，UBX consumer 属于另一 callback group，且当前 size/front 读取未持有 queue mutex。指出不同 MutuallyExclusive callback groups 在 MultiThreadedExecutor 下不自动互斥，裸共享状态和 queue 读取需线程安全 Gate；提出 process_session_id、connection_generation、每帧 generation/sequence、同序 lifecycle event queue、detach invalid barrier 和 snapshot+event stream 设计。未确认实际 deployment 使用多线程 executor，也未运行 TSAN/USB stress；风险仅静态条件性证据，不宣称复现 bug。更新 TaskPlan 下一步。
- 2026-11-25 / v0.3.97：进一步对照固定驱动消息定义与 u-blox ZED-F9P Interface Description UBX-18010854 R07 / Integration Manual UBX-18010802 R12，纠正 §12 原先将 NAV-TIMEGPS 作为优先时间映射方案的表述。确认 NAV-PVT 已提供 valid_date/valid_time/fully_resolved、confirmed_avail/date/time 和 nano；NAV-TIMEUTC 提供 valid_tow/valid_wkn/valid_utc/utc_std 但 valid_wkn 只是标志、没有 week 数值；NAV-TIMELS 提供 currLs/validCurrLs/srcOfCurrLs，可作为当前 GPS−UTC offset 候选，但默认来源可能过期且 unknown 不可信；NAV-TIMEGPS 在 u-blox 9 protocol 27.11 定义 week/fTOW/leapS，但 Integration Manual 推荐 UTC 时间作为可靠绝对时间来源。固定驱动已支持 PVT/TIMEUTC/STATUS，但缺 TIMELS 与 connection-generation event。新增 `doc/Navigation/13_zed_f9p_utc_gps_time_mapping_audit.md`，明确 UTC+leap-second→GPS week/TOW 算法边界、精确 iTOW join、负 nano/sec=60 处理、source validity、驱动最小扩展和测试矩阵；并在 §12 增加修正说明、更新 Navigation README 和 TaskPlan 下一步。证据为固定上游源码与公开协议/集成手册 E1/E2，设计为 E3；目标板卡 firmware/protocol、真实设备日志、mapper 实现与测试均未完成。
- 2026-11-25 / v0.3.96：固定审计 ZED-F9P 候选驱动 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的 NAV-STATUS/NAV-TIMEUTC/NAV-PVT 消息、NAV parser registrations、USB input callback 与 hotplug attach/detach。确认 NAV-STATUS 提供 uint32 `msss`（milliseconds since Startup/Reset）但没有持久 boot/session ID；NAV-TIMEUTC 有 `valid_wkn` 标志和 UTC calendar 字段但没有 GPS week 数值；固定驱动未发现 NAV-TIMEGPS message/parser/publisher；USB detach/attach 只更新内部 readiness/parameter state，没有向 ROS adapter 发布 connection generation event；UBX ROS header.stamp 来自 USB 输入回调的 `rclcpp::Clock().now()`，不是 receiver time 或 steady freshness。新增 `doc/Navigation/12_zed_f9p_receiver_generation_evidence_audit.md`，明确不能用 msss 下降单独判定 reboot，提出驱动扩展 NAV-TIMEGPS + connection lifecycle interface 或验证 UTC/leap-second-aware mapper 两条路线；在真实设备证据前 generation mapper 必须 fail-closed。更新 Navigation README 与 TaskPlan。固定源码 E1/E2、设计建议 E3；未连接真实接收机、未运行 bag/HIL/实机测试。
- 2026-11-25 / v0.3.95：新增 `doc/Navigation/11_gnss_generation_and_reset_coordinator_design.md`，把 GNSS generation 判定与跨组件 reset 设计细化为可实施合同：ReceiverClockEvidence 输入、CONTINUOUS/NEW_GENERATION/AMBIGUOUS 决策、week rollover 与 reboot 区分、generation controller 状态机、ResetCoordinator 串行事务/ACK/idempotency/fail-closed、EpochFence 消费规则及确定性测试矩阵。特别规定连续 GPS week rollover 不应无故重置 Joiner/Gate generation；iTOW 倒退单独不足以判定 reboot；平台物理停车 ACK 与 ROS reset ACK 分离。更新 Navigation README 索引与 TaskPlan 下一步。仅 E3 设计规格，未实现 coordinator/mapper/adapter，未修改 package metadata；真实 ZED-F9P 时间映射与 boot evidence 仍待驱动源码和设备日志验证。
- 2026-11-25 / v0.3.94：完成 v0.3.93 新增 Gate/Joiner reset 测试的源码 API 交叉核对；Gate 的 `reset()`、recovery counter、`RECOVERING` reason 与 observation 字段，Joiner 的 `reset()`、`begin_generation()`、generation fence、pending/retired/lifetime eviction counter 均与实际实现吻合。通过 GitHub Actions API 精确查询 push run，确认 GNSS quality gate CI：commit `33919e40cd2e586ec850379e767e835ad8ea8ff8` run `45574153276`、commit `7a001103a8e368f6eed1e8dd225e174e71465277` run `45574226464`，两次均由 Humble/Jammy 与 Jazzy/Noble 两个 job 成功完成（Build and test GNSS quality package step success）；相应 ROS 2 package CI 两次亦成功。此为 CI 证据，不等于 Jetson Orin、真实 ZED-F9P、bag/HIL 或实机验证。更新下一步为设计 generation controller / ResetCoordinator / EpochFence 的纯算法边界；正式代码仍受 SPDX license 与 maintainer metadata 确认 Gate 约束，未修改 package metadata、未增加 ROS 依赖。
- 2026-11-25 / v0.3.93：为 GNSS core 的 Gate/Joiner reset 行为补充两组 unittest 回归测试。Gate 测试覆盖显式 reset 清除 recovery counter 与 jump reference，并确认新 generation 的低 source timestamp/位置不会被旧 reference 错误拒绝；Joiner 测试覆盖 reset 清空 pending/retired、保留 lifetime eviction counter、显式 begin 新 generation 后拒绝旧 generation callback 且不污染新 cache。提交时测试尚未运行；其后 Humble/Jammy 与 Jazzy/Noble CI 结果见 v0.3.94 记录。未改 package metadata、未实现 coordinator、未增加 ROS dependencies。\n\n- 2026-11-25 / v0.3.92：追加 10 专题文档 §23，静态核对 GNSS core 的 ament_python packaging 与测试工程。确认默认 runtime 仅 setuptools、测试采用 unittest.TestCase 并由 setup.cfg 配置 pytest 收集；无 pyproject.toml/requirements.txt，Python 版本矩阵未声明；package.xml/setup.py license=UNSPECIFIED，maintainer email 为示例占位。确定现有 core 可容纳 transport-independent coordinator，但正式代码/发布前需治理确认；本轮不更改 metadata、不引入 ROS runtime dependencies、不创建代码。无 colcon/pytest/unittest 执行证据。\n\n- 2026-11-25 / v0.3.91：追加 10 专题文档 §22，完成 GNSS/LIO/EKF/Nav2 逐事件 reset transition table 与 GNSS core reset API 对照。源码确认 Gate.reset 清除恢复/跳变参考；Joiner.reset 清空 epoch cache/order 并要求显式 begin_generation，但累计 diagnostics counters 保留；begin_generation 不负责验证 GPS week/reboot。识别 Gate source_clock_id 自动 reset 与 Joiner 显式 generation fence 的行为差异，规定 coordinator 必须统一 generation 权威。定义 FIX→FLOAT、receiver reboot、week rollover、clock ambiguous、LIO/local EKF reset、global datum、ROS clock rewind、Costmap stale 的前置条件、epoch 变化、reset 顺序、ACK 与失败动作，并给出 GNSS 子事务的 exactly-once 发布合同。仅静态源码与 E3 设计证据，未重跑测试、未实现 ROS adapter/coordinator、无硬件验证。\n\n- 2026-11-25 / v0.3.90：新增 10 专题文档 §21，形成跨组件 Epoch/Reset Coordinator 设计合同。区分 estimator_epoch、local_odom_epoch、gnss_receiver_generation、map_epoch 与 reset_transaction_id；明确 UBX joiner/RTK gate/time mapper、Point-LIO、local/global EKF、地图层、Nav2 与平台安全层的 reset ownership；定义 GNSS quality downgrade、receiver reboot/week remap、LIO reset、local odom discontinuity、global datum change、ROS clock rewind 的最小影响范围；设计串行事务状态机、跨节点 generation fencing、logical atomic visibility、ack/drain/warm-up/commit 与 fail-closed abort；给出 transport-independent 数据契约和 10 类纯算法测试。仅 E3 项目设计合同，未实现 coordinator/ROS adapter，未新增构建、bag、HIL 或实机证据。\n\n- 2026-11-25 / v0.3.89：继续静态审计本项目 `robodog_gnss_quality` 的 `quality_gate.py`、`ubx_epoch_joiner.py`、`ubx_nav_pvt.py` 与测试。确认现有 core 已覆盖 RTK Fixed fail-closed、host freshness、source monotonicity、坐标/covariance/uncertainty/3D jump 与恢复滞回；四路 UBX exact-iTOW pairing、bounded cache、stale/late/conflict/duplicate 防复活、显式 receiver generation/reset 和 NED→ENU covariance cross-term 变换。枚举现有 30 个 Gate tests + 17 个 joiner tests（本轮未重新运行）。识别缺口：GPS-week/receiver time mapper、跨 joiner+gate+EKF 的原子 reset coordinator、ROS diagnostics/quality status、NavSatFix 与 ACCEPTED epoch 原子关联、组合级 property/fuzz/设备时钟测试。追加 10 专题文档 §20，未修改 package license/maintainer 占位信息。仅静态源码/测试证据，无新增 CI、设备或 bag 验证。\n\n
- 2026-11-25 / v0.3.88：固定 Navigation2 Jazzy `c704655...` 的 Costmap2DROS、PlannerServer、ControllerServer 与 robot_utils 源码，追踪 pose/TF lookup 失败传播。发现 Costmap `updateMap()` 获取 robot pose 失败时只跳过当前更新周期，不会显式把 LayeredCostmap current 置 false，因此 plugin current 不能代表定位有效；Planner TF 起点失败映射为 TF_ERROR 并终止规划，Controller pose 失败映射为 TF_ERROR、发布零速度并终止 FollowPath，但零速度不构成底层停车确认。Nav2 不原生消费 LIO health、EKF measurement age/covariance、GNSS receiver generation 或 estimator epoch。向 10 专题文档追加 §19，形成故障传播矩阵与项目级 validity/动作状态机；并确认 GNSS core 包 license/maintainer metadata 仍需项目治理确认。仅 E2 固定源码与本仓库静态证据，无新增构建、bag、仿真、HIL 或实机验证。\n\n2026-11-25 / v0.3.87：继续固定 robot_localization Jazzy `fea7fc3...` 源码，追踪双 EKF TF 生成与 reset 实现。确认 `world_frame=odom` 直接发布 `odom→base_link`；`world_frame=map` 需在同一时间查询 local `odom→base_link`，再计算 `map→odom`，global EKF 不应与 local EKF争抢同一 TF。显式 reset 清理本实例 measurement queue/history、TF buffer、per-topic timestamps 和 filter state，但不协调另一个 EKF、LIO/GNSS epoch 或 Nav2 状态。`reset_on_time_jump` 参数虽声明，回调 reset 分支仍注释；重复 stamp 可接受、旧 stamp 丢弃。发现 `validateFilterOutput()` 检出 NaN 后当前周期仍未通过该返回值阻止发布，且 sensor-timeout prediction 的输出 stamp 不能证明有新传感器观测。核对 `robodog_gnss_quality` package metadata：仍是纯 ament_python core，无 ROS dependencies/entry point，license=UNSPECIFIED、maintainer email 为示例占位值；ROS adapter 前必须补齐可核验许可/维护者信息与实际驱动消息契约。追加 10 专题文档 §16–18。仅 E1/E2 固定源码与本仓库静态证据，无新增构建、bag 或硬件验证。

- 2026-11-25 / v0.3.86：固定 Point-LIO 与 robot_localization Jazzy 源码继续审计 tracking health/reset/lagged data。Point-LIO `is_initialized_` 不代表 tracking valid；LiDAR/IMU 时间回退仅 log+return，队列未清理；`flg_reset` 在固定文件中未见置位，`ImuProcess::Reset()` 不重置 ESEKF/map/TF/时间 epoch。robot_localization 对每 topic 旧 stamp 丢弃、duplicate stamp 接受；跨 topic lag 可 history replay，但 history 不足时失败后仍继续处理；`sensor_timeout` 只预测不失效；`reset_on_time_jump` 当前仅声明且处理分支注释。确认项目已有 `robodog_gnss_quality` 纯算法 core 和 UBX 四路精确 iTOW joiner，缺 ROS adapter/time mapper/diagnostics/NavSatFix publisher。追加专题文档 §12–15，定义 health/reset contract 与新增验证 Gate。证据仅固定源码静态审计，未新增项目构建、bag 或硬件验证。
- 2026-11-25 / v0.3.85：继续深入固定 Point-LIO vendored IKFoM MTK manifold，确认 SO(3) `boxplus/oplus` 使用右乘 `R·Exp(δθ)`，`boxminus` 使用 `Log(R_otherᵀ·R)`，旋转 covariance 因而处于右侧局部切空间；gravity S2 为 DOF=2、DIM=3，而 ESEKF covariance 使用 24 维 ambient 表达。结合 state field 顺序与 `P_init` block offsets，进一步固定 `kf_input` 的候选索引：position 0–2、rotation 3–5、LiDAR-IMU extrinsic rotation 6–8、translation 9–11、velocity 12–14、gyro bias 15–17、accel bias 18–20、gravity ambient block 21–23。明确 gravity covariance 必须按 S2 约束投影到当前切平面，不能直接当作普通三维向量 covariance；所有索引仍须以项目 adapter 编译期/运行期断言和单测最终验收。更新 10 专题文档；仅固定上游源码证据，不代表项目已实现或验证。

- 2026-11-25 / v0.3.84：继续 N1/N3 状态估计接口审计，固定检查 Point-LIO `e7ff034...` 的 `estimator.h`、`laser_mapping.cpp`、默认 YAML 与 vendored IKFoM ESEKF，以及 `robot_localization jazzy-devel` SHA `fea7fc3...` 的 EKF/navsat_transform 实现。确认默认 `use_imu_as_input=true` 时 Point-LIO 使用 24 维 `kf_input`；IKFoM 有 `get_P()` covariance accessor，内部状态字段顺序为 pos/rot/extrinsic rot/extrinsic trans/vel/bg/ba/gravity，publisher 未导出 P；默认 IMU-input 分支 angular twist 保持消息默认值。确认 robot_localization EKF 对 measurement covariance 小于 `1e-9` 的对角元素设下限，故零 covariance 会带来过度信任风险；sensor_timeout 只预测、不提供传感器健康门控；smooth_lagged_data 可回滚重放延迟观测。navsat_transform `gpsFixCallback()` 只拒绝 STATUS_NO_FIX 和 NaN，直接复制 position covariance，未执行接收机 RTK FIX/FLOAT、差分龄期或 covariance_type 质量分级，必须由 GNSS adapter 前置门控。补充 covariance 的 SE(3)/SO(3) 映射、lever-arm、IMU 信息相关性、3D EKF 和双滤波 TF ownership Gate。更新 10 专题文档；仅 E1/E2 源码审计，无本项目构建、bag 或硬件验证。

- 2026-11-25 / v0.3.83：继续 N1，固定审计 CTU-MRS Point-LIO、MRS estimator plugin、MRS UAV StateGeneric/StateEstimator 与 robot_localization Jazzy。确认 Point-LIO 算法核心对 MRS 的依赖集中在节点/参数/pub-sub/timer/TF 等 middleware wrapper，原则上可用原生 rclcpp/tf2_ros 替换；MRS plugin 本身是 MRS UAV StateGeneric 插件，订阅硬件 API 姿态/角速度并组合 lateral/altitude/heading 子估计器，不是 Point-LIO Odometry adapter。源码审计发现 Point-LIO Odometry 未写 pose/twist covariance；默认 `use_imu_as_input=true` 时 angular twist 未由 `set_odomtwist()` 赋值；输出 child frame 为 `uav_name/point_lio_body`，不能未经外参验证等同 `base_link`，TF 默认关闭。确认 robot_localization Jazzy 是候选 EKF/UKF + navsat_transform 融合基线，但需处理 RTK quality/heading、协方差、IMU 相关性和 TF ownership。新增 `doc/Navigation/10_point_lio_decoupling_and_state_interface_audit.md` 并更新导航索引。仅 E1/E2 上游证据；未运行项目构建、bag 回放、Orin 或实机测试。

- 2026-11-25 / v0.3.82：补充追踪 CTU MRS reusable CI，确认下游 workflow 使用 `ctumrs/ros_jazzy:latest`，分别运行 AMD64 与 ARM64 build。Point-LIO 固定 commit `e7ff034328b263ab92b06252d91acba1dd969b6d` 的 run `24843451862` 两架构均成功；Estimator Plugin `b43af57300b43a29ab6bfa1c68a9442fb869cea1` 的 run `21216131865` 两架构均成功；MRS core run `33400579110` 两架构均成功，但其测试 SHA `0f3e329...` 早于当前审计头 `ef9de2a...`。修正先前“Jazzy/ARM64 matrix 未证实”的表述：上游已有 Jazzy AMD64/ARM64 CI 成功证据，但不是 Orin 实机，也不能证明当前 MRS core HEAD 的全部依赖树通过。进一步固定审计 Estimator Plugin CMake/package.xml，确认其依赖 `mrs_uav_managers`、`mrs_uav_state_estimators`、`mrs_lib`，证实与 MRS UAV estimator plugin 接口耦合。更新 09 审计文档和 TaskPlan。

- 2026-11-25 / v0.3.81：继续 N1，固定审计 Livox Driver 2 `21445540f0d100dc86a7e6df312dd70bbdb4afdf` 的 `lddc.cpp`，确认 CustomMsg `header.stamp` 与 `timebase` 同源于 `pkg.base_time`，每点 `offset_time` 为相对首点的纳秒偏移；PointXYZRTLT PointCloud2 timestamp 则写入每点绝对时间值，不能混用。进一步追踪 Point-LIO `callbackIMU()` / `sync_packages()`，确认 `time_lag_imu_to_lidar` 修正值用于 last_timestamp_imu gate，但入队和积分消费仍是原始消息时间戳，存在时间轴不一致风险。审计 MRS Point-LIO Core `ef9de2a55b43e492aec6e20bcab113973b9390a2`：ament metapackage 依赖 point_lio 与 estimator plugin；gitman 对 Point-LIO/Plugin/Driver 使用浮动 ros2 branch；CI 委托 reusable workflow，尚未确认 Jazzy/ARM64 matrix。明确 Point-LIO CustomMsg 输入需 Driver `xfer_format=1`。新增 `doc/Navigation/09_mid360_timestamp_and_point_lio_integration_audit.md` 并更新索引。未取得项目实际 bag，未运行构建/回放/Orin/实机验证；证据限 E1/E2。

- 2026-11-25 / v0.3.80：继续 N1，固定审计 `ctu-mrs/point-lio @ e7ff034328b263ab92b06252d91acba1dd969b6d` 与 `hku-mars/FAST_LIO @ 7cc4175de6f8ba2edf34bab02a42195b141027e9`。确认 CTU ROS2 Point-LIO 将 Livox CustomMsg offset_time 转为毫秒，按点时间推进/更新状态并将点变换到 world；其 body cloud 未做 scan-end deskew，world cloud 输出不保留逐点时间；IMU lag 参数疑似未贯穿同步消费端，CustomMsg.timebase 未显式读取。FAST-LIO2 官方实现执行 IMU 前向传播与反向逐点 scan-end deskew，但其官方仓库为 ROS1/catkin，不可直接用于 Jazzy。两项目 LICENSE 文件为 GPL-2.0 而 package.xml 声明 BSD，形成许可冲突；Point-LIO ROS2 fork 另依赖 MRS libs，Jazzy/ARM64 构建未证实。新增 `doc/Navigation/08_point_lio_fast_lio2_audit.md` 并更新专题索引。上述均为 E1/E2 上游证据；本项目未编译、未回放、未在 Orin/实机验证。

- 2026-11-25 / v0.3.79：继续在 nav 分支开展跨子系统数据链审计。固定 Livox ROS Driver 2 commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf`，确认 MID-360 CustomMsg 含 timebase/逐点 offset_time，PointXYZRTLT PointCloud2 含逐点 timestamp；固定 elevation_mapping_cupy ROS2 branch commit `d9e1c9fe42ea3d463519333a443da99f680adde8`，追踪 PointCloud2 parser、整帧 header stamp TF 查询、XYZ-only 融合与 GridMap 发布，确认默认路径不会保留 Livox 逐点时间且本节点不做逐点 deskew；审计 grid_map Jazzy `d9614992e36c66d3fe67d9125ca105a0a47676fe` 的多层 2.5D 容器与转换能力，以及 legacy traversability_estimation `14d24c059e1c43466aadf328280adf6394d78039` 的 slope/roughness/step/normal/footprint 过滤概念。识别 Jetson Orin AGX + MID-360 的 elevation_mapping_cupy FPS 下降 issue #137 仍 open；v2.2.0 性能验证使用 RTX 4090，不能外推为 Orin 通过。新增 `doc/Navigation/07_mid360_elevation_traversability_audit.md` 并更新专题索引。仅 E1/E2 上游证据，未在本项目编译/运行/实机验证。

- 2026-11-25 / v0.3.78：继续 N1，固定 Navigation2 Jazzy commit `c7046550547d382a5186d106b0895eda02485d7c`，完成 Costmap current 状态从 LayeredCostmap 到 PlannerServer/ControllerServer 的消费端追踪。Planner 默认 `costmap_update_timeout=1.0s`，规划 Action 入口等待 global_costmap current，超时返回 TIMEOUT；Controller 默认 0.30s，在每个控制循环计算前等待 local_costmap current，超时发布零速度并以 CONTROLLER_TIMED_OUT 终止 FollowPath。明确 current Gate 不等于逐消息 freshness、动态障碍质量或实际底层停车确认；仿真时钟暂停/跳变仍需运行验证。新增 `doc/Navigation/06_costmap_health_and_consumers_audit.md`。仅 E2 上游源码证据，未运行 ROS/仿真/实机。

- 2026-11-25 / v0.3.77：继续 N1，追踪 Costmap2DROS 与 LayeredCostmap：Costmap2DROS 通过独立 std::thread + WallRate 更新；getRobotPose 失败时本周期不更新；update_frequency 与 publish_frequency 分离；LayeredCostmap 按配置顺序执行 plugin updateBounds/updateCosts，filters 在 plugin 之后处理；isCurrent() 对所有启用 plugins/filters 做 AND 聚合。补充指出 current 聚合存在不等于 Planner/Controller 每次决策都会检查，消费端调用点仍需源码核验。审计追加至 doc/Navigation/05_sensor_to_costmap_observation_audit.md，提交 6421d3d1。仅 E2 源码证据，未运行验证。

- 2026-11-25 / v0.3.76：继续 N1，固定 Navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c，审计 ObstacleLayer/VoxelLayer/ObservationBuffer：确认 PointCloud2 原生输入、x/y/z 字段读取、TF MessageFilter、sensor-data QoS depth 50、marking/clearing、height/range filtering；确认 expected_update_rate=0 时 ObservationBuffer 不检查 stale；VoxelLayer 有限 z_voxels 最终仍投影为二维 Costmap；默认 YAML 的 local/global Costmap 和 Collision Monitor 仍使用 LaserScan /scan。新增 doc/Navigation/05_sensor_to_costmap_observation_audit.md，提交 834136a2。结论仅为 E1/E2 源码审计，不代表 MID-360/双目接入或运行验收。

- 2026-11-25 / v0.3.75：继续 N1，固定 Navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c，源码追踪 NavigateToPoseNavigator、goal_pose 订阅、BT XML 选择、ComputePathToPose/FollowPath BT action client、PlannerServer 的 compute_path_to_pose/compute_path_through_poses action server、Global/Local Costmap2DROS 和独立 NodeThread；确认 FollowPath BT 节点可根据 blackboard path/plugin ID 变化更新 action goal。审计追加至 doc/Navigation/04_nav2_bringup_interface_audit.md，提交 f9d42d4a。仍属 E1/E2，不代表运行图或机器人执行验收。

- 2026-11-25 / v0.3.74：在 nav 分支完成 N1 中 Nav2 bringup 与运动命令链首轮源码审计：固定 navigation2 Jazzy commit c7046550547d382a5186d106b0895eda02485d7c；追踪 navigation_launch lifecycle nodes、controller/behavior→cmd_vel_nav→velocity_smoother→cmd_vel_smoothed→collision_monitor→cmd_vel；核验 Controller Server FollowPath server、odom/TF、costmap update timeout 和失败零速度路径；核验 Velocity Smoother 双 Twist 输入、OPEN_LOOP/CLOSED_LOOP 与 velocity timeout；核验 Collision Monitor source timeout 触发 STOP 及 LaserScan 示例源限制。新增 doc/Navigation/04_nav2_bringup_interface_audit.md，提交 4298dd67。只属于 E1/E2 源码证据，未运行 ROS 集成或实机测试。

- 2026-11-25 / v0.3.69：用户纠正研究目标，正式将范围从“Nav2 专项”扩展为“完整机器人导航模块”；Nav2 明确降为 N6 子系统。固定专项纪律：研究/文档/代码/测试仅在 nav 分支开展，N9 验收前不合并 main。新增 doc/Navigation/README.md、00_system_architecture_and_scope.md、01_end_to_end_dataflow_and_interfaces.md；重写 doc/Nav2/README.md 明确其子系统定位。当前属于 N0 研究框架，尚未完成源码级深研、ROS 集成或硬件验证。首轮提交：Nav2 README 042f4000；Navigation README 7234a0ae；架构文档 d4e862df；数据流文档 8db9087f；TaskPlan 目标纠正 a3dffc63、回填 291ee40f；N0 上游基线/术语/证据登记 424317c3；N1 ROS 接口契约 10b0bbd6；Navigation 目录索引更新后续提交。

- v0.1–v0.3.54：见 [TaskPlan-History-2026-11-24.md](docs/history/TaskPlan-History-2026-11-24.md)。
- v0.3.55–v0.3.66 完整快照：见 [TaskPlan-Snapshot-v0.3.66-2026-11-25.md](docs/history/TaskPlan-Snapshot-v0.3.66-2026-11-25.md)。
- 2026-11-25 / v0.3.68：Nav2 专项首轮研究文档已写入 doc/Nav2/（架构、生命周期/任务流、生产者消费者矩阵、Costmap、算法、硬件软件模块、四足安全、验证路线）；属于设计文档，不代表 ROS 集成/仿真/实机验收。提交：archive 5c7bc4b6；TaskPlan 初始保存 080d3931；Nav2 文档 commits 11d97882、98dba2c4、1ce5231a、41bad402、65290550、60342d48、b6034826、a53b5ea3、3c38c112。

---


- 2026-11-25 / v0.3.70–v0.3.72：完成 N0 范围/架构/术语/证据基线并进入 N1。新增上游仓库基线登记（Nav2 Jazzy c7046550、robot_localization jazzy-devel fea7fc3d、slam_toolbox Jazzy f84dad92、image_pipeline Jazzy 6c3df309、grid_map ROS 2 0ece1b53、ros2_control Jazzy c3f7a299）；记录 elevation_mapping 仓库归档状态、traversability_estimation 404 等风险，不将未验证项目列为依赖。固定 common_interfaces Jazzy commit a941f14b，核验 Imu/Odometry/PointCloud2/TwistStamped，以及 Nav2 NavigateToPose/FollowPath Action 字段与语义。新增 doc/Navigation/02_subsystem_inventory_and_evidence_register.md、03_ros_interface_contracts.md；README 索引提交 8a06637e；TaskPlan 本轮更新提交 09d21408。以上是源码/接口研究证据，不代表节点运行、构建或硬件验证。


- [~] N1 本轮新增 ZED-F9P UTC→GPS mapper 工程化设计（`doc/Navigation/14_zed_f9p_utc_gps_mapper_patch_plan_and_test_vectors.md`）：将实现拆分为纯算法层（UTC civil/nano、GPS epoch/week、NAV-TIMELS typed model、exact-epoch mapper、clock identity）与后续 ROS driver adapter；明确 NAV-TIMELS 24-byte parser/ROSIDL/dispatch/publisher 插入点、process session/connection generation/queue sequence 有序 lifecycle fence、跨 callback group 线程安全和 fail-closed 条件。定义 GPS epoch/week 边界、负 nano 跨日历借位、2016 正闰秒连续性、NAV-TIMELS validity/source、PVT/TIMEUTC flags、exact iTOW/session join、reconnect/sequence gap/monotonicity 等 synthetic test vectors；二次核对 R07 原始 bitfield 图后确认 NAV-TIMELS bit 0=validCurrLs、bit 1=validTimeToLsEvent，bit 2..7 reserved；补充 flags=0x00/0x01/0x02/0x03 语义及 signed currLs/timeToLsEvent 的 byte-level raw fixtures；锁定 NAV-TIMEUTC valid flags mask 0x01/0x02/0x04、reserved 0x08、utcStandard 高四位；并按现有 frozen dataclass/显式异常风格定义纯算法 API 草案与 parser/normalizer/mapper 职责边界；新增 NAV-TIMEUTC byte 19 的 validTOW/validWKN/validUTC/utcStandard 独立 mask vectors，明确 raw decoder 与 source policy 分层。向量为规格，不是测试运行结果；未修改代码、未运行单测/CI、未读取真实接收机。目标 F9P MON-VER、NAV 输出配置、leap-second source allowlist/staleness 阈值和 package license/maintainer 仍为 Gate。
- 2026-11-25 / v0.3.118：继续 N1 的 GLONASS UTC 时间接口审计。读取 GLONASS ICD L1/L2 Edition 5.1 (2008) 的 UNAVCO PDF 镜像，核验 §3.3.3、§4.5、Appendix 2：旧 FDMA 时间与 UTC(SU) 关系、τc/τGPS、B1/B2 符号约定、KP 季度闰秒通知，以及闰秒切换期间旧/新 UTC 与星历并用要求。发现俄罗斯工业和贸易部 2026-01-30 №362《俄罗斯联邦无线电导航计划》公开文本明确提出双尺度迁移/兼容路线：现有 FDMA 保留旧“可校正秒”时间信息，新 CDMA 信号需传递旧尺度和连续 UTC 两套时间信息，时间频率保障体系也需同时支持两种尺度。该计划早于 CGPM Resolution 5 (2026)，当前通过 Garant 副本读取，尚未完成官方门户原件回读；因此将结论从“迁移政策未知”修正为“国家规划路线已公开，但 CDMA ICD 字段映射、控制段实施时序、UTC(SU) realization 和接收机行为仍未验收”。Rosstandart 官方页面确认 ГОСТ Р 8.930-2016 当前仍标记有效，但其 2016 年版本不能证明新制度实现。新增 GNSS-UTC-IF-017..020，覆盖 FDMA legacy-only、CDMA dual-scale schema、迁移边界连续性与 receiver capability fence。更新 doc/Navigation/14 §4.19.6 和 TaskPlan；仅静态资料审计，无代码/测试实现、无 ZED-F9P raw frame、无仿真或实机验证。

- 2026-11-25 / v0.3.119：深化 GLONASS CDMA 时间字段审计。UNOOSA/ICG《GLONASS Timescale Description》给出 L1/L3 CDMA Type 10 的卫星时间→GLONASS 系统时间参数 τj/γj/βj 与 GLONASS 系统时间→UTC(SU) 参数 τc/τ̇c 的独立位段；Roscosmos 核准签字的 SHD ECD (2020) §5.5、§7.6 明确旧 UTC(SU)/GLONASS TSSS 为 stepped/correctable time scale，并描述闰秒期间 old/new ephemeris 与时间并用。进一步读取 Russian Space Systems CDMA L1 ICD Edition 1.0 (2016) 可访问副本，核验 Type 25 具有 B0/B1/B2（UT1−UTC(SU)）和 UTC−TAI（UTC(SU)−TAI）字段；KP/A 与 Type 1/2 anomalous strings 仍定义旧 ±1 s 闰秒校正。由此明确 2016 CDMA ICD 不等于 2026 国家规划提出的未来 CDMA 双时间尺度实现；新版 continuous UTC 字段/版本/历元/有效标志仍未知，禁止复用旧 UTC−TAI。新增 GNSS-UTC-IF-021..026。资料来源包括 UNOOSA/ICG 官方公开文件、Roscosmos 核准签字的 2020 SHD ECD PDF，以及非官方托管的 2016 L1 ICD 副本（原 RKS 发布线索可追溯但未完成官方原件哈希/签章回读）。未实现代码/测试，未取得原始导航比特流或 ZED-F9P 接收机证据。

- 2026-11-25 / v0.3.120：完成 ZED-F9P 对 GLONASS CDMA 能力的厂商规格核验。u-blox ZED-F9P-01B Data sheet UBX-17051259 R09（2023-03-24）与 ZED-F9P-05B Data sheet UBXDOC-963802114-12824 R02（2024-10-16）均只列 GLONASS L1OF/L2OF，未列 L1OC/L2OC/L3OC；01B §1.5 说明 UBX-RXM-SFRBX 输出已跟踪且已解码的受支持信号导航数据，结合 Integration Manual 的完整子帧/字符串校验输出规则，确认 SFRBX 不是 RF/IQ 捕获接口，不能补足 CDMA 信号跟踪能力。明确 ZED-F9P 仍可用于 RTK/FDMA legacy 时间证据，但不能提供俄罗斯国家规划中未来 CDMA 双时间尺度广播；新增 GNSS-UTC-IF-027..030，冻结 FDMA/CDMA parser 边界并要求实际板卡 MON-VER、NAV-SIG、RXM-SFRBX、配置和 RF 链路证据。当前实际采购 SKU/固件未知；未连接硬件、未取得 raw frame；无代码、测试、仿真或实机验证。文档更新 `doc/Navigation/14` §4.19.8。

- 2026-11-25 / v0.3.121：追溯 GLONASS CDMA ICD 的官方受控版本责任链。Roscosmos Order No.324（2017-09-12，2018-01-09 登记）第 1–3 条指定 RKS 保存、发布 FDMA L1/L2 Edition 5.1 与 CDMA L1/L2/L3 Edition 1.0 受控 ICD；GLONASS-SVO EVI 目录列出 2016 年 CDMA L1/L2/L3/General Description 四份 Edition 1.0 文档，GPS World 2016 报道及 UNOOSA/ICG 资料列出 RKS 历史原始 URL。直接访问 RKS PDF 本轮超时/不可用，因此只确认责任机构和历史发布 URL，不宣称已取得受控原件；当前版本、修订日期、签章和 SHA-256 未验证。明确证据状态 PUBLIC_CATALOG_LISTED / OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，continuous UTC 新字段仍 UNSPECIFIED_IN_VERIFIED_CONTROLLED_ICD。新增 doc/Navigation/14 §4.19.9，规定四份受控文件获取、哈希/签章核验、L1/L2/L3 分别审计和向 RKS 确认双尺度修订状态的 Gate。无代码/测试/仿真/实机变更。

- 2026-11-25 / v0.3.122：进一步审计 GLONASS CDMA ICD 年份差异。GPS World 2016-12-14 报道描述 RKS 发布 draft versions 并列出四份原始 URL；GLONASS-SVO EVI 目录将 CDMA L1/L2/L3/General Description 列为 Edition 1.0 (2016)；UNOOSA/ICG 2019 WG-S 状态表则记录 ICD 1.0 for L1/L2/L3 CDMA (2017)。Roscosmos Order No.324 只确认 RKS 管理 Edition 1.0 受控版本，未写明批准日期。严谨区分 2016 历史草案公开年份与 2017 ICG 状态表记录年份；没有受控原件封面、批准/签署页、revision history 或官方哈希，不能证明两者文本相同或不同版本。对 RKS L1/L2/L3/General Description 四份历史 URL 均进行访问尝试，Web 访问层均返回不可访问/内部错误；这不证明服务器已删除或文件不存在。更新 doc/Navigation/14 §4.19.10，维持 OFFICIAL_CONTROLLED_COPY_NOT_VERIFIED，等待 RKS 受控副本或授权答复。无代码/测试/仿真/硬件变更。

- 2026-11-25 / v0.3.123：在回读 §4.19.9 时发现此前记录的英文文件名 RKS URL 并非 GPS World 2016 报道实际列出的原始下载路径；已更正为报道逐字列出的四个俄文文件名 URL（CDMA General、L1、L2、L3），并明确此前英文路径记录作废。该修正仅纠正历史链接，不代表 URL 当前可访问或受控原件已取得。无代码/测试/仿真/硬件变更。

- 2026-11-25 / v0.3.124：新增 doc/Navigation/15 全系统时钟域与传感器时间同步审计，并加入 Navigation README 索引。基于 ROS 2 Clock and Time、Linux PTP/Socket timestamping、chrony、Livox MID-360 协议/时间同步说明及 e-con See3CAM_50CUG 官方产品页，建立 GPST、PHC/PTP、CLOCK_REALTIME、CLOCK_MONOTONIC、ROS Time、LiDAR、Camera、Robot MCU 时间域边界；核实 MID-360 time_type 0/1/2、包内首点 timestamp、time_interval、PTP 优先级及诊断 offset 符号；确认 See3CAM_50CUG 产品页列出 global shutter、外部 trigger 和 6-pin GPIO，但连续双机曝光同步、触发电气参数及驱动 timestamp 语义仍未验收。提出 GNSS-disciplined PTP GM、PPS/time-label fanout、NTP 降级三类拓扑，映射 generation/uncertainty/state 模型与 TIME-001..016 测试合同。未选定最终同步拓扑；Jetson PHC、相机硬触发/时间戳、本体控制器时钟和 F9P 实际输出均需实物/授权证据。无生产代码、构建、测试、仿真或实机变更。

- 2026-11-25 / v0.3.125：深化 doc/Navigation/15 §12–13 的 See3CAM_50CUG Color H01R1 与 Jetson AGX Orin PTP 证据审计。确认 e-con 官方产品页列出目标 Color SKU、外部 Trigger、6-pin GPIO 和彩色 Datasheet/Getting Started/Extension Unit SDK 下载入口；但实际可读取电气 Datasheet 是单色 50CUGM Rev1.1/H02R1，Trigger/Strobe 数值只标注为同系列参考，不得外推到 Color H01R1。产品页说明 software-trigger 等待 HID 命令且触发前不 stream，不能替代连续双目硬件触发。NVIDIA AGX Orin 32GB Developer Kit 官方论坛用户提供 hardware TX/RX timestamp、PHC 0 的 ethtool 证据；官方平台指南说明 P3737 有 MGBE，第三方载板仍须单独适配；HTE 文档支持部分 LIC IRQ/AON GPIO 硬件时间戳，列为 Strobe 回采候选。新增 TIME-017..021。方案 A（AGX Orin MGBE + PTP GM）获得公开可行性证据，但本项目目标板/网口/JetPack/PTP servo 未验收；Color H01R1 电气与双机连续曝光同步未验收。无代码、接线、构建、仿真或硬件测试。
## 5. 文档索引

- [TaskPlan Part 1 — 架构与硬件完整设计](TaskPlan_Part-01_ArchitectureAndHardware.md)
- [TaskPlan Part 2 — 测试、风险与参考资料](TaskPlan_Part-02_TestingAndGovernance.md)
- [ADR-0001 — 传感器职责与定位架构](docs/decisions/ADR-0001-sensor-roles-and-localization.md)
- [ADR-0002 — 硬件平台选型](docs/decisions/ADR-0002-hardware-platform.md)
- [硬件接口确认清单](docs/interfaces/hardware_interface_checklist.md)
- [ROS 2 package 规划](docs/implementation/ros2_workspace_and_packages.md)
- [Lite3 bridge 接口契约](docs/implementation/lite3_bridge_interface.md)
- [Lite3 跨发行版遥测网关协议提案](docs/implementation/lite3_gateway_protocol.md)
- [R3–R5 实验原型归档与集成边界](docs/experimental/assistant_r5_reference/README.md)
- [Telemetry envelope validator](src/robodog_lite3_bridge/robodog_lite3_bridge/telemetry_contract.py)
- [Telemetry validator tests](src/robodog_lite3_bridge/tests/test_telemetry_contract.py)
- [GNSS RTK quality gate package](src/robodog_gnss_quality/README.md)
- [GNSS RTK quality gate core](src/robodog_gnss_quality/robodog_gnss_quality/quality_gate.py)
- [GNSS RTK quality gate tests](src/robodog_gnss_quality/test/test_quality_gate.py)
- [UBX-NAV-PVT 解码与 GNSS 历元配对](src/robodog_gnss_quality/robodog_gnss_quality/ubx_nav_pvt.py)
- [UBX-NAV-PVT 配对测试](src/robodog_gnss_quality/test/test_ubx_nav_pvt.py)
- [GNSS quality gate CI](.github/workflows/gnss-quality-ci.yml)
- [u-blox 四路 UBX 有界历元缓存器](src/robodog_gnss_quality/robodog_gnss_quality/ubx_epoch_joiner.py)
- [u-blox 四路 UBX 缓存器测试](src/robodog_gnss_quality/test/test_ubx_epoch_joiner.py)
- [ZED-F9P ROS 驱动评估与 iTOW 适配契约](docs/implementation/zed_f9p_driver_evaluation.md)
- [u-blox ZED-F9P driver Humble/Jazzy build CI](.github/workflows/ublox-dgnss-driver-ci.yml)
- [Lite3 厂商 SDK 集成路径评估](docs/implementation/lite3_vendor_sdk_integration_assessment.md)
- [ADR-0003：Lite3 ROS 集成路径](docs/decisions/ADR-0003-lite3-ros-integration.md)
- [机载供电与载荷预算](docs/implementation/power_mass_budget.md)
- [双目光学、同步与 RTK 接入基线](docs/implementation/stereo_optics_and_rtk_baseline.md)
- [Lite3 公开 SDK 字段与安全审计](docs/implementation/lite3_public_sdk_field_audit.md)
- [MID-360 Livox 驱动锁定基线](docs/implementation/livox_mid360_driver_baseline.md)
- [MID-360 rosbag 时间审计 CLI](scripts/audit_livox_rosbag_timing.py)
- [MID-360 rosbag 时间审计 helper/单测](scripts/livox_time_audit_helpers.py)
- [Point-LIO Jazzy POC 来源与验收基线](docs/implementation/point_lio_jazzy_poc_baseline.md)
- [Point-LIO 固定源准备脚本](scripts/prepare_point_lio_intel_ros2.sh)
- [Point-LIO Jazzy 构建脚本](scripts/build_point_lio_jazzy.sh)
- [UrbanLoco P2 数据准备说明](datasets/README.md)
- [外部公开数据集 SHA256 清单](datasets/external_sha256.txt)
- [外部数据集文件 SHA256 验证脚本](scripts/verify_public_dataset_checksum.sh)
- [外部数据集 SHA256 验证测试](scripts/tests/test_verify_public_dataset_checksum.sh)
- [M3DGR Dynamic03 ROS1 bag 只读审计工具](scripts/audit_m3dgr_ros1_bag.py)
- [数据集审计工具依赖](requirements-dataset-tools.txt)
- [M3DGR ROS1 bag 审计测试](scripts/tests/test_m3dgr_ros1_bag.py)
- [M3DGR ROS1→ROS2 显式 Livox 类型转换器](scripts/convert_m3dgr_dynamic03_to_ros2.py)
- [M3DGR ROS1→ROS2 转换集成测试](scripts/tests/test_convert_m3dgr_dynamic03_to_ros2.py)
- [M3DGR TUM GT 只读审计工具](scripts/audit_tum_trajectory.py)
- [M3DGR TUM GT 审计测试](scripts/tests/test_tum_trajectory_audit.py)
- [外部公开数据集替代路线（GrandTour / QuadSLAM / M3DGR）](docs/datasets/alternative_dataset_strategy.md)
- [UrbanLoco GT 提取脚本](scripts/extract_urbanloco_ulhk4_gt.py)
- [UrbanLoco P2 回放脚本](scripts/run_urbanloco_ulhk4.sh)
- [UrbanLoco P2 evo 评测脚本](scripts/evaluate_urbanloco_ulhk4.sh)
- [UrbanLoco P2 测试工作流](.github/workflows/point-lio-urbanloco-p2-tests.yml)
- [导航与避障验收指标框架](docs/testing/acceptance_metrics_and_scenarios.md)
- [Lite3 bridge package 说明](src/robodog_lite3_bridge/README.md)
- [多传感器时间同步与标定](docs/implementation/time_sync_and_calibration.md)
- [验收测试矩阵](docs/testing/acceptance_test_matrix.md)
- [完整导航模块专项研究总目录](doc/Navigation/README.md)
- [传感器时钟域与全系统时间同步架构审计](doc/Navigation/15_sensor_clock_domains_and_sync_architecture.md)
- [GNSS PTP Grandmaster 与 PPS 时间标签分发 ADR 候选](doc/Navigation/16_gnss_ptp_grandmaster_vs_pps_distribution_adr.md)
- [完整导航模块总体架构与边界](doc/Navigation/00_system_architecture_and_scope.md)
- [Nav2 bringup 到运动命令链接口审计](doc/Navigation/04_nav2_bringup_interface_audit.md)
- [传感器观测到 Nav2 Costmap 输入链审计](doc/Navigation/05_sensor_to_costmap_observation_audit.md)\n- [Costmap 健康状态与 Planner/Controller 消费端审计](doc/Navigation/06_costmap_health_and_consumers_audit.md)
- [端到端数据流与接口审计框架](doc/Navigation/01_end_to_end_dataflow_and_interfaces.md)
- [导航子系统清单、上游基线与证据登记](doc/Navigation/02_subsystem_inventory_and_evidence_register.md)
- [ROS 2 核心接口契约与数据语义](doc/Navigation/03_ros_interface_contracts.md)
- [Nav2 子系统研究总目录](doc/Nav2/README.md)
- [系统架构](docs/architecture/system_architecture.md)
- [传感器融合](docs/architecture/sensor_fusion.md)
- [Nav2 导航和避障](docs/navigation/nav2_navigation.md)
- [四足地形/安全验证](docs/validation/safety_and_validation.md)
- [双目 RGB 深度感知](docs/perception/stereo_obstacle_perception.md)

- [TaskPlan v0.3.66 基线快照](docs/history/TaskPlan-Snapshot-v0.3.66-2026-11-25.md)

- 本轮增量（2026-11-26 / NAV-TIMEGPS 同历元交叉核验设计）：依据 u-blox ZED-F9P Interface Description UBX-18010854 R07 §5.14.21 审计 `UBX-NAV-TIMEGPS`（01/20，16-byte payload）：iTOW U4、signed fTOW I4（±500000 ns）、signed week I2、signed leapS I1、validity bits towValid/weekValid/leapSValid 与 tAcc U4。新增 `doc/Navigation/17_zed_f9p_nav_timegps_crosscheck_audit.md`，明确 TIMEGPS 仅作同 session/generation/iTOW 的可选 GPS week/TOW/leapS 交叉核验，不替代 NAV-PVT/TIMEUTC/TIMELS/STATUS，不得绕过 TIMELS source allowlist；补充 signed fTOW 整数规范化、周边界处理、validity 独立性、冲突 fail-closed 与 17 组确定性测试合同。R07 的 TIMEGPS tAcc 与 PVT/TIMEUTC tAcc 误差相关性未知，不自行合成；TIMEGPS 与 TIMELS 同属接收机输出，不作为独立外部时间源。仅完成协议/设计审计，未实现 parser/driver/ROSIDL、未运行测试、未进行 F9P/Orin 实测；固定驱动是否已有 TIMEGPS 输出仍需逐文件审计。新增文档索引于 `doc/Navigation/README.md`。

- 本轮增量（2026-11-26 / 固定版 ublox_dgnss 时间消息驱动审计）：对 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的 `ubx_msg.hpp`、`ubx_nav.hpp`、NAV-TIMEUTC/PVT/STATUS payload、ROSIDL、publisher、F9P TOML 配置逐文件审计。确认该固定版本实现并发布 NAV-PVT、NAV-STATUS、NAV-TIMEUTC；**未实现 NAV-TIMEGPS (01/20) 与 NAV-TIMELS (01/26)**，F9P config 也无对应输出配置。因此 §17 TIMEGPS 文档只能视为未来扩展设计，当前 Mapper 缺少 TIMELS leap-offset/source 输入，生产 VALID gate 继续关闭。另确认 TIMEUTC raw validity byte 仅内部 union 持有、ROS message 只发布拆解字段；PVT/STATUS flags 同样未完整保留 raw byte。发现 payload constructors 依据传入 size memcpy 后固定 offset 读取，`buf_offset` 无边界检查；尚未完整审计 USB stream parser 上游是否拦截短帧，故列为高优先级待验证风险，不声称已复现。新增 `doc/Navigation/18_ublox_dgnss_fixed_revision_time_message_driver_audit.md` 并更新索引。未修改上游驱动，未构建/运行测试，未做硬件实测。下一步审计 USB stream parser 的 declared/actual length、checksum、接收队列、线程/锁与 reconnect generation，再决定是否提交最小 parser hardening patch。
- 审计补充：在固定驱动 `ubx.hpp::get_polled_frame()` 的 poll-response checksum 校验中，条件为 `ck_a != received_a && ck_b != received_b`，仅当两个 checksum byte 同时错误才拒绝；单 byte mismatch 会放行。已在 §18 记录，需修正为任一 byte mismatch 即失败并覆盖 A-only/B-only/both 测试。该发现只确认 poll-response 路径，异步接收路径仍待审计。
- USB receive/queue 继续审计补充：`ublox_in_callback()` 把单个 libusb transfer 当作一个完整 UBX frame，只检查 `len>2) 和起始 sync，未在入口检查最小 8-byte frame、declared payload length 与 actual_length 一致性，也未见 transfer 跨片缓存/单 transfer 多帧拆分；`Frame::from_buf_build()` 会读固定 header 与末尾 checksum。普通 async receive 的 checksum 检查在 `ubx_queue_frame_in()` 使用 OR，逻辑正确；与 poll-response `get_polled_frame()` 的 AND 缺陷区分。另 `ubx_timer_callback()` 的 deque size/index 读取未持有 queue mutex，而 push/pop 使用 mutex，需确认 executor 线程保证或通过 TSAN/压力测试验证。以上为静态审计风险，尚未运行时复现。详见 doc/Navigation/18 §5.1–5.2。
- USB 审计第二轮（2026-11-26）：固定 `usb.hpp` 的 `IN_BUFFER_SIZE=12800`；NMEA callback 在 `len>0` 时写 `buf[len]=0)，未 guard `len<capacity`，actual_length=12800 时形成 1-byte 越界写风险。UBX/RTCM ingress 与 UBX OUT callback 只检查 `len>2`；UBX `Frame::from_buf_build()` 无条件读 header [0..5] 与末尾 checksum，因此 3–7 byte transfer 可触发越界读取；未验证 declared payload length 与 actual_length 一致。一次 libusb bulk transfer 不能被假定为恰好一条 UBX frame，需按 stream 增量解析（sync、length、partial/multiple frames、max frame size、checksum）。队列风险定级修正：UBX timer 与 USB-events timer 属不同 MutuallyExclusive callback groups；SingleThreadedExecutor 下串行，MultiThreadedExecutor 下可能并发，启动 executor 类型未确认，故为 executor-dependent unresolved risk，不宣称已复现。usb.cpp transfer_queue 另有 size() 锁外检查及 completed 普通 bool 的跨线程访问疑点，需线程模型/TSAN 核实。详见 doc/Navigation/18 §5.3–5.5。未运行构建、测试、TSAN 或设备实测。
- Executor 证据补充：固定 commit 的 `ublox_dgnss/launch/ublox_rover_hpposllh.launch.py` 明确使用 `rclcpp_components/component_container_mt`。该标准 launch 下，USB-events timer 与 UBX timer 属不同 MutuallyExclusive callback groups，可由 MultiThreadedExecutor 并行调度；因此 USB callback push 与 UBX timer 无锁 size/index read 构成部署配置可触发的 node-level queue 并发缺陷（静态确认），但尚无 TSAN/压力测试运行时复现。详见 doc/Navigation/18 §5.6。
- USB/RTCM 审计第三轮（2026-11-26）：RTCM ingress 当前要求 `buf[1] == 0x00`，但 RTCM3 第二 header byte 的低 2 bit 是 10-bit payload length 高位，故合法 payload 长度 256–1023 的帧会被拒绝；当前未按声明长度拆分/缓存 RTCM3 frame，未发现 CRC24Q 校验后再发布。RTCM queue 与 UBX queue 一样，timer 无锁 size/index 读取、仅 pop 加锁；在 `component_container_mt` 标准 launch 下属于静态确认的 executor 并发缺陷（未 TSAN 复现）。UBX `Frame::from_buf_build()` 还缺 `size>=8` 与 `size==declared_payload+8` 预检，必须在 Frame 对象解析/暴露 payload 前完成边界校验。详见 doc/Navigation/18 §5.7–5.8。未改动上游驱动、未构建或运行测试。
- libusb transfer 生命周期审计补充（2026-11-26）：`transfer_queue_` 的 cleanup/count 函数在 mutex 外先读 `size()`，仍构成 deque 并发访问风险；`transfer_t::completed` 为普通 bool，callback 写入与队列锁内读取未使用同一同步协议。`callback_in/out()` 对 `LIBUSB_TRANSFER_NO_DEVICE` 提前 return，跳过 user_data delete/completed 标记，存在资源泄漏/队列状态不一致路径。shutdown 当前为 stop event processing → cancel transfers → clear queue → close handle/context，未看到 cancel callback drain/barrier；需设计 stop-submit/cancel/pump events/drain/release/close 生命周期屏障。取消期间锁竞争风险依赖 libusb callback 线程调度，未确认死锁。详见 doc/Navigation/18 §5.9。未构建/测试。
- 新增设计合同 `doc/Navigation/19_ubx_rtcm_nmea_stream_parser_design_and_test_contract.md`，定义纯 C++ bounded incremental stream decoder 的 UBX/RTCM3/NMEA framing、length/checksum、resync、connection generation、队列边界、统计指标和单元/ASan/UBSan/fuzz/TSAN/断连测试合同；新增 `doc/Navigation/README.md` 索引。该文档为设计合同，尚未实现或测试。当前已确认：UBX/RTCM 两个队列均有 MT executor 下的无锁读取问题；RTCM header length high bits 被错误限制为 0，且 CRC24Q 未在发布前验证；USB transfer lifecycle 仍需修复。详见 Navigation/18 §5.7–5.9 与 Navigation/19。
- CI 触发范围修正：`.github/workflows/ublox-dgnss-driver-ci.yml` 原 push trigger 仅包含 main，且仅监听旧路径 `docs/implementation/zed_f9p_driver_evaluation.md`；N1 当前在 nav 与 `doc/Navigation/18/19` 下推进，自动构建不会触发。已将 push branches 扩展为 main/nav，并把 Navigation 18/19 审计与设计合同加入 paths（保留旧路径）；本次工作流变更应触发 nav 分支的 pinned u-blox driver compatibility build。此 workflow 仍只验证固定上游构建/ROSIDL interfaces，不代表 parser tests 或设备验收。

- UBX/RTCM3 独立解析器首个实现切片（2026-11-26 / v0.3.157）：根据 Navigation/19 合同，在 `navigation/ubx_rtcm_stream/` 新增无 ROS/libusb 依赖的 C++17 standalone library。当前实现 UBX B5 62 framing、little-endian payload length、可配置部署 payload ceiling、CK_A/CK_B 验证；RTCM3 D3 framing、reserved bits、完整 10-bit payload length（含 256–1023）、CRC24Q 验证；支持任意 chunk 分片、逐字节输入、多帧连续输入、噪声跳过、坏校验后重新扫描、connection generation reset、frame sequence 和基础统计。新增独立 CMake/CTest 工程及 8 组测试：CRC24Q 标准 check value、UBX 所有 split point、混合协议/噪声/损坏帧恢复、CK_A 与 CK_B 单独损坏、RTCM payload 长度 0/1/255/256/511/1023、reserved bits/CRC 拒绝、generation reset、截断/超 ceiling。当前未实现 NMEA；尚未接入上游 ROS/libusb 驱动，队列并发和 USB transfer lifecycle 也未修复。代码提交：CMake `cdb76f1f45aa05e08644be31d0f59c1ac1219b59`；API `1c827b68d1a00f4f11e5ded35b50b2a0043c5349`；实现 `d8753db2471041e1367ef84118fd7d7e4e985ebf`；测试 `64df0233998adf0622b127acb4c827bf205885dd`；ASan/UBSan CI workflow `dc9872ff458aa0ab5473bfd1076b5bb94d952810`。本地容器以 GCC 14.2、CMake、C++17、ASan+UBSan 构建并运行 CTest：1/1 test executable passed，8 组测试全部通过；无 sanitizer 报告。GitHub Actions run `45740377808` success（job `139643615660`，head `3217611ec375a66c0fd3baabcfb33b559cfdf045`）：C++17 parser configure/build/CTest 全部通过，ASan+UBSan 开启；8 组测试所在的 `stream_decoder_tests` test executable 通过。解析器目前仅为第一实现切片：NMEA、property/fuzz、随机 segmentation 等合同仍未实现；部署 payload ceiling 尚未依据 F9P 实际输出白名单冻结。下一步先确认该 CI 在 nav 的实际结果，再补 NMEA 与 property/fuzz，再进入 ROS/libusb 集成前的接口评审。

- UBX/RTCM3 stream parser 同 chunk 拼帧回归补强（2026-11-26 / v0.3.158）：补充在单次 `feed()` 输入中同时包含噪声、UBX、RTCM3、损坏 UBX 与后续合法 UBX 的测试，确保同一 transfer/chunk 内多帧连续拆分及 checksum 失败后的后续帧恢复；原逐字节输入用例继续保留。修改提交：`795edf077da7558e986b9c4d4591bef003fcccea`。本地 GCC 14.2 + ASan/UBSan 重新构建并运行 CTest：1/1 test executable passed。GitHub Actions parser CI run `45740479635` success（job `139643955970`，head `795edf077da7558e986b9c4d4591bef003fcccea`），Configure/Build/Test 全部通过，ASan+UBSan 已启用。此前 parser CI run `45740377808` 也成功，但以本轮最新 head 的 `45740479635` 为当前验证依据。当前仍未实现 NMEA、随机分片 property test、fuzz；未接入 ROS/libusb，也未修复上游队列并发与 USB transfer lifecycle。


- UBX/RTCM3/NMEA parser 完整协议切片（2026-11-26 / v0.3.159）：在 `navigation/ubx_rtcm_stream/` 扩展 NMEA 增量解析，支持 `$` 起始、CR/LF/CRLF 结束、XOR checksum 校验、Valid/Absent 状态、可选 checksum-required gate 与可配置句长上限；错误 checksum 与错误语法不作为有效句子发布。新增 100 组确定性随机 chunk segmentation property-style 对照，比较混合 UBX/RTCM3/NMEA 流在单次输入与随机分片输入下的逐帧结果；测试组从 8 增至 10。新增 Clang/libFuzzer harness 和可选 CMake target，parser library 本体启用 fuzzer-no-link + ASan/UBSan instrumentation，并在 parser CI 加入 20 秒 bounded fuzz smoke job。验证：本地 GCC 14.2 + ASan/UBSan 构建与 CTest 通过（1/1 executable，10 组测试）；本地 Clang 17 fuzzer 构建成功，启用 parser library coverage instrumentation 后，20 秒运行约 134,762 次变异，无崩溃/sanitizer 报告。GitHub Actions 对本轮新代码/新 fuzz job 的结果尚待实际运行确认。更新 parser README 与 doc/Navigation/19；同时修复 Navigation/19 §0 状态段先前写入的字面 `\\n` 转义，恢复为正常 Markdown 换行。尚未 ROS/libusb 集成、未修复 USB transfer lifecycle/queue race、未做真实 F9P capture 或设备验证。下一步：核对 Actions fuzz smoke；进行 parser API/复杂度审查及独立 fuzz 长跑；然后设计 fake transport seam 和有界线程安全 ingress queue，再接 ROS 2。


- UBX/RTCM3/NMEA parser CI 验证闭环（2026-11-26 / v0.3.160）：确认 GitHub Actions run `45742342783` success（head `c97eb494ab4f9b60dd5d2fc207b4be94b6d639ad`，workflow `.github/workflows/ubx-rtcm-stream-parser-ci.yml`）。两个 job 均完成：C++17 UBX/RTCM3 parser with ASan and UBSan（Configure/Build/CTest 全部 success）；Clang libFuzzer smoke test（Configure/Build/20 秒 bounded fuzz run 全部 success）。fuzz job 对 parser library 本体启用 fuzzer-no-link、ASan、UBSan instrumentation；本地 instrumented 20 秒 smoke 约 134,762 次变异。run 页面：https://github.com/rexyll/robdog_nav2/actions/runs/45742342783。该 CI 证明独立 parser 在合成测试和有界 fuzz smoke 下通过，不代表 ROS/libusb、真实 GNSS receiver、设备时间同步或 USB 生命周期验收。当前 nav 分支继续保持隔离；下一步进入线程安全有界 ingress queue 与 fake transport seam 设计/实现，再接 ROS 2。


- UBX/RTCM3 有界 ingress queue 与 generation fence（2026-11-26 / v0.3.161）：新增 BoundedFrameQueue 独立 C++17 原语，采用统一 mutex 保护 push/try_pop/stats/close/reset；支持显式 DropOldest / RejectNewest、有限容量、generation mismatch 拒绝、generation reset 清队列、close 后拒绝新 push 并允许 drain、high-watermark 与 drop/reject 计数。新增 5 组队列测试：两种 overflow policy、generation fence、close/drain、4 producer + 1 consumer 传输 4000 帧、多 producer overflow 容量/计数。CMake 新增 Threads、独立 ThreadSanitizer 开关及 TSan/ASan 互斥；parser CI 新增 TSan job。新增 doc/Navigation/20_ubx_rtcm_bounded_ingress_queue_design_and_tsan_contract.md 与 README 索引。代码提交：CMake/TSan d37f00c78fa9dccf17c1d8d5def9acc6e59dd03c；queue API 109eb47868e6367069552af3d7f2e2992a67eb14；tests f4cbd4f8038045505f72432575ad681623045aed；CI f96071d4df0e092e99b9cc971a8f3be50056901e；Navigation 20 e307cd2322eef430902df6ea5cedc802c326ae52；README 33009e7d6d1841daa7fd054f99e08b2e58caefb8 / 27551497cb2703ceb7e5a6693858193eba78c8c1。本地 GCC 14.2 + ASan/UBSan CTest 2/2 passed；GCC 14.2 + ThreadSanitizer CTest 2/2 passed，TSAN_OPTIONS=halt_on_error=1，无 data-race 报告。GitHub Actions TSan job 尚待本轮运行确认。队列原语不代表已修复上游 ublox_dgnss 的 transfer_queue、callback cleanup、cancel callback drain 或 ROS 2 executor 集成；这些仍是待实现/验证 Gate。


- 有界 ingress queue 三路 CI 验证闭环（2026-11-26 / v0.3.162）：GitHub Actions run 45742626968 success（head f96071d4df0e092e99b9cc971a8f3be50056901e，https://github.com/rexyll/robdog_nav2/actions/runs/45742626968）。三个 job 全部通过：ThreadSanitizer bounded queue concurrency tests（Configure/Build/TSan CTest）、Clang libFuzzer smoke（Configure/Build/20 秒 fuzz）、C++17 parser ASan/UBSan（Configure/Build/CTest）。TSan job 覆盖 4 producer + 1 consumer、4000 帧传输与多 producer overflow；该结果仅证明独立 queue 原语在合成并发测试中通过，不是上游 libusb transfer_queue 或真实 component_container_mt 驱动验收。当前 parser+queue 原语均有本地 sanitizer 与 GitHub Actions 证据；下一阶段建立 fake transport seam、transfer ownership/RAII 生命周期模型与可重复 detach/cancel/shutdown 测试，再按固定版 ublox_dgnss 源码接入 ROS 2 Jazzy。


- libusb transfer 生命周期状态机首个实现切片（2026-11-26 / v0.3.163）：复核固定上游 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的 `usb.hpp` / `usb.cpp` / `ublox_dgnss_node.cpp`。确认 IN/OUT `NO_DEVICE` callback 提前 return、普通 bool completed 跨线程访问、transfer queue 锁外 size 读取、持队列锁 cancel 后立即 clear、shutdown 缺少可见 callback drain barrier，以及 submit 成功后才登记 queue 的竞态窗口。新增独立 transport-neutral `TransferLifecycle` 状态机：Allocated→Submitted→CancelRequested→CallbackDrained→Released；禁止 callback drain 前释放；shutdown 停止新登记并返回需 cancel 的 transfer；generation rollover 要求旧代全部 released；stale callback 仍必须完成 drain。新增 4 组测试，覆盖 premature release、cancel 幂等、shutdown gate/drain/generation rollover、stale/duplicate callback，以及 200 轮 cancel-vs-callback 并发竞态。扩展 standalone CMake/CTest。GCC C++17 本地 ASan/UBSan 测试通过；GCC ThreadSanitizer 测试通过（无 race 报告）。新增 `doc/Navigation/21_ubx_dgnss_libusb_transfer_lifecycle_and_fake_transport_contract.md`，记录上游静态证据、状态机和后续 fake transport 适配要求。代码与文档均仅提交到 `nav`；本轮尚未实现完整 fake libusb transport、RAII libusb adapter、ROS 2 component integration，也未修改上游驱动。GitHub Actions 对新 CTest target 的运行结果待确认；不将本地合成状态机测试表述为真实 libusb/设备验收。


- Fake USB transport seam 首个实现切片（2026-11-26 / v0.3.164）：新增 `IUsbTransferTransport`、确定性 `FakeUsbTransport` 与 `TransferSession`，实现先登记/置为 Submitted 再调用 transport submit、submit failure 使用独立 SubmitFailed terminal state 并释放、所有 Completed/Cancelled/NoDevice/Error callback 共用 completion finalizer、cancel failure 不错误地当作 transfer 已完成、shutdown stop-submit→cancel→poll callback→drain→close。fake transport 只在 `poll_events()` 派发 callback，且不持内部 mutex 调用外部 callback；close 在 pending/event 未清空时拒绝。新增 `test_fake_usb_transport.cpp` 覆盖正常完成、取消、NO_DEVICE/error/cancelled、submit failure rollback、cancel failure 后自然完成、shutdown 自动 drain。新增 Navigation 22 合同并更新 CMake/README/索引。此实现仍是 fake transport，不代表真实 libusb、ROS 2 executor 或物理设备行为；下一步需修复并验证 generation event 快照，增加多线程 callback/shutdown stress 与 TSan，再实现 libusb adapter。

- Fake USB transport 首轮 CI 失败分析与修复（2026-11-26 / v0.3.165）：Actions run `45744404049` 中 Clang libFuzzer 成功，但 ASan/UBSan 与 TSan 两个 build job 失败。回读日志对应源码后定位为 `TransferLifecycle::submission_failed()` 写入字面 `\\n` 转义序列，导致 C++ 编译失败；并发现 `release()` 未允许 `SubmitFailed` terminal state 释放。已在提交 `29a9efe61f14c84debc59eed25a24ee0b9569c5a` 修复为正常多行函数，并将 SubmitFailed 加入合法 release gate。已确认回读文件无字面转义问题；修复后的 Actions 运行结果待确认。该轮 CI 失败明确记账，不作通过声明。


- Fake USB transport 并发边界与 generation event 固化（2026-11-26 / v0.3.166）：在上一轮修复后 CI run `45744564081` 三个 job 全部成功（ASan/UBSan CTest、TSan CTest、Clang libFuzzer smoke），对应修复前 run `45744404049` 的两个编译失败 job 已被纠正。进一步审查发现 session 的 submit 与 shutdown 若并发可形成 shutdown cancellation snapshot 后仍提交的竞态；已在 `TransferSession` 对 submit/cancel/poll/shutdown 加操作序列化。Fake pending transfer 增加 event_queued，避免 complete event 与 shutdown cancel 重复入队；事件携带 submit 时捕获的 generation，不再依赖当前代次。新增测试：generation 快照、完成事件已排队时 shutdown 不产生双 callback、100 轮 submit-vs-shutdown 并发竞争。新增测试代码及 TSan/ASan/UBSan CI 待本轮实际运行确认。此仍为 fake transport 层合成验证，不是 libusb event thread 或 ROS executor 集成。


- Fake USB transport 并发与 sanitizer CI 验证闭环（2026-11-26 / v0.3.167）：Actions run `45744875124` success，三个 job 全部通过：ThreadSanitizer bounded queue + transfer lifecycle + fake transport CTest、ASan/UBSan parser+queue+lifecycle+fake transport CTest、Clang libFuzzer smoke。该轮包含 100 轮 submit-vs-shutdown 并发竞态、event generation snapshot、terminal event deduplication。新增 Navigation 23，依据 libusb 官方异步 I/O 文档确认：cancel_transfer 是异步请求，callback 在后续 event handling 中执行；cancel 返回不代表 cancellation complete；callback 被调用前 free transfer 属于 undefined behavior；callback 运行于 event-handling context，不得调用会尝试处理事件的阻塞/重入 API；应用必须持续调用 libusb event handling 才能推进 transfer completion。由此把真实 adapter 设计收敛为单一 event-loop owner、pending registration-before-submit、callback-only finalizer、cancel→event-pump→callback-drain→join→free/close。以上为 API contract 设计依据，真实 libusb adapter、ROS 2 component_container_mt 与设备断连验证仍未实施。


- 固定版 ublox_dgnss 真实 libusb adapter 源码映射与设计（2026-11-26 / v0.3.168）：继续对固定上游 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的 `usb.cpp`、`usb.hpp`、`ublox_dgnss_node.cpp`、CMake 与 package metadata 做逐函数审计。确认 libusb 依赖通过 pkg-config 的 `libusb-1.0` 查找并链接 `usb-1.0`，package.xml 仅声明 `libusb-1.0-dev`，无版本 pin 或下限；因此目标镜像实际 libusb 版本仍是构建证据缺口。确认 `transfer_t` 拥有 libusb_transfer 与 buffer，`user_data` 持有堆分配的 shared_ptr wrapper；同步 submit failure 未显式释放该 wrapper；submit 成功后才登记 queue，存在 callback 先于 queue 登记的窗口；IN/OUT callback 的 NO_DEVICE 提前 return（OUT 的 ERROR 也提前 return）会绕过统一 cleanup；普通 bool completed 跨 callback/queue 线程读写；queue size 在锁外访问；shutdown 在持队列锁 cancel 后立即 clear，可能在 callback drain 前释放仍被 libusb 使用的 transfer/buffer；close_devh 之后立即 close handle，未建立 callback drain barrier。进一步确认 ROS USB event 由 10ms MutuallyExclusive timer 调用 `libusb_handle_events_timeout`，但 USB submit、初始化、订阅/服务写入与 shutdown 并不都属于同一 callback group，因此不能将该 timer group 等同于全局 libusb 单线程模型。上述均为固定源码静态确认的生命周期/并发风险，不是实际 UAF、死锁或断连复现。新增 Navigation 24，规定真实 adapter 必须使用稳定 heap-owned transfer context、pending registry-before-submit、统一 callback finalizer、显式 stop-resubmit/cancel/event-pump/drain/join/close 顺序，并通过可注入 LibusbApi function table 做 fake API 单测后再接 ROS 2。尚未实现真实 adapter、未 pin libusb 版本、未运行 ROS 2 Jazzy component_container_mt 或 F9P 设备测试；不把静态审计表述为修复完成。

- 注入式 libusb transfer adapter 第一实现切片（2026-11-26 / v0.3.169）：发现现有 `IUsbTransferTransport::submit(id,generation,completion)` 缺少 endpoint、方向、buffer 和 timeout，不能完整表达固定上游 GNSS bulk IN/OUT 请求；因此未将 fake interface 伪装成真实 libusb 接入，而新增独立 `LibusbTransferTransport` 与可注入 `Api` function table。实现 heap-owned transfer Context、submit 前 pending registry 登记、同步 fill/submit 失败回滚、cancel 成功后保留 pending ownership、native callback 只记录终态、handle_events 返回后释放 native transfer、completion 在 operation mutex 外调用、callbacks_in_flight close barrier、NO_DEVICE 等终态统一清理。新增 fake API tests，覆盖 Completed/actual_length 截断、同步 submit failure、cancel failure 后 NO_DEVICE callback、异步 cancel drain、completion 重入 submit 和 callback 期间拒绝 close。新增 Navigation 25 并加入索引。此实现不依赖 libusb headers/link，不包含生产 libusb-1.0 binding，也不创建 event thread；真实 endpoint/timeout/resubmit 映射、libusb context/event thread ownership、ROS 2 component_container_mt、目标 libusb 版本和物理 F9P 测试仍未完成。最新 CI run 45746703263（head 783e1ff109d367ad03e059ff8d585893bd501e62）待结果；后续文档提交会触发同 workflow 再次运行，需以最终 TaskPlan commit 对应的 run 为验收证据。

- 注入式 libusb adapter sanitizer CI 闭环与首轮失败修复（2026-11-26 / v0.3.170）：首轮 run `45746703263` 的 Clang libFuzzer 成功，但 ASan/UBSan 与 TSan 在编译 adapter 测试时失败；从 job logs 定位为 `valid() const` 试图锁定非 mutable `operation_mutex_`，不是 sanitizer 报告或运行时数据竞争。已将 mutex 标记为 mutable，修复提交 `c5765ea237dc1c62354650d9440934a3795a7b64`。修复后 Actions run `45746920823` 对应最终代码提交，三个 job 全部 completed/success：ASan/UBSan configure/build/CTest、Clang libFuzzer configure/build/20s smoke、TSan configure/build/CTest。新增测试覆盖 callback reentrancy（completion 中再次 submit）及 callback in-flight 时 close barrier。CI 仅验证无 libusb link 的 injected function table seam 和 synthetic fake API；不能证明生产 libusb wrapper、真实 USB callback 或 F9P 设备已通过。

- libusb-1.0 生产 API function-table binding 首个实现（2026-11-26 / v0.3.171）：在注入式 adapter seam 上新增 `make_libusb_api(libusb_context*)`，映射 alloc/free/fill/submit/cancel/handle_events/close 到 libusb-1.0。为 native `void(libusb_transfer*)` callback 与 adapter 的 opaque callback 签名增加 heap-owned CallbackBridge；native callback 删除 Bridge 后只调用 adapter trampoline，adapter 仍在 handle_events 返回后才释放 native transfer 和 Context；同步 submit failure 由 binding 回收未被 callback 消费的 Bridge。新增可选 CMake target `ROBODOG_BUILD_LIBUSB_BINDING=ON`，通过 pkg-config 查找 `libusb-1.0`；默认 standalone tests 不增加 libusb 依赖。新增 Navigation 26，并增加 Actions job 安装 Ubuntu runner 的 `libusb-1.0-0-dev` 后只编译 binding target。当前 run 45747349543（head e2d8810473cd040c70e605a373416249fbfb1665）正在验证；无论编译通过与否，此阶段均未执行真实 USB transfer，未集成上游 GNSS ROS node，也未管理 libusb_context 生命周期、interface/hotplug 或设备断连重连。

- libusb-1.0 production binding compile CI 验收（2026-11-26 / v0.3.172）：Actions run `45747349543` 对应提交 `e2d8810473cd040c70e605a373416249fbfb1665`，四个 job 全部 completed/success：ASan/UBSan parser+queue+lifecycle+fake transport+adapter CTest、TSan CTest、Clang libFuzzer 20 秒 smoke、生产 `robodog_libusb_binding` 编译。生产 binding job 安装 Ubuntu 24.04 runner 包 `libusb-1.0-0-dev 2:1.0.27-1`，pkg-config 报告 libusb 1.0.27；这只证明该 CI runner 上真实 libusb headers/link 编译成功，不等于目标 Orin/设备部署版本 pin。Navigation 26 记录了 native callback Bridge、同步 submit failure Bridge cleanup 和 context ownership。仍未执行真实 transfer、未把 adapter 接入固定版 ublox_dgnss ROS node，未实现/验证 event-loop owner thread、interface/hotplug 生命周期或 F9P 拔插重连。

- 固定版 ublox_dgnss USB bulk 参数映射与 native callback bridge 测试（2026-11-26 / v0.3.173）：回读固定上游 `usb.hpp/usb.cpp` 确认 `IN_BUFFER_SIZE=64*200=12800` bytes；async IN/OUT 的 `libusb_fill_bulk_transfer` timeout 均为 0；构造函数的 `timeout_ms_=250` 是同步 read/write timeout，不应套用到 async transfer；event pump timeout 为 1 秒；OUT 设置 `LIBUSB_TRANSFER_SHORT_NOT_OK`，IN 无额外 flags。F9P/F9R CDC-ACM 期望 2 interfaces，claim 两个 interface；CDC DATA descriptor 的 endpoint[0] 是 OUT、endpoint[1] 是 IN；vendor-specific path 则按 bulk type 与 endpoint direction bit 遍历发现。扩展 `LibusbTransferRequest::transfer_flags` 并由 production binding 写入 native transfer flags。新增 Navigation 27 记录 endpoint/session 边界；补充 native callback Bridge 实际回调 smoke test，并测试未提交 transfer 的 Bridge 释放。Actions run `45748203686`（head `193b4dcc9f92c9a7259b44d4088d7c3e65c81cf4`）四个 job 全部 success：ASan/UBSan、TSan、Clang libFuzzer、libusb 1.0.27 production binding compile + native bridge smoke test。该 smoke test直接触发 libusb_transfer callback 字段，不是 USB 总线 I/O；未完成真实 endpoint discovery/device session、CDC control line、interface release/reattach、hotplug、event-loop owner thread、ROS 2 integration 或 F9P 实测。

- USB transfer 长度边界修复与 DeviceSession 设计合同（2026-11-26 / v0.3.174）：复核 `LibusbTransferTransport::poll_events()`，发现 native `actual_length` 负值会被静默归零，而大于提交 buffer 容量时虽缩短 vector，却仍把原始超界长度传给 completion，造成数据长度合同不一致。现修复为仅接受 `0 <= actual_length <= submitted_capacity`；负值或超容量统一映射为 `Overflow`，清空数据并向上层报告长度 0；短读仍按真实长度缩短 buffer。新增 fake API 测试覆盖超容量长度与负长度。新增 `doc/Navigation/28_usb_device_session_design_and_length_safety_contract.md`，定义 DeviceSession 状态机、libusb context/device/interface 所有权、descriptor 驱动 endpoint discovery、单一 event-loop owner、IN resubmit gate、NO_DEVICE generation fence 和 shutdown 顺序。更新 Navigation README 索引。代码提交：adapter header `4f84a72383c48215cb5043300c01a2f34ebec6fc`；测试 `0bb37832b86a1315925b82c0ed7dd9f1738bf8b9`；设计文档 `30f748aba61a3db18c4ee7fedd6a31be7916a46f`；README `0caf96ec2c3eab9c03a0163ed8ab739c25157555`。本轮尚未运行 Actions；新增测试必须以最新代码 head 对应的 ASan/UBSan、TSan 和 libusb binding CI 成功为准。当前 adapter 仍不是完整 DeviceSession；未实现 libusb context/device/interface RAII、枚举/descriptor/claim/hotplug、event-loop owner thread、IN 自动重提交、ROS 2 集成或 F9P 实测。


- libusb transfer registry 并发访问修复（2026-11-26 / v0.3.175）：复核 `LibusbTransferTransport::cancel()` 发现其直接访问 `pending_` 而未取得 `registry_mutex_`；`pending_count()` 同时只取得 registry mutex，故 operation mutex 无法保护两者之间的 map 并发读写。现 cancel 固定按 operation → registry 顺序加锁，并新增 cancel 与并发 pending_count 读取测试。新增 `doc/Navigation/29_libusb_transfer_registry_concurrency_audit.md`，更新 Navigation README。代码提交：`8145143fa9c5f06d9b3beb53af370ea920d080f1`；测试提交：`752781799d948bbf85a6adfa37ab7b633eb30286`；文档提交：`7352ba96b9d4fc9596a700887397a6759fe123db`；索引提交：`b5f1640eaa226ba901d842648e2f51a669377989`。本轮尚未取得最新代码对应 CI 结果，TSan 必须在该提交上执行并成功后才能验收。该修复不等于完整 DeviceSession；唯一 event-loop owner thread、设备/接口 RAII、descriptor discovery、hotplug/reconnect、ROS 2 executor 集成与 ZED-F9P 实测仍未完成。


- libusb cancel 锁耦合与错误语义修正（2026-11-26 / v0.3.176）：进一步检查 `LibusbTransferTransport` 的锁范围，发现 `cancel()` 虽已补上 registry mutex，但 native `libusb_cancel_transfer()` 仍在 registry 临界区内执行。现改为 operation mutex 串行化 adapter 操作，在 registry 锁内取得稳定 transfer 指针后释放 registry 锁，再调用 native cancel；transfer 在 callback/event-pump drain 前仍留在 pending registry。新增 `LibusbCancelResult` 与 `cancel_detailed()`，区分 Requested、NotPending、LIBUSB_ERROR_NOT_FOUND、LIBUSB_ERROR_NO_DEVICE 和普通 Failed；bool `cancel()` 保留兼容，仅 Requested 返回 true。测试新增 native cancel hook 重入 `pending_count()`（验证 native API 调用不持 registry mutex）、20,000 次并发读取、NOT_FOUND/NO_DEVICE 分类与 pending ownership 保留。代码提交：adapter `a067981d483be400c065a46a309c982b53fdb7e4`；测试 `cde5741de651155c4fb1ff085417d116cdb95f03`；Navigation 30 文档与 README 索引已更新。该指针稳定性依赖同一 libusb context 的 event handling 不得绕过 adapter 并发执行；生产 DeviceSession 必须强制唯一 event-loop owner thread。最新代码对应 Actions 尚待确认，不能提前标记 sanitizer 或 libusb binding CI 通过。真实设备、hotplug/reconnect、ROS 2 executor 与 F9P 测试仍未完成。


- libusb DeviceSession RAII 与 endpoint discovery 第一切片（2026-11-26 / v0.3.177）：新增 `LibusbDeviceSession` 与生产 `make_libusb_device_api()`，覆盖 libusb context/device handle/interface 的 RAII 生命周期、VID/PID + 可选 serial descriptor 设备筛选、active configuration descriptor 枚举、同 interface + alternate setting 的 bulk IN/OUT pair 动态发现、kernel driver detach/reattach、claim/release 与 alternate setting。新增 fake API 测试覆盖正常打开关闭、endpoint pair 选择、接口不匹配、descriptor 失败回滚、claim 失败回滚，以及 kernel-driver query 不受支持的平台路径；生产 binding smoke test 检查 function table。README 与 Navigation 31 文档已更新。实现提交：session header `adcfc4c3eb611a0f4280c87ee2c405d844168e8d`、session source `1114803ef0cb7402ff547dc0822a16ea8a65ded3`、fake tests `a582861904499f2d2b293248b49ec1ec7a3065b4`、production binding `3ded015f6c4b982357097ec22b229852c9deda3d`、CMake `c9a0bd3be9baf5c3a823ee16b80070cac1e449b8`；后续修正包含 `LIBUSB_ERROR_NOT_SUPPORTED` 平台路径、测试 import、zero max-packet endpoint 拒绝和 binding smoke 检查。首次 CI build 暴露测试遗漏 `LibusbCancelResult` using，已修复于 `9225e9d789cf116534fc0b01c777639c01ae4890`；修复后 Actions run `45751154284`（head `869a169513f0f6db6aefd5c51a8c6eb7b51295ba`）四项 job 全部成功：ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding compile。之后 `9308020bd9ec77926321c48b3b0264bd5e2552f4` 的 README/文档修订 run `45751248926` 仍在执行；该 run 不是新的代码变更验证。Workflow concurrency 已设为 `cancel-in-progress: false`，保留当前运行；GitHub 同组仍只保留一个 pending run，连续 push 时被更新的 pending run 仍可能替换旧 pending run。该切片尚未实现唯一 event-loop owner thread、command queue、hotplug/reconnect、transport/session 联合 owner、ROS 2 Lifecycle 或真实 F9P 测试。


- DeviceSession CI 验收记录（2026-11-26 / v0.3.178）：Actions run `45751154284` 对应 head `869a169513f0f6db6aefd5c51a8c6eb7b51295ba`，ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding compile 四项全部成功。该 run 已覆盖 DeviceSession RAII、endpoint discovery、kernel-driver unsupported 平台分支、测试 import 修复及生产 binding function-table 检查。后续文档/README 更新 run `45751248926` 正在执行。真实 USB 设备、GNSS ROS 节点、event-loop owner thread 与 ZED-F9P 实测仍未验收。


- libusb 单一 event-loop owner 与 shutdown drain 第一切片（2026-11-26 / v0.3.179）：在 `LibusbTransferTransport` 增加提交停止 gate、`cancel_all_detailed()`、包含 callback-in-flight 计数的 `drained()`，以及 event-thread bind/unbind；绑定后拒绝非 owner thread 调用 `poll_events()`。新增 `LibusbEventLoop` 专用 worker，start 等待 owner thread 绑定成功；shutdown 先停止新提交，再取消 pending transfers，持续 pump 至所有 callback 和用户 completion drain，最后 join。timeout 时保持 worker 运行、submission gate 关闭，允许诊断后重试；析构时若 worker 仍 joinable 则 fail-closed。新增 synthetic fake API 测试覆盖 owner thread enforcement、cancel/drain、shutdown gate 下 callback reentrant submit 被拒绝。实现提交：transport `8d8195b4424e4141f88394fe4a88f2e816cb1469`；event loop API `8dd1f71c63660b1c7a25eebe6cff7e28fe6712b8`；event loop source `4f9f92c8e57fe1e6f94b423d77c2d66895fc8a9f`；event loop test `b7f970fc9fdb0dbdc029f120e09f2b066b819d96`；后续修正见 `a0882e91`、`33a6c6e2`、`c97dfcaf`、`9c7c0e06`、`a4a88689`、CMake `e1816a6f`。Actions run `45751870160`（head `e1816a6f00cc2a47586485cff723104a4ce580c0`）四项全部成功：ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding compile。该 run 覆盖 event-loop worker、submission gate、cancel-all、owner-thread poll guard 与 fake shutdown drain 测试。真实 libusb 断连、hotplug/reconnect、ROS 2 Lifecycle 和 ZED-F9P 实测仍未完成。


- 单一 event-loop owner CI 验收（2026-11-26 / v0.3.180）：Actions run `45751870160`，head `e1816a6f00cc2a47586485cff723104a4ce580c0`，四个 job 全部 success。该结果证明新增 fake API 测试及当前 standalone / sanitizer / fuzz / binding 编译门禁通过；不证明真实 USB 断连 callback、热插拔、ROS 2 executor 或 ZED-F9P 行为。


- libusb DeviceRuntime 顶层统一所有权第一切片（2026-11-26 / v0.3.181）：新增 `LibusbDeviceRuntime`，统一拥有 DeviceSession、TransferTransport、EventLoop，按 callback drain → transport close → interface/device/context teardown 顺序关闭。审查时发现 DeviceSession 与 TransferTransport 都可能关闭同一个 native device handle 的 double-close 风险；新增 `Api::close_device_on_close`，独立 adapter 默认仍拥有 handle，Runtime 强制将 transfer adapter 设为 borrowed-handle 模式，由 DeviceSession 唯一 close。Runtime open 时验证 transfer API、创建 event loop 并等待 owner thread ready；shutdown 先停止提交、cancel all、等待 drain、join，再释放 transport 与 DeviceSession。新增 fake runtime test 验证 pending callback 在设备关闭前完成、transport 不重复 close handle、context 退出一次。实现提交：runtime header `8113287d820c9913708b7fdc96301bceda622ee1`、source `ee5aadbd74ef1840319515b8b9368f9c9e25ac55`、test `c0f764683d2a3778cf7db90148ebd60ec980697d`；borrowed-handle 修正 `540681f0441f5a39d589f30eee092a485ec7c057`、runtime wiring `4fb721424cbde3fc6e4de9ad9a4de7353ae4410d`、测试 `f391b5ab2a93d54c5502c6cbd0639b75b5484eb3`、CMake `05a50d6afe70250c930ff1d67535f667e55f80c3`，后续修正 `f49d6ef348320156fe0b948db005c5871cebda12`、`c27f1ed157f02924342b1e4a2b9fea32621d60b1`。最新 Runtime 代码 Actions run `45752651888`（head `173467273c00a304bdbb0d72955455af113d352c`）四项全部成功：ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding compile。该 run 包含 Runtime 组合测试、borrowed-handle exactly-once close、event-loop owner 绑定期间禁止 transport close 的测试。真实 USB/ROS 2/F9P 实测仍未完成。


- DeviceRuntime 统一所有权 CI 验收（2026-11-26 / v0.3.182）：Actions run `45752651888`，head `173467273c00a304bdbb0d72955455af113d352c`，四项全部 success。ASan/UBSan 与 TSan CTest 包含 DeviceSession、EventLoop、Runtime fake API 测试；生产 binding compile 和 Clang libFuzzer 也成功。该证据仅覆盖 synthetic/fake API 与 CI libusb 1.0.27 编译，不覆盖真实设备总线、USB 权限、热插拔或 ROS 2 Lifecycle。


- GNSS USB bulk-IN → 协议帧队列桥接（2026-11-26 / v0.3.183）：新增 GnssUsbStream，将 DeviceRuntime 动态发现的 bulk-IN endpoint 与 StreamDecoder、BoundedFrameQueue 接通。默认 12,800-byte IN buffer、4 个 in-flight reads、timeout 0；支持 UBX/RTCM3/NMEA 跨 completion 分片、Frame generation fence、成功/timeout 自动重提交、fatal status 停止重提交并 cancel 其他 pending、stop 时 callback drain。增加 lifecycle mutex 串行化 start/stop，decoder 和 stats 线程安全。Fake API 测试注入有效 UBX 帧，验证 decode、queue、自动重提交和 shutdown 释放。实现提交：API 3bfdcece1629df73f3510412ffcbd6b716f94de7、source 52e812b683d536dd8f5515205525497d64f7c052、test 026b55ca6446520e87c737182ceddd87edd4871e、CMake e1e6a1a54006ebe5a68810f586c91b40db4e0759；后续修正 fa415b6b、44eb075e、12bddcfd、lifecycle mutex d1eb43d9/316382dd/9f3cd1a0。Actions run 45753122570（head 12bddcfd96d31673127afd66f66b434e0f7fa393）四项全部成功，覆盖该 GNSS bridge 及 fake test；包含 lifecycle mutex 的最新代码 head 9f3cd1a0d671119800689700992b2fdbbd5ae1b4 的 run 45753314359 也已四项全部成功。目标 F9P 的真实 USB、固件/协议配置、ROS 2 publisher、hotplug/reconnect 和 GNSS timestamp/validity mapping 仍未实现或实测。


- GNSS USB stream bridge CI 验收（2026-11-26 / v0.3.184）：Actions run 45753314359，head 9f3cd1a0d671119800689700992b2fdbbd5ae1b4，ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding 四项全部 success。该 head 包含 GnssUsbStream bulk-IN 自动重提交、协议解析/帧队列、generation fence、start/stop lifecycle mutex 与 fake USB 数据注入测试。当前 TaskPlan 最新 head 仅有文档更新；真实 F9P/USB、ROS 2 GNSS component、message decoding/time mapping 与 hotplug/reconnect 仍未完成。


- GNSS USB stream 最终 head CI 验收（2026-11-26 / v0.3.185）：最终 README 集成提交 head d6be44a868c49efc0ef16160e52a632293a37c27 对应 Actions run 45753542957 四项全部 success。该 head 包含 GnssUsbStream、lifecycle mutex、UBX test vector 修正、README/文档索引；ASan/UBSan、TSan、Clang libFuzzer、生产 libusb binding compile 均成功。该结果仍是 synthetic/fake USB API 证据，未连接 ZED-F9P，未验证实际 output config、NAV-TIMELS/TIMEGPS、ROS 2 publisher 或时间映射。


- 固定版 ublox_ubx_msgs ROS 消息字段适配器（2026-11-26 / v0.3.186）：新增纯 Python ros_message_adapter.py，将固定上游 aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e 的 UBXNavPVT/HPPOSLLH/COV/STATUS 字段转换为现有 immutable epoch records。严格校验 iTOW、int/uint 范围、bool 类型、finite covariance 与嵌套 carr_soln.status；carrier code 0/1/2 分别映射 no-solution/float/fixed，保留值 fail-closed 为 UNKNOWN。HPPOSLLH raw HP integers 与 invalid flags 原样保留。明确忽略 ROS Header.stamp，必须由调用方在 callback entry 传入统一 host monotonic timestamp；适配器不合成 receiver source timestamp 或 source_clock_id。新增 6 组 ROS-message-shaped pytest fixtures。新增 Navigation 35 与 README 记录。提交：module 5567d8b6dcebd0037ecea7699edf4b4c9f0d674d；nav test bc5162380dcc0c4c0781b5b3e0d0fcee8225062b；严格拒绝 bool covariance 的修正为 module 2ef0f2cb48ca1e385a52e323b70e0fc6ac3ce605、test 518e0efff52d1785052501e620a0a2b0fa42e721；package export c7e2a040、README 6d959a90 与 Navigation 35 随后提交。Actions run 45754335767（nav head 518e0efff52d1785052501e620a0a2b0fa42e721）Humble/Jammy 与 Jazzy/Noble 两个 job 全部 success。该层仍不是 rclpy subscription node，不发布 NavSatFix；由于固定 driver 缺少 NAV-TIMEGPS/NAV-TIMELS，receiver-time mapper gate 仍 fail-closed。分支纪律事故记录：创建 test_ros_message_adapter.py 时遗漏 branch 参数，文件短暂进入默认分支；已复制到 nav，并通过删除提交 89823552ea3283af71c1e17953995f003eb17243 清理。回读 main/nav 完整 tree 确认该文件只存在于 nav，main 当前不含该路径；未改动 main 其他文件。


- 固定版 UBX ROS 消息字段适配器 CI 验收（2026-11-26 / v0.3.187）：Actions run 45754335767，nav head 518e0efff52d1785052501e620a0a2b0fa42e721，Humble/Jammy、Jazzy/Noble 两个矩阵全部 success。覆盖 strict field decoder、reserved carrier solution fail-closed、HPPOSLLH precision/flags、NAV-COV finite/validity、NAV-STATUS quality fields 和 bool covariance rejection。真实 rclpy subscription、time mapper、NavSatFix publication 尚未实现。


- GNSS ROS 四消息历元缓存与 validated time mapping adapter（2026-11-26 / v0.3.188）：新增纯 Python UbxRosEpochAdapter + UbxSourceTimeMapping，将已解码 NAV-PVT/HPPOSLLH/NAV-COV/NAV-STATUS records 与独立 receiver-time mapper 输出按 exact iTOW 组合。支持 records/mapping 任意先后到达、LRU capacity、stale expiry、conflicting duplicate/mapping retirement、explicit source_clock_id generation fence。区分 source GPS time validity 与 UTC stamp validity；GPS source mapping 有效但 UTC/leap-second mapping 无效时仍保留该差异，不允许下游伪造 NavSatFix UTC header。新增 9 组测试覆盖消息先后顺序、invalid mapping、generation、duplicate、capacity/stale、UTC validity split、mapping conflict 和 reset。实现提交：module 24707e07a6251ff2a030a214fda37dadf8b14b5d；test 0185d09bbf53c5ea00978a84ea705f2caafaa2e9；package export、README、Navigation 36 随后提交。该层不产生 receiver time mapping；固定版 driver 缺少 NAV-TIMEGPS/NAV-TIMELS，live rclpy subscriptions、NavSatFix publisher 与实际 mapper 仍未实现。CI 待 Humble/Jazzy 运行。


- GNSS ROS epoch/time mapping adapter 缓存与并发验收（2026-11-26 / v0.3.189）：UbxRosEpochAdapter 增加 RLock，允许 rclpy MultiThreadedExecutor 风格的并发 topic callbacks 串行化 exact-iTOW state；mapping 和四类 records 任意先后到达，需 explicit begin_generation(source_clock_id)，valid source mapping 与 UTC stamp validity 分离。CI 曾发现 stale expiry 测试暴露 iTOW resurrection：watermark 推进过期 pending 后同一次 _entry 可能重新创建相同 iTOW。修复为 stale tombstone 二次检查、expiry 使用最大 monotonic watermark、first_receive 取 mapping/records 中最早 callback time。Humble/Jammy + Jazzy/Noble 两个 CI runs 45755029444 与 45755029355 对应 head 4fbbf078bb0f83b657c78c0b87365282769d831e 均全部 success。该层仍不产生真实 time mapping；NAV-TIMEGPS/NAV-TIMELS parser、rclpy node、NavSatFix publisher 与设备/ROS 实测仍未完成。


- GNSS ROS 历元回调并发与代际屏障（2026-11-26 / v0.3.190）：固定版 aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e 的 rover launch 使用 component_container_mt，驱动发布 UBX-NAV-PVT/HPPOSLLH/COV/STATUS 原始 topics；项目质量链路明确不以 convenience fix topic 作为 RTK Fixed 权威输入。ros_epoch_adapter.py 以 RLock 串行保护四路 UBX callback、独立 time mapping、generation reset 和 pending cache；新增五路并发 callback 测试，必须恰好输出一个 observation。Actions run 45755029444 与 45755029355 在同一 head 4fbbf078bb0f83b657c78c0b87365282769d831e 上 Humble/Jammy 与 Jazzy/Noble 两项均 success。新增 doc/Navigation/35_gnss_ros_epoch_callback_concurrency_and_generation_barrier.md。明确 RLock 仅证明纯 Python adapter 数据结构并发安全，不等于真实 ROS MultiThreadedExecutor/DDS 验收；旧 generation 的 DDS queued callbacks 仍需有序 ingress barrier / generation token，reset 前必须 drain 或 fence 旧 callback。下一步优先实现 ROS 2 runtime adapter + executor integration tests，并在 NAV-TIMEGPS/NAV-TIMELS parser/time mapper 未验收前继续 fail-closed，不输出可信 GPS absolute time。


- NAV-TIMEGPS / NAV-TIMELS 原始 payload 解码（2026-11-26 / v0.3.191）：新增纯 Python 严格 decoder `ubx_time_messages.py` 与 synthetic tests。基于 u-blox ZED-F9P Interface Description UBX-18010854 R06 / protocol 27.10：NAV-TIMEGPS (01/20) 精确 16 bytes，解码 iTOW U4、fTOW I4、week I2、leapS I1、raw validity/tAcc；NAV-TIMELS (01/26) 精确 24 bytes，解码 signed currLs/lsChange/timeToLsEvent、source IDs、event GPS week/day、version、reserved bytes、独立 validCurrLs/validTimeToLsEvent。两个 decoder 都要求并保留 process_session_id、connection_generation、host monotonic receive time。结构解析不等于可信度判定：不将 validity/source 自动升级为 trusted GPS clock，不做 UTC conversion/week expansion，不绕过 source policy。新增测试覆盖 signed 字段、独立 validity、reserved 原样保留、精确长度、未知 TIMELS version、iTOW/fTOW 边界和 lifecycle context。新增 `doc/Navigation/36_ubx_nav_timegps_timels_payload_decoder.md`。R06 是 protocol 27.10 的 Early Production Information 文档，目标 ZED-F9P MON-VER/固件及对应 Interface Description revision 仍未采集；真实 USB/ROS ingress、raw capture、source policy、mapper 和实机验证未完成，等待本轮 CI。


- UBX-NAV-TIMEGPS/NAV-TIMELS receiver-time mapper（2026-11-26 / v0.3.190）：新增严格 payload decoder 和 UbxReceiverTimeMapper。按固定 F9 HPG 1.32 schema 解码 TIMEGPS 16-byte、TIMELS 24-byte；按 exact iTOW 配对，bounded pending/LRU/stale/skew/conflict checks；GPST source timestamp 由 week+iTOW+fTOW 计算并规范化 fractional week boundary；source_clock_id 包含 receiver session + GPS week。UTC stamp 独立 fail-closed：要求 TIMEGPS leapSValid、TIMELS validCurrLs、显式 trusted_leap_sources allowlist、source-adjusted TIMELS.currLs 与 TIMEGPS.leapS 一致；allowlist 默认空，source 0 hardcoded default 不可信，255 Unknown 不可信；BeiDou source 4 按协议差异 +14s 归一到 GPS-UTC。GPS source time 可有效而 UTC stamp 无效，禁止下游伪造 NavSatFix UTC stamp；不以 NAV-TIMEUTC 替代 TIMELS。新增 12+ 场测试覆盖解析、valid flags、精确配对、来源信任、BDS leap adjustment、week rollover、stale/capacity/conflict/session/concurrent callbacks。协议字段依据 u-blox F9 HPG 1.32 Interface Description, UBX-22008968, sections 3.15.25–3.15.26。实现提交：mapper module bc8918dc31c098b4febb41f14a6f5a61b1de13e7、test d6ccf8f615c5c886fbc268e8e613300bc0ef29ba；BDS offset normalization commits 6e3e8df615156c9b3a830bf514e4456fd1675262 / 0d3ca295bb0ce8fc8b02f0268f25593add1cc1aa；后续 lock/export/README/Navigation 37。CI 待 Humble/Jazzy 矩阵。


- UTC leap-transition ambiguity guard（2026-11-26 / v0.3.192）：审查 UbxReceiverTimeMapper 的 UTC POSIX stamp 生成路径，发现仅以当前 GPS−UTC offset 换算 Unix timestamp，无法表达 UTC 23:59:60，正闰秒瞬间可能与下一正常秒映射到相同 POSIX 时间。已加严 fail-closed：UTC stamp 还要求 NAV-TIMELS validTimeToLsEvent；timeToLsEvent ∈ {-1,0,+1} s 的保守切换 guard window 不输出 UTC stamp，但 GPST source timestamp 仍可 valid；source 0 firmware default 从 allowlist 中禁止，allowlist 仅允许显式 source ID 1..8。新增测试覆盖 event validity 缺失、±1s guard、guard 外恢复和 source 0 拒绝。更新 doc/Navigation/37。该策略避免把 leap second 伪装成普通 POSIX second；sec=60 leap-aware civil representation / transition evidence API 仍待实现。当前测试提交 `3dd6b350804eac3e29933bd50909b4bc6059470e` 与 mapper 修复提交 `a78b6f460c4a569943a4e42b11cdbd7720cfb9bc` 将由后续 CI 验证，尚未标记通过。

- GNSS leap-source/event validity 最终分层（2026-11-26 / v0.3.194）：对 NAV-TIMELS 当前 offset 与未来/最近 leap-event 字段做独立语义校验。UTC stamp 要求 TIMEGPS leapSValid、TIMELS validCurrLs、显式可信 source、source-adjusted GPS−UTC offset 处于 0..127 且与 TIMEGPS.leapS 一致；validTimeToLsEvent 只控制 event countdown 的可用性与 ±1s transition guard，不是当前 offset 的替代 validity。event flag 无效时 countdown 置 null，不单独否定 validCurrLs；lsChange 仅在 validTimeToLsEvent=true 时校验 {-1,0,+1}，避免无效 future-event 字段污染 current offset。source 0 firmware default 不可 allowlist；BDS source 4 +14s normalization 保留。测试扩展覆盖 invalid event payload 与 valid current offset 独立、event countdown omitted、负/超范围 GPS−UTC offset fail-closed、source0 拒绝。CI run `45756103543`（commit `c0b20ce631f0692cb6bcec2de06f36fb9de18cd5`）Humble/Jazzy 两项成功，覆盖 error-contract 对齐之前的修复；最新完整测试/fixture 与 source0 wording commits `b74ebf295419999f3557a052a57a6e884739c6ac`、`f34820c1c61ecd45411c81060b86bbb192554580`、`f498fe4b83f8f525c2a12867c0e206d70351d5b3`、`caced3828e9c5a7116c32211d6b422d285099907` 对应 CI 仍在运行，尚未作为通过证据。此前多轮失败根因已逐项定位：undefined leap_event_near、UbxSourceTimeMapping 缺 event metadata、错误信息与 regex 不一致、测试 fixture 缺 change 参数；不将失败 run 计入验收。R06/HPG protocol profile 与目标 ZED-F9P MON-VER 仍需对齐，真实 raw USB/ROS ingress、receiver session generation fence、sec=60 civil representation 和实机 leap transition 验证仍未完成。


- UBX receiver-time mapper leap policy CI 验收（2026-11-26 / v0.3.195）：最终代码/测试 head `caced3828e9c5a7116c32211d6b422d285099907` 对应 Actions run `45756478736`，Humble/Jammy 与 Jazzy/Noble 两个 job 全部 success；每个 job 121 tests、0 errors、0 failures、0 skipped。覆盖 TIMEGPS/TIMELS 精确 iTOW 配对、GPST week/fTOW 归一化、BDS source 4 +14s、source0 拒绝、GPS−UTC 0..127 范围、current leap 与 event validity 分离、event flag 无效时不暴露 countdown、event 有效时 ±1s UTC guard、lsChange 仅在 event flag 有效时验证、并发/过期/容量/冲突/session reset。早期失败 runs 的 root causes 均在最终 head 中修正；这些失败记录不作为验收结果。后续文档与 TaskPlan 仅做说明更新，不改变已测代码。该验收仅为纯 Python synthetic tests，不代表目标 ZED-F9P 固件、raw USB/ROS ingress、device generation fence、真实 leap event 或实机时间同步已通过。


- Receiver time mapping connection-generation fence（2026-11-26 / v0.3.196）：UbxReceiverTimeMapper.begin_session() 显式接收 connection_generation，并将 source_clock_id 固定为 receiver_session_id + connection_generation + GPS week；begin_session 更换 generation 会清空 pending/retired cache，拒绝旧代缓存跨代配对；connection_generation 必须为非负整数且拒绝 bool。新增 generation identity 与非法类型测试。最终代码/测试 head `d34f638da9b1a87021890953dfcdf87d3cea3433` 对应 Actions run `45756727874`，Humble/Jammy、Jazzy/Noble 两项全部 success，每项 123 tests、0 errors、0 failures、0 skipped。该机制只在调用方正确传入 DeviceRuntime/DeviceSession generation 时有效；仍不能自动识别已排队的旧 ROS/DDS callback，实际 ingress barrier、raw USB→mapper wiring、目标 F9P session evidence 和硬件拔插验证未完成。


- TIMEGPS/TIMELS mapper 与 canonical payload decoder 合并、session fence 闭环（2026-11-26 / v0.3.196）：修正 mapper 之前重复实现 TIMEGPS/TIMELS payload offsets 的问题，改为只消费 ubx_time_messages.py 的 UbxNavTimeGpsEpoch/UbxNavTimeLsEpoch immutable records。两个 decoder record 都携带 process_session_id、connection_generation、host monotonic receive timestamp；UbxReceiverTimeMapper.begin_session(process_session_id, connection_generation) 建立明确上下文；add_timegps/add_timels 拒绝旧 process session 或 connection generation；payload convenience methods 也必须由调用方显式传入 callback entry 时捕获的 session/generation，禁止用当前 generation 给旧队列帧重新贴标签。UbxSourceTimeMapping 新增 process_session_id/connection_generation，source_clock_id = process session + connection generation + normalized GPS week；UbxRosEpochAdapter 对有上下文的 mapping 校验 source_clock_id 与 session/generation/week 一致。新增 old-process callback、old-connection callback、reconnect flush/no-cross-generation pairing tests。移除 mapper 内重复 dataclass/decoder，统一 exports 到 ubx_time_messages.py。该修正针对之前只用 iTOW + current session string、可能误接纳旧 callback 的风险。真实 ROS DDS queued callback ingress drain/fence 仍需在 runtime adapter 中实现；本轮只证明纯 Python epoch/context fence。CI 待 Humble/Jazzy 矩阵。


- Canonical session-fenced UBX time epoch API（2026-11-26 / v0.3.197）：统一 UbxReceiverTimeMapper 只消费 `UbxNavTimeGpsEpoch` / `UbxNavTimeLsEpoch` typed records；payload bytes 解码集中在 `ubx_time_messages.py`，typed records 必须携带 process_session_id、connection_generation、receive_monotonic_ns。新增 `add_timegps_payload` / `add_timels_payload` convenience API 仅负责解码并委托 typed API；mapper 在配对前校验 session/generation，拒绝旧进程/旧 USB generation callback，并统计 stale_context_rejections。`begin_session(process_session_id, connection_generation)` 清空 pending/retired caches，source_clock_id 包含 process session + connection generation + GPS week。新增 old process callback、old connection generation callback、reconnect cache flush 等测试。最终 canonical API head `beefbebb915136f82da525129ef2adb57e104831` 对应 Actions run `45756871899`，Humble/Jammy、Jazzy/Noble 两项全部 success，每项 124 tests、0 errors、0 failures、0 skipped。该层仍要求 ROS callback 在 ingress 处传入正确的 process/generation identity；固定驱动的 UBX ROS messages 本身没有这些字段，旧 DDS queued callback 的有序 barrier 仍需真实 ROS runtime 实现。


- 四路 UBX ROS 消息的 process/connection generation fence（2026-11-26 / v0.3.198）：UbxNavPvtEpoch、UbxNavHpPosLlhEpoch、UbxNavCovEpoch、UbxNavStatusEpoch 现在都携带 process_session_id 与 connection_generation；ros_message_adapter 的四个 decoder 必须显式接收并验证这两个上下文；UbxRosEpochAdapter.begin_generation 要求明确 process/session、connection_generation、gps_week，消息和 time mapping 进入 pending cache 前都必须匹配 active session/generation/week；stale_context_rejections 可观测；UbxFourMessageEpochJoiner 对每条记录检查其 process/generation 与 source_clock_id 前缀一致。旧连接回调被拒绝测试已加入。Actions run `45757990351`，head `3a65c214245ce85258d233e8683159fd40c8c8ab`，Humble/Jammy、Jazzy/Noble 两项全部 success，每项 133 tests、0 failures。注意：本版本消息记录还没有独立 gps_week 字段，joiner 当前只检查 process/generation 前缀；GPS week rollover 时的旧 callback 仍需下一切片补齐 gps_week context 与有序 barrier。


- 四路 UBX epoch 完整 GPS-week fence（2026-11-26 / v0.3.199）：将 GPS week 从 NAV-PVT 单路上下文扩展为四路统一上下文。`ros_message_adapter.py` 四个 decoder 在 callback decode 前统一校验 process_session_id、connection_generation、gps_week，并把三者写入 PVT/HPPOSLLH/COV/STATUS immutable records；修复此前 HPPOSLLH/COV/STATUS 调用 `_context()` 时遗漏 gps_week 参数的运行时错误。`UbxRosEpochAdapter` 对四路记录及 time mapping 检查 active process/generation/week；`UbxFourMessageEpochJoiner` 检查每条记录 gps_week 与 canonical source_clock_id 精确一致。进一步补强无缓存入口 `build_observation_from_ubx_epochs()`：四条记录必须属于相同 process session、USB connection generation、GPS week，source_clock_id 必须精确为 `{process}:connection:{generation}:gps-week:{week}`，防止调用方绕过 joiner 后跨周拼接。测试补齐所有 dataclass fixtures 的 gps_week；覆盖四路 decoder 输出/拒绝 bool 与越界 week、四路 joiner stale-week、ROS adapter week rollover 后四路旧 callback 全拒绝而新周 records 可进入 cache、direct builder 跨周/跨 session/跨 connection/source-clock mismatch fail-closed。此前失败 runs `45759342219`、`45759346942` 及后续 runs 已定位为数据类新增 week 字段后的旧 fixtures 未同步、旧周 rollover fixture、以及后三路 ROS decoder context 漏传；不计入通过证据。当前代码/测试 commits `15ee11512a2194fc374066fe8bac43aa7cb101fa`、`8d3b57780f0f048634def3f64ff85868a9cd124d`、`53180da507da31278902e9c8b88971a5872843ee`、`dd2bf7a1dbeb398e4b9c3670e5c9ec8b4c58fa40`、`5ec1c2ad26579a44f570801c6efeb3b901ff3fab`、`7e8c64f12cb4c8634408f14ce80fc54337b262b8`、`341deb8fa5151668aa7285d6cefc7ee98a6d7a44`、`c2803262e76bbffd9d0621aea1adf51d28f46e2c`、`473c355e03dd492147045297f641f97dfcccb9be`、`26f1ae07d2202d1f6d8b72db5e2c20b8f21e0112`、`afd9fc290db35e9922d3c6cf503a3003d0275271`。最终 Humble/Jazzy CI 尚待最新 head 运行完成，未标记通过。该纯 Python context fence 不等于 ROS DDS queued callback executor barrier；真实 callback ingress must capture immutable session/generation/week at receipt and drain old callbacks before activation of new generation。


- 四路 GNSS epoch GPS-week fence CI 验收（2026-11-26 / v0.3.200）：最终代码/测试 head `afd9fc290db35e9922d3c6cf503a3003d0275271` 对应 `gnss-quality-ci` run `45759750171` 与 `ros2-package-ci` run `45759750178`，Humble/Jammy、Jazzy/Noble 两个 workflow 均全部 success；gnss-quality 两个环境各 141 tests、0 errors、0 failures、0 skipped。该 head 包含四路 ROS decoder GPS-week propagation、direct four-message builder 的 session/connection/week/source_clock_id 校验、旧周跨四路 callback 拒绝与所有旧 fixture 修复。此前失败 runs 的问题均已定位，不计入验收。纯 Python 证据不等于真实 rclcpp/rclpy MultiThreadedExecutor/DDS queue barrier；当前尚未实现 raw USB frame → ROS ingress lifecycle token、旧 DDS callback drain 或 F9P 设备实测。


- GNSS USB frame/lifecycle ordered ingress event stream（2026-11-26 / v0.3.201）：新增 `GnssIngressQueue`，将 `GenerationStarted`、`Frame`、`DeviceLost`、`TransportFault`、`Stopped` 放入同一 bounded event deque；每个 event 带显式 process_session_id、connection_generation、在 queue mutex 内分配且跨 generation 不重置的 ingress_sequence，以及 USB completion callback entry 的 host steady_clock receive_monotonic_ns。`GnssUsbStreamConfig.process_session_id` 现在必填，由上层按 process lifetime 提供；start 在提交首个 IN transfer 前发布 GenerationStarted；每帧由 ingress queue 统一打序；NO_DEVICE/transport fault 先关闭当前 generation 的 frame-ingress gate，再 cancel remaining transfers；成功 drain/shutdown 后追加 Stopped。旧 generation callback 拒绝；frame overflow 按 DropOldest/RejectNewest；control events 优先，可驱逐最旧 frame；若 queue 已满且只剩 control events，拒绝新增 control、fail-closed 并统计 control_event_overflow_failures。新增 `try_pop_event()`；旧 `try_pop_frame()` 保留但会消费并丢弃 control events，只允许 legacy frame-only consumers 使用。新增 CTest `test_gnss_ingress_queue` 覆盖全局 sequence、generation transition、stale frame、DeviceLost ordering、control priority eviction、control-only overflow fail-closed、RejectNewest；扩展 `test_gnss_usb_stream` 验证真实 stream→event queue 的 synthetic integration、session metadata、generation event 先于 frame、Stopped 在 shutdown drain 后出现。早期 CI failures `45760503800`（错误预期 control eviction 计数）、`45760626534`（GnssUsbStream initializer/member 尚未完整替换）、`45760634535`（旧 QueuePushResult 比较和 stop 处遗留 frame_queue_）均已定位并修复；后续 `45760726094`、`45760916265` 四个 job 全 success，ASan/UBSan 与 TSan 各运行 10 个 CTest tests、0 failures。最新 warning-cleanup head `4ed27fb20afd35f08d819078606395a7f6b34e03` 对应 run `45761176296` 正在验证，尚未最终标记通过。该实现仅为 C++ synthetic/fake USB stream；process_session_id 的唯一性由调用方负责；仍未实现 ROSIDL/rclcpp bridge、真实 DDS callback queue barrier、物理 NO_DEVICE/reconnect 或 ZED-F9P 实测。


- Ordered GNSS ingress queue 最终 CI 验收（2026-11-26 / v0.3.203）：warning-cleanup 代码 head `4ed27fb20afd35f08d819078606395a7f6b34e03` 对应 Actions run `45761176296`，四个 job 全部 success：GCC C++17 + ASan/UBSan CTest（10/10）、ThreadSanitizer CTest（10/10）、Clang libFuzzer smoke、production libusb 1.0 binding compile + native bridge smoke。最终日志无 multi-character literal warning。前序 run `45760916265` 也全 success，但 `4ed27f` 为当前无警告最终验收 head。该证据覆盖 standalone parser/queue/fake USB stream，不覆盖物理 USB、ROS 2 executor/DDS barrier 或目标 F9P。


- GNSS ingress terminal Stopped event backpressure 修复（2026-11-26 / v0.3.204）：发现 bounded ingress queue 在 capacity=1 或控制事件占满时，`GnssIngressQueue::close()` 会因无可驱逐 frame 而无法追加 `Stopped`，但旧实现把 `closed_` 当作 close 完成标志；第二次 close 直接返回 true，且 `GnssUsbStream::stop()` 忽略 close 返回值，导致调用方可能把“停止事件未入队”误认为成功。修复为独立 `stopped_event_recorded_` 状态；close 失败仍保持 frame-ingress closed，但允许消费队列后重试写入 `Stopped`；只有真实记录后重复 close 才幂等返回 true；stats 暴露 stopped_event_recorded；stream stop 传播 ingress close 结果。新增 capacity-1 测试覆盖 GenerationStarted 占满→close false→消费→close retry true→Stopped sequence 1→重复 close true。代码 commits：queue header `46da69873793fa5e9610d8080eef24f5963273c7`、测试 `f9f1dd624dc86d22ef8ac326eca019dcdb55941d`、stream propagation `1a7d2436e427f8c7e48247343e49d501c26ec8a4`；文档 Navigation 34 已更新。CI run `45763745597`（queue header commit）TSan 与 libusb binding job 已成功，ASan/UBSan 与 Clang fuzz 仍在运行；后续 test commit run `45763748874` 被紧接着 push 取消，最新 stream commit run `45763754376` pending。尚无最终 head 完整 CI 证据，暂不标记通过。下一步等待最新 `nav` head 对应 sanitizer/TSan/fuzzer/libusb 全矩阵完成，检查 capacity-1 重试用例及 `stop()` 语义；之后继续设计 C++→ROS 2 ingress bridge 与真实 executor callback barrier，保持 nav 分支。


- GNSS ingress terminal Stopped event 修复 CI 验收（2026-11-26 / v0.3.205）：最终代码 head `1a7d2436e427f8c7e48247343e49d501c26ec8a4` 对应 Actions run `45763754376`，四个 job 全部 success：GCC C++17 + ASan/UBSan CTest 10/10、ThreadSanitizer CTest 10/10、Clang libFuzzer smoke、production libusb 1.0 binding compile/CTest 1/1。该 head 验证 queue terminal-state retry、capacity-1 `Stopped` overflow→drain→retry、close 幂等以及 GnssUsbStream::stop() 传播失败；之前仅 queue header 的 run `45763745597` 全部 success，但最终以包含 test 与 stream propagation 的 `45763754376` 为准。文档 `doc/Navigation/34_gnss_usb_stream_decoder_bridge.md` 已记录语义。证据仍限于 synthetic/fake USB 和 standalone C++ 测试，不代表物理 F9P USB、ROS 2 executor/DDS ingress barrier 或自动重连验收。下一步审计同一 generation 多个 pending IN transfer 同时返回 NO_DEVICE/fatal status 时是否重复发布 DeviceLost/TransportFault，并设计首个终态事件胜出、失败可重试、重复 callback 幂等的状态合同；随后推进真正 C++→ROS 2 ingress bridge 和旧 DDS callback drain barrier，保持 nav 分支。


- GNSS ingress per-generation terminal event 幂等与 generation transition 原子性（2026-11-26 / v0.3.206）：继续审计多个并发 IN transfer 在同一 generation 上相继报告 NO_DEVICE/fatal status 的路径，发现旧 `mark_device_lost()` / `mark_transport_fault()` 可重复追加终态控制事件，且首个终态事件因控制队列满而入队失败时，没有保存其类型供重试；`begin_generation()` 也会先修改 active generation，再尝试追加 GenerationStarted，可能出现 generation 已切换但生命周期事件缺失。已实现每代 first-terminal-cause-wins：DeviceLost 与 TransportFault 互斥，重复同类 callback 幂等，不同类后续事件拒绝；终态控制事件入队失败保留 type，允许同类重试，close() 会先 flush pending terminal event 再写 Stopped；新 generation 只能在上一代 terminal event 已记录或 Stopped 已记录后启动；GenerationStarted 容量准入先检查，失败时不修改 current_generation。新增测试覆盖终态 callback 重复/冲突、终态事件满队列重试、active generation 禁止替换、GenerationStarted 入队失败不改变 generation。代码 commits：header `6d21bfb9ff458d6fd3f4f80142c1b6a5328df1a2`、terminal tests `2a6b3f96c412caa1bb513c837508003376c28244`、atomic generation admission `5e92191ac58578c34f7fdba8ba7416f0a7482180`、generation atomicity tests `525087e5c9b6ce7ceaf7980323b9055f1b6b7a28`；doc/Navigation/34 §9 已更新。CI run `45764222163` 对 header commit 已 success；run `45764230311` 的 tests commit 仍在运行；generation admission commit run `45764302116` 因后续 push 取消；最终 tests commit run `45764307051` pending。最终 head 完整 ASan/UBSan、TSan、Clang fuzzer、libusb binding 矩阵尚未通过验收。下一步检查最终 run 的失败/结果，再审查事件队列 restart/terminal semantics 与真实 ROS bridge 边界；继续只在 nav 分支。


- GNSS ingress stop 后迟到终态 callback 防护（2026-11-26 / v0.3.207）：继续检查 DeviceLost/TransportFault 与 Stopped 的时序，补充一个边界：即使正常 DeviceRuntime callback drain 合同要求 Stopped 之后不应再有回调，队列 API 仍应拒绝在 Stopped 后追加新的终态事件，防止调用层误用或异常晚到通知污染生命周期序列。`mark_device_lost()` / `mark_transport_fault()` 现在在 close 已提交且不存在待重试 terminal cause 时拒绝事件；此前因队列满而已保留 terminal type 的事件仍可重试。新增测试验证正常 `GenerationStarted → Stopped` 后，迟到 DeviceLost 和 TransportFault 均被拒绝，且不会新增 control event。代码 commits：header `91599bed4a9bdfa8dde41b5c8601c2f4cb2f3881`、test `ab33426a8b8062700a78e95d98a82e049a9aaedf`；doc/Navigation/34 §10 已更新。上一完整代码 head `525087e5c9b6ce7ceaf7980323b9055f1b6b7a28` 的 Actions run `45764307051` 全四 job success（ASan/UBSan CTest 10/10、TSan 10/10、Clang libFuzzer、libusb binding）；本次 late-callback 修改的最终 head `ab33426a8b8062700a78e95d98a82e049a9aaedf` 对应 run `45764506375` pending，header commit run `45764498865` 正在执行。尚未将新修改标记 CI 通过。下一步取得最终 head 完整 CI 结果；然后对 GnssUsbStream restart、queue drain、first-terminal/Stopped 顺序做跨组件集成测试，之后进入 C++→ROS 2 bridge 的 executor/DDS ingress fencing 设计与实现，继续只在 nav 分支。


- GNSS ingress terminal-event idempotence CI 验收（2026-11-26 / v0.3.208）：最终 queue code/test head `ab33426a8b8062700a78e95d98a82e049a9aaedf` 对应 Actions run `45764506375`，四个 job 全部 success：GCC C++17 + ASan/UBSan CTest 10/10、ThreadSanitizer CTest 10/10、Clang libFuzzer smoke、production libusb 1.0 binding compile/CTest 1/1。该 head 覆盖 first-terminal-cause-wins、同类终态重复 callback 幂等、冲突终态拒绝、terminal event 入队失败后重试、active generation 替换拒绝、GenerationStarted admission 失败不修改 current_generation、Stopped 后迟到终态 callback 拒绝。上一代码 head `525087e5...` 的 run `45764307051` 也全成功；本次以 `45764506375` 作为最终队列逻辑证据。注意测试仅是 standalone synthetic queue，不等于多真实 USB completion 的设备行为。下一步新增 GnssUsbStream 完整 stop→restart 集成测试，确认 Stopped 与下一代 GenerationStarted 的全局 ingress_sequence 连续、generation 单调递增、decoder partial state 不跨代；之后再进入 ROS 2 bridge。


- GnssUsbStream stop→restart 跨 generation 集成测试（2026-11-26 / v0.3.209）：扩展 `test_gnss_usb_stream`，对同一 `GnssUsbStream` 对象执行 generation 1 start→Frame→stop→Stopped，再次 start 得到 generation 2→Frame→stop→Stopped；验证 ingress_sequence 跨 generation 全局严格递增、不重置，GenerationStarted/Frame/Stopped 的 generation 标签一致，Fake DeviceSession 的 device/context 可第二次重新 open/close。该测试覆盖真实 stream/runtime class 与 fake libusb API 的集成，不等于物理拔插/hotplug。代码 commit `f09ccb359160b9a40bcd9f020e25b552bd8e6b00`；doc/Navigation/34 §11 已更新。Actions run `45764761179` 正在执行四 job 矩阵，尚未取得结果。下一步根据 CI 结果修复 restart 语义或验收，再检查 ROS 2 runtime bridge 的构建依赖、消息合同、event queue 消费线程和 callback drain barrier；保持 nav 分支。


- GnssUsbStream stop→restart integration CI 验收（2026-11-26 / v0.3.210）：同一 stream 对象 generation 1→stop→generation 2→stop 的集成测试 head `f09ccb359160b9a40bcd9f020e25b552bd8e6b00` 对应 Actions run `45764761179`，四个 job 全部 success：ASan/UBSan CTest 10/10、TSan CTest 10/10、Clang libFuzzer smoke、production libusb binding compile/CTest 1/1。验证了同一 GnssUsbStream/LibusbDeviceRuntime 在 stop 后可重新 open，connection_generation 递增，GenerationStarted/Frame/Stopped ingress_sequence 跨代连续递增，设备句柄与 libusb context 第二次释放。该结果仍是 fake libusb API 集成，不代表物理 USB 拔插/hotplug。下一步构建 Python raw ingress lifecycle consumer，把 C++ GnssIngressEvent 的 GenerationStarted/Frame/DeviceLost/TransportFault/Stopped 事件按 ingress_sequence 串行转换为 canonical TIMEGPS/TIMELS typed records 并驱动 mapper session reset；这会为后续 ROS 2 message bridge 提供可测的 transport-independent 消费合同，但不冒充已完成 rclcpp/rclpy/DDS bridge。


- Python raw GNSS ingress lifecycle consumer（2026-11-26 / v0.3.211）：新增 `GnssIngressEvent` Python representation 与 `GnssIngressEventProcessor`，把 C++ `GnssIngressEvent` 的 event_type/process_session_id/connection_generation/ingress_sequence/receive_monotonic_ns/protocol/frame bytes 映射为可测试消费合同。Processor 强制 mapper `require_ingress_sequence=True`；按单一 event sequence 串行消费 GenerationStarted/Frame/DeviceLost/TransportFault/Stopped；GenerationStarted 开启 mapper session；Frame 事件经 `decode_ubx_time_ingress_frame()` 再校验 UBX sync/declared length/checksum，仅 TIMEGPS/TIMELS 进入 canonical mapper，非 time UBX/RTCM3/NMEA 只计 ignored；DeviceLost/TransportFault/Stopped 清空未配对 epoch；拒绝旧 process/connection generation、重复/乱序 ingress sequence、重复终态事件、terminal/Stopped 后 frame、未以 GenerationStarted 开始的新 process session。新增 7 项 processor tests，覆盖 exact-iTOW time pair、non-time frame sequence consumption、DeviceLost→generation 2 fence、Stopped ordering、duplicate sequence rejection、新 process session sequence reset、mapper ingress sequence requirement。代码 commits：processor `e0995f5671cf5be57bdc96ecc51285c892b63167`、exports fix `4a539cefc458b713413ae822c376aae56afbf9be`、tests `f37732c5ec9ccdd20c396b4dfb960ce0e9f540e8`；doc/Navigation/34 §12 已更新。`gnss-quality-ci` run `45765454408`（head `f37732c5ec9ccdd20c396b4dfb960ce0e9f540e8`）Humble/Jammy、Jazzy/Noble 两项全部 success；同一 head 的通用 ROS2 package workflow run `45765454406` 当时仍 in progress，与本 Python 包测试不同。此处理器仍是纯 Python consumer contract，不包含 rclpy subscription、ROSIDL message、C++ binding、DDS reliability/QoS 或 executor callback barrier；不得视为 C++→ROS 2 bridge 完成。下一步取得通用 workflow 最终结果，并为 Python consumer 增加严格 event receive timestamp/order、bounded ingress buffering 或 ROS subscriber serialization 设计；再实现 ROS 2 message bridge。


- Python ingress event host monotonic timestamp fence（2026-11-26 / v0.3.212）：在 `GnssIngressEventProcessor` 中增加 receive timestamp ordering contract：同一 process_session_id 下，`ingress_sequence` 必须严格递增，`receive_monotonic_ns` 必须非递减；允许相同 timestamp，因为一个 USB completion 可解析出多条 Frame 并共享 callback-entry 时间戳；process session 改变时重置 timestamp epoch。新增测试覆盖时间倒退拒绝、相同 callback timestamp 接受，并验证拒绝事件不消费 ingress sequence。代码 commits：processor `5234102753bad2fa0b315376694e861e1d34662f`、tests `821c6fa2296a7ef1467ee60b0603cb4b5699154a`；doc/Navigation/34 §12 已补充。最终 Humble/Jazzy CI 尚未完成，待验证该时间顺序约束与全部 ingress processor tests。该约束只在 consumer 看到的 event stream 上校验 monotonic metadata；不能替代 ROS DDS callback ordering 或跨主机 monotonic clock 比较。


- ROS 2 GNSS ingress wire interface（2026-11-26 / v0.3.213）：新增独立 ament_cmake/rosidl package `robodog_gnss_interfaces` 与 `msg/GnssIngressEvent.msg`，把 C++ ordered event stream 映射为单 topic wire contract：event type（GenerationStarted/Frame/DeviceLost/TransportFault/Stopped）、process_session_id、connection_generation、global ingress_sequence、host steady-clock receive_monotonic_ns，以及 Frame 的 protocol/checksum/frame_sequence/frame_connection_generation/frame_bytes。刻意不使用 std_msgs/Header，避免把 host monotonic clock 冒充 ROS time/UTC/GPS time。定义协议枚举常量与生命周期事件空 frame 字段约定；README 要求 subscriber 检查 frame_generation==event_generation 并按 ingress_sequence 串行处理。新增 Humble/Jazzy dedicated `gnss-interfaces-ci.yml`。文件 commits：message `1739937fd998d8be0546af660a755b0062ed6ceb`、package.xml `4bda3e034ba1a5ddb9968036297bd48049e43c6b`、CMake `ac4285bbbbc7be63b995ec1df9ed77550c00fd42`、README `808c3dc5f13edb5d428bc7a3ee706b77bec87fb3`、workflow `70f5ad6a1e6f18b92045779519b9f61805565593`；`src/README.md` 已索引。专门 CI run `45766147161` 正在运行；通用 ROS2 package CI 也因 src/** 变更触发，但它目前只构建 `robodog_lite3_bridge`，不作为本接口包的构建证据。包 license 字段保留 `UNSPECIFIED`，因为仓库根目录没有 LICENSE；这是显式治理阻塞，不代表授权已确认。当前只完成 ROSIDL message contract，尚无 C++ rclcpp publisher/component、libusb-to-ROS wiring、QoS contract、subscriber serialized executor、DDS queue drain barrier 或实机验证。下一步以专用 Humble/Jazzy CI 验证接口生成，再实现 ROS 2 transport publisher package，先以 fake device API 做 node integration tests。


- GNSS ingress dropped-frame watermark sequence-prefix CI 验收（2026-11-26 / v0.3.214）：修正 `GnssIngressQueue` 的丢帧累计值语义：`dropped_frame_events_total` 不再在 `try_pop()` 时读取全局最新统计值，而是在事件入队/保留期间维护该事件序号前缀的累计丢帧值。DropOldest 删除 Frame sequence `s` 后，只更新队列中 `ingress_sequence > s` 的后续事件；更早的 GenerationStarted/Frame 不会被未来发生的丢帧反向污染。`GnssIngressEventProcessor` 验证 watermark 非递减、不得大于当前 event sequence、首个 GenerationStarted 必须为 0，并用 watermark 增量解释 ingress sequence gaps；terminal event 前仍有未解释 drop 时 fail-closed。此前 C++ 测试曾错误要求早于丢帧的 GenerationStarted 带有后续累计值 2，导致 run `45767978458` 失败；修正期望后，C++ queue/parser head `37211466da364fab66ddc154efbd42be3ca18413` 对应 run `45767985134` 四 job 全部 success（ASan/UBSan、TSan、Clang libFuzzer、production libusb binding）。Python processor invariant commit `001df2702b9091513d1f03071621ab1c08c7be2c` 对应 GNSS quality run `45768191320` 曾因测试仍把 watermark 1 放在 sequence 0 的 GenerationStarted 而失败；测试 fixture 修正 commit `1553e3d5d2101e374219bf0a28256ca0fce33ca2` 对应 run `45768198385` 的 Humble/Jammy 与 Jazzy/Noble 均成功；同一 head 的通用 ROS2 package run `45768198367` 成功。当前 nav HEAD `f08e43ddbc56ea3400f75ee13697f1db2277f939` 为上述已测代码后的文档提交。该验证仅覆盖 bounded queue 与 Python consumer 的 synthetic tests，不代表 ROS DDS callback order/QoS、rclcpp publisher 或物理 USB ingress 已验收。下一步实现独立 `robodog_gnss_transport` ROS 2 publisher/runtime package，将 `GnssIngressQueue` 的 ordered event stream 发布为 `robodog_gnss_interfaces/GnssIngressEvent`；必须设计单一 consumer thread/serialized callback、bounded queue backpressure、DDS QoS 与 shutdown drain barrier，并以 fake transport node integration tests 在 Humble/Jazzy 验证。接口 package license 仍为 `UNSPECIFIED`，根仓库 LICENSE/授权治理未解决；未获许可确认前不对外发布安装包或作授权承诺。


- GNSS ROS 2 transport publisher 第一实现与双发行版 CI 验收（2026-11-26 / v0.3.215）：新增 `robodog_gnss_transport` ament_cmake package，复用单一源码位置的 `navigation/ubx_rtcm_stream` C++17 core 与 production libusb binding；新增 `gnss_usb_transport_node`，要求显式 VID/PID + optional serial，生成 process_session_id，单一 publisher-consumer thread 消费 `try_pop_event()` 并转换为 `robodog_gnss_interfaces/GnssIngressEvent`。Reliable/volatile/KeepLast QoS，DDS history depth 不小于 ingress queue capacity；在首个 subscription match 前暂停 queue pop，使有界 ingress queue 保留 GenerationStarted，shutdown 则无论 subscription count 都 drain。增加转换测试（lifecycle sentinels、UBX/RTCM3/NMEA、checksum、frame-generation fence、missing frame 等）及真实 ROS 2 publisher/subscriber worker-thread 顺序测试。Dedicated Actions run `45771062207`，最终 head `b6e5fa77e71f5985a4f1799c0cb39f08307011b7`，Humble/Jammy 与 Jazzy/Noble 全部 success；每套环境 6 个 conversion assertions + 1 个 ROS delivery test，CTest 2/2 passed，colcon test summary 9 tests、0 errors、0 failures、0 skipped。此前失败 runs `45769645731`（ament link signature 混用、Humble 缺 pkg-config）、`45769783321`（同一依赖未安装）、`45770479139`（delivery test 文件未保留在分支 tree）均已定位并修复，不计入验收。订阅匹配门控代码在 run `45770375857` 的两发行版构建/测试成功；完整 delivery test 以 `45771062207` 为最终证据。该 CI 不验证真实 USB、实际 VID/PID、DDS 断连恢复/资源限制、ZED-F9P firmware 或传感器数据。下一步将 publisher worker 抽成可注入的 `GnssIngressPublisherPump`，把真实 ROS Publisher、fake ingress source、subscription match gate 与 shutdown drain 组合成可重复的 ROS integration test；之后再接 Python ingress processor / localization subscriber。包 license 仍为 `UNSPECIFIED`，未确认根 LICENSE 前不作公开授权声明。


- GNSS ingress ROS-to-Python 边界类型安全与 publisher pump 验收（2026-11-26 / v0.3.216）：复核 `GnssIngressPublisherPump` 的可注入单 consumer worker、subscriber match gate、shutdown drain 及 ROS delivery integration test；pump abstraction 与 production node integration 代码 head `41237827ff23688b9830b0490bbd41d5603a6e71` 的 GNSS transport CI run `45772288328`（Humble/Jammy、Jazzy/Noble）与通用 package CI `45772288336` 均成功。进一步审查 Python `GnssIngressEventProcessor` / `GnssIngressEvent.from_ros_message`，发现 bool/float 可利用 Python 相等语义混入 uint/enum 检查（例如 `True == 1`、`0.0 == 0`），且 lifecycle sentinel 字段没有类型/范围校验。已新增严格 uint8/uint64 校验、process_session_id 校验、frame_bytes uint8 sequence 转换异常归一化、Frame protocol/checksum exact-type 校验；增加 bool/float/负值/越界 frame byte 回归测试。最终代码 head `c8110c6f62c4f9f145771d690376140042c9a454` 对应 GNSS quality CI run `45773830607` 与通用 package CI run `45773830606` 均成功；Humble/Jammy 和 Jazzy/Noble 每套各 166 tests、0 errors、0 failures、0 skipped。前一 mapper-only commit `9f0d7f61d3cbf091d08dbc1feeb11853b80ab2ee` 对应 runs `45773768210` / `45773768225` 也成功。上述测试是纯 Python processor + ROS package build 验证；不等于真实 DDS 压力/丢包、USB receiver 或 localization consumer 实测。下一步建立独立 ROS 2 Python ingress consumer/runtime：订阅 `GnssIngressEvent`，单线程消费并调用 processor，明确 sticky fail-closed 错误策略；定义 receiver-time mapping ROSIDL message 并发布映射结果，为后续 NavSatFix/NAV-PVT 四流 epoch join 与 localization adapter 提供有 generation/session fence 的时间输入。保持 quality core transport-independent，不在该包引入 rclpy。接口及新 runtime package license 仍受根仓库 LICENSE 缺失约束，`UNSPECIFIED` 不得视作授权。


- GNSS receiver-time ROS 2 Python consumer/runtime 第一实现与 Humble/Jazzy 验收（2026-11-26 / v0.3.217）：在保持 `robodog_gnss_quality` transport-independent 的前提下，新增 `robodog_gnss_time` ament_python package。新增 `GnssReceiverTime.msg`，显式保留 GPST `source_timestamp_ns` / `source_clock_id`、host monotonic receive time、UTC stamp valid flags、GPS week、time accuracy、current leap offset/source、reported leap offset、event validity/countdown、process session 与 connection generation。新增 strict ROS mapping adapter，所有 nullable numeric 字段以 `*_valid` + zero sentinel 表示，不把缺失值伪装成零；校验范围/类型及 UTC/event-validity 一致性。新增 `GnssIngressConsumer` sticky fail-closed wrapper：任何 ROS message 解析、event ordering/generation/watermark、processor 或 mapping publisher 异常都会锁存 fault，后续事件拒绝处理。新增 `gnss_receiver_time_node`，采用 SingleThreadedExecutor、Reliable/Volatile/KeepLast QoS，默认 `trusted_leap_sources=[]` fail-closed；只在显式配置可信 NAV-TIMELS source ID 1..8 后才允许 UTC stamp。新增真实 ROS publisher/subscriber integration test，以 synthetic TIMEGPS/TIMELS frame 验证 `/gnss/ingress` 到 receiver-time mapping 消息的完整链路；另有 adapter nullable/range tests 与 sticky failure tests。Dedicated CI workflow `.github/workflows/gnss-time-node-ci.yml` 最终 commit `0136f7ba33f8d3db24c458198f63912997b90a43` 对应 run `45775976049`，Humble/Jammy、Jazzy/Noble 两 job 全部 success，每套 11 tests、0 errors、0 failures、0 skipped；此前 failures `45775352813`、`45775469754`、`45775627849` 均因 integration test 在 Node 构造后才 set topic parameters，subscription 已绑定默认 topic；已改为 constructor `parameter_overrides` 并在最终 run 双发行版通过。通用 package CI 同一 head `45775976014` 虽成功，但该 workflow 只构建 `robodog_lite3_bridge`，不作为 GNSS runtime 的验收证据；专用 `45775976049` 才是本包的验收依据。quality core CI `45773830607` 仍保持双发行版 success。此次测试只证明 synthetic ROS path/typed message/processor；不证明真实 ZED-F9P USB、固件/协议版本、真实闰秒、DDS overload/resource limits 或定位融合。下一步对 receiver-time output 接入 `UbxRosEpochAdapter`：定义 NAV-PVT、HP-POS-LLH、NAV-COV、NAV-STATUS ROS input contracts / source adapters，并以 exact iTOW + session/generation + receiver-time mapping join，输出统一 `GnssObservation`，之后再接 RTK quality gate；不得用 ROS Header stamp 或墙钟替代接收单调时钟/接收机 GPST。根仓库 LICENSE 缺失，两个新增 ROS 包仍为 `UNSPECIFIED`，禁止作公开授权承诺。


- GNSS receiver-time 到四流导航历元 ROS 2 observation joiner 第一实现与双发行版验收（2026-11-26 / v0.3.219）：在 `robodog_gnss_interfaces` 新增 `GnssNavPvt`、`GnssNavHpPosLlh`、`GnssNavCov`、`GnssNavStatus` 四种 decoded UBX 输入合同及 `GnssObservation` 输出合同，并加入 rosidl generator。输入消息保留 iTOW、GPS week、process session、connection generation 与对应 raw flags；不依赖 ROS Header stamp。新增 `robodog_gnss_time.ubx_ros_epoch_runtime` strict source adapters：按 NAV-PVT raw flags 解码 gnssFixOK/carrSoln，按 NAV-STATUS flags/fixStat 独立交叉检查，按 HPPOSLLH invalidLlh gate 所有 LLH 分量，按 NAV-COV posCovValid gate 六个 NED covariance terms；对字段类型/范围、NaN/Inf、session/generation/week、可选值 validity sentinel 做严格检查。新增 `UbxRosEpochRuntime`：在没有 mapping 时可缓存同一初始 context 的 raw records，但绝不发出 observation；仅 valid receiver-time mapping 可以激活/切换 generation，其他 generation raw callback 丢弃；严格调用现有 `UbxRosEpochAdapter` 完成 exact iTOW + process session + connection generation + GPS week + GPST mapping join。新增 `gnss_observation_node`（SingleThreadedExecutor、Reliable/Volatile QoS、bounded epoch cache/age/skew 参数、sticky fail-closed），发布包含 GPST source timestamp/clock ID、host monotonic receive time、位置、RTK 状态、ENU covariance 和 optional UTC/leap metadata 的 `GnssObservation`。本轮新增 observation/quality ROS identity adapter（v0.3.226），尚待 Humble/Jazzy CI 验证。NAV-COV NED→ENU 变换由既有核心算法完成，Down 轴 cross-term 正负号按坐标变换处理。新增 7 项纯 source/runtime 测试与 ROS publisher/subscriber 端到端 integration test；首次 integration run `45779018472` 仅因高精度 HPPOSLLH 的 1e-9° residual 使浮点断言使用了错误的精确相等而失败，改为数值容差后最终 dedicated workflow `.github/workflows/gnss-time-node-ci.yml` commit `37d3db6ba446ac32257346c4f784051cefb94ed5` 对应 run `45779263570` Humble/Jammy、Jazzy/Noble 全部 success，各 19 tests passed（0 failures）。中间 unit/runtime CI `45778898043` 双发行版成功；`ros2-package-ci` 最终同 head run `45779263564` 尚待结束，不作为本包验收前提。新增接口 README 与 runtime README，说明 topic contracts、QoS、参数及未验证边界。该结果只验收 synthetic ROS messages 与软件 join path；尚无已认证上游驱动发布这些自定义 topic，尚未接真实 ublox_dgnss raw USB stream/ROS driver，也未验证 ZED-F9P 实物、真实固件/协议、DDS 过载/丢包、RTK quality gate、NavSatFix/localization consumer 或机器人导航效果。下一步：审计上游驱动是否能保真发布四类 UBX 解码字段与同一 session/generation；实现实际驱动 source adapter/bridge；然后把 `GnssObservation` 接入独立 RTK quality gate，并定义 NavSatFix/定位消费端的失效传播与恢复合同。根仓库 LICENSE 缺失，新增 ROS interface/runtime package 的 `UNSPECIFIED` 仍不是授权。


- 固定版 ublox_dgnss decoded ROSIDL 适配审计与合同修正（2026-11-26 / v0.3.220）：审计 `aussierobots/ublox_dgnss@9d4f5addbc72d092c57dde99b20712258e96e81e` 的四类真实 publisher 与消息定义。确认 upstream 发布相对 topics `ubx_nav_pvt`、`ubx_nav_hp_pos_llh`、`ubx_nav_cov`、`ubx_nav_status`；ROSIDL 提供 decoded semantics 而不是原始完整 flags byte：PVT `gnss_fix_ok` / `carr_soln.status` / `invalid_llh`，HPPOSLLH 每个坐标/HP 分量独立 `invalid_*`，COV `pos_cor_valid`，STATUS `gps_fix_ok` / `carr_soln_valid` / `carr_soln.status`。修正四类 `GnssNav*` normalized ROSIDL，不再伪造 `raw_flags`；field-level adapters 直接兼容上游嵌套字段与 HPPOSLLH 个别 invalid flags，并显式注入 process session / connection generation / GPS week。确认 upstream Header stamp 来自 USB callback 内 `rclcpp::Clock().now()`，仅主机接收时钟采样，不是 GPST；本项目 source adapter 不使用 Header stamp。确认 upstream `ublox_nav_sat_fix_hp_node` 缓存最近 position/covariance/status 并在 HPPOSLLH callback 发布，没有跨三个 topic 的 exact iTOW join，也没有在 covariance callback 以 `pos_cor_valid` gate，因此不能把它的 `/fix` 当作本项目历元一致性权威。确认默认 launch `ublox_rover_hpposllh.launch.py` 未启用 COV/PVT，`ublox_rover_hpposllh_navsatfix.launch.py` 启用了 COV 但仍未启用 PVT；完整四流必须额外启用 `CFG_MSGOUT_UBX_NAV_PVT_USB`，并实测四路频率。上游 ROSIDL 没有 process_session_id/connection_generation/GPS week 或 attach/detach generation；field adapters 需要外部可信 lifecycle context，单靠 Header/iTOW 不能保证 reconnect fence。新增 `doc/Navigation/38_pinned_ublox_dgnss_ros_source_adapter_audit.md`，记录精确源码链接、字段映射、时间戳、launch 缺项和 generation 缺口。最终 schema/runtime/tests/documentation head `905b066828c55a8c38f87e1beb1b340c89aa1d6a` 对应 dedicated `gnss-time-node-ci` run `45780043748` Humble/Jammy + Jazzy/Noble 全部 success，各 23 tests passed；同 head `ros2-package-ci` run `45780043741` success。此前 schema 变更期间 runs `45779904669`、`45779911313`、`45779917185`、`45779924589`、`45779963925`、`45779999351`、`45780013855` 等包含不同中间 checkout，其中旧 integration test 仍访问已删除 raw_flags 或旧 helper 字段；最终 head 的 run `45780043748` 包含更新后的 contracts/tests，作为当前验收证据。上游 direct adapter 已有 field-level tests，但尚未创建带 generation lifecycle 的实际 upstream ROS topic bridge。下一步优先走本项目自有 `GnssIngressEvent` raw USB path：利用 ingress event 已有 process session、connection generation、ingress sequence、host monotonic timestamp，直接解码 NAV-PVT/HPPOSLLH/COV/STATUS raw UBX frames，再用同 iTOW 的有效 TIMEGPS/TIMELS mapping 注入 GPS week 并送入 `UbxRosEpochAdapter`；这样可避免上游 ROSIDL 缺失 generation metadata 的结构性限制。目标 ZED-F9P MON-VER、CFG readback、NAV-COV 实际固件支持、USB/DDS 真实设备运行仍未验证。根仓库 LICENSE 仍缺失，package license `UNSPECIFIED` 不是授权。


- GNSS exact-epoch observation → RTK quality gate ROS runtime 第一实现（2026-11-26 / v0.3.221）：在不向 transport-independent `robodog_gnss_quality` 引入 rclpy 的前提下，于 `robodog_gnss_time` 增加 `gnss_rtk_quality_node`，订阅原始 USB ingress 路径生成的 `GnssObservation`，发布 `GnssQualityStatus`。新增 ROSIDL decision contract，携带 qualified/reason、连续 Fixed 恢复样本数、水平/垂直标准差、估计速度的 validity+value，以及 iTOW/GPS week/session/generation/source clock/GPST/host monotonic identity。节点严格校验 source_clock_id 必须等于 `{session}:connection:{generation}:gps-week:{week}`；host monotonic receive time 必须递增；同一 session 内禁止 connection generation 或 GPS week 回退；上下文前进时重置质量恢复状态；旧 generation/旧 week/乱序 observation 输出 OUT_OF_ORDER 且不污染当前 gate。SingleThreadedExecutor + Reliable/Volatile/KeepLast；host-monotonic watchdog 在 observation 超过 max_fix_age 后撤销 qualified 并输出 FIX_STALE，避免停止数据流后保留上一次 qualified 状态。新增 ROS runtime integration tests 覆盖连续 3 个 Fixed epoch 恢复、watchdog stale revoke、旧 generation 回退隔离。开发默认参数 max age 200 ms、水平 std 0.25 m、垂直 std 0.5 m、speed 5 m/s、连续 3 个 Fixed 仅为测试占位值，不是 ZED-F9P 精度声明或生产门限；真实门限必须依据实测与系统安全分析设定。节点只发布质量决策，不发布 NavSatFix/TF、不接入 EKF、不授权机器人运动。代码 commits：quality status ROSIDL `69afb15ed8ee412f2f8e7841101989d5a1d138d0`、接口 CMake `b84def8a2f36df614e4b51fde8b17acdebefb6e8`、quality node `15c6338d1e8d558addcca454e168628c059b3808` 后续修正 `d1c13c357a8d3a3013026a5ba32fa8580d15f97a`、setup entrypoint `ec7f906a4365782c4172468e0e30b208a37b8204`、integration tests `73c32cafb1d3d61a72ef5141ff5e4a06b877822c`；本条文档更新不改变代码行为。Dedicated `gnss-time-node-ci.yml` 将对 Humble/Jammy 与 Jazzy/Noble 运行完整 package tests，结果尚待取得。根 LICENSE 缺失、接口/runtime 包 `UNSPECIFIED` 仍是治理阻塞；真实 ZED-F9P、RTK correction link、DDS overload、NavSatFix/localization consumer、机器人闭环均未验证。


- GNSS RTK quality gate ROS runtime Humble/Jazzy CI 验收（2026-11-26 / v0.3.222）：最终代码与测试 head `3ce7e49ecb10278351fcb41bb4db4f3f5d42245e` 对应 dedicated workflow `.github/workflows/gnss-time-node-ci.yml` run `45811368885`，Humble/Jammy 与 Jazzy/Noble 两 job 全部 success，每个环境 25 tests passed（0 failures）。新增 integration tests 已在两发行版验证 3 个连续 Fixed observation 后输出 qualified=true、超过 max_fix_age 后 watchdog 输出 FIX_STALE 并撤销 qualified、旧 connection generation 回退输出 OUT_OF_ORDER 且不重置当前 generation 的连续样本计数。期间失败 runs `45810573391`、`45811012740` 根因为测试清理 helper 命名为 `teardown` 被 pytest 当成 xunit teardown hook 自动调用，随后漏改一个调用点；已统一改名 `cleanup_nodes`，最终 run 通过。该 CI 仅验证 synthetic ROS messages/runtime，默认参数仍为开发占位值；不代表 ZED-F9P 实测精度、RTK correction link、DDS overload、NavSatFix/TF/EKF 或机器人导航验证。当前只发布质量状态，不输出 NavSatFix、不授权运动。根 LICENSE 缺失，接口与 runtime package 的 `UNSPECIFIED` 仍不是授权。


- GNSS NavSatFix / robot_localization handoff 时间域与失效传播合同（2026-11-26 / v0.3.223）：针对 ROS 2 Jazzy 固定分支 `cra-ros-pkg/robot_localization@jazzy-devel` 的 `navsat_transform_node` 文档与源码，以及 `ros2/common_interfaces/sensor_msgs/msg/NavSatFix.msg`，建立下游接口约束。确认 NavSatFix.header.stamp 是该测量的 ROS Time；position_covariance 是 WGS-84 切平面 ENU row-major；frame_id 应是 GNSS 天线 Euclidean frame。navsat_transform 输入是 NavSatFix、IMU heading、robot odometry；将 GPS 测量时间写入 gps_update_time_，输出 odometry/gps 保留 GPS fix header.stamp，并在 GPS stamp 查询 TF；若与 robot_localization EKF 融合，GPS odometry 输入的 `_differential=false`。由此禁止直接将 GPST source_timestamp_ns 写入 NavSatFix header.stamp，也禁止以 host monotonic receive time 或 ROS now 替代测量时刻。候选生产合同：只有同一 iTOW/session/generation/week 的有效 quality=qualified observation + UTC stamp valid + UTC leap guard 外 + ROS Time 明确处于 SystemTime 且主机时钟同步到 UTC 的真实机器人配置，才允许发布 NavSatFix；`use_sim_time=true` 时无已验证 GPST/UTC→/clock 映射必须抑制 NavSatFix，不能把 UTC epoch 直接送入仿真时间域。若 UTC invalid/untrusted、quality unqualified/stale、RTK Float、covariance invalid 或 antenna TF 缺失，不能发布可用 fix；quality status 单独输出失效状态，不能靠“停止发消息”假设下游自动清除旧状态。NavSatStatus 只用 generic STATUS_FIX，不伪造 STATUS_GBAS_FIX 来表达 RTK Fixed；RTK Fixed/Float 仍由 GnssQualityStatus 独立保留。NavSatFix altitude 采用 UBX HPPOSLLH ellipsoid height；antenna frame→base_link 外参必须实测，避免把天线位置误当机体原点。新增 `doc/Navigation/40_gnss_navsatfix_localization_handoff_contract.md`。该阶段仅为接口/时域/失效合同，不创建 NavSatFix publisher、不接 robot_localization、不发布 TF；须先实现 qualified observation exact join、ROS clock policy guard、antenna TF readiness、no-fix/stale propagation 与 EKF sensor_timeout/recovery integration tests。官方依据：robot_localization Jazzy docs/source `https://github.com/cra-ros-pkg/robot_localization/blob/jazzy-devel/doc/navsat_transform_node.rst`、`https://github.com/cra-ros-pkg/robot_localization/blob/jazzy-devel/src/navsat_transform.cpp`；NavSatFix schema `https://github.com/ros2/common_interfaces/blob/rolling/sensor_msgs/msg/NavSatFix.msg`。根 LICENSE 缺失与 ROS package `UNSPECIFIED` 授权治理仍未解除。


- NavSatFix handoff 前置 exact observation/quality identity joiner 第一实现（2026-11-26 / v0.3.224）：在 transport-independent `robodog_gnss_quality` 新增 `GnssObservationIdentity` 与 `GnssObservationQualityJoiner`，把 session、connection generation、GPS week、iTOW、GPST source timestamp、canonical source_clock_id、host monotonic receive timestamp 作为完整 key；只有 observation 与 `qualified=true` 的 `QualityDecision` 全字段 identity 完全一致才输出 `GnssQualifiedObservation`。支持 observation/decision 任意到达顺序；unqualified decision 立即 retire，不会由后续 observation 复活；相同重复忽略、冲突重复 retire；双侧 pending 总量有界、按 host monotonic age 过期，retired tombstones 有界；验证 embedded observation source timestamp/source clock/receive time 与 identity 一致，拒绝 monotonic watermark 回退。新增 11 项单测（到达顺序、exact key、unqualified retire、generation mismatch、conflicting/identical duplicates、capacity/expiry、monotonic regression、canonical clock ID、embedded identity mismatch）。代码 commits：joiner `0d0c0764471b6bac6b0aa82e231e1dcd49eb2954`、strict identity/conflict hardening `9b23afccb2ca2b9e85aef2791c79d797b3e2acc8`、package exports `d300854286f2fc95bfea930877cf7af0bf907f8a`、tests `10ae664cfe92f3041eb8d60c75b52c1df65ade86`、README `49dc479e42d6c4141d82e907c12a7bc47cd83288`。最终 head `49dc479e42d6c4141d82e907c12a7bc47cd83288` 的 GNSS quality gate CI run `45812322052`（Humble/Jammy + Jazzy/Noble）已排队，尚未验收。该 joiner 仍未接入 NavSatFix ROS publisher；下一步在 `robodog_gnss_time` 中添加 ROS adapter，把 observation 与 GnssQualityStatus 转换成 canonical identity，使用 joiner 后仅允许 qualified + utc_stamp_valid + SystemTime guard + antenna frame/TF ready 的观测发布 NavSatFix。仿真 use_sim_time 无 /clock 映射时抑制 NavSatFix。真实 ZED-F9P、PPS/UTC 校时、RTK service、antenna extrinsics、EKF/TF 与设备导航仍未验证；根 LICENSE/UNSPECIFIED 授权治理不变。


- 本轮增量（2026-11-26 / v0.3.231）：HostTimeSyncStatus ROS interface + adapter 最终修正通过 Humble/Jazzy 双发行版 CI。首轮 run `45818347049` 暴露跨发行版测试 fixture 不一致：Humble ROSIDL setter 在构造时拒绝负 uint64，Jazzy setter 未抛相同 AssertionError；这是测试依赖生成器行为，不是 adapter 缺陷。已将负数边界验证改为直接测试 adapter `_uint` validator，并保留 ROSIDL 实际接受的 bool-as-int 反例检查。最终 head `e5745da51d6384151ee959e1bf1931f978085e73` 对应 GNSS runtime CI run `45819147358`：Humble/Jammy 与 Jazzy/Noble 均 success，各 58/58 tests passed（`test_host_time_sync_adapter.py` 9/9）；同 head ROS 2 package CI run `45819147357` success。该结果验收 HostTimeSyncStatus ROSIDL 生成、适配器与合成测试，不代表真实主机时钟同步证据。当前仍无 host monitor producer、/proc boot ID collector、chrony/ptp4l/pmc/PHC 采集或 NavSatFix 发布。

- 本轮增量（2026-11-26 / v0.3.230）：在纯 ROS/SystemTime→UTC policy gate 之后，新增 host clock evidence ROS interface `robodog_gnss_interfaces/msg/HostTimeSyncStatus.msg`，字段包括状态枚举（unknown/synchronized/unsynchronized/fault）、source_id、Linux host_boot_id、signed UTC offset（正值定义为 host SystemTime ahead of UTC）、uncertainty、CLOCK_MONOTONIC sample timestamp、per-boot sample sequence；明确无 ROS Header stamp。更新 interfaces CMake 注册。新增 `HostTimeSyncStatusAdapter`：只接受与当前 expected host boot ID 相同的样本，验证 source 非空、状态枚举、int64 offset、uint64 uncertainty/sample monotonic/sequence，拒绝跨 boot、sequence replay/reorder、monotonic sample 非递增；将 unknown/unsynchronized/fault 保留为明确非合格状态，交由既有 policy gate fail-closed。新增 9 个 ROS synthetic tests，覆盖 synchronized 转换、三种非同步状态、cross-boot、空 source/未知 state、重复或乱序 sequence、bool/uint64 类型边界和错误消息类型。提交：HostTimeSyncStatus message `4c8ac8f4ceec60db873fe1e866c42885f814953a`；CMake `9ee66855a60e06cd258e3369404d74d83dbb3bbb`；adapter `302ffea3204a0bb11746a2b6b50e0b3777766ad7`；tests `9bcb2535b100cd2ddc0690daaebfb269f1d6f251`；interface README `78688a74ca3b07d1e6d350deee6d48f6c4e606fc`；runtime README `f2fca1fbbeddcb519c516b7b37b240f71fc3770c`；handoff contract `f2c7d44d310b5a97c04726fb7f850aa396a77e0e`。此阶段只定义 ROS evidence contract 与严格转换器，不含 host monitor 生产者；不运行 chrony/ptp4l/pmc、不读取 PHC、不采集 /proc boot_id，也未接入 NavSatFix。新 interface/runtime 测试的 Humble/Jazzy CI 尚待运行。

- 本轮增量（2026-11-26 / v0.3.229）：ROS/SystemTime→UTC policy gate 首轮实现通过 Humble/Jazzy 双发行版验收。最终 policy code/test head `f4708e46487774b2dd023e0e7cf69e56517eba04` 对应 dedicated GNSS runtime CI run `45817485449`：Humble/Jammy 与 Jazzy/Noble 均 success，各 49/49 tests passed（新增 `test_ros_clock_policy.py` 15/15）；同 head ROS 2 package CI run `45817485438` success。测试覆盖 use_sim_time 拒绝、UTC validity/秒纳秒规范化/ROS int32 秒范围、leap guard、host sync unknown/source missing/source not allowlisted、sync sample stale/future、offset 与 uncertainty 合计预算、配置阈值和不可变 allowlist。注意验收仅为纯策略合成测试：没有从真实 chrony/ptp4l/PHC 采集 host UTC offset/uncertainty，没有验证 Orin 的 SystemTime 与 PHC 时间链，也未连接 ROS node/NavSatFix。下一步应先定义 HostTimeSyncStatus ROS interface 与可信监测器接入合同（样本来源、同步状态、offset、uncertainty、host monotonic freshness、source allowlist）；无有效状态必须保持拒绝。随后将 policy gate 与 exact observation/quality joiner 组合，并加入 antenna frame/static TF readiness gate，再创建 NavSatFix publisher；不得绕过空 trusted_leap_sources 默认值。

- 本轮增量（2026-11-26 / v0.3.228）：GNSS observation/quality ROS adapter 与逐历元质量决策修复完成双发行版 CI 验收。最终运行代码/测试 head `1c99237a88fa8c5cb0a128968cfb851ce775d319` 对应 dedicated GNSS runtime run `45816371296`：Humble/Jammy 与 Jazzy/Noble 均 success，各 34/34 tests passed；同 head ROS 2 package CI run `45816371287` success。测试日志确认新增 adapter suite 9/9、quality runtime 2/2，包含每个 accepted observation 独立决策、重复 out-of-order observation 各自发布身份化拒绝、startup identity-free no_data 严格哨兵处理。该验收仅覆盖 synthetic ROS messages/runtime，不代表真实 host UTC sync 或 F9P。随后开始 N1 下一项 ROS/SystemTime→UTC policy gate：新增 `robodog_gnss_time.ros_clock_policy.RosSystemTimeUtcPolicy`，仅当 use_sim_time=false、UTC stamp valid/纳秒规范化、无 leap-transition guard、UTC seconds 落在 ROS builtin_interfaces/Time.sec signed int32 范围、host sync 状态 synchronized、来源在显式不可变 allowlist、同步样本使用同一 host monotonic 域且未过期、abs(offset)+uncertainty 不超过显式配置预算时允许；所有缺失/未知/越界/过期条件 fail-closed。阈值无生产默认值，必须由系统时序/完整性预算给出。新增 `test_ros_clock_policy.py` 15 项合成测试；代码提交：初始 policy d99a3f84938e58003f776eac74d552659a135eb2；source allowlist hardening d6b93c8cee5c0984a899f97daca1f5636e0eb2c1；immutable allowlist c7c0d3a822625179be4735a4b91f527fc834b280；policy tests cbfaf4ee9a50ee5f10246fdd57fa16986fb00063 与 test config correction f4708e46487774b2dd023e0e7cf69e56517eba04；README eedf8e1e024e1941e5f4190a9e49886911b6ea59；NavSatFix clock contract doc dcec9687eb2f6729aad022fb8d4a4b6590bbce22。该 policy 只是纯算法 gate，不探测 chrony/ptp4l/PHC、不从 /clock 推断 host sync，也未接入 ROS node 或 NavSatFix publisher；可信 host-time monitor、Orin PHC/UTC 实测、leap source trust、antenna extrinsic、robot_localization timeout/recovery 均未完成。新 15 项测试的 Humble/Jazzy CI 尚待运行/验收。

- 本轮增量（2026-11-26 / v0.3.227）：复核 GNSS quality→exact observation join 的运行时消息合同，发现并修复一个关键数据流缺口：GnssRtkQualityNode._publish_decision 原先按决策状态签名去重，会在 RTK 状态/指标稳定后停止发布后续 epoch 的 GnssQualityStatus，导致 downstream exact identity joiner 无法为每个 observation 找到匹配决策。现改为每条 observation 强制发布一条带完整 identity 的决策；仅 watchdog 对重复 stale 状态保留签名去重。新增 ROS runtime 测试：前三个 fixed 样本达到 qualified 后，再发送同状态第四个样本，必须收到带第四个 source_timestamp_ns 的独立 accepted 决策。另处理质量节点启动时发出的 identity-free no_data sentinel：adapter 仅在 reason/qualified/所有 identity 字段/optional metric valid flags 与零值完全符合默认哨兵时忽略；任何部分填充或畸形 no_data 均继续拒绝，避免空身份污染 joiner 或掩盖错误。新增 2 项 adapter tests（严格 startup sentinel ignore + malformed sentinel reject），清理测试无用导入。相关提交：per-observation publication 26a4af044cbfa986e5c798fb9312d20ad9f064ff；runtime regression test f9bedc8f4c62266b0c9f955d94e791ba5e358b10；strict startup sentinel adapter a6a7d51ccdc6168ccffc8ca7aa7d1e13d792df71；adapter tests 38afa66b30c79606b0c98967ee467cbd402a7bd0；out-of-order per-epoch publication fix b6bdd41a6e8244737dc7ea957e3725145b272e92；out-of-order repeated-decision regression test c9f6641e6b77dfc590a63328ff85d01cc6a6f025；README 100ea2f61bb47f0831a20e60b459a5b40c10a3ee and follow-up 1c99237a88fa8c5cb0a128968cfb851ce775d319。latest commit status 查询为 pending 且 total_count=0，不能宣称 Humble/Jazzy CI 已通过；须等待 dedicated workflow 运行并核对最终 head。纯 ROS synthetic tests 尚未在此执行环境实际运行。仍未实现 NavSatFix Publisher；ROS clock/SystemTime guard、host UTC/leap trust、antenna static extrinsic readiness、NavSatFix header stamp、robot_localization stale/timeout/recovery 均未完成。真实 ZED-F9P/RTK/PPS/UTC/天线外参/机载闭环仍需实物/授权，未完成。

- GNSS observation/quality ROS identity adapter 第一实现（2026-11-26 / v0.3.226）：在 `robodog_gnss_time` 新增 `RosObservationQualityJoinAdapter`，将 ROS `GnssObservation` 与 `GnssQualityStatus` 转换为 transport-independent `GnssObservationIdentity`、核心 observation 和 `QualityDecision`，并复用已验收的 `GnssObservationQualityJoiner`。身份键严格包含 process session、connection generation、GPS week、iTOW、GPST source timestamp、canonical source_clock_id、host monotonic receive timestamp；不做近邻时间配对。支持 observation/decision 任意到达顺序，仅精确匹配的 qualified=true + reason=accepted 决策输出；unqualified decision retire identity。ROS adapter 额外拒绝未知 reason、qualified/reason 不一致、bool-as-integer、无效 optional metric sentinel、NaN/Inf/负值及 source_clock_id 与 session/generation/week 不匹配。新增 `test_ros_observation_quality_adapter.py` 7 项测试，覆盖双向到达、identity mismatch、unqualified retire、类型/枚举/optional sentinel 与 canonical clock identity。实现提交：adapter `bd83ff1da55f800a16671c58c62f667257bf08ae`；tests `0dfd20976e047a45331699061e33c32ef62a3993`；README `1a4007acd1e2823b55d15683e86f4fa1e9b224ed`。Dedicated `.github/workflows/gnss-time-node-ci.yml` 由 nav 分支路径触发；当前尚未取得该最终 head 的 Humble/Jazzy CI 结果，暂不标记通过。该 slice 只完成 ROS message→core adapter，不创建 NavSatFix publisher；ROS clock/SystemTime guard、主机 UTC 同步证据、antenna frame/static extrinsic readiness、NavSatFix publisher、EKF stale/timeout/recovery 集成仍未完成。物理 ZED-F9P、PPS/UTC 校时、天线外参、RTK correction service、TF/EKF 与机器狗导航仍未验证；根 LICENSE 缺失，package `UNSPECIFIED` 不构成授权。

- Exact observation/quality joiner Humble/Jazzy CI 验收（2026-11-26 / v0.3.225）：最终代码/测试 head `49dc479e42d6c4141d82e907c12a7bc47cd83288` 对应 GNSS quality gate CI run `45812322052`，Humble/Jammy 与 Jazzy/Noble 两 job 全部 success，每个环境 208 tests passed（0 failures）。其中新增 `test_observation_quality_joiner.py` 11/11 passed，验证 arbitrary arrival order、完整 exact identity、unqualified retire、generation mismatch 不配对、conflicting/identical duplicate、capacity/expiry、monotonic watermark、canonical clock ID 和 observation embedded identity。该证据仅覆盖纯 Python joiner，不代表 ROS publisher、ROS clock guard、NavSatFix、TF/EKF 或实机验证。下一步将 joiner 接入 ROS 2 adapter，先实现 bounded message pair/cache 与 fail-closed clock mode policy，再发布 NavSatFix。


- 本轮增量（2026-11-26 / v0.3.232）：在 N1 主机时钟同步监测器阶段新增首个只读 Chrony producer。新增 `robodog_gnss_time.chrony_monitor`：读取 Linux `/proc/sys/kernel/random/boot_id`，使用 `chronyc -n tracking`（subprocess argv、无 shell、有限 timeout）采集 tracking 状态；解析 System time fast/slow offset（正值 host SystemTime ahead of NTP/UTC，负值 behind）、Reference ID、Stratum、Leap status、Root delay 与 Root dispersion；uncertainty 使用 root dispersion + half root delay，并向上取整到 ns，作为保守 root-distance 估计。只有 Leap status Normal、Stratum 1..15、Reference ID 非零、abs(offset)+uncertainty 不超过显式配置的 max_host_utc_error_ns 才报告 synchronized。缺失 boot ID、chronyc 不存在/超时/非零退出、字段缺失或格式未知均 fail-closed；保留 boot ID 时可发布 fault 状态。新增 ROS 2 `host_time_sync_node`，发布 `/gnss/host_time_sync`，使用 host `time.monotonic_ns()` 和 per-process sequence；默认 error budget=0、source_id 为空，必须由部署显式配置，不提供生产信任默认值。HostTimeSyncStatus 增加 reference_id / stratum / leap_status 诊断字段；adapter 对 synchronized 状态额外要求 stratum 1..15、Leap status Normal、reference ID 非零。新增 Chrony parser/monitor tests（正负 offset、root-distance uncertainty、malformed output、untrusted leap/stratum、offset budget、command fault、boot ID unavailable、sequence progression），并更新 adapter tests。实现 commits：Chrony collector `b19baa0a871a8db92338bc686830e3ad79b5f9cc`；ROS node `e3c09d333a1425fc38f2d8fba9d75bc99d85a1a7`；parser escaping/root-distance hardening `f14dccdc7e71805860f1a5620600158f0b6ec356`；adapter diagnostics hardening `1fc640a9baa118ac8dad27e6177f58aa579fbdb2`；tests 与后续补丁见 nav 分支提交历史。文档已更新 `robodog_gnss_time/README.md`、interfaces README 与 NavSatFix handoff contract。该 producer 是 Chrony-only 初版：不解析 LinuxPTP pmc/ptp4l/phc2sys，不读取 PHC，不验证 PHC→SystemTime discipline，也不证明上游 NTP source 的 UTC traceability；尚未在真实 Orin/目标主机运行 chrony 或采集实测数据。source_id 尚未自动加入 immutable trusted allowlist；实际 offset/uncertainty budget 必须由系统 timing/integrity budget 批准。NavSatFix 仍不可发布。Dedicated GNSS runtime CI 需对本轮最终 head 运行并通过 Humble/Jammy + Jazzy/Noble 后才能验收。


- N1 CI 反馈修订（2026-11-26）：首轮 Chrony monitor runtime CI run `45822092285`（Humble/Jammy 与 Jazzy/Noble）暴露 1 项 fixture 错误：monitor 按 NTP root distance（root dispersion + root delay/2）计算 uncertainty，测试 fixture 却将 max error budget 设为 1 ms，而该 fixture 的自身 root-distance 约 5.25 ms，因此按设计返回 unsynchronized。其余 71/72 tests passed；不是 parser/build/ROS node 失败。已将该正向 synchronized fixture 的显式预算提高至 10 ms，保留 1 ms budget 的独立 over-budget rejection 测试，不放宽生产默认门限。修订 commit `fa33916e6ddd9cadda64bbf7a2a5cefede6f0673` 对应 runtime CI run `45822308751`，Humble/Jammy + Jazzy/Noble 均 success，各 72/72 tests passed（0 failures）；同 head ROS 2 package CI run `45822308760` success。该验证为合成软件测试，不是目标主机 Chrony/PTP/PHC 或 UTC 实测。

- N1 Chrony monitor 验收结论（2026-11-26 / v0.3.233）：最终运行代码/测试 head `fa33916e6ddd9cadda64bbf7a2a5cefede6f0673` 对应 GNSS runtime CI run `45822308751`（https://github.com/rexyll/robdog_nav2/actions/runs/45822308751），Humble/Jammy 与 Jazzy/Noble 均 success，各 72/72 tests passed（0 failures）；同 head ROS 2 package CI run `45822308760` success（https://github.com/rexyll/robdog_nav2/actions/runs/45822308760）。N1 软件 producer 首个 Chrony slice 验收通过：parser、read-only collector、ROS executable build/entry point、adapter diagnostics、synthetic tests。该 CI 不代表本地 chronyd 可用、实际 NTP source 正确、SystemTime 真正锁定 UTC、PHC→SystemTime 同步链完整，也不代表 Orin/F9P 实物验证。下一步：在实际开发机/Orin 只读采集 `chronyc tracking`、`chronyc sources -v`、`timedatectl`、`/proc/.../boot_id` 与 monotonic 样本；再设计并实现 LinuxPTP/PHC producer（先核对 pmc/ptp4l/phc2sys 实际字段和部署拓扑），明确 PHC→SystemTime discipline 和 source trust，再决定 source allowlist 与误差预算。不得先将 `chrony:tracking` 自动加入 trusted allowlist；NavSatFix publisher 继续被 host clock、leap trust、exact identity join 和 antenna TF readiness 多重 gate 阻断。

- N1 时间链上游审计（2026-11-26 / v0.3.234）：新增 `doc/Navigation/41_linuxptp_phc_host_clock_evidence_contract.md`，依据 LinuxPTP 官方 `ptp4l(8)`/`phc2sys(8)` 与 `pmc(8)` 文档、上游 `pmc.c` response formatter 建立 PTP/PHC→SystemTime 证据分层。明确 `pmc TIME_STATUS_NP.master_offset` 不是 host SystemTime−UTC offset；需要分别验证 ptp4l GM/port/PHC 状态、TIME_STATUS_NP/CURRENT_DATA_SET/PORT_DATA_SET/PARENT_DATA_SET/TIME_PROPERTIES_DATA_SET、phc2sys 实际 CLOCK_REALTIME sink/offset/currentUtcOffset 方向和误差。明确硬件时间戳下 PHC 采用连续 PTP timescale、SystemTime 跟随 UTC，phc2sys 负责两者 offset；`phc2sys -a` 默认不包含 CLOCK_REALTIME，必须有 `-r`；禁止将 Chrony 与 phc2sys 同时控制系统时钟而不经架构审查。提供只读 pmc GET 取证清单，禁止自动化 SET/CMD 或 phc_ctl clock-adjust 命令。目标 Orin/NIC/interface/PHC/socket/domain/profile/服务配置仍未知，因此当前只完成上游合同审计，不实现 LinuxPTP parser/producer，等待目标机原始证据。上游来源：LinuxPTP ptp4l https://www.linuxptp.org/documentation/ptp4l/；phc2sys https://www.linuxptp.org/documentation/phc2sys/；pmc https://manpages.debian.org/unstable/linuxptp/pmc.8.en.html；Chrony tracking https://chrony-project.org/doc/latest/chronyc.html。

- Chrony monitor 协议边界修订与 CI 验收（2026-11-26 / v0.3.235）：对照 Chrony 官方当前 `chronyc(1)` 文档发现 `Reference ID` 应按十六进制 32-bit refid 解析（旧版本可能输出 dotted-quad）；`7F7F0101` 是 Chrony local mode、并非外部同步源，即使 Leap status/stratum 看似正常也不得认定 synchronized。进一步考虑 Chrony 文档指出 root delay 在极端 peer 场景可为负，accuracy bound 使用 `root_dispersion + 0.5 * |root_delay|`；解析器现支持 signed root delay 并取绝对值，保守向上取整。monitor 和 ROS adapter 均拒绝 local-mode refid；增加 hex/dotted-quad format、malformed refid、local mode、negative root delay 回归测试。官方证据：Chrony `chronyc(1)` lines 127–145、170–181（https://chrony-project.org/doc/latest/chronyc.html），旧版本 root delay 绝对值语义见 https://allstar.jhuapl.edu/repo/p1/mipsel/chrony/doc/chrony.html。最终代码/测试 head `39afbd85b41153e99fd90789b2f5edabe411d9c5` 的 GNSS runtime CI run `45822883712`（https://github.com/rexyll/robdog_nav2/actions/runs/45822883712）Humble/Jammy 与 Jazzy/Noble 均 success，各 76/76 tests passed；同 head ROS 2 package CI run `45822883642` success（https://github.com/rexyll/robdog_nav2/actions/runs/45822883642）。此验收仍为合成软件测试，不代表实际 chronyd 配置、NTP/UTC traceability、Orin PTP/PHC 或时钟误差实测。

- N1 LinuxPTP 解析器实现（2026-11-26 / v0.3.236）：在已完成上游工具接口审计后新增 transport-independent `robodog_gnss_time.linuxptp_pmc_parser.parse_pmc_response`，支持四种只读 GET response dataset：`TIME_STATUS_NP`、`CURRENT_DATA_SET`、`PORT_DATA_SET`、`TIME_PROPERTIES_DATA_SET`。严格校验 response header、单响应唯一性、必需字段、重复/未知字段、整数/boolean/Decimal 类型与互斥 leap flags；保留原始 PTP master offset / GM identity / path delay / UTC traceability flags，不将 master_offset 转换成 host SystemTime−UTC，也不产生 HostTimeSyncStatus。新增 `test_linuxptp_pmc_parser.py` 覆盖四类数据集、Decimal 保真、缺失/重复/畸形字段、多响应与冲突 leap flags。实现提交 parser `08a1a04dd8217886572966b4d82555ab5fd7d678`、tests `a93ecfc6d28a25301dbf0fce36ff7d7e6c197898`、regex 修复 `343efacd2b6e5049b9a34d685a62c92d065febab`；文档更新 README 与 LinuxPTP handoff contract。该 slice 仅为纯解析器，不执行 pmc、不连接 ptp4l socket、不探测 PHC、不验证 target domain/profile，也不实现 ROS producer。最终 head `4119ec9fc8eaf51c523c288eb154f0086b6b796d` 对应 runtime CI run `45823281554` 与 ROS 2 package CI run `45823281545`，当前运行中，尚未验收。

- N1 LinuxPTP `pmc` 纯解析器双发行版 CI 验收（2026-11-26 / v0.3.237）：最终代码/测试/文档 head `4119ec9fc8eaf51c523c288eb154f0086b6b796d` 对应 GNSS receiver-time ROS runtime CI run `45823281554`，Humble/Jammy 与 Jazzy/Noble 两 job 均 success，各收集并通过 **88/88 tests**（0 errors、0 failures、0 skipped）；同 head ROS 2 package CI run `45823281545` success。日志中可见 Humble pytest 6.2.5 / Python 3.10.12、Jazzy pytest 7.4.4 / Python 3.12.3；两发行版均完成 `robodog_gnss_time` runtime build/test。此次验收覆盖 Chrony monitor、HostTimeSyncStatus adapter、LinuxPTP 四类 `pmc` GET dataset 纯解析器与合成测试，不执行 `pmc` 命令、不连接 ptp4l socket、不探测 PHC，也不产生 host SystemTime−UTC 可信偏差。日志中 rosdep 初始 key resolution 提示后依赖安装与测试仍成功；另有上游 actions/checkout Node.js 20→24 deprecation warning，均未导致 job 失败。LinuxPTP 官方 `pmc(8)` 明确支持 GET/SET/CMD，项目解析与未来采集器继续限定 GET-only；官方说明见 https://www.linuxptp.org/documentation/pmc/ 。下一步不在缺少 Orin/NIC/PHC/PTP profile 原始证据时实现生产 producer；先审查 parser 输出是否保留 response clock/port identity、构建跨 dataset snapshot 的一致性合同及拒绝混合响应/过期样本的测试，再等待目标机只读取证以决定 producer 配置。目标 Orin 的 interface、`/dev/ptpN`、ptp4l socket/domain/profile、phc2sys CLOCK_REALTIME sink、Chrony 冲突与 UTC traceability 仍未验证；NavSatFix publisher 继续受 host-time trust、leap-source trust、exact epoch join 与 antenna TF readiness gates 阻断。保持仅在 `nav` 分支，不合并 `main`。

- N1 LinuxPTP `pmc` response identity / multi-dataset snapshot 与字段类型审计（2026-11-26 / v0.3.238）：扩展 transport-independent parser，新增 `PmcResponse` envelope 保留 response clock identity、port number、management sequence ID 和只读字段；新增 `PmcSnapshot` 从同一份命令输出严格提取 TIME_STATUS_NP、CURRENT_DATA_SET、PORT_DATA_SET、TIME_PROPERTIES_DATA_SET 四类 response，要求每类恰好一条、clock identity 一致、sequence ID 不重复，并校验 PORT_DATA_SET.portIdentity 与响应头一致。不同 dataset 的 port number 单独保留，不错误要求相同；snapshot 不虚构共同 sample timestamp/同时性/freshness，未来 collector 必须用 host CLOCK_MONOTONIC 前后采样界定窗口。对照上游 LinuxPTP `pmc.c` 输出 formatter 修正字段类型：TIME_STATUS_NP.cumulativeScaledRateOffset 与 CURRENT_DATA_SET offset/path-delay 为有限 Decimal；PORT_DATA_SET signed log intervals、delayMechanism、peerMeanPathDelay（PRId64 纳秒整数）、announce timeout、version 均为整数。新增 envelope/snapshot、mixed clock、重复 sequence、port identity mismatch、dataset 缺失/重复/未知、uint16 overflow、signed interval 和 malformed integer 等回归测试。最终代码/测试 head `07a392d62e61a6072be14a9f195c39758ea47136` 对应 GNSS runtime CI run `45824860874`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **101/101 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45824860853` 两发行版均 success。最新详细合同文档更新提交 `c62752b7e704e964106f8ee0b445cd1445d799ef`；本记录不把文档提交误写为 runtime CI head。上游 formatter 证据为 LinuxPTP `pmc.c` 的 TIME_STATUS_NP 与 PORT_DATA_SET 输出字段格式：https://github.com/richardcochran/linuxptp/blob/master/pmc.c 。该实现仍不执行 pmc、不连接 ptp4l socket、不确认 domain/profile/PHC、不验证 phc2sys CLOCK_REALTIME sink，也不生成 HostTimeSyncStatus。下一步扩展 PARENT_DATA_SET 与 DEFAULT_DATA_SET 的纯解析及一致性校验（local clock identity/domain、parent/GM identity），继续保持 GET-only 和不推断 host UTC；随后等待目标 Orin/NIC/PHC 原始取证后再决定 collector/producer。NavSatFix 继续受 host-time trust、leap-source trust、exact epoch join、antenna TF readiness 阻断；保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP `PARENT_DATA_SET` / `DEFAULT_DATA_SET` 解析与六数据集一致性验收（2026-11-26 / v0.3.239）：将 LinuxPTP 纯解析器从四类扩展到六类 GET dataset，新增 PARENT_DATA_SET（parent port、grandmaster identity/quality 与 offset/rate hex fields）和 DEFAULT_DATA_SET（twoStepFlag、slaveOnly、numberPorts、priority/clock quality、local clockIdentity、domainNumber）。Hex 字段严格校验 `0x...` 并转整数；bool/int/string 字段按上游 `pmc.c` formatter 类型处理。六数据集 snapshot 要求每类恰好一条 response、统一 local clock identity、management sequence ID 唯一；PORT_DATA_SET.portIdentity 与响应头 clock/port identity 一致；DEFAULT_DATA_SET.clockIdentity 与响应头一致；当 TIME_STATUS_NP.gmPresent=true 时，TIME_STATUS_NP.gmIdentity 必须与 PARENT_DATA_SET.grandmasterIdentity 一致；gmPresent=false 时不猜测 GM。Snapshot 继续保留每条 response 自身 port/sequence，不强制不同 dataset port number 相同，也不赋予 sample timestamp/freshness/simultaneity。首轮 CI run `45825404310` 暴露两项回归测试 fixture 的 stale sequence：新增 PARENT_DATA_SET 后 TIME_PROPERTIES_DATA_SET header 从 seq 13 顺延到 seq 14，旧负向测试仍替换 seq 13，导致测试未真正修改目标 response；Humble/Jazzy 各 105 passed、2 failed，均为测试 fixture 错误，不是 parser 运行错误。已修正 unknown-dataset 与 duplicate-sequence 两处 fixture。最终代码/测试 head `ea76bde789218feff20894f4bfd00fe8843dea7a` 对应 runtime CI run `45825710037`：Humble/Jammy、Jazzy/Noble 均 success，各 **107/107 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45825710108` success。详细文档 README/Navigation 41 已更新；目标机仍无 raw pmc response，尚未确认实际 LinuxPTP 版本、socket/domain/profile、port count、GM 选择或 PHC。此六数据集 parser 仍是纯解析器，不执行 pmc、不调整任何时钟、不证明 PHC→CLOCK_REALTIME 或 host UTC。下一步在不猜测部署拓扑的前提下审计 domain/port/profile 的配置输入与 expected-value policy contract；取得目标 Orin 原始只读证据后再决定 GET-only collector/ROS producer。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP snapshot 的 domain/port topology 一致性 gate（2026-11-26 / v0.3.240）：在六数据集 snapshot 之后新增 `validate_pmc_snapshot_domain(snapshot, expected_domain_number)`，调用方必须显式传入部署期预期 domain（整数 uint8，拒绝 bool/字符串/越界值），绝不默认 domain 0；snapshot 内部增加 `PORT_DATA_SET` response port number 与 `DEFAULT_DATA_SET.numberPorts` 的一致性检查，拒绝 port 数量为 0、port 0 或超出声明 port count 的响应。新增 domain 匹配/不匹配/非法配置、port count 和越界 port number 测试。最终代码/测试 head `60f627a07fd32e046247cab4a7f13ff322c1a660` 对应 runtime CI run `45826083427`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **114/114 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45826083501` success。README 与 Navigation 41 已更新；这些检查只证明 pmc snapshot 内部结构和调用方显式 domain 比较逻辑，不证明目标机实际 domain、PTP profile、端口状态、GM 或 PHC 同步。下一步设计只读 LinuxPTP host evidence collector：socket/domain/interface/service 必须显式配置；仅允许 pmc GET；围绕采集记录 host monotonic begin/end、boot ID、原始输出和退出状态；采集命令不能更改系统时钟或 PHC。目标 Orin 尚未提供原始证据，collector 必须保持可配置、无生产默认值并以 mock subprocess 测试，不在本环境伪造实机验收。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP 只读主机证据采集器首版（2026-11-26 / v0.3.241）：新增 `linuxptp_host_evidence.py` 与 `robodog_linuxptp_host_evidence` CLI。部署期必须显式提供 interface、domain、pmc UDS socket 和 transportSpecific；service unit 名称仅在显式提供时才查询。采集器用 argv + `shell=False` 执行 `timedatectl show`、`ethtool -T`、`chronyc -n tracking/sources -v`，并可选执行明确配置的 `systemctl status` / `journalctl`；pmc 只发送固定六条 GET，保存原始 stdout/stderr、return code、每条命令 CLOCK_MONOTONIC/CLOCK_REALTIME 起止样本、host boot ID、`/dev/ptp*` 与 interface sysfs PHC 映射。报告始终设置 `host_time_sync_claim=not_evaluated`，不将 PTP master offset 转换为 host UTC，不发布 HostTimeSyncStatus，不调整 CLOCK_REALTIME/PHC。LinuxPTP `pmc(8)` 文档说明 GET/SET/CMD 区别以及 `-d`、`-s`、`-t` 的默认值；本项目显式覆盖 domain/socket/transportSpecific，避免默认值造成错连。上游文档对 transportSpecific 范围写 0..255，但当前 `pmc.c` 将配置值左移 4 位写入 header byte（`transport_specific = ... << 4`），项目因此按 PTP header 4-bit nibble 约束 0..15，避免超范围值被移位截断；此为基于实现的保守约束，后续锁定目标 LinuxPTP 版本后复核。官方资料：https://www.linuxptp.org/documentation/pmc/；源码：https://github.com/richardcochran/linuxptp/blob/master/pmc.c 。

  首轮 collector/配置测试最终 head `ffef03d95ba0` 对应 GNSS runtime CI run `45826859585`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **124/124 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45826859551` success。后续文档 head `61e8c48ba572` 明确 LinuxPTP pmc 默认向所有 port 发送管理请求；当前 snapshot parser 对每个 dataset 只接受唯一 response，多 port 出现多个 PORT_DATA_SET 时会保留原始输出但将 snapshot 标记 invalid，不静默挑选端口；目标拓扑未确认前不猜测 TARGET 语法或 port selection。LinuxPTP runtime CI run `45826766752` 曾因临时重复测试文件引用已移除的试验性重复模块而在 collection 阶段失败；已删除重复文件，后续 run `45826784563` 恢复为 124/124 passed。后续文档更新 `ddfbecc724e9` 已将采集器能力与 parser/UTC 边界写入 Navigation 41。以上均为 mock subprocess 与 CI 合成证据，不是 Orin 实机证据；真实 interface/socket/domain/transportSpecific/port topology/PTP profile/PHC mapping/phc2sys sink/Chrony 冲突/UTC traceability 仍待目标机只读取证。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP collector 最终文档 head 的 CI 复核（2026-11-26 / v0.3.242）：在 v0.3.241 记录的代码/测试 head ffef03d95ba004e1fbc25a64452073c2ab2f541c 与文档 head 61e8c48ba572f58e80db1d6210456651cb6fa034 基础上，最终文档 head 61e8 对应 runtime CI run 45826942105 和 ROS 2 package CI run 45826942104 均 success；Humble/Jammy 与 Jazzy/Noble 各 124/124 tests passed（0 errors/failures/skipped）。这一复核覆盖 collector 文档中的显式 transportSpecific、默认 all-ports 行为及多端口 fail-closed 说明；无代码行为变化，无 Orin 实机取证。保持 nav 分支，不合并 main。

- N1 LinuxPTP 多端口显式 TARGET 选择与响应身份校验（2026-11-26 / v0.3.243）：基于上游 LinuxPTP `pmc_common.c` 与 `util.c` 源码审计，确认 `TARGET [portIdentity]` 是 pmc 客户端本地 destination selector：`pmc_do_command()` 将其送入 `parse_target()`，最终只更新 `pmc->target`，不是远端 PTP clock 的 SET/CMD 管理动作；`str2pid()` 接受 `xxxxxx.xxxx.xxxxxx-portNumber` 格式并将 portNumber 解析为 uint16。collector 增加可选 `--target-port-identity`，仅接受已验证格式及 port 1..65535；未指定时维持 all-ports 默认行为。指定时在六条 GET 前加入单条 TARGET client command，并将返回 `PORT_DATA_SET.portIdentity` 与配置值做大小写不敏感精确匹配；多响应仍 fail-closed，不自动挑首个、不使用 TARGET *。新增格式/类型/port range、TARGET 命令顺序、目标响应不匹配及多端口保留原始输出的测试。一次 CI 失败定位为多端口测试夹具将换行写成字面量反斜杠-n，导致第二条 response header 被当作上一 dataset 的未知字段；修正 fixture 后最终 head `3c3a8898412c55c069717b71da56e380fd6b2bd9` 对应 GNSS runtime CI run `45828051488`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **134/134 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45828051873` success。详细文档 `doc/Navigation/41_linuxptp_phc_host_clock_evidence_contract.md` 已记录 TARGET 语义与门禁。该功能只在真实目标 portIdentity 已由目标设备/配置证据确认时才能使用；CI fixture identity 不是目标机证据。目标 Orin 的 interface/socket/domain/transportSpecific/port topology、LinuxPTP version、PHC mapping、phc2sys CLOCK_REALTIME sink、Chrony 互斥和 UTC traceability 仍未实测。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP 服务启动参数与 phc2sys 方向证据增强（2026-11-26 / v0.3.244）：只对显式配置的 ptp4l/phc2sys/chrony service unit 增加只读 `systemctl show --no-pager --property=Id,LoadState,ActiveState,SubState,ExecStart,FragmentPath,DropInPaths`，与原有 `systemctl status` 和 `journalctl` 采集并列；不猜测服务名，不运行 `systemctl start/stop/restart`，不读取任意用户指定的配置文件。重点利用 phc2sys 的真实 `ExecStart` 审查 source/sink、`-r`、`-a`、`-w`、`-O` 等参数；服务 ActiveState 不能单独证明 CLOCK_REALTIME sink 已同步。README/Navigation 41 已提醒证据 JSON 可能包含本机路径、命令行和日志，分享前必须人工审阅并脱敏。测试增加 systemd property argv 检查，并验证 service unit 未显式配置时不调用 systemctl/journalctl。最终验证 head `7bc61c65942c5ff61c3d43b7cf565bf6b8c403d4` 对应 GNSS runtime CI run `45828436140`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **134/134 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45828436225` success。仅为 mock subprocess/CI 证据；尚未取得目标 Orin 的实际 service ExecStart、PTP profile、PHC index 或 phc2sys offset/error。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP 证据采集完整性 fail-closed 状态（2026-11-26 / v0.3.245）：代码审计发现 v0.3.244 collector 虽逐条保留命令状态，但报告顶层没有区分“所有证据采集完整”与“部分命令失败/数据集无效”；调用方容易只看 pmc_snapshot_validation=valid 而忽略 Chrony、ethtool、systemd 或 boot ID 证据缺失。新增顶层 collection_status（complete/partial）与 collection_issues 稳定问题码：只有 host boot ID 可读、全部显式请求命令均 exit code 0、六数据集 pmc snapshot 解析与 expected-domain 校验有效时才为 complete；任一 host command unavailable/timeout/OS error/non-zero、boot ID 缺失、pmc 未运行或 snapshot invalid 均为 partial。保持 host_time_sync_claim=not_evaluated，该状态只描述采集完整性，不表示 PTP lock、PHC→CLOCK_REALTIME discipline 或 UTC traceability。新增完整采集、Chrony 命令失败、pmc 非零退出、pmc malformed output 四组回归测试。代码提交 650aa03fde554a68780cffd29e6f3caac0a7bbb6，测试提交 703fefd741b5e0f03e583b46a0e9428beba785b2，合同文档提交 62de5df60c8327c369c534908ecbe741f66f3c8e；GNSS runtime CI run `45831046198`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **138/138 tests passed**（0 errors/failures/skipped）；ROS 2 package CI run `45831046288` 两发行版均 success。runtime 日志中 rosdep key resolution 有 ERROR 提示，但后续 build/test 完成且测试总结为 138 passed，故记录为非阻断依赖解析提示，不隐去该提示。最终 TaskPlan/文档 head 以本次记录提交为准。未取得 Orin 实机证据。保持仅 nav 分支，不合并 main。

- N1 LinuxPTP 采集时钟连续性与非原子快照合同（2026-11-26 / v0.3.246）：在 v0.3.245 collector 基础上确认每条命令及整体窗口原已记录 CLOCK_MONOTONIC/CLOCK_REALTIME 起止读数，本次不重复造字段，而补齐采集期间解释边界。新增 `collection_clock_consistency`，暴露 monotonic elapsed、realtime elapsed 及两者差值，状态固定为 `measured_no_threshold`；不设未经 timing budget 论证的阈值，不将原始差值自动分类为 step/slew，也不将其解释为 CLOCK_REALTIME−UTC、PHC offset 或同步质量。采集结束再次读取 host boot ID；开始/结束 ID 缺失或变化均使 collection_status=partial，防止跨主机启动周期拼接证据。新增 `pmc_snapshot_observation`，明确六类 GET response 是单一 pmc 进程中的顺序观测、atomicity=not_guaranteed、simultaneity=not_proven，并以 pmc 命令 monotonic 起止时间界定整个响应窗口；不从 sequence ID 推断同时性或逐 dataset freshness。新增时钟差值、boot ID 变化和非原子快照测试。代码提交 `387f82c2170ad35954e0e4a24059b215ba9a0429`，测试提交 `75bd9490ccff2e9c55ea476996b9d648f083658d`，合同文档提交 `b5284d027fc5b1420643b6374457ab9134a14522`；代码/测试 head `75bd9490ccff2e9c55ea476996b9d648f083658d` 对应 GNSS runtime CI run `45833600944`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **141/141 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45833600952` success。两 job 日志均有 rosdep key resolution ERROR 提示，但后续构建与 pytest 完成且测试总结为 141 passed，另有常规依赖/Node.js deprecation warnings，均未导致 job 失败。最终文档/TaskPlan 提交位于上述已测试代码 head 之后，仅更新文档和进度记录，不改变被测代码。当前证据仍为 mock subprocess 合成测试；未取得 Orin 实机的逐响应时间戳、boot continuity、GM/port 切换时间线或实际 CLOCK_REALTIME slew/step 记录。保持仅 `nav` 分支，不合并 `main`。

- N1 LinuxPTP PTP identity 采集窗口边界比较（2026-11-26 / v0.3.247）：审计确认 v0.3.246 采集器仅在主机命令采集结束后执行一次六数据集 pmc GET，无法比较采集前后的 PTP 身份。新增采集开始边界的 GET-only 六数据集基线；与原有采集结束快照分别进行 parser/domain 校验，显式 TARGET 存在时分别校验 portIdentity。新增 `pmc_identity_boundary_comparison`，比较 local clockIdentity、portIdentity、portState、domainNumber、gmPresent、gmIdentity、parent grandmasterIdentity；边界观测无效或任一字段变化均使 collection_status=partial，变化时报告 `ptp_identity_changed_between_collection_boundaries`。新增 unchanged、GM identity changed、baseline unavailable 三类测试。合同文档明确边界一致不能排除两次采样之间短暂 GM 切换/portState 抖动；systemd properties/ExecStart/journal 仍为单次非事务性观测，未宣称配置窗口稳定或连续监控。代码提交 `8fcdda1bceb32d7e0de1ab3ff81000ef9fd00caa`，测试提交 `f97f043dcc407781207d67d3464386e52ede9dde`，合同文档提交 `dd37702d4ed1407d3c889575e05c6c596114cbf2`；代码/测试 head `f97f043dcc407781207d67d3464386e52ede9dde` 对应 GNSS runtime CI run `45835439578`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **144/144 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run `45835439813` 两发行版均 success。runtime 日志仍显示 rosdep key resolution ERROR 提示，但构建与 pytest 随后完成且测试总结均为 144 passed，故记录为非阻断依赖解析提示，不隐去。最终合同/TaskPlan 提交在已测试代码 head 之后，仅修改文档与进度记录。当前仅 mock subprocess 测试设计；目标 Orin 仍需提供真实 pmc 边界输出、PTP 事件时间线及 service 配置证据。保持仅 `nav` 分支，不合并 `main`。


- N1 LinuxPTP journald 结构化事件提取与覆盖性 fail-closed 合同（2026-11-26 / v0.3.248）：在 v0.3.247 PTP identity 边界采集基础上，将显式配置服务的 journalctl 改为 --output=json --all，保留原始命令输出并新增 journal_event_evidence；证据报告 schema_version 升为 2。新增只读 JSON entry parser，保留 _BOOT_ID、__MONOTONIC_TIMESTAMP（CLOCK_MONOTONIC 微秒）、__REALTIME_TIMESTAMP（CLOCK_REALTIME 微秒）、__CURSOR、_SYSTEMD_UNIT、MESSAGE；仅在 boot ID 匹配时把 journald monotonic 微秒乘 1000 与 collector monotonic 纳秒采集窗口比较。无效 JSON、boot ID mismatch、缺失/非法时间戳、monotonic 顺序回退或没有有效 entry 均标记 journal evidence partial，并使顶层 collection_status 降为 partial。按上游 LinuxPTP port.c / clock.c 已核实的格式提取 gm_candidate_observed、gm_selected、local_clock_selected_as_best_master、port_state_transition 和 master_announce_transmit_timeout；端口 transition parser 兼容上游 port log_name 的实际格式 port N (interface)。特别区分 new foreign master（候选）与 selected best master（已选），并确认 master tx announce timeout 是 master 侧 Announce 发送定时器而非接收超时。审计 clock.c SERVO_JUMP 调用 clockadj_step() 的调用点没有专用 ptp4l journal message，因此不伪造 clock-step event，也不从日志缺失推断没有 step。journal event coverage_status 固定 unknown；即使成功解析 0 个事件，也只表示返回 entries 中未识别到事件，不能证明无 GM/port 状态变化。单次 journalctl 成功不证明 journal retention、rotation、vacuum、rate limit 或查询窗口无缺口；当前不将 --verify / --list-boots 当作完整覆盖证明。新增 JSON 事件提取、port state、GM candidate/selection、announce transmit timeout、wrong boot ID、missing monotonic、malformed JSON、no-event coverage unknown、未核实 clock-step 文本不分类及完整 port log name 回归测试。初轮测试夹具曾因静态 boot ID 与测试主机 boot ID 不一致导致 2 项 complete-status 测试失败，已改为从当前 boot ID 构造 fixture；最终代码/测试 head 6500e8024ae0528aa23ac78541ba5529b169612f 对应 GNSS runtime CI run 45839588994：Humble/Jammy 与 Jazzy/Noble 均 success，各 **149/149 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run 45839588997 两发行版均 success。runtime 日志仍有 rosdep key resolution ERROR 提示，但后续构建与 pytest 成功完成，记录为非阻断依赖解析提示，不隐去。实现提交链包含 collector a783c42add2671430ec93da4413ac29e4d7721c6、schema v2 1fb5f48bb4a53dc31e97e91423641b3372c63d04、port log name regex 708587f7c0ccca8b17963dd484d7630d12853e05；最终测试提交 6500e8024ae0528aa23ac78541ba5529b169612f；合同文档提交 013899b0203fa4492e1366057e642ab5bcab9635，schema v2 补充提交 33cffc2eefa9a20700975d47d8887b62ea3a2c9f。上游格式依据 LinuxPTP port.c / clock.c，systemd journal JSON 与字段语义依据 journalctl / systemd.journal-fields 文档。当前仅 mock subprocess / JSON fixtures / CI 合成验证，不是 Orin 实机 journal evidence；目标 LinuxPTP 版本尚未锁定，journal retention 完整性和 clock-step 事件源仍未验收。下一步取得 Orin 的版本化原始 journal 与 systemd journald 配置，按实际 LinuxPTP 版本核对日志格式，并独立研究 journal coverage 与 CLOCK_REALTIME/PHC step 证据；保持仅 nav 分支，不合并 main。

- N1 journald 保留/丢失上下文与 CLOCK_REALTIME/PHC step 证据源审计（2026-11-26 / v0.3.249）：在 v0.3.248 基础上将证据报告 schema_version 升至 3。修正 journal 时间关系字段语义：不再把 journalctl 的 --since 历史查询误标为 collector 整体 collection window；每条 entry 改用 journal_command_execution_relation，仅与对应 journalctl 命令执行的 CLOCK_MONOTONIC 起止值比较。每个 service 增加 query_window，保留 since_argument、until_argument=null、命令 realtime/monotonic 起止值和 human_since_expression_normalized=false，明确相对 --since 表达式未转换为精确 monotonic 窗口。新增只读 journal_storage_context：在至少配置一个明确 service 时采集 systemd-analyze cat-config systemd/journald.conf、journalctl --disk-usage、journalctl --list-boots，以及 systemd-journald.service 的 JSON suppression records；对目标服务只采集 systemctl show 的 LogNamespace、LogRateLimitIntervalUSec、LogRateLimitBurst、LogLevelMax、LogFilterPatterns、StandardOutput/StandardError、FragmentPath/DropInPaths 等 logging-specific properties，不读取完整 unit 文件以避免为此诊断额外采集 Environment 等可能敏感内容。无显式 service 时 context=not_requested；可选诊断命令失败只令 journal_storage_context=partial，不影响核心 inventory collection_status。systemd-analyze cat-config 只表示配置文件/drop-in 合并视图，不等同于 journald 运行时内部状态或编译时默认值；disk usage 是当前占用，不是历史保留证明。按 systemd catalog MESSAGE_ID 新增 journal_rate_limit_suppression（a596d6fe7bfa4994828e72309e95d61e，提取 Suppressed N messages from unit）与 journal_kernel_message_loss（e9bf28d037fff184e6ae669a370e694725，保留 N_DROPPED）。若目标 service 的 LogNamespace 非空，当前查询仍未自动使用 --namespace，故对应 journal_event_evidence.status=partial 并记录 journal_namespace_not_queried:<namespace>，禁止把默认 namespace 的空结果当作 service 日志完整。journal_storage_context.coverage_status 和每个 event evidence coverage_status 仍固定 unknown；存储配置、boot list、disk usage、无 suppression notice 都不能证明查询窗口无 rotation/vacuum/rate-limit/retention 缺口。CLOCK_REALTIME/PHC step 源审计：LinuxPTP phc2sys update_clock() 在 SERVO_JUMP 调用 clockadj_step(clock->clkid, -offset)，clockadj_step 以 ADJ_SETOFFSET|ADJ_NANO 调用 clock_adjtime()；clkid 可为 CLOCK_REALTIME 或动态 PHC clock ID，成功路径没有专用 step-success journal line。后续候选是针对目标 kernel 的 clock_adjtime/adjtimex/clock_settime/settimeofday syscall entry/exit trace，捕获 timex modes/time、返回值、调用者和 boot/monotonic 时间；仅 audit syscall args 不足以解引用 struct timex，eBPF 方案还需处理用户内存读取失败、tracepoint/BTF 差异、ring/perf buffer 丢事件和动态 PHC fd 到 /dev/ptpN 的映射。当前没有启用 audit、tracefs 或 eBPF，不改变主机状态。新增 suppression/kernel-loss MESSAGE_ID、query_window 与 command execution relation、schema v3、可选诊断失败不影响核心状态、无 service 不猜测 systemctl/journalctl、非默认 LogNamespace fail-closed 测试。代码/测试最终 head 54d806b2f8f56e6ba71e07f37b5ac7ffc2d2c4e6 对应 GNSS runtime CI run 45841566167：Humble/Jammy 与 Jazzy/Noble 均 success，各 **153/153 tests passed**（0 errors/failures/skipped）；同 head ROS 2 package CI run 45841566265 两发行版均 success，各 **42/42 tests passed**。测试中曾发现 namespace fixture 把字面 \\n 写入 property output，导致 1 项测试失败；已改为真实换行并在上述最终 head 两发行版全部通过。较早的 v3 迭代还发现旧 schema 断言和无服务时错误采集全局 journal 的测试问题，均在后续提交修正；保留失败 run 记录，不把失败尝试计入最终验收。runtime 日志仍出现 rosdep key resolution ERROR 提示，但后续构建与 pytest 成功并给出 153 passed，记录为非阻断依赖解析提示。实现提交链：collector journald context 8f79cf28c894ca1fc11e23ee2a84ff9cf3959d06、service scope c22833b1f371297b86934aa908e9fe9526518981、logging property capture 28e9f598299492f3e002700c8c582b69728c6ef9、namespace fail-closed 63aa409557b33fbac1b355110d827c9662d76880；最终测试提交 54d806b2f8f56e6ba71e07f37b5ac7ffc2d2c4e6；合同文档提交 92ab56a61742f41e3a6fcac509f843d98633dbfc、namespace scope 2408e3acde80c5fd4650cf26d2ed6e9fed43ca5f、config/disk-use limits b614629d42538d23b378eadafb41a4195cf3024d。上游依据包括 systemd journald.conf / systemd.exec / org.freedesktop.systemd1 / systemd.catalog.in，LinuxPTP phc2sys.c / clockadj.c，Linux kernel event tracing 文档。当前仅 mock subprocess / JSON fixtures / GitHub CI 验证；未取得 Orin 上 journald 原始配置、目标 service namespace、实际限流记录、LinuxPTP 版本和 syscall trace 数据，N1 未实机验收。下一步在不启用 tracing 的前提下先审计目标 Orin kernel config、available_events、BTF、systemd 版本和 service LogNamespace；拿到用户提供的版本化原始日志/配置后验证 pattern，再设计最小化 syscall/eBPF 采集器与丢事件覆盖合同。保持仅 nav 分支，不合并 main。


- N1 Linux 内核 clock-step tracing 能力只读盘点器（2026-11-26 / v0.3.250）：在 v0.3.249 journald 与 CLOCK_REALTIME/PHC step 证据源审计基础上，新增 `linux_kernel_trace_capabilities.py`，只读采集运行内核 release/machine、`/proc/config.gz`、`/boot/config-<release>` 中 FTRACE/FTRACE_SYSCALLS/TRACEPOINTS/HAVE_SYSCALL_TRACEPOINTS/BPF/BPF_SYSCALL/BPF_EVENTS/DEBUG_INFO_BTF/IKCONFIG/PERF_EVENTS/KPROBE_EVENTS 等配置项、`/proc/self/mountinfo` 中 tracefs 挂载信息、`/sys/kernel/tracing` 与 debugfs tracing 下的 `available_events`，并对实际列出的 clock_adjtime/adjtimex/clock_settime/settimeofday syscall entry/exit 事件读取目标 format 文件、保留原始格式与字段名；仅检查 `/sys/kernel/btf/vmlinux` 存在性/可读性/大小，不加载或解析 BTF。LinuxPTP host evidence schema 升至 v4，报告增加 `clock_step_trace_capabilities` 与只读 `systemctl --version` 原始命令结果。明确 config 是构建配置而非运行时事件证明，BTF 可读不代表 BPF loadability，事件列表不可读为 unknown 而非 unsupported，缺失 tracepoint 不排除其他 instrumentation。整个实现不 mount tracefs、不写 enable/set_event/filter/trigger、不加 audit rule、不启 perf、不加载 eBPF；没有捕获 event、丢事件计数、timex 用户内存或 PHC fd 映射。新增临时 proc/sysfs 树合成测试覆盖 config.gz 解压、未设置 config、tracefs mountinfo、按 available_events 发现事件、原始 format 字段解析、BTF 可读和全缺失 fail-closed；collector 集成测试覆盖 schema v4 与能力字段。实现提交：能力盘点模块 `1163819d7bc2ebe5bee26d3e70041f9c2f2ee0a0`；能力盘点测试初始提交 `b6ccbd65cfb1656c1ef1067cc71abc884472f4ed`，断言修订 `d3a1b34cb370acf30d1256b28c2d32b8efdb3c3e`、冗余断言清理 `a09b3abaa8135f4d9e11d6664a2cc7f582daed0a`；collector 集成 `aecc0c8eac435aac9c78748ec61741694efcbeb2`；schema 集成测试 `47f13c1a9220c4120c4d85ef9bb4a58d2f8640d2`、v4 断言修订 `bf22f3250247d6e9e8fc368772842a2325ab3567`；正则解析修正 `2cac70de3ef25153ffd3760983d8c2d32a822353`；补充 syscall tracing config 与 debugfs 父挂载识别 `bdc43a598032a8a88a2f9c31cd40360d6f110516`、对应测试 `904c330f4e6680d5294b306bd234cbe3cec2c34c`、排除根挂载误归属 `d202a0ded51a50b96f47f829de78d19eb82d39d9`；修复临时 root 下 mountinfo 路径映射并避免读取能力盘点消耗 boot-id monkeypatch 的提交 `486ea894252a322a09f77a208338fd51119a49e6`；no-service 测试兼容全局 systemd version 查询 `6aa0bcd63479a15514acf5c278e45def13928265`；修正缺失 tracefs 断言 `75f5a4b38e7b7093e19b2450ef7471e9951c1bf1`；将 systemctl version 设为可选诊断、不降级核心 collection_status 的实现提交 `328e07993c8c9ac23d50a9aa9fad917c3158014d` 与回归测试 `9886eadd0b0a0767bc40c5c330493617bbca5d3f`。初轮 runtime CI run `45842522926` 暴露 4 项测试问题（mountinfo 临时根路径未映射、缺失 tracefs 断言文案不一致、无 service 测试未允许全局 systemd version 查询、boot-id monkeypatch 被能力盘点的 Path.read_text 误消费）；已逐项修正。head `75f5a4b38e7b7093e19b2450ef7471e9951c1bf1` 的 runtime CI run `45842981723` 仍有 1 项 debugfs 父挂载 fixture 未写入 mountinfo 的测试失败（package CI `45842981693` success）；已补齐 mountinfo 第二条 debugfs mount 记录，修订提交 `2439285db612938933c76496fb4ba1974ce038fc`。package CI run `45843250849` 已通过，Humble/Jammy 与 Jazzy/Noble 均 **42/42 tests passed**；runtime CI run `45843250829` 仍失败 1 项，发现 tracepoint format parser 的正则缺少 `re.MULTILINE`，导致字段列表为空，已由提交 `5ad61695afa43924e69df528126644fb15896563` 修正。新 head runtime/package CI 尚待结果，不把旧 run 计为最终通过。合同文档 `3201e96d7bd1236c9aba961ed746d586f025a53a`、补充配置项与debugfs挂载边界 `95e06758da1656e98ec062604a3a3efea07162a2`、systemd version optional 语义 `31805ade306f725d495f43c24d3aa658358e0a08`，package README `bd1b5655b29f77cf0f316e52480e177ebab1c998`。上游依据：Linux kernel event tracing 文档、proc_config.gz(5)、Linux init/Kconfig、BTF 文档与 libbpf overview。此前 head `5ad61695afa43924e69df528126644fb15896563` runtime CI 的唯一失败为测试期望文案与实际 interpretation 文案不一致（代码已使用 `No event was enabled`）；测试修正提交 `b6fb7fe20f5e0c01776a947f6f5fcab71ceda600` 后 runtime CI run `45843964867` 在 Humble/Jammy、Jazzy/Noble 均 **156/156 passed，0 errors/failures/skipped**，package CI run `45843964798` 两发行版均通过（每个 package CI job 42/42）。其后新增独立执行入口：模块 CLI `192c4fe14c0f66c90db723076c762928b0c5dd26`、CLI 测试 `8da7d6606bed25caa29b1dc3fd7fea2ffb25bb7e`、console_scripts 安装入口 `d935f8511c47507abbbba6d987d574c75b707aab`、README 使用说明 `8851e68c809717cc42843be9da2488b3b5331941`、合同文档 `cab83bd311447d12caebdacde635747aefa6360c`、JSON newline 修正 `4f743d4027b7507c78e726c5454094ff5c9c3658`、README 命令修订 `292ffa85a0cbf8b4e008c31018df4c79e5983940`。独立命令 `ros2 run robodog_gnss_time robodog_linux_kernel_trace_capabilities --output "$HOME/robodog_kernel_trace_capabilities.json"` 无需 PTP interface/domain/PMC 参数，可在 Orin 上单独采集 config/BTF/tracefs 只读报告；`--output` 只写用户指定 JSON 文件，省略则 stdout。head `4f743d4027b7507c78e726c5454094ff5c9c3658` 的 CLI 代码/测试 CI 已完成：runtime CI run `45844317490`（最终同代码树、README 更新 head `292ffa85a0cbf8b4e008c31018df4c79e5983940`）Humble/Jammy 与 Jazzy/Noble 均 **157/157 passed，0 errors/failures/skipped**；package CI run `45844317487` 两发行版均 **42/42 passed，0 errors/failures/skipped**。最新 `nav` head `8686c90f1e310bc425fa7b84931a06d27e7c87d9` 仅在已验证代码/文档后更新 TaskPlan，不含未测代码变更。CI 中 rosdep 仍输出 `ament_python` key unresolved 警告，但两条工作流后续构建与测试均成功；记录为环境依赖解析提示，不掩盖为零错误。未取得目标 Orin 的 config/BTF/tracefs/syscall format/systemd 版本原始报告，所有目标机能力仍为“需要实物/授权，未完成”。N1 未实机验收，保持仅 `nav` 分支，不合并 `main`。


## 本轮增量（2026-11-26 / v0.3.251）

- 在 `nav` 分支扩展独立 Orin kernel trace capability CLI：对
  `clock_adjtime`、`adjtimex`、`clock_settime`、`settimeofday`
  四类 syscall 分别汇总 entry/exit tracepoint 完整性，状态区分
  `complete`、`partial`、`not_listed`、`unknown`，不把单侧事件误报为
  可完整关联的 syscall 证据。
- 对实际列出的每个 syscall event 只读读取对应 tracefs
  `events/syscalls/<event>/enable`，保留 0/1/X/? 状态及解释；读取失败或未知值
  显式保留。该值是主机现状观察，可能属于其他进程；工具不写入任何 tracing
  控制文件、不启停已有事件。
- 明确 `clock_adjtime` 的 `tx` 字段若为 `struct timex *`，只是用户态指针，
  不包含指针目标内容；tracepoint format 和 pair 完整不能证明 modes、phase/
  frequency 调整、事件发生、buffer 无丢失或 entry/exit 成功关联。
- 新增合成 fixture 测试覆盖 pair 完整/部分/未列出、enable=1/X、缺失 enable
  文件与不写控制文件；更新 doc/Navigation/41 §12.5。
- 验证边界：CI 合成测试不替代 Orin 实机报告。尚未加载 eBPF、未启用 tracing、
  未安装 audit rule；目标 Orin 的 kernel config、BTF、tracefs、权限与实际
  syscall format 仍需用户在本机执行 CLI 后提供 JSON。N1/N9 实体验收不变。


## 本轮增量（2026-11-26 / v0.3.252）

- 代码审查发现 `_mount_inventory()` 原先会把目标路径的所有祖先挂载都加入
  结果，真实主机上的 `/sys`（sysfs）等无关挂载可能混入 tracefs/debugfs
  inventory。虽不直接影响 available_events 判断，但会降低挂载证据可读性。
- 修正为仅保留与候选 tracing 目录相交的 `tracefs` / `debugfs` 挂载，并新增
  `mount_relation=exact|ancestor` 说明是精确挂载还是父目录挂载。
- 扩展 fixture：同时包含 `/sys` sysfs、`/sys/kernel/tracing` tracefs、
  `/sys/kernel/debug` debugfs，验证只输出实际 tracing filesystem。新增独立
  测试覆盖 ext4/sysfs 无关祖先挂载过滤。
- 此增量仍为代码/合成测试审查，不是 Orin 实机验证；不启用或修改 tracing。


## 本轮增量（2026-11-26 / v0.3.253）

- 在 v0.3.252 的 Orin kernel trace capability inventory 基础上，新增
  `doc/Navigation/42_linux_clock_step_event_capture_contract.md`，定义
  CLOCK_REALTIME / PHC 调整事件的分层证据模型 E0–E5：能力、syscall 尝试、
  用户请求内容、syscall 结果、clock target 身份和独立时钟效果观测；禁止
  将 syscall entry/exit 或成功返回直接解释为已证实的时钟 step。
- 明确四类 syscall（clock_adjtime、adjtimex、clock_settime、settimeofday）
  的参数/返回值与只读查询边界；entry/exit 必须按 pid_tgid（线程）配对，
  处理 orphan exit、重复 entry、map overflow 与遗留 in-flight 项。
- 新增 timex 用户内存安全读取与 ABI gate：首版只允许读取经过目标 ABI
  验证的 modes；BTF/CO-RE 不自动解决任意用户态 UAPI 结构布局；32-bit
  compat、字段 offset 未确认或读取失败均 fail-closed 为 unknown。raw user
  pointer 不输出。
- 明确 dynamic clock ID 不可直接推断 /dev/ptpN；若要映射 PHC，必须覆盖
  fd 生命周期、dup/fork/exec/reuse 等路径，否则保持 unresolved。
- 建立 per-CPU sequence、ringbuf reserve failure、map update failure、用户态
  decode/write failure、entry/exit 配对和 stop/drain reconciliation 计量合同；
  任何不可读计数、sequence gap 或无法 drain 均使 capture 状态为 partial。
- 明确 BPF 时间戳使用 boot-relative monotonic 并绑定 boot ID；CLOCK_REALTIME
  配对样本仅为区间关联观测，不构造原子 UTC 映射；suspend/resume 与跨 CPU
  顺序另设边界。
- 文档已加入 Navigation README。此轮为上游资料审计与设计合同，不实现、不加载
  eBPF，不启用 tracing/audit，不修改系统时钟；没有新增代码测试或 CI 结果。
  下一步仍先取得用户目标 Orin 的只读 capability JSON，再固定 kernel/ARM64
  ABI/tracepoint format/helper/权限后决定最小实现切片。保持仅 nav 分支，
  N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.254）

- 根据固定 LinuxPTP 上游 commit 227bbd4715bf4cb735be4947e987032f41457585
  与 Linux v6.12 内核/UAPI 源码，新增
  doc/Navigation/43_phc2sys_clockadj_source_to_syscall_mapping.md，逐条映射
  phc2sys update_clock()、clockadj_step()、clockadj_set_freq()、
  sysclk_set_sync()、leap/TAI metadata 与 clock_adjtime 请求。
- 关键发现：SERVO_JUMP 的 step 成功后会 fall through 到 locked 分支继续频率调整；
  对 CLOCK_REALTIME 还可能调用 ADJ_STATUS|ADJ_MAXERROR。因此一个 servo update
  不应被假设为只发出一个 step syscall。modes=0 的 get_freq/max_freq 是查询，
  ADJ_STATUS / ADJ_TAI 是时间状态/历元元数据请求，不是 step。
- 明确 clock_adjtime 按 clock ID 进入不同内核路径：CLOCK_REALTIME 走 system
  adjtimex/timekeeping；动态 clock ID 走 POSIX dynamic clock 的 fd/driver
  callback；Linux v6.12 PTP clock 对 ADJ_SETOFFSET、ADJ_FREQUENCY、ADJ_OFFSET
  做自身分支处理。故 ADJ_OFFSET 不可跨系统时钟与 PHC 统一解释为渐进 slew，
  其他 modes 也不能假设 PHC driver 与 system clock 同义。
- 发现并修正 syscall outcome 解释边界：Linux clock_adjtime/adjtimex 采用
  copy_from_user → clock handler → copy_to_user 流程；copy_to_user 可在 handler
  执行后返回 -EFAULT。sys_exit 的 -EFAULT 因而不能证明时钟操作未执行；
  CLOCK_REALTIME 路径还可能返回 TIME_* 非负状态码，不应只按 return==0 视为成功。
  已修订 doc42 的 E3 和 syscall_outcome 语义。
- 新增纯 Python linux_timex_modes.py，只解码 uint32 modes 请求位，不读取
  用户指针、不访问 PHC、不加载 eBPF；处理 ADJ_OFFSET_SINGLESHOT /
  ADJ_OFFSET_SS_READ 特殊多位值、操作位/分辨率修饰位分离、未知位保留、
  ADJ_MICRO 与 ADJ_NANO 冲突提示，且不推断 clock target 或效果。
- 新增 test_linux_timex_modes.py，覆盖零 modes 查询、ADJ_SETOFFSET、
  ADJ_OFFSET、ADJ_FREQUENCY+ADJ_TICK、多类 metadata、legacy 特殊值、未知位、
  分辨率冲突、bool/非整数和 uint32 越界拒绝。代码/测试已提交，等待本轮
  GNSS runtime CI 与 ROS 2 package CI 实际结果；未以提交成功代替测试通过。
- 未使用/声称 Orin 实机能力；未加载 tracing/eBPF、未启 audit、未修改系统时钟或
  PHC。后续可在无硬件条件下继续做通用事件 envelope/reducer 和合成测试；
  ARM64 ABI、目标内核、PHC 驱动、真实丢事件/负载、Orin runtime 仍需实物授权。
  保持仅 nav 分支，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.255）

- 新增纯 Python syscall event reducer：
  src/robodog_gnss_time/robodog_gnss_time/linux_clock_adjustment_events.py；
  配套测试 test_linux_clock_adjustment_events.py。按
  (boot_id, pid_tgid, syscall) 配对，按 (boot_id, cpu) 隔离 per-CPU sequence；
  保留 raw return value、timex modes decode 和 CLOCK_EFFECT_NOT_MEASURED 边界。
- reducer 对 orphan exit、entry 无 exit、重复 entry overwrite、pending capacity
  overflow、跨 boot 不配对、exit 时间早于 entry、malformed event、sequence gap/
  regression 显式输出 issue code 并降为 partial；默认 pending capacity=4096。
- 对返回值不做成功/无副作用的过度推断：非负值保留为 handler status observation；
  -EFAULT 标为 copy-stage ambiguous；其他 errno 标为 effect unresolved。
- 新增 doc/Navigation/44_linux_clock_adjustment_event_reducer_contract.md，
  记录输入 envelope、身份键、有界队列、序号、return semantics、输出和验证边界；
  更新 doc43 与 Navigation README。
- 本切片不需要 Orin、PHC 或 tracing 权限；不读取用户指针、不启动 eBPF。
  GNSS runtime CI / package CI 针对此新增代码与合成测试仍待本轮最终结果确认；
  通过 CI 也只代表 Python package tests，不代表内核事件覆盖或实际 clock effect。
  保持仅 nav 分支，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.256）

- 对 Linux v6.12 syscall entry tracepoint 的源码位置完成核对：`kernel/entry/common.c`
  在 syscall handler dispatch 前调用 `trace_sys_enter()`；`include/trace/events/syscalls.h`
  的通用 sys_enter 仅记录 syscall ID 和 6 个 `unsigned long` 参数槽，
  不解引用 timex 指针。
- 新发现并记录 E2a/E2b 区分：在 sys_enter 时执行 bpf_probe_read_user 只得到
  pre-dispatch user-memory snapshot；若其他线程并发修改共享结构，该快照不保证
  与 syscall handler 后续 copy_from_user 实际读到的字节一致。因此禁止将 E2a
  模式值称为 kernel-consumed request。
- 审计 Linux v6.12 `clock_adjtime()` / `clock_adjtime32()`：copy/compat
  conversion 之后进入 `do_clock_adjtime()`；`adjtimex()` /
  `adjtimex_time32()` 在结构复制/转换后进入 `do_adjtimex()`。这些内部函数
  是观察 E2b normalized kernel-owned request 的候选 hook，但 target BTF、
  kprobe/fentry、实际符号、非 syscall 调用者和 kernel/BSP 版本必须先核验。
- 新增 `doc/Navigation/45_syscall_tracepoint_vs_postcopy_kernel_request.md`，
  定义 E1、E2a、E2b、E3a handler return、E3b outer syscall return、E3c
  copy-back failure inference 和 E5 独立时钟效果；明确只有在已核验 wrapper
  顺序且观察到 handler 非负返回后 outer syscall=-EFAULT 时，才能推断为
  handler 后的 copyback failure；仍不证明实际时钟效果。
- 修订 doc42 对 E2 和 sys_enter 用户内存读取边界；更新 Navigation README。
  本轮为固定源码审计与设计更新，不实现/附加内核 hook，不启用 tracing/eBPF，
  不修改系统时钟或 PHC。所有 Orin BTF/ARM64/driver/运行态证据继续标记未完成。
  保持仅 nav 分支，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.257）

- 完成 syscall event reducer 的严格输入类型审计。修复非字符串/unhashable
  event_type 在 set membership 时可能触发 TypeError 的问题；raw_clockid 若提供
  必须为 signed 32-bit clockid_t；modes_read_status 必须为有限长度字符串；
  raw_modes 仅在 status=ok 时接受 uint32，非法记录直接拒绝并计入 malformed。
- 新增合成测试覆盖 unhashable event_type、raw_clockid 为对象、unhashable
  modes_read_status、bool raw_modes；更新 Doc44 输入合同。
- 新增 Doc45：固定 Linux v6.12 源码证明 sys_enter tracepoint 在 syscall handler
  dispatch 前执行，generic sys_enter 只记录 syscall ID 和参数槽，不解引用用户指针；
  在 sys_enter 时读 timex 用户内存只能得到 E2a pre-dispatch snapshot，可能因共享内存
  并发修改而不同于随后 copy_from_user 实际复制的数据。
- 对照 clock_adjtime()/clock_adjtime32() 与 adjtimex()/adjtimex_time32() 源码，
  确认 copy/compat conversion 后的 do_clock_adjtime()/do_adjtimex() 是 E2b
  normalized kernel-owned request 的候选观察点；需 target kernel 的 BTF/fentry/
  kprobe/符号/权限验证，未在当前项目加载或附加 hook。
- 明确 handler return 与外层 syscall exit 联合观察可在固定 wrapper 顺序下区分
  部分 copy-back -EFAULT 情形：若内部 handler 非负而 syscall exit=-EFAULT，
  则可归因于 handler 后的 copy_to_user 失败；仍不把 handler 返回解释为物理时钟效果。
- 最新 reducer 代码/测试 head：module `42356694b778941b5000a0c28637d951a8c10f5c` /
  tests `b202875c9d0b5e10e638fea6db8bd4cf0aa0c034`。GNSS runtime CI run
  `45919020236`：Humble/Jammy 与 Jazzy/Noble 均 success，各 **193/193 tests passed**
  （0 errors/failures/skipped）；ROS 2 package CI run `45919020260` 两发行版均 success。
  更早一次 modes decoder 测试曾因 fixture 将合法 ADJ_OFFSET_SINGLESHOT=0x8001
  误当未知值失败（run `45918470925`）；测试数据已改为真正未知位 0x10000，
  后续最终 head 全部通过，不掩盖首次失败。
- CI 日志仍包含 rosdep 对 `ament_python` key 的 ERROR 提示，但后续报告 required
  rosdeps installed successfully，pytest 汇总为 193 passed；按非阻断环境提示记录，
  不将其描述为零 warning。通过结果只覆盖 Ubuntu/ROS Humble+Jazzy 的 Python 合成
  package tests，不证明目标 Orin/ARM64 内核、BTF、PHC 驱动、运行态事件无丢失或真实
  clock effect。
- TaskPlan 版本更新；仅 nav 分支。未加载 eBPF、未启 tracing/audit、未改系统时钟
  或 PHC，未进行实机验证；N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.258）

- 新增独立纯 Python E2b/E3a kernel-handler observation reducer：
  `linux_clock_adjustment_kernel_observations.py`。将候选内部 hook 的
  `kernel_handler_enter/exit` 配对，支持 `do_clock_adjtime` 与
  `do_adjtimex` 两条源码路径；按 boot ID + pid_tgid + handler 配对，
  按 boot ID + CPU 检查专属事件流 sequence。
- E2b entry 要求内核副本 raw_modes 为 uint32；`do_clock_adjtime` 必须带
  signed 32-bit clockid_t，`do_adjtimex` 禁止出现 clockid 字段。输出明确
  `request_observation_stage=post_copy_kernel_request`；E3a handler return
  保留原始 signed value，非负值不解释为物理效果，-EFAULT 也不误判为
  outer syscall copy-back failure。
- duplicate handler entry、orphan return、未配对 entry、timestamp inversion、
  malformed typed fields、per-CPU sequence gap/regression/duplicate 与 pending
  capacity overflow 均显式输出 issue 并降为 partial；默认 pending capacity=4096。
- 新增 Navigation 46 和 18 项 synthetic tests。该 reducer 与 Navigation 44
  的 E1/E2a/E3b syscall reducer 分离；当前明确 `outer_syscall_correlation=not_joined`，
  不臆测内核内部函数调用与外层 syscall 的关联。后续需要设计跨事件流 joiner，
  并在 target kernel/BTF/signature 验证后才可考虑 hook。
- 本轮不加载 eBPF、不附加 fentry/kprobe、不启 tracing/audit、不读取任何内核指针、
  不修改 CLOCK_REALTIME/PHC；CI 合成测试不证明目标 Orin 内核 hook 可用、事件流完整
  或真实时钟效果。保持仅 nav 分支，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.259）

- 在 Navigation 44（E1/E3b syscall reducer）与 Navigation 46（E2b/E3a kernel-handler reducer）之间新增独立关联器 `linux_clock_adjustment_joiner.py`，仅消费两边 reducer 已完成的 interval pairs。
- 关联要求 boot_id、pid_tgid 精确一致，handler interval 完全包含于 syscall interval，并按源码映射匹配 clock_adjtime/clock_adjtime32→do_clock_adjtime、adjtimex/adjtimex_time32→do_adjtimex。嵌套候选选唯一最窄区间；等宽歧义、多 handler 争用一个 syscall、缺失/不包含记录均 fail-closed，输出 partial。
- copy-back -EFAULT 推断默认关闭；只有显式选择 Linux v6.12 源码合同 ID，且内部 handler 返回非负、外层 syscall 返回 -EFAULT 时才输出推断。该 ID 仅代表 v6.12 参考源码，不代表 Orin BSP；目标 BSP 必须单独 pin source/version。内部 handler -EFAULT 不满足条件。
- 新增 Navigation 47 与合成测试，覆盖 native/compat 映射、boot/thread 隔离、区间包含、嵌套/歧义、many-to-one 冲突、upstream partial 传播和 copy-back 推断门禁。
- 重要边界：区间包含是保守时间关联，不证明内核调用栈 ancestry；后续采集器若可行应加入共享 invocation cookie/parent context。没有加载 eBPF、附加 hook、启 tracing、改系统时钟或 PHC；没有 Orin 实机验证。GNSS runtime CI run `45920179107` 与 ROS 2 package CI run `45920179133` 均 success；Humble/Jammy、Jazzy/Noble 两组 job 全部成功。关联器 15 项合成测试随 GNSS runtime CI 通过；ROS 2 package CI 亦通过。较早 module commit 对应 run `45920175925` 与 `45920175888` 也均 success。CI 仅证明 Ubuntu/ROS 容器中的软件构建与合成测试，不证明目标 BSP/Orin 内核 hook、事件完整性或物理时钟效果。保持仅 nav 分支，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.260）

- 回填 v0.3.259 跨流关联器验证结果：GNSS runtime CI `45920179107` 与 ROS 2 package CI `45920179133` 均 success，Humble/Jammy 与 Jazzy/Noble 全部 job 成功；关联器 15 项合成测试已通过。
- CI 仍属于通用 Ubuntu/ROS 软件验证，不构成目标 Orin/BSP、BTF/fentry/kprobe、ARM64、采集无丢失或 CLOCK_REALTIME/PHC 实际效果证据。无实机，相关 Gate 继续未完成。
- `nav` 最新 head 为 `5ddcfcbe3f4818b3c9cfa217173ef6dea2d7ebbd`；`main` 未改动。本专项仍只在 nav，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.261）

- 新增纯 Python 采集完整性审计器 `linux_clock_adjustment_capture_integrity.py`，输入专属 unfiltered per-CPU event records、capture 前初始计数快照、stop/drain 后最终计数快照和 shutdown drain 状态。
- 固定 producer 计数合同：sequence 在 ringbuf reserve 前分配；每个 sequence 恰好进入 reserve failure 或 submit success 之一；成功提交事件携带该 sequence。检查 `sequence_allocated_delta = ringbuf_reserve_failures_delta + ringbuf_submit_successes_delta`，并校验提交数/收到数、缺失 sequence/ reserve failure 数、重复/越界序号和计数回退。
- 明确该 reconciliation 仅适用于专属、未过滤、未采样的单一 producer event stream；不能把从其他全局流筛选出的子集用于完整性证明。
- 增加 shutdown drain gate：stop requested、producer quiesced、ring buffer drained、consumer queue drained、writer flushed/closed、final snapshot after drain；最终 queue_depth、inflight_callbacks、pending_syscalls、pending_handlers 必须为 0，否则 partial。
- 新增 Navigation 48 与合成测试；不实现 producer/eBPF、不启 tracing、不捕获真实内核事件、不修改 clock/PHC。CI 待本轮完成后回填。保持仅 nav，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.262）

- 对采集完整性 reducer 做了内存复杂度审查：原始缺失序号展开 `set(range(...))` 会在损坏/异常的 uint64 计数快照下产生巨大内存分配风险。现改为按排序后的已观测序号生成紧凑缺口区间 `missing_sequence_ranges` 和精确 `missing_sequence_count`，不再展开整个序号区间。
- 新增大序号跨度（2^63）回归测试，验证缺口以一个范围表示，内存复杂度随实际收到事件数增长，而非随计数器跨度增长。
- CI 曾在中间提交 `b7576653b7fb2df81a2d47687d2aa54ed0660f70` 因源文件中误写入字面 `\\n` 导致 SyntaxError；根据 runtime CI run `45920981870` 的日志定位，已在 `61e20ae55626a9819b946d75f7025b3d6b3afd22` 修复。该中间失败如实保留，不计为最终通过。
- 最终 head `61e20ae55626a9819b946d75f7025b3d6b3afd22` 的 GNSS runtime CI run `45921025738`：Humble/Jammy、Jazzy/Noble 均 **250/250 passed，0 errors/failures/skipped**；ROS 2 package CI run `45921025246` 两发行版均 success。
- 这些结果验证通用 Ubuntu/ROS 容器中的纯 Python reducer 和合成测试，不验证实际 eBPF producer、ringbuf 丢失计数真实性、目标 Orin 内核事件覆盖或时钟效果。保持仅 nav，N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.263）

- 新增 `linux_clock_adjustment_pipeline.py`：对用户态采集流水线执行独立计数审计，覆盖 consumer read、decode success/failure、queue enqueue/admission drop、writer written/write failure。
- 固化三段累计计数等式：`read = decode_success + decode_failure`；`decode_success = queue_enqueued + queue_admission_drops`；`queue_enqueued = writer_written + writer_write_failures`。明确 queue admission drop 与 writer failure 是不同阶段的终态，不得合并；任何 quarantine/filter/retry-exhaustion 新出口必须新增独立计数和版本化合同。
- Pipeline snapshot 绑定 capture_session_id + boot_id；检查计数单调性、final snapshot 必须在 writer close 后，以及最终 queue depth/in-flight writer records 为 0。对未知出口、计数器回退、identity 变化、未排空状态均 fail-closed。
- 新增 `build_clock_adjustment_capture_report()`，组合 Navigation 44 syscall reducer、Navigation 46 post-copy handler reducer、Navigation 47 joiner、Navigation 48 producer/drain integrity 与本轮 userspace pipeline auditor；各 Gate 独立输出，全部通过才给出 overall consistent。
- 新增 Navigation 49 文档与 README 索引；新增 pipeline 合成测试，覆盖三段恒等式、queue drop 与 writer failure 区分、session/boot identity、counter regression、队列/写入中任务未清空、writer close 快照顺序和 unified report fail-closed。
- 本轮实现为纯 Python 离线 reducer；未实现 live eBPF producer/consumer、decode/queue/writer 运行时，也未加载内核 hook、启用 tracing、修改 CLOCK_REALTIME/PHC。当前只在 nav 分支推进；N1/N9 未验收，不合并 main。CI 待最终 head 运行并回填。


## 本轮验证回填（2026-11-27 / v0.3.264）

- 本轮代码测试提交 `d21e9960a59815353575a8523aff990ebfabd5ed` 的 GNSS receiver-time ROS runtime CI run `45921929757`：Humble/Jammy 与 Jazzy/Noble 均 success；两组各 **261/261 passed，0 errors/failures/skipped**。新增 pipeline auditor tests 已包含在 261 项中。
- ROS 2 package CI run `45921929770`：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。
- CI 日志仍有 rosdep 对 `ament_python` key 的 ERROR 提示，但构建步骤继续完成，pytest 汇总为 261 passed，job 成功；记录为非阻断环境提示，不表述为零 warning。
- 后续文档/TaskPlan commits：Navigation 49 `82b0b02d825e151557e3445c1a11ffedfbbd3493`；Navigation README `ea3caa19653cb59304931960b3245acc176771f5`；TaskPlan v0.3.263 `55ef6e048d5fa652ce2e36166198e52e9c5d935c`。本次 CI 的代码 head 为 `d21e9960a59815353575a8523aff990ebfabd5ed`。
- 验证边界不变：CI 只覆盖通用 Ubuntu/ROS 容器中的 Python reducer 与合成测试，不证明 live eBPF producer/consumer、真实 queue/writer 丢失统计、目标 Orin/BSP 内核 hook、instrumentation 全覆盖或 CLOCK_REALTIME/PHC 实际变化。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量补强（2026-11-27 / v0.3.265）

- 复核 unified report 的跨阶段连接后发现仅分别报告 producer received 与 userspace read 计数不足以构成端到端核对；现增加强制交叉门禁：Navigation 48 的 `received_records` 必须等于 pipeline 的 `consumer_records_read`，且 pipeline boot_id 必须与 producer per-CPU snapshot 的 boot_id 集合完全一致。
- 新增 producer→userspace read count mismatch 和 boot identity mismatch issue/gates；任何不匹配都会使统一报告为 partial。补充合成测试，构造 producer integrity 与 pipeline 各自通过、但跨层计数不一致的情况，验证统一报告仍 fail-closed。
- 更新 Navigation 49，明确 unified report 现在有七个独立 gate（producer integrity、pipeline accounting、producer→pipeline record count、boot identity、syscall reducer、handler reducer、syscall-handler join）。
- 补强代码提交：pipeline module `707da93178bc03e59c1e8498f51914aaa397a2aa`；pipeline tests `8f0f4fadadd1465ae797ee92befd0d03e93d8d08`；Navigation 49 `1ef7195d7d47b2fd736f8347e562f6ba89ab22d0`。本轮补强 CI 待最终 head 运行后回填。


## 本轮最终 CI 回填（2026-11-27 / v0.3.266）

- 跨阶段 producer→userspace count/boot identity gate 的最终代码 head `8f0f4fadadd1465ae797ee92befd0d03e93d8d08`：GNSS receiver-time ROS runtime CI run `45922370399` 成功，Humble/Jammy 与 Jazzy/Noble 各 **262/262 passed，0 errors/failures/skipped**；ROS 2 package CI run `45922370423` 两个发行版 job 均 success。
- 日志仍有 rosdep `ament_python` key 解析 ERROR 提示，但后续依赖安装/构建及 pytest 全部成功；保留为非阻断环境提示，不称为零 warning。
- 代码/测试提交分别为 pipeline module `707da93178bc03e59c1e8498f51914aaa397a2aa` 与 cross-stage tests `8f0f4fadadd1465ae797ee92befd0d03e93d8d08`。最终 nav head 为本 TaskPlan 更新提交。
- CI 只证明 Ubuntu/ROS Humble+Jazzy 环境下 262 项 Python package tests 与 ROS package CI 通过；不证明 live collector、内核 hook、真实 ringbuf/queue/writer 丢失计数、目标 Orin/BSP 兼容、覆盖完整或物理时钟效果。
- 分支核对：nav 指向本轮 TaskPlan 更新；main 仍为 `0cb9bb430391cc6c6038ea42f5940d5a2378e6d6`，未修改。N1/N9 未验收，不合并 main。


## 本轮增量（2026-11-27 / v0.3.267）

- 新增 `linux_clock_adjustment_session.py`：定义 versioned event envelope v1，统一 capture_session_id、boot_id、producer_id、stream_id、stream_kind、CPU、sequence、CLOCK_MONOTONIC 时间戳与 payload；拒绝未知 schema、错误类型、零序号、payload 覆盖 envelope identity/order 字段，以及 stream_kind/event_type 不匹配。
- 固化 sequence scope 为 `(capture_session_id, boot_id, producer_id, stream_id, cpu)`；syscall 与 kernel-handler 使用独立 stream ID/sequence domain，不允许将过滤后的全局序列误解释为 producer 丢失。Envelope validator 输出可送入既有 reducer 的受控 legacy event 与独立 identity。
- 新增 capture lifecycle reducer，要求严格有序：created → producers_attached → running → stop_requested → producers_quiesced → ring_buffer_drained → consumer_queue_drained → writer_flushed → writer_closed → finalized；校验 session/boot identity 连续、CLOCK_MONOTONIC 不回退，以及 final snapshot 在 writer close 后且 queue/callback/pending syscall/pending handler/in-flight writer 全部为 0。
- 将 lifecycle audit 接入 unified offline capture report，作为第八个必需 gate；缺少 lifecycle transitions/final snapshot 时报告必须 partial。现有七个 producer/pipeline/count/boot/syscall/handler/join gates 保持独立。
- 新增 Navigation 50 文档、README 索引和合成测试，覆盖 envelope 类型/版本、伪造 payload 字段、stream-kind mismatch、恶意 unhashable 输入、lifecycle 顺序/身份/单调时间和最终 quiescence。
- 本轮仍为纯 Python 合同验证与离线 reducer；没有实现 live eBPF/tracepoint/fentry、ring-buffer consumer、worker queue、writer 或 session orchestration；没有运行内核 hook 或修改时钟。通用 Linux VM 的 live capture 验证仍待后续阶段；Orin/BSP/BTF 和 E5 时钟效果仍为硬件/目标环境 Gate。仅在 nav 分支推进，N1/N9 未验收，不合并 main。


## 本轮 CI 验证回填（2026-11-27 / v0.3.268）

- Capture envelope/lifecycle validator 最终测试 head `e58e3843e6c4bd21cfe498a9537b214e231d952d)：GNSS receiver-time ROS runtime CI run `45923174772` success；Humble/Jammy 与 Jazzy/Noble 各 **295/295 passed，0 errors/failures/skipped**。
- ROS 2 package CI run `45923174763`：Humble/Jammy、Jazzy/Noble 两个 job 均 success。
- 测试日志仍报告 rosdep `ament_python` key unresolved ERROR，但后续构建和 pytest 全部成功；这是已知非阻断环境提示，不能宣称无 warning。
- 代码提交：event envelope/lifecycle validator `4a0d4b83dd13cb753b085f182799faa67c92e15a`；validator tests `f1c2472ba72442add4fa0e29822f97df52a61cc0`；unified report lifecycle gate `5b8c450e96997e358cb13022a3a1ce37934253eb`；lifecycle gate tests `e58e3843e6c4bd21cfe498a9537b214e231d952d`。Navigation 50 文档 `acecec3dce0628ab3e0f57afa5d54e0ffe07c3e3`；README `675b215ef387032f3cfc7564cb2335e09eb05cfd`；本 TaskPlan 回填 commit 另计。
- CI 只证明 Ubuntu/ROS Humble+Jazzy 中 295 项 Python 测试和 ROS package CI 通过；没有证明 live collector、真实 ring buffer、writer durability、目标 Orin/BSP/BTF 或 E5 时钟效果。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.269）

- 复用现有只读内核能力盘点模块 `linux_kernel_trace_capabilities.py`（已有配置、BTF 文件可读性、tracefs mount、syscall tracepoint available_events/format/enable-state 盘点），补充读取 tracefs `available_filter_functions`，分别观察 Navigation 46 中 `do_clock_adjtime` 与 `do_adjtimex` 是否出现在 function-tracing inventory。
- 新增状态区分：listed / not_listed / unknown；tracefs inventory 不可读时不把 unknown 误报为 symbol absent。明确 available_filter_functions 可见性不证明 BTF FUNC 存在、fentry/fexit verifier 可接受、kprobe 注册成功、符号稳定性或 BPF 权限可用。
- 不执行 mount、write、trace event enable、kprobe_events 修改、BPF load/attach、audit/perf session，也不修改时钟。目标 Orin/BSP 仍需独立采集实际 kernel release/config/BTF/symbol report。
- 新增两项合成测试覆盖 handler symbol listed 与 inventory unavailable；新增 Navigation 51 文档并更新 Navigation README。代码提交：capability probe `dd3c15414ddb20e40d0ae812b332710ea6bc6602`；测试 `e31679af34b80523a34d11955697772cebcd91f6`；Navigation 51 `e6bbaea6c9fe511e8d9c01520182174a319fa8b3`；README `3d8a9718c87291e93c79b26c52114fe2479253ea`。
- 本轮测试 CI 尚待最终 head 结果回填。即使合成 CI 通过，也只证明 parser/fixture behavior，不代表真实内核符号、BTF 函数类型或 attachability。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮 CI 验证回填（2026-11-27 / v0.3.270）

- Kernel handler symbol inventory probe 最终测试 head `e31679af34b80523a34d11955697772cebcd91f6)：GNSS receiver-time ROS runtime CI run `45923836319` 成功，Humble/Jammy 与 Jazzy/Noble 各 **297/297 passed，0 errors/failures/skipped**。
- ROS 2 package CI run `45923836292`：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。
- 日志仍出现 rosdep key unresolved ERROR 提示，但后续构建和 pytest 成功；保留为非阻断环境提示，不宣称零 warning。
- CI 仅证明 Ubuntu/ROS Humble+Jazzy 中只读 inventory parser 的 synthetic fixture 测试与 ROS package 构建通过；没有采集真实 Orin/VM 的 available_filter_functions、没有解析目标 BTF FUNC、没有执行 fentry/kprobe attach，也没有启动 live collector 或修改时钟。
- 代码与测试提交：`dd3c15414ddb20e40d0ae812b332710ea6bc6602` / `e31679af34b80523a34d11955697772cebcd91f6`；Navigation 51 `e6bbaea6c9fe511e8d9c01520182174a319fa8b3`；README `3d8a9718c87291e93c79b26c52114fe2479253ea`。
- 下一步不是继续增加离线猜测：需在通用 Linux VM 执行只读 capability probe，保存 JSON 原始报告并审计实际 syscall tracepoint 和 handler symbol visibility；若缺少 VM 现场报告，应明确标记待用户/VM 执行。目标 Orin BSP 仍单独验证。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.271）

- 在只读内核能力探测器中新增 runtime policy/process security inventory：读取 `unprivileged_bpf_disabled`、`perf_event_paranoid`、`kptr_restrict`、securityfs lockdown active mode，以及当前探测进程 `/proc/self/status` 的 Uid/Gid/CapEff/CapBnd/NoNewPrivs/Seccomp/Seccomp_filters。
- 缺失或不可读的 policy 文件保持 not_found/permission_denied 等状态，不推断默认值；lockdown 仅在读取到 bracketed active mode 时报告。CapEff 与 seccomp 仅代表运行探测器的进程。
- 文档明确这些信息仅是 preflight evidence，不是 BPF attach authorization oracle；unprivileged_bpf_disabled 不代表特权进程能否加载特定 program，perf_event_paranoid 不是通用 BPF verdict；LSM、namespace、capabilities、seccomp、lockdown、BPF command/program/map 类型和 verifier 仍可能拒绝。
- 严格只读：不调用 bpf()/perf_event_open()，不提权、不修改 sysctl/lockdown/tracefs，不改系统时钟。新增 Navigation 52 和 README 索引。
- 新增两项合成测试，覆盖 policy/security 文件可读、lockdown active mode、CapEff/Seccomp 提取及文件缺失 fail-closed。代码提交：probe `45ea93204fcfc134a848dc549bd3acb800d8c755`；tests `baae42a3ef12a147e3390cc27f38472f72afc17f`；Navigation 52 `71620cf33018488570618879de8e02f9eb98d373`；README `f854dc9d54f871daaf5c970049960783e82e5ea7`。
- GNSS runtime CI run `45924642728`：Humble/Jammy 与 Jazzy/Noble 各 **299/299 passed，0 errors/failures/skipped**；ROS 2 package CI run `45924642739`：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。日志仍出现 rosdep unresolved ERROR 提示，但后续构建/pytest 成功，按非阻断环境提示记录。
- 该 CI 只证明通用 Ubuntu/ROS 容器中的 parser/fixture 合成测试及 package CI；没有真实 VM/Orin policy report，没有 BTF FUNC parse、BPF load/attach 或 live collector 结果。下一步应取得通用 Linux VM 的原始只读 JSON 报告，再基于实测决定 attach test；Orin BSP 仍独立 Gate。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.272）

- 在只读 kernel capability probe 中增加可选 vmlinux BTF FUNC inventory：当运行主机 PATH 中存在 `bpftool` 且指定 BTF 文件存在时，执行只读命令 `bpftool btf dump file <path> format raw`，最长等待 20 秒，检查 `do_clock_adjtime` 与 `do_adjtimex` 的 FUNC 记录。工具缺失、BTF 缺失、超时、执行错误、命令失败分别报告；失败时符号保持 unknown，不推断不存在。
- 明确 FUNC 记录存在仍不等于 FUNC_PROTO 参数图可用、fentry/fexit 可挂载、verifier 接受或权限允许；缺少 FUNC 也不排除 kprobe/其他替代路径。对 arbitrary rootfs，bpftool 来自运行主机 PATH，因此必须在目标 VM 本机运行才是对应运行时证据。
- 新增三项合成测试覆盖 FUNC record present/absent、bpftool missing、命令失败 fail-closed；新增 Navigation 53 并更新 Navigation README。代码提交：probe `71c1d119842a0a559f7b4b0b46eaff45bca9ee9d`；tests `308a9635c7fac7649f7439397553ae1ac1271721`；Navigation 53 `59de64d3a038a29483540b8625e0af1b5fb79b7a`；README `17c08b93ffe3c024304ff5f8ed8b1df0909ffdaf`。
- GNSS runtime CI run `45925251702`：Humble/Jammy 与 Jazzy/Noble 各 **302/302 passed，0 errors/failures/skipped**。ROS 2 package CI run `45925251650`：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。日志仍出现 rosdep unresolved ERROR 提示，后续构建与 pytest 成功；继续作为非阻断环境提示披露。
- 本轮 CI 只验证 bpftool 输出解析和错误路径的 synthetic fixtures；CI 未实际依赖 bpftool、未检查真实内核 BTF、未执行 BPF load/attach，也未取得通用 VM 或 Orin BSP 报告。下一步仍需在通用 Linux VM 本机运行只读 probe，并保留完整 JSON、kernel release、BTF 与 bpftool 版本/来源；之后再审查 FUNC_PROTO 参数图。Orin BSP 独立验证。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.273）

- 修正 Navigation 53 的 BTF 检查：不再解析易受格式/缩进影响的 raw 文本正则，改用上游 bpftool 支持的 JSON 输出 `bpftool -j btf dump file <path>`。上游 bpftool JSON 对每个 BTF type 提供 `id/kind/name`，FUNC 提供 `type_id/linkage`，FUNC_PROTO 提供 `ret_type_id/vlen/params[{name,type_id}]`；源码证据见 bpftool 的 `dump_btf_type` 与 `dump_btf_raw` 实现（https://kernel.googlesource.com/pub/scm/linux/kernel/git/mricon/linux/+/refs/heads/b4/docs-pgp-guide/tools/bpf/bpftool/btf.c）。
- 新增 FUNC → FUNC_PROTO 关联和返回/参数 type ID 引用完整性检查；有限深度解析 TYPEDEF、CONST、VOLATILE、RESTRICT、TYPE_TAG、PTR 类型链。区分 `prototype_resolved`、`prototype_incomplete`、`invalid_func_proto_reference`、`func_record_absent`、重复 FUNC 等情况；无效 JSON、命令失败等仍保持 unknown/fail-closed。
- 测试覆盖结构化 JSON、返回值与参数类型、typedef/pointer 链、缺失 FUNC_PROTO、缺失参数 type ID、bpftool 缺失、命令失败及无效 JSON。代码提交：`60492f0d7741c2a5032a36e2b474e3eabf74e840`；测试提交：`81370f6f1e4a8c8027359168d336c7cb1a6c4e14`；文档提交：`650c90e5398f9e3bf60277b736f892765534741c`。
- 上游结构化输出证据：bpftool JSON 输出字段定义（FUNC/FUNC_PROTO）及顶层 `types` 数组实现，参见 bpftool 源码；该来源证明工具输出结构，不证明任何目标 Linux 内核实际含有目标 handler BTF。
- 本轮尚未取得真实 Linux VM 的 BTF JSON，也未在 Orin BSP 上运行；CI 只验证 parser 和 synthetic fixtures。下一步在收集 VM JSON 后审查两个 handler 的实际参数类型与调用语义，再决定是否构造 fentry 程序；不因 prototype_resolved 自动宣告可 attach。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.274）

- 结构化 BTF FUNC_PROTO 解析完成 CI 验证：GNSS runtime run `45926365951`，Humble/Jammy 与 Jazzy/Noble 各 **304/304 passed，0 errors/failures/skipped**；ROS 2 package run `45926365962`，两个发行版 job 均 success。
- 过程记录：先提交实现的中间提交 `60492f0d7741c2a5032a36e2b474e3eabf74e840` 触发旧测试夹具与新 JSON parser 不匹配，GNSS runtime run `45926346707` 的 Humble job 失败（301 passed / 1 failed，原测试仍提供 raw 文本而实现已改为 JSON）；随后提交同步更新 JSON fixtures 与新增异常测试 `81370f6f1e4a8c8027359168d336c7cb1a6c4e14`，最新 CI 全绿。该失败属于提交间测试未同步，不是忽略的持续失败。
- CI 日志仍出现 rosdep unresolved ERROR 提示，但依赖构建和测试流程结束成功；继续作为非阻断环境提示记录。
- 当前 nav HEAD：`55b86da770688a0413f646ebd40d390acdcaa8e2`；main HEAD：`0cb9bb430391cc6c6038ea42f5940d5a2378e6d6`，main 未修改。当前阶段仍没有真实 VM 的 BTF JSON / bpftool 版本与内核 release，也没有 fentry/kprobe attach 证据；不能据此选定最终采集 hook。下一步收集目标 Linux VM 的完整只读 JSON，再做函数参数语义对照。Orin BSP 需独立验证。


## 本轮增量（2026-11-27 / v0.3.275）

- 为真实 VM 取证报告补齐来源与 artifact identity：报告升级为 `schema_version=2`，显式标记 `collection_mode=live_host|rootfs_fixture`；rootfs fixture 下不再把执行探测器的宿主 uname 误写为目标 kernel release/machine/system，未显式传入 `--kernel-release` 时目标 release 保持 unknown，且不猜测读取 `/boot/config-None`。
- 记录目标 boot_id、CLOCK_MONOTONIC/CLOCK_REALTIME 采集时钟名称、collector_host 与 target kernel 分离字段；对可读 vmlinux BTF 计算 SHA-256 和文件大小；记录 bpftool version 命令状态/输出。哈希只用于 BTF 字节身份核对，不代表 BTF 语义有效或可挂载。
- 新增 Navigation 54：`doc/Navigation/54_kernel_probe_provenance_and_btf_identity.md`；增加 fixture/collector metadata 分离及 BTF SHA-256 合成测试。代码提交 `03293a1405ff12055460843ecadbe5d24ce1a40a`；测试提交 `4293b149626fe100ff5e31c2697aa19163117916`；文档提交 `9198bf080efb43c16df01dea948f819ae78166d1`；Navigation README `bea89cc172c9bc6313f4892eaaaa897901054d9d`。
- 最新 CI 正在运行：GNSS runtime run `45926586710`；ROS 2 package run `45926586674`。提交时两者尚未完成，本台账不预先宣告通过；此前结构化 BTF parser 最新已完成 CI：run `45926365951` 的两平台各 304/304 passed，run `45926365962` 两平台均 success。
- 下一步：等待当前 CI 结果；随后在通用 Linux VM 本机执行只读探测并提交 JSON 报告（至少保留 kernel release、boot_id、BTF SHA-256、bpftool version、两个 handler FUNC/FUNC_PROTO 及参数类型）。不要用 rootfs fixture 的 collector_host 元数据替代目标 VM。真实 attach 仍是单独 Gate；不执行任何改时钟 syscall。Orin BSP 单独复验。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮 CI 回填（2026-11-27 / v0.3.276）

- Navigation 54 / probe provenance 变更 CI 已完成：GNSS runtime run `45926586710`，Humble/Jammy 与 Jazzy/Noble 各 **306/306 passed，0 errors/failures/skipped**；ROS 2 package run `45926586674`，两个 job 均 success。
- CI 日志仍有 rosdep unresolved ERROR 提示，但两个平台的 colcon build/test 均成功，pytest 结果完整；此提示继续保留为非阻断环境告警，不将其描述为零告警。
- 当前 nav HEAD：`919cf4ce9ab5c7c62dd84474ac545e5cee2d1fca`；main HEAD：`0cb9bb430391cc6c6038ea42f5940d5a2378e6d6`。main 未修改。


## 本轮操作手册补充（2026-11-27 / v0.3.277）

- Navigation 54 增加通用 Linux VM 的实际采集命令，默认直接检查 live host，输出到 `$HOME/kernel-trace-capabilities.json`；无需 sudo，不要求修改 sysctl、mount tracefs、开启 tracepoint 或触发时钟调整。观察项因权限不可读时保留 unavailable 状态，不为完整性而提权。
- 用户侧待执行命令：
  ```bash
  python3 src/robodog_gnss_time/robodog_gnss_time/linux_kernel_trace_capabilities.py \
    --output "$HOME/kernel-trace-capabilities.json"
  ```
- 待回传 JSON 后才能进入目标函数参数语义审核；目前仍未获得用户 VM 实际报告，未做任何 BPF attach。Orin BSP 必须独立采集。


## 本轮源码语义审计（2026-11-27 / v0.3.278）

- 新增 Navigation 55：`doc/Navigation/55_linux_clock_adjustment_handler_call_path_semantics.md`，对两个内部 handler 的语义作出区分：`do_clock_adjtime(clockid_t, struct __kernel_timex *)` 是 `clock_adjtime` 完成 copy-in 后的 clock dispatch 层；只有解析到 realtime clock callback 时才进入 `do_adjtimex`。直接 `adjtimex` syscall 则 copy-in 后直接调用 `do_adjtimex`，不经过 `do_clock_adjtime`。compat `clock_adjtime32` 也会转换后调用 dispatch handler。
- 由调用关系确定采集要求：handler 事件保留 handler kind、clockid（适用于 dispatch handler）、PID/TGID、invocation identity、单调时间和 syscall identity；不能假设所有 `do_clock_adjtime` 都会进入 `do_adjtimex`，也不能假设每个 `do_adjtimex` 都有 `clock_adjtime` 父 syscall。handler exit return 不证明 syscall copy-back 成功；syscall exit 才包含最终 syscall return，但仍不证明实际时钟/PHC 效果。
- 该审计进一步明确 fentry/fexit 只能在目标 VM 的 BTF FUNC/FUNC_PROTO 和最小 attach 测试通过后选择；kprobe/kretprobe 同样需目标内核注册验证。当前仍未取得通用 Linux VM 的 live probe JSON，未做 BPF load/attach，未运行会改变系统时钟的 syscall；本轮仅上游源码链路审计和文档更新。Orin BSP 必须单独验证。
- 文档与索引提交：Navigation 55 `3580b85880d0ea205c9918e745091bc2123d2e17`；Navigation README 后续提交记录在本 TaskPlan 更新提交中。
- 本轮未新增代码或测试，未触发新的 CI；此前 v0.3.276 CI 结果仅适用于 Navigation 54 对应代码，不可当作本轮源码文档验证。当前 nav 分支推进，N1/N9 未验收，不合并 main。
- 下一步：继续核验 `adjtimex` / `clock_adjtime` syscall tracepoint 的 ABI/架构覆盖与 compat syscall 编号；同时检查现有 handler reducer 对多层嵌套、同一任务并发上下文和 handler invocation cookie 的表达能力。VM live report 仍是 attach 选型前置 Gate。


## 本轮现场探测器异常修复（2026-11-27 / v0.3.279）

- 用户在 Ubuntu 24.04 / Python 3.12 VM 执行 Navigation 54 只读命令时，Path.is_dir() 对 /sys/kernel/debug/tracing 抛出 PermissionError: [Errno 13]，导致 CLI 在写出 JSON 前退出。该问题是探测器异常处理缺陷，不是要求用户提权的系统配置错误。
- 修复 linux_kernel_trace_capabilities.py：tracefs/debugfs 目录状态改为显式 Path.stat() 并分别记录 present、not_found、permission_denied、stat_error、not_directory；不可访问目录不再使整个能力盘点崩溃。其余 tracefs 文件读取仍由 _read_text() 单独记录权限/读取状态，未改变任何系统设置。
- 新增回归测试 test_tracefs_probe_reports_permission_denied_directory_without_crashing，模拟 tracefs 目录 stat 权限拒绝，验证探测结果保持 directory_status=permission_denied，事件可用性为 unknown，clock_adjtime pair 为 unknown，而不是抛异常。
- 代码提交：f6076fdd3ba1a0a4e540e2ec8cd7eeee6807e004；回归测试提交：85cd27fef543af8f3639b5471f8b9a6d24edaf32。
- GNSS runtime CI run 45927787244：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。ROS 2 package CI run 45927787262：Humble/Jammy 与 Jazzy/Noble 两个 job 均 success。该结果证明仓库 CI 测试通过，不等于目标 VM 的真实能力报告已生成。
- 下一步：请用户从更新后的 nav 分支同步代码后，重新运行只读命令并提交 JSON。若 tracefs 权限仍不足，预期报告正常生成且该项标记 permission_denied；不需要 sudo。之后再根据 JSON 分析 BTF、handler symbol、syscall tracepoint、BPF policy 和进程安全上下文。禁止为获得更高权限而修改系统策略或挂载 tracefs。
- 仍未取得 live host report；没有执行 BPF load/attach，也没有执行会修改系统时钟的 syscall。Orin BSP 证据仍未完成。N1/N9 未验收，所有变更仅在 nav。


## 本轮增量（2026-11-27 / v0.3.280）

- 继续审查 Navigation 54–55 的 syscall tracepoint ABI 覆盖，发现原探测器仅枚举 `clock_adjtime` / `adjtimex` 实现名，未覆盖 Linux 32-bit legacy time ABI 的独立 syscall 实现名。
- 依据 Linux v6.12 源码族的 x86 i386 syscall table、ARM syscall table 与 `SYSCALL_DEFINE` 实现，区分 `clock_adjtime`、`clock_adjtime32`、`adjtimex`、`adjtimex_time32` 四组实现名。i386 `clock_adjtime64` syscall-table alias 映射到 `sys_clock_adjtime`，因此其 tracepoint 实现名为 `clock_adjtime`，不是机械地新增 `clock_adjtime64`。syscall number 仅作为架构/ABI 证据，不硬编码进通用 collector。
- capability probe 新增 `sys_enter/exit_clock_adjtime32` 与 `sys_enter/exit_adjtimex_time32` 事件检查及独立 pair status；合成测试覆盖 time32 事件 pair 可见性。更新 Navigation 56 与 GNSS package README。
- 提交：probe `dc749fd3e20d4c6a81993bbd1082d2e994eba596`；tests `1846d94de89785e9fc8fae80bc88e66ed727890b`；Navigation 56 `863115947a8f49c0aafc91ebfdeb6b4f53f615f4`；README 提交见本轮后续提交。
- 验证边界：本轮依据上游源码做静态 ABI/实现名审计，新增测试为 synthetic tracefs fixture；尚未取得 VM 的 live `available_events` 与 syscall ABI 报告。x86-64 VM 是否启用 IA32 emulation、实际 compat tracepoints 是否出现，必须由目标 kernel config、syscall table 与 live tracefs 共同确认；Orin/AArch64 仍需独立验证。未启用任何 tracepoint、未加载 BPF、未执行时钟调整 syscall。
- 下一步：检查并测试 handler reducer 对 `clock_adjtime32` / `adjtimex_time32` 入口/出口事件的规范化与父子调用关系；同时等待用户从最新 nav 分支重新运行只读能力探测器并提交 JSON。N1/N9 未验收，继续仅在 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.281）

- 检查 Navigation 46 kernel-handler reducer 的状态键，发现原实现对同一 `(boot_id, pid_tgid, handler)` 只保留一个 pending entry；同一线程同一 handler 嵌套时会把外层 entry 误判为 duplicate 并覆盖，导致外层/内层调用关系丢失。
- 将 pending state 改为 per-boot/per-thread/per-handler LIFO stack；同一 key 的重复 entry 记录为 `nested_handler_entries`，handler exit 配对最近一次 entry，外层 invocation 保留在 stack 中。容量限制改按 active invocation 数计算。pair 输出显式记录 `pairing_method=lifo_same_thread_handler_stack`，报告声明未使用 invocation cookie。
- 新增测试覆盖单次嵌套（inner 配对、outer 未配对时明确保留）和完整双层嵌套的 LIFO 配对顺序；更新 Navigation 46 文档，明确 LIFO 是同线程嵌套假设，不是 call-stack proof。若 inner exit 丢失，后续 exit 仍可能被 LIFO 分配给最近 entry，因此未来 capture producer 应提供稳定 invocation cookie/depth。
- 提交：reducer `1f7813d2af87eccde1f77a778871f1d34a89b831`；tests `259096378dba29201f93722c3f224147fb499e4a`；Navigation 46 `4fd1d782e9c3811eb09b4837209109f15d5e1a3c`。
- 验证状态：对应 GNSS Runtime CI 与 ROS 2 Package CI 正在运行，尚未据此宣告通过。未启动真实 kernel hook，未加载 BPF，未修改系统时钟；该 reducer 仍只对合成/未来采集事件工作。VM live capability JSON 仍待用户从最新 nav 分支生成。
- 下一步：等待本轮 CI；审计 syscall reducer 与 handler joiner 对四种实现名的兼容映射（`clock_adjtime`/`clock_adjtime32` → `do_clock_adjtime`，`adjtimex`/`adjtimex_time32` → `do_adjtimex`），再决定是否需要 invocation cookie schema 扩展。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮增量（2026-11-27 / v0.3.282）

- 将 kernel-handler reducer 输出 schema 升级到 v2，显式暴露 `pairing_policy=lifo_same_thread_handler_stack_without_invocation_cookie`；每个 pair 增加 `pairing_method`。新增 `nested_handler_entries` 计数，保留旧 `duplicate_handler_entries` 字段以兼容既有消费者，但不再将无法区分的重复 entry 误判为已确认 duplicate。
- pending 容量按活动 invocation 数计算，而不是按不同 task/handler key 数计算；handler exit 从同一 boot/thread/handler stack 顶部弹出，跨 CPU 迁移仍以 pid_tgid 与单调事件顺序关联。
- 更新 Navigation 46，明确 LIFO 是无 cookie 情况下的嵌套假设：如果内层 exit 丢失，LIFO 可能将后续 exit 配给最近的 pending entry，不能代替 producer-side invocation cookie/depth。该风险作为后续 capture producer Gate 保留。
- 提交：reducer schema v2 `f85d3c923ffce21fdb93dfaceb42aa2d4ceb1d52`；schema test `ef5beb42a0ccf856f0871ff3ce1aff4b4859722d`；Navigation 46 `1140fdfcd1623a5c6b67870bcac2239c73f92ace`。
- 当前 CI 尚待最终 head 结果；合成测试尚未由本轮最终 head 确认。没有真实内核 hook、BPF attach、系统时钟修改或硬件验证。
- 下一步：CI 完成后检查全量回归；然后验证 outer syscall reducer/joiner 的 compat 映射与嵌套区间行为，并继续等待 VM live capability JSON。N1/N9 未验收，仅 nav 分支推进，不合并 main。


## 本轮 CI 故障定位与夹具修正（2026-11-27 / v0.3.283）

- 新增 compat syscall tracepoint 事件名后，GNSS Runtime CI 的两个发行版 job 暴露测试夹具不完整：fixture 的 `available_events` 已列出四个 compat entry/exit 事件，但未为它们创建对应 `format` 文件；探测器按设计返回 `format_unreadable`，测试却期待 `available`。因此失败是 synthetic fixture 漏项，不是 Linux runtime、权限或新事件解析逻辑故障。
- 失败记录：GNSS runtime run `45928749749`（head `1846d94...`）与 `45928781382`（head `88a8bb4...`）两平台均出现同一断言；ROS 2 package CI 对应 run 均成功。失败日志为 `AssertionError: assert 'format_unreadable' == 'available'`，307 tests 中 306 passed / 1 failed。
- 修复测试夹具：为 `sys_enter/exit_clock_adjtime32` 与 `sys_enter/exit_adjtimex_time32` 创建对应 format 文件。提交 `d9044bc1026906a5c393fe0170e9c559bff3be73`。随后将 nested counter 的递增移动到容量检查之后，确保只计入实际接受的嵌套 entry，提交 `831711a49beaab97f745f9dc2f77e1b7c75b4984`。
- 修复后 CI 仍在运行；不得将早期失败忽略，也不得将后续运行中状态写成通过。等待最新 nav HEAD 对应的 GNSS Runtime 与 ROS 2 Package 两套 CI 最终结果。
- 当前变更仅在 nav；main HEAD 未触碰。未执行 tracepoint enable、BPF load/attach 或时钟调整 syscall。VM live capability JSON 仍待用户同步最新 nav 后运行采集器获得。


## 本轮增量（2026-11-27 / v0.3.284）

- 深审 Navigation 47 joiner 与 Navigation 55 调用路径语义后，发现 joiner 原先隐含一对一假设：每个 syscall 只能拥有一个 handler interval；这与 `clock_adjtime` 的源码调用路径不符。clock dispatch handler `do_clock_adjtime` 在特定 clock callback 路径下还可能调用 `do_adjtimex`，而直接 `adjtimex` syscall 则直接进入 `do_adjtimex`。
- 修正 syscall→handler 允许关系：`clock_adjtime`/`clock_adjtime32` 可包含 `do_clock_adjtime` 与条件性的嵌套 `do_adjtimex`；`adjtimex`/`adjtimex_time32` 只映射 `do_adjtimex`。每个 handler interval 仍选择唯一最窄的完整包含 syscall interval；相同宽度候选仍 fail-closed。一个 syscall 可关联多个 handler interval，不再错误地产生 `multiple_handlers_for_one_syscall`。
- Joiner 输出 schema 升级 v2，新增关系分类：`syscall_dispatch_handler`、`nested_clock_callback_handler`、`direct_syscall_handler`。copy-back EFAULT 推断只对 pinned wrapper 对应的顶层 handler 开启；`clock_adjtime*` 内部嵌套的 `do_adjtimex` 不会重复被标记为 copy-back 证据。
- 新增/调整 synthetic tests：clock_adjtime 同时关联 dispatch handler 与 nested do_adjtimex；直接 adjtimex 关联 do_adjtimex；clock_adjtime 不要求一定观测到 nested callback；删除旧的一对一冲突假设测试。代码提交 joiner `f38cfbc3a55fcdf4d4785348c989361db3e74962`，测试提交 `db71acd9ad7c2e5f52175ab5d5625b9e6c0322d0`，替换测试与 Navigation 47 文档提交见本节更新历史。
- 验证边界：代码已推送，CI 尚未完成；synthetic tests 只验证 reducer/joiner 的逻辑关系，不证明特定目标 kernel 的 callback 路径。interval containment 仍不是 call-stack proof；同线程信号处理器中的嵌套 syscall 可能需要 invocation cookie/parent context 消歧。未加载 BPF、未启用 tracepoint、未修改时钟。
- 下一步：检查 joiner 对同一 handler 的嵌套 interval 和同线程嵌套 syscall 的歧义策略；随后检查 outer syscall reducer 目前的 duplicate-entry overwrite 是否同样需要 LIFO stack，以免信号处理器嵌套同名 syscall 时丢失外层 entry。等待 GNSS Runtime CI 最终结果，VM live capability JSON 仍待用户提供。仅 nav 分支，不合并 main。


## 本轮增量（2026-11-27 / v0.3.285）

- 继续审计 outer syscall reducer，发现其与此前修复前的 kernel-handler reducer 存在相同缺陷：相同 `(boot_id, pid_tgid, syscall)` 在未返回时再次 entry 会覆盖外层 invocation。Linux 同一线程可能在被信号打断后由 signal handler 再次发起同名 syscall，因此不能把同 key 第二次 entry 直接视为重复采集。
- 将 syscall pending state 改为 per-key LIFO stack；exit 消费最近一次 entry，外层 invocation 保留。新增 `nested_syscall_entries`，活动 invocation 数参与 max_pending 容量限制，输出 schema v2 并声明 `pairing_policy=lifo_same_thread_syscall_stack_without_invocation_cookie`。保留 `inflight_overwrite` 兼容计数，但新策略不再用它分类合法嵌套。
- 新增 synthetic tests：完整双层嵌套按 LIFO 配对；缺少内层 exit 时只配对最近 entry，并把外层 entry 保留为 unpaired。更新 Navigation 44 契约文档。
- 提交：joiner one-to-many `f38cfbc3a55fcdf4d4785348c989361db3e74962`；joiner tests `db71acd9ad7c2e5f52175ab5d5625b9e6c0322d0`；Navigation 47 `3322b154db6945e929e1bc842e5bfd7c4055f6c0`；syscall reducer `34c32f16f850b54b81612147c866373a7abbf210`；syscall tests `bd5056cbebf55edb6aa05d1f73697f3e448a82e3`；Navigation 44 文档 `7415790bcdaa0629b429f92455d2aee27e040256`。
- 验证边界：CI 尚未完成；仅 synthetic reducer/joiner tests 设计验证，不能证明 kernel capture ordering 或跨 CPU 迁移时事件交付顺序。LIFO 无 invocation cookie 时仍不是严格 ancestry proof；若 producer 有丢失/乱序，可能将 exit 分配给最近 pending entry，因此必须在后续 producer contract 中引入 invocation identity 或明确失配/丢失信号。未启用 tracing/BPF，未改变系统时钟。
- 下一步：审查 reducer 在跨 CPU 迁移时如何定义 per-CPU sequence 与同线程事件总序；完善 producer sequence/cookie/drop/drain contract。检查 joiner 同一 handler 嵌套及同线程 nested syscall 的 interval ambiguity。CI 最终结果与 VM live capability JSON 仍是后续 Gate。仅 nav 分支，不合并 main。


## 本轮 CI 回归结果与后续限制（2026-11-27 / v0.3.286）

- 确认上一轮 compat tracepoint 修复最终 CI：GNSS Runtime run `45928975034`（head `831711a...`）success；ROS 2 Package run `45928975043` success。
- one-to-many joiner 早期提交 `f38cfbc...` 与测试替换前的 `db71acd...` 对应 GNSS Runtime CI 失败，根因是旧测试 `test_multiple_handlers_cannot_claim_one_syscall` 仍断言一对一所有权。该测试已替换为 `test_one_syscall_can_have_multiple_handler_observations`，提交 `7d7d682993a213e25914b522e0c32063e8b8233d`；该提交的 GNSS Runtime 与 ROS 2 Package 两项 CI 均 success（run `45929373001` / `45929373003`）。
- syscall LIFO reducer 提交 `34c32f16...`：ROS 2 Package CI run `45929459562` success；GNSS Runtime run `45929459560` failure，失败来自同一分支此前遗留的旧 joiner 测试断言，并非 syscall reducer 测试失败。最终包含 joiner 测试替换 + syscall LIFO reducer + tests 的 head `bd5056cbebf55edb6aa05d1f73697f3e448a82e3` 已获得 GNSS Runtime run `45929462353` success 与 ROS 2 Package run `45929462345` success。
- 当前 nav HEAD 在本 TaskPlan 更新前为 `bd5056cb...`；本轮文档提交后以远端 branch ref 为准。上述 CI 只覆盖对应提交，不代表 live kernel trace capture、BPF attach、Orin BSP 或真实 clock/PHC 效果已验证。
- 下一步：继续明确 producer 对同线程跨 CPU 迁移事件排序的保证；per-CPU sequence 不能单独证明跨 CPU 全序，LIFO 无 invocation cookie 仍属启发式。然后定义 producer-side invocation cookie、drop counter、stop/drain/final snapshot 的统一 envelope。VM live capability JSON 仍未取得，用户需从最新 nav 拉取后运行只读探测器。N1/N9 未验收，仅 nav 分支，不合并 main。


## 本轮 producer-side identity 设计（2026-11-27 / v0.3.287）

- 新增 Navigation 57：定义 syscall invocation ID、handler invocation ID、parent syscall invocation ID、task lifetime discriminator、固定深度 context stack、跨 CPU ordering、drop counter 与 stop/detach/final-snapshot/drain 的生产端合同。
- 关键约束：per-CPU sequence 只用于各 CPU stream gap 检查，不能建立跨 CPU 全序；时间戳只用于 duration/sanity，不作为 invocation identity；handler parent 必须由 producer 在执行现场从 active syscall context 取得，不能由 userspace 通过时间区间猜测。
- 对 task lifetime discriminator 暂不指定未经目标 BTF/Verifier 验证的 task_struct 字段；候选是经验证的 task start-time 或 producer task-lifecycle generation。固定深度 stack overflow 必须 fail closed，不得覆盖外层上下文。正式 schema-v3 reducer 应按 invocation ID 配对，schema-v2 LIFO 仅保留为 synthetic/legacy compatibility。
- 更新 Navigation 42 的 capture design 与 README 索引；新增文档提交 Navigation 57 `404ba7e6d39acc6c127724bb3569f22db4bebe0f`，Navigation 42 `39e50a886eff635d3108ea3b45a7e4af9a0230bf`，索引提交见本节更新历史。
- CI：包含 joiner one-to-many、syscall LIFO、测试替换的 head `bd5056cbebf55edb6aa05d1f73697f3e448a82e3` 已获得 GNSS Runtime success（run `45929462353`）和 ROS 2 Package success（run `45929462345`）。本轮仅新增设计文档/索引/TaskPlan，不新增运行时代码。
- 下一步：把 schema-v3 envelope 与现有 session/pipeline accounting contracts 对照，明确哪些字段可进入 session manifest、哪些必须随每个 event 携带；评估 BPF map 中 bounded syscall context stack 的可实现性及 task-exit cleanup 的失效模式。等待用户 VM live capability JSON；Orin BSP 独立 Gate。N1/N9 未验收，仅 nav 分支，不合并 main。


## 本轮 envelope/pipeline 对齐审计（2026-11-27 / v0.3.288）

- 对照 Navigation 48–50 与 Navigation 57，发现当前 capture envelope validator 仍是 schema v1：仅包含 capture_session_id、boot_id、producer_id、stream_id、stream_kind、cpu、sequence、monotonic_ns 与 payload；尚不承载 task_instance_id、event_id、invocation_id 或 parent_syscall_invocation_id。
- 因此 schema-v2 invocation identity 目前仍是设计合同，不得声称现有 session/pipeline 已具备严格 invocation pairing。已在 Navigation 50 新增 schema-v2 规划段，并在 Navigation 57 明确 schema-v1 的限制及 reducer migration 前置条件。
- 提交：Navigation 50 `ceabe4b818d9ab7bf3852a1be2224741833fe77c`；Navigation 57 `8868d23c4311bfba667ac1525ced0b30aceed524`。
- 后续实现顺序固定为：先扩展 session envelope validator 与 schema-v2 tests；再升级 syscall/handler reducers 到 invocation-ID pairing；再升级 joiner 按 parent_syscall_invocation_id 精确关联；最后更新 unified pipeline report，确保 legacy schema-v1 输入仍显式标记 legacy/LIFO，而不是伪造 ID。
- CI 基线：包含 joiner one-to-many 与 syscall LIFO reducer 的提交 `bd5056cbebf55edb6aa05d1f73697f3e448a82e3` 已通过 GNSS Runtime 与 ROS 2 Package CI。文档更新不触发运行时代码验证。无 live collector/BPF/实机效果证据。


## 本轮 task-local context 存储可行性审计（2026-11-27 / v0.3.289）

- 对 Linux v6.12 源码进行 task storage 审计：`BPF_MAP_TYPE_TASK_STORAGE` 的数据绑定在 task 对象生命周期，`free_task()` 在释放 task_struct 前调用 `bpf_task_storage_free()`；因此它可避免单纯以可复用 pid_tgid 为 key 时的旧状态被新任务继承。
- 同时发现关键限制：v6.12 `task_storage_map_ops.map_get_next_key` 指向 `notsupp_get_next_key`，返回 `-ENOTSUPP`，用户态不能用普通 map iteration 枚举所有 task-local storage。因此不能仅凭 task storage 自动释放就声称 final pending syscall 数为 0。需要 producer-wide active counters，并在 task exit/lifecycle hook 对未完成 invocation 计数；无法读取或 reconcile 时必须 partial。
- `bpf_task_storage_get` 在 v6.12 tracing helper dispatcher 中注册；外部 helper reference 列出 KPROBE、TRACEPOINT、RAW_TRACEPOINT、TRACING 等程序类型支持，但具体 attach/program type、helper 参数约束和 verifier 仍须目标 kernel 实测。此项不是通用 capability probe 已验证能力。
- 更新 Navigation 57，新增 task-local storage 方案、自动生命周期清理、不可枚举限制、task-exit accounting 需求与 v6.12 源码引用。提交 `3d28b3013a42a2df72de707e7ca8483ef8598ecb`。
- 设计结论：task storage 是值得优先验证的候选，不是已选型。后续对比 bounded hash + task-lifetime token；重点验证 helper availability、task exit hook 顺序、固定栈内存上限、producer active counters 与最终 quiescence reconciliation。当前不实现 BPF producer，不做 attach。
- 本轮只更新设计文档；最近代码基线 `bd5056cb...` 的 GNSS Runtime 与 ROS 2 Package CI 均 success。VM live capability JSON 仍未提供，Orin/BSP 未验证。仅 nav 分支，不合并 main。


## 本轮 VM live capability report 验收（2026-11-27 / v0.3.290）

- 收到用户上传的 `kernel-trace-capabilities.json`，确认 `collection_mode=live_host`，环境为 Linux `7.0.0-44-generic` / x86_64；这只是本次采集进程所在主机的观察，不代表 Orin。
- BTF 可读，大小 7,134,362 bytes，SHA-256 `b46a7adb3d4d3738fce0038feb494055ca43ed398cad4148c52954d3e68e7825`。bpftool 7.7.0 / libbpf 1.7。
- BTF FUNC/FUNC_PROTO 参数链已解析：`do_clock_adjtime(const clockid_t which_clock, struct __kernel_timex *ktx) -> int`；`do_adjtimex(struct __kernel_timex *txc) -> int`。两者 BTF linkage 均为 static。此证据只证明 BTF 记录与原型存在，不证明 fentry/fexit 可 attach。
- 内核配置观测到 CONFIG_BPF、BPF_SYSCALL、BPF_EVENTS、DEBUG_INFO_BTF、FTRACE、FTRACE_SYSCALLS、KPROBE_EVENTS、PERF_EVENTS、TRACEPOINTS 等均为 y。
- tracefs 已挂载在 `/sys/kernel/tracing`，但 `available_events` 与 event format 读取均 permission_denied；所有 syscall tracepoint pair 状态为 unknown，不能判定不存在或可用。function tracing symbol inventory 也 permission_denied。
- runtime policy：Lockdown none；当前进程 CapEff 全零；`perf_event_paranoid=4`、`unprivileged_bpf_disabled=2`、`kptr_restrict=1`。因此不应预期无特权 BPF load 可直接成功，但本轮没有执行 BPF syscall，不能写成已实测 load denied。
- 已新增 Navigation 58 记录上述证据和严格验收边界，提交 `4e6e6c75c5a08d9067c68a1b4e0fd0872522c452`。无 sudo、无 sysctl 修改、无 tracefs mount/enable、无 BPF load/attach、无时钟修改。
- 方案决策：当前环境 BTF introspection 可用于下一阶段设计；fentry/fexit 暂保留候选，static linkage 与函数符号不可读使 attachability 未证实；syscall tracepoint fallback 因 tracefs permission denied 仍未知。不能在现有证据下选定任何运行时采集路线。
- 下一步：优先完善纯离线 schema-v2 event envelope 与 invocation-ID reducers；同时准备一份最小权限、只读的补充探测步骤，待用户明确授权后再决定是否用具备适当权限的上下文读取 tracefs/function tracing inventory。Orin 必须独立采集，不得以该 VM 报告代替。仅 nav 分支，不合并 main。


## 本轮 schema-v2 invocation identity 实现（2026-11-27 / v0.3.291）

- 将 `linux_clock_adjustment_session.py` 的 envelope validator 从仅支持 schema v1 扩展为兼容 v1 + v2；v1 保持 legacy，不伪造 invocation ID。v2 必须携带 `task_instance_id`、`event_id`、`invocation_id`；handler stream 还必须声明 `parent_context_status`，matched 必须提供 parent syscall invocation ID，unavailable/stack_overflow/no_active_context 不得提供 parent ID。syscall stream 禁止携带 handler parent 字段。
- 新增 `linux_clock_adjustment_invocation_reducer.py`，以 (session, boot, producer, stream, task lifetime, invocation ID) 精确配对；不依赖 CPU sequence 或用户态 arrival order，支持 entry/exit 跨 CPU。对 duplicate event ID、重复 entry/exit、unmatched side、subject/PID 不一致、handler parent identity mismatch、entry/exit 时间逆序 fail-closed。
- 新增 session validator schema-v2 tests 与 invocation reducer tests，覆盖跨 CPU 迁移、逆序到达、同线程不同 invocation 嵌套、重复 event ID/entry、缺失 exit、时间逆序、handler parent mismatch、schema-v1 不自动升级等。
- 提交：validator `8bfb54d095b56c300e582ffe435a032f6c5b0b46`；类型检查 hardening `b6ef9a75e2eeb1665efd7ae6ffb8eda7b5fd230b`；validator tests `7194863dc6ff96db3c693c3eb92f875ebc7c709d`；invocation reducer `7ebc377046e79a989da546529019d64b0e9516f7`；reducer tests `eaf8ccce26a3662b8f43549afa68c18d1ffac25f`；Navigation 50 `458d61884b1961e626b521e39b57e66e02ea3f01`；Navigation 57 `7de7debff6fb75f9ccbf51ef1d7107bd3a285f4e`。
- 验证边界：代码与 synthetic tests 已提交，等待 GNSS Runtime 与 ROS 2 Package CI 最终结果；当前 reducer 仅处理已具备 schema-v2 envelope 的离线 records，尚未接入统一 capture report，也没有真实 producer 生成这些 IDs。schema-v1 reducers/joiner 尚未替换；不能宣称 live cross-CPU pairing 已验证。
- 下一步：把 strict syscall/handler invocation reports 接入 unified capture report，增加独立 gates；再将 joiner 改为基于 `parent_syscall_invocation_id` 精确关联，并保留 schema-v1 interval/LIFO 兼容路径。随后再研究 producer-side task storage/ID allocator 的 BPF map design。仅 nav 分支，不合并 main。


## 本轮 unified capture report 接入 invocation identity（2026-11-27 / v0.3.292）

- `build_clock_adjustment_capture_report` 新增可选 `syscall_envelopes` / `handler_envelopes` 输入。两条 schema-v2 stream 同时提供时，运行 strict invocation reducers，并将三项 gate 纳入 unified report：syscall invocation reduction、handler invocation reduction、invocation parent join。只提供一条 stream 或输入类型错误时 fail-closed；两条都未提供时显式标记 legacy mode，不宣称 schema-v2 已验证。
- 新增 `correlate_clock_adjustment_invocation_observations`：通过 `(capture_session_id, boot_id, task_instance_id, parent_syscall_invocation_id)` 精确关联 handler 与 syscall；额外检查 PID、syscall/handler ABI 映射和 interval containment；允许一个 syscall 对应多个 handler。parent ID 不可用或不唯一时不回退到时间戳最近邻。
- 新增 joiner tests 与 unified report integration tests，覆盖一对多 exact join、错误 parent ID、PID mismatch、parent context unavailable，以及统一报告中三项 gate 的通过/失败。
- 提交：exact joiner `14e8b54b9bd4c7c3601d8171b6dc7e1cbbd5ea94`；pipeline integration `55162359cf9f324e526b2ef4833f4f8d0e779ec6`；joiner tests `38b1ac2ceb620e33b8a884bde46edc2f96b73752`；pipeline import formatting `ef2ec57171fbde6f1d296c750400d9dd1df4555e`；pipeline import fix `0450f01d35873deeaa8ae2a38e7cc80f21807b9c`；report output/gate cleanup `c5190435965ec13c1ded505ca4e710a2be32715e`；pipeline integration tests `afa00509a88f263f4d7c338a1141a4f7288264ea`；Navigation 50 `fe045b9aa7277e9d3410dc1fa14280278761acff`；Navigation 57 `e833307192cc66fa37cbe7fb1fce0769c76eec1d`。
- 验证边界：上述实现和 synthetic tests 已提交，等待最新 CI 最终结果。strict path 仍需 schema-v2 producer 真实生成 IDs；旧 schema-v1 LIFO reducers 与 interval joiner 保留为兼容路径，尚未迁移/替换。unified report 的 legacy mode 不把缺少 v2 输入视为 v2 gate 通过。
- 下一步：审查 exact parent join 对 handler 嵌套与 direct syscall 路径的关系标签；将 strict invocation pair 的返回值、copy-back errno、handler raw return 和 clock adjustment 结果纳入规范输出；再设计 producer-side ID allocator 的并发、task exit 与 map capacity 行为。仅 nav 分支，不合并 main。


## 本轮 invocation evidence 与全局 event ID 审计（2026-11-27 / v0.3.293）

- strict invocation reducer 增加 payload-specific validation 与 evidence projection：syscall entry 检查可选 signed clockid、modes_read_status 与 raw_modes；handler entry 检查 raw_modes、do_clock_adjtime 的 signed clockid 以及 do_adjtimex 不携带 clockid；entry/exit 保存原始请求参数与 signed int64 return value，并生成 TIMEX mode classification 和 stage-specific return interpretation。
- exact parent-ID joiner 增加外层 syscall/内部 handler raw return 保留；copy-back failure inference 仅在显式传入 pinned Linux v6.12 wrapper contract、顶层 do_clock_adjtime、outer syscall -EFAULT 且 handler return 非负时成立。默认不推断；嵌套 do_adjtimex 不可独立触发 copy-back 归因。修正 native/compat 关系标签：clock_adjtime32 的 do_clock_adjtime 为 dispatch，clock_adjtime32 的 do_adjtimex 为 nested；adjtimex_time32 的 do_adjtimex 为 direct。
- 新增跨 syscall/handler 两条 stream 的 event_id uniqueness audit，唯一性作用域为 (capture_session_id, boot_id)；统一报告新增 event_id_uniqueness gate，避免两个 producer stream 各自无重复但彼此 event_id 撞号。
- 新增测试覆盖跨 stream ID collision、request modes/clockid/return preservation、native+compat relation、pinned wrapper copy-back gating。
- 提交：invocation pair evidence c462e437bf5b8f8b94f283bdd2b237e26d6eb9d2；strict joiner wrapper inference 4c476455103ba36eacf7cd63250c7c27c89d34a9；pipeline wrapper contract forwarding 5b585e2f4742d4373b9fbb9af2ec9d83082bf07a；cross-stream event audit 5eba3433ad3a753e0716dbb01f5603f16647652b；pipeline event gate 8d7a2b3e876bab518ca142d1ca2ce0473581e535；import fix 67f9ac5fde354346209761f70377095fb921a5cd；event audit tests 19baafffa09a8b6e608eb4f337ad6f88a43ac52b；pipeline tests 2cb503bc7bd697b0db3a168ad814f930444311d6；Navigation 50 783b8711376787c095870f4baf9e5187fa26087f；Navigation 57 4440eb6b67c6b1928c343355e8c149780bd09859。
- CI 最终验收：最新运行时提交 2cb503bc 的 GNSS Runtime run 45932995336 success，ROS 2 Package run 45932995325 success。此前 pipeline 接入期间出现过两类短暂回归：导入行的转义换行导致 SyntaxError，已修复；报告漏输出 invocation_parent_join 导致测试 KeyError，已修复。后续 c519043 及最终 2cb503bc 均通过，失败提交不作为最终验证依据。
- 当前 strict path 已可由 offline unified report 消费，但真实 producer 尚未生成 task/event/invocation/parent IDs；BPF attachability、ring-buffer delivery、task exit cleanup 与 Orin BSP 仍未验证。schema-v1 LIFO reducers/joiner 保留兼容，不得宣称已被 strict path 替换。仅 nav 分支，不合并 main。
- 下一步：定义 producer-side event/invocation ID allocator 的原子分配与跨 stream namespace；将 task-local storage/hash map 方案落到 bounded stack layout、task-exit cleanup accounting 和 quiescence counters；在用户授权的特权诊断上下文下再补充 tracefs/function symbol inventory。VM 现有 unprivileged baseline 不覆盖这些能力。


## 本轮 Linux v7.0 task-context / invocation allocator 设计审计（2026-11-27 / v0.3.294）

- 新增 Navigation 59，按 upstream Linux v7.0 源码审计 Task Storage 与 HASH map 选型。明确 Ubuntu VM 实测 kernel 为 7.0.0-44-generic，但 exact Ubuntu source package revision/patchset 未取得；upstream v7.0 仅作近版本参考，不能声称与运行内核完全一致。
- 上游 v7.0 Task Storage 关键事实：map 要求 BPF_F_NO_PREALLOC、max_entries=0、key_size=int、BTF key/value 类型；per-value size 受 BPF_LOCAL_STORAGE_MAX_VALUE_SIZE 限制；map_get_next_key 返回 -ENOTSUPP；free_task() 调用 bpf_task_storage_free；bpf_task_storage_get helper 原型要求 BTF task pointer，且 bpf_base_func_proto 的 helper 分发受 CAP_BPF token gate；bpf_get_current_task_btf 为 GPL-only。由此确认 Task Storage 生命周期绑定有优势，但无枚举与无 max_entries，必须通过 producer-wide max_tracked_tasks reservation 和 active invocation counters 管理容量/最终 quiescence。
- 对比 bounded HASH：支持 get_next_key 与固定 max_entries，但需可靠 task-lifetime key 和 task-exit delete；PID/TID 单独作为 key 不足以隔离复用。LRU hash 不适合活动调用栈，静默 eviction 会丢失 pending frame。
- 设计偏好：优先验证 Task Storage；global event_id 使用共享 ARRAY counter + bounded 64-bit cmpxchg allocator，task-local invocation_seq 由 Task Storage 保存，handler parent ID 在 entry 时从 syscall stack 精确复制；event_id 分配后 reserve failure 单独计数，不能把 ID gap 单独认定为丢包。Task/handler 栈固定深度、overflow fail-closed；task exit hook 在 free_task() 自动释放前审计未完成 invocation。
- 明确当前 VM 报告 CapEff=0、unprivileged_bpf_disabled=2，未做 BPF load/helper probe；Task Storage helper availability、map create、verifier、attach 和 ring-buffer 行为均未实测。BPF helper 分发还涉及 CAP_BPF token gate；current task BTF helper GPL-only，因此 BPF program license 与 repo license 治理边界需要先核对。
- 新增 Navigation 59，提交 `d432c08a94974aaad185a279e543198707f5362c`；README 索引提交 `38773c80712ab4ec0ab51b12a99ed3ae1ca44bd8`。未新增 BPF 代码、未创建 map、未 attach probe、未改变时钟。
- 最新 runtime code baseline `2cb503bc...` 的 GNSS Runtime run `45932995336` success、ROS 2 Package run `45932995325` success；后续仅新增设计文档与 TaskPlan。
- 下一步：审计 event_id allocator 的 BPF atomic/CMPXCHG 指令与 map update 错误处理；检查 exact Ubuntu source package revision 获取路径；随后形成 BPF C 结构体/CO-RE 伪代码与 verifier-oriented synthetic state-machine tests，仍不加载程序。仅 nav 分支，不合并 main。


## 本轮 BPF atomic allocator 与 Ubuntu source provenance 审计（2026-11-27 / v0.3.295）

- 继续审计 upstream Linux v7.0 BPF atomic：UAPI 定义 BPF_ATOMIC/BPF_FETCH/BPF_CMPXCHG，verifier 对 atomic RMW 有专门校验并接受 BPF_ADD、BPF_ADD|BPF_FETCH、BPF_CMPXCHG。可支持共享 ARRAY counter 的 bounded 64-bit cmpxchg allocator 设计，但尚未验证 clang 生成指令、JIT/架构行为或目标 verifier acceptance。
- 对照 Ubuntu Noble 公开 package metadata：`linux-image-7.0.0-44-generic` 的公开版本为 `7.0.0-44.44~24.04.1`；对应 buildinfo 页面指向 source package `linux-hwe-7.0`。这让 exact source retrieval path 有了候选，但不是 VM 实际安装包版本的证明；必须从 dpkg metadata 读取 ${source:Package}/${source:Version} 后再下载匹配 source。
- Navigation 59 新增 atomic allocator source audit、Ubuntu package provenance、只读 dpkg-query/apt-cache 核对命令和 source artifact pinning 步骤，提交 `c8c14aa73ea0dcd069d3c918c7b740fac9b28e29`。
- 外部证据：Ubuntu Noble linux-image package metadata 与 changelog；linux-buildinfo metadata；Ubuntu linux-source-7.0.0 package description。公开 package listing 不能代替 VM 安装状态。无下载/安装、无权限提升、无 BPF load。
- 下一步：等待用户可选地提供上述只读 dpkg 输出，锁定 Ubuntu patchset；在此之前以 upstream v7.0 为设计参考，不将其当作 exact kernel source。随后写 BPF C wire structs 与 bounded cmpxchg pseudocode 的静态审计，不 attach。仅 nav 分支，不合并 main。


## 本轮 BPF wire ABI 与 bounded allocator 设计（2026-11-27 / v0.3.296）

- 新增 Navigation 60：定义固定宽度 ring-buffer event ABI、userspace hex ID serialization、共享 global ARRAY counter map、stream-specific per-CPU sequence maps、bounded 64-bit CMPXCHG allocator伪代码、task storage slot reservation、syscall/handler 固定栈 state machine、overflow-depth suppression、ringbuf failure accounting 与 stop/quiesce/detach/drain 顺序。
- 明确 syscall 与 handler programs 必须复用同一 global event ID map object/FD；每个 stream 仍保留独立 per-CPU sequence domain。event_id 仅用于唯一性，不作为跨 CPU 时间排序。event entry emit 失败时 frame 保存 emit_enabled=false，exit 不得制造 orphan pair。
- 明确 task-context reservation 是容量 gauge，不是 final zero gate：任务可能在 capture 结束时仍存活并持有 idle Task Storage；session map 在 detach/drain 后销毁。若 task-exit hook 漏掉有 pending frame 的 task，则 active invocation gauges 不归零，report partial；漏掉 idle task exit 可能导致保守 capacity rejection。
- 修正 Navigation 59/60 对 task exit accounting 的过度要求，区分 active task reservations 与 active syscall/handler invocation quiescence。
- 提交：Navigation 60 `1588380cb20cb2396ccd592e0a0893d7cd6fdb67`；Navigation 59 修订 `f6efb9e1fc4839daeb3edf0cd97b58d375f52a24`；Navigation 60 语义修订 `c1c3ce20d5d435aa4ada4427e78c157ca3af33da`；README `408595e37114a66d51719e11c5b581fffe41072e`。
- 验证边界：仅静态设计和上游源码审计；没有 BPF C 源码、没有 clang 编译、没有 verifier run、没有 map 创建或 probe attach。最新运行时代码基线仍为 `2cb503bc...`，两项 CI success。 
- 下一步：检查 Navigation 48 producer counter reconciliation 是否覆盖新增 task-context/allocator/overflow/drop counters；将新增 counters 映射到 capture integrity schema，避免设计 counter 无法进入最终 unified report。随后建立纯 Python synthetic producer-state simulator，验证 overflow/failed-entry suppression/task-exit cleanup 的状态机，不加载 BPF。仅 nav 分支，不合并 main。


## 本轮 producer sequence ordering consistency check（2026-11-27 / v0.3.297）

- 审查发现 Navigation 60 初稿推荐“ringbuf reserve 后分配 per-CPU sequence”，与 Navigation 48 已冻结的“sequence 先分配，再 reserve”及其严格等式冲突。已修正顺序：先分配 global event_id，若成功再分配 per-CPU sequence，随后 reserve；reserve failure 形成 sequence gap 和 unused event ID，submit success 为另一终态。
- 保持 Navigation 48 等式不变：sequence_allocated = ringbuf_reserve_failures + ringbuf_submit_successes。任何 post-reservation discard 必须新增独立 terminal counter 并升级 Navigation 48 schema，当前设计不引入该路径。
- Navigation 60 修订提交 `62c84814b529d5b84c9a288c59116beae161bd4c`。这是设计一致性修正，无运行时代码变更。
- 下一步：为 Task Storage/task allocator 的全局计数器建立 schema 和 equations，并接入 Navigation 48 integrity audit；避免新增计数器仅存在于设计文档而无法进入最终报告。仅 nav 分支，不合并 main。


## 本轮 producer global runtime counter audit 实现（2026-11-27 / v0.3.298）

- 在 Navigation 48 per-CPU sequence/reseve/submit audit 之上新增可选 global schema-v2 snapshot：覆盖 event/task/invocation ID allocator、task-context admission/create/init、stack overflow/pop mismatch、handler parent unavailable、task exit pending frames 等累计 counters；gauges 覆盖 active syscall/handler invocation、inflight callbacks 与 task-context reservations。
- 新增 `audit_clock_adjustment_producer_runtime_counters`，验证 counter monotonicity、allocator/admission/create/init equations、task-context reservation gauge delta、session/boot identity、initial quiescence、final producer detach snapshot 与 active invocation/callback zero。task_context_reservations final 非零允许，因为 live tasks 可保留 idle Task Storage；但 active invocation/callback 必须归零。
- `audit_clock_adjustment_capture_integrity` 在 initial/final snapshot 带 global object 时自动运行该审计；只提供一侧 global snapshot fail-closed；两侧都没有则保留 legacy per-CPU-only mode。Unified report 额外输出 `producer_runtime_counters` gate。
- 新增测试覆盖 global counter equations、ID allocation failure、task-context reservation gauge reconcile、idle task storage remain、active invocation not zero、detach snapshot missing 和 unified report gate。
- 代码提交：global runtime audit `c613e28bcb6026c9011718249f4b816117f868dd`；exports fix `4e20c0be26a05ae7c26dc21271770c20b5bd996f`；pipeline gate `ea4dd29ec1e5ff1bf1a1575fec284274e0317cd3`；gauge delta audit `07336c4e1dd1b391bbd10c35365e6eb7daff5595`；integrity tests `99dcf8ed6e4b2cab041f89901308ef9250df7126`；pipeline tests `e90f71a721c783a33c91949f281642ca0bb8dd4b`；admission equation fix `021c02cdbbd6c0b601daab7c7a498d556b159d41`；Navigation 48 `17d5e1b22e8021ea195ec1545fdf2eed6c0555c9`；Navigation 49 `e9f26e8b7a7d9b4ad595cf5484e2ee056dfb7886`。
- 验证边界：代码和 synthetic tests 已提交，最新 commit CI 待最终 conclusion；未实现 BPF producer，也没有 live global snapshots。Global audit 不把 task_context_reservations final nonzero 视为失败，但 task exit pending frames、allocator failures、overflow、unmatched counters 或 active invocation nonzero 必须 partial。
- 下一步：检查 CI 最终结果；若通过，将 schema-v2 producer global snapshots 接入真实 collector contract 和 final report fixtures。随后构建 pure Python producer-state simulator，验证 nested/overflow/failed event emission/task exit/drain 状态机。仅 nav 分支，不合并 main。


## 本轮 producer state simulator 与 loss-free Gate（2026-11-27 / v0.3.299）

- 新增纯 Python `ClockAdjustmentProducerState` reference model：模拟固定深度 syscall/handler stacks、独立 overflow depth、per-task invocation IDs、跨 stream global event IDs、CPU sequence-before-reserve、entry emit failure suppression、exact handler parent copy、task exit pending accounting 与显式 detach。输出的 schema-v2 events 直接送入现有 invocation reducers/joiner 做 cross-layer tests。
- 新增测试覆盖 nested syscalls、syscall/handler overflow 不破坏 outer frame、ringbuf reserve failure 使 entry/exit 同时 suppression、event ID allocation failure 不消耗 CPU sequence、handler parent exact match、no-active-parent、task exit with pending、cross-stream ID uniqueness、detach guard。
- 进一步发现 Navigation 48 per-CPU audit 在 initial/final per_cpu 都为空时可能将空输入判为 complete；已增加 `no_cpu_stream_snapshots` fail-closed。新增 global runtime equation：task context init attempts 必须等于 create successes 和 task ID allocation attempts；init successes 必须等于 task ID allocation successes；reservation gauge delta 必须与 admitted/create fail/init fail/task exit 计数相符。
- Unified report 新增 `producer_loss_free` gate：至少有一个 per-CPU stream 且 ring-buffer reserve failures=0。Navigation 48 的 `integrity_status=complete` 仍只表示已知 loss accounting 对账完整；存在已解释 reserve failures 时，loss-free gate 仍失败。strict schema-v2 invocation mode 还必须提供 global producer runtime counters。
- 新增/更新 Navigation 48、49、61，提交：producer model `076b4585eb781c830fe3979a7b0e1371fd6a6f65`；stream test fix `249cccf36e67cc24d12b40e6d997c4f4586750d4`；explicit detach `4869cc8570360c51d6afd7caab50d5d124193d04`；detach test `fe3654cf6110fc6d7f26ee7be04dc17d6779eee9`；producer loss gates `df42cb441766557b1e3a8137bc211d0a50e85393`；loss gate tests `f3701879fe5046e507e880e2a0839c4edf51e9d9`；sequence audit hardening `65e4114bac4e174ecaa93920aa6dc3885a71312d`；global gauge tests `07336c4e1dd1b391bbd10c35365e6eb7daff5595`；counter lifecycle equation `021c02cdbbd6c0b601daab7c7a498d556b159d41`；no-empty-stream test `ba91173319bb793bd59e03db3af8cf467492619d`；docs Navigation 48 `63177013be4e2f39433b015203c76d7847b02896`，49 `2db1520d1a716fe647ebf136b561f5ef36a8b94e`，61 `88955339fb9316df4288e1625a7157236f37e1a9`。
- 验证边界：代码和测试已提交，最新 GNSS Runtime / ROS 2 Package CI 等待最终 conclusion。Python model 是状态机 reference only，不代表 BPF C、内核调度、map helper、ringbuf 或 verifier 行为。无 BPF load/attach、无系统时钟修改。
- 下一步：CI 通过后，审查 producer simulator 的多任务上下文容量与 ID allocator contention；随后将 counter snapshot schema 纳入统一 report fixtures，并设计 target-kernel smoke probe 的授权边界。仅 nav 分支，不合并 main。


## 本轮 producer state / global runtime audit CI 验收（2026-11-27 / v0.3.300）

- 最终代码提交 `ba91173319bb793bd59e03db3af8cf467492619d` 的 GNSS Runtime CI run `45935180552` success，ROS 2 Package CI run `45935180707` success。
- 中间运行时 CI `45935102682` failure 的根因是 known-ring-buffer-loss 测试 fixture 声称存在 1 个 submit_success，却没有向 consumer 提供 sequence=2 的 record，触发 submitted-vs-received mismatch；不是 reducer 逻辑缺陷。测试在 `34c5122a6a347ef0658e457e76d533a6116a06e7` 补入已提交 record 后，最终 `ba911733...` 两项 CI 通过。
- global producer audit 另增加 task-context lifecycle 约束：task_context_admitted 必须对应 create_attempts；create_successes 对应 init_attempts；init_attempts 对应 task ID allocation attempts；init_successes 对应 task ID allocation successes；reservation gauge delta 必须扣除 create/init failures 与 observed task exits。
- 新增空 per-CPU snapshot set fail-closed test，避免空输入被误判为 complete；当前 latest test run `ba911733...` 通过 366 项测试（两 ROS distro job 均通过）。
- 代码修订提交：known-loss fixture `34c5122a6a347ef0658e457e76d533a6116a06e7`；task init/task ID success equation `6dda2296f9b9f5b3d45adbb5e65482bc60aa0e7e`；empty CPU snapshot test `ba91173319bb793bd59e03db3af8cf467492619d`。
- 运行时状态仍是 reference model + offline reducers；没有 BPF C producer，没有 clang/verifier/attach 证据，没有真实 kernel capture。当前 global snapshot contract 仍是 future producer obligation。
- 下一步：扩展 Python state simulator 到多任务与全局 ID allocator contention；验证同一 task 在 signal nested path、不同 task 并发和 task exit/ID reuse 场景下的边界；再将 state machine 转为 verifier-friendly BPF C design review。仅 nav 分支，不合并 main。


## 本轮 multi-task shared identity allocator reference model（2026-11-27 / v0.3.301）

- 在 Navigation 61 的 pure Python producer reference model 中新增 `ClockAdjustmentProducerSessionAllocator`，模拟跨 task shared event ID allocator、全局 task_instance_id allocator、per-task shared syscall/handler invocation sequence、max_tracked_tasks admission、create/init failure、bounded CAS contention/exhaustion、task exit release 与 detach gate。
- 两个 task 可拥有相同的 task-local invocation sequence（例如都为 1），但 task_instance_id 不同；event_id 由 session-global allocator 分配，syscall/handler stream 共用同一命名空间。
- 新增 tests：两个 task 交错分配 event IDs 保证全局唯一；invocation IDs 仅在 task 内唯一；容量拒绝不分配 task ID；create/task ID allocation failure 正确释放 reservation；CAS contention 与 U64_MAX fail-closed；task exit pending gauges reconcile；live idle task storage 可在 detach 时保留；capacity rejection 进入 runtime audit partial。
- 提交：session allocator `4fdf4fc3e557453b64bbac5c4331f7671bb28ae4`；allocator hardening `1ea8863053ef6ab9df945c8c6e2ef0b943b11529`；multi-task tests `7071aa3b2c45500a2c3a7213decefa32fe3a7f7b`；runtime audit integration tests `271ee24739c1c117e465e23555f23dc4c851b969`；Navigation 61 修订 `32299a7855395dfab467b87fa74f76c7b340af58`。
- 验证边界：这是 multi-task ID/capacity reference model，不模拟真实并行执行、BPF map atomic 指令、内核 task scheduling 或 verifier。CI 等待最新提交最终结果。
- 下一步：检查 latest CI；若通过，继续扩展 producer state simulator 的跨任务 active invocation / task exit interleaving 和 event stream counter reconciliation；随后再写 BPF C struct/CO-RE pseudo-source review。仅 nav 分支，不合并 main。


## 本轮 per-task invocation gauge 与 BPF CO-RE review（2026-11-27 / v0.3.302）

- 将 multi-task session allocator 的 active invocation accounting 从仅 session-global gauge 改为 per-task syscall/handler gauge + session aggregate gauge。task exit 仅扣减该 task 自己的 pending invocation 数，避免把另一个 task 的 active call 错误清零；增加 underflow guards 和 post-detach mutation rejection。
- 新增两 task interleaving test：task A 带 pending syscall 退出后，task B 的 active syscall gauge 保留为 1；task B 正常结束后 aggregate gauge 才归零。
- 新增 Navigation 62：BPF Task Storage map topology、BTF value layout、current-task BTF helper、CAP_BPF/GPL-only gate、verifier-safe bounded stack access、event emission ordering、task-exit hook candidate 与 attach section unresolved 的 CO-RE review。刻意不指定 tp/fentry/kprobe section，因 tracefs/function symbol inventory 尚 unknown。
- 文档提交：Navigation 61 `ccdf60ec8c53541f5af99cf5ca2d6182bb58277f`；Navigation 62 `4a9323e7fba2ccd39cda8b70dde620493f7d3d30`；README index `9437f90b49fac79f944a4b014c32cf83512f306c`。
- 代码提交：per-task active gauge implementation `c1ebf81f3d7188c02be089cf25e1d77b82fe381b`；tests `fcebb7a0d7faa71ecf274e126d054fed29786ef0`；session/global underflow guard `d9e565a118238c4f88323d92aefb75fe21cfeba5`；interleaved task test `99dd6aa4e24d1489358e33066afd04ca67ddbc1a`。
- CI：包含 multi-task allocator 的 `e4cb3e1d...` 两项 CI success（GNSS Runtime `45935576758`、ROS 2 Package `45935576836`）；加入 interleaved test 的 `99dd6aa4...` 两项 CI success（GNSS Runtime `45935661228`、ROS 2 Package `45935661186`）。最新 per-task gauge 修订 `d9e565a1...` 的两项 CI 仍在运行，待最终结论。
- 下一步：最新 CI 通过后，继续审查 session allocator counter deltas 与 producer simulator per-CPU sequence/reserve/submit counters 的合并报告；之后才进入真正 BPF C 编译/Verifier 授权 Gate。仅 nav 分支，不合并 main。


## 本轮 per-task gauge CI 回归与最终验收（2026-11-27 / v0.3.303）

- 最新代码 head d9e565a118238c4f88323d92aefb75fe21cfeba5 的 GNSS Runtime CI run 45935850940 success，ROS 2 Package CI run 45935850921 success。
- 中间提交 c1ebf81f 的 GNSS Runtime CI failure 根因是 API 将 begin_invocation/end_invocation 改为需要 task_instance_id，但三处旧测试仍使用旧参数；不是实现运行逻辑失败。测试在 fcebb7a0 更新为 per-task API，最终 d9e565a1 两项 CI 均通过。
- multi-task reference allocator 现在为每个 task 单独记录 active syscall/handler invocation gauge，同时维护 session aggregate gauges；task exit 只扣减退出 task 的 pending depth，不会误清其他 task 的 active invocation。加入 per-task/global underflow guard。
- ClockAdjustmentProducerSessionAllocator 的 ID/capacity/runtime snapshot tests 与 single-task nested stack model tests 均通过；这仍是 Python reference model，不是 BPF implementation。
- Navigation 62 已完成 verifier-oriented code-level review；不指定 attach section，因为当前 tracefs event inventory、function symbol availability、helper authorization 和 verifier acceptance 仍未验证。
- 当前 nav TaskPlan 版本 v0.3.303；main 未修改。下一步：把 session allocator 的 global counters 与 single-task state model 的 per-CPU sequence/reserve/submit snapshots 合并为一个 end-to-end synthetic capture fixture；检查统一报告的 producer_loss_free 与 producer_runtime_counters gate 交互。之后再进入 BPF C compile/verifier 授权 Gate。仅 nav 分支，不合并 main。


## 本轮 end-to-end fixture 与 BPF privilege-source correction（2026-11-27 / v0.3.304）

- 新增 end-to-end synthetic capture fixture：两个 task 的独立 syscall/handler traces 被合并到同一 session；重分配全局 event IDs、task-scoped invocation IDs 和共享 per-CPU sequence；再接入真实 producer integrity、global runtime audit、userspace pipeline、lifecycle、legacy reducers、schema-v2 reducers、exact parent-ID join 与 event-ID uniqueness。目标是所有适用 gate 一起通过。
- 发现 end-to-end fixture 的 legacy joiner 要求每个 syscall pair 都有对应 handler observation；fixture 最初只为 clock_adjtime 提供 do_clock_adjtime，adjtimex 缺少直接 do_adjtimex。已补齐 direct handler；另一个已有 multi-task fixture把 stream_kind kernel_handler 直接传给 session allocator（allocator 期望 handler）导致 ValueError，已统一映射修复。最新测试 CI 待最终结论。
- 对 Navigation 62 做了 source-level privilege/license correction：upstream v7.0 中 bpf_get_current_task_btf 是 GPL-only；bpf_task_storage_get 本身不是 GPL-only；BPF_MAP_TYPE_TASK_STORAGE map creation 需要 CAP_BPF/token；TRACEPOINT/KPROBE/TRACING program load 属 perfmon class，另需 CAP_PERFMON。当前 VM CapEff=0 且 unprivileged_bpf_disabled=2，未授权的普通用户上下文不能据此直接执行 map create/program load。BPF token 可能按 commands/maps/program types/attach types 委托权限，但当前 VM 报告没有证明存在 token。
- 以上为 upstream v7.0 源码条件；Ubuntu 7.0.0-44-generic 精确 source package/patchset 仍需核对，不能把 upstream 结论冒充目标内核已验证。修订 Navigation 62 提交 333089c45cfd2ed495d77748c2e025a3589a7e60。
- 最新代码修复提交 4f35ce8d1bbe9e12ea58e4d7e8dc6b8c040eb62b；此前 end-to-end 运行失败已定位为 legacy syscall-handler join missing direct handler 与 multi-task fixture stream kind 参数不一致，未发现 producer integrity/global runtime/pipeline/lifecycle/strict invocation gate 的失败证据。等待 4f35 的 GNSS Runtime 与 ROS 2 Package CI 最终 conclusion。
- 下一步：先验收 4f35 CI；如通过，将 end-to-end fixture 状态记录为通过。随后审查 BPF Task Storage map/helper source against exact Ubuntu source package metadata，再决定是否向用户请求管理员授权进行最小只读 load probe。仅 nav 分支，不合并 main。


## 本轮 end-to-end synthetic capture CI 验收与 BPF privilege clarification（2026-11-27 / v0.3.305）

- 最新代码提交 4f35ce8d1bbe9e12ea58e4d7e8dc6b8c040eb62b 的 GNSS Runtime CI run 45936807704 success，ROS 2 Package CI run 45936807724 success。End-to-end synthetic capture fixture 的 producer integrity、producer loss-free、global runtime counters、userspace pipeline、lifecycle、legacy reducers/joiner、schema-v2 invocation reducers、exact parent-ID join 与 cross-stream event-ID uniqueness gates 全部通过。
- 端到端 fixture 中两个 task 分别执行 clock_adjtime→do_clock_adjtime 和 adjtimex→do_adjtimex，所有事件在同一 capture session 合并；global event IDs、task-scoped invocation IDs 与 per-CPU sequence domains 对账完成。
- 回归根因记录：提交 917abe99 的 legacy syscall_handler_join gate failure 是 fixture 中 direct adjtimex 缺少 do_adjtimex handler observation；补齐后，另一条 multi-task fixture 仍把 stream_kind=kernel_handler 传给 allocator，allocator 接口期望 handler；提交 4f35ce8 统一映射后两项 CI 通过。
- Navigation 62 再次修正 BPF helper 权限描述：upstream v7.0 中 bpf_task_storage_get 的 helper prototype 标记 gpl_only=false，但 bpf_base_func_proto 对它实施 CAP_BPF token-capability check；bpf_get_current_task_btf 标记 gpl_only=true。Task Storage map 创建也需 CAP_BPF，TRACEPOINT/KPROBE/TRACING program load 属 perfmon class，另需 CAP_PERFMON。该结论来自 upstream v7.0 源码，Ubuntu 7.0.0-44 精确 source package/patchset 仍待核对。Navigation 62 修订提交 84318d064f69a7a241aa3e020d9b7a7100b9682e。
- 当前 TaskPlan v0.3.305；下一步：把 exact Ubuntu source package metadata 与 upstream v7.0 helper/map/program checks逐项比对；随后设计最小 BPF object static inspection checklist，先做 clang compile/BTF/relocation inspection，不 load、不 attach。只有用户明确授权后才进入最小 verifier/load probe。仅 nav 分支，不合并 main。

## 本轮 producer unified fixture 与 Ubuntu kernel source provenance collector 验收（2026-11-27 / v0.3.306）
- 在 producer-state 测试中新增第二条 multi-task end-to-end fixture：两个 task 的事件时间交错，syscall/handler stream 共用 session-global event ID allocator，invocation IDs 按 task 生命周期分配；每条记录经 schema-v2 envelope 进入 exact parent join，同时将 per-CPU sequence/reserve/submit snapshots 与 global allocator/task-context snapshots 合并，统一报告同时验证 producer integrity、loss-free、global runtime、pipeline、legacy reducers/joiner、strict invocation reducers/join、event-ID uniqueness 和 lifecycle。最终该测试通过。
- 测试过程中的失败均已定位并修复：先将 `stream_kind=kernel_handler` 映射到 allocator API 的 `handler` 类型；随后 `begin_invocation/end_invocation` 也使用同一归一化 kind。最终 test commit `4b0aa2673a2b2248329da18c57c3d289ae513efa` 的 GNSS Runtime run `45936944538` success、ROS 2 Package run `45936944540` success。
- 新增只读 `linux_kernel_package_provenance.py`，从运行 VM 的 dpkg 数据库收集 kernel release/architecture、安装的 image/modules/headers/buildinfo binary package version、source package/version 和 kernel file ownership；明确区分 signed image packaging source（可能是 `linux-signed-hwe-7.0`）与实际 kernel code source（例如 `linux-hwe-7.0`），不再把 signed image source 误当作 kernel source。只有安装的 kernel image 文件 owner 被确认，且 kernel-code packages 提供唯一 source package/version 时才返回 observed；信息缺失或冲突均 partial，不使用公开候选版本补全。
- 新增 synthetic tests 覆盖 exact installed source identity、signed-image/kernel-code source split、missing owner、conflicting source versions、missing dpkg source metadata、dpkg-query command unavailable；新增 Navigation 63 运行说明和 README 索引。关键提交：collector `0b167a72bde8662b53eee6d3fd7dce4e14f732b2`；strict provenance gate `ebdb5b2842521796453147c5bd6e0a238eef7509`；tests `c407fbabb299cf617e4af79be0141eb108963038` / `561f9b589e32bb3a7681878eef4d54c957a82f8a` / `ac4193b35b2666c4d30c80759fe637e9d487888c`；Navigation 63 `a2a9460c74d3910147d02f4e8a391335dd887474` / `96666748a7fbf1653fcf0c8de0b1743ace595ff3`；README `43717343567827521fe1533feeccee34d9920b08`；最终 provenance issue reporting fix `4b4234ad0be7b22ac52e8578faf3829263dccd3c`。
- 最终 CI head `4b4234ad...`：GNSS Runtime run `45937295121` success（Humble/Jazzy 两个 job 均 success），ROS 2 Package run `45937295096` success。没有 BPF C 编译、BPF object load、map 创建、probe attach、tracepoint enable 或 clock change。
- 当前等待 VM 提供真实 dpkg provenance。请用户在 Ubuntu VM 仓库根目录运行 Navigation 63 §2 的只读命令，输出 `$HOME/kernel-package-provenance.json` 并上传。拿到后再锁定实际 source package/version，下载匹配 Ubuntu source package（不安装、不修改系统），逐项对比 Task Storage map/helper、CAP_BPF/token、CAP_PERFMON、GPL-only helper、task-exit cleanup 与 upstream v7.0；之后再设计 clang/BTF/relocation 的静态 object inspection。未取得用户授权前不执行 BPF load/attach。仅 nav 分支，不合并 main。


## 本轮 Ubuntu kernel provenance collector owner-match hardening（2026-11-27 / v0.3.307）

- 审查 Navigation 63 的只读 dpkg provenance collector 时发现一个 fail-open 边界：原实现将三个路径（/boot/vmlinuz、/boot/config、/usr/lib/modules/.../vmlinuz）的所有者合并，再判断是否有已安装 image package。这样，image package 只拥有 config 文件时也可能被误判为拥有正在运行的 kernel image。
- 已修正为：只使用 /boot/vmlinuz-<release> 的 dpkg owner，与已安装 signed/unsigned image binary package 比对；:architecture 后缀在比较时规范化，但原始 package identifier 保留在报告中。config/modules 路径 owner 仅作为旁证，不参与 image-owner gate。
- 新增测试：image package 只拥有 config、不拥有 vmlinuz 时必须 partial；dpkg package/owner 含 :amd64 时仍能正确匹配。
- 代码提交：f6bbe3d87ae2b6e7e9809ebae86cdfc097dd03d5；测试提交：14bfe0031bef72374942728b1cc884b13fb35737；Navigation 63 文档修订：c53fd7861820e0180740c55fc49d5b78c8f708f5。
- 验证状态：等待最新 GNSS Runtime 与 ROS 2 Package CI。尚未触发或执行任何 VM 命令；未安装包、未下载源码、未 load/attach BPF。仅 nav 分支，不合并 main。
- 下一步：CI 通过后等待用户上传 $HOME/kernel-package-provenance.json；在此期间可继续静态审查 provenance report schema 和 exact source package retrieval procedure，但不以公开候选版本替代 VM 实测版本。


## 本轮 kernel provenance source metadata completeness hardening（2026-11-27 / v0.3.308）

- 进一步审查发现：collector 原本只要求至少一个 kernel-code package 提供 source package/version 且整体 identity 唯一；若另一个已安装的 kernel-code package 缺少 source metadata，仍可能被忽略而报告 observed。
- 已增加 fail-closed gate：每个已安装 kernel-code binary package（unsigned image、modules、extra modules、headers、buildinfo）都必须提供 source package 与 source version；任何一个缺失均记录 installed_kernel_code_package_source_metadata_incomplete 并返回 partial。
- 新增测试：modules package 缺少 source metadata、headers package 有完整 identity 时仍必须 partial，避免其他 package 的完整信息掩盖缺失。
- 代码提交 d7239833eed2b89aefde57297178a85e538541fc；测试提交 c6710331b857cfb6975ca92a3a5e9c1da1f7e05b；Navigation 63 文档修订 e28ef5dbd0be48fc77e55bdb457d7288f7f01539。
- 以上均为只读 provenance 工具的静态逻辑与 synthetic tests；尚未读取用户 VM 的 dpkg 数据库，未下载/安装包，未执行 BPF。
- 下一步：等待本轮最新 CI；通过后请用户按 Navigation 63 §2 运行命令并上传 JSON。拿到真实 package source identity 后，再获取 exact Ubuntu source package 与 patch series，核对实际 helper/map/program permission 和 cleanup 实现。仅 nav 分支，不合并 main。


## 本轮实测 Ubuntu kernel provenance 与 exact source archive 定位（2026-11-27 / v0.3.309）

- 已收到并检查用户 VM 上传的 `kernel-package-provenance.json`：status=observed、issues=[]；运行内核 `7.0.0-44-generic`、x86_64、proc_version 为 `#44~24.04.1-Ubuntu SMP PREEMPT_DYNAMIC Tue Nov 10 20:33:11 UTC 2`。
- 实测已安装 kernel-code binary packages：`linux-image-7.0.0-44-generic`（source `linux-signed-hwe-7.0`，version `7.0.0-44.44~24.04.1`）、`linux-modules-7.0.0-44-generic` 和 `linux-headers-7.0.0-44-generic`（source `linux-hwe-7.0`，version `7.0.0-44.44~24.04.1`）。/boot/vmlinuz 由已安装 image package 拥有；config 由 modules package 拥有；/usr/lib/modules/.../vmlinuz 不存在 dpkg owner 记录。extra modules 与 buildinfo 未安装；这两项不是 collector error，不得假设其文件存在。
- 报告的 `kernel_source_package_identity` 只指向 `linux-hwe-7.0`；签名镜像 source identity 单独列为 `linux-signed-hwe-7.0`。两套源码均需审计，不能用主体源码包替代签名包。
- 外部归档核对：Ubuntu Security pool 已列出精确匹配的 `linux-hwe-7.0_7.0.0-44.44~24.04.1.dsc`、同版本 `.diff.gz`（约 6.2 MB）及共享上游 `.orig.tar.gz`（约 243 MB）；目录时间为 2026-11-20。官方 security archive listing：`https://security.ubuntu.com/ubuntu/pool/main/l/linux-hwe-7.0/`。已确认精确文件名和版本，但尚未下载、验签或核对 dsc 内部 SHA256。
- `linux-signed-hwe-7.0` 的 VM source identity/version 已确认；当前查到的 Ubuntu Security pool listing 仅显示至 7.0.0-43，故 7.0.0-44 signed source archive 尚未从对应官方归档取得可验证证据。不能以 7.0.0-43 或第三方/PPA 内容替代。
- 当前阶段仅完成 dpkg provenance 实测和公开归档目录定位；尚未取得/验证 exact source tarballs、Ubuntu patch series、签名包构建输入，也未审计 Task Storage/helper/CAP_BPF/BPF token/CAP_PERFMON/GPL-only helper/task-exit cleanup 的目标源码实现。
- 下一步：用户在 VM 下载精确 `linux-hwe-7.0` source descriptor/diff/orig，并上传 `.dsc`（或完整 source package）；同时继续追踪官方 `linux-signed-hwe-7.0` 7.0.0-44 descriptor。先核验 dsc 的签名与 SHA256，再做源码/补丁静态审计；不安装软件、不修改 VM 配置、不 load/attach BPF。仅 nav 分支，不合并 main。

## 本轮 kernel source 文件 GitHub 仓库核验与 signed source 归档纠正（2026-11-27 / v0.3.310）

- 用户确认 exact source files 已 push 到 `nav` 分支的 `kernel-source-audit/linux-hwe-7.0-44/`；已直接读取该目录，确认三项：
  - `linux-hwe-7.0_7.0.0-44.44~24.04.1.dsc`，6480 bytes，Git blob `e00746e23b3f5837b9d84046bdd35253bc1364aa`；
  - `linux-hwe-7.0_7.0.0-44.44~24.04.1.diff.gz`，6551438 bytes，Git blob `bc6d011b901265e757e509c5046efc482d1de383`；
  - `linux-hwe-7.0_7.0.0.orig.tar.gz` 在 Git tree 中为 134-byte Git LFS pointer，Git blob `0bc2ac0692cf5443695cb69882bf4be7a9171744`，pointer OID SHA256 `c6343795c8c7e4feff55f5b309365c8e0eaf49cd6abcb412e32315313f149536`，声明对象大小 254937830 bytes。它不是实际 tarball 内容。
- 已读取 `.dsc` 明文内容：Source 为 `linux-hwe-7.0`，Version 为 `7.0.0-44.44~24.04.1`，Format 1.0，含 PGP clearsign / Hash SHA512；其 SHA256 清单声明 orig tarball 为 254937830 bytes / `c6343795...`，diff 为 6551438 bytes / `ca52b58456be235c683de4638689e1837a86ec6ba19c97c398fc26af06941501`。签名文本可见，但尚未用可信 Ubuntu/Canonical keyring 完成 cryptographic signature verification。
- GitHub connector 可以列出二进制 diff 文件的 tree metadata，但不能通过当前文件读取接口取得其二进制字节（base64 内容为空）；Git LFS orig tarball 也只返回 pointer。因此尚未完成 diff 实际 SHA256、orig tarball 实际 SHA256、解包与 patch/source audit。不可把 Git blob SHA 或 LFS pointer OID 当作已下载文件内容验证结果。
- 修正 v0.3.309 的 signed source archive 归档判断：Ubuntu Security archive 当前目录索引已列出精确的 `linux-signed-hwe-7.0_7.0.0-44.44~24.04.1.dsc` 与对应 `.tar.xz`（2026-11-20）；此前“官方归档只到 43”的判断已过时/错误。证据目录：`https://security.ubuntu.com/ubuntu/pool/main/l/linux-signed-hwe-7.0/`。这只确认目录项存在，尚未读取/验签 signed source descriptor 或审查其构建输入。
- 当前状态：source descriptor 内容可审阅；二进制 diff 与 LFS 原始 tarball的实际内容仍不可由当前 GitHub 读取接口取得。签名包 44 的官方归档文件已定位。两套 source package 均未完成验签与源码审计。
- 下一步：在 VM 对三个文件执行 `gpgv`（使用 Ubuntu archive/keyring 中可信签名密钥）和 `sha256sum -c`（按 `.dsc` 值核对）；确认 Git LFS 对象实际下载/checkout 后大小与 SHA256。然后从 diff 中导出 BPF 相关 patch hunks / series 信息为 UTF-8 文本文件 push 到 nav 分支，或将完整解压后的 diff 作为可读文本提供；同时下载并提交 `linux-signed-hwe-7.0_7.0.0-44.44~24.04.1.dsc` 与 `.tar.xz` 供签名包审计。此阶段不安装包、不修改 VM 配置、不 load/attach BPF。仅 nav 分支，不合并 main。

## 本轮 kernel source SHA256 实测通过与 uploader key 缺失定位（2026-11-27 / v0.3.311）

- 用户在 VM 实测两个源码文件的 SHA256：orig tarball `c6343795c8c7e4feff55f5b309365c8e0eaf49cd6abcb412e32315313f149536`；Ubuntu diff `ca52b58456be235c683de4638689e1837a86ec6ba19c97c398fc26af06941501`。均与精确 `.dsc` 的 Checksums-Sha256 声明完全一致。文件内容完整性相对于该 `.dsc` 声明已验证。
- 用户执行 `gpgv --keyring /usr/share/keyrings/ubuntu-archive-keyring.gpg <dsc>`，签名时间 Wed 11 Nov 2026 03:30:42 AM CST，签名 key fingerprint `61DDD3F31F7F472B0D4200084F575E4829B6558D`，issuer `alice.munduruca@canonical.com`；结果 `Can't check signature: No public key`。这是当前 keyring 缺少 uploader public key，不是 BAD signature，也不能表述为签名无效或已验证。
- Ubuntu 官方 archive integrity 文档说明：`.dsc` 由 source uploader 私钥签名，对应公钥可从 Ubuntu Keyserver 获取，并应与该开发者 Launchpad 账户关联的密钥身份核对；另有独立 archive trust chain：签名 InRelease → hash-verified Sources index → `.dsc` 与 source tarball hashes。参考 `https://documentation.ubuntu.com/security/software-integrity/archive-verification/`。
- 下一步仅在临时 GNUPGHOME 中从 `hkps://keyserver.ubuntu.com` 获取该 fingerprint 的公钥；检查完整 fingerprint 与 Launchpad uploader profile 发布的 OpenPGP key fingerprint 完全一致后，导出临时 keyring 并重跑 `gpgv`。不将未知 key 导入系统全局 keyring，不运行 apt update，不安装包。若 Launchpad 身份/指纹无法独立确认，则保持 uploader signature unverified，并转而用 Ubuntu Security pocket 的签名 InRelease + Sources SHA256 链做 archive provenance 验证。
- `.dsc` SHA256 清单与实际 orig/diff 内容匹配；但 cryptographic uploader signature 仍待验证。之后需解压并审计 exact Ubuntu patchset；`linux-signed-hwe-7.0` 7.0.0-44 的 source package 仍需单独取得 descriptor/tarball并核验。无 BPF 编译/load/attach。仅 nav 分支，不合并 main。


## 本轮 linux-hwe-7.0 uploader signature cryptographic verification（2026-11-27 / v0.3.312）

- 用户在临时 GNUPGHOME 中从 `hkps://keyserver.ubuntu.com` 获取 uploader 公钥，GPG 显示 UID `Alice C. Munduruca <alice.munduruca@canonical.com>`，完整 fingerprint `61DD D3F3 1F7F 472B 0D42 0008 4F57 5E48 29B6 558D`。
- 对精确版本 `linux-hwe-7.0_7.0.0-44.44~24.04.1.dsc` 重跑 `gpgv --keyring "$TMP_GNUPG/uploader.gpg"`，结果 `Good signature from "Alice C. Munduruca <alice.munduruca@canonical.com>"`。因此该 .dsc 的 OpenPGP 签名在取得的公钥下已通过密码学验证；此前系统 archive keyring 缺少 uploader key 的问题已解决，不是签名错误。
- 重要信任边界：Keyserver 返回的 UID 和邮箱文本本身不能独立证明公钥确实关联到具有该包上传权限的 Launchpad 身份。Ubuntu 官方 archive integrity 文档说明，source .dsc 由个人 uploader key 签名，公钥应与开发者 Launchpad 账户关联；同时可通过签名 InRelease → hash-verified Sources → .dsc/source hashes 建立独立 archive provenance chain。当前 Launchpad profile fingerprint 尚未能独立核实，因此身份授权关联仍标记 pending，不将 Good signature 等同于 uploader authorization 已确认。
- Ubuntu 官方依据：`https://documentation.ubuntu.com/security/software-integrity/archive-verification/`（InRelease/Sources/.dsc 信任链与 uploader key 说明）。
- 已有 orig tarball 与 diff 的实际 SHA256 均与该 .dsc 的 Checksums-Sha256 一致；结合本轮 gpgv Good signature，exact linux-hwe-7.0 source descriptor 的签名验证和其列出源文件的内容哈希验证已完成。仍未完成 Ubuntu Security pocket 的 InRelease→Sources 独立交叉验证、BPF 相关 diff hunk 审计、以及 `linux-signed-hwe-7.0` 7.0.0-44 source package 验证。
- 下一步：先获取并验证 Ubuntu Security pocket 对应的签名 InRelease 与 Sources 索引链（确认该 .dsc 文件名及其 SHA256 在已签名索引中）；并获取 Launchpad uploader profile 的公开 fingerprint 做身份关联核验。随后解包 exact `linux-hwe-7.0` diff，按实际 patch series 追踪 Task Storage map/helper、CAP_BPF/token、CAP_PERFMON、GPL-only helper 与 task-exit cleanup；并单独审计 signed source。此阶段不安装包、不修改 VM 配置、不 load/attach BPF。仅 nav 分支，不合并 main。


## 本轮 Ubuntu Security InRelease→Sources→linux-hwe-7.0 记录交叉验证（2026-11-27 / v0.3.313）

- 用户在 VM 对 https://security.ubuntu.com/ubuntu/dists/noble-security/InRelease 执行 gpgv --keyring /usr/share/keyrings/ubuntu-archive-keyring.gpg InRelease，得到 Good signature from Ubuntu Archive Automatic Signing Key (2018)；签名时间 Fri 27 Nov 2026 09:06:55 AM CST，签名 key fingerprint F6ECB3762474EDA9D21B7022871920D1991BC93C。
- 从已验签 InRelease 的 SHA256 段提取 main/source/Sources.xz 期望值，并执行 sha256sum -c，结果 Sources.xz: OK。因此 Sources 索引字节受已验证的 Ubuntu Archive InRelease 签名保护。
- 用户完整解压 Sources.xz 后提取 Package: linux-hwe-7.0 的完整 source record。记录版本精确为 7.0.0-44.44~24.04.1，Directory 为 pool/main/l/linux-hwe-7.0。该记录的 SHA256：
  - orig tarball：c6343795c8c7e4feff55f5b309365c8e0eaf49cd6abcb412e32315313f149536 / 254937830 bytes；
  - diff：ca52b58456be235c683de4638689e1837a86ec6ba19c97c398fc26af06941501 / 6551438 bytes；
  - .dsc：04d5f9aa67ffefe76a1cf476b5c05feb51a3aeee6844eb9cd4ec1f0878eedf3f / 6480 bytes。
- orig tarball 与 diff 的上述 SHA256 已与用户此前 VM 实测值逐字匹配；因此它们现在不仅匹配 .dsc 内部清单，也匹配由已验签 Ubuntu Archive InRelease 所保护的 Sources 索引记录。Sources record 中 .dsc 的期望 SHA256 已取得，但用户尚未提供本地 .dsc 的 sha256sum 输出；需要最后核对该 6480-byte 文件是否为 04d5f9aa...
- 当前结论：Ubuntu Archive InRelease 签名通过；Sources.xz 哈希通过；精确 source package 名称/版本/目录已确认；orig/diff 内容哈希与签名索引一致。结合此前 .dsc 的 uploader-key gpgv Good signature，来源链已大幅闭合；但本地 .dsc 文件哈希与 Sources 记录的最终逐字比对仍待完成，Launchpad uploader fingerprint/授权身份关联也仍待独立确认。
- 用户此前第一次提取索引时，awk 提前 exit 使 xz 管道收到 SIGPIPE，在 set -euo pipefail 下导致 shell 退出；已改为先完整解压 Sources.txt 再提取记录。该退出不是归档签名或索引完整性错误。
- 下一步：用户在源文件目录执行 sha256sum linux-hwe-7.0_7.0.0-44.44~24.04.1.dsc，确认值是否为 04d5f9aa67ffefe76a1cf476b5c05feb51a3aeee6844eb9cd4ec1f0878eedf3f；通过后将 source archive provenance gate 标记完成。之后进入 diff 解包与 BPF 相关 Ubuntu patch hunk 静态审计，并单独取回/验证 linux-signed-hwe-7.0 7.0.0-44 source package。此阶段不安装包、不修改 VM 配置、不 load/attach BPF。仅 nav 分支，不合并 main。


## 本轮 Ubuntu source descriptor 哈希与签名索引最终闭合（2026-11-27 / v0.3.314）

- 用户在 VM 对本地文件 linux-hwe-7.0_7.0.0-44.44~24.04.1.dsc 执行 sha256sum，结果 04d5f9aa67ffefe76a1cf476b5c05feb51a3aeee6844eb9cd4ec1f0878eedf3f，和已通过 Ubuntu Archive InRelease 签名保护的 noble-security Sources.xz 中 linux-hwe-7.0 / 7.0.0-44.44~24.04.1 source record 完全一致（6480 bytes）。
- 因此当前 linux-hwe-7.0 source package provenance 证据链闭合：Ubuntu Archive InRelease 验签 Good signature；Sources.xz 与 InRelease 中 SHA256 一致；Sources record 精确确认 source package/version/directory 与三项文件哈希；本地 .dsc 哈希与 Sources record 一致；此前 .dsc uploader key gpgv Good signature；orig tarball 和 diff 的实际 SHA256 与 Sources record 及 .dsc 内部声明一致。
- 信任边界仍需如实保留：uploader 公钥 UID/邮箱与 Launchpad profile 授权身份的独立关联尚未核实；但 Ubuntu Archive 的签名 InRelease→Sources 索引链已独立确认归档中的 .dsc 和源文件哈希。不能把未核实的 Launchpad 身份关联写成已完成。
- 进入下一阶段：对已验证的 6,551,438-byte Debian diff 执行只读解包/静态定位，先列出所有 BPF 相关 patch 文件和上下文，再逐个审查 Task Storage map/helper、CAP_BPF/token、CAP_PERFMON、GPL-only helper、task-exit cleanup 的 Ubuntu 变更。不得只凭 grep 命中直接下结论；需回到完整 patch hunk 与 upstream source context。并行准备 linux-signed-hwe-7.0 7.0.0-44 source package 的独立签名/哈希验证。此阶段不安装包、不修改 VM 配置、不 load/attach BPF。仅 nav 分支，不合并 main。

## Point-LIO ESEKF 状态语义与协方差适配路径审计（2026-11-29 / v0.3.340）

- 固定 upstream 97b0042e397ec71c327966abebff9b4b7e2c154a 的 common_lib.h 定义 state_input（24 DOF）和 state_output（30 DOF）两套 MTK 状态；字段顺序和切片索引已审计并记录在 docs/implementation/point_lio_jazzy_poc_baseline.md §11。实际模式由 use_imu_as_input 决定，默认 false 不是运行态证据。
- 固定 MTK SO3::boxplus 是右乘 R*Exp(delta_theta)；姿态误差在 IMU/body 局部坐标。ROS REP-103 的 pose covariance 使用 fixed-axis X/Y/Z 表示，必须用 J=diag(I,R_WI) 对完整 pose covariance（含 position/rotation cross terms）作坐标映射。
- get_f_input/get_f_output 显示 pos_dot=vel，故 vel 在 camera_init 世界系；output 模式 omg 对应右乘局部角速度状态，IMU 残差为 measured_gyro-omg-bg。ROS Odometry twist 必须在 child frame，不能直接复制世界系 vel。
- pointBodyToWorld 将 LiDAR 点先通过 R_IL*p_L+t_IL 变换到 IMU frame，再经 R_WI 和 p_WI 变换到 camera_init；发布的 body 位姿参考 IMU 原点，不应默认视为机器狗 base_link。
- 已给出 IMU→base_link lever-arm 位姿、速度和协方差 Jacobian 推导；base 线速度必须含 omega × r_IB。output 模式可从完整 30×30 covariance 通过 Jacobian 传播 pose/twist；input 模式没有独立 omg 状态，角速度 covariance 不能只靠 24×24 P 直接取得。
- 结论：数学上存在 adapter 路径，但现有 ROS2 patch 未实现 twist/covariance，且 IMU/LiDAR/base_link 标定、时间同步、P 有效性和自动化协方差测试仍未通过。不得把当前零 twist/零 covariance 当作有效数据；不接 EKF/Nav2，不启动真实设备，不发布运动指令。
- 本轮只读固定 upstream 源码与 ROS REP/消息语义；未构建、未运行节点、未改动 VM。仅 nav 分支；不创建新分支、不合并 main。


## Point-LIO Twist covariance Jacobian 与数值准入补充（2026-11-29 / v0.3.341）

- 在 POC §11.7 补充 output 状态下 IMU/body 与 base_link 两种 child frame 的 twist Jacobian。明确线速度世界系→child frame 旋转、姿态误差对 child-frame 速度的导数，以及 IMU→base lever arm 的 omega×r 项；twist covariance 必须通过完整 30×30 P 传播并保留姿态/速度/角速度 cross-covariance。
- 增加 Jacobian 有限差分/自动微分核验、边界用例、P finite/symmetric/PSD/量级检查、时间戳和姿态合法性检查要求。
- 固定 config/avia.yaml 是 Avia 示例，不是 MID-360 参数；其噪声参数不能未经设备规格、标定和真实数据验证直接沿用。
- 当前只完成数学推导和静态审计，尚未实现/测试 adapter；仍不发布完整可信 base_link odometry，不接 EKF/Nav2，不启动设备或运动控制。
- 本轮只读固定 upstream 源码与 ROS 消息/REP 语义；未构建、未运行节点、未改动 VM。仅 nav 分支，不创建新分支、不合并 main。


## robodog_localization_core 首个 reset coordinator 实现（2026-11-29 / v0.3.345）

- 新增独立 ROS-independent C++17 工程 `src/robodog_localization_core`，包含 CMake/CTest、package.xml、ResetCoordinator API、实现和 fake-backend 测试。
- 当前 API 支持 24 DOF input / 30 DOF output 两种状态维度；candidate 校验 state/covariance 尺寸、finite、协方差对称性与保守 LDLᵀ 半正定检查。
- ResetCoordinator 状态机包含 UNINITIALIZED、RESETTING、WAITING_FOR_INITIALIZATION、TRACKING、FAULTED；reset 先关闭输出，再按 filter state → covariance → context → readback 顺序提交。任何阶段失败进入 FAULTED，不回滚、不自动恢复；只有 initialization quality gate 通过才允许当前 epoch 输出。
- generation gate 仅允许 TRACKING 状态下的当前 epoch，拒绝旧 epoch。模式切换通过新 candidate 完整 reset，不复用旧 filter state/P。
- 测试已覆盖 24/30 DOF happy path、输出门控、过期 generation、提交阶段故障注入、重复 reset、初始化 Gate 失败、模式切换、维度/NaN/非对称/负方差/缺少 covariance provenance、FAULTED 禁止重试。
- **重要边界：本轮只写入 GitHub，未在本地/VM 编译或运行 CTest；不能声称代码已通过编译或测试。** FakeBackend 的 readback 目前只提供成功/失败 seam，尚未验证逐字段/逐元素真实回读；RST-05 并发队列竞争、RST-06 多线程并发调用、RST-09 对真实 IMU/scan/map context 的逐项清空、RST-12 等完整覆盖仍需后续补齐。
- covariance PSD 检查目前是无外部线代依赖的保守 LDLᵀ 实现，采用固定数值容差且不做 pivoting；后续必须用独立参考实现/随机矩阵测试核验，必要时引入经过审查的数值库。它不是生产 covariance 质量模型，也没有量纲/量级 Gate。
- 当前 candidate 的标定/初始化策略资格由显式布尔门控表示，尚未引入逐字段 provenance、设备身份和 calibration hash 结构；生产模式仅允许 ApprovedProfile + static_calibration_valid + initialization_policy_valid 为 true。后者只表示初始化策略/配置已就绪，不表示新 epoch 样本已经初始化；实际样本质量必须在 WAITING_FOR_INITIALIZATION 阶段通过 complete_initialization Gate。上述标志目前由调用者负责提供，不能视为真实标定验证。
- Backend 回调在 coordinator mutex 保护期间执行；backend 实现不得重入同一 coordinator。后续可评估 barrier/executor 设计以减少锁持有时间并补充并发测试。
- 未接入 ROS 2、Point-LIO、robot_localization、传感器 SDK、Gazebo 或 Lite3；未启动节点、未发布 Odometry/TF/运动指令；未修改用户 VM。
- 下一步先补齐纯逻辑测试：独立 PSD oracle 与边界矩阵、readback mismatch、逐阶段故障/上下文哨兵、并发 reset 与 generation fencing；再在用户 VM 执行 standalone CMake/CTest 验证，确认后才进入 ROS adapter。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；固定 Point-LIO pin 不变。

## Estimator epoch fresh-state policy 冻结（2026-11-29 / v0.3.344）

- 已冻结项目受控 adapter 的 estimator epoch fresh-state policy，文档：docs/localization/estimator_epoch_fresh_state_policy.md。
- 将 reset 字段来源划分为 validated static calibration/configuration、new-epoch measurement initialization、synthetic test fixture 三类；未知来源一律为 UNINITIALIZED。
- 两种模式分别定义：input 24DOF 不含 omg/acc，角速度只能来自新 epoch 的时序对齐 gyro 与 bg；output 30DOF 的 omg/acc 必须来自通过轴向/单位/时间/设备身份检查的新 epoch IMU 初始化。
- position 仅作为新 local camera_init 原点；orientation 从新 epoch 初始化，重力只能约束 roll/pitch，可信 yaw 需要独立 heading 来源；LiDAR→IMU 外参仅允许加载设备匹配且有 hash 的已验证标定。
- velocity 零值仅为 nominal seed，不构成有效速度或发布许可；gravity/bg/ba 估计不跨 epoch 继承。IMU processor、clock mapping、时间游标、队列、scan/map、初始化窗口全部重建。
- 非活动 filter 标记 INVALID_FOR_USE；任何模式切换均要求完整重新初始化，禁止复用缓存 x/P。
- 上游硬编码 covariance prior 不作为生产标定。生产激活必须有设备适用、单位/统计含义/来源和验证证据齐全的版本化 prior；缺失时只允许 test-only / non-publishing 实验。
- 本轮只冻结设计政策，未新增 C++ 实现或测试，未构建/运行 ROS、未连接传感器/运动控制。RST-01..RST-12 仍未实现/未运行。
- 下一步：实现 ROS-independent C++17 reset coordinator 与 filter/context injection seams，增加 generation fencing、readback 和故障注入，先完成 fake-seam RST-01..RST-12；固定 Point-LIO pin 仍不修改。
- 仅 nav 分支；不创建新分支、不合并 main；不触碰用户 VM 工作区。

## Point-LIO ESEKF covariance 生命周期与 reset 一致性审计（2026-11-29 / v0.3.342）

- 固定 Point-LIO upstream 97b0042e397ec71c327966abebff9b4b7e2c154a 的 P 初始化为源码硬编码先验：input P 为 0.1I（gravity 1e-4，bias 1e-3）；output P 为 0.01I（gravity 1e-4，bias 1e-3）。不是 MID-360/Lite3 实测标定协方差。
- ESEKF predict 使用 P=F P F^T + Q dt²；input/output Q 的非零状态块和参数名已审计，但配置未说明完整单位/统计含义。dt² 与连续白噪声 dt 离散项的适用条件不同，必须先闭合噪声建模假设，不能直接判定对错。
- 两种动态测量 update 的 maximum_iter 均固定为 1；LiDAR/IMU update 使用简化 covariance update 和直接 inverse，未发现统一的 finite/symmetry/PSD/condition-number checks、Joseph form 或更新后对称化。
- LiDAR measurement noise 当前是统一 scalar laser_point_cov；cov_p/cov_R 动态权重代码在固定源码中注释掉。output IMU update 的 HPHT 也直接 inverse。
- SO(3) 右乘 boxplus 状态注入后未发现显式 covariance tangent reset Jacobian。必须基于固定误差定义推导并数值验证。
- **高优先级缺陷：rosbag reset 分支重置活动滤波器 P，却只重置临时 state_in/state_out 变量，没有调用 kf_input.change_x()/kf_output.change_x()。固定 src 全量检索未发现这些临时变量被回写 filter。首帧只重新设置部分 rot/gravity/acc，旧 pos/vel/omg/bias/extrinsic 可能保留，形成“旧状态 + 新先验协方差”。修复前不得把 reset 后 P 当作有效协方差。**
- Avia YAML 与 parameters.cpp 默认噪声参数差异显著；没有 MID-360 covariance profile。必须建立实际参数快照、单位/统计解释、Allan variance/静止数据/点云残差和 NEES/NIS/Monte Carlo 一致性验证。
- 本轮只做固定上游源码静态审计与文档记录，未改上游算法代码、未构建、未运行节点、未触碰 VM/硬件。仅 nav 分支，不创建新分支、不合并 main。
- 下一步：先设计并实现 reset atomicity 修复测试（只在本项目受控 adapter/fork 评估，不直接改第三方固定 pin）；再完成 SO(3) covariance reset Jacobian 推导和测试；再增加 covariance health checks；最后才允许噪声标定与 adapter 原型。


## Point-LIO Reset atomicity contract 与测试设计（2026-11-29 / v0.3.343）

- 已只读盘点 nav 分支 tree：当前没有 Point-LIO estimator adapter、ESEKF 类型封装或 localization reset implementation；因此没有可直接修复/集成测试的本项目目标代码。固定 Point-LIO upstream pin 保持不变，不直接修改第三方源码。
- 测试基础已确认：navigation/ubx_rtcm_stream 是独立 C++17/CMake/CTest 工程，现有测试覆盖 fake transport、生命周期状态机、并发竞争和故障边界；robodog_gnss_transport 使用 ament_cmake_gtest；GNSS quality/time 包有 pytest 测试目录。以上只作为测试组织方式参考，不把定位逻辑塞入 GNSS transport。
- 已在 docs/implementation/point_lio_jazzy_poc_baseline.md 新增 §13，定义 estimator epoch reset contract、reset barrier、完整 x/P 与 ancillary context 重置范围、TRACKING/RESETTING/WAITING_FOR_INITIALIZATION/FAULTED 状态机、失败 fail-closed 语义及 RST-01..RST-12 测试矩阵。
- Reset 必须同时覆盖 input 24DOF/24×24 与 output 30DOF/30×30 两套状态模型；状态、协方差、IMU processor、input_in/时间游标、初始化窗口、scan/点云队列、map 状态、输出 generation 必须属于同一新 epoch。模式切换时非活动 filter 不得静默复用旧状态。
- 关键并发结论：change_x() 与 change_P() 两次 API 调用本身不能未经证明就声称是底层原子事务。项目 adapter 必须在统一 barrier/生命周期锁下关闭输入和输出，完成完整状态/P/context 提交与 readback；任一步失败进入 FAULTED，保持输出关闭，不回滚到未经证明一致的旧状态。
- 测试矩阵覆盖非零哨兵 x/P、x/P 不一致检测、每个提交步骤故障注入、并发/旧 generation 队列、重复 reset、首帧初始化、use_imu_as_input 模式切换、时间/缓存/map 清理、NaN/Inf/非对称/非 PSD prior、FAULTED recovery，以及 input/output 双模式回归。
- 本轮只完成静态盘点与文档设计：没有新增测试代码，没有执行 build/CTest/pytest，没有启动 ROS/传感器/运动控制，没有修改固定 Point-LIO 源码。Reset 修复与测试 Gate 仍为 **未实现 / 未运行**。
- 下一步：冻结 input/output 两种模式的 fresh-state policy（区分默认状态、可信静态标定重载、必须重新初始化的估计量）；随后定义纯 C++17 reset coordinator 与 fake filter/context seams，实施 RST-01..RST-12 故障注入测试。先完成该 Gate，再做 SO(3) covariance tangent reset Jacobian；最后才做 covariance health checks、噪声一致性和 adapter prototype。
- 仅 nav 分支；不创建新分支、不合并 main；不触碰用户 VM 工作区，不执行安装/clone/build/ROS 节点或任何运动命令。



## ResetCoordinator VM 首轮通过与 readback/并发回归扩展（2026-11-29 / v0.3.346）

- 用户在 VM 的 `nav` 分支执行 `git pull --ff-only origin nav`，成功 fast-forward 至修复提交 `9fdfb85`；随后 standalone CMake 配置、编译成功，CTest `reset_coordinator_tests` **1/1 passed，0 failures**。因此 RST-06「WAITING_FOR_INITIALIZATION 时拒绝再次 reset」修复已由用户 VM 实际验证。
- 用户工作区仍有未提交的 `.gitignore` 修改、内核审计源码/patch/日志目录和导航构建日志；本轮未清理、覆盖或提交这些文件。
- 在 `nav` 分支扩展 FakeBackend readback：记录实际提交的 mode/state/covariance/epoch，并逐项与预期值比较；新增 state、covariance、epoch 三类 readback mismatch 测试，要求 reset 失败并进入 FAULTED、输出保持关闭。
- 新增 8 个线程同时调用 reset 的竞争测试，要求恰好一个调用成功建立 pending epoch，其余调用被串行化后拒绝；初始化成功后只接受当前 generation，拒绝旧 generation。CTest target 显式链接 `Threads::Threads`。
- 上述 readback mismatch 与并发测试目前仅已写入 GitHub `nav` 分支，**尚未由用户 VM 拉取、编译或运行**；不能提前标记通过。FakeBackend 的实际值比对仍不等于真实 ESEKF/backend 的硬件/线程安全 readback 验证。
- 下一步：用户 VM 拉取最新 `nav` 并重新执行 standalone CMake/build/CTest；若通过，再补充 backend 部分提交故障后的 context sentinel/清理顺序验证，以及独立 PSD oracle/随机矩阵测试。完成纯逻辑 Gate 后才进入 Point-LIO adapter；不接入运动控制。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不改动固定 Point-LIO upstream pin；不触碰 VM 中未提交资料。


## Readback/并发测试首次 VM 编译阻塞及修复（2026-11-29 / v0.3.347）

- 用户拉取至 `a0c2383` 后，CMake 配置成功并检测到 pthread；测试源文件编译失败，原因是两个测试标签将字符串字面量与 `const char*` 直接使用 `operator+` 拼接。
- 编译失败后用户继续执行了 CTest；由于旧测试可执行文件仍存在，CTest 显示 1/1 passed 和 repeat 100 passed。**这些结果运行的是旧二进制，不包含本轮新增 readback mismatch/并发测试，必须判定为无效的新测试验证证据。**
- 已在 `nav` 分支将两处标签拼接修正为 `std::string(...)+mismatch`，提交 `1788e2b`。尚未由用户 VM 拉取和重新构建，状态为 **修复已提交，验证待执行**。
- 下一次验证必须确保 build 成功后才运行 CTest；建议先删除独立 /tmp build 目录，避免任何旧可执行文件残留造成误判。该目录是本工程专用临时构建目录，不涉及仓库工作区：
  `rm -rf /tmp/robodog_localization_core_build`，随后重新 cmake configure/build，确认 build exit code 为 0，再运行 CTest 与 100 次重复。
- 仅 `nav` 分支；不创建新分支、不合并 `main`；不触碰用户 VM 工作区中的未提交审计资料。


## Readback/并发回归 VM 验证通过；context/PSD 独立测试扩展（2026-11-29 / v0.3.348）

- 用户 VM 已拉取修复提交 `1788e2b`（本次 fast-forward 到 `c04c3c3`），删除独立临时构建目录后重新执行 CMake 配置与完整编译；测试可执行文件存在，CTest 首轮 `reset_coordinator_tests` 1/1 passed。随后用户执行重复测试，输出连续全部通过。由此 readback state/covariance/epoch mismatch 和 8 线程 reset 竞争测试获得有效 VM 编译/运行证据；此前旧二进制运行的结果不计入本次证据。
- 新增 context 生命周期 sentinel 回归：FakeBackend 记录 state→covariance→context→readback 顺序，并检查 IMU processor generation、timestamp cursor、initialization window、scan queue、map generation 均在 readback 前清零；新增 context 部分清理失败注入，要求 coordinator 进入 FAULTED、输出关闭，且不继续 readback。该测试只验证 fake seam 合约，不证明真实 Point-LIO context 已清理。
- 新增独立 covariance PSD oracle 测试：测试侧实现 Jacobi 对称特征值算法，与生产 LDLᵀ 检查独立；使用固定 seed 对 24/30 DOF 的多组 Gram 矩阵 (A^T A) 做 PSD 接受验证，并覆盖 zero/rank-one 半正定边界及正对角但含负特征值的已知不定矩阵拒绝。新增 CTest target `covariance_psd_oracle_tests`。
- 新增文件/修改：`test/test_covariance_psd.cpp`、`test/test_reset_coordinator.cpp`、`CMakeLists.txt`。提交链：context sentinel `16559f0`；PSD oracle `0b4232d`；换行修复 `e682f24`、`4f0b73b`；CTest 注册 `cc0b973`。以上新增测试尚未由用户 VM 拉取、编译或执行，状态为 **代码已提交，VM 验证待执行**。
- 下一步用户 VM 必须清空独立 /tmp build 目录后重新配置/编译，确认两个 CTest target 均为本次新构建，再运行 CTest 和重复测试。若 Jacobi oracle 与生产 LDLᵀ 出现分歧，先定位算法/数值容差原因，不放宽断言。
- 纯逻辑 Gate 通过后，才进入 ROS 2/Point-LIO adapter 设计与实现；当前仍未接入 ROS、Point-LIO、robot_localization 或真机，未发布 Odometry/TF/运动指令。仅 `nav` 分支；不创建分支、不合并 `main`；固定 Point-LIO pin 不变；不触碰 VM 未提交资产。


## Context sentinel 与独立 PSD oracle 的 VM 验证通过（2026-11-29 / v0.3.349）

- 用户上传的完整 VM 执行记录确认已从 `c04c3c3` fast-forward 至 `59cad32`，先删除独立临时 build 目录，再完成全新 CMake configure 和完整编译；两个测试可执行文件均成功链接。
- 首轮 CTest：`reset_coordinator_tests` **Passed**；`covariance_psd_oracle_tests` **Passed**；总计 **2/2 passed，0 failures**。
- 用户随后执行 `ctest --repeat until-fail:100`；日志中两个测试均进入 repeat 序列且均通过，最终 **100% tests passed，0 failures**。本轮测试输出来自全新构建，不存在旧二进制误判问题。
- 本次实际验证范围：FakeBackend context sentinel 清理顺序与部分清理失败 fail-closed；state/covariance/epoch readback mismatch；8 线程 reset 竞争；Jacobi 独立特征值 oracle 与生产 LDLᵀ 对 24/30 DOF Gram、zero、rank-one、已知 indefinite 矩阵的交叉检查。
- 结论：`robodog_localization_core` 的**独立纯逻辑回归阶段达到当前 Gate**，可以进入 ROS 2 adapter/Point-LIO 集成原型。该结论不代表真实 Point-LIO filter/context 已经实现统一 reset，也不代表真实 ESEKF readback、传感器时间队列、ROS executor 并发或真机安全已验证。
- 下一阶段优先建立 ROS 2 lifecycle/adapter 边界和可替换 backend seam：输入/输出门控、epoch/generation 消息隔离、状态与协方差维度转换、时间/队列/map context 清理、底层 readback、故障状态发布。先实现不发布运动命令的 adapter prototype 和 ROS 2 单元/集成测试，再针对固定 Point-LIO pin 编写具体 backend；禁止将 FakeBackend 结果冒充 Point-LIO 验证。
- 用户记录中的第二条重复命令是 `--repeat until-fail:100`，不是 `--output-on-failure:100`；重复测试已实际运行。固定 Point-LIO upstream pin 不变；仅 `nav` 分支；不创建新分支、不合并 `main`；不触碰 VM 未提交审计资产。


## Nav2 Coordinator→Arbiter 授权协议 v1 纯逻辑核心（2026-12-10）

- 在 `src/robodog_bringup/scripts/coordinator_protocol_core.py` 新增 ROS-independent 协议校验器，当前传输载体暂定 `std_msgs/msg/String` JSON。协议字段固定为 `version`、`coordinator_epoch`、`sequence`、`source`、`action_type`、`goal_uuid`、`phase`、`authorized`。
- 校验器严格拒绝缺失/额外字段、非法 JSON、未知版本、非字符串/超长 epoch 或 UUID、bool/负数 sequence、非法 source/action/phase、错误授权组合；授权只允许 executing，且导航 Action 只能选择 nav、Dock/Undock 只能选择 docking。
- 每个 coordinator epoch 必须先发 canonical idle bootstrap（source=none、authorized=false、action_type=none、空 UUID、phase=idle）；同一 epoch 的 sequence 必须严格递增。切换 epoch 必须重新 bootstrap，已退役 epoch 不可重新激活。任何输入校验失败、重复/倒退 sequence 或退役 epoch 消息均立即撤销当前 source。
- 新增 `tests/test_coordinator_protocol_core.py`，覆盖四类 Action/source 对应、撤销、非法字段/类型、source-action 不匹配、非 executing 授权、重复/乱序 sequence、epoch 切换与旧 epoch 延迟消息、畸形 JSON、字段集合错误。
- CMake 已安装协议 core 文件并注册 pytest target `test_coordinator_protocol_core`。提交：协议 core `0a287da`；测试 `4de5625`；CMake 注册 `606ce16`。
- **验证状态：仅已写入 GitHub nav 分支；尚未由用户 VM 拉取、构建或运行 pytest/CTest。** 当前没有实现 Coordinator ROS 节点，也没有修改 Arbiter 的裸字符串解析端；协议 core 尚未接入实际消息链。不得将本次纯逻辑文件提交描述为运行时授权已完成。
- 安全边界：epoch/sequence 机制用于拒绝延迟、重复和跨会话旧消息，不是发布者身份认证或 DDS 安全策略。ROS graph 权限、QoS/lifespan、节点崩溃与重启时序仍需在 adapter/integration 阶段验证。
- 下一步先由用户 VM 拉取 nav 分支并运行新测试；通过后再实现 Gateway 状态解析与统一 Coordinator 决策 core，随后才接入 ROS Coordinator Adapter 和 Arbiter 协议端。保持 Arbiter 不加入 Mock Launch，不发送运动目标。

## Nav2 Coordinator、速度授权与 Footprint 门控集成回归通过（2026-12-12）

### 本轮实现

- 新增 ROS-independent `CommandCoordinatorCore`，负责解析 Action Gateway 状态、维护当前操作身份和授权状态，并生成 Coordinator 协议消息。
- 新增 ROS 节点 `command_coordinator.py`，将 Gateway 操作状态转换为统一的速度授权协议。
- 新增 `CmdVelProtocolAuthorityCore`，将 Coordinator 协议校验、速度来源授权、输入速度缓存和 lease 状态组合起来。
- 增加操作身份隔离：操作身份由 `(coordinator_epoch, source, action_type, goal_uuid)` 确定。同一操作的 heartbeat 保留有效速度缓存；新目标、新 Action 或新 epoch 清除旧速度缓存，防止同一 source 下旧目标的速度被新目标复用。
- 增强 Coordinator 时间输入校验：拒绝非有限时间值和非法 timeout；时间异常时撤销授权。
- 增加 Footprint 消息校验、连续有效消息计数、freshness 管理和运动门控：
  - 检查 frame、时间戳、点坐标有限性、顶点数量、边长度、面积和多边形自交。
  - Footprint 必须连续收到规定数量的有效消息才能 READY。
  - Footprint 失效或超时后清除速度缓存并关闭运动输出。
  - Footprint 从未就绪恢复为 READY 后，必须重新取得授权并收到新的速度命令，不能恢复旧缓存速度。
- `cmd_vel_arbiter.py` 接入 Footprint 门控；默认 Footprint frame 为 `odom`，有效消息数量要求为 2。
- 三个 Navigation、Docking、Undocking authority integration tests 增加 Footprint 测试发布器，使用独立 ROS Domain 93、94、95。
- CMake 增加上述 core、节点及测试注册；集成测试 PYTHONPATH 同时包含 `scripts` 和 `tests`，解决测试辅助模块导入路径问题。

### 本轮验证结果

- `py_compile` 和 `git diff --check` 检查通过。
- Footprint freshness、message validator、stream、motion gate 等核心测试已纳入 CTest。
- Navigation authority integration：独立运行通过。
- Docking authority integration：独立运行通过。
- Undocking authority integration：独立运行通过。
- Docking Action Proxy 与三个 authority integration tests 联合顺序运行通过。
- 完整执行：

  `colcon test --packages-select robodog_bringup --executor sequential`

  最终 `colcon test-result --verbose` 报告：

  **595 tests, 0 errors, 0 failures, 0 skipped。**

- 当前 CTest 注册数量为 17 个测试目标；595 是 pytest/CTest 测试结果汇总数量，二者统计层级不同。

### 当前软件验证结论

- Coordinator 协议、操作身份隔离、速度来源授权和 Footprint 门控的核心逻辑已有自动化测试覆盖。
- Navigation、Docking、Undocking 的授权集成路径已有独立 ROS Domain 软件集成测试。
- `robodog_bringup` 当前完整软件测试套件通过。
- 以上结果是 Ubuntu 24.04、ROS 2 Jazzy、VMware 软件环境中的测试证据，不代表真实机器狗运动安全已经验证。

### 尚未完成的验证与风险

- 尚未在真实机器狗上验证 Footprint 来源、几何精度、frame、时间戳和更新频率。
- 尚未验证真实 LiDAR、RTK、两路普通 2D 摄像头与机器人 TF/里程计之间的时间同步和坐标一致性。
- 尚未验证真实底层运动控制器、急停、硬件故障响应和实际速度输出链路。
- 尚未完成真实机器人环境下的导航、避障、制动距离和动态障碍物测试。
- ROS Domain 隔离的集成测试不能替代真实 DDS 网络、节点重启、进程崩溃和硬件通信故障测试。
- VMware mock 环境的测试结果不得直接外推为 Orin 或真实机器人上的性能、安全和实时性结论。

### 下一步

1. 对 Coordinator、Arbiter、Action Gateway、Docking Proxy 和 Footprint gate 的实际 ROS topic/action 连接进行一次整体静态审查。
2. 在隔离 ROS Domain 中补充最终 `/cmd_vel` 输出链路测试，覆盖无授权、授权撤销、Footprint 丢失、输入速度过期和 lease 过期时的零速度输出。
3. 核对 `nav2_mock_bringup.launch.py` 的节点启动、topic remapping、QoS 和参数，确保 mock launch 与生产授权链路边界清晰。
4. 更新导航系统总体架构和接口文档，明确真实硬件尚未接入的接口。
5. 保持 `nav` 分支，不擅自创建分支、合并 main、提交或推送；保护现有未提交代码、日志和审计文件。


## VMware 虚拟机下偶发 ROS 2 发布延迟：降级为待真机验证（2026-12-20 / v0.3.376）

- 用户决策：当前项目优先完成完整导航软件的设计、开发、集成和分层验证。不得因 VMware 虚拟机中极个别、非严重且短时间无法解释的异常数据，长期中断导航主线。
- 现象记录：模拟器 `/odom` 发布曾出现约 317–329 ms wall-time 异常，线程 CPU 时间约 0.22–0.25 ms；后续专项追踪捕获过一次约 8.131 ms 的 RMW 发布调用；另一次 600 s 采样中捕获的 1.25–1.30 ms 长尾，约 1.15 ms 为 Linux guest off-CPU 时间。
- 已确认范围：`/odom` 对应的 DataWriterImpl 已映射；部分普通 Fast DDS 锁及 History 子阶段没有显示出足以解释上述长尾的持续耗时。调度采样显示部分较小长尾与 guest 内线程切出重叠。
- 未确认事项：尚未证明 317–329 ms、8.131 ms 异常的具体根因；不能据此认定 Fast DDS 缺陷、VMware vCPU 暂停或真实机器人环境存在同样问题。
- 证据边界：以上仅为 Ubuntu 24.04、ROS 2 Jazzy、VMware x86_64 虚拟机环境的软件观察，不作为真实 ARM64/Orin、传感器、底盘实时性或安全验证证据。
- 处理策略：暂缓继续扩大 bpftrace/perf/反汇编调查，不修改 Linux 调度、DDS 或 Nav2 参数。此类异常列为低优先级待验证问题；只有在频繁复现、影响导航功能或安全，或在真机上再次出现时，才重新开展专项根因分析。
- 主线恢复：优先完成 Coordinator、Action Gateway、CmdVel Arbiter、Footprint Gate、Velocity Smoother、Collision Monitor 的实际运行时连接核验；补齐从授权速度输入到最终 `/cmd_vel` 的端到端集成测试，再推进完整 Mock Navigation E2E 验证。
- 状态：低优先级，待真机验证；不得阻塞导航软件开发。


## Nav2 Mock Lifecycle Manager Bond 自动恢复卡滞：降级为待受控复现/真机验证（2026-12-20 / v0.3.377）

- 运行事件：Mock Bringup 首次启动时 Lifecycle Manager 曾成功激活全部 managed nodes，日志明确出现 `Server bt_navigator connected with bond` 和 `Managed nodes are active`。运行约 47 分钟后，Lifecycle Manager 检测到 `bt_navigator` heartbeat 丢失，执行全体节点 reset，并进入自动恢复。
- 恢复日志：自动恢复重新配置节点并开始激活；日志到达 `Activating bt_navigator`、BT Navigator 输出 `Activating` 和 `Creating bond`。后续日志未出现 `Server bt_navigator connected with bond`、`Activating docking_server` 或 `Managed nodes are active`。当前观察到 docking_server 为 inactive。
- Lifecycle Manager GDB：恢复线程 TID 12313 的调用栈为 `checkBondRespawnConnection()` → `startup()` → `changeStateForAllNodes()` → `changeStateForNode()` → `LifecycleServiceClient::change_state()` → `spin_until_future_complete_impl()`。确认恢复流程阻塞在生命周期 change_state 客户端等待 future 的阶段。
- 节点身份边界：当前安装的 Nav2 二进制没有可用调试符号，`node_name` 无法从 GDB 局部变量读取；尝试读取调用寄存器也未得到有效字符串。因此不能仅凭调用栈断言阻塞对象就是 bt_navigator。根据恢复日志顺序，bt_navigator 是优先怀疑对象，但具体等待哪个节点仍未证实。
- BT Navigator GDB：采样时 executor 线程位于 `rmw_wait()` / `Executor::wait_for_work()`，未发现正在执行的生命周期激活回调。该采样不能证明先前 change_state 请求是否送达，也不能证明服务端响应是否成功返回。
- 服务图核验：`/bt_navigator/change_state` 与 `/bt_navigator/get_state` 均发现 1 个客户端和 1 个服务端。`ros2 node info` 确认 Lifecycle Manager 持有这两个服务的客户端，BT Navigator 提供相应服务端。服务端点存在只证明 ROS Graph 发现关系，不证明具体请求/响应成功。
- 服务状态核验：对 `/lifecycle_manager_navigation/is_active` 的有界调用已提交请求但 6 秒超时（exit 124）；`/bt_navigator/get_state` 成功返回 `active [3]`。这说明管理器服务响应异常与 BT Navigator 生命周期状态查询正常可以同时存在。
- 故障定性：Ubuntu 24.04、ROS 2 Jazzy、VMware x86_64 Mock 环境中的 Lifecycle Manager Bond 自动恢复异常；恢复线程长期等待某个生命周期 change_state 服务请求完成，后续节点激活未完成。具体请求目标、请求是否送达、服务端是否处理及响应为何未完成，均未确认。
- Docking 边界：首次启动曾成功激活 docking_server；本次恢复后观察到其 inactive。当前证据支持把它作为恢复流程未完成的后续现象，不应归因于 dock database warning，也不能据此判断 Docking Server 本身存在配置缺陷。
- 处理策略：停止本轮 VMware 底层排查，不再扩大 GDB、寄存器、反汇编、bpftrace、perf 或 DDS 内部调查。该问题列为 VM-only、低优先级待受控复现/真机验证项；不得将其归因为 Fast DDS 缺陷，不得外推为 Orin 或真机故障。
- 运行安全边界：未发送 Navigate/Dock/Undock goal；不对现有 Domain 92 执行 lifecycle transition 或重启；保持 `enable_motion=False`。后续如需复现，应在用户授权后使用独立 ROS Domain 和受控启动流程。
- 主线恢复：优先完成 Coordinator、Action Gateway、CmdVel Arbiter、Footprint Gate、Velocity Smoother、Collision Monitor 的实际连接与安全行为验证；随后完成 Docking/Undocking 独立验证和分层 Mock Navigation E2E。当前生命周期自动恢复异常不得被标记为通过，也不阻塞其他可独立验证的软件工作。


## Collision Monitor 独立 PolygonStop 与传感器超时测试通过（2026-12-20 / v0.3.378）

- 测试环境：Ubuntu 24.04、ROS 2 Jazzy、VMware x86_64；使用独立 `ROS_DOMAIN_ID=97` 和 namespace `/cm_stop_test`，未连接 Mock 底盘或真实运动控制器。
- 测试配置：独立 Collision Monitor + Lifecycle Manager，`use_composition=False`、`use_sim_time=False`、`base_frame_id=base_link`、合成 LaserScan frame 为 `base_link`、`base_shift_correction=false`；速度输入 `cmd_vel_in`，输出 `cmd_vel_out`；PolygonStop 为前方矩形区域，`min_points=4`；`source_timeout=1.0s`、`stop_pub_timeout=2.0s`。
- CLEAR_PATH：无障碍输入，末端采样 5 条，5 条均输出非零速度，线速度 0.10 m/s，PASS。
- OBSTACLE_STOP：合成障碍物进入 PolygonStop，末端采样 5 条，5 条均输出零速度，PASS。Launch log 明确记录 `Robot to stop due to PolygonStop polygon`。
- OBSTACLE_CLEAR：移除障碍物，末端采样 5 条，5 条均恢复非零速度 0.10 m/s，PASS。Launch log 记录 `Robot to continue normal operation`。
- SCAN_TIMEOUT：停止 LaserScan 发布并超过 source timeout，末端采样 3 条，3 条均为零速度，PASS。Launch log 明确记录 `Robot to stop due to invalid source`。
- SCAN_RECOVERY：恢复 LaserScan 发布，末端采样 5 条，5 条均恢复非零速度 0.10 m/s，PASS。
- 本轮汇总：**5/5 PASS，测试脚本退出码 0**。独立 Lifecycle Manager 成功建立 Collision Monitor Bond 并报告 managed nodes active。
- 清理确认：重新连接 VM 后，Domain 97 ROS Graph 为空；进程列表中不再存在独立测试 Collision Monitor/Lifecycle Manager。原 Domain 92 的 Collision Monitor PID 12032 保留，未终止、未修改。
- 验收边界：本轮只验证独立 PolygonStop 的基本几何停止、障碍清除恢复、LaserScan source timeout 和数据恢复；未测试生产配置中的 FootprintApproach、动态 footprint、预测碰撞、TF 时间偏差、制动距离或真实机器人响应。测试窗口没有覆盖 stop_pub_timeout 到期后的长期停止发布行为。
- 文件边界：测试 YAML、Python 驱动脚本及 Launch log 均位于 `/tmp`；未修改生产 `nav2_mock_params.yaml`，未增加仓库测试文件。本轮没有发送 Navigate/Dock/Undock goal，也没有连接任何底盘运动输出。
- 下一步：在独立 ROS Domain 中测试生产配置所用的 FootprintApproach，覆盖动态 Footprint、LaserScan、TF/odom 时间戳、预测碰撞触发和解除；与本轮 PolygonStop 测试分开验收。仅 `nav` 分支，不擅自提交或推送，不覆盖现有未跟踪文件。


## Collision Monitor FootprintApproach 动态预测测试通过及 Footprint 失效安全边界（2026-12-20 / v0.3.379）

- 测试环境：Ubuntu 24.04、ROS 2 Jazzy、VMware x86_64；独立 ROS_DOMAIN_ID=97，namespace=/cm_approach_test。独立 Collision Monitor + Lifecycle Manager，未连接 Mock 底盘或真实运动控制器。
- 配置：FootprintApproach action_type=approach，time_before_collision=1.2s，simulation_time_step=0.1s，min_points=6，base_shift_correction=true，source_timeout=1.0s；使用动态 Footprint、合成 LaserScan、odom->base_link TF 和 0.25m/s 输入。
- CLEAR_PATH：无障碍，输出 0.25m/s，PASS。
- NORMAL_FOOTPRINT_APPROACH：正常 Footprint 前缘 0.22m，障碍物在预测路径内，输出降低至 0.166667m/s，PASS。
- EXPANDED_FOOTPRINT_APPROACH：扩大 Footprint 前缘至 0.34m，输出进一步降低至 0.0625m/s，PASS。证明动态 Footprint 更新影响预测避障结果。
- APPROACH_RECOVERY：障碍物清除，输出恢复至 0.25m/s，PASS。
- SCAN_TIMEOUT：LaserScan 超过 1.0s 未更新，输出变为零，PASS。
- SCAN_RECOVERY：LaserScan 恢复，输出恢复至 0.25m/s，PASS。
- 本轮功能测试汇总：**6/6 PASS，FUNCTIONAL_RESULT=PASS，测试程序退出码 0**。CollisionMonitorState 观察到 FootprintApproach action_type=3，以及正常状态和 invalid source 状态。
- Footprint staleness characterization：停止发布新 Footprint 约 1.5s，输出仍为 0.166667m/s，没有自动归零。
- Footprint TF failure characterization：发布无法转换的 frame，日志反复报告 No Transform available；观察窗口内输出仍为 0.166667m/s，没有因 Footprint TF 失败独立触发停止。可能仍使用先前有效 Footprint；本测试不能证明旧几何会永久保留。
- 安全结论：独立 Collision Monitor 的 FootprintApproach 功能测试通过，但 Footprint 不刷新或 TF 无效时不应依赖 Collision Monitor 独立 fail-safe。必须验证 CmdVel Arbiter Footprint Gate 能够识别 Footprint freshness/validity 故障，并阻止最终速度输出。
- 验收边界：本轮是合成输入和静止 TF 条件下的 VM 软件测试；未覆盖真实传感器时间同步、运动中 TF、真机 Footprint 几何、预测制动距离及硬件安全。
- 文件边界：测试配置、驱动脚本与 Launch log 位于 /tmp；未修改生产 nav2_mock_params.yaml 或仓库运行时代码；Domain 92 未修改，未发送 Navigate/Dock/Undock goal。
- 下一步：在独立 ROS Domain 中联合验证 Footprint Gate、CmdVel Arbiter 和 Collision Monitor：Footprint 正常时允许授权速度；Footprint 超时、无效几何、TF/输入数据失效时撤销运动输出；Footprint 恢复后必须重新满足有效消息门控并重新获取速度命令。随后继续最终 /cmd_vel 安全链路验收。

## Footprint Gate ROS 无效消息故障注入与 Core 回归通过（2026-12-20 / v0.3.381）

- Core 回归：用户 VM 在 ROS 2 Jazzy / Ubuntu 24.04 环境运行 FootprintMessageValidator、FootprintFreshnessCore、FootprintStreamCore、FootprintMotionGateCore 四组测试，**76/76 passed，0.09s**。
- ROS 集成：独立 Domain 96，复用 ActionGateway、CommandCoordinator、CmdVelArbiter 和 fake internal navigation action server；未连接 Mock 底盘或真实运动控制器。
- 原有 publisher outage 测试与新增 `test_invalid_footprint_messages_fail_closed` 均通过：pytest **2/2 passed，5.99s**；CTest **1/1 passed，6.69s**；退出码 0。测试结果目录累计 311 tests、0 errors/failures/skipped（累计计数，不代表本次运行了 311 项）。
- 五种无效 ROS PolygonStamped 注入均通过：错误 frame（unexpected_frame_id）、过期时间戳（stale_stamp）、未来时间戳（future_stamp）、点数不足（too_few_points）、自相交几何（self_intersecting_polygon）。在授权和速度输入保持有效时，Arbiter 报告拒绝原因、关闭 Footprint Gate 并将 `/cmd_vel_selected` 六个分量置零。
- 每次故障恢复均重新收到两条有效 Footprint、收到 READY 后的 Coordinator 授权，并重新发送速度命令；旧速度缓存没有被重放。Domain 96 测试后 ROS Graph 为空。
- 验证范围：Footprint ROS 订阅回调的消息校验、Arbiter motion gate 和最终选定速度输出。**尚未验证**经过 Velocity Smoother 和 Collision Monitor 后最终 `/cmd_vel` 的端到端行为；该项继续作为下一阶段。
- 边界：仅 VM 软件、隔离 Domain、fake Action server 和合成消息；不代表真机传感器、底盘、制动距离或硬件安全。

## Nav2 Velocity Smoother / Collision Monitor 速度链路静态接线审查（2026-12-20 / v0.3.382）

- 已只读审查 `navigation_launch_robodog.py` 的非组合与组合分支：Velocity Smoother 均将默认 `cmd_vel` 输入 remap 到 `cmd_vel_selected`；Collision Monitor 使用生产参数文件中的 topic 配置。
- `nav2_mock_params.yaml` 中 Velocity Smoother：20 Hz、OPEN_LOOP、max_velocity=[0.25, 0.0, 0.8]、max_accel=[0.5, 0.0, 1.5]、velocity_timeout=1.0s；Collision Monitor：输入 `cmd_vel_smoothed`、输出 `cmd_vel`、FootprintApproach、time_before_collision=1.2s、LaserScan source_timeout=1.0s。
- 已确认 VM 安装 `nav2_velocity_smoother` 的 `velocity_smoother` executable，以及 `nav2_collision_monitor` 的 `collision_monitor` executable 和对应 Launch/config 资源。
- 该项仅为 Launch/参数静态审查；尚未在独立 Domain 运行实际 Smoother→Collision Monitor 链路，亦未证明最终 `/cmd_vel` 在 Arbiter Footprint Gate 关闭时停止旧速度。下一步建立隔离的最小节点级端到端测试，不对 Domain 92 执行重启或发送 Goal。

## Nav2 最终速度安全链路端到端测试实现（2026-12-20 / v0.3.383）

- 新增 `test_velocity_safety_pipeline_integration.py`：通过隔离 ROS Domain 98 启动实际 `cmd_vel_arbiter.py`、Nav2 Jazzy Velocity Smoother、Collision Monitor 和 Lifecycle Manager。测试驱动只合成 Coordinator 协议、Footprint、NAV Twist、LaserScan；没有任何底盘或硬件速度消费者。
- 实际链路：`/cmd_vel_nav → cmd_vel_arbiter → /cmd_vel_selected → velocity_smoother → /cmd_vel_smoothed → collision_monitor → /cmd_vel`。测试同时订阅 selected、smoothed、最终 cmd_vel 和 Arbiter status，以区分上游授权输出、Smoother 输出和 Collision Monitor 最终结果。
- Velocity Smoother 测试参数沿用生产配置中的 20 Hz、OPEN_LOOP、速度/加速度/减速度限制、1.0 s velocity_timeout，并显式使用未加时间戳的 `geometry_msgs/Twist`。Collision Monitor 使用生产链路 topic 方向、1.0 s source_timeout、2.0 s stop_pub_timeout；为保证端到端 PolygonStop 触发可重复，本测试使用静态前方 PolygonStop 区域，FootprintApproach 动态预测功能已有独立 Domain 97 测试记录。
- 测试场景包括：有效授权速度端到端通过；Obstacle PolygonStop 时 selected 与 smoothed 保持非零而最终 `/cmd_vel` 为零；障碍清除后恢复；Footprint 流超时导致真实 Arbiter Gate 关闭并经 Smoother/Collision Monitor 传递到最终零速度；Footprint 恢复后重新满足 READY、授权和新速度条件；Arbiter 输入速度超时；LaserScan source timeout（同时确认上游仍有非零输入）；Coordinator 显式撤销授权；Coordinator lease 心跳过期。
- 新增 CTest target `test_velocity_safety_pipeline_integration`，固定 `ROS_DOMAIN_ID=98`；`package.xml` 显式声明 `nav2_velocity_smoother`、`nav2_collision_monitor` 和 `lifecycle_msgs` 运行依赖。Lifecycle Manager 只管理测试启动的 Smoother 与 Collision Monitor；Arbiter 独立启动并由测试协议驱动。
- 新增 `.github/workflows/robodog-bringup-ci.yml`，仅针对 `nav` 分支和 ROS 2 Jazzy/Noble，专门构建并测试 `robodog_bringup`。仓库原 `ros2-package-ci.yml` 的目标是 `robodog_lite3_bridge`，不能作为本 bringup 测试的 CI 证据；新 workflow 的运行结果待确认。
- **当前状态：代码、CTest 注册和依赖声明已写入 GitHub `nav` 分支；尚未在用户 VM 执行 py_compile、构建或测试。不得标记该整链路测试通过。**
- 下一步：用户先检查 VM 当前分支、工作树及与远端重叠的 `TaskPlan.md`、Footprint 集成测试等本地修改，确认可安全快进后拉取 `nav`；随后运行新 CTest target。若失败，根据节点日志和三个速度观测点定位问题。VM 验证通过后再补充 Collision Monitor FootprintApproach/TF 失效与最终输出的联合链路验证。
- 安全边界：仅合成输入、独立 ROS Domain、软件节点；最终 `/cmd_vel` 无底盘订阅者。不触碰长期运行 Domain 92，不发送任何真实运动命令，也不把 VM 软件结果外推为真机安全结论。

## Bringup CI 首轮失败原因与修正（2026-12-20 / v0.3.385）

- 首轮专用 CI（run 50611944418）成功完成容器初始化及构建，但 test_velocity_safety_pipeline_integration 未能启动子节点：CI ROS 环境未安装 ros2 run 命令扩展，进程以 invalid choice: 'run' 退出。此为测试运行依赖缺失，不是 Arbiter/Smoother/Collision Monitor 行为失败。
- package.xml 新增 ros2run 执行依赖，使 rosdep/CI 环境安装对应 CLI 扩展；新测试仍使用真实 ROS 节点启动方式。
- 同次完整包测试中，旧 test_action_gateway 的 global gate 测试在首个 Navigation goal 成功后，第二个 Undock goal 因 Gateway 内部 Action server 瞬时未发现而被拒绝。测试增加第二个 goal 发送前对 Gateway 自身 internal Undock Action client 的有界 wait_for_server(5s)，用于同步服务端可用性，不更改 Gateway 的 fail-closed 运行逻辑。
- 本轮准确 CTest 结果为 19 项中 2 项失败（新速度链路测试启动依赖、Action Gateway 发现时序）；colcon test-result --all 另显示历史累计 XML 共 330 项及 4 项失败，包含之前运行留下的历史结果，不应误读为本次执行 330 项。
- 当前状态：依赖和 Action 测试同步修正已提交 nav；需等待后续专用 Jazzy CI 结果。尚未通过新端到端测试，不要求用户 VM 拉取。

## Bringup CI 后续状态与证据范围澄清（2026-12-20 / v0.3.386）

- 通用 `ROS 2 package CI` run 782（GitHub Actions run 50612677250）已在 commit `6d6da9a9fd12038898df2ca6a72a036b9070819a` 完成 `success`；Humble/Jammy 与 Jazzy/Noble 两个 job 均成功。
- 证据范围：仓库 `.github/workflows/ros2-package-ci.yml` 明确配置 `package-name: robodog_lite3_bridge`。该成功结果只证明 Lite3 Bridge 包在对应 CI 环境的构建/测试通过，不能作为 `robodog_bringup` 或新速度安全链路测试通过的证据。
- 专用 `RobDog bringup CI` run 3（GitHub Actions run 50612677281）目标为 `robodog_bringup`、ROS 2 Jazzy/Noble，测试 SHA 为 `6d6da9a9fd12038898df2ca6a72a036b9070819a`。最近检查时容器初始化已成功，但唯一的 Build and test 步骤仍为 `in_progress`，没有最终结论。
- 当前 `nav` 分支 HEAD 为 `c6a19f29396b14b32e1f135b5f2d16ba2272bd28`，是上述测试 SHA 的直接子提交；该提交只更新本 TaskPlan 状态记录，没有改变被 CI 验证的运行时代码或测试代码。
- 当前 Gate：专用 bringup CI 未得到最终成功结论前，不要求用户 VM pull，不标记端到端测试通过。CI 完成后再按实际结果定位问题；通过后才安排用户 VM 的快进拉取与 ROS_DOMAIN_ID=98 本地验证。

## Bringup CI 首轮失败日志复核与修正提交状态（2026-12-20 / v0.3.387）

- 已读取首轮专用 Bringup CI run 50611944418 的完整 Job 日志。该运行在准确的 19 项 CTest 中有 2 项失败：其一，`test_velocity_safety_pipeline_integration` 启动四个子节点时，CI 的 `ros2` CLI 未注册 `run` 子命令（invalid choice: run），因此 Lifecycle GetState 服务不可用；其二，`test_action_gateway` 的第二个 Undock Goal 被 Gateway 以 internal Action server unavailable 拒绝。
- 对应修正已包含在后续测试提交 `6d6da9a9fd12038898df2ca6a72a036b9070819a`：`robodog_bringup/package.xml` 增加 `ros2run` exec dependency；Action 测试在发送第二个 Undock Goal 前，对 Gateway 自身 internal Undock Action client 执行有界 `wait_for_server(timeout_sec=5.0)`。后者只同步测试前置条件，不改变生产 Gateway 的 fail-closed 拒绝策略。
- 专用 Bringup CI run 50612677281 正在测试上述提交。最近一次状态读取显示容器初始化成功，`Build and test robodog_bringup` 仍为 `in_progress`，无最终 conclusion；运行期间 Job logs 下载端点返回 BlobNotFound，因此暂时没有后续逐项结果可审查。
- 通用 ROS 2 Package CI run 50612677250 已成功，但 workflow 实际目标包为 `robodog_lite3_bridge`，不覆盖 `robodog_bringup`，不得作为专用 Bringup CI 的替代证据。
- 当前 `nav` HEAD 为 `c868e49028f9517a1884d4484ba021d80e0fdd46`；它是测试提交 `6d6da9a9...` 的直接后继，仅更新 TaskPlan，不改变上述 CI 已测试的代码与测试内容。
- 当前 Gate 保持未通过/待确认：专用 Bringup CI 得到最终成功结论前，不要求用户 VM pull，不安排 Domain 98 本地测试，也不将最终速度安全链路标记为已验证。



## 专用 Bringup CI 最终通过与本地 Domain 98 验证 Gate 开放（2026-12-20 / v0.3.388）

- 专用 GitHub Actions run **50612677281**（workflow: RobDog bringup CI；job: `robodog_bringup on Jazzy / Noble`）已完成，最终 `conclusion=success`。实际测试代码 SHA：`6d6da9a9fd12038898df2ca6a72a036b9070819a`。
- 已检查该 Job 完整日志：`colcon build --packages-up-to robodog_bringup` 成功；包内 19/19 CTest targets 通过，0 failed；新增 `test_velocity_safety_pipeline_integration` 为 **1 passed in 15.01s**（CTest 15.50s）；`test_footprint_fault_injection_integration` 为 2 passed；`test_action_gateway` 为 10 passed。最终 `colcon test-result --all` 汇总 **330 tests, 0 errors, 0 failures, 0 skipped**。Job 的 Setup、container initialization、build/test、container cleanup 均成功。
- 证据解释：19 是本次构建的 CTest target 数量；330 是 CI 工作区中 pytest/xUnit 汇总用例数。此次工作流明确构建并测试 `robodog_bringup`，不同于只覆盖 `robodog_lite3_bridge` 的通用 CI。
- 已比较测试 SHA `6d6da9a9...` 与当前 `nav` HEAD `2942930faf14d5f08811ea41d16a5f41fa6a23a7`：其间有 3 个提交，比较结果仅涉及 `TaskPlan.md`，没有运行时代码或测试代码改动。因此该 CI 结果覆盖当前 `nav` HEAD 上相同的代码和测试内容。
- **Gate 更新：允许进入用户 VM 的独立 Domain 98 本地验证；此项仍未在用户 VM 实际执行，不能标记 VM E2E 通过。** 用户拉取前必须先检查当前分支、HEAD 和 `git status --short`，保护现有未提交/未跟踪资料；仅在确认安全快进后执行 `git pull --ff-only origin nav`。不要使用 reset、clean、强制覆盖或无确认 stash。
- Domain 98 验证范围：实际 Arbiter → Velocity Smoother → Collision Monitor 节点链；只发布合成 Coordinator 协议、Footprint、NAV Twist 和 LaserScan；观察 `/cmd_vel_selected`、`/cmd_vel_smoothed`、最终 `/cmd_vel` 与 Arbiter status。该测试无底盘速度消费者，不发送 Navigate/Dock/Undock Action Goal，不启用运动授权到真实底盘。
- 运行约束：不得重启或对长期运行的 Domain 92 执行 lifecycle transition；测试前、后确认 Domain 98 隔离并清理测试子进程。测试通过后记录准确 CTest 与 xUnit 结果；若失败，保留完整日志并按三处速度观测点定位。
- 验证边界：CI 的 Jazzy/Noble 容器通过只证明该 CI 环境中的构建与软件集成测试通过；后续 VM Domain 98 通过也只证明该 VM 环境的合成消息软件行为，不替代 Lite3/Orin 真机、真实传感器时间同步、运动学制动距离或硬件安全验证。


## VM Domain 98 最终速度安全链路端到端验证通过（2026-12-20 / v0.3.389）

- 用户 VM 已快进同步到 `nav` HEAD `9e8ca42d53b47c9d9d99d20052c0be5a02377b89`，`TaskPlan.md` 为 v0.3.388，拉取后工作树干净。
- 测试环境：Ubuntu 24.04、ROS 2 Jazzy、VMware x86_64；测试前 `ROS_DOMAIN_ID=98` ROS Graph 查询成功且无节点（DOMAIN_98_EMPTY=PASS）。
- 构建：`colcon build --packages-up-to robodog_bringup` 成功，4 个包完成（robodog_description、robodog_lite3_bridge、robodog_tf_fixture、robodog_bringup）。
- 集成测试：`colcon test --packages-select robodog_bringup --ctest-args -R '^test_velocity_safety_pipeline_integration$' --event-handlers console_direct+`，CTest **1/1 Passed**，7.51s，退出码 `VELOCITY_PIPELINE_CTEST_RC=0`；pytest **1 passed in 6.87s**。
- JUnit 结果文件 `build/robodog_bringup/test_results/robodog_bringup/test_velocity_safety_pipeline_integration.xunit.xml` 明确记录 `tests=1, errors=0, failures=0, skipped=0`；测试用例为 `test_real_arbiter_smoother_collision_monitor_chain`。
- 测试后 Domain 98 `ros2 node list --no-daemon` 无节点输出、退出码 0，确认独立测试节点已清理。
- 验证内容由集成测试覆盖：有效授权速度通过 Arbiter→Velocity Smoother→Collision Monitor；PolygonStop 障碍停止及清除恢复；Footprint 流超时关闭 Arbiter Gate、恢复后重新授权与新速度；速度输入超时；LaserScan source timeout 与恢复；Coordinator 撤销授权及 lease 过期。该测试使用合成消息，没有底盘速度消费者。
- 证据边界：GitHub Jazzy/Noble 专用 CI 完整包测试 19/19 CTest targets 通过；当前 VM 完成构建 4 包及该端到端 CTest target 1/1。**本轮 VM 未运行 robodog_bringup 全部 19 个 CTest targets**，不应把 CI 的全包结果表述为本地全包验证。
- 安全边界：仅当前 VMware VM 和隔离 ROS Domain 98 软件行为；未连接 Lite3、Orin、真实传感器或底盘控制器，未发送 Navigate/Dock/Undock Action Goal；长期 Domain 92 未重启或执行 lifecycle transition。不能据此宣称真机避障、制动距离或硬件安全通过。
- 当前结论：Arbiter→Smoother→Collision Monitor 合成消息最终速度安全链路的 **GitHub CI 与 VM Domain 98 单项端到端软件验证均通过**。后续应转向真实系统集成前仍缺失的分层验证，包括生产 FootprintApproach 与 Arbiter Gate 的联合异常路径、TF 时间偏差/动态运动情形，以及完整 Mock Navigation E2E；真机验证需待硬件和受控场地条件具备。


## 将生产 FootprintApproach 纳入末端速度链路集成测试（2026-12-20 / v0.3.390）

- 当前代码基线为 `nav` 分支；上一阶段 VM Domain 98 的静态 PolygonStop / Arbiter→Velocity Smoother→Collision Monitor 测试已通过（v0.3.389 记录）。
- 新提交 `38be456300d5280aaba9026afd8b626c34fa199c` 修改 `src/robodog_bringup/tests/test_velocity_safety_pipeline_integration.py`，不改生产运行时代码或生产参数。
- 测试 Collision Monitor 配置现同时包含静态 PipelineStopZone（PolygonStop）和生产形态 FootprintApproach：`action_type=approach`、动态 footprint topic、`time_before_collision=1.2s`、`simulation_time_step=0.1s`、`base_shift_correction=true`。测试驱动发布静态 identity `odom→base_link` TF，避免把 TF 缺失混入正常 FootprintApproach 动态几何验证。
- 动态 Footprint 测试使用合成 LaserScan 前方障碍约 0.42m，比较 Footprint 前缘 0.22m、扩展至 0.34m、再恢复至 0.22m 时的最终线速度：要求 FootprintApproach 使最终速度低于 Smoother 输出，扩大 Footprint 后进一步减速，恢复较小 Footprint 后速度回升。
- 新增未映射 Footprint frame（`unmapped_footprint_frame`）故障注入：Arbiter 应报告 `unexpected_frame_id`、关闭 Footprint Gate，且零速度应传递至最终 `/cmd_vel`；frame 恢复为 `odom` 后，必须重新满足有效 Footprint、授权及新速度条件。
- 保留既有 PolygonStop 停止/恢复、Footprint publisher outage、Arbiter velocity timeout、Collision Monitor LaserScan timeout、Coordinator revoke 和 lease expiry 场景。
- 专用 Bringup CI run **50615454065**（Jazzy/Noble）已因上述提交触发；当前状态仍为 `in_progress`，未得到最终结论。该 run 对应 job 156181106407；最近检查时容器初始化进行中，Build/Test 尚未开始。
- **当前 Gate：不要让 VM 拉取此新测试提交，也不要重复执行 Domain 98。** 等专用 Bringup CI 结束并复核日志后，若通过，再安排用户 VM 快进拉取及 Domain 98 重测；若失败，按完整日志修复。
- 说明：本用例的“未映射 frame”测试验证 Arbiter 按严格 frame contract 拒绝消息；它不是对“frame_id=odom 但 odom→base_link TF 在运行中丢失”的完整验证。后者仍需单独做 TF dropout / extrapolation characterization，不可将本用例描述为已经证明所有 TF 故障均可 fail-closed。
- 安全边界不变：隔离 ROS Domain、合成协议/Footprint/Scan、最终 `/cmd_vel` 无底盘消费者；不触碰长期 Domain 92，不发送真实运动 Goal，VM/CI 结果不代表真机安全。


## FootprintApproach TF 失效路径源码审查与独立安全 Gate（2026-12-20 / v0.3.391）

- 审查对象：当前 nav 分支 Arbiter `cmd_vel_arbiter.py`、`FootprintMessageValidator`、Footprint Gate，以及 ROS 2 Jazzy / Nav2 Collision Monitor 与 Costmap FootprintSubscriber 源码。
- 当前 Arbiter Footprint 接纳路径只验证 frame_id、ROS 时间戳、时间单调性与 polygon 几何；没有对 footprint 消息时间戳执行 `odom → base_link` TF 查询，也没有独立 TF freshness 状态。因此 `frame_id=odom` 且消息时间戳/几何有效，并不证明 Collision Monitor 在相同时间点能够把 footprint 变换到 base frame。
- Nav2 Jazzy `FootprintSubscriber::getFootprintInRobotFrame()`：先通过 `getFootprintRaw()` 将收到的点写入输出 vector，再调用 `nav2_util::getCurrentPose(..., footprint_header.stamp)`；TF 查询失败时返回 false（Jazzy API source: https://api.nav2.org/nav2-jazzy/html/footprint__subscriber_8cpp_source.html）。
- Nav2 Jazzy `Polygon::updatePolygon()` 在存在 footprint subscriber 时调用 `getFootprintInRobotFrame(footprint_vec, footprint_header)`，没有检查 bool 返回值，随后按 `footprint_vec.size()` 更新 polygon。结合上游 TF 失败时保留 raw footprint vector 的实现，不能依赖 Collision Monitor 独立 TF 查询失败实现可靠停止（source: https://api.nav2.org/nav2-jazzy/html/polygon_8cpp_source.html）。这与此前 VM FootprintApproach TF 错误但最终输出仍保持非零的实测观察一致。
- 当前专用 CI run **50615454065** 对应测试 SHA `38be456300d5280aaba9026afd8b626c34fa199c`，最近状态仍为 `in_progress`；该运行测试动态 FootprintApproach 几何变化和 unmapped frame gate，尚未得到最终结论。
- 本轮新增动态 Approach 测试中的 `unmapped_footprint_frame` 只验证 `unexpected_frame_id` 路径；不能代替 `frame_id=odom` 不变、但 `odom→base_link` TF 在运行中丢失/过期/外推失败的故障注入。
- 后续生产修复方向：在 CmdVel Arbiter Footprint Gate 增加对每条 Footprint 消息时间戳的目标 base-frame TF 可用性检查；TF 失败时视为无效 Footprint、立即关闭 Gate、清空命令缓存，恢复时仍要求连续有效 Footprint、重新授权及新速度命令。TF 查询应使用独立可运行的 TF listener/executor 或其它非阻塞结构，避免在单线程 Arbiter callback 内等待 TF、造成 TF subscription 自身无法处理的死锁/超时；必须对消息 stamp 查询而不是仅查询 latest transform。
- 测试方向：将 Domain 98 测试驱动的静态 `odom→base_link` TF 改为动态时间戳广播；确认正常时 FootprintApproach 几何减速；停止 TF 发布但继续发送时间戳前进的、frame_id 仍为 `odom` 的有效 Footprint，断言 Arbiter 给出明确 TF rejection、关闭 Gate、最终 `/cmd_vel` 归零；恢复 TF 后验证连续 Footprint、后续授权和新速度共同恢复。独立测试 Domain，绝不连接底盘。
- 实施顺序：先等待当前动态 FootprintApproach CI run 50615454065 得到最终结果并审查日志；再实现生产 TF gate + Core/ROS fault injection，更新 CI 并完成 CI 与 VM 隔离验证。未完成前不宣称 TF failure path fail-closed。
- 安全边界：Domain 92 不重启、不 transition；本轮未修改生产运行时代码；不发送 Navigate/Dock/Undock Goal；软件/VM 行为不替代真机 TF 时序、安全制动或硬件安全验证。


## 动态 FootprintApproach 端到端 CI 通过与 colcon 扫描噪声修正（2026-12-20 / v0.3.392）

- 专用 Bringup CI run **50615454065**（Jazzy/Noble），Job 156181106407，测试代码 SHA `38be456300d5280aaba9026afd8b626c34fa199c`，最终 `success`。Job 的 Setup、容器初始化、构建/测试和容器清理步骤均完成。
- 完整日志确认 `test_velocity_safety_pipeline_integration` **1 passed in 13.29s**，CTest 18/19 **Passed in 13.81s**；该用例包含生产形态 FootprintApproach、动态 Footprint 前缘变化（0.22m→0.34m→0.22m）和未映射 frame 的 Arbiter Gate 失效路径。
- 本次完整包结果：**19/19 CTest targets passed，0 failed**；`colcon test-result --all` 为 **330 tests, 0 errors, 0 failures, 0 skipped**。其余 Footprint fault injection 2/2、Action Gateway 10/10 通过。该 CI 只证明 Jazzy/Noble 容器合成输入软件测试结果。
- 日志同时出现 colcon package identification 对 `kernel-source-audit/linux-hwe-7.0-44/.../tools/perf/util` 的非致命异常 `AssertionError: Environment variable CC not set`。这些异常来自被误扫描的归档内核源码子树；目标包仍完成构建，19/19 CTest 均通过。该错误不是 Nav2 bringup 测试失败，但产生无关错误噪声并延长 discovery。
- 已在 `nav` 新增 `kernel-source-audit/COLCON_IGNORE`（提交 `745f70650d5fc5144140731a813e9205e5327ff8`），明确把归档内核源码从 colcon workspace discovery 排除。这也与本项目优先导航实现、内核审计仅作风险记录的工作边界一致。该提交发生在 run 50615454065 之后，尚未由该 run 验证；后续任一 bringup CI 将覆盖该排除效果。
- 当前分支 HEAD（本次台账提交前）：`745f70650d5fc5144140731a813e9205e5327ff8`。当前运行时代码/测试内容与 CI 测试 SHA 相同；其后变更只涉及 TaskPlan 与 colcon ignore marker。
- TF 独立风险仍未关闭：当前成功用例中的正常 `odom→base_link` TF 是测试驱动提供的静态 identity transform；`unmapped_footprint_frame` 是 frame contract 故障，不是 `frame_id=odom` 时动态 TF dropout/extrapolation 故障。下一步生产改动应由 Arbiter 对 Footprint 消息 stamp 做精确 TF 查询，TF 缺失时关闭 Gate，并加入动态 TF 广播中断测试。
- 当前 Gate：新测试本轮 CI 已通过；尚不要求 VM 拉取并验证动态 Approach 新版本，待生产 TF gate 改动和 TF dropout 故障注入一并经过 CI 后，再安排 VM 更新及隔离 Domain 98 重测。
- 安全边界不变：不触碰长期 Domain 92，不发送 Navigate/Dock/Undock Goal；最终 `/cmd_vel` 没有底盘消费者；CI 和 VM 软件结果不代表真机安全。


## Arbiter 精确时间戳 TF Gate 与动态 TF dropout 故障注入实现（2026-12-20 / v0.3.393）

- 生产修复提交：`a93ac9e81ebc1c7ea3ec75c48b6bc6dadd5ce86d`，修改 `src/robodog_bringup/scripts/cmd_vel_arbiter.py`。新增 `footprint_base_frame_id` 参数（默认 `base_link`），并由同一 Arbiter 节点建立 tf2 Buffer/TransformListener。
- 对每条通过现有 frame/stamp/geometry Validator 的 Footprint，使用其原始 `header.stamp` 构造 ROS Time，执行 `lookup_transform(target=base_link, source=msg.header.frame_id, time=message_stamp)`。TF 查询使用默认零等待 timeout；禁止在单线程 Footprint callback 中等待 TF，避免阻塞同一 executor 对 /tf 的订阅处理。
- 若精确时间点的 Transform 查询抛出 `TransformException`，该 Footprint 被拒绝，reason 为 `footprint_transform_unavailable`；Footprint Stream 连续有效计数被重置，Motion Gate 关闭并清除旧 velocity cache，最终 `cmd_vel_selected` 发布零速度。恢复仍要求连续有效 Footprint、ready 之后的新 Coordinator authorization、新 velocity command。
- 在 `nav2_mock_bringup.launch.py` 显式配置 `footprint_base_frame_id: base_link`。`package.xml` 已包含 `tf2_ros` runtime dependency，不需新增依赖。
- 更新测试夹具 `footprint_test_publisher.py`：为 Navigation/Docking/Undocking/Footprint ROS 集成测试提供 test-only identity static transform `odom→base_link`，并在 fixture teardown 时销毁 broadcaster publisher。
- 更新 Domain 98 的 `test_velocity_safety_pipeline_integration.py`：TF 从一次性静态发布改为持续动态 TransformBroadcaster；footprint publisher 使用此前已发布的 TF 时间戳，避免跨 topic delivery race。新增真 TF dropout 场景：保持 frame_id=`odom`、Footprint 几何/新时间戳、Coordinator/velocity/scan 输入全部有效，仅停止动态 `odom→base_link` TF；断言 Arbiter status reason=`footprint_transform_unavailable`、Gate not ready、最终 `/cmd_vel` 零。随后恢复 TF，验证 Gate readiness、重新授权和新速度命令使末端运动恢复。
- 相关提交顺序：TF gate `a93ac9e...`；测试 fixture TF `ebfa3f6...`；Launch 参数 `54b837b...`；TF dropout 测试 `798f3d6...`；跨 topic 时间戳 race 规避 `dc62c11...`；仅改进一次性 TF 错误日志的 `d4afb00...`。当前 `nav` HEAD 为 `d4afb0080835227a7fe44ebcd437e365de95b96c`。
- 专用 Bringup CI 正在验证这些改动：run **50616426053** 测试当前 HEAD `d4afb008...`；另有 run **50616409522** 测试父提交 `dc62c11...`。最近检查时两个 Bringup job 均为 `in_progress`；没有最终结论。Earlier run 50616304704 / 50616342511 对应中间提交，不能替代当前 HEAD 的最终测试证据。
- **Gate：不要求用户 VM pull，不运行新的 Domain 98 测试，直到当前 HEAD 对应的专用 Bringup CI 完成并检查日志。** 若失败，按失败堆栈修复；若通过，再让用户安全快进并重跑 Domain 98 单项端到端 CTest。
- 重要边界：此 TF Gate 验证的是 Nav2 生产前置 Footprint transform 可用性；Collision Monitor 自身 FootprintApproach 在 Jazzy TF failure 下不能被单独视为 fail-closed。TF listener 和测试均处于隔离 ROS Domain；无底盘消费者，不触碰长期 Domain 92，不发送 Navigate/Dock/Undock Goal。
- 证据状态：本段记录的是 GitHub 源码实现和 CI pending 状态；**动态 TF dropout 的 CI/VM 测试尚未通过前，不可标记该故障路径已验证**。


## TF dropout 故障注入加强：排除授权/输入超时混淆（2026-12-20 / v0.3.394）

- 在前述 Domain 98 动态 TF dropout 场景基础上，进一步加强 `test_velocity_safety_pipeline_integration.py`（提交 `6d81b69ade82f4488ef3b29af09bc723819d6899`）。
- TF 停止时保持 NAV protocol/Coordinator lease、NAV Twist 输入、Footprint publisher 和 LaserScan 持续运行；状态断言增加 `active_source=nav`、`input_fresh=true`、`lease_fresh=true`，同时要求 `footprint_valid=false`、`footprint_ready=false`、`output_enabled=false`、rejection reason 为 `footprint_transform_unavailable`。
- TF dropout 期间同时开启 FootprintApproach 前方合成障碍（scan range 0.42m），并显式断言 Arbiter `/cmd_vel_selected` 被 Gate 置零、最终 `/cmd_vel` 为零。这样能区分 TF 故障与 Coordinator revoke、velocity timeout 或 LaserScan timeout，并验证安全停止来自 Arbiter Gate，而不是仅依赖 Collision Monitor 的 TF 处理。
- 恢复 TF 时清除合成障碍，但保留授权和速度 publishers；仍要求 Footprint 连续有效 readiness、ready 之后的新 Coordinator protocol snapshot 和新的 velocity command 恢复最终运动。
- 新专用 CI 将测试当前最新代码提交 `6d81b69ade82f4488ef3b29af09bc723819d6899`；运行开始后再记录准确 Actions run id。此前 run 50616426053 测试父版本 `d4afb008...`，不能作为此次增强断言的验证证据。
- 当前 Gate 保持关闭：不安排用户 VM 拉取或运行 Domain 98，直到当前最新代码提交的专用 Bringup CI 完成并复核测试日志。


## Footprint TF 查找改为有界等待并保持 Listener 并发接收（2026-12-20 / v0.3.395）

- 对精确 stamp TF Gate 的时序审查发现：Footprint stamp 可能比当前 TF Buffer 最新样本领先数毫秒到数十毫秒；VM 既有 Collision Monitor 日志曾出现约 8–48ms future extrapolation。若在 Footprint callback 内仅做零等待 lookup，可能把正常 TF 发布/DDS 延迟误判为持续 TF 故障，导致 Gate 无法稳定 ready。
- 生产 Arbiter 现在增加参数 `footprint_tf_lookup_timeout_sec`，默认 0.05s，必须为有限正数且不得大于 `footprint_timeout_sec`。TF 仍用消息原始 stamp 查询 `base_link ← source_frame`；等待只在 TF listener 可独立接收数据时进行。
- `cmd_vel_arbiter.py` 的运行入口从 `rclpy.spin(node)` 改为 `MultiThreadedExecutor(num_threads=2)`。TF Listener 使用 Jazzy 默认的 Reentrant callback group；Footprint callback 使用节点默认 callback group。等待期间另一 worker 可执行 TF listener callback，避免单线程 executor self-starvation。查询 timeout 到期仍抛出 `TransformException` 并 fail-closed；没有改为 latest-TF 或跳过时间戳验证。
- `nav2_mock_bringup.launch.py` 显式配置 `footprint_tf_lookup_timeout_sec: 0.05`；Domain 98 集成测试参数 YAML 同步显式配置 base frame 与 50ms timeout。
- 相关最新源代码提交顺序：bounded lookup + MultiThreadedExecutor `1ea6525772f2d8b98f872f7b7028de522a3aa245`；生产 Launch timeout 配置 `f45bbc54870ea76a61ed1cd6540ecc6781450593`；测试显式参数 `6c834996cb391b4daaf336cf71550b0d1299e2c2`。这些代码提交在当前 HEAD 上；此前 run 50616713580 只测试提交 `6d81b69...`，不覆盖本次 bounded wait / executor 改动。
- 当前 Gate：等待包含全部上述改动的最新专用 Bringup CI；需查看完整日志确认旧 authority 集成测试、动态 FootprintApproach 和 TF dropout test 都通过。通过前不安排 VM pull。
- 安全边界：等待只限单条 Footprint 的 TF 检查，最大 50ms；失败后 Gate 会关闭。TF 节点并发接收只处理 transform 缓冲，不向机器人发送运动命令。所有验证继续使用隔离 ROS Domain 和无底盘消费者；不触碰长期 Domain 92。


## 首版动态 TF dropout 集成测试通过；有界等待加强版仍待 CI（2026-12-20 / v0.3.396）

- 专用 Bringup CI run **50616409522**（job 156184145081，测试提交 `dc62c11ad2b46b4d30df5ecb782fff68b653cbdc`）已完成 `success`。
- 该提交包括 Arbiter 精确 Footprint stamp TF admission gate、测试夹具静态 TF、Domain 98 动态 TF dropout 注入（首版断言）和跨 topic TF stamp race 规避；尚未包含后续 50ms bounded lookup / MultiThreadedExecutor 和强化后的 health/selected-zero assertions。
- 完整日志：`robodog_bringup` **19/19 CTest targets passed**；`test_velocity_safety_pipeline_integration` **1 passed in 10.97s**（CTest 11.41s）；`test_footprint_fault_injection_integration` **2 passed in 5.66s**；`colcon test-result --all` **330 tests, 0 errors, 0 failures, 0 skipped**。
- 完整日志复核：未再出现之前归档内核源码 `tools/perf/util` 的 `CC not set` package-identification 错误（0 次）；本 run 不再有 colcon 扫描噪声。
- 此结果证明零等待 TF gate + 动态 TF dropout 的首版集成路径能够通过 Jazzy/Noble CI；**不能**当作后续 bounded wait 与强化断言的验证。当前最新源/测试提交 `6c834996cb391b4daaf336cf71550b0d1299e2c2` 的专用 Bringup CI run **50616941488** 最近状态为 `queued`；父提交 `1ea6525...`（run 50616923246）和 `f45bbc5...`（run 50616937277）分别在运行，尚未得到最终结论。
- 当前 `nav` HEAD 为本次台账提交前的 `045480b5396881ab7547ed9e646a07298f561cb2`；其后只有 TaskPlan 文档更新。最新代码/测试提交仍需对应的 dedicated Bringup CI run 完成。
- **VM Gate 保持关闭：不要求用户 pull，不运行 Domain 98**，直到专用 CI 对最新代码提交 `6c834996...` 最终成功并检查日志。


## Arbiter MultiThreadedExecutor 退出顺序修正（2026-12-20 / v0.3.397）

- 在 TF bounded lookup 版本的 shutdown review 中，将 Arbiter main teardown 顺序调整为：先 `node.stop()` 撤销授权并发布最终零速度；再 `executor.shutdown(timeout_sec=5.0)` 等待正在执行的 TF/Footprint callbacks 退出；最后 `node.destroy_node()` 销毁 ROS entities，避免 executor worker 仍在回调中时提前销毁订阅和 TF Listener。
- 该修正提交：`a35cf8455999fe00663ed66b4a57feaf212afc14`。只涉及 Arbiter 生命周期 teardown 顺序；当前最新专用 Bringup CI 应包含该提交后的完整代码。
- bounded TF lookup 参数默认 0.05s、不可超过 Footprint timeout；当前主测试/Launch 均显式配置 0.05s；2-thread MultiThreadedExecutor 为 TF Listener 的 Reentrant callback 提供并发 worker。
- 当前 Gate 继续关闭：等待新提交触发的最新专用 Bringup CI 结束后，检查完整 19 CTest 与 Domain 98 TF dropout 用例日志；通过后才安排 VM 安全快进和 Domain 98 重测。


## Arbiter 退出时先 quiesce executor 再 revoke（2026-12-20 / v0.3.398）

- 进一步收紧 MultiThreadedExecutor teardown 顺序：先 `executor.shutdown(timeout_sec=5.0)` 停止接收 callback 并等待在途 TF/Footprint/Coordinator callback 结束；随后调用 `node.stop()` 撤销协议授权、关闭 Footprint gate 并发布最终零速度；最后 `node.destroy_node()`。
- 这样避免主线程在多线程 executor 仍有 callback 执行时直接调用 `node.stop()`，与 Footprint readiness/Coordinator protocol callback 发生状态竞争。
- 修正提交：`06ab0d37b7c8e4fa9676a98e0d52ac9c13296752`。当前最新专用 CI 将覆盖最终 teardown 顺序；先前 CI 不覆盖该提交。
- Gate 仍关闭：等待针对最新源代码提交的 `RobDog bringup CI` 最终通过及日志审查；未通过前不让用户 VM pull。


## Domain 98 TF 等待调度隔离：Footprint 测试发布频率设为 10Hz（2026-12-20 / v0.3.399）

- 测试驱动原先在单一 20Hz publisher loop 同时发布 Coordinator protocol、NAV command、LaserScan 与 Footprint；TF dropout 时 Arbiter 的每条 Footprint callback 最多等待 50ms，可能挤压同一 mutually-exclusive default callback group 中的 protocol/command 处理，形成与目标故障无关的 lease/input starvation。
- 为避免测试把这种人工调度拥塞误判为生产 Gate 失败，将 Domain 98 合成 Footprint 发布周期单独设为 **0.10s（10Hz）**，其余 protocol、velocity 和 LaserScan 仍保持 20Hz；动态 TF broadcaster 仍保持 100Hz。每条 Footprint 使用已经发布的变换样本时间戳；TF dropout 时继续使用前进的当前时间戳。
- 此变更只调整测试驱动频率，不改变 Arbiter 生产 timeout 或安全逻辑。生产本身 Footprint publisher 频率取决于 Local Costmap 更新/发布配置；10Hz 测试频率仍足以测试两条连续消息 admission 和 publisher timeout。
- 测试代码提交：`ce60361c0165b72fc454d0c17edbdc3041dd375d`。最新提交触发新的专用 Bringup CI，须以其 19 CTest 完整结果为准。
- Gate 仍关闭：最新 commit 的 dedicated CI 和完整日志未通过前，不要求用户 VM pull，不运行 Domain 98。


## Domain 98 TF/Footprint 订阅握手和启动诊断增强（2026-12-20 / v0.3.400）

- 专用 Bringup CI run 50617179319（测试 SHA `ce60361c...`）完成 `failure`：19 项 CTest 中 18 项通过，只有 `test_velocity_safety_pipeline_integration` 失败；失败点在初始启动阶段，Arbiter 未达到 Footprint-ready / authorized 状态。Footprint 故障注入、Navigation/Docking/Undocking authority、Action Gateway 均通过。
- 失败日志中 Arbiter 没有出现 `Footprint message rejected` 或 `footprint_transform_unavailable` 诊断；只观察到 Coordinator `none → nav` 被接受和后续 Twist 因 Gate 未 ready 被拒绝。因此当时不能据此归因为 TF 查询失败；更可能是启动阶段 Footprint/TF 消息是否已被订阅/处理尚未有明确握手证据。
- 新测试提交 `22a4fa43eb82ecfaca0060b739560723dcef9ec5` 在发送初始化 protocol / 启动 synthetic publishers 前，分别有界等待 Footprint publisher 发现至少两个订阅端（Arbiter + Collision Monitor），以及动态 `/tf` publisher 发现至少两个 listener；随后额外允许 100ms 接收初始 TF 样本。
- 初始 motion gate 条件断言失败时，诊断现在同时输出 Arbiter 最新 status、Footprint publisher subscription count、dynamic TF subscription count，再附四个 ROS 子进程日志。该改动把 discovery failure、没有 Footprint callback、TF transform rejected 三种情形区分开。
- 新提交触发的专用 Bringup CI run id 将在 Actions 列表中确认；之前 run 50617179319 不覆盖此次握手修正。**Gate 仍关闭，不要求 VM pull。**
- 不改变生产 Arbiter 代码/timeout，亦不改变 Domain 98 安全隔离或测试合成速度值。TF dropout 的安全断言仍要求 Coordinator/速度输入健康时 Gate 单独关闭并令最终输出为零。


## Domain 98 初始 Footprint 显式交付握手与 publisher 计数（2026-12-20 / v0.3.401）

- run **50617704646**（测试 SHA `22a4fa43...`）失败；明确证据：Footprint pub 与 TF pub 均发现 2 个订阅端，但 Arbiter 最终状态 `footprint_rejection_reason=no_footprint_received` 且 `footprint_frame_id` 为空；说明消息未到达 Footprint callback，而不是 callback 内已产生 TF rejection。Coordinator NAV grant 和 Twist 输入有活动记录。
- 测试源提交 `4d4a94dbc87214e1127d06312384de6eb0444c95` 先在 TF listeners subscription discovery 完成、接收若干动态样本后，由 pytest 主线程直接发送一条 stamp 与已广播 Transform 对齐的初始 Footprint，等待 Arbiter status 确认 `footprint_valid=true` 且 `footprint_frame_id=odom`；确认首条真的进入 validator/TF admission callback 后，再启动 10Hz 周期 Footprint publisher，且周期 publisher 的 stamp 基准从初始 stamp 继续递增。
- 新增 publisher counters：protocol / Footprint / command / LaserScan 发布次数，以及后台发布线程异常（异常会被记录并继续传播）；初始 gate 失败的诊断中带出 counters，区分线程未发布、没有 Footprint 时间戳进展和 DDS 未投递。
- 后续修复提交 `d8d83bcfdb41e92ed319ed1ca6df5e3d517f5aa0` 修正测试线程的 try/except 保护和缩进；该提交只修复 test publisher loop 结构，尚待 CI 验证。
- 当前最新测试源码提交为 `d8d83bcfdb41e92ed319ed1ca6df5e3d517f5aa0`。需确认其后自动触发的专用 Bringup CI run；**当前 CI Gate 关闭，不能 VM pull**。
- 生产 Arbiter TF Gate 保持不变：精确消息 stamp、base_link target、50ms 有界查找、2-worker executor、失败关闭 Gate。此次改动只提高测试启动交付确定性和诊断能力。


## TF 测试时间戳缓冲窗口与 Gateway 启动握手修正（2026-12-20 / v0.3.402）

- 专用 Bringup CI run **50618503839**（测试 SHA `d8d83bcfdb41e92ed319ed1ca6df5e3d517f5aa0`）最终 `failure`。除 publisher loop 修复已验证运行外，日志显示 Domain 98 集成测试曾进入 Footprint gate READY，但约 0.5s 后因 `footprint_not_fresh` 关闭；最终 rejection reason 为 `stale_stamp`。publisher counters 为 protocol=105、Footprint=53、command=105、scan=105、exception 为空，说明周期线程持续发布，但不证明 stamp 可被 Arbiter 接受。此前只对最近一个（约 10ms 前）TF 样本打戳，不能充分保证异进程 TF Buffer 已缓存该样本。
- 同一 run 的 `test_gateway_releases_global_gate_after_internal_goal_finishes` 有一次首个 Navigate Goal 被拒绝，Gateway 日志明确为 `internal Action server is unavailable`；这是测试在 public action readiness 后没有在该 Goal 前再次等待对应 Gateway internal client 的启动竞态，不应通过放宽生产 Gateway 拒绝策略来处理。
- 测试改动：动态 TF broadcaster 保留最近 11 个 100Hz TF stamps，并只暴露约 100ms 前的已发送样本给 Footprint publisher；该样本仍位于 Arbiter 500ms Footprint freshness window 内，降低跨进程 TF delivery race。TF dropout 时仍使用推进的当前 Footprint stamp，确保查询目标比 Buffer 中所有旧 TF 样本更新。初始 stamp 读取加锁。
- 生产诊断增强：Arbiter 对 `stale_stamp`、`future_stamp` 与 `non_increasing_stamp` 统一输出 reason、当前/上次接受 stamp、stamp age、stamp delta 和接收间隔，便于区分时钟偏移、消息排队和时间戳不递增；不改变 validator 的 freshness/future-skew 阈值或 fail-closed 行为。
- Action Gateway 测试修正：发送首个 NavigateToPose Goal 前显式等待 Gateway 自身 internal NavigateToPose Action client ready；保留 Undock internal client 等待并修复其调用格式。只改测试握手，不改生产 Gateway。
- 本提交为以上修改的首个组合验证，新的专用 Bringup CI 完成且日志复核前仍不得 VM pull。Domain 92 保持不动，不发送导航/Dock/Undock Goal；验证仍只在隔离 Domain 98 合成消息、无底盘消费者环境。


## Domain 98 protocol subscription handshake 诊断增强（2026-12-20 / v0.3.403）

- 专用 Bringup CI run **50619198156**（测试 SHA `7dfb8c26ccd87cf118a91b359c0310cc5dc8447e`）最终 `failure`。完整 Job 结果为 18/19 CTest 通过；唯一 CTest target `test_velocity_safety_pipeline_integration` 失败，精确失败点为启动阶段等待 Coordinator protocol publisher subscription 5s 未发现 Arbiter subscription，尚未进入 Footprint/TF 初始化与 dropout 场景。
- 同一 Job 的 `test_action_gateway` **10/10 passed**，证明首个 Navigate internal Action server readiness wait 修正已覆盖此前竞态。不能把本轮作为 TF dropout 验证证据。
- 该次 protocol-discovery 断言仅输出固定错误文本，没有输出 Arbiter 子进程 exit code 或日志，无法判断是进程启动延迟、提前退出、或 ROS graph discovery 延迟。
- 新测试提交将 protocol、Footprint、动态 TF 三类 endpoint discovery bounded wait 统一延长到 10s；失败信息附 publisher subscription count、所有 ROS 子进程 exit code 和各节点诊断日志。此改动不改变生产节点参数或状态机行为，只提高启动等待容忍度与故障归因信息。
- 当前新的专用 Bringup CI 应针对本提交重新构建；只有实际运行成功、进入 TF dropout 场景并确认 `footprint_transform_unavailable` / Arbiter-selected zero / final zero，才能关闭 TF dropout 软件验证 Gate。VM 暂不 pull；Domain 92 不重启、不 transition、不发送导航/Dock/Undock Goal。


## 修复 Arbiter ROS 2 可执行入口权限（2026-12-20 / v0.3.404）

- 专用 Bringup CI run **50619903812**（测试 SHA `22f6336f348513909a9780520a71a6382463d8aa`）失败。新增的 endpoint 诊断明确显示 `cmd_vel_arbiter` 进程退出码 1，`ros2 run robodog_bringup cmd_vel_arbiter.py` 输出 `No executable found`；因此 protocol subscription count=0 是可执行入口未启动的后果，测试尚未进入 TF 测试阶段。
- 根因已通过 Git tree mode 核实：此前通过 GitHub Git Tree API 提交 `cmd_vel_arbiter.py` 内容诊断改动时误将文件 mode 设为 `100644`，而其它由 `CMakeLists.txt install(PROGRAMS)` 安装的入口仍为 `100755`。CI 使用 colcon symlink-install 时保留源文件权限，导致 ROS 2 run 无法识别 Arbiter executable。此为提交文件 mode 错误，不是 ROS graph discovery、DDS 或生产运行逻辑故障。
- 本次仅将 `src/robodog_bringup/scripts/cmd_vel_arbiter.py` 恢复为 Git mode `100755`，保持脚本内容不变；重新核验同目录其它入口 `action_gateway.py`、`command_coordinator.py`、`docking_action_proxy.py`、`mock_navigation_simulator.py` 均为 `100755`。
- 新提交的专用 Bringup CI 必须首先证明 `ros2 run robodog_bringup cmd_vel_arbiter.py` 能成功启动，再核验全包 CTest 与精确 TF dropout 场景；CI 通过且日志确认最终 `/cmd_vel` 零输出后才开放 VM pull。Domain 92 不重启、不 transition、不发送任何 Navigate/Dock/Undock Goal。


## Domain 98 TF subscription post-match sample handshake 与 Footprint static publisher 诊断（2026-12-20 / v0.3.405）

- 专用 Bringup CI run **50620490585**（测试 SHA `73fc160a490dd3db783980f3a3129c7ad9aaca28`）已确认 Arbiter executable permission 恢复有效：Pipeline 测试能启动真实 Arbiter 进程并发现 Footprint/TF subscribers；不再出现 `No executable found`。
- 同一轮仍有 2 个集成测试失败。Domain 98 速度链路首条 Footprint 被状态明确拒绝为 `footprint_transform_unavailable`，但原断言没有附 child process log，故 TF2 具体 exception 尚未从 CI 输出确认。
- 新 TF publisher 握手：启动时仅计数已广播 TF；当且仅当 Arbiter 与 Collision Monitor 两个 `/tf` subscriber 均匹配后，清空旧样本窗口并重新累计 11 条 post-match TF，只有该窗口形成后才允许 Footprint publisher 使用约 100ms 前的样本。此修正避免将 listener discovery 之前发出的 TF 样本误作可查询样本。初始 Footprint 失败时现在同时附 Arbiter、Smoother、Collision Monitor 和 Lifecycle Manager 日志，以输出真实 TF2 exception。
- `FootprintTestPublisher` 现在等待 Arbiter `/tf_static` endpoint 匹配后重新广播静态变换，并保留 publish count、last publish monotonic、publisher exception。Docking Authority 失败信息增加最新 Arbiter status 与上述发布器健康数据；不放宽 0.5s Footprint freshness 或 50ms TF lookup timeout。
- Domain 94 Docking test 在 run `50620490585` 的失败日志显示 Footprint receive interval `6090.63ms`，当前消息 stamp age `2723.98ms`，相对上次接受 stamp 增长 `3383.03ms`，因此 Arbiter 正确按 `stale_stamp` 拒绝并保持 Gate closed；尚无证据证明这是 Arbiter 误关 Gate。新增发布器统计用于下一轮区分发布线程停顿、DDS backlog 与 callback starvation。
- 当前专用 CI Gate 保持关闭。需在新 run 中确认所有 CTest 通过，并特别复核动态 TF initial admission、真实 TF dropout rejection 和最终 zero output。VM 不 pull；Domain 92 不重启、不 transition、不发送导航/Dock/Undock Goal。


## Domain 98 动态 TF / Footprint publisher 停更诊断（2026-12-20 / v0.3.406）

- 专用 Bringup CI run **50621303879**（测试 SHA `b0025dedc5683aa8ca9851dce3d4cf050c0fc0a0`）完成 `failure`：19 项 CTest 中 18 项通过，唯一失败为 `test_velocity_safety_pipeline_integration`；同一 SHA 的 ROS 2 package CI run **50621303987** 在 Jazzy/Noble、Humble/Jammy 两项均通过。
- 新一轮 Domain 98 日志证实：Arbiter executable 正常启动，Footprint 与动态 TF publisher 均发现 2 个订阅端；初始消息成功进入 validator，并最终出现 `Footprint motion gate READY`。之后 gate 因 `footprint_not_fresh` 关闭。最终失败状态为 `footprint_valid=true` 但 `footprint_fresh=false` / `footprint_ready=false`；一次 `stale_stamp` 诊断记录接收间隔 **1253.64ms**、stamp age **1423.08ms**。合成 publisher 的异常字段为空，但旧诊断尚未记录动态 TF sample window 是否停更、订阅数是否波动或后台线程是否存活。
- 测试驱动当前仅当 `latest_tf_stamp_ns` 严格前进时才发周期 Footprint；当 TF window 无新样本时会静默跳过 Footprint，Arbiter 随后按 0.5s freshness timeout 正确关闭 Gate。下一轮仅为测试诊断增加 TF broadcaster heartbeat、最后 TF stamp、订阅数、sample-window reset/update 计数、线程异常/存活状态，以及 Footprint 最大发布间隔、最后 stamp age 和无新 stamp 跳过次数。失败断言会输出这些状态，定位 publisher 停顿究竟发生在 TF broadcaster、窗口握手还是 Footprint publisher 层。
- 本次只增加测试夹具可观测性，不更改 Arbiter 生产代码、50ms exact-stamp TF lookup、0.5s Footprint timeout、输入/租约 timeout 或 fail-closed 行为；不通过延长 timeout 或改用 latest-TF 来绕过问题。
- Domain 98 测试继续使用合成输入和无底盘消费者；Domain 92 长期 Mock Bringup 保持不动。**CI Gate 仍关闭：不要求 VM pull，不运行 VM Domain 98**，直到新专用 Bringup CI 通过并检查最终零输出断言。


## Arbiter Footprint TF 等待与速度/授权 callback group 隔离（2026-12-20 / v0.3.407）

- 专用 Bringup CI run **50622163885**（测试 SHA `552cf5e9579560de0bc34ca4729a5da91af3ca32`）完成 `failure`：19 项 CTest 中 18 项通过；唯一失败为 `test_velocity_safety_pipeline_integration` 的动态 TF dropout 断言。同一提交的 ROS 2 package CI run **50622163914` 已通过 Jazzy/Noble 与 Humble/Jammy 两项。
- 本轮失败状态明确包含 `active_source=nav`、`lease_fresh=true`，但 `input_fresh=false`，Footprint rejection reason 为 `stale_stamp`，而断言预期为 `footprint_transform_unavailable`。测试中的协议、NAV Twist、scan publisher 持续运行；Arbiter 的 Footprint exact-stamp TF lookup 最长阻塞 50ms。
- 根因定位为 callback-group 互斥范围：Footprint subscription 原来与 Coordinator、NAV/DOCK Twist 订阅以及状态 timer 共用默认 MutuallyExclusive callback group。MultiThreadedExecutor 的多个 worker 无法绕过同一 callback group 的互斥锁；Footprint callback 等待 TF 时，其他默认组 callback 无法及时处理，导致 NAV input freshness 超时。仅增加 worker 数无法消除该组内串行约束。
- 生产修正：新增独立的 `MutuallyExclusiveCallbackGroup` 专供 Footprint subscription 使用。这样 Footprint callback 在最多 50ms 的 exact-stamp TF lookup 中等待时，默认组仍可处理 Coordinator protocol、velocity commands 和 Arbiter timer；Footprint callback 自身仍保持串行，避免 validator / stream 状态被并发修改。TF Listener 继续使用自身 Reentrant callback group。没有改动任何 timeout、时间戳规则或 fail-closed 行为。
- 测试修正：TF dropout 专项断言失败时，同时输出 TF broadcaster/Footprint publisher counters、sample window 和线程状态，以及 Arbiter、Velocity Smoother、Collision Monitor、Lifecycle Manager 子进程日志，避免只看到一条 status 字符串。
- 新生产/测试改动需要新的专用 Bringup CI 完整验证：19/19 CTest、TF dropout 必须观察到 `footprint_transform_unavailable`，同时 `input_fresh=true`、`lease_fresh=true`，并确认 Arbiter-selected 与最终 `/cmd_vel` 均为零，恢复后重新通过 Footprint readiness 与新授权/新速度输入。**VM Gate 继续关闭**：CI 成功前不 pull、不运行 VM Domain 98；Domain 92 不重启、不 transition、不发送导航/Dock/Undock Goal。


## Arbiter Executor worker capacity 与三类 callback group 并发（2026-12-20 / v0.3.408）

- 专用 Bringup CI run **50622927445**（测试 SHA `6701fed29ea631ce34a94cfe3cf334b962244414`）完成 `failure`：仍为 18/19 CTest 通过，唯一失败在速度链路启动等待 Footprint-ready/authorized 阶段。
- 新增诊断显示 TF broadcaster 发布 670 次、TF subscriber 数持续为 2、sample window 更新 612 次且无 TF publisher exception；Footprint publisher 成功发布 60 次、最大相邻发布间隔约 109.5ms，发布线程存活且无异常。当前状态为 `footprint_valid=true`、`footprint_fresh=true`、`awaiting_additional_valid_footprint`，但 `active_source=none`、`input_fresh=false`。
- 上一提交已把 Footprint subscription 隔离到独立的 MutuallyExclusive callback group；但 Arbiter executor 仍只有 2 个 worker，而当前有三类需要同时推进的 callback group：Footprint admission（可能阻塞等待最多 50ms 的 exact-stamp TF）、Reentrant TF listener（接收 transform）、默认组（Coordinator protocol、NAV/DOCK Twist 和 timer）。只有 2 个 worker 时，前两类同时运行即可耗尽 worker slot，默认组虽已不与 Footprint 共享互斥锁，仍可能因没有执行线程而饥饿。
- 本次将 Arbiter 的 MultiThreadedExecutor worker 数从 2 增至 **3**，并在入口注释记录三类并发需求。Footprint callback 仍是独立 MutuallyExclusive group，TF Listener 仍为 Reentrant group，默认组逻辑不变。所有 TF lookup、Footprint、lease 和 velocity timeout 与 fail-closed 规则保持不变。
- 下一轮专用 CI 必须证明 startup 能达到 Footprint-ready + Coordinator NAV grant + fresh NAV command；并跑完 PolygonStop、FootprintApproach、未映射 frame、真实 TF dropout（要求 input/lease fresh 且 footprint_transform_unavailable）以及 Arbiter-selected/final zero 与恢复断言。**VM Gate 保持关闭**，CI 全绿并检查日志前不 pull、不运行 Domain 98；Domain 92 不受影响。


## PolygonStop 集成失败诊断与 LaserScan / Collision Monitor 状态握手（2026-12-20 / v0.3.409）

- 专用 Bringup CI run **50623600115**（提交 `4e3997305c3801c9a57247794f45f0b86a68e768`）失败，目标 `test_velocity_safety_pipeline_integration` 已越过 Arbiter Footprint-ready 授权和完整速度链启动断言；失败发生在首次 PolygonStop 场景：上游 selected/smoothed 仍在运动时，3 秒内未观察到最终 `/cmd_vel` 连续零值。同一提交的 ROS 2 package CI run **50623600105** 在 Jazzy/Noble、Humble/Jammy 均通过。
- 这轮证据只证明 PolygonStop 最终零输出断言失败；旧断言没有附 Collision Monitor 节点日志，也没有订阅并记录 `/collision_monitor_state`，因此尚不能区分 LaserScan 未交付、数据变换失败、有效点未进入 polygon、Stop polygon 未触发或动作未传到输出端。不得将失败未经证据归因于 Arbiter Executor。
- 测试专项增加 `CollisionMonitorState` 订阅并记录 polygon/action 状态；显式等待 `/scan` publisher 与 Collision Monitor source subscriber 匹配；记录真实发布的 obstacle scan 次数、最后一帧 ranges/stamp。PolygonStop 断言先要求收到 `PipelineStopZone + STOP` 状态，再确认最终 `/cmd_vel` 为零且上游仍运动；失败信息输出 Arbiter status、scan subscription、selected/smoothed/final 与 collision state 样本尾部、publisher/TF diagnostics，以及 Arbiter、Smoother、Collision Monitor、Lifecycle Manager 子进程日志。
- 本次仅增强 Domain 98 合成集成测试的握手、状态观测和失败诊断，不修改 Arbiter、Velocity Smoother 或 Collision Monitor 生产参数/行为；不放宽 source timeout、TF tolerance、Footprint freshness、lease/input timeout，不以跳过 PolygonStop 断言或把 stop 改成 slowdown 来规避失败。
- **VM Gate 继续关闭**：新专用 Bringup CI 必须重新通过并确认 PolygonStop 实际状态与最终 zero output，再继续审核 FootprintApproach、未映射 frame、TF dropout、Footprint/input/source timeout 与恢复测试。不得 VM pull 或运行 Domain 98；Domain 92 不重启、不做 lifecycle transition、不发送 Navigate/Dock/Undock Goal。


## Domain 98 初始 Footprint 有界重发与 freshness 握手（2026-12-20 / v0.3.410）

- 专用 Bringup CI run **50624557041**（提交 `76ef7eb509efd2958ca5fbeb64972439b5b2364b`）失败：19 项 CTest 中 18 项通过；速度链集成测试在 PolygonStop 之前的初始 Footprint admission 失败。同一提交的 ROS 2 package CI run **50624557107** 在 Jazzy/Noble、Humble/Jammy 均通过。
- 日志明确显示 Arbiter 收到唯一初始 Footprint 时 stamp age 为 **507.66ms**，超过生产 `footprint_timeout_sec=0.5` 的 freshness 窗口；状态为 `footprint_rejection_reason=stale_stamp`、`footprint_valid=false`。Footprint publisher 已匹配 2 个订阅端，动态 TF publisher 也匹配 2 个 listener。Lifecycle Manager 随后进入 ACTIVE；Nav2 Collision Monitor 因没有有效观测源而执行 `invalid source` stop。这一轮尚未到达 PolygonStop/FootprintApproach 断言，不能据此评价多边形避障触发情况。
- 根因是测试只发送一次初始 Footprint；在多进程 DDS discovery、Lifecycle activation 和 executor 调度期间，该样本可能在 Arbiter callback admission 前超过 0.5s。单次消息被正确拒绝后，测试只等待状态而没有发送新 stamp，故无法自恢复。
- 测试改为最多 3s 的有界初始握手循环：每 50ms 取 broadcaster 已发送且留有 TF buffer 余量的递增 stamp，发布新的 Footprint，直到 Arbiter 明确报告 `footprint_valid=true` 且 frame 为 `odom`；失败时输出尝试次数、最后 stamp age、publisher/TF 统计及子进程日志。确认初始 admission 后，再按原顺序 bootstrap Coordinator epoch 并启动既有 10Hz Footprint stream，以维持两条连续有效消息门槛。
- 仅修改 Domain 98 集成测试与本任务台账；**不**改变生产 0.5s Footprint freshness、50ms exact-stamp TF lookup、2-message readiness、input/lease timeout 或任何 fail-closed 规则。新专用 Bringup CI 必须从该提交重新完整验证，且通过启动门槛后确认 PolygonStop 状态/最终零输出、FootprintApproach、TF dropout、恢复和其它故障注入。
- **VM Gate 保持关闭**：不得 pull 或运行 Domain 98；Domain 92 不重启、不做 lifecycle transition、不发送 Navigate/Dock/Undock Goal。VM 仅在专用 Bringup 全部 19/19 通过、通用 ROS 2 CI 通过并审核最终零输出日志后才考虑更新。


## Domain 98 合成 TF 发布节奏与 exact-stamp Footprint admission 负载控制（2026-12-20 / v0.3.411）

- 专用 Bringup CI run **50625403149**（提交 `2f6ad1130a57ce965684e7ff5870188327dfbff8`）失败于 Arbiter Footprint-ready / authorized startup；通用 ROS 2 CI run **50625403118** 的 Jazzy/Noble、Humble/Jammy 两项均通过。
- 有界初始 Footprint 重发修正确实让 Arbiter 短暂进入 `Footprint motion gate READY` 并接受 Coordinator NAV authority；随后 Gate 因 `stale_stamp` 反复关闭。日志中 Footprint receive interval 曾达 **301ms、1008ms、1138ms**，stamp age 达 **528ms、1141ms、1228ms**；publisher 线程仍存活，Footprint 最大发布 gap 约 **226.6ms**。同时 Arbiter TF Buffer 多次比 Footprint stamp 落后，例如请求时间 `1797770105.759577`，而 Buffer 最新 TF 仅 `1797770105.361667`，产生约 **397ms** future extrapolation，最终按 `footprint_transform_unavailable` 拒绝。该轮仍未进入 PolygonStop。
- 该测试夹具此前以约 **100Hz** 广播动态 TF，并保留最近 11 条中的最旧 stamp（约 100ms 前）；在 CI 执行器/容器调度落后时，独立 Arbiter TF Listener Buffer 会落后于 broadcaster。Footprint callback 的 exact-stamp lookup 最长等待 50ms；高频 TF callback backlog 会放大 buffer 与 publisher 时间差，导致已广播但尚未进入 Arbiter buffer 的时间戳被 Footprint validator 拒绝。
- 将合成动态 TF broadcaster 调整为 **25Hz**，保留 5 个已广播样本并使用其中最旧 stamp（约 160ms 前），以减少 TF listener callback backlog，同时维持 stamp 在 0.5s Footprint freshness 窗口内。继续保留 10Hz 周期 Footprint、精确消息时间戳、TF dropout 时向前推进 stamp、50ms exact-stamp lookup 和全部 fail-closed 生产规则。
- 本次仅改变 Domain 98 测试夹具 TF 合成发布速率/样本窗口，不改生产 Executor 线程数、callback groups、Footprint/TF/lease/input timeout、validator 规则或 Nav2 参数。后续 Bringup CI 必须重新证明初始 admission 稳定，并实际进入 PolygonStop 与 TF dropout/恢复断言；否则不因通用 CI 通过而放行。
- **VM Gate 保持关闭**：不得 VM pull 或运行 Domain 98；Domain 92 不重启、不做 lifecycle transition、不发送 Navigate/Dock/Undock Goal。


## Domain 98 TF dropout assertion and fail-closed command-cache semantics（2026-12-20 / v0.3.412）

- 用户虚拟机在提交 d3d8ae3a9de0c144c16e1364fcb06f21dcf51d9c 上确认 `colcon build --packages-up-to robodog_bringup` 成功（4 个包，退出码 0），Domain 98 测试前 graph 为空，目标 CTest #18 实际运行。
- 本地集成测试已经越过 Footprint-ready/NAV 授权、完整速度链、PolygonStop（收到 `PipelineStopZone + STOP` 且最终 `/cmd_vel` 连续归零、上游仍运动）、PolygonStop 清障恢复、FootprintApproach 正常/扩大/还原 Footprint 响应、未映射 Footprint frame fail-closed 和有效 frame 恢复。Collision Monitor 日志分别确认 PolygonStop stop/continue 与 approach 减速。
- 唯一已确认的本次目标测试失败位于 TF dropout 断言：状态为 `active_source=nav`、`lease_fresh=true`、`footprint_rejection_reason=footprint_transform_unavailable`、`output_enabled=false`，但 `input_fresh=false`，而旧断言错误要求 `input_fresh=true`。
- 该状态符合现有生产安全语义：`FootprintMotionGateCore.set_footprint_ready(False)` 会调用 `authority.clear_command_cache()`，有意清除旧 NAV/DOCK 速度命令，避免 Footprint/TF 恢复后重放故障前命令。因此 gate 因 TF 失效而关闭时，内部 `input_fresh=false` 是预期结果；它不代表外部测试输入停止。此时 Coordinator 仍持续心跳，`active_source=nav` 且 `lease_fresh=true`，测试驱动的协议和 NAV 消息发布计数也继续增长。
- 本次仅修正集成测试语义：TF dropout 状态要求 `active_source=nav`、`lease_fresh=true`、`input_fresh=false`、Footprint invalid/not-ready、`output_enabled=false` 和 `footprint_transform_unavailable`；另外明确要求故障期间测试驱动的协议与 NAV 发布计数继续增长且无 publisher exception，再检查 Arbiter-selected 与最终输出为零。生产 Arbiter、callback groups、Executor、0.25s input timeout、0.5s Footprint timeout、0.5s lease timeout、50ms exact-stamp TF lookup 及所有 fail-closed 规则均不修改。
- 下一次用户虚拟机验证应重新运行同一 Domain 98 单项 CTest，确认 TF dropout 断言后继续执行恢复、Footprint outage、input timeout、scan timeout、Coordinator revoke 和 lease timeout 场景；编译/测试由用户本地虚拟机执行并反馈。
- **VM/真机结论边界不变**：此测试为 Domain 98 合成输入、无底盘消费者；不代表真实 Lite3/Orin 运动安全。Domain 92 长期 Mock Bringup 保持不动。


## robodog_bringup 完整 CTest 套件 VM 回归（2026-12-20 / v0.3.413）

- 用户 VM 在 `nav` 分支、提交 `02fdc8ff08dd4391308ae59492f5cc2432b2515d` 上完成验证。此前 `colcon build --packages-up-to robodog_bringup` 成功，4 个包完成，退出码 0。
- 完整包测试前，用户检查 Domain 98 ROS graph 为空（命令退出码 0）。随后执行 `colcon test --packages-select robodog_bringup --event-handlers console_direct+ --ctest-args --output-on-failure`，CTest **19/19 passed、0 failed**，总测试时间约 39.96 秒，包测试退出码 0。
- 本轮各集成 CTest 均通过：Navigation Authority（Domain 93）、Docking Authority（Domain 94）、Undocking Authority（Domain 95）、Footprint Fault Injection（Domain 96）、Velocity Safety Pipeline（Domain 98）及 Action Gateway（Domain 91）。Core 单元测试及 Docking Action Proxy 测试也通过。Velocity Safety Pipeline 在完整套件中再次通过（pytest 1 passed，约 12.30 秒），此前独立单项运行也已通过。
- `colcon test-result --verbose` 汇总 **600 tests, 0 errors, 0 failures, 0 skipped**。该数字是当前工作区测试结果目录的汇总；本轮明确的全包执行范围以 CTest 19/19 为准，不将 600 误写为本轮单独启动的 CTest 数。
- 本轮没有启动、重启或转换 Domain 92 的长期 Mock Bringup，也没有发送 Navigate/Dock/Undock Goal。VM 的 mock/合成测试只证明对应软件测试路径通过，不代表真实 Lite3、Orin、LiDAR、相机、RTK、底盘控制或真机安全已验证。
- **当前阶段结论**：`robodog_bringup` 包在用户 VM 的构建与完整 CTest 回归通过；此前 TF dropout 断言修正纳入通过结果。后续转入全系统 bringup 的只读接口/数据流核查及剩余定位、感知、规划与硬件适配工作；任何会启动长期 Mock Bringup、切换生命周期或产生运动命令的验证仍需单独制定隔离步骤与安全边界。


## 只读 Navigation Input Contract Monitor 首轮实现（2026-12-20 / v0.3.415）

- 在 `nav` 基线 `e8cec3b0ce327ff4ba07de36a9a7c6857ca13ef0` 上新增纯逻辑输入契约模块 `navigation_input_contract_core.py`、ROS 2 只读节点 `navigation_input_monitor.py` 和单元测试 `test_navigation_input_contract_core.py`。
- Odometry 检查 expected `odom` / `base_link` frame、header stamp age/future skew、pose/twist finite values、非退化 quaternion，以及 pose/twist 6×6 covariance 的长度、有限性、对称性和 PSD。
- LaserScan 检查 expected frame、header stamp、角度/时间/距离参数、ranges/intensities 结构；遵循 LaserScan 语义允许正无穷 no-return，拒绝 NaN 与负无穷。
- TF monitor 检查 `map -> odom` 可查询性与未来 stamp，及 `odom -> base_link` 可查询性、动态 stamp age 和 transform 数值有效性。Mock 静态 map edge 的 `map_to_odom_max_age_sec=0` 默认只禁用 age limit，不禁用可查询/未来 stamp 检查；生产动态 map edge 必须设置正的年龄门限。
- 新节点只发布 `/diagnostics/navigation_input`（可参数化），不发布 TF、不改写输入、不创建 `cmd_vel` publisher、不改变 Arbiter motion gate。默认监测 `/odom`、`/scan`、frames `odom`/`base_link`/`base_link`。
- CMake 注册新的纯逻辑 CTest，包新增 `diagnostic_msgs` runtime dependency。静态审查文档同步更新至 `docs/implementation/nav2_end_to_end_input_chain_audit_20261220.md`。
- **本提交尚未在 VM 编译或测试**。下一步用户先拉取后执行 `colcon build --packages-up-to robodog_bringup`、目标 `test_navigation_input_contract_core` 与全包 CTest；再在隔离 Domain 99 使用合成 simulator/静态 map transform/monitor 做 ROS graph smoke，确认各 DiagnosticStatus 从初始 NOT_RECEIVED 到 FRESH，并注入 stale/frame/TF fault 检查状态变化。
- 不触碰 Domain 92；不发送 Navigate/Dock/Undock Goal；该 monitor 不是生产 safety interlock，也不代表真实 odometry/scan/TF 质量已验证。仅在 `nav` 分支工作，不创建分支、不合并 `main`。


## Navigation Input Contract Monitor executable/QoS 核验（2026-12-20 / v0.3.416）

- 首轮实现提交 `c01110430cd5f8a4061d7b77b562a5748566680b` 新增只读 monitor、纯逻辑 validator、单元测试、CMake 注册与 `diagnostic_msgs` runtime dependency。
- 随后检查 Git tree 发现 monitor 可执行入口 mode 被首轮 Tree 写入设为 `100644`；修复提交 `2480b78b33b1048aec7f3e88ca5808b1a7688965` 将 `src/robodog_bringup/scripts/navigation_input_monitor.py` 恢复为 `100755`。其余新增/修改的 core、test、CMake、package.xml、审查文档和 TaskPlan 均核验为 `100644`。
- 代码复核另将 Odometry/LaserScan subscription 改为 `qos_profile_sensor_data`，避免 monitor 使用 reliable subscriber 时无法匹配 best-effort 传感器 publisher；节点仍然只创建 diagnostics publisher，不创建 TF 或 cmd_vel publisher。
- 当前 `nav` HEAD 为 `2480b78b33b1048aec7f3e88ca5808b1a7688965`。**尚未在用户 VM 编译、运行纯逻辑测试或执行 ROS Domain 99 graph smoke**；本记录仅证明 GitHub 内容与文件 mode 核验通过。
- 下一步用户 VM 安全快进拉取后，构建 `robodog_bringup`，运行 `test_navigation_input_contract_core` 和全包 CTest；随后在隔离 Domain 99 启动合成 simulator、静态 `map -> odom` 和 monitor，检查 Odometry/LaserScan/TF 诊断由 NOT_RECEIVED 转为 FRESH。另对 frame mismatch、stale header/receive timeout 和 TF dropout 做只读诊断注入。
- 不将 diagnostics 作为 Arbiter motion gate；不改变现有速度链、timeout 或 production params。Domain 92 不重启、不 transition、不发送导航/Dock/Undock Goal。只操作 `nav`，不创建分支、不合并 `main`。


## Navigation Input Contract Core 浮点断言修正与 VM 首轮验证结果（2026-12-20 / v0.3.417）

- 用户 VM 已从 `nav` 拉取提交 `ff7f0d9cca0bcaf4c314fd6dd29ce2ab6250873d`；`colcon build --packages-up-to robodog_bringup` 成功，4 个包完成，退出码 0。构建输出确认 `navigation_input_monitor.py` 与 `navigation_input_contract_core.py` 已安装。
- 首次执行新增目标 CTest `test_navigation_input_contract_core` 时，pytest 收集 16 项，**15 passed、1 failed**。唯一失败位于 `TestReceiveFreshness.test_fresh_and_stale`：测试对 `(FRESH, 0.2)` 使用 tuple 精确相等比较，而实现实际返回年龄 `0.20000000000000018`；状态仍为 `FRESH`，差异仅为二进制浮点表示误差。现有证据不表明 freshness 分类逻辑有误。
- 已将该断言改为分别检查状态 `FRESH` 与 `assertAlmostEqual(age, 0.2)`；不修改 `classify_receive_age` 实现或任何 monitor 行为。修复尚未经过用户 VM 重测，不能记录为通过。
- 本次 `colcon test` 输出的 shell `input_contract_core_test_exit_code=0` 与 CTest 的 `1/1 Failed` 不一致；以 CTest/JUnit 明确的失败结果为准。`colcon test-result --verbose` 的 `598 tests, 2 failures` 是当前工作区结果目录累计汇总，不等同于本轮单项测试数量。
- 下一步：用户安全快进拉取修复提交后重跑 `test_navigation_input_contract_core`；目标测试通过后再运行 `robodog_bringup` 全包 CTest，之后才进行隔离 Domain 99 的只读 ROS graph smoke。Domain 92 不重启、不 transition、不发送 Navigate/Dock/Undock Goal；不操作真机。

## Navigation Input Contract Monitor VM 构建与完整包级 CTest 回归（2026-12-20 / v0.3.418）

- 用户 VM 从 `nav` 拉取修复提交 `ad9524016c8908248b2023be71bcd19bfc0d6932`，本地日志软链接修改继续保留。此前在父提交 `ff7f0d9cca0bcaf4c314fd6dd29ce2ab6250873d` 上执行 `colcon build --packages-up-to robodog_bringup` 成功，4 个包完成、退出码 0；输出确认 `navigation_input_monitor.py` 与 `navigation_input_contract_core.py` 已安装。修复提交只调整纯 Python 测试中的浮点断言与 TaskPlan，不改生产逻辑。
- 修复前目标测试曾为 **15 passed、1 failed**，唯一问题是用 tuple 精确比较浮点 age `0.20000000000000018` 与 `0.2`。修复将该测试改为单独断言 `FRESH` 状态，并用 `assertAlmostEqual(age, 0.2)` 比较数值；不修改接收新鲜度算法。
- 修复提交后用户 VM 直接运行目标 CTest：`test_navigation_input_contract_core` **1/1 passed**；pytest 明确为 **16/16 passed**，耗时约 0.27s，CTest 退出码 0。
- 随后用户运行 `ctest --test-dir build/robodog_bringup --output-on-failure`：**20/20 CTest passed、0 failed**，总耗时约 40.72s，退出码 0。原有 Navigation Authority、Docking Authority、Undocking Authority、Footprint Fault Injection、Velocity Safety Pipeline、Action Gateway 集成测试，以及新增输入契约测试均通过。
- `colcon test-result --verbose` 仍报告 `build/robodog_bringup/Testing/20261220-1320/Test.xml` 中 1 条失败；该记录是修复前首次运行生成的历史 XML。当前 CTest 完整套件独立明确为 20/20 passed。没有清理 build/test-results/log 目录，也没有为消除历史记录执行破坏性操作。
- 本轮未启动、重启或转换 Domain 92 的长期 Mock Bringup，没有发送 Navigate/Dock/Undock Goal。以上是用户 VM 的软件构建与合成/隔离测试证据，不代表真实 Lite3、Orin、LiDAR、双目相机、RTK、底盘运动控制或真机安全已验证。
- 下一步：在隔离 **ROS_DOMAIN_ID=99** 做 Navigation Input Monitor 只读 ROS graph smoke，使用 mock simulator 与静态 `map -> odom`，观察 Odometry、LaserScan 和两条 TF edge 的 diagnostics 进入 FRESH；然后再单独验证 stale/frame/TF fault 诊断。Domain 92 继续保持不动，暂不把 diagnostics 接入运动 gate。

## Navigation Input Monitor 首次 Domain 99 Runtime Smoke 与优雅关闭修复（2026-12-20 / v0.3.419）

- 用户在隔离 ROS_DOMAIN_ID=99 完成 graph precheck，节点列表为空（退出码 0）。随后仅启动临时 static_transform_publisher（map -> odom）、mock_navigation_simulator（enable_motion=false）和只读 navigation_input_monitor；三个进程均由 14s timeout 限时运行。未触碰 Domain 92，未启动 Nav2 bringup 或发送任何 Goal。
- 通过 /diagnostics/navigation_input 收到完整 DiagnosticArray：odometry=FRESH（receive age 14.743ms）、laser_scan=FRESH（54.467ms）、tf_map_to_odom=FRESH、tf_odom_to_base=FRESH（stamp age 16.564ms），summary 为 FRESH / all_navigation_inputs_fresh。因此首次 runtime smoke 已证明 monitor 可接收模拟 Odometry、LaserScan、静态 map-to-odom 和动态 odom-to-base TF，并给出一致健康诊断。
- 临时进程收到 timeout SIGINT 后，monitor 与 mock simulator 均记录 RCLError: failed to shutdown: rcl_shutdown already called on the given context。原因是 Jazzy 的 rclpy signal handler 已自动关闭 context，而两个入口的 finally 又无条件调用 rclpy.shutdown()；spin 也需要显式处理 ExternalShutdownException。这不影响已经捕获的 FRESH 数据，但说明退出路径尚未通过。
- 已在 navigation_input_monitor.py 与 mock_navigation_simulator.py 中统一捕获 KeyboardInterrupt 和 ExternalShutdownException，并在 finally 中改用幂等的 rclpy.try_shutdown()；simulator 原有 GC diagnostics stop、速度归零、executor remove/shutdown 和 node destroy 顺序保持不变。监测节点仍只发布 diagnostics，不新增 TF/cmd_vel publisher；simulator 仍通过 enable_motion=false 运行。
- 本次关闭修复尚未在用户 VM 编译或验证。下一步用户先安全快进拉取，再构建 robodog_bringup，之后在 Domain 99 使用 timeout --preserve-status -s INT 重跑 smoke；要求完整 diagnostics 保持 FRESH，三个临时节点正常退出且日志无重复 shutdown traceback。Domain 92 继续保持不动。
- timeout 的普通返回码 124 是命令达到时限的默认表现；重测使用 --preserve-status，以观察被 SIGINT 清理后的实际进程退出码。该 VM 合成测试不代表真实 Lite3、Orin、LiDAR、相机、RTK、定位精度、底盘控制或真机安全已验证。

## Navigation Input Monitor Domain 99 Runtime Smoke 优雅关闭复测通过（2026-12-20 / v0.3.420）

- 用户已拉取关闭修复提交 e8ad5b560a031b275b52064551fc740f201d73a9；`colcon build --packages-up-to robodog_bringup` 成功，4 个包完成、退出码 0。
- 用户重新确认 Domain 99 graph 为空后，以 `timeout --preserve-status -s INT -k 2s 14s` 分别启动静态 map -> odom TF、`mock_navigation_simulator.py(enable_motion=false)` 和 `navigation_input_monitor.py`。Diagnostics echo 成功，odometry、laser_scan、tf_map_to_odom、tf_odom_to_base 四项均为 FRESH；summary 为 `FRESH / all_navigation_inputs_fresh`。本轮接收年龄分别约为 odometry 19.539ms、LaserScan 58.770ms，动态 odom -> base TF stamp age 20.702ms。
- 三个进程经 SIGINT 停止后的实际退出码均为 **0**；monitor 与 simulator 日志无 `rcl_shutdown already called` 或其他 Python traceback。static TF publisher 正常记录 SIGINT。Domain 99 postcheck 的 node list 为空且命令退出码 0。
- 因此，navigation input monitor 的首次只读 ROS runtime smoke、四类输入 FRESH 判定，以及 monitor/simulator 幂等关闭路径均已在用户 VM 的隔离 Domain 99 验证通过。未启动 Nav2 bringup，未发送任何导航、Dock 或 Undock Goal；Domain 92 未受影响。
- 下一步：继续在 Domain 99 做输入丢失故障注入：先确认正常 FRESH，再只终止合成 simulator 并保持 monitor + 静态 map -> odom 运行，观察 odometry/scan 由 FRESH 转 STALE、动态 odom -> base TF 转为 stale/invalid，而静态 map -> odom 仍可查询；恢复 simulator 后确认诊断恢复。随后再单独检查预期 frame mismatch。不要把诊断节点接入运动 gate。
- 证据边界：以上仅是 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 中的模拟软件输入测试，不代表真实 Lite3、Orin、MID-360、相机、RTK、实际状态估计精度或底盘安全已验证。历史 `colcon test-result` XML 未清理；全包当前 CTest 的 20/20 通过结果仍有效。

## Navigation Input Monitor Domain 99 输入中断 / STALE 故障注入通过（2026-12-20 / v0.3.421）

- 用户在 Domain 99 graph precheck 确认节点列表为空后，启动静态 map -> odom TF（17s）、合成 simulator（8s，enable_motion=false）和只读 monitor（17s）。正常阶段捕获的 diagnostics 中 odometry、laser_scan、tf_map_to_odom、tf_odom_to_base 均为 FRESH，summary 为 all_navigation_inputs_fresh。
- simulator 自动停止后继续由 monitor 与静态 TF 发布器运行；第二次 diagnostics 明确观察到 odometry=STALE（reason=receive_timeout，receive age 4.657162s）、laser_scan=STALE（receive_timeout，4.716398s）、tf_odom_to_base=STALE（transform_stale，stamp age 4.658727s），而静态 tf_map_to_odom 仍为 FRESH。summary 正确变为 STALE / one_or_more_navigation_inputs_stale。
- 三个限时进程退出码均为 0；simulator/monitor 日志没有 traceback；Domain 99 postcheck 的 node list 为空且退出码 0。未启动 Nav2 bringup、未发送任何导航/Dock/Undock Goal，Domain 92 未触碰。
- 因此，monitor 对合成数据流中断、动态 TF 过期和静态 TF 不应过期的区分已在用户 VM 隔离 Domain 99 运行验证通过。此结论只适用于测试中的 ROS 消息和 TF 时间戳行为，不代表真实传感器、状态估计或运动安全。
- 下一步：先恢复 simulator 并确认 odometry、scan、动态 TF 的诊断从 STALE 回到 FRESH，静态 TF 继续 FRESH；之后再单独做 expected frame mismatch 注入，核对 INVALID reason 与 summary。保持 Domain 99 隔离，不接入 Arbiter / motion gate，不碰 Domain 92。

## Navigation Input Monitor Domain 99 数据中断恢复测试通过（2026-12-20 / v0.3.422）

- 用户在 Domain 99 确认初始 graph 为空后，启动一个持续 28s 的只读 monitor 和静态 map -> odom TF；先启动 8s 的 mock simulator（enable_motion=false），停止后再启动第二个 10s simulator 实例。全程 monitor 与静态 TF 保持运行。
- 同一个 monitor 的三次 DiagnosticArray 快照依次显示：正常输入 **FRESH**（odometry receive age 18.520ms、LaserScan 17.523ms、动态 TF stamp age 19.750ms）；首个 simulator 停止后 **STALE**（odometry/scan 分别为 receive_timeout，age 5.478710s/5.517891s；odom -> base 为 transform_stale，age 5.480026s；静态 map -> odom 仍 FRESH）；第二个 simulator 启动后恢复为 **FRESH**，odometry/scan receive age 约 19ms，动态 TF stamp age 20.954ms，summary 回到 all_navigation_inputs_fresh。
- 三个临时进程（第二个 simulator、静态 TF、monitor）退出码均为 0；日志无 shutdown traceback；Domain 99 postcheck node list 为空且退出码 0。
- 因此，monitor 在同一运行周期内对合成 odometry、scan、动态 TF 的丢失与恢复能正确执行 **FRESH -> STALE -> FRESH** 转换，静态 map -> odom 在整个动态输入中断期间保持 FRESH。未启动 Nav2 bringup、未发送任何导航/Dock/Undock Goal；Domain 92 未触碰。
- 下一步：在 Domain 99 单独注入 LaserScan expected frame mismatch（仅把 monitor 的 scan_frame 参数设为非匹配测试值），要求 odometry 与两条 TF 保持 FRESH、LaserScan 变 INVALID 且 reason 为 unexpected_scan_frame，summary 变 INVALID；之后可再单独对 Odometry 的 child_frame_id 做 mismatch 测试。保持只读，不接入运动 gate。
- 证据边界：VM 合成消息/TF 测试不证明真实传感器数据、状态估计质量、实际机器人运动控制或真机安全。

## Navigation Input Monitor LaserScan Frame Contract Fault Injection 通过（2026-12-20 / v0.3.423）

- 用户在隔离 Domain 99 进行正常 mock simulator + 静态 map -> odom + monitor 运行；monitor 参数仅将 `scan_frame` 设置为 `intentional_mismatch`，没有修改 simulator 发布的原始消息或仓库生产参数。
- DiagnosticArray 精确显示：Odometry=FRESH；LaserScan=INVALID、reason/message=`unexpected_scan_frame`；tf_map_to_odom=FRESH；tf_odom_to_base=FRESH；summary=INVALID、`one_or_more_navigation_inputs_invalid`。因此 scan frame 合同错误被独立识别，没有连带误判 Odometry 或 TF。
- 三个临时进程退出码均为 0，monitor/simulator 日志无 Python traceback，Domain 99 postcheck node list 为空且退出码 0。
- 进一步审查发现 monitor 的 `base_frame` 参数同时作为 Odometry.child_frame_id 的预期值和 `odom -> base` TF lookup 的 source frame；直接改该参数会同时影响两类诊断，不能用来单独验证 Odometry child frame mismatch。
- 下一步将使用隔离测试话题 `/odom_fault`：订阅正常 mock `/odom` 并转发一份只修改 `child_frame_id=intentional_mismatch` 的消息；monitor 仅将 `odom_topic` 指向 `/odom_fault`，保持 `base_frame=base_link`、原始 /scan 和两条 TF 正常。预期 odometry=INVALID、reason=`unexpected_base_frame`，scan 与两条 TF 仍为 FRESH，summary=INVALID。该测试只在 Domain 99，不触碰 Domain 92，也不接入 motion gate。

## Navigation Input Monitor Domain 99 Odometry Child Frame Contract Fault Injection 通过（2026-12-20 / v0.3.424）

- 用户在 Domain 99 确认初始 graph 为空后，启动静态 map -> odom TF、enable_motion=false mock simulator、临时 Python Odometry fault relay 与 navigation_input_monitor。relay 订阅正常 /odom，将消息深拷贝到 /odom_fault，且只修改 child_frame_id 为 intentional_mismatch；header.frame_id 保持 odom。monitor 仅将 odom_topic 参数指向 /odom_fault，预期 base_frame 保持 base_link。
- DiagnosticArray 精确显示：odometry=INVALID，reason/message 为 unexpected_base_frame；LaserScan=FRESH；tf_map_to_odom=FRESH；tf_odom_to_base=FRESH；summary=INVALID / one_or_more_navigation_inputs_invalid。relay 持续转发（日志计数达到 650），说明 INVALID 来源是 frame contract mismatch，而不是 receive timeout。
- 临时 TF、simulator、relay、monitor 四个进程退出码均为 0；日志无异常 traceback；Domain 99 postcheck node list 为空且退出码 0。relay 是仅用于本次验证的内存脚本，没有写入仓库。
- 因此 Odometry child_frame_id 与预期 base_frame 不一致时，monitor 能独立判为 INVALID，而不误判 LaserScan 或 TF。与先前 LaserScan expected-frame mismatch 注入结果结合，已验证两类输入 frame contract fault 的独立诊断。
- 下一步建议对 Odometry.header.frame_id 做同样的独立 fault injection（保持 child_frame_id=base_link），确认 reason 为 unexpected_odom_frame；之后收束 Navigation Input Contract Monitor 首轮验收，并评估把 monitor 纳入可选 bringup/diagnostics 启动配置（仍保持 read-only，不接入 Arbiter motion gate）。
- 测试仅在 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的 Domain 99 合成话题执行；不证明真实传感器、状态估计质量、真实底盘控制或真机安全。


## Navigation Input Monitor Domain 99 Odometry Header Frame Contract Fault Injection 通过（2026-12-20 / v0.3.425）

- 用户在 ROS_DOMAIN_ID=99 完成初始 graph precheck，节点列表为空；随后启动静态 map -> odom TF、enable_motion=false mock simulator、临时 Python Odometry fault relay 与只读 navigation_input_monitor。relay 订阅正常 /odom，深拷贝后只将 header.frame_id 改为 intentional_mismatch，保留 child_frame_id=base_link，并发布 /odom_fault；monitor 仅将 odom_topic 指向 /odom_fault。
- DiagnosticArray 显示：odometry=INVALID，reason/message 为 unexpected_odom_frame；LaserScan=FRESH；tf_map_to_odom=FRESH；tf_odom_to_base=FRESH；summary=INVALID / one_or_more_navigation_inputs_invalid。relay 日志反复确认 header_frame=intentional_mismatch、child_frame=base_link，计数超过 600，说明该 INVALID 来自 header frame contract，而非消息中断或 child frame 连带错误。
- 静态 TF、mock simulator、fault relay、monitor 四个进程退出码均为 0；monitor/simulator/relay 日志未见异常 traceback；Domain 99 postcheck node list 为空且命令退出码 0。临时 relay 只在本次 shell 内运行，没有写入仓库。
- 至此，Navigation Input Monitor 已在 VM Domain 99 的合成数据路径上分别验证正常 FRESH、输入丢失 STALE、恢复 FRESH -> STALE -> FRESH、LaserScan frame mismatch、Odometry child_frame mismatch、Odometry header_frame mismatch；故障注入均能独立定位对应字段，其他输入诊断保持健康。Monitor 仍为只读节点，仅发布 diagnostics，不接入 Arbiter/motion gate。
- 验证边界：测试在 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的合成消息与 TF 上执行；不证明真实传感器、定位估计质量、时间同步精度、Lite3 底盘控制或真机安全。全程未启动 Nav2 Bringup、未发送 Navigate/Dock/Undock Goal，未触碰长期运行的 Domain 92。
- 下一步：在关闭修复后的当前代码上重跑一次 `ctest --test-dir build/robodog_bringup --output-on-failure`，确认完整包级回归仍为 20/20；该命令使用已有 build，不清理历史测试 XML 或日志。通过后再收束 monitor 首轮验收，并评估以显式参数 opt-in 的方式纳入独立 diagnostics Launch（保持默认不启动、read-only、不连接 motion gate），随后回到完整导航链剩余集成工作。


## Navigation Input Monitor 关闭修复后全包 CTest 回归通过（2026-12-20 / v0.3.426）

- 用户在 Ubuntu 24.04 / ROS 2 Jazzy VM 的 `~/workspace/robdog_nav2` 工作区，对现有 `build/robodog_bringup` 执行完整 `ctest --output-on-failure`。结果为 **100% tests passed，20/20 passed，0 failed，退出码 0**；总耗时约 43.45s（pytest label 汇总约 43.44s*proc）。
- 本次回归覆盖 cmd_vel arbiter/lease、coordinator protocol、footprint freshness/validator/stream/motion gate、command/docking coordinator、action gateway、navigation/docking/undocking authority integration、footprint fault injection、velocity safety pipeline，以及 navigation input contract core。此前 20 项全包回归通过是在 monitor/simulator 幂等关闭修复之前；本轮结果补齐了修复后完整套件回归证据。
- 用户命令首行的 `cd ~/workspace/robodog_nav2` 多写了一个 `o`，该次 `cd` 报路径不存在；但 shell 未启用 `set -e`，保留在命令执行前已位于的正确工作目录。CTest 实际使用路径 `/home/earl/workspace/robdog_nav2/build/robodog_bringup`，所以测试确实在项目工作区运行。命令最后的 `exit "$CTEST_RC"` 在退出码为 0 后主动结束 shell，导致 SSH/终端显示 logout / connection closed；这不是 CTest 失败或 ROS 节点崩溃。
- 本轮没有清理历史 CTest XML、构建产物或日志；没有触碰 VM 未提交日志软链接。Domain 92 长期 Mock Bringup 未重启或转换生命周期；未发送 Navigate/Dock/Undock Goal。Domain 99 故障注入与退出码证据保持见 v0.3.420–v0.3.425。
- **当前 Navigation Input Contract Monitor 首轮软件验收证据**：纯逻辑测试纳入全包 CTest；Domain 99 中正常输入 FRESH、数据中断 STALE、恢复 FRESH、LaserScan frame mismatch、Odometry child_frame mismatch 与 header.frame_id mismatch 均已逐项验证；monitor/simulator SIGINT 幂等关闭通过；关闭修复后的全包 CTest 再次 20/20 通过。该结论仍仅限 x86_64 VM 与合成消息/TF 软件验证，不等同真实传感器、状态估计精度、机器人运动链或真机安全验收。
- 下一步：收束 monitor 首轮验收审查，并评估通过显式 opt-in 参数接入独立 diagnostics Launch（默认不启动、只读、不连接 Arbiter/motion gate）；之后回到完整导航链剩余集成，不继续无目标地扩展重复故障注入。Domain 92 继续保持不动；只操作 `nav`，不创建分支、不合并 `main`。


## Navigation Input Monitor 独立 Opt-in Diagnostics Launch 首版接线（2026-12-20 / v0.3.427）

- 新增 `src/robodog_bringup/launch/navigation_input_diagnostics.launch.py`，通过现有 CMake `install(DIRECTORY launch ...)` 自动安装，不改 CMakeLists 或 package.xml；monitor executable 已由现有 `install(PROGRAMS ...)` 提供，`launch` / `launch_ros` / `diagnostic_msgs` runtime dependencies 已声明。
- 新 Launch 仅启动 `navigation_input_monitor.py`，`enabled` 默认 `false`，只有显式传入 `enabled:=true` 才创建 monitor Node。它未被包含进 `mock_bringup.launch.py` 或 `nav2_mock_bringup.launch.py`，因此现有 bringup 默认行为和主 Nav2 Launch 图不变。
- 提供可覆盖的 topics、frames、use_sim_time、receive/stamp/TF timeout、future tolerance 和 diagnostics publish rate；所有数值与布尔参数显式类型化。Launch 不启动模拟传感器、静态 TF、Nav2、运动控制或生命周期管理器；不发布 TF/cmd_vel，也不连接 Arbiter/motion gate。
- README 增加独立启动用法及安全边界。该次仅为 GitHub 源码/文档提交，**尚未在用户 VM 构建、安装或运行 Launch 验证**；不得将其描述为 Launch smoke 已通过。
- 下一步：用户安全快进拉取后在隔离 ROS_DOMAIN_ID=99 先确认 graph 空，构建 `robodog_bringup`；运行 Launch 默认 `enabled:=false` 验证不创建 monitor，再运行 `enabled:=true` 验证出现 `/navigation_input_monitor` 且只发布 `/diagnostics/navigation_input`、只订阅 Odometry/LaserScan/TF。两次均验证退出码与 Domain 99 postcheck；不得触碰长期 Domain 92。
- 证据边界保持不变：此前 Domain 99 合成输入诊断和 20/20 CTest 通过不代表真实传感器、定位质量、Lite3 运动控制或真机安全。


## Navigation Input Diagnostics Launch 默认关闭 / 显式启用 VM 验证通过（2026-12-20 / v0.3.428）

- 用户从 `nav` 拉取提交 `d3e2df06245aae8b8e47702235a8a244158b60f9`；`colcon build --packages-up-to robodog_bringup` 成功，4 个包完成，退出码 0。Launch `--show-args` 正常，`enabled` 默认值为 `false`，其余 use_sim_time、topic/frame、freshness/TF/future timeout 和 publish rate 参数均可见。通过 `ros2 pkg prefix` 和 `find` 确认 Launch 文件已安装到 `share/robodog_bringup/launch`；当前 symlink install 指向仓库 source 文件。
- Domain 99 默认关闭测试：precheck node list 空、退出码 0；不传 `enabled` 启动 Launch，运行至 SIGINT 限时结束，Launch 退出码 0；日志只有 launch 初始化信息，无 monitor process started；postcheck 仍为空、退出码 0。证实默认参数下不会创建 monitor 或改变 ROS graph。
- Domain 99 显式启用测试：precheck 为空；显式传入 `enabled:=true` 后出现唯一业务节点 `/navigation_input_monitor`。Node info 显示 subscriptions 为 `/odom`（Odometry）、`/scan`（LaserScan）、`/tf`、`/tf_static`；业务 publisher 仅为 `/diagnostics/navigation_input`，另有 rclpy 标准 `/parameter_events` 与 `/rosout`。无 TF 或 cmd_vel publisher，无 Action server/client。Diagnostics topic verbose info 确认唯一 publisher 为 monitor；当时 subscription count=0 是因为未启动 echo consumer，不表示无 publisher。进程经 SIGINT cleanly finished，Launch 退出码 0，Domain 99 postcheck 空且退出码 0。
- 由此，独立 Diagnostics Launch 的源码构建、安装、参数暴露、默认关闭、显式 opt-in、只读接口形态与优雅关闭均在用户 VM / Domain 99 验证通过。尚未通过本 Launch 加合成输入源的同一轮测试观察全 FRESH DiagnosticArray；该项作为接下来最后一项 Launch 输入集成 smoke。
- 下一步：在 Domain 99 precheck 空后，只启动 `static_transform_publisher map->odom`、`mock_navigation_simulator.py(enable_motion=false)` 和新 Diagnostics Launch（`enabled:=true`），通过 `ros2 topic echo /diagnostics/navigation_input` 确认 Odometry、LaserScan、map->odom、odom->base 全部 FRESH；全程不启动 Nav2、不连接 motion gate、不触碰 Domain 92。通过后收束 monitor 首轮验收，回到导航链剩余集成。
- 证据边界：VM 运行的是合成消息与静态 TF；本结果不证明真实传感器质量、状态估计精度、时间同步、Lite3 运动控制或真机安全。


## Navigation Input Diagnostics Launch + Synthetic Inputs 全 FRESH 联合验证通过（2026-12-20 / v0.3.429）

- 用户在 ROS_DOMAIN_ID=99 完成空 graph precheck 后，同时启动 static `map -> odom` TF publisher、`mock_navigation_simulator.py(enable_motion=false)` 与独立 `navigation_input_diagnostics.launch.py enabled:=true use_sim_time:=false`；没有启动 Nav2 或 Arbiter/motion gate。
- 用户通过 `ros2 topic echo --once /diagnostics/navigation_input` 收到 DiagnosticArray，五项状态全部为 FRESH：Odometry（reason=`odometry_contract_valid`，receive age 0.011001s、stamp age 0.001548s）；LaserScan（reason=`laser_scan_contract_valid`，receive age 0.050180s、stamp age 0.001717s）；`map -> odom` transform_available；`odom -> base_link` transform_available（stamp age 0.013065s）；summary=`all_navigation_inputs_fresh`。Echo 退出码 0，证明该 Launch 下 monitor 与合成输入的真实运行数据路径端到端连通。
- static TF publisher、mock simulator、diagnostics Launch 三个进程在 timeout SIGINT 后退出码均为 0；monitor launch log 显示节点 process started，read-only ready 日志明确声明不创建 TF/cmd_vel publisher，随后 process finished cleanly。Domain 99 postcheck node list 为空、退出码 0。
- 结合 v0.3.428 的默认关闭（不创建节点）、显式启用只读 graph inspection、构建/安装与参数检查，以及本次全 FRESH 输入联调，**Navigation Input Contract Monitor 首轮软件验收已收束**。它可作为独立 opt-in diagnostics 使用；不得接入 Arbiter/motion gate，除非未来另行设计、审查并验证安全闭环。
- 本轮证据仅来自 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的合成 Odometry、LaserScan 与 TF；不证明真实传感器噪声/时钟同步、实际 estimator covariance 质量、定位精度、Lite3 底盘控制或真机安全。Domain 92 长期 Mock Bringup 未触碰；未发送 Navigate/Dock/Undock Goal；四个本地日志软链接未清理或覆盖。
- 下一阶段不继续重复 monitor fault injection，回到完整导航系统剩余集成。优先检查并处理既有 velocity safety pipeline 中的 **Footprint 精确时间戳 TF Gate / 真正动态 TF dropout fail-closed 验证 Gate**（TaskPlan 的先前记录仍标注 VM Gate 关闭，除非后续提交/CI 记录已明确解除）；之后继续真实状态估计/传感器适配接口、感知/可通行性与完整 Nav2 链路。所有生产运动链测试仍须使用隔离 ROS Domain 和无真实底盘消费者。


## Navigation Input Diagnostics 首轮验收收束与下一阶段顺序校正（2026-12-20 / v0.3.430）

- v0.3.429 的联合测试已经确认：新独立 Diagnostics Launch 与合成 Odometry、LaserScan、动态 `odom -> base_link` TF、静态 `map -> odom` 同时运行时，五项 diagnostics 全部 FRESH / `all_navigation_inputs_fresh`；三进程退出码均为 0，Domain 99 最终为空。结合 v0.3.428 默认关闭/显式启用检查，Navigation Input Monitor 首轮软件验收正式结束。
- **更正 v0.3.429 对 Footprint TF Gate 状态的表述**：不应再把该 Gate 描述为仍待 VM 首次验证。TaskPlan v0.3.412 记录了 TF dropout 断言语义修正；v0.3.413 随后明确记录用户 VM 在提交 `02fdc8ff08dd4391308ae59492f5cc2432b2515d` 完成 `robodog_bringup` **19/19 CTest passed**，并明确 Velocity Safety Pipeline（Domain 98）集成测试通过、TF dropout 断言修正纳入通过结果。更近的本轮关闭修复后 20/20 全包 CTest 也再次执行并通过同一 `test_velocity_safety_pipeline_integration`。因此按已有 VM 证据，不需要重复 Domain 98 TF dropout 测试；其证据边界仍是隔离 VM 合成消息/无底盘消费者，不代表真机安全。
- v0.3.429 中“优先检查并处理既有 velocity safety pipeline 的 Footprint 精确时间戳 TF Gate / 真正动态 TF dropout 验证 Gate”的下一步措辞作废。正确的下一阶段是沿 v0.3.413 已列出的方向推进：**全系统 Mock Navigation Bringup 的只读 ROS Graph、Action endpoint owner、关键 topic publisher/subscriber 和 lifecycle 状态核查**，随后按实际缺口推进 localization/state-estimation、perception/traversability、planning 与硬件适配接口。
- 首轮全系统 Graph 核查只允许在空的隔离 Domain 99 执行；可启动 `nav2_mock_bringup.launch.py` 的软件模拟栈，但不发送任何 Navigate/Dock/Undock Goal，不发布人工速度命令，不执行 lifecycle transition，不连接真实底盘。检查完成必须确认 Domain 99 清空；Domain 92 长期 Mock Bringup 不触碰。
- 只读 Graph 核查通过不代表完整导航行为/闭环 E2E 已通过。后续 Navigation Goal、动态避障行为、四足运动接口及实物验证要按独立测试设计与安全 Gate 分步开展。


## Full Mock Navigation Bringup 首轮只读 Action Graph 检查（2026-12-20 / v0.3.431）

- 用户在隔离 ROS_DOMAIN_ID=99 确认初始 graph 为空后，以 50s SIGINT timeout 启动 `nav2_mock_bringup.launch.py`；10s 后进行只读 Action discovery。未发送 Navigate/Dock/Undock Goal，未发布人工速度命令，未执行生命周期转换。
- `ros2 action list -t` 成功列出 Nav2 planner/controller/behavior Action，以及 public/internal Navigate、Dock、Undock endpoint。公共 `/navigate_to_pose` 的 Action Server 数量为 1，owner 为 `/action_gateway`；内部 `/nav2_internal/navigate_to_pose` Server 数量为 1，owner 为 `/bt_navigator`，clients 为 `/bt_navigator`、`/docking_server`、`/action_gateway`。这与 Gateway 外部入口、Nav2 BT Navigator 内部执行者的预期拓扑一致。
- 同一时刻 `ros2 node list --no-daemon` 返回空字符串但退出码 0，而 Action list/info 已成功发现 endpoints；因此本轮不将 Node List discovery 判定为通过，也不据此推断节点不存在。后续检查使用 node-specific lifecycle service、topic endpoint 与其他 discovery 信息继续核对，并保留这一 CLI/graph 发现不一致待解释。
- Launch 退出码 0；日志 tail 显示 controller/planner/route/behavior/smoother/BT navigator/map server/collision monitor/docking server、Gateway、Coordinator、Arbiter 等子进程均 cleanly finished。关闭阶段 Arbiter 输出 `Footprint motion gate CLOSED: node_stopping`，属于节点停止路径，不是本轮运行时故障断言。Domain 99 postcheck 空、退出码 0。
- 当前只确认公共与内部 NavigateToPose owner；public/internal DockRobot、UndockRobot owner、Lifecycle active states、速度/footprint/scan/protocol topic publisher/subscriber，以及 Node List discovery 空结果仍待进一步只读核对。
- 下一步仍在 Domain 99、仅启动 Mock Bringup：检查 `/dock_robot`、`/undock_robot` 与 `/docking_server_internal/*` Action owner；调用各 LifecycleNode 的 `ros2 lifecycle get` 只读服务；使用 `ros2 topic info --verbose` 检查 `/odom`、`/scan`、`/local_costmap/published_footprint`、`/cmd_vel_nav`、`/cmd_vel_docking`、`/cmd_vel_selected`、`/cmd_vel_smoothed`、`/cmd_vel`、Gateway/coordinator status topics。不得发布 Goal/Twist 或执行 lifecycle transition。检查后确认 Domain 99 清空。
- 证据边界：当前是 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的合成导航堆栈 graph/discovery 检查；不代表 Navigate/Dock 行为、全局/局部规划成功、物理避障、底盘控制或真机安全已验证。Domain 92 未触碰。

## Collision Monitor lifecycle/process 并发补丁纳入可重复源码准备流程（2026-12-21 / v0.3.432）

- 基于远端 nav 最新 TaskPlan v0.3.431 继续；该远端分支相对用户 VM 当时的 d3e2df0 基线已有 4 个快进提交。本次不回退或覆盖这些进度。
- 为避免导入整个 Navigation2 monorepo、与 Jazzy apt 包重复发现其他 Nav2 package，同时避免将 43 个上游文件和约 9.4 MB 文档媒体直接复制进项目，采用固定 commit 的 sparse-checkout 准备流程：从 Navigation2 `58e4019eb149ed4387938d9cd13f38659b86f754` 只检出 `nav2_collision_monitor` 单包，再应用项目维护的 lifecycle/process mutex patch，生成到 `src/nav2_collision_monitor/`。
- 新增准备脚本、上游来源 manifest、Apache-2.0 上游根 LICENSE 副本和独立 patch。脚本校验固定 commit、LICENSE 完全一致、patch 可应用及关键 mutex 符号存在；若生成目录已存在则拒绝覆盖，不执行清理或删除。
- 生成的 `src/nav2_collision_monitor/` 被 `.gitignore` 明确忽略；实际源码由固定上游 commit + tracked patch 确定性生成。其余 Nav2 依赖继续使用 ROS 2 Jazzy apt 包；项目现有 `nav2_collision_monitor` runtime dependency 保持不变。
- Bringup CI 改为显式 checkout、准备 patched package，再构建/测试 `nav2_collision_monitor` 与 `robodog_bringup`，避免 CI 继续只测试 apt 中的未修复 Collision Monitor。
- 隔离 overlay 已完成的证据：Collision Monitor C++ build/install 成功；CTest 12/12，重复两轮共 24 次通过；Mock Bringup Toggle stress 200/200 requests 成功、无失败；正常 SIGINT teardown clean exit，无已观察到的 segfault；进程 maps 确认加载隔离 overlay。此证据不是所有并发调度、ARM64/Orin 或真实机器人安全认证。
- apt 基线核验范围：已安装 Jazzy `nav2_collision_monitor` 版本为 1.3.14；其安装 header 与 Navigation2 `58e4019e` pristine header SHA-256 完全一致。该证据支持基线匹配，但不声称 apt `.cpp` 源码已逐字节证明。
- 下一步：用户从 nav 快进同步后运行准备脚本；先核验生成包路径、包版本、patch marker 和工作树安全状态，再执行 `colcon build --packages-up-to nav2_collision_monitor robodog_bringup` 与两个包的 CTest。确认运行时 `ros2 pkg prefix nav2_collision_monitor` 指向工作区 install 而非 `/opt/ros/jazzy`，再在隔离 Domain 99 重跑 Toggle stress/正常 teardown。Domain 92 不触碰，不发送 Navigate/Dock/Undock Goal。
- 该集成流程的本地生成源码需要上游 GitHub 网络访问；生成目录不会提交到项目 Git。CI 和 VM 均通过同一脚本获取相同 commit 与 patch。


## Collision Monitor 源码准备补丁格式修复（2026-12-21 / v0.3.433）

- 用户在 VM 快进到集成提交 `fe534f5cde399c1370431d3db5338e18d436b624` 后运行 `scripts/prepare_nav2_collision_monitor.sh`。固定上游 commit `58e4019eb149ed4387938d9cd13f38659b86f754` 下载、checkout 和 LICENSE 比对均通过；`git apply --check` 在 patch 第 68 行报 `corrupt patch`，脚本以 128 退出，未生成 `src/nav2_collision_monitor/`。VM 工作树仅保留原有三个 log symlink 本地修改；用户随后终端 logout/connection closed 是命令显式 `exit "$RC"` 的结果，不是系统崩溃。
- 检查 tracked patch 后发现两个 unified-diff hunk 行数声明错误：activate hunk 原声明新增 29 行、实际 24 行；toggle service hunk 原声明旧/新 6/8 行、实际 7/9 行。已将头部修正为 `@@ -111,26 +111,24 @@` 与 `@@ -671,7 +691,9 @@`，并逐段计数核对全部 hunk 声明与实际上下文/增删行数一致。
- 修复已提交到现有 `nav` 分支，commit `6ad78f9844b30fe8d6f39b3ee06fd1cc9cea2110`（`fix: correct collision monitor patch hunk counts`）；未创建分支、未修改 apt 安装目录、未触碰用户 VM 文件。该 patch 格式修复尚待用户 VM 重新运行准备脚本并通过真实 `git apply`、后续 build/CTest 验证；不得提前宣称修复后源码准备或 CI 通过。
- 下一步：用户执行 `git pull --ff-only origin nav` 后重新运行 `bash scripts/prepare_nav2_collision_monitor.sh`，核对生成包 marker、文件数和 git-ignore 状态；若成功，再做 colcon package discovery/build/CTest。继续保留三个 log symlink 本地修改，不执行 reset/clean/stash。


## Collision Monitor patch 末尾 hunk 计数再次校正（2026-12-21 / v0.3.434）

- 用户在 VM 拉取 v0.3.433 后重跑准备脚本：固定上游 commit checkout 与 LICENSE 校验成功，但 `git apply` 仍在 patch EOF（line 165）报告 corrupt；生成源码目录仍不存在，工作树仅有原三个 log symlink 本地修改。
- 复核完整 patch 发现末尾 toggle callback hunk 从函数参数行开始，未包含函数声明行；因此实际旧/新行数为 6/8，而非此前误改的 7/9。将头部恢复为 `@@ -671,6 +691,8 @@`，并规范文件仅保留单个终止 LF。重新逐行验证所有 hunk 计数（只将以空格开头的上下文行计数，不把 EOF 分割产生的空字符串当作上下文），全部匹配。
- 修复提交到现有 `nav` 分支：`ab76aee6df6bca4f236b0740ed968fab01dc0ce1`。前一轮 v0.3.433 的 7/9 计数修正是错误的，已被本提交纠正。仍需用户 VM 真实运行 `git apply` 验证；未宣称准备脚本成功。
- 下一步：用户快进拉取本提交，再运行准备脚本。若仍失败，应在隔离临时 checkout 直接执行 `git apply --check` 并输出 patch 尾部可见行号，不再凭计数推断；保持用户现有三个 log symlink，不清理或覆盖。


## 终端意外退出后的命令约束补充（2026-12-21 / v0.3.435）

- 用户反馈最近一次构建后终端意外退出，未能看到输出；此前助手提供的构建命令块末尾包含 exit "$BUILD_RC"，该命令会在构建结束后主动结束当前 shell，属于不应提供的命令。其他命令块也曾使用 || exit 1 作为防错写法，今后统一禁止在交互式终端命令块中使用这类终止 shell 的控制流。
- 已将长期约束写入本文件 Limit：终端命令不得主动结束用户终端：不使用 exit/logout/exec/return、|| exit、exit "$RC" 或可能因失败关闭 shell 的 set -e；命令结束后自然返回提示符，使用变量、echo 和条件分支报告退出码。必要时将完整输出写入日志并在同一终端显示结果。
- 本次构建已有 Collision Monitor build/install 产物，但当时尚未确认整个 colcon build 与 robodog_bringup 是否成功；用户随后无法看到命令输出。不得将该轮整体构建标记为通过。后续先只读检查现有日志/产物，再决定是否补建；保留用户工作树所有本地日志软链接修改。


## Collision Monitor lifecycle/process 并发补丁工作区集成验证完成（2026-12-21 / v0.3.436）

- 用户 VM 已成功准备并构建工作区内的固定上游 Collision Monitor 补丁包；`ros2 pkg prefix nav2_collision_monitor` 指向工作区 `install/nav2_collision_monitor`，而非 `/opt/ros/jazzy`。`robodog_bringup` 也从工作区 install 正常解析。
- 用户 VM 的 Collision Monitor CTest **12/12 passed**；`robodog_bringup` CTest **20/20 passed**；合计 **32/32 passed**。这与此前隔离 overlay 两轮 12/12 CTest 的证据相互补充。
- Domain 99 Mock Bringup 保持 `enable_motion=false`。`/collision_monitor` lifecycle 为 `active [3]`；进程 `/home/earl/workspace/robdog_nav2/install/nav2_collision_monitor/lib/nav2_collision_monitor/collision_monitor` 实际映射工作区 `libcollision_monitor_core.so`，确认运行时加载的是补丁库。
- `nav2_msgs/srv/Toggle` 接口确认请求为 `bool enable`、响应含 `success` 与 `message`。用户顺序执行 200 次交替 enable/disable 请求：**200/200 success、0 failure**；延迟 min 0.25 ms、median 0.47 ms、max 21.07 ms。随后显式 `enable=true` 返回 success，Collision Monitor 仍为 active。该测试是顺序服务压力测试，不是并发请求或所有线程调度交错的穷举证明。
- Mock Bringup 经用户 Ctrl+C 正常关闭。Collision Monitor 执行 Deactivating、Cleaning up、销毁 FootprintApproach/Scan，并以 `process has finished cleanly` 退出；未观察到该进程的 segfault/double-free/析构崩溃。关闭阶段出现一次 TF future extrapolation / invalid-source stop 警告，记录为 shutdown 时序现象，不作为 mutex 补丁失败证据。
- 同一关闭日志中 `cmd_vel_arbiter.py` 在销毁期间出现 3 条 `The following exception was never retrieved: cannot use Destroyable because destruction was requested`。这是 Arbiter Python 节点的独立 shutdown warning，不归因于 Collision Monitor；后续单独审查其异步回调/定时器与节点销毁顺序。Arbiter 停止时已记录 `Footprint motion gate CLOSED: node_stopping`。
- 关闭后 Domain 99 `ros2 node list --no-daemon` 无残留节点，相关 Collision Monitor / Arbiter / Coordinator / Gateway / Mock Simulator 进程检查无残留；内核日志检索未发现 segfault、general protection fault、double free、use-after-free 或 OOM-kill 匹配项。该结果仅说明本次检查没有匹配记录，不是全系统内存安全证明。
- 因此，Collision Monitor lifecycle/process mutex patch 的**工作区构建、包级测试、实际运行库加载、Toggle 服务回归和本次正常关闭验证均通过**。证据仍限于 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 与 mock 输入；不证明所有并发时序、ARM64/Jetson Orin、真实 Lite3 或真机安全。
- 下一步：恢复完整 Mock Navigation Bringup 的只读 ROS Graph 核查（隔离 Domain 99、enable_motion=false）：补齐 public/internal DockRobot 与 UndockRobot Action server/client owner、关键 LifecycleNode active 状态，以及 `/odom`、`/scan`、published footprint、速度链和 Gateway/Coordinator status topic 的 publisher/subscriber。不得发送 Navigate/Dock/Undock Goal、人工 Twist 或执行 lifecycle transition；检查结束确认 Domain 99 清空。之后按实际 graph 缺口继续 localization/state-estimation、perception/traversability、planning 与硬件适配接口。
- 独立待办：后续定位 Arbiter shutdown `Destroyable` warning；不将其与 Collision Monitor 补丁验证混为一项，也不因该 warning 重复已经通过的 Collision Monitor CTest/Toggle 测试。


## Arbiter rclpy Executor shutdown ordering 修复（2026-12-21 / v0.3.437）

- 已根据用户 VM 实际安装的 ROS 2 Jazzy rclpy 7.1.13 源码确认：Executor.shutdown() 在将 _is_shutdown 设为 True 后，错误地使用 if not self._is_shutdown 判断是否等待 _work_tracker，导致该等待分支不可达；随后基类先销毁 executor GuardCondition。MultiThreadedExecutor.shutdown() 之后才等待 _spin_done 并关闭线程池，存在 worker handler 在 GuardCondition 销毁后执行 gc.trigger() 的窗口。
- 之前 Future traceback 的 InvalidHandle: cannot use Destroyable because destruction was requested 分别发生在 handler 的未保护 gc.trigger() 路径（executor source lines 587、596）；handler 最终路径的另一个 gc.trigger()（line 609）有 InvalidHandle 保护。因此不应通过修改 Arbiter 的 TF/Footprint 回调或吞掉回调异常来处理。
- 在现有 nav 分支新增 safe_multi_threaded_executor.py，以 SafeMultiThreadedExecutor 保持原三线程调度，但重排关闭顺序：置 shutdown flag 并触发 GuardCondition -> 等待 spin 退出（不再提交新 handler）-> 关闭并 join worker pool（排空已提交/排队 handler）-> 最后调用基类清理 GuardCondition。wait_for_threads=False 会保留 GuardCondition 并返回 False；后续阻塞 shutdown 可完成 worker drain 和基类清理。
- Arbiter 改用该 Executor。5 秒 spin 关闭等待超时后，代码会记录 warning 并继续无限等待 worker drain；在回调仍运行时不会销毁 ROS node entities。正常运行时 callback groups、TF lookup timeout、线程数和速度安全链不变。
- 新增独立 pytest 回归，使用阻塞 timer callback 验证 blocking shutdown 不会提前销毁 GuardCondition，以及 nonblocking shutdown 后可再次 blocking drain。测试配置隔离 ROS_DOMAIN_ID=90。
- 代码与测试已提交到现有 nav 分支；尚未在用户 VM 构建或执行 pytest/CTest。下一步先 git pull --ff-only origin nav，确认工作树只有既有 5 个 log symlink 本地修改，再构建 robodog_bringup 并运行新增测试与全包 CTest。VM 验证通过前，不宣称 warning 已消除。
- 该修复依赖 rclpy 7.1.x 的私有 Executor 成员（_shutdown_lock、_is_shutdown、_guard、_spin_done、_executor）；ROS/Jazzy 升级时必须重新审查对应源码和测试。当前证据只解释并针对用户 VM 观察到的 shutdown warning，不构成真机安全或所有线程调度的形式化证明。


## Arbiter shutdown ordering 修复完成 VM 分层验证（2026-12-21 / v0.3.438）

- 用户 VM 已快进同步到包含 SafeMultiThreadedExecutor 的提交；构建 `colcon build --packages-up-to robodog_bringup` 成功，`safe_multi_threaded_executor.py` 已安装到工作区包路径。提交 diff whitespace 检查通过。
- 新增 CTest `test_safe_multi_threaded_executor` 注册正确，pytest 内部 **2/2 passed**（blocking shutdown 等待 worker callback；nonblocking shutdown 保留 GuardCondition，后续 blocking drain 完成关闭）。
- `robodog_bringup` 全量 CTest **21/21 passed**，总耗时约 45.9 s。覆盖 Arbiter core、Executor shutdown、Coordinator/Gateway、Navigation/Docking/Undocking authority、Footprint fault injection、Velocity safety pipeline 与 Navigation Input Contract 等测试。
- 用户在隔离 ROS_DOMAIN_ID=99、空域预检查通过后启动完整 `nav2_mock_bringup.launch.py use_sim_time:=false`。Mock simulator 明确 `enable_motion=False`；两个 Lifecycle Manager 均完成 managed nodes active。未发送 Navigate/Dock/Undock Goal，未发布人工速度命令。
- 用户运行后 Ctrl+C 正常关闭。Arbiter 输出预期的 `Footprint motion gate CLOSED: node_stopping`，并以 `process has finished cleanly` 退出；所有 Launch 子进程均 cleanly finished，Launch 返回码 0。完整回传日志中未观察到此前的 `cannot use Destroyable because destruction was requested`、`InvalidHandle` 或未检索 Future 异常。因此，本次复现的 Arbiter GuardCondition teardown warning 在单测、包级回归和一次完整 Mock 启停中均未再出现，修复获得 VM 软件验证支持。
- 运行期间有一次 footprint exact-stamp TF lookup 因 extrapolation into the future 关闭 motion gate，随后恢复 READY；这属于运行时 fail-closed/recovery 日志，不是 Executor shutdown 故障。Mock simulator 初始阶段仍出现少数 VM odom publish 延迟尖峰，后续 10 s 窗口恢复约 20 ms interval；这些 VM timing outlier 不改变本次 shutdown 验证结论，继续低优先级观察，不转移完整导航集成主线。
- 证据边界：仅 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM、合成输入和无运动 Mock。没有验证 ARM64/Jetson Orin、Lite3 真机、真实传感器或真实底盘安全；私有 rclpy Executor 成员依赖仍需在 ROS/rclpy 版本升级时重新审查。一次 Mock shutdown 无法穷举所有线程调度。
- 用户工作树状态回报仍只有 5 个预期 colcon 日志软链接修改（`log/latest*`），未覆盖或清理。下一步回到完整导航系统集成与只读 Graph 缺口核查；不重复已通过的 Executor CTest，除非代码或 ROS/rclpy 版本发生变化。


## Docking Action Proxy 测试 ROS Domain 隔离（2026-12-22 / v0.3.441）

- 用户 VM 的完整 `robodog_bringup` CTest 首轮结果为 **20/22 passed**。失败项为 `test_docking_action_proxy`（Dock 成功用例收到非 SUCCEEDED 状态，并出现内部 Dock Action 多 Server 警告）与 `test_action_gateway`（Undock 用例因内部 Action server unavailable 被拒绝）；其余 20 项通过，包括 Gateway heartbeat-loss integration。
- 两个失败项随后分别单独重跑：`test_docking_action_proxy` 在临时指定 `ROS_DOMAIN_ID=87` 时 **1/1 passed**；`test_action_gateway` 在既有 Domain 91 配置下 **1/1 passed**。这说明两项故障未能在单项复测中稳定复现，当前不能将其认定为生产 Action 转发逻辑的确定性缺陷，也不能据此宣称全量测试通过。
- 静态检查发现 `test_docking_action_proxy` 的 CTest 注册此前没有显式 ROS Domain，而测试创建固定名称的 fake Dock/Undock Action servers。现已在 `src/robodog_bringup/CMakeLists.txt` 为该测试添加 `ENV "ROS_DOMAIN_ID=87"`，并保留原有 PYTHONPATH。该 Domain 与现有 Domain 89、90、91、93–98 测试配置不冲突。
- 本次修改仅为测试环境隔离，不改 DockingActionProxy、ActionGateway 或其业务行为。单项复测结果支持隔离配置方向，但尚未验证 CMake 重新配置后的注册环境，也尚未再次执行完整 22 项 CTest。
- 下一步：用户快进拉取 `nav` 后，先检查 `ctest -N -V -R '^test_docking_action_proxy$'` 是否显示 `ROS_DOMAIN_ID=87`，再单项运行该测试，最后执行完整 `robodog_bringup` CTest。只有完整套件再次通过，才将 22/22 记录为通过。保留用户 VM 的 5 个 `log/latest*` 本地修改；不清理、不重置、不 stash。


## Docking Action Proxy Domain 隔离修复完成双轮完整 CTest 回归（2026-12-22 / v0.3.442）

- 用户 VM 已快进拉取提交 `a47cccd766fb6344c65ea8d3ef95cbb8b33477c4`；`colcon build --packages-up-to robodog_bringup` 成功，5 个包构建完成。CTest verbose 注册确认 `test_docking_action_proxy` 实际注入 `ROS_DOMAIN_ID=87`，并保留原 PYTHONPATH。
- 修复后单项验证：`test_docking_action_proxy` **5/5 pytest passed、CTest 1/1 passed**；`test_action_gateway` **10/10 pytest passed、CTest 1/1 passed**。
- 修复后完整 `robodog_bringup` CTest 连续两轮均 **22/22 passed、0 failed**：第一轮总耗时 43.77 s，第二轮 47.69 s。两项此前首轮失败的 Action 测试均在两轮完整套件中通过；Gateway heartbeat-loss、Footprint fault injection、Velocity safety pipeline 等集成测试也通过。
- 第二轮结束后 `LastTestsFailed.log` 仍列出此前首轮失败的两个测试，这是 CTest 历史失败清单未自动清除；本轮 CTest 实际汇总为 100% tests passed、`second_full_test_rc=0`，不得将旧清单误判为本轮失败。
- 本次代码变更仅为 `test_docking_action_proxy` 的 CTest Domain 隔离配置；没有修改 Action Proxy 或 Gateway 生产逻辑。两轮完整套件回归为测试隔离修复提供重复 VM 软件验证，但不构成间歇性竞态彻底消失的形式化证明。
- 用户工作树仍只有 5 个预期 `log/latest*` 符号链接本地修改；未修改、清理或提交这些文件。
- 证据边界：仅用户 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的构建与 CTest；未验证 ARM64/Jetson Orin、真实 Lite3、真实传感器、底盘运动或真机安全。
- 下一步：结束本轮 Action 测试隔离专项，回到整体导航系统集成主线；按 TaskPlan 的优先级继续补齐运行时 graph/导航输入/定位与感知等接口，不再无故重复这 22 项测试。若后续修改相关代码或测试环境，再执行对应回归。


## 定位初始化证据与 reset epoch 的 session / 时间屏障绑定（2026-12-22 / v0.3.443）

- 复核 Lite3 与 localization 现有代码后，确认 `robodog_lite3_bridge` 仍是无厂商 SDK/网络传输的只读脚手架；`robodog_localization_core` 已有 typed initialization quality gate 与证据窗口防重放；`robodog_localization_ros` 仍无真实 estimator backend，不发布 Odometry/TF。Point-LIO pinned-source 审计不支持将现有初始化标志直接解释为收敛，也没有可直接使用的生产 covariance/quality 输出。
- 在 `ResetCandidate` 中加入可信 IMU/LiDAR connection-session ID 与 host-monotonic clock-domain ID；reset candidate 缺少这些上下文时拒绝 reset。
- 将 `ResetBackend::reset_context` 扩展为在清理 epoch-scoped queues/processors 后返回非零 CLOCK_MONOTONIC reset barrier timestamp。协调器只在 filter state、covariance、context reset 和 readback 全部成功后提交 epoch，并冻结 session IDs、clock domain 与 barrier。
- `InitializationEvidence` 现在必须携带对应 IMU/LiDAR session IDs。协调器拒绝 session 与 epoch 不匹配的证据并进入 FAULTED；拒绝 first sample timestamp 不晚于 reset barrier 的证据但保持 WAITING_FOR_INITIALIZATION；策略 clock domain 必须与 reset context 一致。所有拒绝路径保持 output disabled。
- 更新 FakeBackend、ROS adapter test-only backend 和 core tests；新增 session reconnect mismatch、pre-reset sample、policy clock-domain mismatch、zero barrier timestamp 的确定性测试。更新 `initialization_quality_gate_contract.md`，纠正此前“typed gate 尚未实现”的过时状态描述。
- 代码已提交至现有 `nav` 分支；本提交链尚未在用户 VM 构建或运行测试。下一步用户 fast-forward pull 后，先构建 `robodog_localization_core` 与 `robodog_localization_ros`，运行 core CTest 与 localization ROS launch tests；若失败先根据日志修正，不运行整套导航回归。
- 证据边界：reset barrier/session fence 目前是 core 接口与 fake-backend 软件验证目标，不代表已有真实 Lite3/Point-LIO collector 提供可信 session、clock-domain 或 reset timestamp。生产 policy、真实传感器证据、可信 Odometry/TF 输出仍未开放；无 mock 数据接入 Nav2、无真实运动输出。



## 定位 Core / ROS Adapter 分层测试通过与 Point-LIO 同进程 Facade 合同冻结（2026-12-22 / v0.3.445）

- 用户 VM 已同步至 v0.3.444，对 `robodog_localization_core` 执行 CTest：**2/2 passed，0 failed，退出码 0**（`reset_coordinator_tests`、`covariance_psd_oracle_tests`）。
- 对 `robodog_localization_ros` 执行包级 colcon test：**4/4 launch tests passed，0 failed，退出码 0**。覆盖 adapter lifecycle/no-backend fail-closed、fake backend reset 被调用但输出保持 gated、context failure fail-closed，以及 state/covariance/context/readback failure matrix。所有测试节点 cleanly finished。
- `colcon test-result --verbose` 同时显示 `robodog_bringup` 的 `test_navigation_input_contract_core` 一条失败，但其来源是历史记录 `20261220-1320/Test.xml`，不是本轮定位包测试；旧断言对浮点数使用精确 tuple equality（0.20000000000000018 与 0.2）。本轮定位 CTest/launch logs 分别明确为 2/2 与 4/4 通过。没有修改无关 bringup 测试，也没有据此重复整套 Nav2 测试。
- 工作树回报为四个现有 `log/latest*` symlink 本地修改；保留，不清理、不 reset、不 stash。该次回传的终端命令文本有截断/粘连，但两个实际测试 runner 均输出了完整成功汇总和 RC=0。
- 重新核对 active Point-LIO POC 来源后，澄清一个容易混淆的许可结论：当前 Jazzy POC 使用的是 `hku-mars/Point-LIO@97b0042e397ec71c327966abebff9b4b7e2c154a`（项目基线记录 LICENSE 为 BSD-3-Clause）+ Intel ROS 2 port `open-edge-platform/edge-ai-suites@decbb06fc1b746b229957b66b92ab972e1f05609`（参考仓库 Apache-2.0）及固定 patches 0001–0003；这与另一个 CTU-MRS Point-LIO fork 的 GPL-2.0/LICENSE 与 BSD package.xml 冲突是不同候选。不能把 CTU fork 的许可问题错误地套到当前 HKU/Intel POC。产品分发仍须维护完整第三方清单与正常合规复核。
- 新增 `docs/localization/point_lio_runtime_facade_contract.md`，冻结同进程 facade 的设计边界：Point-LIO process-local ESEKF x/P、IMU/LiDAR queues、scan/map/IVox 与 timestamp cursors 必须由同一进程持有；固定 Intel patch 的 `spin_some()` 当前在 estimator loop 调用线程同步执行，但此属性必须显式测试，不能仅因类型名是 MultiThreadedExecutor 就假设后台线程模型。
- 新合同明确 reset 事务需关闭所有输出、精确替换 24D/30D active state 与 covariance、使 inactive filter 失效、完整清理 epoch context、递增 generation、清理后采集 CLOCK_MONOTONIC barrier，并在同一序列化屏障下 readback；任何部分失败均保持 output closed / FAULTED。
- 新合同特别区分原始 sensor measurement time、ROS time/clock epoch、host CLOCK_MONOTONIC receive time、source-to-host clock mapping 和 sensor connection session。DDS 已排队的旧消息不能因 callback 在 reset 后执行就被接受；host receive time 也不能替代 measurement time。只有通过有效 mapping 转换到 barrier 同一 monotonic 域、且严格晚于 barrier 的 measurement 才可进入新 epoch。
- Point-LIO 当前的 `after_imu_init_`、`init_map`、单次 update success 和有效 correspondence 数都不能称为 stationarity/convergence。真实收敛指标、IMU 窗口统计、残差定义、批准的 covariance/calibration/policy 仍缺；production Odometry/TF 继续关闭。
- 下一阶段实施顺序：在固定 Point-LIO source preparation 中增加独立 project patch（Intel 0001–0003 之后）；先做 24D/30D manifold state conversion + x/P readback 单测，再做同线程 reset barrier/context clear 和逐阶段 fault injection；随后实现 generation-tagged sensor ingress 与 source-clock mapping；最后再考虑把 ROS adapter 与 Point-LIO 同进程整合。不得手改用户生成的外部 checkout，不得把 fake backend 接到 Nav2。
- 证据边界：本轮定位测试是 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 软件验证；不证明 Point-LIO runtime facade 已实现，不证明真实 MID-360 时钟同步、Lite3 状态估计、Orin/ARM64 或真机安全。TaskPlan 仍为唯一进度日志。


## Point-LIO patch 0004 applyability 与生命周期快照复核（2026-12-22 / v0.3.447）

- 复核 `nav` HEAD `11ec5afa432357d68fed235ed58cc6fc39d1faa5`：patch 0004 当前远端 blob `58da7ff256391391d9df070d84bbc328a712002e` 仍使用旧 CMake 上下文（CMake 3.5 / Debug / C++14），与固定 Intel 0001–0003 后的实际 CMake 基线（CMake 3.8、默认 Release、C++17）不匹配；其 `laserMapping.cpp` include hunk 也未包含实际文件中的 `<csignal>` 行。用户已用 `git apply --check --verbose` 和真实基线临时副本复现失败。不得把 patch 0004 描述为已可应用或已构建。
- prepare 脚本当前仍 pin 旧项目 patch commit `206f15aad3ae14296ce6e63f160d49bd5aced59c`，并在 legacy three-patch lock 升级路径及 pristine clone 路径执行 `git am` patch 0004；由于 hunk 不匹配，这两条路径都不能视为可用。用户不得在现有 dirty Point-LIO checkout 上运行 prepare；不覆盖其本地 `src/laserMapping.cpp` 改动。
- 用户提供的本地三补丁 HEAD 到当前 lifecycle baseline 的完整差异包含：`<csignal>` 与 `sig_atomic_t` signal flag、仅赋值的 `noexcept` signal handler、全局 TF broadcaster 以便显式销毁、Path header 更新及 2000 pose 上限、在 `rclcpp::init()` 后覆盖 SIGINT/SIGTERM handler，以及退出时 executor/subscription/TF/publisher/node teardown。该 44 insertions / 14 deletions 必须作为 patch 0004 的一部分纳入，而不是假设 candidate 已包含它。
- candidate 的已知哈希为 `f4715c350876599c75165d9b9914603f07cac534e1abf2517584b695cb5a93d3`，历史独立 Release / `ENABLE_PROFILING=OFF` 构建源码与 candidate 一致；这只证明历史源码曾编译安装，不证明 profiling ON、CTest、运行时 teardown 或 clean three-patch apply。candidate 相对 baseline 的来源是用户本地 `laserMapping.cpp`，而该 baseline 含有上述未提交的 44/14 改动；不能仅把 candidate diff 当作完整 clean-checkout patch。
- `rebuild_raii_candidate.py` 读取并修改 candidate 自身，而非读取 baseline；其后续替换预期匹配失败，且 `write_text` 位于末尾，因此该脚本不能用于从 baseline 可重复重建 candidate。不要运行它来“修复”快照。
- 现阶段只拿到 candidate 的符号索引和部分清理逻辑，尚未取得完整 candidate 文件字节；因此不应凭摘要手工重建其 RAII 代码。下一步需要用户提供原始 `snapshots/laserMapping.cpp.raii_candidate` 文件（上传附件即可），然后以三补丁 HEAD 源码为唯一 patch target，合并完整 lifecycle diff 与 RAII 实现，调整 CSV writer join failure 为 fail-stop，按正确依赖顺序释放 executor/subscriptions、CSV writer/files、TF/publishers、node/context。
- 24D/30D typed layout header 与 live ESEKF `change_x/get_x/change_P/get_P` readback test 仍是 patch 0004 的目标；CMake 必须适配实际 C++17 / Release 基线，保留 `laserMapping.cpp` 的 executable mode 100755。完成 patch 后必须先对 exact three-patch clean baseline 做 `git apply --check` / `git am` 验证，再更新 prepare 脚本中的 patch URL、commit pin 与 lock；之后由用户在独立 clean workspace 验证 profiling OFF/ON build 和 CTest。
- 本次未修改 patch、prepare script 或用户 checkout；未执行 apply/build/CTest；未宣称任何新测试通过。Point-LIO 生产输出仍关闭。TaskPlan 继续作为唯一进度台账。


## Point-LIO patch 0004 重建并通过干净基线 git-am 应用性验证（2026-12-22 / v0.3.448）

- 用户上传的三补丁 HEAD CMakeLists.txt 与其 VM 工作区当前文件 SHA256 均为 8471959a350b5a4e59d3f0e0169cd2769fb47b12946999cd43acc68112ba0875；真实构建基线为 CMake 3.8、默认 Release、C++17。用户确认 src/laserMapping.cpp 在 HEAD 中为 mode 100755，当前用户 checkout 仍仅有该源文件一项 dirty 修改。全程未写入用户 VM checkout。
- 使用已上传的干净三补丁 HEAD 源文件与 lifecycle candidate 快照重建 patch 0004。补丁包含：24D state_input / 30D state_output 的 MTK tangent IDX/DOF 编译期断言；ESEKF change_x/get_x/change_P/get_P 读回测试；CMake/CTest 目标（保留 C++17 / Release 原设置）；以及完整 signal handling、TF broadcaster 显式所有权、Path header/2000 pose 上限、日志空指针保护和 RAII teardown。
- cleanup 顺序调整为：cancel/remove executor node -> reset IMU/LiDAR subscriptions -> 设置 CSV stop 并 join writer -> 关闭 CSV/position/output/IMU 文件 -> reset TF broadcaster/publishers -> reset executor/node -> ROS shutdown。CSV writer join 抛异常时明确 std::terminate()，不继续关闭可能仍被 writer 使用的 FILE。信号处理器只写 volatile std::sig_atomic_t flag，不执行 printf 或 condition-variable 通知；main loop 通过同步 spin_some() 返回后观察 flag 并退出。
- 以用户上传的精确 HEAD CMakeLists.txt 与 laserMapping.cpp 建立临时干净 Git baseline，执行 git apply --check --verbose：成功；执行 git am：成功；应用后 worktree clean，src/laserMapping.cpp mode 仍为 100755。临时仓库 git diff --check 通过。补丁文件 4 项变更，318 insertions / 33 deletions。
- 复核固定上游 HKU Point-LIO 源码中的 common_lib.h、MTK SOn.hpp 与 vect.hpp：24D/30D state 字段顺序及 DOF 与断言一致；SO3/vect 继承 Eigen 矩阵类型，测试比较的是读回矩阵表示差异范数，而不是流形 geodesic 距离。此项是源码静态核查，不替代编译。
- 已将修正后的 patch 0004 更新至现有 nav 分支：patch commit 0d673a6c4a14952d558ab06e91d7668df182efc6，blob bb9d453787435c07ad427ed6b73ad33278211974。同步更新 scripts/prepare_point_lio_intel_ros2.sh 的 PROJECT_PATCH_URL 与 LOCK_CONTENT pin 至该 commit；脚本更新 commit 1b185f08a6acab0941c1206962edd3adc844b31d。
- 尚未在真实 Point-LIO 完整源码树上执行 CMake configure/build、profiling OFF/ON build、CTest 或运行时 teardown；临时 Git baseline 只包含真实 CMake 与 main source，用于验证 patch 应用性。不得将本次结果写作编译或测试通过。用户现有 dirty checkout 不得运行 prepare 脚本。
- 下一步：用户在独立、可丢弃的 clean workspace 执行更新后的 prepare 脚本，确认 HEAD 恰好在 upstream + Intel 0001–0003 后应用 0004；随后分别执行 profiling OFF/ON configure/build 与 CTest。任何失败先依据日志修正；运行时 signal/normal-exit teardown 仍需独立验证。Point-LIO production Odometry/TF 输出继续关闭。


## Point-LIO patch 0004 修正 ESEKF 协方差读回测试并通过 Profiling OFF 构建 / CTest（2026-12-22 / v0.3.449）

- 用户在独立 clean verification workspace `~/workspace/pointlio_patch0004_verify_20261222` 中按固定 upstream + Intel 0001–0003 + project patch 0004 重建 Point-LIO；Livox ROS 2 Jazzy driver 已从独立 overlay 成功构建并安装，Point-LIO CMake configure/generate 也成功解析该依赖。
- 首轮 Profiling OFF 构建暴露 patch 0004 的测试代码缺陷：IKFoM `esekf::change_P(cov&)` 接受可变矩阵左值，而测试将 `const auto expected_covariance` 直接传入，导致 24D 与 30D 两处编译错误。生产目标 `pointlio_mapping` 当轮已成功构建；失败局限于新增读回测试目标。
- 在 disposable verification checkout 的 `tests/pointlio_state_layout_test.cpp` 中，为 24D 和 30D 各增加一个可变副本 `covariance_to_set`，将该副本传入 `change_P`，同时保留 const expected covariance 作为读回比较基准。用户随后确认：Profiling OFF 下 Point-LIO package build **成功**（`build_off_rc=0`），CTest 注册 1 项，`pointlio_state_layout_test` **1/1 passed**（`ctest_off_rc=0`）。
- 已将相同两处修正正式提交到 `nav`：patch 0004 commit `206f15aad3ae14296ce6e63f160d49bd5aced59c`，blob `62669281b1f0cd5ac69c14b9224b0f4c00a6f4bf`。随后更新 `scripts/prepare_point_lio_intel_ros2.sh` 的 `PROJECT_PATCH_URL` 与 lock 内容 pin 至新 commit；脚本更新 commit `cce1b20f18015ced5cab25e270102edc35411626`。
- 用户当前 disposable verification checkout 的 patch 0004 仍是旧 commit 应用后再本地修改测试文件的状态；本地修正与远端正式 patch 内容一致，但需要在新的干净验证 workspace 重新运行更新后的 prepare 脚本，才能证明新 pin 可重复重建。不得修改或覆盖用户原始 dirty Point-LIO checkout。
- 目前只验证 Profiling OFF。Profiling ON 构建、ON CTest、signal/normal-exit runtime teardown、真实 Livox/MID-360 数据路径仍未验证。Boost Bind 仅有弃用 pragma note，非失败；PCL/CMake policy 与 APR 可选依赖提示也非本轮失败原因。
- 下一步：在当前独立 verification workspace 继续使用已编译成功的 source tree，单独以 `ENABLE_PROFILING=ON` 的独立 build/install/log 目录构建并运行 CTest；随后再用新 prepare pin 做 clean reproducibility check。Point-LIO production Odometry/TF 输出继续关闭，VM 软件验证不代表 ARM64/Orin 或真机安全。


## Point-LIO patch 0004 Profiling ON 构建与 CTest 通过（2026-12-22 / v0.3.450）

- 用户在独立 x86_64 ROS 2 Jazzy 验证工作区继续完成 ENABLE_PROFILING=ON 构建，使用独立 build_on/install_on/log_on，并复用已成功安装的 Livox ROS 2 driver overlay。
- CMake configure/generate 成功；pointlio_mapping 与 pointlio_state_layout_test 均编译、链接、安装成功，colcon build_on_rc=0。
- CTest 注册 1 项，pointlio_state_layout_test **1/1 passed**，ctest_on_rc=0。
- 至此，修正后的本地测试源在 Profiling OFF 和 ON 两种配置下均构建成功，且各自 CTest 1/1 通过。当前 source checkout 仍显示唯一修改为 M tests/pointlio_state_layout_test.cpp，即临时验证时加入的两处 mutable covariance copy；该本地改动与 GitHub patch 0004 的正式修正内容一致。
- 本轮未运行 Point-LIO 主节点（无真实 Livox 设备），未验证 SIGINT/SIGTERM/正常退出时 CSV writer、日志文件、ROS executor/node/broadcaster 的真实运行时清理，也未证明新 prepare pin 从干净环境可重复重建。
- CMake CMP0144/CMP0074 与 Boost Bind 输出均为非致命开发/弃用提示，不影响本轮成功结论。
- 下一步：新建独立空验证目录，运行当前 nav 上已 pin 到 patch commit 206f15aad3ae14296ce6e63f160d49bd5aced59c 的 prepare 脚本，确认 HEAD、lock、clean worktree 和测试源码包含两处 mutable covariance copy；再在该全新 checkout 中构建并运行 CTest。不得触碰用户原始 dirty Point-LIO checkout。



## Point-LIO Profiling 帧关联与固定数组边界审计（2026-12-23 / v0.3.451）

- 用户在 clean verification checkout 对固定数组、计数器、executor、订阅和队列访问完成源码审计。确认 `MAXN=720000`；`s_plot11[scan_count]` 在标准点云和 Livox 回调中均无边界检查，且写入不受 `ENABLE_PROFILING` 控制。约 50 Hz 输入下，达到 720000 次回调约需 4 小时；该处存在数组越界风险。
- 确认 `T1`、`s_plot`、`s_plot2`、`s_plot3` 只在 `runtime_pos_log` 路径写入，当前仓库源码搜索未发现任何读取点；`time_log_counter` 同样没有容量检查。它们属于 write-only 历史数组候选，可在核实无外部 ABI/日志消费者后移除写入与存储，而不是盲目增加更复杂的环形缓冲。
- `scan_count` 除递增外用于 PointCloud2 切帧启动阶段阈值（前 20 次）和 Livox 切帧启动阶段阈值（前 5 次）。因此不能直接删除；可以考虑饱和计数至最大阈值 20，保持启动行为同时避免有符号整数长期递增溢出。
- Profiling 的 `queue_wait` 仍确认无效：`recv_mono` 从已出队 LiDAR 帧对应的时间队列读取，但 `s_plot11[scan_count]` 是最近一次回调的全局索引值，不能保证与该帧相同。切帧模式下一次回调可产生多个输出帧，问题更加明显。
- Profiling 元数据当前由 `recv_wall_buffer`、`recv_mono_buffer`、`raw_pts_buffer` 等平行 deque 与 LiDAR 点云/时间队列分别维护；同步函数部分字段无条件访问 `front()`，平行队列结构本身容易出现错位。建议下一版将点云、LiDAR 时间戳和 Profiling 元数据合并为一个 typed frame queue element，逐帧携带 callback receive wall/monotonic time、预处理耗时和原始点数；移除 `s_plot11` 数组及对应全局索引。
- 线程审计发现 executor 为默认构造的 `MultiThreadedExecutor`，LiDAR 与 IMU 订阅未指定 callback group，因而使用节点默认 MutuallyExclusive callback group。主循环同步调用 `executor->spin_some()`，没有发现独立线程调用 `spin()`。当前证据不支持断言这些队列正在被多个线程并发读写；不应仅因 `mtx_buffer` 未使用就贸然给所有队列操作加锁。仍应将单线程回调调度/主循环串行关系作为显式设计约束并用测试或代码注释固定。
- 本轮仅完成只读源码审计；没有修改 Point-LIO 源码、patch 0004 或 prepare 脚本，没有运行构建/CTest，也没有宣称新测试通过。用户原始 dirty checkout 未触碰。
- 下一步修复方案：先从固定三补丁 clean baseline 重建 patch 0004 的源代码变更；移除无读取者的固定历史数组及无界计数器写入；将 scan_count 改为保持启动阈值语义的饱和计数；将 LiDAR 数据与 Profiling 元数据封装为同一队列元素，修复逐帧测量关联和队列一致性。然后更新 prepare pin 与 TaskPlan，并由用户在独立 clean workspace 执行 OFF/ON build、CTest 和 Office1 全量 bag replay。不得修改用户原始 dirty Point-LIO checkout。


## Point-LIO patch 0004 构建脚本 pin 一致性修正（2026-12-23 / v0.3.452）

- 对照 `scripts/prepare_point_lio_intel_ros2.sh` 与 `scripts/build_point_lio_jazzy.sh` 时发现 pin 不一致：准备脚本的 lock 与不可变下载 URL 均指向项目 patch 0004 提交 `206f15aad3ae14296ce6e63f160d49bd5aced59c`，而构建脚本仍检查旧提交 `206f15aad3ae14296ce6e63f160d49bd5aced59c`。这会导致由当前准备脚本生成的四补丁 checkout 被构建脚本错误拒绝。
- 已在 `nav` 分支将构建脚本的 `project_patch_commit` 检查更新为与准备脚本一致的 `206f15aad3ae14296ce6e63f160d49bd5aced59c`。提交：`5ecabc67f6a450a0907afc75b3e9543ae6d9b197`。
- 这是脚本 pin 一致性修正；没有修改 Point-LIO 源码、patch 0004 内容或用户 VM checkout。本轮没有执行构建/测试，不能标记验证通过。
- 后续 typed LiDAR frame 元数据修复应作为 patch 0005 追加在 patch 0004 之后，保留旧 pin 与历史锁的可追溯性；在 patch 0005 正式提交并固定 SHA 前，不更改准备/构建脚本的补丁数量要求。


## Point-LIO patch pin 文档一致性与 typed-frame 修复准备（2026-12-23 / v0.3.453）

- 核对当前 `nav` 分支后，确认 `scripts/prepare_point_lio_intel_ros2.sh` 与 `scripts/build_point_lio_jazzy.sh` 均已固定 patch 0004 项目提交 `206f15aad3ae14296ce6e63f160d49bd5aced59c`；此前构建脚本 pin 不一致已由提交 `5ecabc67f6a450a0907afc75b3e9543ae6d9b197` 修复。
- 本轮将 `docs/localization/point_lio_runtime_facade_contract.md` 中遗留的旧 patch SHA 更新为当前固定提交，文档提交 `28179cfd69247775967bfa53bf6364d2f17f4a28`。TaskPlan 中历史 patch pin 引用同步更正。
- 源码审计已确认当前 LiDAR 点云、时间戳及 Profiling 接收元数据分散在多个独立 deque；`sync_packages()` 的 IMU 等待路径还会跨调用保留队首帧。Profiling 的 `s_plot11[scan_count]` 不能保证与实际处理帧配对，且全局数组下标无界。下一修复拟引入单一 typed `LidarFrame` 队列，将点云、LiDAR 时间戳及 Profiling 元数据绑定，并将元数据随 `MeasureGroup` 的同一帧生命周期传递；保留 cut-frame 多输出、con-frame 10 回调合并和原有时间戳/点云语义。
- 当前用户上传的源码审计归档仅含 `li_initialization.cpp/.h` 与 patch 0004 前后 `laserMapping.cpp`，缺少 `common_lib.h`、完整 CMake/test 配置及相关头文件。为避免构造不能应用或改变 ABI/算法语义的补丁，patch 0005 尚未创建或发布；没有源码修改，也没有新增构建/测试结果。
- 下一步需要完整的固定 checkout 源码快照（至少 `CMakeLists.txt`、`include/`、`src/`、现有 `tests/` 或 CMake 中引用的测试文件；排除 build/install/log/.git），再在隔离副本中生成并验证 patch 0005 对 Intel 0001–0003 + patch 0004 的应用。生产 output gate 保持关闭。


## Point-LIO patch 0005：typed LiDAR frame 与 Profiling 元数据帧关联（2026-12-23 / v0.3.454）

- 用户上传了来自独立 clean patch-0004 checkout 的完整源码上下文归档；源码 HEAD 为 `950bca9c5b0b56ef33f1182d5ccc3b2155a73363`，包含完整 `CMakeLists.txt`、`include/`、`src/` 和 `tests/`。未触碰用户原始 dirty Point-LIO checkout，也未修改用户 VM 文件。
- 对完整源码树复核确认：LiDAR cloud、begin timestamp 与 Profiling receive metadata 原先分散在多个平行 deque；IMU-enabled 的 `sync_packages()` 会跨调用保留同一队首 LiDAR 帧等待 IMU，而 profiling 队列必须与该帧具有完全相同的出队时机。旧 `queue_wait` 又通过 `s_plot11[scan_count]` 读取最近回调耗时，不能保证与当前处理帧关联，切帧一次回调产生多帧时更明显。
- 新增独立项目 patch `patches/point_lio/0005-Bind-LiDAR-frame-profiling-metadata.patch`，提交 `0593bac93af8ad3c2f4bac7e46f479fa2a83394b`。以单一 `LidarFrame` deque 绑定 cloud、LiDAR begin timestamp，以及 Profiling ON 时的 receive wall/monotonic、preprocess duration、raw input point count；`sync_packages()` 在选中帧时将元数据复制到持久 `MeasureGroup`，IMU 等待期间不提前消费或错配元数据。PointCloud2/Livox normal、cut-frame 多输出和 con-frame 分支均接入 typed queue；保留 cut-frame 时间戳换算、con-frame 10 帧累计/下一回调输出、首帧时间及点 curvature 逻辑。
- CSV 的 `s_plot11` 列重命名为 `preprocess_duration`；`queue_wait` 改用同一 `MeasureGroup` 帧的 `recv_mono + preprocess_duration`。完整源码扫描确认 `T1/s_plot/s_plot2/s_plot3` 与 `time_log_counter` 没有读取者，移除这些 write-only 数组和无界写入；同时移除无界 `s_plot11` 数组。新增饱和计数 helper，将 `scan_count` 上限设为 20，保持 Livox `<5` 和 PointCloud2 `<20` 的已观察启动阈值语义。
- 新增 `pointlio_lidar_frame_test` CTest target，覆盖 typed frame FIFO metadata association（Profiling ON 时检查四个 profiling 字段）与 scan_count 饱和；原 `pointlio_state_layout_test` 保持独立。此单测不等同于真实 `sync_packages()` IMU wait/retry 集成测试，后续仍需用 Office1 bag 验证 CSV 行关联、切帧多输出与运行时行为。
- 准备脚本更新至五补丁 lock：保留 patch 0004 immutable SHA，新增 patch 0005 immutable commit pin；支持 clean 且精确匹配的四补丁 checkout 安全快进升级到五补丁，也保留精确三补丁 legacy checkout 升级路径（顺序应用 0004、0005）。由于 0005 文件是原始 diff 而非 mbox，脚本对 0005 使用 `git apply --index` 后以固定本地提交信息生成第五个 commit；0004 仍使用 `git am`。构建脚本要求五补丁 lock、0004/0005 两个项目 pin 和 upstream 后恰好五个 commit。相关提交：patch 0005 `0593bac93af8ad3c2f4bac7e46f479fa2a83394b`；prepare script 最终版本 `036a3287d3d82b86365ceb5d0b43d2f4486d8e98`；build script `ee9e85b6a350c1bb0d52a46892f72447f0147716`；Runtime Facade Contract `1d03b2c4da552cacc81818403d036ef528f84434`。
- **本轮已执行验证：** patch 从归档精确基线重新生成；在新解压的相同源码快照上 `git apply --check` 成功、实际 `git apply` 成功、`git diff --check` 成功。对完整源码搜索确认不再引用 `time_buffer`、三个平行 Profiling deque、`s_plot11`、write-only 数组或 `time_log_counter`。这些是补丁应用性与静态检查，不是编译/CTest 通过。
- **尚未验证：** 当前隔离环境没有 ROS 2 Jazzy 或 colcon，未执行 patch 0005 Profiling OFF/ON CMake build、CTest、Office1 bag replay 或 SIGINT/SIGTERM runtime matrix。用户此前 patch 0004 的 OFF/ON build、CTest 和 Office1 replay 结果不能自动外推到 patch 0005。不得将新测试标记 PASS；不得声称硬件、ARM64/Orin、真实 MID-360 或定位精度验证完成。
- 下一步：在用户的独立 clean verification workspace（不是原始 dirty checkout）先确认工作树 clean，再用更新后的 prepare 脚本将四补丁 checkout 安全升级到五补丁；确认五个 patch commits 和 lock 后，分别执行 Profiling OFF/ON build 与 CTest。通过后再运行 Office1 full bag replay，重点核对 CSV 的 16 列完整性、严格递增 timestamp、`queue_wait` 与 `preprocess_duration` 合理性、消息内容与 TF/Odom 时间戳配对。任何失败先按日志修复，不覆盖用户本地资料。

## Point-LIO patch 0005 malformed-patch repair (2026-12-23 / v0.3.455)

- 用户在全新 workspace 执行五补丁 prepare 时，Intel patches 0001–0003 与项目 patch 0004 均成功应用；项目 patch 0005 在 `git apply --index` 阶段失败，Git 报告 `corrupt patch at line 555`。prepare 以 128 退出，未创建五补丁 lock。用户输出显示当前 HEAD 为 patch 0004 对应提交 `e9f31ce366b5cea4ba2439cefba1bda20c55491f`，提交数为 4；该输出未包含 `git status`，因此失败 checkout 的工作树状态仍待只读确认。
- 检查 GitHub 上发布的 patch 0005 后，确认文件末尾包含一个不完整且与本次 typed-frame 修改无关的 `tests/pointlio_state_layout_test.cpp` diff，导致补丁被截断。已从 patch 文件中移除该不完整尾部 diff，保留前面的完整 typed-frame、队列、计数器与新测试变更；修复后的 patch 文件提交为 `f3b380151277c756a3220855f552ba3d2a146836`。
- 已将 prepare 脚本的 patch URL 与 lock pin、build 脚本的 patch lock 检查、Runtime Facade Contract 文档中的 patch 0005 SHA 同步更新到修复提交。prepare 脚本提交 `5dcd8d7b863e21b8faa2ea9f9b7ab213a297e75f`，build 脚本提交 `f6851565f0d07fdb234f5592e5d227df81e7350a`，文档更新随后提交。所有变更仍在 `nav`。
- **当前验证状态：** GitHub 文件结构修复和 pin 同步已提交；用户 VM 尚未重新下载修复版 patch，也未重新应用。修复后的 patch 在用户 VM 的 `git apply --check`、实际应用、OFF/ON build、CTest 与 Office1 bag replay 均未验证。之前 patch 0005 的应用成功声明不得沿用为当前 VM 的 PASS 证据。
- 下一步：先在失败 workspace 只读检查 `git status --short`、HEAD 与 lock 文件状态；若确认恰为干净四补丁树，再恢复准确四补丁 lock 并让更新后的 prepare 脚本按既有安全升级路径应用修复版 0005。若有任何源码改动或状态不符，不覆盖、不 reset、不清理，改用新的空 workspace 重建。

## Point-LIO RAII runtime SIGINT / SIGTERM teardown 验证（2026-12-24 / v0.3.457）

- 用户在独立运行时工作区 `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi` 构建并运行 Point-LIO；源码 checkout HEAD 为 `adf017c82f68a3ba315af2eccbeb74a727d6318f`。运行时构建缓存确认 `CMAKE_BUILD_TYPE=Release`、`ENABLE_PROFILING=ON`，编译定义包含 `ENABLE_PROFILING` 与 `PROFILING_CSV_CPU=-1`；安装可执行文件为 `install_runtime/point_lio/lib/point_lio/pointlio_mapping`。此处只记录该确切源码 HEAD，不将其推断为 patch 0005 已验证。
- 在无 Livox 传感器输入、隔离 ROS Domain 77 条件下，用户分别直接启动该可执行文件，等待 3 秒后向子进程发送 SIGINT / SIGTERM。两次均报告信号已发送、`PROCESS_EXIT_RC=0`、`GRACEFUL_EXIT=yes`，均在 10 秒等待期限内正常退出，没有触发强制 kill。
- 两次运行后的隔离源码 `Log/point_lio_profiling.csv` 均为 175 bytes；原始 clean verification checkout 的 CSV SHA256 两次均保持 `5dfe32e314688e68b5dff9d78c6807de271c8b864739539da81c0e516f26bfc5`，说明本次运行未改写原始 checkout 的 CSV。运行日志均出现 `[PROFILING] WARNING: could not pin CSV thread (PROFILING_CSV_CPU=-1)`；该警告与本次正常退出结果并存，不是退出失败。
- **验证结论边界：** SIGINT 与 SIGTERM 的无传感器启动/退出路径在该 x86_64 ROS 2 Jazzy VM、Profiling ON 构建中通过；这不是有负载 CSV 内容/帧关联验证，不证明真实 Livox 数据路径、正常运行中的长时间稳定性、ARM64/Orin 或真机行为。两次测试没有真实点云/IMU 输入，也没有验证定位精度或生产 Odometry/TF 输出。Point-LIO 生产输出 gate 继续关闭。
- 下一步：先对隔离运行目录的 175-byte CSV 做只读内容检查，并核对该运行时 checkout 的 patch/lock 身份；再决定是否进入 Office1 bag replay。不要覆盖原始 clean checkout、用户原始 dirty checkout 或既有日志备份。


## Point-LIO Office1 bag replay：Profiling CSV 与 LiDAR header stamp 一对一核验（2026-12-24 / v0.3.458）

- 用户在独立运行时工作区 `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi` 对 Office1 bag 的全部 LiDAR `/livox/lidar` 消息反序列化，提取 `CustomMsg.header.stamp`，并与 patch 0005 Profiling CSV 的 `timestamp` 字段做单调一对一匹配。Bag 有 4706 条 LiDAR 消息，CSV 有 4698 条记录。
- **核验结果：4698/4698 CSV 记录全部匹配成功，匹配时间戳差值 min=max=0；没有未匹配 CSV 记录。** Bag 中未匹配的 8 条消息恰好是开头连续的 `bag_index=0..7`，其余从 `bag_index=8` 到 `4705` 的 4698 条消息均被 CSV 完整记录。CSV 首条时间戳等于 Bag 第 9 条消息的 header stamp；尾部最后一条也精确对应 Bag 最后一条消息。
- 因此，先前看到的 4706 对 4698 的数量差异不是处理中途丢帧，也不是 Profiling 元数据与 LiDAR frame 错配；已证明是启动边界上前 8 条 LiDAR 消息没有生成 CSV 行。此前按 SQLite `messages.timestamp`（bag storage timestamp）比较所产生的偏差不适用于该关联核验；正确字段是 `CustomMsg.header.stamp`，其与 CSV 的 `Measures.lidar_beg_time` 精确一致。
- 该结果证明本次 Office1 replay 中已记录帧的 CSV timestamp/frame association 完整且精确，但**尚未确定前 8 帧未记录的具体代码原因**（例如启动时 IMU 初始化与同步阶段的行为仍需结合源码确认）；不能据此断言算法对这些帧的全部处理/丢弃语义，也不代表真实 MID-360、ARM64/Orin、定位精度或真机验证。
- 本次 bag replay 其他已核验数据仍成立：CSV 共 4698 行数据、16 列结构、所有记录数值有效且时间序列严格递增；各时间耗时字段非负，输入点数统计非零。映射进程在 bag 播放完成后 SIGINT，退出码 0；bag player 正常结束。Profiling CPU pin warning 因配置 `PROFILING_CSV_CPU=-1` 存在，但不影响本次退出及 CSV 数据检查。
- 下一步：对固定 patch 0005 源码中的 Livox 回调、`sync_packages()`、IMU 初始化与首帧处理路径做只读源码追踪，解释启动前 8 帧未进入 CSV 的确切条件；在原因明确前，不将其归类为传感器丢帧或算法缺陷，也不修改用户运行时工作区。


## Point-LIO Office1 启动阶段 8 帧未进入 Profiling CSV：逐帧原因闭环（2026-12-24 / v0.3.460）

- 在 v0.3.459 的源码路径审计基础上，用户进一步核对 Livox callback、IMU callback、完整 `sync_packages()` 同步窗口、主循环初始化分支，以及 Office1 bag 前 12 帧 LiDAR 点云最大 offset 与 IMU 时间戳。
- **第 0 帧的原因已被时间戳直接证实：** LiDAR begin stamp 为 `1774195384.360453844`，点云最大 offset 为 `0.019709965s`，故扫描 end time 为 `1774195384.380163908`；第一条 IMU stamp 为 `1774195384.385838509`，比扫描结束晚约 `5.675ms`。同步函数会等待 IMU 时间达到扫描结束时间，但初始化期间的取样循环只消费 `imu_time < lidar_end_time` 的样本；当队首 IMU 已晚于 end time 时，循环不执行，`meas.imu` 为空。函数仍弹出该 LiDAR frame 并返回 true；`ImuProcess::Process()` 因空 IMU 直接 return，主循环随后因 IMU 仍需初始化而 continue。故第 0 帧没有 CSV 行。
- **第 1–7 帧对应 7 次非空 IMU 初始化处理：** 用户 mapping 日志出现七个初始化调用起始进度值（1%、4%、11%、22%、37%、56%、79%）；第七次调用内部达到阈值后打印 100%，设置 `imu_need_init_=false`，但 `ImuProcess::Process()` 仍从初始化分支 return。主循环在该帧随后执行初始姿态设置，并进入 `if (!init_map)` 地图初始化分支；该分支无论本帧是否已达到地图点数阈值，都会 continue，因此该帧也不写 CSV。这里的 100% 是第七次调用的完成输出，不是第八次独立初始化调用。
- **第 8 帧是首个进入正常 mapping / CSV push 路径的 LiDAR frame。** 其 header stamp `1774195384.520394087` 与 CSV 第一条记录完全一致。之前完成的全 bag 一对一核验仍成立：4706 条 LiDAR 输入中，前 8 条未生成 CSV 行；其余 4698 条与 4698 条 CSV 记录逐条精确匹配，时间戳差值为 0，没有未匹配 CSV、没有中途缺帧或 profiling metadata 错配。
- 因而本次 Office1 启动差异的逐帧分配为：**1 帧因 IMU 队列在该扫描结束边界尚无可消费样本而跳过 + 7 帧用于 IMU 初始化（完成初始化的第 7 帧随后进入初始地图分支）= 8 帧。** 这是当前同步/初始化/地图启动控制流的结果，不是 patch 0005 的 FIFO 元数据回归。此结论针对该 bag、配置和当前固定源码；没有改变算法阈值、地图行为或 CSV 记录语义。
- **验证边界：** 前 12 帧的 offset/IMU 时间戳检查为 bag 原始时间戳对照；第一条 IMU 时间与 mapping 日志的 `first imu time` 一致。没有增加运行时状态计数器，也没有重新构建或重放 bag。尚未证明其他数据集、不同 IMU/LiDAR 时间偏移、cut-frame/con-frame 配置下具有相同启动帧数；也不代表真实 MID-360、ARM64/Orin、定位精度或真机验证。
- 下一步：将该启动期 CSV 行数差异作为已解释的预期启动行为保留，不为“补齐”前 8 行而修改算法或 patch 0005。后续若要进一步提高可观测性，应单独设计初始化阶段诊断计数/状态日志，并保持 profiling CSV 的“正常 mapping 帧”语义不变。


## ResetBackend 物理输出门控接口闭环（2026-12-24 / v0.3.461）

- 对照 Point-LIO Runtime Facade Contract 与现有 ResetCoordinator 实现，发现一个关键接口缺口：coordinator 只更新自己的逻辑 output_enabled_ 标志，但 ResetBackend 没有任何方法要求真实 backend 关闭/开启 Point-LIO 的 Odometry、TF、Path、cloud 发布路径。因此，即使 FakeBackend 的 coordinator 状态为 output-disabled，也不能据此证明实际 publisher 被 gate。此缺口必须在接入真实 Point-LIO backend 之前修复。
- 在 ResetBackend 增加纯虚接口 set_output_enabled(bool)，明确要求 backend 在序列化 estimator owner thread 上同步控制所有 estimator 输出。Reset 现在先设置 coordinator 逻辑 gate closed，再调用 backend set_output_enabled(false)；若 backend 不能确认关闭，立即进入 FAULTED，且不得执行 filter state、covariance、context 或 readback 修改。只有 reset/readback 全部成功并且 initialization quality evidence 被接受后，才调用 set_output_enabled(true)；开启失败新增 InitializationGateCode::OutputGateFailure，进入 FAULTED 并保持逻辑输出关闭。
- Core FakeBackend 新增 output-close/open 事件和失败注入。测试现在核验完整顺序 output_close → state → covariance → context → readback → output_open，并核验 close 失败时任何 estimator mutation 都不会发生，以及初始化 gate 已通过但 backend output-open 失败时 coordinator 仍 FAULTED/closed。
- ROS fake backend 实现新接口；ROS launch test 的 operation trace 断言同步更新。Runtime Facade Contract 与 ROS package README 明确：coordinator 内部布尔标志不是物理 publication gate，生产 backend 必须把 gate 接到所有 publisher，并且只能在初始化质量门通过后重新开放。
- 本轮仅修改项目 core/ROS adapter 接口、FakeBackend 测试和合同文档，没有实现 Point-LIO 真实 backend，没有修改固定 HKU/Intel upstream 或 patch 0004/0005，也没有接入 Nav2、Odometry、TF 或运动输出。现有 ROS production node 仍为无 backend 的 fail-closed reset-control shell。
- 代码提交（均在既有 nav）：接口 4d3c9f0d41aa0f5c431b56c24a3c437d2ce8a04b，接口注释/失败语义 606df13f94f688efd480438ae8ced6f01039566f；coordinator de95c817ed0fb39fad09d30d02ae628fd9e7bcf9；core tests 67e0106b973f6a39517c1f7ab8df851ea409798b，顺序与 close-failure 断言修正 20d0857435f9a663eb67840f91ab87a938a51182 / 4bfe6e59f2bb9db64b4853ea3046f91a299faf6e，后续测试强化 eed011767214f9c0ae2c4e9a061f42081237575e；ROS fake backend f2f69c6bb2fb536b4cda80182f0ca3a2e8280751；launch trace 6d3fd1f22434fb5b1d9b072db151edfa71ee9aec，断言修正 df59bcfc2e0d31d3a0bab4df1514385cc9cf8465；failure-matrix trace 87ade455b7a0a7192fcf006594e5255ad14611ac，state-failure trace 修正 bcb7b1a0d9e47a4c446bbf5144ec2066ce110ce4；contract e0d5154577d387594e859c89e1f963325b31a7fe / 6701940dcb520a07687abc50c8d883d581274129 / da165b5dcd51070de827980bbd411dd087afb738；README 8fd65ad8731be7133e608796366c0415d57281fa。
- 验证状态：代码已提交 GitHub，尚未由用户 VM pull/build/CTest/launch-test。本轮没有执行编译或测试，不得标记 PASS。下一步用户在 VM fast-forward pull 后，先 clean build robodog_localization_core 与 robodog_localization_ros，运行两个 core CTest targets 和 localization ROS launch tests；确保 build 成功后再运行测试，避免旧二进制误判。若失败按日志修正。真实 Point-LIO output gate 仍未实现，production Odometry/TF 继续关闭。

## Localization ResetBackend 新增纯虚接口后的测试后端编译修复（2026-12-24 / v0.3.462）

- 用户在 VM fast-forward 更新至包含 ResetBackend 物理输出门控接口的提交 `6c586736cd223f7874348648c4492c0ab57855e2` 后，执行 `colcon build --packages-up-to robodog_localization_ros`。构建在 `robodog_localization_core/test/test_covariance_psd.cpp` 编译阶段失败：测试用 `AcceptingBackend` 未实现新增纯虚函数 `ResetBackend::set_output_enabled(bool)`，因此该类型为 abstract type。其余编译/测试步骤因 BUILD_RC=2 未执行。
- 已在 `nav` 分支提交修复 `2008391825c52be2077f3491c941413d1d5d132b`：为 `AcceptingBackend` 增加测试专用 `set_output_enabled(bool)` 实现并返回 true。该 backend 仅服务 covariance PSD validator 测试，不模拟生产 publisher；该测试关注协方差矩阵验证，实际输出门控顺序与失败语义仍由 reset coordinator 专项 FakeBackend 测试覆盖。
- 本轮仅修复编译错误并记录用户报告；助手未运行编译或测试。当前修复尚待用户 VM pull/build/CTest 验证，不得标记 PASS。用户工作区构建失败时没有执行 ROS launch tests。
- 下一步：用户在 VM 执行 `git pull --ff-only origin nav`，重新运行 `colcon build --packages-up-to robodog_localization_ros`；仅在 build 成功后运行 core CTest 与 localization ROS launch tests。保留任何本地未提交改动，不清理构建目录或工作树。

## Localization ResetBackend 输出门控编译与测试验证（2026-12-24 / v0.3.463）

- 用户在 VM fast-forward 更新后，执行 `colcon build --packages-up-to robodog_localization_ros`，报告 `robodog_localization_core`、`robodog_localization_interfaces`、`robodog_localization_ros` 均成功构建，`BUILD_RC=0`。
- 随后用户执行 core CTest：`reset_coordinator_tests` 与 `covariance_psd_oracle_tests` 均通过，2/2，`CORE_CTEST_RC=0`。
- 用户执行 `colcon test --packages-select robodog_localization_ros`：4 个 launch tests 全部通过，包含 production adapter fail-closed 状态、注入 FakeBackend 后 reset coordinator/output gate 行为、context failure，以及 state/covariance/context/readback/readback-mismatch failure matrix；4/4，`ROS_LAUNCH_TEST_RC=0`。各测试进程均正常 SIGINT 退出。
- 本轮 `colcon test-result --verbose` 另汇总出一条旧的 `robodog_bringup` 测试失败，记录来自 `build/robodog_bringup/Testing/20261220-1320/Test.xml`，测试为 `test_navigation_input_contract_core`，失败是浮点精确相等断言：实际 age `0.20000000000000018`，期望 `0.2`。该结果时间戳为 2026-12-20，属于旧 build/test result；它不是本轮 localization 测试失败，也不能据此断言当前 bringup 源码测试状态。尚未重跑该 bringup 测试。
- 当前 localization reset core 与 ROS adapter 的构建和已注册测试通过；但 production ROS node 仍未连接真实 Point-LIO backend，日志明确提示 backend not connected，输出保持 unavailable/closed。FakeBackend 测试通过不代表真实 Point-LIO Odometry、TF、Path、cloud publisher 已接入物理输出门控，也不代表 reset 已作用于真实 ESEKF。
- 本轮只记录用户实际报告的 build/CTest/launch-test 结果；助手未运行 VM 命令，未修改源码。TaskPlan 更新为 v0.3.463。
- 下一步：只读审查当前 localization ROS adapter、core ResetBackend 接口与 Point-LIO Runtime Facade 的边界，明确真实 backend 最小接入点和线程所有权/输出发布路径；先完成接口设计，不在未有完整状态/covariance/context/readback/output gate 映射前接入或开放生产输出。


## Point-LIO 真实 Backend 接入边界与 24D/30D 状态编码合同冻结（2026-12-24 / v0.3.464）

- 在现有 `nav` 分支审查 `ResetBackend`、`ResetCoordinator`、`LocalizationAdapterNode` 和 Point-LIO Runtime Facade Contract。确认 ROS adapter 的 reset service callback 同步调用 coordinator，coordinator 又同步调用 backend；因此真实 backend 必须与 adapter、Point-LIO ESEKF、队列、地图和 publisher 位于同一进程，并由 Point-LIO estimator loop 当前同步执行的 `spin_some()` 调度。独立运行的 localization adapter 进程无法访问 Point-LIO 内部对象，必须继续 fail-closed / `BACKEND_UNAVAILABLE`。
- 冻结首版 owner-thread 方案：将 adapter node 在 Point-LIO 进程内实例化并添加到同一个 estimator executor；configure/activate 后由 estimator main loop 唯一调用同步 `spin_some()`。Backend 构造时记录 owner `std::thread::id`，每个 backend entry point 都验证线程身份。禁止 detached reset worker、后台 `spin()`、只给 x/P 加锁或跨线程阻塞等待同一 executor 派发请求。若未来改变 executor 线程模型，必须另行设计 owner-thread command queue + acknowledgement 屏障。
- 发现并解决 flat state vector 的语义歧义：core 的 `ResetCandidate::state` 长度为 24/30，但 MTK SO3 实际存储为 3×3 rotation matrix、切空间 DOF 为 3。合同现明确 state vector 是 canonical tangent-coordinate encoding：字段顺序沿用 §9.1；每个 SO3 使用三维 rotation vector `phi=SO3::log(R)`（弧度），backend 通过 `SO3::exp(phi)` 恢复；vect3 字段直接按三维 Cartesian 值编码。禁止解释成 Euler angles、quaternion 或 MTK 原始内存布局。Covariance 是明确 row-major 的 n×n 矩阵，backend 转换时不得依赖 Eigen 默认列主序。
- 明确 `reset_cov()` / `reset_cov_output()` 的 24D/30D 初始矩阵数值仅为 pinned-source 软件默认值，不是 Lite3/MID-360 已批准生产 covariance prior。可用于 reset 机制软件 fixture；生产候选仍必须来自经过批准的 calibration/covariance profile，不能由 backend 静默采用源码默认值。
- 首版 backend 将绑定 Point-LIO 进程启动时固定的 `use_imu_as_input` mode；不支持 24D/30D 动态切换，mode mismatch 必须拒绝。静态配置快照保留 sensor type、extrinsics、`extrinsic_est_en`、配置的 `time_diff_lidar_to_imu`、noise/scaling 和 gravity config；reset 清理 runtime time lag、IMU initializer 和 estimator alignment，但不误删静态校准。
- 冻结物理输出 gate 六类 ROS 输出路径：Odometry `/aft_mapped_to_init`、TF `camera_init→body`、Path、`/cloud_registered`、`/cloud_registered_body`、`/Laser_map`（含 init map）。reset 同时清理 path/history 与 pending publication staging。PCD/file recording 是独立副作用，reset 时必须关闭并清空 staging，或明确按 epoch 分段，禁止跨 epoch 混写。
- reset context 必须清空/重建 `MeasureGroup`、typed LiDAR queue、IMU queue/last/next、con-frame accumulator、所有 timestamp cursors、同步 flags、IMU processor 完整 mutable state（现有 `ImuProcess::Reset()` 未恢复 `b_first_frame_` 和 `state_cov`）、地图/IVox/feature/cache/path/output staging；静态配置与派生 scratch cache 必须分类处理。barrier 仅在 context clear 与新 generation 安装完成后采集，所有旧数据仍需 measurement-time→CLOCK_MONOTONIC 映射和 session fence 双重拒绝。
- 已更新 `docs/localization/point_lio_runtime_facade_contract.md`，新增 §12 具体 Backend 边界、state codec、mode/config policy、output/context inventory、ResetBackend 调用顺序与实现验收测试。文档提交：`89ea82467a1935b6830d06bf6d0ef69f74497805`。
- 本轮只更新设计合同与 TaskPlan；没有修改 Point-LIO source/patch、core/ROS adapter 代码，没有构建、CTest、bag replay 或硬件验证。现有 FakeBackend 通过结果仍仅证明 core coordinator 的事务编排，不代表真实 Point-LIO backend 存在。
- 下一步只实现第一块：Point-LIO-side canonical 24D/30D state codec + row-major covariance conversion tests，基于固定 HKU/Intel + project patch 0004/0005 source。先验证 SO3 log/exp、全部 named fields 和 covariance index 的 round-trip，再进入 facade/context reset。用户原始 dirty Point-LIO checkout 与当前 clean runtime evidence checkout均不得被直接修改；实现通过 `nav` 的独立 project patch 提供。


## Point-LIO patch 0006：canonical 24D/30D state codec 与 row-major covariance 映射（2026-12-24 / v0.3.465）

- 基于 v0.3.464 冻结的 transport contract，新增项目 patch `patches/point_lio/0006-Add-canonical-state-codec-and-covariance-mapping.patch`，当前 immutable patch commit pin：`b08df5a9008f2c9a5aebe7bd23d4a5356e32c425`。新增 `include/robodog_point_lio_state_codec.hpp`，提供实际 MTK `state_input` / `state_output` 与 24/30 元素 canonical tangent vector 的双向转换，以及显式 row-major covariance 双向映射。
- 状态向量字段顺序遵循 §9.1；vect3 字段直接编码 Cartesian 三元组；SO3 使用主值 rotation vector。代码先验证旋转矩阵，再通过归一化 `Eigen::Quaterniond` 计算稳定 principal logarithm，并以 MTK `SO3::exp` 重建；这样避免固定 MTK `SO3::log` 在接近半周旋转时的 `sin(theta)` 分母数值问题。编码和解码均拒绝非有限值、无效旋转和超出主值范围的旋转向量。
- covariance 显式按 row→column 遍历序列化/反序列化，不依赖 Eigen 默认 column-major 内存顺序。扩展现有 `pointlio_state_layout_test`，覆盖 Input24/Output30 全字段 round-trip、接近半周的旋转、非有限值拒绝，以及 24D/30D 非对称 sentinel 矩阵的 row-major 顺序。非对称矩阵仅验证传输顺序，不是有效 covariance prior，也不经过生产 gate。
- 更新 prepare 脚本支持 clean exact five-patch lock 安全升级到六补丁，并将 0006 接入现有 four-patch、legacy three-patch 和 pristine-upstream 准备路径；更新 build 脚本要求六补丁 lock 和 0006 pin。提交：patch 0006 `b08df5a9008f2c9a5aebe7bd23d4a5356e32c425`；prepare script `90ba7267b545d82e36412a11de28ee43d7cfa165`；build script `c02e9763d5aec2b82b1e31b21e7a5328182f035d`；Runtime Facade Contract `3773c840d04774dd0b9561af06995063870ef984`。
- 静态检查已核对 patch 文件的 unified-diff hunk 数量、new-file hunk 顺序和 patch index blob identities。**尚未**在真实 clean Point-LIO checkout 上执行 `git apply --check` / `git apply --index`，未执行 OFF/ON build 或 CTest；因此 patch 0006 目前不是已应用/已编译状态。未修改用户原始 dirty Point-LIO checkout，也未修改 clean runtime evidence checkout；未启用任何 Odometry/TF/运动输出。
- 下一步用户 VM 只做一次安全的只读身份检查：fast-forward pull 当前 `nav`，然后核对 `pointlio_raii_runtime_20261223_P0A6Pi/src/point_lio` 的 HEAD、worktree 和 `.git/robodog-intel-patches.lock`。只有确认它是精确、干净的五补丁 checkout 且 lock 与脚本 `FIVE_PATCH_LOCK_CONTENT` 完全一致，才使用新 prepare 脚本升级；若 lock 缺失或 HEAD/状态不匹配，保留现状并改用新的 disposable workspace，不对未知 checkout 自动修补。

## Point-LIO patch 0006：修复 unified-diff 尾部 hunk 计数（2026-12-24 / v0.3.466）

- 用户在隔离 runtime workspace 执行 patch 0006 升级时，`git apply --index` 报告 `corrupt patch at line 415`。升级未成功：Point-LIO HEAD 仍为五补丁 `adf017c82f68a3ba315af2eccbeb74a727d6318f`，worktree 干净，patch lock 未变；没有源码被部分提交或覆盖。
- 定位原因：patch 最后一个测试 hunk 的实际内容为 7 行旧代码 / 21 行新代码，header 却错误写成 `@@ -101,8 +101,22 @@`。此前静态计数器把文件末尾 newline 产生的空 split 项误计为 hunk context 行，导致漏检。
- 已修复为 `@@ -101,7 +101,21 @@`，重新逐个核对四个 hunk：`0/247`、`4/7`、`5/126`、`7/21`，均与实际 +/- 行数一致。修复后的 patch immutable pin：`b08df5a9008f2c9a5aebe7bd23d4a5356e32c425`。
- 已同步更新 prepare/build 脚本和 Runtime Facade Contract 的 0006 pin；脚本提交 `75cb0ccd9d34c3852562b8755d9fd72528bb50c0`、`1f556b6f8ab7a8d0f43451cb28cd7e81fcbd95ab`；contract 提交 `6c398a3286fb5376d318f56f4d5214ef06ac5c28`。本条 TaskPlan 提交后，用户需再次 pull。
- 修复版 patch 尚未在用户 VM 成功应用，也未构建/运行 CTest。下一步仅重试同一隔离五补丁 checkout 的 prepare 升级；预期失败时原五补丁状态仍保持不变。禁止改动原始 dirty Point-LIO checkout。


## Point-LIO patch 0006：修正测试文件后续 hunk 新行号（2026-12-24 / v0.3.467）

- 用户 VM 的 clean 五补丁 checkout 已确认未修改：patch 0004 parent 与当前 HEAD 的 tests/pointlio_state_layout_test.cpp blob 均为 7fa2e138b701bf14b752c60409a57024b432e237，worktree clean、HEAD 仍为五补丁基线。
- 字节级比较证明 patch 0006 第一个 hunk 的 84 字节旧侧上下文与源文件完全一致；Git apply config 无相关覆盖，--ignore-space-change 仍失败。后续 hunk 对照源文件发现：第二个 hunk 从旧行 87 的 5 行扩展为新行 87 的 126 行，净增加 121 行；第三个 hunk 的旧位置 101 对应新文件位置应为 222，而 patch 错写为 101。该错误使同一文件后续 hunk 位置与前一 hunk 的新增内容重叠，Git 因此拒绝整个文件 patch。
- 已将第三个 hunk header 修正为 @@ -101,7 +222,21 @@。新 immutable patch commit pin：c9570a36ea5bb128e64a928f6affd2e7936a0b8b。已依次更新 prepare script、build script 和 Runtime Facade Contract 的 pin 引用。
- 这次仅修复 unified diff 的新行号，没有改动 codec 实现或测试逻辑。尚未在 VM 验证 git apply --check / prepare、构建或 CTest；必须先验证补丁可应用，再开始编译。用户原始 dirty Point-LIO checkout 未触碰。
- 下一步：用户 fast-forward pull 最新 nav 后，在原隔离五补丁 runtime checkout 再运行 prepare 脚本；先检查升级结果及 patch lock，确认成功后才执行 ON build 与 CTest。


## Point-LIO patch 0006：修正测试文件 hunk 源/目标偏移（2026-12-24 / v0.3.468）

- 用户在同步前一修正版后再次尝试升级，仍未应用成功；隔离 runtime checkout 仍是干净五补丁基线，HEAD 为 adf017c82f68a3ba315af2eccbeb74a727d6318f，lock 未变，无部分文件写入。
- 重新按源文件实际行号核对：第二个 hunk 的五行旧侧上下文从原文件第 89 行开始（不是 87）；第一个 include hunk 在目标文件前部增加 3 行，因此第二个 hunk 新侧起始行应为 92。第二个 hunk 增加 121 行，故 main 中第三个 hunk 的新侧起始行应为 225（101 + 3 + 121），不是此前的 222。
- 已修正 patch 0006 两个 hunk header：@@ -89,5 +92,126 @@ 与 @@ -101,7 +225,21 @@。新 immutable patch commit pin：5ddea5c08dab85832a126ac874b276a697a334b2。已同步 prepare/build 脚本及 Runtime Facade Contract pin。
- 先前用户的字节比较只证明第一个 hunk 正确；未证明后续 hunk 的源行号正确。本次修复仍需 VM `git apply --check` / prepare 验证；未构建、未 CTest。原始 dirty Point-LIO checkout 未触碰。
- 下一步：fast-forward pull 最新 nav，在隔离五补丁 runtime checkout 重新运行 prepare；确认应用成功和六补丁 lock 后再 build/test。


## Point-LIO patch 0006：扩充首个 include hunk 上下文并修复 Git apply 兼容性（2026-12-24 / v0.3.469）

- 用户在隔离 runtime workspace 对 patch 0006 进行只读诊断。源文件与 Git index/HEAD blob 完全一致，三个测试文件 hunk 的旧/新行数均准确；去掉 patch index metadata、使用 `--recount`、单独提取测试文件 diff 均未解决失败。最小单 include diff 可通过 `git apply --check`，原始首 hunk 单独仍失败。
- 对照实验进一步确认：原始首 hunk 仅有较短上下文（4 行），即使上下文逐字节匹配仍被 Git 2.43 拒绝；从相同源文件重新生成、带完整邻近上下文（包括后续空行与 namespace 声明）的多 include unified diff 则通过。根因是首 hunk 上下文不足以稳健应用，而不是源文件内容、行数、Git index 或 VM 环境问题。
- 已重新生成 patch 0006 首 hunk，扩大上下文并保留 include 变更：`@@ -1,7 +1,11 @@`，在 hunk 末尾保留 namespace 上下文。codec 实现与测试逻辑未变。新 immutable patch pin：`06238bb44e616be17387142af13f87b08c415c90`。
- 已同步更新 `scripts/prepare_point_lio_intel_ros2.sh` 中六补丁 lock 与下载 URL、`scripts/build_point_lio_jazzy.sh` 中精确 pin 校验，以及 Runtime Facade Contract 的 patch 0006 引用。相关提交：patch `06238bb44e616be17387142af13f87b08c415c90`；prepare `1d3df9ddb83fe2a064b48f3e52cd2df4fab8f9c5`；build `3a0d534af6aa9effc0910a4809c5e75b1fff0bc5`；contract `47e681e00ea5a4900bed6d9838cf62f2f94a0a6f`。
- 当前没有用户 VM 应用证据；隔离 runtime checkout 仍应保持干净五补丁基线。尚未运行真实 `git apply --check`、prepare、ON/OFF build 或 CTest，不能标记 patch 0006 应用/构建/测试通过。原始 dirty Point-LIO checkout 未触碰。
- 下一步：用户 fast-forward pull 最新 `nav` 后，只对既有干净五补丁 runtime checkout 执行 prepare 升级；先核验六补丁 HEAD、clean worktree 和 lock。成功后再运行 Profiling ON 的定向 build 与 state-layout CTest；Profiling OFF 验证随后安排。禁止对原始 dirty checkout 应用 patch。


## Point-LIO patch 0006：修正首个 include hunk 的实际行数统计（2026-12-24 / v0.3.470）

- 用户在隔离 runtime checkout 运行 prepare 升级时，Git 报 `corrupt patch at line 269`。升级没有应用：HEAD 仍为五补丁基线 `adf017c82f68a3ba315af2eccbeb74a727d6318f`，lock 仍为 0001–0005，未发生部分修改。
- 复核上一轮 patch 0006 的首个测试文件 hunk：扩展上下文后旧侧实际为 6 行（include、空行、cmath、iostream、空行、namespace），新侧实际为 9 行（旧侧加 codec、algorithm、limits 三行）。上一轮错误写为 `@@ -1,7 +1,11 @@`，导致 hunk 行数声明超过实际内容，Git 将后续 hunk 边界解析为损坏补丁。此前 TaskPlan v0.3.469 对失败根因的描述不准确，现以本条为准。
- 已修正首 hunk header 为 `@@ -1,6 +1,9 @@`；后续 hunk 位置和内容未改。新 immutable patch pin：`4bf2d13342311c63486b73b3e3b14f3171acd995`。
- 已同步更新 prepare 脚本六补丁 lock/下载 URL、build 脚本精确 pin、Runtime Facade Contract pin。提交：patch `4bf2d13342311c63486b73b3e3b14f3171acd995`；prepare `2a179e0a37bbc57259dca30fa3de9a6e3d46e196`；build `1b07be1493aafb0187a16c9f20197a3d89a744ae`；contract `e6b03c90b2dc5d7799c7ef575dce4c2e685d7002`。
- 本轮没有修改用户 VM 源文件，没有执行实际 apply/build/CTest。下一步用户 fast-forward pull 最新 `nav`，再对同一个干净五补丁 runtime checkout 执行 prepare；成功后核验六补丁 HEAD、clean status 和 lock，再安排 Profiling ON build/CTest。原始 dirty Point-LIO checkout 不触碰。


## Point-LIO patch 0006：再次校正 include hunk 新侧计数并完成静态计数审计（2026-12-24 / v0.3.471）

- 对 v0.3.470 修正版进行程序化 hunk 计数审计时发现：首 hunk 的旧侧 6 行正确，但新侧实际为 10 行而非 9 行。原因是新增 codec include 与 algorithm include 之间还有一条以 `+` 标记的空白行；空白新增行也必须计入 unified diff 新侧行数。
- 已将首 hunk header 修正为 `@@ -1,6 +1,10 @@`。新 immutable patch pin：`e8acbb25867bca7fab9be90a9a1b175658a87ee4`。codec 源码、测试逻辑、其余 hunk 均未改。
- 已再次同步 prepare 脚本六补丁 lock/下载 URL、build 脚本精确 pin、Runtime Facade Contract pin。提交：patch `e8acbb25867bca7fab9be90a9a1b175658a87ee4`；prepare `9cc767cfb50ef66e1d7a258f841ce56c998938b5`；build `3cb7b7f7311e966705b1333e363929689656ba2a`；contract `198c94395298bd3d060467078c39219121ba01fc`。
- 本次重新逐 hunk 静态计数应为：new header 0/247；test header 6/10；second test hunk 5/126；main hunk 7/21。必须以此审计结果为准；此前 v0.3.469/v0.3.470 关于首 hunk 计数和根因的表述均由本条更正。
- 用户 VM 目前仍在五补丁基线，尚未成功应用 0006；本轮未在 VM 执行 apply/build/CTest。下一步用户 pull 最新 nav 后，在同一隔离 runtime checkout 运行 prepare；若仍失败，停止反复 prepare，先收集下载 patch 的 SHA256、完整 hunk parse 和 `git apply --check` 输出，再修复。原始 dirty Point-LIO checkout 保持不动。


## Point-LIO patch 0006：同步修正后续 hunk 的目标行偏移（2026-12-24 / v0.3.472）

- 对首个 include hunk 的实际新增行数重新核算后，确认它在五补丁基线上净增加 4 行（codec include、空白行、algorithm include、limits include）。因此第二个 hunk 的目标起始行必须从旧文件第 89 行映射到新文件第 93 行；第二个 hunk 再净增加 121 行后，main hunk 的目标起始行必须为第 226 行。
- 已将后续 hunk headers 修正为 `@@ -89,5 +93,126 @@` 和 `@@ -101,7 +226,21 @@`。新 immutable patch pin：`d27c1279e8107dc5c14878425a8e16be0e1836ae`。首 hunk 保持 `@@ -1,6 +1,10 @@`。此前 v0.3.471 记录的 hunk 位置仍沿用旧偏移，本条更正。
- 已同步更新 prepare/build scripts 和 Runtime Facade Contract：prepare `270d0526bac3b6dc4c54f0b77a813c506644bf12`；build `205e9f521914926030a070f7991ce540da830784`；contract `41e07968b95e5ff4ead7908fe535effba29c9205`。
- 用户 VM 尚未成功应用 patch 0006，仍为五补丁基线。本轮没有执行 VM apply/build/CTest。下一步必须先完成整份 patch 的自动 hunk 行数与目标偏移审计，再让用户 pull/prepare；不应在未通过静态审计前再次要求用户试跑。


## Point-LIO patch 0006：Profiling ON/OFF 双配置构建与单元测试通过（2026-12-24 / v0.3.473）

- 用户在隔离 runtime workspace `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi` 中成功应用 patch 0006；HEAD 为 `35de2d7 Add canonical Point-LIO state codec`，补丁 lock 明确包含 0001–0006，0006 pin 为 `d27c1279e8107dc5c14878425a8e16be0e1836ae`，Point-LIO source worktree clean。
- Profiling ON：`BUILD_TESTING=ON`、`CMAKE_BUILD_TYPE=Release`、`ENABLE_PROFILING=ON`；`colcon build --packages-select point_lio` 成功，随后 `pointlio_state_layout_test` 与 `pointlio_lidar_frame_test` 均通过（2/2）。
- Profiling OFF：首次构建因未 source Livox ROS 2 Driver overlay，CMake 找不到 `livox_ros_driver2Config.cmake`；没有源码编译错误。source `~/workspace/robodog_pointlio_workspace/driver2_build_ws/install_correct/setup.bash` 后确认 package prefix/config 路径正确，OFF build 成功。配置确认 `BUILD_TESTING=ON`、Release、`ENABLE_PROFILING=OFF`；两项 CTest 均通过（2/2）。
- 因此 patch 0006 已在用户当前 x86_64 / ROS 2 Jazzy VM 上完成 apply、ON/OFF 两种配置的编译和两项单元测试验证。该证据只覆盖 canonical state codec、row-major covariance 传输和 LiDAR frame metadata 测试；尚未连接真实 ResetBackend，未验证 live ESEKF x/P 写入、完整 epoch context reset、输出 gate、消息 generation fence 或真实硬件行为。CMake/PCL policy 与 Boost Bind 提示为非致命 warning。
- 下一步：开始 Point-LIO 进程内 Runtime Facade / concrete ResetBackend 的窄接口实现，保持所有输出 fail-closed。先实现并测试 owner-thread facade 和 live 24D/30D filter state/covariance readback/write adapter；在完整 context reset、物理输出 gate 和 epoch ingress fence 实现并验证之前，不允许打开生产 publisher 或运行可动机器人流程。


## Point-LIO Runtime Facade：增加显式 owner-thread backend guard（2026-12-24 / v0.3.474）

- 在 `robodog_localization_core` 新增 `OwnerThreadResetBackend` 装饰器。对象构造时捕获当前线程 ID；五个 `ResetBackend` 操作（output gate、state、covariance、context、readback）仅允许在该线程委托给底层 backend。非 owner 线程调用一律 fail-closed；context 拒绝时将 barrier 输出清零。该类型不创建工作线程、不做跨线程调度。
- 新增 `test_owner_thread_backend.cpp` 并注册 CTest `owner_thread_backend_tests`：覆盖外部线程五种调用全部被拒且底层 backend 调用计数保持 0，以及 owner 线程五种调用均正确委托、barrier 原样传递。
- GitHub commits（均直接提交 `nav`）：header `c9a56bc15693a96ab7eec5f03c51540d0b8e735c`；test `59d38a15da0281e4b6cd1b96fa9b76a92e537a48`；CMake `0017b035cfcb240284e50b74934031aba5c013d5`。
- 重要限制：这是 backend 线程亲和性防护，不是 Point-LIO 具体 backend，也不会把 ROS adapter executor 自动并入 Point-LIO。生产集成仍须在 estimator owner thread 创建 guard/backend，并确保 reset service callback 由 estimator loop 的同步 `spin_some()` 派发；未集成前不能接触 ESEKF 或打开输出。VM build/CTest 尚未执行，不能标 PASS。
- 下一步：用户 pull 后仅构建 `robodog_localization_core` 并运行三个 core CTest（原两项 + 新 owner-thread 测试），再据结果继续把 owner-thread 调用路径接入 Point-LIO 进程内 facade。


## Point-LIO Runtime Facade：将 owner-thread guard 接入 ROS adapter backend 边界（2026-12-24 / v0.3.475）

- `robodog_localization_ros` 的 `LocalizationAdapterNode` 现在对注入的 `ResetBackend` 自动包装 `OwnerThreadResetBackend`。guard 在 adapter 构造时捕获线程身份，所有 coordinator backend 操作仍由 ROS service callback 同步触发；若未来 executor 在其他线程执行回调，guard 会拒绝操作而不是跨线程派发。
- 为保留 fake-backend launch test 的诊断能力，测试诊断接口单独持有原始 fake backend 的共享引用；coordinator 使用 guard 包装后的 backend。现有 fake-backend ROS launch tests 因而可验证真实 service callback 路径经过 owner-thread guard，而 core CTest 继续覆盖 foreign-thread 全拒绝。
- 当前独立 ROS 节点仍在构造线程上运行 `SingleThreadedExecutor`。这只验证 adapter 边界的线程亲和性，不证明该线程就是 Point-LIO estimator owner thread，也不构成同进程集成。生产集成必须在 estimator owner thread 创建 adapter/backend，并由 estimator loop 同步 `spin_some()` 派发 callback；guard 不负责调度。
- GitHub `nav` commits：adapter `c31996070267a08303260362f334ea40598f0de6`；README `3e0c3ffe6f515aa27a3ec83fa928350891a7b3d9`；ROS reset contract `af0a95fc5a88b813ec29142ba8b912b94c8f0110`。
- 用户 VM 当前已验证 core 包构建成功，`reset_coordinator_tests`、`covariance_psd_oracle_tests`、`owner_thread_backend_tests` **3/3 PASS**。本轮新改动涉及 ROS adapter，尚未在 VM 构建或运行 ROS launch tests；不得将 adapter guard 接线标记为验证通过。
- 下一步：用户 fast-forward pull `nav` 后，仅构建 `robodog_localization_ros` 并运行该包四项 launch tests，确认 fake backend transaction 顺序和失败矩阵在 guard 包装后保持不变。仍无 Point-LIO concrete backend、Odometry/TF 输出或硬件运动验证。


## Point-LIO Runtime Facade：修复 ROS adapter owner-thread guard 构造与所有权（2026-12-25 / v0.3.476）

- 用户 VM 已清理仅位于 `build/robodog_localization_interfaces/ament_cmake_python/robodog_localization_interfaces/robodog_localization_interfaces` 的 ROSIDL 生成目录；未触碰 install、src 或用户本地 `log/latest*`。普通构建方式下 `robodog_localization_core` 与 `robodog_localization_interfaces` 均成功。
- ROS adapter 编译随后暴露真实源码错误：`OwnerThreadResetBackend` 构造函数接收 `ResetBackend &`，但 adapter 错误传入 `std::shared_ptr<ResetBackend>`。同时若简单解引用后覆盖原 `backend_`，guard 内部引用会悬空，因此修复必须同时保留 concrete backend 的 shared ownership。
- 已在 `src/robodog_localization_ros/src/localization_adapter_node.cpp` 修复：`backend_` 继续持有原始 backend；新增 `guarded_backend_` 持有 wrapper，wrapper 以 `*backend_` 构造；`ResetCoordinator` 改为引用 `*guarded_backend_`。这样 backend 生命周期覆盖 guard，避免构造类型错误与引用悬空。提交：`cb47a205244f535dc57354d2b655f219a41dee56`。
- 用户 VM 当前 ROS adapter build 失败（`BUILD_RC=2`），失败发生在上述旧版构造调用；修复提交尚未拉取、构建或运行 launch tests。此前 core 三项 CTest 3/3 PASS 仍有效；ROS adapter 四项 launch tests 尚未验证。
- 下一步：用户先检查工作树并 fast-forward pull 最新 `nav`，仅构建 `robodog_localization_ros`（不使用 `--symlink-install`），成功后运行该包四项 launch tests。当前仍无 Point-LIO concrete backend、真实 estimator owner-thread embedding、Odometry/TF 输出或硬件运动验证。

## Localization ROS adapter owner-thread guard：VM build 与四项 Launch 回归通过（2026-12-25 / v0.3.477）

- 用户 VM 已从 `264888490` 快进拉取 `nav` 至 `cafff073b`；分支仍为 `nav`。本地五项 `log/latest*` symlink 修改均保留，未覆盖或清理。
- 修复后的 `localization_adapter_node.cpp` 保持 `backend_` 为 concrete backend 的 owning `shared_ptr`，由 `guarded_backend_` 持有引用 `*backend_` 的 `OwnerThreadResetBackend`；`ResetCoordinator` 使用 guard。避免 wrapper 引用悬空。
- 用户 VM 执行 `colcon build --packages-up-to robodog_localization_ros`：`robodog_localization_core`、`robodog_localization_interfaces`、`robodog_localization_ros` 三包全部成功，`BUILD_RC=0`。
- 用户 VM 执行 `ctest --test-dir build/robodog_localization_ros --output-on-failure`：四项 launch tests 全部通过（adapter 基础启动、fake backend、fake context failure、reset failure matrix），`100% tests passed, 0 tests failed out of 4`，`TEST_RC=0`。
- 本轮证据确认 core/ROS adapter 包装层可构建，且 fake-backend 驱动的 ROS launch/failure-path 集成通过；不证明 Point-LIO concrete backend 已存在或真实 estimator reset 已执行。当前 adapter 仍是 reset-control shell；Point-LIO 的 live x/P、全量 epoch context 清理、DDS ingress generation/time fence、真实输出 gate、质量证据与生产 covariance profile 仍未实现/验证。无 Odometry/TF 生产输出许可，不连接 Nav2，不启动运动。
- 下一步工作转向同进程 Point-LIO reset facade：先在固定六补丁源码上实现可审计的 owner-thread reset seam、全输出 fail-closed gate 与最小可验证的 live filter x/P readback/reset transaction；再按上下文清单分批补齐 IMU/LiDAR 队列、processor、map staging、timestamp cursor 与 generation-tagged ingress。任何未完成的 context clear 或 freshness fence 都必须导致 reset 拒绝/输出保持关闭，不能把局部 reset 宣称为完整 epoch reset。VM 现阶段无需重复运行已通过的 adapter tests；下一次 VM 验证应针对新增 Point-LIO patch 0007 的真实应用、ON/OFF build 和 CTest。

## Point-LIO patch 0007：运行时 facade 实施边界冻结（2026-12-25 / v0.3.478）

- 已复核固定上游 97b0042e397ec71c327966abebff9b4b7e2c154a 与六补丁设计证据：kf_input 为 24D，kf_output 为 30D；两者提供 get_x/get_P/change_x/change_P。这些 API 仅在 Point-LIO 进程内可用，必须在 estimator owner thread 串行化的主循环/处理屏障内调用。
- Intel ROS 2 Patch 0001 的真实调用路径是 estimator 主循环同步调用 MultiThreadedExecutor::spin_some()，不是后台 spin()；因此当前 callback 执行与 estimator mutation 处于同一调用线程的证据成立，但这是调用方式约束，不是 executor 类型保证。后续 patch 必须把 owner-thread 身份检查做成运行时约束，禁止 detached reset worker 或独立 ROS adapter 线程直接触碰滤波器。
- 输出边界必须覆盖全部估计器输出：Odometry、TF、Path、world/body/init clouds。默认启动状态必须是关闭；只有 reset transaction 完成且可信初始化 gate 明确批准时才可开启。单独 gating Odometry 而遗漏 TF/cloud 不合格。
- 24D/30D canonical codec 已在 patch 0006；下一步可以用其 decode 输入向量、编码 readback，但不得使用 P_init / P_init_output 或单位阵作为未经批准的生产 covariance profile。reset transaction 必须要求显式候选 x/P，先关闭所有输出，再更新 active filter x 与 P，最后做 readback；任何失败都保持输出关闭并进入不可恢复故障路径。
- 重要范围收窄：patch 0007 先实现并测试 Point-LIO 进程内 owner-thread facade + all-output fail-closed gate + 24D/30D x/P replace/readback 原语。它不宣称完成整个 epoch reset；IMU processor 重建、IMU/LiDAR middleware ingress generation fence、队列/时间游标/scan accumulator/map staging 全量清理，以及初始化质量证据采集仍须分阶段实现。在这些 context clear/freshness fence 完成前，ResetBackend 的 reset_context 必须失败，协调器不得进入等待初始化或开放输出。
- 不应把当前 ROS adapter 作为跨进程 RPC client 直接连到 Point-LIO globals。后续 production bridge 必须在 Point-LIO estimator owner thread 创建并同步执行；跨进程控制接口另行设计，不能绕过 facade/barrier。
- 当前工作只完成 source audit 与 patch scope freeze；patch 0007 尚未创建、应用或构建。没有新增 VM 验证。上一轮 localization core/ROS adapter 的 build 与 4/4 launch tests 仍保持已验证状态。


## Point-LIO patch 0007：owner-thread live-filter replace/readback primitive（2026-12-25 / v0.3.479）

- 在固定六补丁序列之上新增项目 patch 0007：`patches/point_lio/0007-Add-owner-thread-filter-runtime-facade.patch`，当前文件 pin 为 `fc446cc2c6a71de764c7f5da66ff7c7e08735f0b`。补丁新增 `robodog_point_lio_runtime::OwnerThread`：构造时捕获线程 ID，只有创建线程可以执行 filter state/covariance replacement；foreign-thread 请求在访问 filter 前直接拒绝，不创建 worker、不做跨线程调度。
- 新增的 24D/30D 泛型原语要求显式 candidate state 与固定尺寸 covariance；通过 patch 0006 canonical codec 校验状态/协方差，再调用实际 filter 的 `change_x` / `change_P`，随后通过 `get_x` / `get_P` 编码 readback 并按容差比较。新增 CTest `pointlio_runtime_facade_test`，覆盖 24D、30D 写入/readback 和 foreign-thread 拒绝。该测试尚未在 VM 构建或执行。
- 明确的失败语义：该原语不提供物理输出门；调用方必须在调用前已关闭所有 publisher/TF 输出。如果 state mutation 后 covariance mutation/readback 失败，filter 可能处于部分变更状态，调用方必须保持输出关闭并将 backend 置为 terminal fault，不能尝试继续或开放输出。
- 当前 patch 0007 **不等于**完整 Point-LIO Runtime Facade：尚未把 primitive 接入 `laserMapping.cpp` estimator 主循环，也未接入任何真实发布函数；尚无 Odometry、TF、Path、world/body/init clouds 的 all-output physical gate；尚无 IMU/LiDAR context 清理、DDS ingress generation/time fence、初始化质量门或 production ResetBackend。上一条 v0.3.478 中“patch 0007 同时完成 all-output gate”的预期在本阶段拆分：先验证 owner-thread/live x/P 原语，下一阶段另行实现并接线 all-output gate，未接线前绝不声称 gate 生效。
- 已扩展 `scripts/prepare_point_lio_intel_ros2.sh`：可从已验证六补丁 lock 升级到七补丁，并在五/四/三补丁升级及 pristine 初始化路径中按 0006→0007 顺序应用；lock 记录 0007 pin。已扩展 `scripts/build_point_lio_jazzy.sh`，要求七补丁 lock、commit pin 与七个提交。脚本提交：prepare `73cd183900023ef702acb4707207465b66f99a05`；build `85342aba1ebb0c28249de3a44e5df2c7787f3448`。Runtime Facade Contract 更新提交 `501e24ca04a00399cb3a0c341f8ccf75fd907de0`。
- 补丁静态 unified-diff hunk 行数审计通过；prepare/build 脚本静态核对确认七补丁 pin、七提交计数、各升级分支的 patch 0007 应用入口存在。尚未在 VM 执行 `git apply --check`、prepare、ON/OFF build 或 CTest；静态检查不替代真实 patch application。
- 下一步：先让用户 fast-forward pull 最新 `nav`，只在既有干净六补丁隔离 runtime checkout 上运行 prepare 升级；核验 HEAD 七个提交、lock 和 clean worktree。若 patch 0007 应用成功，再做 Profiling ON build 与新增 facade CTest；OFF build 随后安排。原始 dirty Point-LIO checkout 不触碰；不要重复已通过的 localization adapter tests。


## Point-LIO build script：修复 patch 0007 lock grep 参数（2026-12-25 / v0.3.480）

- 用户在七补丁隔离 runtime checkout 上成功应用 patch 0007：HEAD 为 `38c34c4`，lock 记录 0001–0007 与正确的 0007 immutable pin，source worktree clean。
- 首次调用七补丁构建脚本时，脚本在 lock 校验阶段输出 `grep: \\: No such file or directory`。原因是 `project_patch_0007_commit` 对应 grep 命令行末尾误有两个反斜杠，shell 将多余反斜杠作为 grep 的文件参数；由于用户在读取退出码前执行了空行 `echo`，显示的 `build_rc=0` 只是 echo 的状态，不能作为构建结果。实际构建尚未开始。
- 已将 `scripts/build_point_lio_jazzy.sh` 中该行修正为单个 shell continuation 反斜杠，提交 `b32e535fe57eb12b460eac7ad75db9b64bec5c98`。本次只修复 lock 校验命令，不改变构建参数或 Point-LIO 源码。
- 下一步：用户 fast-forward pull 最新 `nav` 后重新运行七补丁 Profiling ON build，并立即保存脚本退出码（在脚本调用后第一条命令执行 `BUILD_RC=$?`）。仅在真实 build 成功后运行新增 `pointlio_runtime_facade_test` 与相关 CTest；Profiling OFF build 后续再做。不可把当前输出记为 build/test PASS。


## Point-LIO patch 0007：Profiling ON 编译验证（2026-12-25 / v0.3.481）

- 用户已 fast-forward 更新至包含构建脚本 grep 修复的 `76a240c55`，保留原有五项 `log/latest*` 本地修改。
- 七补丁 runtime checkout：`$HOME/workspace/pointlio_raii_runtime_20261223_P0A6Pi`。执行 `bash scripts/build_point_lio_jazzy.sh "$RUNTIME_WS"`，并在命令后立即保存退出码。
- 实际输出：Livox SDK2 v1.3.1 build/install 完成；`livox_ros_driver2` 完成；`point_lio` 完成；Colcon 汇总 `2 packages finished`；两个包的 install prefix 检查通过；真实 `BUILD_RC=0`。
- 构建期间有 CMake policy/deprecation、Boost bind placeholder、Livox 第三方源码等 warning；apt update 时 Brave 源连接失败，但 rosdep 所需依赖安装成功，后续两个 ROS 包均成功构建。
- 结论：七补丁 Point-LIO 在当前 x86_64 Ubuntu 24.04 / ROS 2 Jazzy 环境下 Profiling ON 编译通过。尚未运行 CTest；不代表运行时 reset/output gate 已实现或通过验证。
- 下一步：检查 `build/point_lio` 中注册的测试，再运行该包 CTest；重点确认新增 `pointlio_runtime_facade_test` 以及 patch 0004/0005/0006 的既有测试。


## Point-LIO patch 0007：Profiling ON CTest 验证（2026-12-26 / v0.3.482）

- 用户在七补丁 runtime checkout `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi` 执行 `ctest --test-dir build/point_lio -N`，确认注册 3 项测试：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`。
- 用户执行 `ctest --test-dir build/point_lio --output-on-failure`，三项测试全部 Passed；CTest 汇总 `100% tests passed, 0 tests failed out of 3`，实际 `TEST_RC=0`，总耗时 0.01 秒。
- 结合 v0.3.481 的实际 `BUILD_RC=0`，确认七补丁 Point-LIO 在当前 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 上 Profiling ON build 与当前三个注册单元测试均通过。该证据不覆盖真实 Livox/IMU 运行、production owner-thread bridge 接线、完整 epoch reset、all-output physical fail-closed gate 或硬件安全验证。
- 下一步：在同一七补丁 runtime checkout 执行 Profiling OFF build，保存真实脚本退出码；成功后再运行 CTest，验证编译宏关闭配置没有破坏三个单元测试。不要重复 Profiling ON build/CTest。


## Point-LIO Profiling 配置证据纠正（2026-12-26 / v0.3.483）

- 用户检查七补丁 runtime checkout 的 `build/point_lio/CMakeCache.txt`，发现 `ENABLE_PROFILING:BOOL=OFF`。源码 `CMakeLists.txt` 中 option 默认值为 OFF；当前 `livox_ros_driver2/build.sh` 的 Jazzy colcon 命令只传 `ROS_EDITION` 与 `DISTRO_ROS`，没有传 `-DENABLE_PROFILING=ON`。
- 因此 v0.3.481 所记录的 `BUILD_RC=0` 是有效的构建成功证据，但构建配置实际为 Profiling OFF；v0.3.482 的 3/3 CTest（`TEST_RC=0`）同样是在 OFF 配置下运行。撤销此前“Profiling ON build/CTest 通过”的结论，不丢弃构建与测试本身的通过结果。
- 目前已证明：Profiling OFF 配置 build 成功、三个已注册 CTest 全部通过。Profiling ON 尚未构建/测试。
- 下一步：不重跑 Livox SDK/Driver 构建；在已有依赖安装基础上，对 `point_lio` 单包使用 `--cmake-clean-cache` 和明确 `-DENABLE_PROFILING=ON -DPROFILING_CSV_CPU=-1` 重新配置构建，核对 CMakeCache 与实际 compile flags 后，再运行三个 CTest。

## Point-LIO Profiling ON：明确开关构建验证（2026-12-26 / v0.3.484）

- 用户在七补丁 runtime checkout 上执行 `colcon build --packages-select point_lio --cmake-clean-cache --cmake-args -DENABLE_PROFILING=ON -DPROFILING_CSV_CPU=-1`，真实 `BUILD_RC=0`，`1 package finished`。
- 构建后 `build/point_lio/CMakeCache.txt` 明确为 `ENABLE_PROFILING:BOOL=ON`、`PROFILING_CSV_CPU:STRING=-1`。`pointlio_mapping` 与三个 CTest 目标的 `flags.make` 均包含 `-DENABLE_PROFILING` 和 `-DPROFILING_CSV_CPU=-1`，故这次确为 Profiling ON 构建。
- CMake CMP0144/CMP0074 policy warnings 与 Boost bind deprecated placeholder note 未阻断构建。
- 更正后的验证矩阵：Profiling OFF build + 3/3 CTest PASS（见 v0.3.483）；Profiling ON build PASS（本条），ON 配置 CTest 尚未运行。
- 下一步：在当前 ON 构建不改变配置的情况下运行 `ctest --test-dir build/point_lio --output-on-failure`，保存 `TEST_RC`；通过后才记录 ON 配置完整 build/test 通过。


## Point-LIO 七补丁 Runtime — Profiling ON 验证（2026-12-26）
- Runtime：`pointlio_raii_runtime_20261223_P0A6Pi`；七补丁 source checkout，当前验证基于该 runtime。
- Profiling ON 配置核验：`ENABLE_PROFILING:BOOL=ON`、`PROFILING_CSV_CPU:STRING=-1`。
- Profiling ON 构建：`colcon build --packages-select point_lio --cmake-clean-cache --cmake-args -DENABLE_PROFILING=ON -DPROFILING_CSV_CPU=-1`，`BUILD_RC=0`；此前已确认 mapping 与三个测试 target 的编译 flags 均包含 profiling 定义。
- Profiling ON CTest：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`，3/3 PASS，`TEST_RC=0`。
- 已有 Profiling OFF 证据：构建 PASS，以上 3 项 CTest 3/3 PASS（见 v0.3.483/前序记录）。因此当前矩阵为 OFF build/test PASS、ON build/test PASS。
- 验证边界：这只证明当前构建配置及注册测试通过；不等价于真实 Livox 硬件输入、完整 ROS 运行时、端到端定位、reset transaction 或物理输出 fail-closed 已验证。


## Point-LIO patch 0008：owner-thread fail-closed output gate primitive（2026-12-26 / implementation pending VM verification）

- 新增项目 patch `patches/point_lio/0008-Add-owner-thread-fail-closed-output-gate.patch`，最终 immutable pin：`bcdd4e0ac360e71d5d913130891e41bcd1404a0c`。增加 ROS-independent `robodog_point_lio_runtime::OutputGate` 和 CTest `pointlio_output_gate_test`。
- Gate 状态为 `Closed`（构造默认）、`Enabled`、`Faulted`。只有 owner thread 可以 close/open；foreign-thread transition 会 fault；fault 可从任意线程触发且不可进程内清除。open 必须由调用方传入初始化质量策略批准，并且只允许从 Closed 转为 Enabled；gate 本身不计算定位质量。close 使用 CAS，避免并发 fault 被覆盖。
- 新测试覆盖默认关闭、拒绝未批准开启、批准开启、关闭、sticky fault、foreign-thread open/close 拒绝。Patch CMake 注册一个新 CTest。
- **重要边界：patch 0008 尚未把 gate 实例接入 `laserMapping.cpp`，也未保护六个物理 ROS 发布路径。** 因此它目前只是状态机原语，不是已生效的物理输出 gate。下一阶段必须把同一个实例接到 Odometry、TF、Path、world cloud、body cloud、initial-map cloud 的每个 publish 入口，并证明 gate 关闭时无任何一条输出可见。
- 更新 `scripts/prepare_point_lio_intel_ros2.sh`：支持 clean seven-patch lock 升级到 eight-patch；并把 patch 0008 纳入从 six/five/four/legacy/pristine 路径准备的序列。最终脚本提交：`6487bd7c841674e26d1285cf5a576fd628405530`。更新 `scripts/build_point_lio_jazzy.sh` 要求 eight-patch lock 与 patch 0008 pin，提交：`a2d6a12835b5d584e6abd4628f1c804de011d122`。
- 文档 `docs/localization/point_lio_runtime_facade_contract.md` 增加 §14 明确 gate 语义与集成边界，提交：`df30acaaa0fbc0d4063d9b94cd6aa8f5dc515690`。
- 当前尚未在用户 VM 对 patch 0008 执行 `git apply --check`、prepare、build 或 CTest；不可标记 PASS。下一步用户 fast-forward pull 最新 `nav`，在既有 clean seven-patch runtime 上执行准备脚本升级，确认八个提交、lock 与 clean worktree；成功后 Profiling ON 编译并运行四项 CTest（原三项 + 新 gate test）。


## Point-LIO patch 0008：Profiling ON build 与四项 CTest 验证（2026-12-26）

- 用户在八补丁 runtime checkout `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi` 上确认源码工作树干净；HEAD 为 patch 0008 提交 `14050f8`，补丁计数 8，lock 精确记录 0001–0008 与 patch 0008 immutable pin。
- 用户执行 `colcon build --packages-select point_lio --cmake-clean-cache --cmake-args -DENABLE_PROFILING=ON -DPROFILING_CSV_CPU=-1`，真实 `BUILD_RC=0`。CMakeCache 确认 `ENABLE_PROFILING:BOOL=ON`、`PROFILING_CSV_CPU:STRING=-1`；CMake CMP0144/CMP0074 开发者警告未阻断构建。
- CTest 注册四项：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`、`pointlio_output_gate_test`。用户执行 `ctest --test-dir build/point_lio --output-on-failure`，四项全部 Passed，`100% tests passed, 0 tests failed out of 4`，真实 `TEST_RC=0`。
- 因此八补丁 Point-LIO 在当前 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 上 Profiling ON build 与四项单元测试均通过。该证据覆盖 gate 状态机原语，不覆盖 gate 与 ROS publisher 的物理接线、真实 Point-LIO 输出抑制、完整 reset/context clear、generation ingress fence、bag replay 或硬件。
- 下一步：实现 patch 0009，将同一个 owner-thread OutputGate 接入实际 Point-LIO 的六类 ROS 输出（initial map cloud、world cloud、body cloud、Odometry、TF、Path），补充关闭/故障时无输出的测试；同时修复对任意线程 fault 的原子状态转换竞争。只有所有 publish callsites 都受同一 gate 保护并经 VM 验证，才可称为物理 all-output gate。仍禁止启用生产输出或连接 Nav2。


## Point-LIO patch 0009：接入 ROS 发布路径的 fail-closed gate（2026-12-26 / implementation pending VM verification）

- 新增项目 patch `patches/point_lio/0009-Wire-fail-closed-output-gate-into-publishers.patch`，immutable pin：`823111910158f5d201561d0faeef6fbbcaaa3afd`。目标是在 patch 0008 的同一 OutputGate 实例上保护 Point-LIO 实际 ROS 输出：initial map cloud、registered world cloud、body cloud、Odometry、TF、Path。
- `laserMapping.cpp` 在 estimator main thread 创建唯一 gate，创建时默认 Closed；没有加入任何 open 调用，因此当前生产启动路径不会开放任何 ROS 输出。Odometry 与 TF 被放进同一个 gated callback；Path 历史更新与发布同样处于 gated callback，避免 gate 关闭期间积累旧 pose。World cloud 的 ROS 发布受 gate 保护，PCD 保存仍作为独立非 ROS side effect 保留。
- 代码复核发现 patch 0008 原始 `close()` 和未批准 open 分支以 load/store 实现，可能与任意线程的 `fault()` 竞争并覆盖 sticky Faulted。Patch 0009 改为以 mutex 串行化状态迁移，并提供 `run_if_enabled()`：发布 callback 与 fault/close 使用同一把锁；`fault()` 返回后不会再启动新的 gated publish callback，已经进入的单次 callback 会先完成。该同步边界避免单纯 atomic check 与 publish 之间的 TOCTOU。
- 扩展 `pointlio_output_gate_test`：模拟六个输出通道，验证 Closed 状态调用数为 0、获批 Enabled 时每通道调用一次、Faulted 后调用数不再增加；并覆盖 foreign-thread fault sticky 行为。它是 ROS-independent callback seam，不等同于启动 ROS graph 的端到端 publisher 测试。
- 更新 prepare 脚本支持 clean eight-patch checkout 升级到 nine-patch，并将 0009 纳入既有七/六/五/四/三补丁迁移及 pristine 初始化路径；lock pin 为 `823111910158f5d201561d0faeef6fbbcaaa3afd`。更新 build 脚本要求九补丁 lock、0009 pin 与九个提交。
- **尚未验证：**没有在本环境执行 `git apply --check`、shell syntax check 或用户 VM prepare/build/CTest。尤其必须让用户 VM 的 prepare 脚本验证 patch 0009 能否干净应用到其固定 Intel + project patch 0001–0008 源码。未完成此验证前不得宣称实际六条 ROS 发布路径已生效。
- 下一步：用户 pull 最新 `nav` 后在现有 clean 八补丁 runtime checkout 运行 prepare 升级，核验九提交、lock 与 clean source；成功后 Profiling ON 单包 build 和四项 CTest。之后再做实际 ROS graph 的 closed-gate topic/TF 零输出验证。当前禁止连接 Nav2、开启机器人运动或宣称完整 reset 已实现。


### Patch 0009 下载重试（2026-12-26）
- 用户 VM 已成功 fast-forward 到 nav 提交 `2c5fa3df3`，但 prepare 脚本下载 patch 0009 时收到 HTTP 503，退出码 22；失败发生在 `git apply` 之前，尚未应用 patch 0009。
- 已通过 GitHub 文件接口确认 patch 0009 文件存在于 `nav`，随后更新 prepare 脚本，对 patch 0009 下载增加最多 5 次 curl retry（含 transient HTTP errors），避免单次 503 直接终止。
- 新脚本提交：`60c715be328236046664e84579ed6e30ee402764`。待用户再次 pull 并运行 prepare；在 VM 成功应用前不记录 patch 0009 apply/build/test PASS。


## Point-LIO patch 0009：补丁文件尾换行修复（2026-12-26）

- 用户 VM 已 fast-forward 到 `ef701efb0`；prepare 下载时曾收到一次 HTTP 503，随后 `git apply` 报 `corrupt patch at line 560`，`PREP_RC=128`。八补丁源树升级尚未完成，不能继续 build。
- 复核仓库中的 patch 0009 后发现 unified diff 的 14 个 hunk 行数均匹配，但文件最后一行 `+}` 后缺少 LF 终止换行（文件共 560 行，`endsWithLF=false`）。这与 Git 报错定位在最后一行一致；HTTP 503 是重试期间的暂态错误，不是最终导致 corrupt patch 的原因。
- 已为 patch 0009 补上文件尾 LF，新的文件内容 pin/commit：`1455e7208ee967ca36218bd50b31871cfb5b3cfa`；同步更新 prepare 脚本中的 URL/lock pin 和 build 脚本中的 patch pin。
- 当前修复只解决补丁格式问题；尚未在 VM 下载、`git apply`、build 或 CTest。下一步用户 pull 最新 `nav` 后重新运行 prepare，并核验九补丁计数、lock 与 source clean。


## Point-LIO patch 0009：init-map publisher hunk 上下文收窄（2026-12-26 / v0.3.485）
- 用户 VM 已确认八补丁基线仍为固定 upstream + 8 个项目提交，HEAD 为 `14050f8`；源码工作区与暂存区均干净，patch 0009 未发生部分应用。
- 用户使用精确 pinned patch 执行只读 `git apply --check --verbose`：OutputGate 头文件及 `laserMapping.cpp` 前三个 hunk 成功，失败集中在 `publish_init_map()` 的 publisher hunk。目标发布语句及缩进在源码中存在；原 hunk 的多行上下文未能匹配。
- 将该 hunk 收窄为只匹配实际发布语句 `pubLaserCloudMap->publish(laserCloudmsg);`，避免无必要依赖前面的 stamp/frame 上下文。新的 patch 内容所在提交 pin：`0e20ec597a28c9fa61e617a206d183ae7bff8db0`。
- 已同步更新 prepare 脚本的 patch URL/lock pin，以及 build 脚本的 patch pin。prepare 更新提交 `fa4c8e43b4d0b3f995768534e226b55e1282490b`；build 更新提交 `dd05bd26202702800a3309c1d0ebde4f5cbfdb19`。
- **尚未验证：**新 patch 尚未在用户 VM 通过 `git apply --check` 或 prepare 完整应用；尚无 patch 0009 build/CTest 证据。仍须保持 Point-LIO ROS 输出默认关闭，不连接 Nav2，不宣称定位输出可用。


## Point-LIO patch 0009：合并 init-map gate hunk，修正行偏移匹配（2026-12-26 / v0.3.486）

- 用户下载并检查了 patch 0009 pin `0e20ec597a28c9fa61e617a206d183ae7bff8db0`。确认源码第 300 行确实存在 `pubLaserCloudMap->publish(laserCloudmsg);`，但前置 gate hunk 在 `publish_init_map()` 中匹配时产生行偏移，后续独立 publisher hunk 仍按旧位置 `-300` 搜索，导致 `git apply --check` 失败。此前 v0.3.485 所称“收窄上下文即可修复”未获验证，实际已被本次 VM 结果否定。
- 将 `publish_init_map()` 的入口 gate 与 initial-map publish 包装合并为一个连续 unified-diff hunk，并保留函数原有右花括号作为上下文；避免两个相邻 hunk 之间重复定位；没有改变 gate 默认 Closed、无生产 open 调用、六个输出通道保护及 PCD 独立保存的设计。
- 新 patch immutable pin：`58b46877e7d714ee63f236679b393c641266a237`。同步更新 prepare 脚本 pin（提交 `6c62334c0130ce88ad5e1b7dc9ee32675051abc9`）与 build 脚本 pin（提交 `a6399d71d835574748d847865459ce4c86107170`）。
- **尚未验证：**新合并 hunk 尚未在 VM 执行 `git apply --check` 或 prepare；patch 0009 仍未应用、构建或测试。用户本次命令后半段输入有终端粘连，但只读检查未显示源码变更。下一步 pull 最新 `nav`，下载新 pin 并先运行只读 `git apply --check --verbose`；通过后再运行 prepare。
- 继续保持九补丁升级未完成状态；不得标记 apply/build/CTest PASS，不连接 Nav2，不开启机器人运动，不宣称生产定位输出可用。

- 补丁复核时又发现合并 hunk 的 closing brace 必须保留为上下文而非新增行；已修正，最终 immutable pin 为 `58b46877e7d714ee63f236679b393c641266a237`。prepare/build 脚本均已同步到此最终 pin。

## Point-LIO patch 0009：修正 world publisher hunk 定位（2026-12-26）

- 用户在正确的 Point-LIO 源码目录执行只读 `git apply --check --verbose`，确认 OutputGate 头文件及 `laserMapping.cpp` 前三个 hunk 可匹配，失败发生于 `publish_frame_world()` 入口 hunk。
- 对照用户实际源码：`publish_init_map()` 结束于第 301 行；其后第 303–304 行有两个 `pcl_wait_*` 指针声明；`publish_frame_world()` 的函数体左花括号和 `if (scan_pub_en)` 分别位于第 306、307 行。原补丁错误地把入口 hunk 标为旧行 302，漏计中间声明，导致 Git 在错误位置搜索。
- 同时根据用户实际源码，world cloud 的 stamp/frame/publish 三行位于 322–324 行；原补丁将该 hunk 标为旧行 327，位置也不符合当前八补丁基线。
- 已修正 patch 0009 的两个 hunk header：`publish_frame_world()` 入口改为 `@@ -306,2 +311,2`，world publish block 改为 `@@ -322,3 +327,5`。补丁新 immutable pin/commit：`44b8d90b62ff69f68256d0f0b87b5bd1f313b1fe`。
- 已同步更新 prepare 脚本中的 patch 0009 URL/lock pin（提交 `24b3cb7f751ee4a48157e0b14fef7d5591d08a92`）和 build 脚本中的 lock pin（提交 `4f4285c42e78f77e9d434a7c1c4264260a4737cb`）。
- **验证状态：**本次只根据源码行号修正补丁；新 pin 尚未由用户下载并执行 `git apply --check`，没有实际应用、build 或 CTest 证据。后续 hunk 可能仍需按真实源码行号校准；不将本次修正记为 apply PASS。
- 下一步：用户 fast-forward pull 最新 `nav`，重新下载 patch 0009 新 pin，在八补丁干净源码目录执行只读 `git apply --check --verbose`。只有所有文件/hunk 检查通过，才运行 prepare 脚本实际应用。

## Point-LIO patch 0009：合并 world publisher 连续 hunk（2026-12-26 / v0.3.487）

- 用户 VM 再次确认固定八补丁源码基线干净：HEAD `14050f8`，`git status --short` 无输出；patch 0009 尚未应用。
- 用户提供的真实源码片段确认 `publish_frame_world()` 从第 305 行开始，函数体第 306 行为 `{`、第 307 行为 `if (scan_pub_en)`，world cloud 发布位于第 324 行。此前 patch 0009 将入口条件与 publish callback 分成两个相邻 hunk，前一个 hunk 的行偏移导致后一个 hunk 搜索失败；单纯调整绝对行号不足以解决。
- 已将 `publish_frame_world()` 入口条件和 world cloud gated publish 合并为单个连续 hunk，并带入该函数内从声明到发布结束的原始上下文，避免相邻 hunk 重新定位。仅改变 unified-diff 匹配结构，不改变 gate 行为。
- 新 patch 0009 immutable pin：`1bb5276698b3ce85af1ec775937575d7e5823567`。prepare 脚本已同步 URL 与 lock pin（提交 `9dfb87db0cc2ce86f8a1f248a8b14229ffad3226`）；build 脚本已同步 lock pin（提交 `44b861eeee64a89142fdc7d9d5f3aaa511742443`）。
- **尚未验证：**新 patch 尚未由用户 VM 下载或执行 `git apply --check`；没有应用、build、CTest 或真实 ROS publisher 零输出证据。此前的 patch pin `44b8d90...` 已被本次替代，不应再用于后续验证。
- 下一步：用户 fast-forward pull 最新 `nav`，下载新 pin 并在八补丁源码目录只运行 `git apply --check --verbose`；通过后再运行 prepare 升级。继续保持输出默认 Closed，不连接 Nav2、不启用机器人运动。

- 后续格式复核发现，连续 world hunk 中的空白上下文行必须保留 unified-diff 的单个前缀空格；已将该 hunk 修正为旧侧 `-306,20`、新侧 `+310,22`，空白上下文行均有正确前缀。最终 patch 0009 pin 更新为 `c0c1b07fc0ac387d44748795db35bea8f0ba7b8c`；prepare/build 脚本均已再次同步到该 pin。此前 `1bb527...` 仅为中间版本，不再使用。


## Point-LIO patch 0009：合并 body publisher gate hunk（2026-12-26 / v0.3.488）
- 用户 VM 对照固定八补丁源码 `src/laserMapping.cpp` 第 355–369 行，确认 `publish_frame_body()` 的函数入口、body cloud stamp/frame 与 `pubLaserCloudFullRes_body->publish(laserCloudmsg);` 均与 patch 0009 预期源码一致；此前只读 `git apply --check --verbose` 仍在该 publisher hunk 失败。源码工作树干净，HEAD 为 `14050f8`，没有部分应用。
- 根因是 body publisher 的入口 gate 与实际 publish callback 被拆成两个相邻 hunk，前序插入导致后一个 hunk 重新定位不稳定。现将整个 `publish_frame_body()` 函数（原 15 行）合并为单个连续 hunk（新 18 行），在同一上下文中加入入口快速检查，并把真实 publish 调用放入 `run_if_enabled()` 临界区；不改变 gate 默认 Closed、无生产 open 调用及六通道 fail-closed 设计。- 新 patch immutable pin：`94587bd7329ce0a0b99f6e31f064ca259c1d5250`。已同步 prepare 脚本 URL/lock pin，提交 `e22633ac996e421473ff45e5806e9ca51aecd134`；同步 build 脚本 lock pin，提交 `0eda4074e10c4d980c17aa71e66752b47e9a8467`。统一 diff 的 11 个 hunk 声明行数已由程序校验，全部匹配。
- **尚未验证：**新 patch 尚未由用户 VM 下载并执行 `git apply --check --verbose`；没有 apply、build、CTest 或 ROS graph 零输出证据。下一步只做 fast-forward pull、下载该 immutable pin，并在干净八补丁源码目录执行只读 apply check。只有所有文件和 hunk 均通过后才运行 prepare。保持 Point-LIO 输出默认关闭，不连接 Nav2，不开启运动。


## Point-LIO patch 0009：修复 body publisher 零上下文 hunk（2026-12-26）

- 用户 VM 已在固定八补丁源码上完成只读诊断：publish_frame_body() 的 15 行删除段与源码逐行完全相同，源码工作树干净，HEAD 为 14050f8；但单独提取该 hunk 后，git apply --check 仍失败。
- 根因已确认：该 hunk 将函数全部 15 行标为删除、全部 18 行标为新增，完全没有 unified-diff context 行。Git 默认 git apply 不接受这种 zero-context hunk；因此不能将失败归因于源码差异或前序 hunk 偏移。
- 已修复 hunk：保留函数签名、左花括号和右花括号作为 3 行上下文，只替换函数内部内容；旧/新行数仍为 15/18。复核所有 hunk 的声明行数；laserMapping.cpp 中每个 hunk 均含上下文。文件开头的完整头文件/测试文件替换 hunk 保持原样。
- 新 patch immutable pin：c45b6960e0cef873e4a3ccd7729921ed92e6f3fe。prepare 脚本与 build 脚本均已同步该 pin。
- 尚未验证：修订版 patch 尚未由用户 VM 下载或执行 git apply --check；没有 apply、build、CTest 或 ROS graph 零输出证据。下一步用户 pull 最新 nav，下载该 immutable pin，并先在干净八补丁源码目录执行只读 git apply --check --verbose。通过后再运行 prepare 升级。继续保持 Point-LIO ROS 输出默认关闭，不连接 Nav2，不开启机器人运动。


## Point-LIO patch 0009：修复 odometry hunk 空白上下文（2026-12-26）

- 用户 VM 在固定八补丁源码 HEAD `14050f8` 上完成只读诊断，确认 `publish_odometry()` 源码中 `set_posestamp(odomAftMapped.pose.pose);` 与 `pubOdomAftMapped->publish(odomAftMapped);` 之间存在一个空行；此前 patch 0009 的第二个 odometry hunk 漏掉该空白上下文，导致旧文本无法匹配。不是源码变更，也不是行号偏移。
- 已在 patch 0009 的 odometry hunk 中将该空行补为 unified-diff context，并同步更新 hunk 计数（旧侧 16 行、新侧 17 行）；不改变实际 C++ 逻辑。
- 新 patch immutable pin：`966df4fcc3d80d22e305b3d73cb40946596953ec`。prepare 脚本 `scripts/prepare_point_lio_intel_ros2.sh` 与 build 脚本 `scripts/build_point_lio_jazzy.sh` 已同步该 pin。
- 当前源码仍未应用 patch 0009。此前用户 VM 的完整 `git apply --check --verbose` 在 odometry hunk 失败；**新版本尚未由用户 VM 验证**，不得声称 apply/build/CTest 通过。
- 下一步：用户 fast-forward pull 最新 `nav`，从本地 Git 对象导出新 pin 的 patch 文件，核对 SHA/行数，并在固定八补丁源码目录只执行 `git apply --check --verbose`。通过前不运行 prepare、不应用补丁。继续保持 Point-LIO ROS 输出默认 Closed，不连接 Nav2，不启用机器人运动。


## Point-LIO patch 0009：合并 odometry 函数为单一连续 hunk（2026-12-26）

- 用户 VM 在新 pin `966df4fcc3d80d22e305b3d73cb40946596953ec` 上再次执行只读 `git apply --check --verbose`：前五个 laserMapping.cpp hunk 与 odometry 入口 hunk 均通过，但紧随其后的 odometry 发布 hunk 仍失败；源码工作树干净，HEAD `14050f8`，未应用补丁。
- 复核 patch 结构后，不再继续微调空白行或绝对行号。将 `publish_odometry()` 从函数签名到结束花括号整体合并为一个连续 hunk，旧侧 25 行、新侧 27 行；入口快速检查和 Odometry+TF `run_if_enabled()` 处于同一 hunk，消除相邻 hunk 重新定位依赖。C++ 行为与 fail-closed 设计不变。
- 新 patch immutable pin：`c3b68eb654532b7f6527d1d611f9fd214dd03223`；patch blob SHA `900a7c54e91059fa25a5ec38bb5725512030a07e`。已程序化核对 hunk 计数为 25/27，且不再存在第二个 `publish_odometry()` hunk。
- prepare 脚本 `scripts/prepare_point_lio_intel_ros2.sh` 与 build 脚本 `scripts/build_point_lio_jazzy.sh` 已同步新 pin。
- 尚未由用户 VM 验证新 patch 的完整 `git apply --check`；不得声称 patch 应用、构建、CTest 或 ROS publisher 验证通过。下一步仅 fast-forward pull、从本地 Git 对象导出新 pin，并在干净八补丁源码目录运行只读 apply check。通过前不运行 prepare、不应用补丁。保持 Point-LIO ROS 输出默认 Closed，不连接 Nav2，不启用机器人运动。


## Point-LIO patch 0009：修正 Path publisher hunk 起始行（2026-12-26）

- 用户 VM 在固定八补丁源码 HEAD `14050f8` 上执行只读检查，确认 `publish_path()` 函数体左花括号位于源码第 422 行，实际函数体内容与补丁上下文逐行一致；但 patch 0009 的 hunk header 错标为旧起始行 431、新起始行 448，导致 Git 在错误位置搜索并报告 Path hunk 不匹配。
- 已仅修正该 unified-diff hunk header：`@@ -422,17 +439,15 @@ void publish_path()`。没有改变任何 C++ 代码、gate 语义或 Path 更新/发布逻辑。
- 新 patch immutable pin：`4969c59925d5ae781bf881eb303b7bb409b58949`；文件 blob SHA：`0adc27aefb5ee13d0397478af85ef11caf2fab8f`。
- 已同步 prepare 脚本中的 patch URL 与 lock pin（提交 `3ba416f042d4c084041da338b65ee764ef3e1fc2`），并同步 build 脚本中的 patch pin（提交 `d58aab880448a9bb7776a828c44ef2b59a190332`）。
- **尚未验证：**新 pin 尚未由用户 VM 下载并执行完整 `git apply --check --verbose`；没有 patch 0009 apply、build、CTest 或 ROS graph 零输出证据。当前 VM 的 Point-LIO 源码应仍保持 HEAD `14050f8` 且干净。
- 下一步：用户 fast-forward pull 最新 `nav`，从本地 Git 对象导出新 pin 的 patch，并只执行 `git apply --check --verbose`。只有全部 hunk 通过后才应用补丁。继续保持生产 ROS 输出默认 Closed，不连接 Nav2、不启用机器人运动。


## Point-LIO patch 0009：修正 Path hunk 新文件坐标（2026-12-26）

- 用户 VM 对 pin `4969c59925d5ae781bf881eb303b7bb409b58949` 的只读 apply check 仍失败于 Path hunk。用户逐字节可见空白检查确认 hunk 删除侧内容与源码第 422–438 行一致；之前仅将旧文件起始行改为 422，却错误保留新文件起始行 439。
- 根据 unified diff 各前序 hunk 的累计新增行数（include +1、全局 gate +1、init-map +3、world-frame +2、body-frame +3、odometry +2，共 +12），Path hunk 新文件起始行应为 434，而不是 439。已修正为 `@@ -422,17 +434,15 @@ void publish_path()`。
- 新 immutable patch pin：`93cfde36b3dbb3636145236c2ecf543cb78d79e1`；后续同步脚本已分别提交：prepare `1ef0729925095a8197c29c67887713397aa30f94`，build `4799e859f4ec0e7ee95068b276b6a491902731ca`。
- 本次仅修正 unified-diff 坐标，不改 C++ 代码。尚未由 VM 验证新 pin 的完整 apply check；不视为通过，不应用补丁、不构建。
- 下一步：用户 pull 最新 nav，导出新 pin，确认 Path hunk header 为 `-422,17 +434,15`，再次执行 `git apply --check --verbose`。如果仍失败，停止继续猜测坐标，改用从固定源基线生成并验证完整 unified diff 的方式。


## Point-LIO patch 0009：为 Path hunk 增加函数级前置上下文（2026-12-26）

- 用户 VM 对 pin `93cfde36b3dbb3636145236c2ecf543cb78d79e1` 的 Path hunk 做了隔离诊断：旧侧 17 行与 `src/laserMapping.cpp` 第 422 行起的源码逐行及原始字节完全一致；源码文件与 Git HEAD blob 相同，无 CRLF，工作树干净。原 hunk 单独执行 `git apply --check` 仍失败，`--recount` 也未解决。
- 用户随后从当前源码函数文本直接生成标准 unified diff；该 diff 的 `git apply --check` 成功（`GENERATED_CHECK_RC=0`）。该标准 diff 比失败的 hunk 多带入两个前置上下文行：函数前空行和 `void publish_path()` 签名。由此确认，补丁需要函数级前置锚点，不能只从函数体左花括号开始。
- 新 patch 0009 immutable pin：`f12b97826e40aea49a6a8727abb56dcf57d6a7c8`（patch blob `b73127f2469e124fdede1997f2c6fdb823e86e85`）；prepare 更新提交 `9595a6041dc3711c40552ce4d2df3490c712c673`，build 更新提交 `5254f0b315c96cdc8de34e1a5f3de8d387149b3a`。
- 已将原 Path hunk 改为包含上述两行上下文：`@@ -420,19 +432,17 @@ void publish_path()`；C++ 修改内容不变。prepare/build 脚本的 patch 0009 immutable pin 已同步。
- **验证状态：**标准 diff 的隔离 apply check 已由用户 VM 通过；新完整 patch pin 尚未由用户 VM 执行完整 `git apply --check`。patch 0009 仍未应用、构建或 CTest；不得宣称六条 ROS 输出路径已实际生效。
- 下一步：用户 fast-forward pull 最新 `nav`，下载新 pin 后先执行完整只读 `git apply --check --verbose`。只有所有 hunk 通过后才运行 prepare 升级；继续保持输出默认 Closed，不连接 Nav2、不启用机器人运动。


## Point-LIO patch 0009：补齐 Path 函数尾部上下文（2026-12-26）

- 用户 VM 对 pin `f12b97826e40aea49a6a8727abb56dcf57d6a7c8` 的完整只读 apply check：此前所有 hunk 均通过，Path hunk 仍失败；源码 HEAD `14050f8`，工作区干净，未应用补丁。
- 回看上一轮从当前源码直接生成且 `git apply --check` 通过的标准 diff，发现它除函数前的空行和 `void publish_path()` 签名外，还包含函数末尾右花括号作为尾部上下文。上一版仅增加了前置上下文，未增加右花括号，因而与成功的标准 diff 不等价。
- 已将 Path hunk 扩展到完整函数边界：`@@ -420,20 +432,18 @@ void publish_path()`，在新增的 `run_if_enabled` 闭合后增加未修改的函数结束 `}` 上下文；C++ 行为未改变。程序化复核 old/new 计数分别为 20/18。
- 新 patch pin：`229a3aa135b1ebd9a3a1c91a49c2a0a4a3ecc20a`；prepare/build 脚本的 immutable pin 已同步。
- **验证状态：**此前成功的是用户本地生成的 Path 单 hunk 标准 diff；本次新完整 patch 尚未由 VM 验证。Patch 0009 仍未应用、构建或 CTest。
- 下一步：用户 pull 最新 `nav`，导出新 pin，先运行完整只读 `git apply --check --verbose`。全部 hunk 通过后才升级源码。输出默认 Closed，不连接 Nav2，不启用机器人运动。


## Point-LIO patch 0009：强制发布回调 owner-thread 并补充并发故障测试（2026-12-26）

- 用户 VM 已在固定 Point-LIO 八补丁源码基线应用 patch 0009：git apply 返回 0，git diff --check 返回 0；改动仅涉及 OutputGate 头文件、laserMapping.cpp 与 OutputGate 测试。
- 用户随后实际构建 point_lio 成功（BUILD_RC=0），Profiling 配置为 ENABLE_PROFILING=ON、PROFILING_CSV_CPU=-1；CTest 4/4 PASS（state layout、LiDAR frame、runtime facade、output gate）。这仅证明 x86_64 / ROS 2 Jazzy VM 构建与当前单元测试通过，不代表 ARM64/Orin、真实 Livox 或 ROS 图级验证。
- 审查发现 run_if_enabled() 原先虽在 mutex 下执行回调，但没有自行验证 owner thread；现已在该入口增加 owner-thread 检查，非 owner 调用会触发 sticky fault() 并拒绝回调。
- 扩充 OutputGate 测试：非 owner 线程发布回调被拒绝且不执行；在 owner 回调持锁期间由另一线程调用 fault()，验证故障调用必须等待回调退出，随后 gate 进入 Faulted 且拒绝后续回调。
- 新 patch 0009 immutable pin：e80fcb05c264d17d902692df1aec1079c5ee575e。patch 内容 blob SHA：893ee3a1c2472a35dd8c5548a8cf192274441ca9。prepare/build 脚本已同步该 pin。
- **尚未验证：**本次修订版 patch 尚未由用户 VM 下载并 apply-check；未应用、build 或 CTest。此前 4/4 PASS 对应的是前一版 patch，不得移植为新版本的测试证据。
- 继续保持 gate 默认 Closed；当前生产代码没有质量门控通过后的 open 调用，因此 Point-LIO ROS 输出仍被抑制。不得连接 Nav2、启用机器人运动或宣称生产定位输出可用。


## Point-LIO patch 0009：修正测试 hunk 行数并更新 immutable pin（2026-12-26）

- 用户 VM 对上一版 pin `e80fcb05c264d17d902692df1aec1079c5ee575e` 执行完整只读 `git apply --check --verbose` 时，Git 报告 `corrupt patch at line 665`；隔离 worktree 创建成功，基线为 `14050f8`。原 runtime 源码未触碰。
- 对 patch 全部 hunk 进行程序化 old/new 行数核对，定位测试文件末尾 hunk 声明 `@@ -1,87 +1,190 @@`，实际只有 86 行旧内容和 189 行新内容。已修正为 `@@ -1,86 +1,189 @@`，未改动 C++ 源码或测试逻辑。
- 修正后 patch commit / immutable pin：`8d879ba8e9636294f14640928ce8b0683f11c97f`；patch blob SHA：`c362675165321408c2e622a5fb3b1a2b16ce3ef6`。prepare 与 build 脚本已同步新 pin。
- **验证状态：**尚未由用户 VM 对修正版执行完整 `git apply --check`，未应用、构建或 CTest。此前旧版 4/4 PASS 不代表本修订通过。
- 下一步：用户 fast-forward pull 后，在现有隔离 worktree 导出新 pin 并重跑完整只读 apply check；保持原 runtime 源码不变，gate 默认 Closed，不连接 Nav2、不启用机器人运动。


## Point-LIO patch 0009：owner-thread 发布约束与并发故障验证通过（2026-12-26 / v0.3.477）

- 用户 VM 在独立验证源码目录 `point_lio_patch0009_verify` 上应用修订版 patch 0009 immutable pin `8d879ba8e9636294f14640928ce8b0683f11c97f`：`git apply` 返回 0，`git diff --check` 返回 0；仅修改 OutputGate 头文件、`src/laserMapping.cpp` 和 OutputGate 测试。
- 修订版在 `run_if_enabled()` 入口增加 owner-thread 检查；非 owner 线程调用触发 sticky fault 并拒绝发布回调。新增测试覆盖跨线程发布拒绝，以及 fault 等待正在执行的发布回调退出。
- 用户 VM 使用独立 build/install/log 目录完成 `point_lio` 构建：`BUILD_RC=0`，耗时 3 分 28 秒；CMake 配置 `ENABLE_PROFILING=ON`、`PROFILING_CSV_CPU=-1`。
- 完整 CTest **4/4 PASS**：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`、`pointlio_output_gate_test`。随后 `pointlio_output_gate_test` 使用 `ctest --repeat until-fail:100` **100/100 PASS**，未观察到新增并发测试失败。
- 以上证据仅覆盖用户 x86_64 / Ubuntu 24.04 / ROS 2 Jazzy VM 上的独立编译与 ROS-independent 单元测试；不代表 ARM64/Jetson、真实 Livox、真实 ROS graph 六路输出零发布或真机安全验证。
- Gate 仍默认 Closed，生产代码没有 quality-gate 后的 open 调用；Point-LIO ROS estimator 输出因此继续保持 fail-closed。PCD 持久化仍为独立非 ROS side effect。未连接 Nav2、未发送运动命令。
- **下一步：**审查修订版六路 publisher gate 在真实 ROS 进程中的可观测性与零输出验证方案；在设计并加入隔离的 ROS graph 测试前，不宣称六路 ROS 输出已完成 E2E 验证，也不开放 gate。


## Point-LIO patch 0009：确保 Gate 关闭时 TF publisher endpoint 仍存在（2026-12-26 / v0.3.478）

- 对六路 ROS 输出的真实 ROS graph 验收设计进行代码审查时发现：旧修订版在 `publish_odometry()` 的 gated callback 内懒创建 `tf2_ros::TransformBroadcaster`。由于 OutputGate 默认 Closed，启动期间该 callback 永不执行，因此 `/tf` publisher endpoint 本身也不会创建；此时仅观察 `/tf` 无消息不能区分“被 Gate 拦截”与“publisher 不存在”。
- 已修订 patch 0009：在 `main()` 创建 `g_node` 后立即创建 `g_tf_broadcaster`，使 /tf publisher endpoint 在 Gate Closed 状态下也可发现；`sendTransform()` 仍只在 `run_if_enabled()` 的互斥保护 callback 内执行。移除 gated callback 中的懒初始化。
- 新 patch immutable pin：`64b5d84ebef95a6260ca56423b10a1d41c31c95e`；blob SHA：`19120a616d36e178fb87933661f1fab73ef88e1f`。prepare / build scripts 已同步新 pin，脚本 pin 数分别为 2 和 1；所有 10 个 unified-diff hunk 的声明行数已通过本地程序化核对。
- **未验证事项：**该新 pin 尚未在用户 VM 执行 `git apply --check`、应用、构建或 CTest；上一版 pin 的 4/4 CTest 与 100 次重复结果不能作为本版证据。必须在新的独立验证源码副本测试，不能覆盖已通过的 `point_lio_patch0009_verify` 或原 runtime。
- Gate 仍默认 Closed；未开放 estimator 输出、未连接 Nav2、未发送运动命令。
- 下一步：用户 fast-forward pull 后，在新的独立验证源码副本上执行 patch 0009 的 `git apply --check`，重点确认修改后的 Odometry/TF 与 main() hunk 能正确应用；通过后再独立构建和 CTest。


## Point-LIO patch 0009：TF endpoint 修订版构建与单元测试通过（2026-12-26 / v0.3.479）

- 用户在独立源码副本 `point_lio_patch0009_tf_endpoint_verify`（固定八补丁基线 `14050f8fafccae95bc46b462d18944d29524cb22`）上，对 patch 0009 immutable pin `64b5d84ebef95a6260ca56423b10a1d41c31c95e` 完成 `git apply --check --verbose`、实际 `git apply` 与 `git diff --check`，均返回 0。旧验证目录与原 runtime checkout 未覆盖。
- 源码复核确认 OutputGate 默认 `Closed`；生产 `laserMapping.cpp` 无 `open_after_quality_gate()` 调用；五处 `run_if_enabled()` 覆盖三类点云、Odometry+TF、Path 发布路径。TF broadcaster 在 `g_node` 创建后立即构造，`sendTransform()` 仍在 gate callback 内；这样 Gate Closed 时 /tf publisher endpoint 可发现但不发 TF 消息。
- 用户在全新构建目录 `pointlio_patch0009_tf_endpoint_build_ws_20261226` 完成 point_lio 构建：`BUILD_RC=0`，`ENABLE_PROFILING=ON`、`PROFILING_CSV_CPU=-1`。构建 stderr 只有 PCL/CMake policy 开发警告和 Boost bind 弃用提示，未阻断构建。
- 完整 CTest **4/4 PASS**：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`、`pointlio_output_gate_test`。`pointlio_output_gate_test` 随后 `ctest --repeat until-fail:100` **100/100 PASS**。
- 证据范围仅为用户 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 的独立构建与 ROS-independent 单元测试；不代表 ARM64/Jetson、真实 Livox、ROS graph endpoint/零消息 E2E、生产 reset backend 或真机安全已验证。Gate 继续默认 Closed；未连接 Nav2、未启用运动。
- 下一步：先从用户当前已构建的安装空间核实 Point-LIO 实际 executable、参数文件路径/名称，以及 Office1 bag 的可访问路径；据此编写可参数化的隔离 ROS Domain graph monitor，要求确认 Point-LIO 节点存活、六个输出 publisher endpoint 全部发现、输入 bag 数据确实送达，并在 replay 期间六类输出消息计数均为零。不得仅凭无输出消息而 PASS，也不得连接 Nav2 或启用运动。


## Point-LIO patch 0009：新增隔离 ROS graph fail-closed 监视器（2026-12-26 / v0.3.480）

- 根据用户 VM 的实际安装空间与源码检查，确认启动入口为 `ros2 launch point_lio mapping.launch.py config:=...`，可执行节点 `pointlio_mapping`，配置文件 `mid360_ros2.yaml`。Office1 bag 路径为 `~/workspace/robodog_pointlio_workspace/datasets/elevator_lio/Office1_ros2_jazzy_20261204/Office1`，sqlite3、94.118731717 秒、23,530 条消息：`/livox/lidar` 4,706 条 `livox_ros_driver2/msg/CustomMsg`，`/livox/imu` 18,824 条 `sensor_msgs/msg/Imu`。
- 源码确认 Point-LIO 对上述输入 topic 建立订阅；发布端点包括五个普通 publisher（`/Laser_map`、`/cloud_registered`、`/cloud_registered_body`、`/aft_mapped_to_init`、`/path`）和在 gate 默认 Closed 时仍可发现的 `/tf` TransformBroadcaster endpoint。mid360_ros2.yaml 的 LiDAR preprocess 参数为 lidar_type=1、scan_line=4、scan_rate=10、timestamp_unit=2；`publish.scan_bodyframe_pub_en=false` 不影响对应 publisher endpoint 的创建，但预期该通道不发布消息。
- 新增 `scripts/verify_pointlio_fail_closed_graph.py`：只读 ROS graph 监视器，等待 Point-LIO 节点、两条输入订阅、bag 输入 publisher 与六条输出 publisher endpoint；要求六条输出 publisher 均由 `/pointlio_mapping` 独占；订阅两路输入和六路输出，统计观察窗口内消息数。默认观察 105 秒，要求至少观察到 10 条 LiDAR 与 40 条 IMU 输入，同时六条 gated output 均为零，否则 FAIL。此监视器不发布 ROS 消息、不发送 Action/速度命令、不连接 Nav2。
- 代码与 TaskPlan 已提交到 `nav`：监视器初始提交 `62a79641f30a435ea1f0602d5a00c8814d8caf1d`，修正 node graph snapshot 后为 `e87b89940790f0d182d87ee2e64f2d4a8e0c7c26`；TaskPlan 本次提交随后更新。当前仅完成代码编写和静态逻辑审阅，**尚未在用户 VM 执行 py_compile、ROS graph 运行或 bag replay 验证**，不得标记 PASS。
- 验证必须使用独立 ROS Domain（建议 Domain 100，先确认无现存进程使用），只启动 Point-LIO 与 Office1 bag player；先启动监视器，再启动 bag replay，确保输入 publisher 可被发现。监视器需在同时 source ROS Jazzy、Point-LIO build install 与提供 `livox_ros_driver2` Python message type support 的工作区环境后运行。若 Python 无法导入 CustomMsg，先修正 overlay sourcing，不可将输入未观察到解释为 Gate PASS。
- 验收边界：此项仅验证当前 fail-closed gate 在 x86_64 VM ROS graph 中的 endpoint 可发现性与 replay 输入下零 ROS 输出；不证明 Point-LIO estimator 产生可信定位、不证明 reset backend/质量门控完成、不代表 ARM64/Orin、真实 MID-360 或真机安全。Gate 继续 Closed；不连接 Nav2、不开放输出、不启用运动。
- 下一步：用户安全快进拉取 `nav` 最新提交后，在 Domain 100 运行独立 Point-LIO + Office1 bag + graph monitor；回传完整日志后再分析 endpoint owner、输入计数和六路输出计数。


## Point-LIO patch 0009：修复 ROS graph monitor 初始化冲突（2026-12-26 / v0.3.481）

- 用户首次启动隔离 ROS graph monitor 时，Domain 100 初始节点列表为空；监视器在构造阶段失败，异常为 `AttributeError: property 'subscriptions' of 'FailClosedGraphMonitor' object has no setter`。根因是脚本把订阅句柄列表命名为 `self.subscriptions`，与 `rclpy.node.Node` 的只读属性冲突；因此本次没有进入 graph readiness 或消息观察阶段，不能据此评价六路输出门。
- 已将监视器句柄列表重命名为 `self._topic_subscriptions`，仅改变 Python 对象内部属性名，不改变 ROS topic、QoS、graph 条件或计数逻辑。修复提交：`1cedb6209a485cb0025344170ccd0e95815555ac`。
- 用户终端 1/2/3 均尝试 source `~/workspace/robodog_pointlio_workspace/install/setup.bash`，但该文件不存在。shell 未因 source 失败而停止；终端 2 仍启动 Point-LIO 并完成 IMU 初始化，终端 3 仍打开并播放 Office1 bag。由于该次进程环境未按预期显式 source，且监视器提前崩溃，不能将其视为有效 ROS graph E2E。既有检查曾确认 `livox_ros_driver2` 安装前缀位于 `~/workspace/pointlio_raii_runtime_20261223_P0A6Pi/install/livox_ros_driver2`，后续命令应 source runtime workspace 和独立 build install，不再 source 不存在的 robodog_pointlio_workspace/install/setup.bash；bag 数据路径仍位于 robodog_pointlio_workspace/datasets。
- 用户的 Point-LIO launch 文件确认参数名为 `config`，且节点名为 `pointlio_mapping`；使用 mid360_ros2.yaml 的启动参数形式正确。Point-LIO 日志显示已完成 IMU 初始化，但这不代表收到了本次 monitor 统计窗口内的有效输入，也不代表输出 gate 验收通过。
- **验证状态：**monitor 修复已提交，尚未由用户 VM 拉取或执行；patch 0009 六个输出 endpoint 的 graph 发现、输入消息计数和零输出计数仍全部未验证。Gate 继续 Closed，不连接 Nav2、不开放输出、不启用运动。
- 下一步：用户 fast-forward pull 至上述修复提交后，使用 ROS Jazzy + runtime install + build install 的明确环境，在 Domain 100 重新启动 monitor、Point-LIO 与 Office1 bag；先确认三个 source 路径均存在，再执行 graph 验收并回传完整输出。


## Point-LIO patch 0009：Office1 rosbag 驱动六路输出 fail-closed ROS graph E2E 通过（2026-12-26 / v0.3.482）

- 用户 VM 在独立 ROS Domain 100 完成有效的 Point-LIO + Office1 rosbag + graph monitor 运行。运行环境显式 source ROS Jazzy、Point-LIO runtime install（提供 `livox_ros_driver2` 类型支持）与 patch 0009 独立 build install；没有 source 不存在的 robodog data workspace install。
- 监视器成功发现节点 `/pointlio_mapping`；两路输入订阅 `/livox/lidar`、`/livox/imu` 和对应 rosbag publisher 均存在。六路输出 publisher endpoint 全部存在：`/Laser_map`、`/cloud_registered`、`/cloud_registered_body`、`/aft_mapped_to_init`、`/tf`、`/path`；每个输出 topic 的 publisher owner 均严格为 `['/pointlio_mapping']`。
- 监视窗口为 105.000 秒；输入消息计数：LiDAR 4,706、IMU 18,824。六路输出消息计数全部为 0。监视器报告 `PASS: Point-LIO graph endpoints exist; both inputs were observed; all six gated output topics remained silent.`，`MONITOR_RC=0`。rosbag player 正常打开 Office1 SQLite3 数据库并返回 `BAG_PLAY_RC=0`；Point-LIO 日志显示 IMU 初始化达到 100%。
- 因此，当前 patch 0009 的六个 gated ROS 输出在 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 中，已通过真实 ROS graph endpoint ownership + rosbag 输入计数 + 105 秒六路零消息观察的 E2E 验证。此前 monitor 的 `subscriptions` 属性冲突已修复；本次完整运行也验证修复后的 monitor 可实际执行。
- **证据边界：**这是固定 Point-LIO patch 0009 构建产物在 VM 上的 rosbag 驱动 fail-closed 图级验证；不是 ARM64/Jetson、真实 MID-360、Lite3 真机或安全认证证据。它不证明估计器输出质量、生产 ResetBackend、完整 epoch reset、质量门控后安全开放输出或故障恢复。生产 Gate 仍默认 Closed，当前代码没有 quality-gate 后的 open 调用；不得把该结果解释为 Point-LIO 已可提供导航定位，也不得连接 Nav2 或启用运动。
- 本轮未修改 Point-LIO patch 内容；仅记录用户实际验证结果。监视器修复提交为 `1cedb6209a485cb0025344170ccd0e95815555ac`，此前 TaskPlan 更新提交为 `a361fb7e96d0b44361e92a98b29a87f64a53dc49`。
- **下一步：**进入 Point-LIO production runtime integration 设计/实现：将 owner-thread runtime facade 真正实例化并绑定 estimator 主线程，随后设计完整 reset transaction 与输入 epoch fence；在 ResetBackend、freshness/quality gate 和安全恢复条件全部有测试证据之前，继续保持六路输出 fail-closed。

## Point-LIO patch 0010：将真实 ESEKF filter 绑定到 estimator owner-thread runtime facade（2026-12-26 / v0.3.483）

- 现有项目已有 ROS-independent `ResetCoordinator`、24D/30D 状态与协方差验证、typed initialization quality gate，以及 adapter 侧 `OwnerThreadResetBackend` 包装器；但这些对象尚未连接到 Point-LIO 进程内的真实 `kf_input` / `kf_output`。本轮继续推进 same-process integration，而不是重复实现协调器。
- 新增 Point-LIO project patch 0010，immutable pin：`00fe465a8b524b823c06befc063083074ce9afe7`；patch blob SHA：`21718109bc7ffa34534b51b819be1da3c7e9135e`；路径 `patches/point_lio/0010-Bind-live-filters-to-owner-thread-runtime-facade.patch`。
- Patch 0010 扩展 `OutputGate`，新增 `run_if_closed()`，在 gate transition/publication 共用 mutex 下执行 estimator mutation，保证并发 fault 等待已进入的 mutation 完成，并阻止 fault 完成后的后续 mutation。
- 新增 `PointLioRuntimeFacade`，由其 owner thread 访问实际 24D/30D ESEKF 的 `get_x()` / `get_P()`，经 canonical codec 形成 state/covariance snapshot；filter replacement 仅允许在 gate Closed 时执行，readback/替换失败会 sticky-fault gate。
- `laserMapping.cpp` 在 filter 模型和初始矩阵配置完成后，于 estimator main thread 构造 facade，并对当前 active 24D/30D filter 做启动快照；主循环检查 owner-thread 身份。旧 `flg_reset` 分支不再执行不完整的临时 state assignment + covariance-only reset，而是 fault-close 并拒绝继续，直到完整 ResetBackend 接入。
- 扩展 `pointlio_runtime_facade_test`：覆盖 24D/30D live filter snapshot/replacement/readback、Gate Enabled 时拒绝 replacement、foreign-thread snapshot 拒绝并使 gate 进入 Faulted。
- prepare 脚本新增从 clean nine-patch lock 安全升级到 ten-patch lock 的路径；build 脚本要求十补丁 pin 与十个 source commits。相关脚本提交：prepare `41fc3a573add69811bd44fffb20b0826f0418f66`；build `afd08f22c326b4f2eeaf7c764b21b4a7b9c1c79c`。runtime facade contract 同步提交：`11ff532a626d0f98fa030d87fb318fa5b47ce1b2`。
- **当前验证状态：**patch 0010 的 unified-diff hunk old/new 行数已程序化核对；尚未在用户 VM 对九补丁源码执行 `git apply --check`、应用、编译或 CTest。不得将 patch 编写/静态 hunk 检查记为应用或构建 PASS。
- **安全边界：**本 patch 不实现 ResetBackend、输入 epoch/session generation fence、完整 queues/IMU/map/time-context 清理、freshness/clock mapping 或质量门控证据收集；也不引入 covariance production profile。启动 snapshot 读取现有 Point-LIO filter 初始化状态，不等于批准 upstream `P_init` / `P_init_output`。六路 ROS output gate 继续默认 Closed，无 production open call；不连接 Nav2、不启用运动。
- **下一步：**用户 fast-forward pull 后，在 clean nine-patch Point-LIO checkout 上运行 prepare 脚本升级到 patch 0010，再在隔离 build workspace 编译并运行完整 CTest；回传 apply/build/test 输出后再修复或推进下一阶段。



## Point-LIO prepare 脚本：恢复 patch 0001 后的 HTTP 中断（2026-12-26 / v0.3.484）

- 用户在全新工作区 `pointlio_patch0010_clean_20261226` 中运行 prepare 脚本时，clone 与 Intel patch 0001 成功；下载 patch 0002 遇到 HTTP 503，脚本以状态码 22 中止。随后只读检查确认源码 HEAD 为 `d956f37b254f46da3014c1dc4aeff51d7cd186cf`（patch 0001），相对 upstream 提交数为 1，工作树干净、没有进行中的 rebase/am 状态，patch lock 不存在。
- 已在 `nav` 更新 `scripts/prepare_point_lio_intel_ros2.sh`，提交 `06d49e6a7e56910502e2ab826f3aa46cb52a29e8`。新增严格限定的 patch-0001 恢复路径：必须同时匹配精确 HEAD、提交数 1、预期提交 subject 和 clean worktree；否则拒绝修改。恢复时先下载 Intel patch 0002/0003 与项目 patch 0004–0009 的全部文件，再开始应用，避免下载阶段的临时 HTTP 故障将源码留在新的半完成提交位置；下载统一启用 curl 重试（最多 5 次、retry-all-errors、2 秒间隔）。完成后验证 clean worktree 与九个提交，再写入九补丁 lock。
- 脚本其余下载调用也统一增加上述 curl retry 参数。现有九补丁到十补丁升级逻辑与 patch 0010 immutable pin 未改变。
- **验证状态：**本次仅完成脚本逻辑修改与 GitHub 提交；尚未在用户 VM 拉取或执行新脚本，未验证恢复、下载、patch apply、build 或 CTest。恢复分支目前有意只接受本次实际观测到的精确 patch-0001 中断点，不会猜测或自动接管其他未知/部分提交状态。
- **下一步：**用户 fast-forward pull 后，在现有 clean patch-0001 工作区先运行更新后的 prepare 脚本一次；预期它下载并应用 patch 0002–0009、写入九补丁 lock。完成后再运行第二次以按既有流程升级 patch 0010。若第一轮失败，回传完整输出与只读 Git 状态，不手工 reset、clean 或重建目录。
- 安全边界保持不变：Point-LIO ROS output gate 默认 Closed；不连接 Nav2、不开放输出、不启用机器人运动。


## Point-LIO prepare 恢复分支顺序修正（2026-12-26 / v0.3.485）

- 用户拉取 prepare 恢复逻辑后再次执行，脚本仍以状态码 4 退出：原始 upstream HEAD guard 位于新增 patch-0001 recovery block 之前，导致恢复分支不可达。用户输出确认脚本在检查到 HEAD `d956f37b254f46da3014c1dc4aeff51d7cd186cf` 后提前退出；未开始下载或应用补丁。
- 已修复 `scripts/prepare_point_lio_intel_ros2.sh` 并提交 `7228b4c32f828faeb2cf7672568e486e24c2b4bf`：先解析 HEAD 并检查工作树干净，再优先匹配严格限定的 patch-0001 恢复状态；只有恢复分支不匹配时才执行 pristine upstream HEAD 检查。恢复条件仍要求精确 HEAD、upstream..HEAD 提交数为 1、预期 commit subject，且无 dirty files。另修正恢复分支 lock 写入的 printf 换行格式。
- 上一版提交 `06d49e6a7e56910502e2ab826f3aa46cb52a29e8` 的恢复分支由于顺序错误不可达；不将其视为成功修复。
- **验证状态：**本次完成脚本静态编辑并提交；尚未由用户 VM 拉取、执行或验证恢复路径。尚无 patch 0002–0009 下载/apply、九补丁 lock、patch 0010 apply、build 或 CTest 新证据。
- **下一步：**用户只需 fast-forward pull 至最新 `nav`，在原有干净 patch-0001 工作区再次运行 prepare 一次；不要 reset、clean、删除或重建目录。回传完整输出后核验提交链和 lock。任何下载/应用错误均先读取 Git 状态再决定恢复方式。
- 安全边界不变：Point-LIO ROS outputs 默认 Closed；不连接 Nav2、不开放输出、不启用机器人运动。


- 后续静态复核发现恢复分支 lock 写入格式仍含双反斜杠，可能把字面量 `\n` 写入 lock 而非换行；已进一步修正为标准 `printf '%s\\n'` 格式，提交 `040f27108d0b30c74653387242fed123af48c98b`。这仍属于未在 VM 执行的脚本修正。


## Point-LIO patch 0010：按九补丁实际源码修正应用上下文（2026-12-26 / v0.3.486）

- 用户在独立 clean checkout `pointlio_patch0010_clean_20261226` 上确认九补丁基线为 HEAD `900b63ded371c8de2e001e3bce54a5b97b8dcfc6`、相对 upstream 提交数为 9、工作树干净；先前 patch 0010 的 `git apply --check` 未修改该工作树，但报告 OutputGate 与 `laserMapping.cpp` 主循环 hunk 不匹配。
- 对照用户提供的实际源码上下文，定位 OutputGate hunk 把空白行错误编码为含空格的上下文；主循环 hunk 仍采用旧版 `while` / 左花括号换行布局，reset hunk 也未按当前主循环中 `if (...)` 与花括号同行的格式定位。
- 已修订 patch 0010：OutputGate hunk 不再依赖有歧义的空白上下文；主循环 owner-thread 检查改为匹配当前 `while (rclcpp::ok()) {`；reset 拒绝逻辑改为匹配当前 `executor->spin_some()`、`sync_packages(Measures)` 与 reset block 的实际结构。新 immutable pin：`8b64bb7916f225189ccec32eb3996882ff1f2b89`；patch blob SHA：`14f2bdf14c0bfb0c21202ac2029ec330dba7718b`。
- prepare 脚本 `scripts/prepare_point_lio_intel_ros2.sh` 与 build guard `scripts/build_point_lio_jazzy.sh` 已同步 patch 0010 pin；提交分别为 `49409a4b0a3ac4feebe7c23126fa3cebcb05433a` 与 `fb5f502304ab97ef36ef038a61ea2590ab5a403a`。
- **验证状态：**以上仅为按用户九补丁源码上下文进行的 patch 文本修订与 GitHub 文件提交；尚未在用户 VM 执行新 pin 的 `git apply --check`、实际 apply、prepare upgrade、编译或 CTest。此前失败的旧 pin `00fe465a...` 不可继续使用；新 pin 也尚不能标记为可应用。
- 用户对 pin `e258cc2d...` 的只读 `git apply --check --verbose` 报 `corrupt patch at line 228`；逐 hunk 计数发现主循环 reset hunk 声明新增 12 行、实际 13 行，测试文件末尾 hunk 声明旧上下文 7 行、实际 8 行。已修正为 `@@ -685,22 +691,13 @@` 与 `@@ -116,8 +171,15 @@`。新 immutable pin：`8b64bb7916f225189ccec32eb3996882ff1f2b89`；blob SHA：`14f2bdf14c0bfb0c21202ac2029ec330dba7718b`。prepare/build guard 脚本 pin 同步提交分别为 `49409a4b0a3ac4feebe7c23126fa3cebcb05433a`、`fb5f502304ab97ef36ef038a61ea2590ab5a403a`。仍须由用户 VM 验证新 pin 的 diff 语法和 apply context。
- **下一步：**用户 fast-forward pull 最新 `nav` 后，仅下载新 pin 并在现有 clean nine-patch checkout 执行 `git apply --check --verbose`。只有所有 hunk 通过后，才运行 prepare 脚本升级；不得 reset、clean、重建或覆盖该目录。继续保持 Point-LIO ROS output gate 默认 Closed，不连接 Nav2、不开放输出、不启用运动。


## Point-LIO patch 0010：修正 OutputGate 与 facade test 的真实空白上下文（2026-12-26 / v0.3.487）

- 用户提供 clean nine-patch checkout 的精确行号后，确认 `output_gate.hpp` 在 `run_if_enabled()` 与 `fault()` 之间有一个空行；旧 patch hunk 未将该空行列为上下文，导致 Git 错误地要求两函数相邻。已将 hunk 锚定到第 89 行闭合括号及其后的真实空行，明确保留空行后再插入 `run_if_closed()`。
- `pointlio_runtime_facade_test.cpp` 的原始 `main()` 从第 112 行开始 foreign-thread 检查；旧 hunk 错误地从第 116 行开始，并包含一条源文件中不存在的“单空格删除行”。现已将 hunk 改为 `@@ -112,7 +167,15 @@`，移除伪删除行，保留文件原有 `cout/return/}` 结尾。
- 修订后的 patch 0010 immutable pin：6b311eff6336655ea03de43d6bbcc0b4dcda1d81；blob SHA：`30b3cc10299cac70d782e5b8b3c8d2d06a037fce`。全部 unified-diff hunk old/new 行数程序化核对通过。prepare/build 脚本已同步新 pin。
- **验证状态：**尚未在用户 VM 对新 pin 执行 `git apply --check`；也未应用、编译或运行 CTest。用户 clean nine-patch checkout 仍保持 HEAD `900b63ded371c8de2e001e3bce54a5b97b8dcfc6`、9 个补丁提交、工作树干净；本轮没有要求其执行任何写操作。
- **下一步：**用户 fast-forward pull 最新 `nav` 后下载新 immutable patch，核对 blob SHA 并在原 clean nine-patch checkout 只运行 `git apply --check --verbose`。只有全部 hunk 通过后才运行 prepare upgrade。
- 安全边界不变：Point-LIO ROS output gate 默认 Closed；不连接 Nav2、不开放输出、不启用机器人运动。


## Point-LIO patch 0010：用户 VM 独立构建、单元测试与 fail-closed E2E 验证通过（2026-12-26 / v0.3.488）

- 用户在独立 clean checkout `~/workspace/pointlio_patch0010_clean_20261226/src/point_lio` 上完成十补丁应用；源码 HEAD 为 `8c847eb90a8be54119a70bcca0ac58ce83ae1dde`，相对固定 upstream `97b0042e397ec71c327966abebff9b4b7e2c154a` 共 10 个补丁提交，工作树 clean，`git diff --check` 无输出。Patch 0010 immutable pin 为 `6b311eff6336655ea03de43d6bbcc0b4dcda1d81`，patch blob SHA `30b3cc10299cac70d782e5b8b3c8d2d06a037fce`。
- 在隔离 workspace `~/workspace/pointlio_patch0010_build_ws_20261226` 中，用户执行 `colcon build --base-paths "$SRC" --build-base "$VERIFY_WS/build" --install-base "$VERIFY_WS/install" --packages-select point_lio --parallel-workers 2 --cmake-args -DBUILD_TESTING=ON -DENABLE_PROFILING=ON -DPROFILING_CSV_CPU=-1`，`BUILD_RC=0`。安装树包含 `pointlio_mapping`、`mapping.launch.py` 和 `mid360_ros2.yaml`；运行环境能导入 `livox_ros_driver2.msg.CustomMsg`。CMake install rule 的一次 `rg` 检查因正则转义错误未执行成功，但安装清单已直接确认 launch/config 安装完整。
- 独立 CTest 注册 4 项：`pointlio_state_layout_test`、`pointlio_lidar_frame_test`、`pointlio_runtime_facade_test`、`pointlio_output_gate_test`；用户执行 `ctest --test-dir "$VERIFY_WS/build/point_lio" --output-on-failure` 得 **4/4 passed，0 failed**。详细输出覆盖 24D/30D ESEKF 状态/协方差读回、LiDAR frame metadata/scan counter、owner-thread filter replace/readback、output gate transitions/six-channel suppression/concurrency。用户另执行的 `colcon test-result` 显示 0 tests，是因为本轮直接运行 CTest 而非 `colcon test`，不代表失败或替代上述 CTest 结果。
- 首次 ROS graph E2E 尝试被识别为隔离污染：启动前发现 Domain 100 存在来自 Patch0009 build workspace 的旧 `pointlio_mapping` 进程（PID 642682），故该次 monitor PASS 不计入 Patch0010 证据。用户随后停止该实例与 launch，复查确认 Point-LIO 相关进程为空、Domain 100 节点列表为空，Patch0010 executable realpath 指向独立 Patch0010 build install。
- 在清空的 Domain 100 中重新执行 Patch0010 + Office1 bag + graph monitor：监视器发现 `/pointlio_mapping`、两路输入订阅及 rosbag publisher；六路输出 publisher endpoint 均存在，且每个 owner 严格为 `['/pointlio_mapping']`。105 秒观察期间输入计数为 LiDAR 4,668、IMU 18,673；六路输出 `/Laser_map`、`/cloud_registered`、`/cloud_registered_body`、`/aft_mapped_to_init`、`/tf`、`/path` 消息数全部为 0。监视器报告 PASS、`MONITOR_RC=0`；bag player `BAG_PLAY_RC=0`；Patch0010 launch 日志显示 IMU 初始化达到 100%。输入计数略少于 bag 总量（4,706 / 18,824），但远高于监视器最低阈值（LiDAR 10、IMU 40），满足脚本验收条件。
- **结论：**Patch 0010 已在用户 x86_64 Ubuntu 24.04 / ROS 2 Jazzy VM 完成 clean ten-patch source、独立 build/install、4 项 CTest 与隔离 rosbag-driven fail-closed ROS graph E2E 验证。证据仅支持该 VM 软件环境下真实 Point-LIO 节点接收 Office1 输入且六路 gated ROS output 在 105 秒内保持静默；不证明 estimator localization quality、完整 ResetBackend/epoch reset、freshness/quality-gate 后恢复开放、ARM64/Jetson、真实 MID-360、Lite3 或真机安全。
- **安全边界与下一步：**Output Gate 继续默认 Closed，无 production open call；旧 `flg_reset` 仍采取 fault-close/拒绝继续，不能视为完整 reset。ResetBackend、输入 epoch/session generation fence、IMU/queue/map/time-context 全量清理、freshness/clock mapping、质量门控证据和安全恢复流程仍未完成。不得连接 Nav2、开放 Point-LIO 输出或启用机器人运动。下一阶段应围绕完整 same-process reset transaction 与 epoch fencing 设计/实现及故障注入测试推进，不重复低价值 VM-only DDS/kernel 排查。


## Point-LIO ResetBackend：将 filter reset 收敛为原子 state+covariance 操作并增加物理 sticky fault（2026-12-26 / v0.3.489）

- Patch0010 的用户 VM 验证已在 v0.3.488 记录。继续审查 same-process reset seam 时发现接口不一致：Point-LIO `PointLioRuntimeFacade::replace_input_filter/replace_output_filter` 在一个 owner-thread、OutputGate Closed 临界区内同时替换 live ESEKF state 与 covariance 并立即 readback；而 ROS-independent `ResetBackend` 原先暴露两个独立的 `reset_filter_state()` / `reset_covariance()` 调用，迫使具体适配层暴露不必要的中间状态。
- 已在 `nav` 将 `ResetBackend` 改为单一 `reset_filter(mode, state, covariance)` 操作；`ResetCoordinator::reset()` 顺序调整为物理关输出 → 原子 filter replacement → context reset → 非零 post-clear barrier → readback。OwnerThreadResetBackend 同步改为对该完整操作执行 owner-thread affinity guard。
- 新增 `ResetBackend::fault_outputs() noexcept`，要求具体 backend 将物理 OutputGate 置为 sticky Faulted，且可由 fault-reporting thread 安全调用。Coordinator 在 close 失败、candidate admission 失败、filter/context/barrier/readback 任一失败、或质量门控后 output enable 失败时调用此操作；owner-thread wrapper 特意无条件转发该安全故障动作，避免线程亲和性错误阻止 fail-closed。
- 更新 fake backend 与测试：filter state/covariance 被建模为一个完整操作；覆盖 output-close 失败不触碰 estimator、filter/context/readback 阶段失败使 coordinator 和物理 gate 均 Faulted、partial context cleanup 后跳过 readback、output-open 失败 sticky fault，以及 foreign-thread fault forwarding。相关文件提交：
  - `reset_coordinator.hpp`: `22a085f83d2d6a68c03cd13e47ecae03a14b17ed`
  - `owner_thread_reset_backend.hpp`: `2173d10db64f673f4523a3244973fd500c601acb`
  - `reset_coordinator.cpp`: `31b978306db015442d14c5cba091d07053e65fc9`
  - `test_reset_coordinator.cpp`: `9dab35ad4991490030f19d50840f2fb018d73d6c`
  - `test_owner_thread_backend.cpp`: `a43d1ab194a8fccab8d32907b9e70b789c6cd892`
- 同步更新 `docs/localization/point_lio_runtime_facade_contract.md`，记录 Patch0010 VM 证据和新的 backend contract，文档提交 `294a00ddfe89041c0b40bc9f2162f6fd3a2aa791`。
- **验证状态：**以上 core API/实现/测试及文档变更已提交至 `nav`，但尚未在用户 VM 编译或运行 CTest；GitHub Actions push run 尚未返回可用结果。不得将该接口重构标记为 build/test PASS。Point-LIO 具体 ResetBackend 仍未实现，`fault_outputs()` 尚未接到真实 `OutputGate::fault()`。
- **下一步：**用户 fast-forward pull 后，先仅构建并测试 `robodog_localization_core`，确认 API 重构通过；再依据真实 Patch0010 clean source 编写 Point-LIO concrete backend。具体 backend 必须在 owner thread 上将 `reset_filter` 映射到 live facade 的 combined replacement，将 `fault_outputs` 映射到 sticky gate fault，并在 context reset 中完成 inactive filter invalidation 和完整 epoch context cleanup。之后再实现 generation/session-tagged ingress 与 source measurement-clock → host CLOCK_MONOTONIC mapping；不得以 callback receive time 代替 measurement-time fence。
- 安全边界：OutputGate 默认 Closed；没有 production covariance prior、完整 reset backend、可信 freshness/clock mapping 或经过验证的初始化质量证据。不得开放 Point-LIO outputs、接入 Nav2 或启用机器狗运动。


## ResetBackend 接口重构首轮 VM 编译发现遗漏 fake backend，已修复（2026-12-26 / v0.3.490）

- 用户 fast-forward pull 成功，VM 当前 HEAD 为 `b0a0157bf`，分支 `nav`。本地仅保留既有 `log/latest_build`、`log/latest_list`、`log/latest_test`、`log/latest_test-result` 修改；未被覆盖。
- 用户执行 `colcon build --packages-select robodog_localization_core --cmake-args -DROBODOG_LOCALIZATION_BUILD_TESTS=ON` 时失败（BUILD_RC=2）。编译器指出 `test_covariance_psd.cpp` 内的 `AcceptingBackend` 仍实现旧的 `reset_filter_state()` / `reset_covariance()`，且未实现新纯虚接口 `fault_outputs()` / `reset_filter()`。这是 API 变更后漏改一个 test fake，不是 production coordinator 编译错误；但当前 core build 尚未通过。
- 用户随后运行的 3 项 CTest 显示 3/3 Passed，但这是失败 build 之前已有的旧测试二进制，**不能作为新接口版本的验证证据**，必须在修复后成功重建再运行。
- 已提交修复 `src/robodog_localization_core/test/test_covariance_psd.cpp`：AcceptingBackend 改为实现原子 `reset_filter(mode,state,covariance)`，并实现 `fault_outputs() noexcept`。提交：`b8d348d7ce5ff9f7cad1ef981ae38474fc403592`。
- 下一步：用户 `git pull --ff-only origin nav`，确认 HEAD 包含 `b8d348d7c`；重新执行 core build。只有 BUILD_RC=0 后，才执行 CTest 并将结果作为当前代码证据。colcon 的 merged-underlay override warning 是工作区 overlay 提醒；本次真正失败原因是 test fake 未实现纯虚方法。
- 不应在当前 build 未通过时开始 Point-LIO concrete backend；先完成 core contract 编译与测试闭环。


## Point-LIO Patch0010 reset-context 审计补充：IVox、executor 与 ingress queue（2026-12-26 / v0.3.491）

- 用户将完整源码检查输出上传至 `log/log173.txt`；已从 `nav` 分支读取并审阅。检查基于固定十补丁 clean source `8c847eb90a8be54119a70bcca0ac58ce83ae1dde`，不是运行时 reset 验证。
- IVox `IVox` 类只有 `AddPoints` / nearest-neighbour / statistics 等接口，没有 public `Clear()` 或 `Reset()`；内部保存 `grids_map_` 与 `grids_cache_`。实例在 `laserMapping.cpp` 启动时创建，后续持续添加地图点。若未来实现进程内 reset，理论上可在 estimator owner thread、完全停止旧实例访问后重建/替换整个 IVox 实例；不能在并发查询/插入期间替换，也不能只重置 ESEKF。
- 当前 ROS executor 虽实例化为 `MultiThreadedExecutor`，源码中仅发现主循环调用 `executor->spin_some()`，未发现 `spin()` 或第二个 spin 入口；主循环随后调用 `sync_packages()` 和 estimator。该结构说明当前源码预期由主循环驱动 callback dispatch，但不能将 executor 类型或单一调用点当作已建立的 reset 并发屏障。后续实现必须明确并强制 callback/estimator/reset 的线程所有权及 quiescence。
- `li_initialization.cpp` 中 `mtx_buffer`、`m_time`、`sig_buffer` 有声明/定义，但本轮全源码检索未发现相应 lock/wait 使用。LiDAR/IMU callbacks 直接修改 `lidar_buffer`、`imu_deque`、时间戳和 `con_frame` 累积状态；`sync_packages()` 同样直接读取/弹出队列。当前设计依赖串行调度，未提供可用于 reset transaction 的实际 queue mutex/barrier。
- LiDAR/IMU timestamp rollback 分支仅输出诊断并 return；没有执行所打印信息暗示的 buffer/deque clear。不能把时间戳回退视为队列清空、epoch 切换或恢复条件。
- `flg_reset` 在当前源码检索范围内只有 `false` 初始化及读取，没有找到置位写入；当前旧 reset branch 因而没有已知可触发的源码内 producer。该分支继续保持 fault-close/拒绝处理，不得当作完整 reset 入口。
- **设计结论不变：**目前没有安全的 same-process full-reset implementation。除 live 24D/30D filter state+covariance 外，仍须覆盖 IVox/map staging、`p_imu` / `p_pre`、IMU/LiDAR queues 与 last/next samples、MeasureGroup、con_frame、时间游标、estimator scratch/history，以及可信 source epoch/session boundary。若无法从上游提供可验证的 stream/session identity 或可靠 measurement-clock fence，恢复策略必须保持 Faulted/Closed 并采用受控进程重启与外部传感器会话重新建立；callback receive time 或 reset 后消息计数不能证明样本属于新 epoch。
- **验证边界：**本轮仅完成静态源码审计；没有修改 Point-LIO 源码、没有新增 patch 0011、没有运行新测试。Patch0010 的既有 VM build、4/4 CTest 与两次 fail-closed E2E 证据仍仅支持原先记录的范围，不证明 reset/recovery。
- **下一步：**先完成 ingress source-session / measurement-clock contract 的可行性审查，并明确“可安全 in-process reset”与“必须 restart-only recovery”的分界；在此之前不实现或开放 Point-LIO reset backend，不引入 covariance prior，不连接 Nav2，不开放六路输出或启用机器人运动。


## Point-LIO Patch0010 reset-context 审计补充：IVox 生命周期与传感器消息证据边界（2026-12-26 / v0.3.492）

- 用户将完整检查输出上传至 `log/log174.txt`；已读取并核对。审计基于固定十补丁源码 checkout 与对应 Livox ROS 2 driver 源码。
- IVox 类公开接口包含点插入、最近邻查询、点数/网格数及统计查询，没有 public `Clear()` / `Reset()`。其内部由 `grids_map_`（key 到链表迭代器）和私有 `grids_cache_`（链表节点及点存储）共同维护；节点查询结果还暂存指向 IVox 节点的指针。因此，不允许仅清空公开的 `grids_map_` 或在查询/插入并发期间替换对象。未来若确需 in-process reset，应先由 owner thread 停止所有旧实例访问、清除 estimator 中的关联查询缓存，再整体重建/替换 IVox，并以故障注入验证无旧引用存活。该方案尚未实现或验证。
- Livox driver 源码确认 CustomMsg 的 `timebase` 从 packet base time 生成，`header.stamp` 由该 timestamp 构造，`lidar_id` 取驱动内部 lidar handle。它们可用于 measurement-time 和设备标识检查，但当前日志没有打印生成消息的完整 IDL/结构定义，也没有给出跨驱动重启时 handle、timebase 的唯一性/回绕/复位语义。因此，**不能据本次输出断言消息类型绝对没有额外字段，也不能把 timebase 或 lidar_id 当作已证明的 session generation**。还需补齐 CustomMsg IDL、Livox SDK packet timestamp 语义、MID-360 重启/掉电后时钟行为，以及 driver reconnect 生命周期的证据。
- 本轮生成消息定义的检查只定位到生成头文件路径，没有实际打印其完整字段；executor 语义检查命令因 rg 正则解析错误而未执行成功。当前只能确认 Point-LIO 源码中的订阅使用默认 callback group，主循环存在一个 `executor->spin_some()` 调用点；尚未从 ROS 2 Jazzy rclcpp 实现核实 MultiThreadedExecutor::spin_some 的执行线程/并发语义。后续应修正检查命令并基于安装的 Jazzy 源码/头文件或官方实现确认，不把当前观察误写成严格 callback 串行保证。
- **架构结论：**Patch0010 当前不具备安全的 same-process full-reset 证据。继续保持输出 gate sticky Faulted/Closed；不得添加生产 reset backend、不得开放六路输出、不得连接 Nav2 或启用运动。优先完成 ingress contract：明确 LiDAR 与 IMU 各自可验证的 source session identity、measurement clock epoch、重连/设备重启语义，以及 host monotonic 映射和 DDS backlog 隔离机制。若传感器/驱动链不能提供可验证的跨重启边界，则正式采用 restart-only recovery：故障后保持输出关闭，受控停止 Point-LIO 进程，重新建立传感器/driver 会话，再启动新 Point-LIO 进程；启动后仍须通过独立 freshness 与 estimator quality gate 才能考虑输出开放。
- **验证边界：**本轮为静态源码/驱动检查；没有修改 Point-LIO 源码、没有新增 Patch0011、没有 VM build/CTest/E2E 新证据。log174 中 executor grep 命令失败、消息完整 IDL 未打印，作为待补证项保留。
- **下一步：**只读补齐 Livox CustomMsg IDL 与 SDK timestamp/session 语义、IMU message 来源/时钟语义，并修正 rclcpp executor 检查；再形成 restart-only recovery 状态机与外部 supervisor/driver 重连契约。没有可靠 session fence 前，不实现 in-process reset 或 quality-gate open。



## Point-LIO ingress 审计补充：Livox SDK 会话候选字段与 Jazzy spin_some 语义（2026-12-26 / v0.3.493）

- 已直接读取 Livox ROS 2 driver2 的 msg/CustomMsg.msg 与 msg/CustomPoint.msg。CustomMsg 字段为 header、uint64 timebase、uint32 point_num、uint8 lidar_id、3 字节 reserved 与 points；CustomPoint 包含 offset_time、XYZ、reflectivity、tag、line。ROS 2 消息定义没有 source session/generation 字段，也没有 ROS 1 的 header.seq（driver 中静态消息序号只在 BUILDING_ROS1 分支编译）。
- driver src/lddc.cpp 的 InitCustomMsg() 将 StoragePacket::base_time 同时写入 timebase 与 ROS header.stamp；lidar_id 写入 SDK/driver 的内部 lidar handle。因此这两个字段是测量时间和运行期设备句柄，不是已证明的跨驱动重启 session ID。ROS 2 sensor_msgs/Imu 输出的 header stamp 则取自 ImuData::time_stamp；消息本身没有 device session 或源序号字段。
- Livox SDK2 LivoxLidarEthernetPacket 原始结构包含 time_type、udp_cnt、frame_cnt、8 字节 timestamp；这些可用于进一步研究 packet clock 与短期序列连续性，但目前没有从所查 SDK 头文件获得时间戳在 MID-360 掉电/重启/重新同步后的完整 epoch、回绕和持久性保证。不得将 UDP/frame 计数器当作跨重启唯一标识。
- SDK2 的 DirectLidarStateInfo 确实包含 powerup_cnt（参数键 0x8008）；SDK API 提供 QueryLivoxLidarInternalInfo()，响应结构可携带设备内部信息。它是值得继续验证的候选设备启动代次证据，但 SDK 头文件未定义其单调性、掉电持久性、回绕/复位规则；当前 livox_ros_driver2 的 CustomMsg/IMU 输出也没有携带该字段。必须向 MID-360 具体型号的官方协议/固件文档或实机实验确认后，才能考虑由 supervisor 查询并纳入外部 session envelope。不能把字段存在等同于已验证的 epoch token。
- driver2 ROS 2 节点在 DriverNode 中启动独立的 point-cloud 与 IMU polling threads；SDK DataHandler 接收原始数据后分发 point/IMU callbacks。该驱动自身是多线程数据路径，因此未来 restart-only supervisor 必须确认 SDK/driver 进程真正停止、socket/queue 清空及新设备会话完成，而不能只观察 ROS topic 暂停或 callback 计数。
- 已读取 ROS 2 Jazzy rclcpp 官方分支实现：MultiThreadedExecutor::spin() 才会创建 number_of_threads_ - 1 个工作线程并由当前线程参与执行；继承的 Executor::spin_some() 则调用 spin_some_impl()，在单次调用线程中循环 get_next_ready_executable() / execute_any_executable()，不创建线程池。Point-LIO 当前唯一主循环调用点若确实是唯一 spin 入口，则该次 callback dispatch 在调用线程中逐个执行；但仍需源码/运行时排除其他 executor 或其他线程调用该节点 callback 的可能。不要仅凭类名 MultiThreadedExecutor 推断当前 spin_some 会并行执行。
- 当前结论：没有发现可直接从现有 ROS ingress 获得的、已证明跨重启唯一的 source session token。powerup_cnt 是新的候选研究方向，但语义与型号支持仍未证实，且需要 driver/supervisor 侧带出；因此现阶段仍不允许 same-process reset。默认输出继续 Faulted/Closed；不实现 production reset backend、不开放六路输出、不连接 Nav2、不启用运动。
- 下一步：只读核对 MID-360 官方协议/SDK 对 powerup_cnt、设备序列号、packet time_type/timestamp 的定义和重启语义；核对 Point-LIO 的 IMU 订阅类型/话题及其实际来源；然后定义 supervisor 的 restart-only lifecycle：关闭输出并保持 sticky fault → 停止 Point-LIO 与 Livox driver/SDK → 确认旧进程、socket/队列和 DDS reader/writer 全部消失 → 重新建立传感器会话并取得可验证设备身份/启动代次 → 启动新 Point-LIO → 经过独立输入 freshness、时钟一致性和 estimator quality gate。若设备启动代次无法被可信验证，则每次重启后仍需采用保守的人工/外部确认流程，不能自动开放输出。
- 验证边界：本轮为官方源码/头文件静态审计与 ROS 2 Jazzy 实现核对；没有修改 Point-LIO 源码、没有新增 Patch0011、没有 VM build/CTest/E2E 新证据。SDK 字段存在不等于硬件语义已验证；当前所有安全 Gate 保持关闭。


## MID-360 官方协议核对：powerup_cnt 与 measurement clock epoch（2026-12-26 / v0.3.494）

- 已读取 Livox 官方 MID-360 Communication Protocol 当前文档。协议明确将设备参数 0x8008 定义为 uint32 powerup_cnt，语义为“Count of LiDAR powerup”；设备序列号 SN 位于 0x8000，也可从设备发现响应取得。协议提供 0x0101 Parameter Inquire 查询流程，SDK2 对应提供 QueryLivoxLidarInternalInfo() API。由此，设备身份 + powerup_cnt 是比 ROS CustomMsg 的 lidar_id/timebase 更强的候选设备会话标识。
- **仍未把 powerup_cnt 认定为已验证安全 epoch token：**文档没有说明计数器在掉电/固件重启/恢复出厂后的持久性、递增时点、回绕行为、复位条件或异常情况下的一致性；也没有说明查询结果如何与正在发布的某条 ROS sample 原子绑定。未来需向 Livox 确认并在 MID-360 实机验证这些语义。不能仅因字段名和定义而自动开放输出。
- 官方协议对 packet clock 给出了明确语义：time_type 0 表示无同步源，timestamp 是 LiDAR 上电后的时间；1 表示 gPTP/PTP master clock；2 表示 GPS 时间。设备状态参数 time_sync_type 对应无同步/PTP/GPS，且可查询 last_sync_time、time_offset。由此可设计候选 clock contract：每条数据流需绑定设备 SN、powerup_cnt、time_type；若使用 PTP/GPS，还需检查同步状态/最近同步时刻/offset 与主机 monotonic 映射是否稳定。PTP/GPS timestamp 本身不会自动标识 LiDAR reboot session，仍须由设备会话身份区分。
- 官方协议确认 udp_cnt 每个 UDP 点云包递增，但在每个点云 frame 开始时清零；frame_cnt 对 non-repetitive scan 无效。因此二者最多辅助同一帧/短时 packet gap 诊断，不可充当跨帧或跨重启 generation。CustomMsg 没有暴露 time_type、udp_cnt、frame_cnt、SN 或 powerup_cnt；driver 当前把 packet base_time 写到 timebase/header.stamp，把内部 handle 写到 lidar_id。若后续采用候选 session contract，需要 driver-side metadata wrapper/side channel，并确保 metadata 查询与该 driver instance、设备 SN、数据队列生命周期绑定。
- Point-LIO upstream 参数默认订阅 /livox/lidar 与 /livox/imu；IMU 输入是 sensor_msgs/Imu（ROS 2 版本为对应 msg 类型），其 header stamp 来自 Livox IMU packet timestamp，但标准消息没有 SN、powerup_cnt、time_type、packet sequence 或 source session 字段。两路 ROS topic 的接收计数与接收时刻不能单独证明同一设备 epoch。
- **架构决策仍保持保守：**目前没有可直接从现有 ROS topics 验证的新旧会话 token。建议后续先做独立的 Livox session supervisor/driver envelope 设计，不改 Point-LIO estimator；先验证 SN + powerup_cnt + time_type + packet timestamp 的端到端关联、驱动停止后 socket/DDS backlog 排空，以及 IMU/LiDAR 同源会话一致性。只有这些证据和 estimator freshness/quality gate 全部建立后，才重新评估是否支持 same-process reset；否则采用 restart-only recovery 并保持 sticky Faulted/Closed。
- **验证边界：**本轮使用 Livox 官方协议文档与 SDK2 API/结构静态核对，并核对 Point-LIO 订阅默认 topic/type；没有真实 MID-360 实验，没有修改 Point-LIO 源码，没有 Patch0011，没有 VM build/CTest/E2E 新证据。官方字段定义不是硬件重启行为验证。
- **下一步：**先建立一份可执行的 MID-360 session validation plan（正常启动、软件 reboot、断电重启、网络断连重连、PTP/GPS 同步丢失/恢复、计数器边界/异常），采集 SN、powerup_cnt、time_sync_type、last_sync_time、time_offset、packet time_type/timestamp、ROS receive monotonic 与 bag/DDS backlog 证据；未完成该验证前不实现自动 reset/reopen。


## MID-360 session validation plan（硬件验证前置 Gate，不是自动恢复实现）（2026-12-26 / v0.3.495）

### 目标与原则
- 目标是判断 SN + powerup_cnt + packet clock 元数据能否可靠区分设备会话，并验证 ROS LiDAR/IMU 数据与该会话的绑定关系；不是证明 Point-LIO 可安全原地 reset。
- 试验期间 Point-LIO 六路输出必须保持 Faulted/Closed；不启动 Nav2，不发运动命令，不允许测试脚本调用输出 gate open。所有测试先在 driver/session metadata 层进行。
- 每个 case 使用独立记录目录，记录 UTC wall time、host CLOCK_MONOTONIC_RAW、主机 boot ID、driver PID/start time、设备 SN、SDK handle、powerup_cnt、time_sync_type、last_sync_time、time_offset、原始 packet time_type/timestamp/udp_cnt/frame_cnt、ROS header stamp、CustomMsg timebase/lidar_id、IMU header stamp、bag receive 时间、DDS endpoint/QoS 和丢包/队列统计。记录原始响应字节或完整结构化响应，避免只保留解析后的字段。
- 试验设备与软件版本固定并记录：MID-360 序列号/固件、Livox SDK2 与 livox_ros_driver2 commit、配置文件、网络/PTP/GPS 配置、ROS 发行版/RMW/DDS 配置。先确认该 MID-360 固件实际支持查询 0x8008 和 0x8000。
### 测试矩阵
1. **基线启动（至少 3 次独立启动）**：每次启动前后查询 SN/powerup_cnt/时钟状态；确认 SN 恒定、powerup_cnt 变化规律、packet timestamp 单调性、ROS LiDAR 与 IMU 均持续输出；建立 host monotonic ↔ device measurement time 的映射与残差分布。
2. **SDK/driver 软件停止与重启（至少 3 次）**：不重启 LiDAR，仅停止并确认 driver/SDK 进程退出，再重新启动。预期设备 SN 与 powerup_cnt 不变；新 driver handle 可能变化，不能当设备 epoch。验证旧 socket、进程内队列、ROS endpoints 和 DDS reader/writer 已消失后才允许新实例启动；确认新旧 ROS 消息不会跨实例混流。
3. **网络断连/恢复（至少 3 次）**：保持设备供电，断开/恢复数据链路；观察设备 SN/powerup_cnt、time_sync_type、packet timestamp、SDK handle 和 ROS topic 的行为。若驱动自动重连，必须明确重连前缓存数据是否可能在恢复后继续投递；若不能证明则判定该恢复路径不具备自动 re-arm 资格。
4. **设备软件 reboot（仅使用厂商支持的受控方式）**：记录 reboot 前后 SN/powerup_cnt 和时钟字段。验证 powerup_cnt 是否递增、何时递增、查询是否可能返回旧缓存；不能假定软件 reboot 与断电重启语义相同。
5. **断电重启（由硬件/厂商安全流程执行）**：记录断电前后设备信息；至少重复 3 次，确认 powerup_cnt 的持久性、递增、回绕/复位异常与查询时序。若计数器不变、复位或无法在新数据发布前取得一致读数，则不能作为可靠 epoch token。
6. **时钟同步扰动**：分别测试无同步（time_type 0）、PTP/gPTP（1）、GPS（2）中设备实际支持的模式；执行同步丢失、恢复、master 切换或 GPS lock 丢失/恢复。观察 time_type、time_sync_type、last_sync_time、time_offset、packet timestamp 跳变与 host monotonic 映射。任何时钟回退、模式变化或 offset 超界都必须触发 session invalidation，不能用 callback 接收时间掩盖。
7. **DDS backlog 与旧消息隔离**：在高队列/延迟/网络拥塞条件下停止 publisher/driver，再重启；通过带源 session envelope 的原始 ingress 记录识别旧数据。必须证明新 driver instance 不会消费或发布旧 session 样本；只观察“topic 停顿一段时间”或连续收到 N 条消息不算通过。
8. **LiDAR/IMU 同源绑定**：验证两路输出来自相同 SN/powerup_cnt/time epoch；如果 IMU 数据路径不携带可关联的设备身份/代次，必须在 driver 内部同一设备 callback 路径生成不可伪造的共同 session envelope，不能仅按时间接近或 topic 同名推断同源。
### 判定与停止条件
- **PASS（仅代表 session metadata 可用）**：设备 SN 可稳定识别；powerup_cnt 的递增/持久/回绕规则经厂商资料和重复实机试验确认；每个 LiDAR 与 IMU 样本均能绑定到同一设备会话；packet clock 类型/同步状态与 host monotonic 映射可检测回退/跳变；停止/重启后没有旧实例数据混入；证据可复现且原始日志完整。
- **FAIL / INCONCLUSIVE**：powerup_cnt 语义不确定或查询竞态；IMU 无法绑定同一代次；driver reconnect 可能重放缓存；时钟同步切换无法可靠检测；DDS backlog 无法隔离；设备/固件不支持所需查询。任何一项失败或证据不足，自动 session re-arm 不得启用，继续使用人工确认的 restart-only recovery，输出保持 Faulted/Closed。
- 任意字段缺失、设备查询失败、SN 改变、powerup_cnt 非预期回退/复位、时钟类型未知、timestamp 不单调/映射异常、LiDAR/IMU 会话不一致、旧消息无法排除，立即停止该 case 并标记 FAIL/INCONCLUSIVE；禁止以降级忽略方式继续。
### 实施顺序
- S0：先从 SDK/driver 增加只读诊断采集原型或独立工具，输出原始设备内部信息和 packet metadata；不得改 Point-LIO estimator/reset/gate。
- S1：验证 SDK 回调与设备内部信息查询并发/缓存语义，明确查询结果与具体 SDK handle、SN 和 packet 接收窗口的绑定方式。
- S2：在 driver 边界生成 session envelope，至少包含 driver_instance_id（主机生成）、device_sn、powerup_cnt、time_type、device timestamp、host monotonic receive timestamp；IMU 与 LiDAR 通过同一设备会话上下文绑定。driver_instance_id 仅用于进程隔离，不可代替设备 epoch。
- S3：执行上述硬件测试矩阵并审查原始日志；由独立 reviewer 复核 PASS/FAIL。
- S4：只有 session contract 全部 PASS，才单独设计 restart supervisor 状态机及 estimator freshness/quality gate；session PASS 仍不授权打开 Point-LIO 输出，也不证明完整 reset 正确。
### 当前限制
- 用户当前没有确认已采购/接入真实 MID-360；因此本计划目前是待硬件到位后的验证规范，不应在 VM/bag 回放中伪造设备重启或 powerup_cnt 证据。
- 不在本阶段实现 driver 修改、自动重连、自动 reset、gate open 或 Nav2 集成；先完成 SDK/driver 可观测性和协议语义确认。



## Livox SDK2 internal-info 查询路径与 driver 双流队列关联审计（2026-12-26 / v0.3.496）

- 固定检查的 Livox-SDK2 commit：c0796f04c143143899c87a773d9f6b7136453c0b。GeneralCommandHandler::GetQueryLidarInternalInfoKeys() 对 MID-360 (kLivoxLidarTypeMid360) 的 key set 明确包含 kKeySn (0x8000)、kKeyPowerUpCnt (0x8008)、kKeyLocalTimeNow (0x8009)、kKeyLastSyncTime (0x800A)、kKeyTimeOffset (0x800B)、kKeyTimeSyncType (0x800C)，以及设备工作状态/固件/诊断字段。该列表按 SDK 已发现的 handle -> dev_type 选择；MID-360 与 MID-360s/MID-360l 是不同分支，不能只凭产品家族名假定字段集合完全一致。
- CommandImpl::QueryLivoxLidarInternalInfo() 先按 handle 取得该型号 key set，组装 kCommandIDLidarGetInternalInfo 请求，再调用 GeneralCommandHandler::SendCommand() 并注册 MakeCommandCallback。公开 API 返回 livox_status 表示请求提交状态；设备数据在后续 QueryLivoxLidarInternalInfoCallback 中返回。因此它是异步 query，不是同步读取/本地缓存 getter。当前代码路径未见该 API 自带 periodic refresh/cache；用户若需要刷新必须显式发起查询并按 callback 结果/时间戳记录。
- callback response 是 LivoxLidarDiagInternalInfoResponse*，内部为 ret_code、param_num 和 packed KV byte array。SDK 示例在 callback 中检查 status、response、ret_code 后逐项遍历 KV；生产采集器必须在 callback 执行期间校验每项 key/length/边界并立即深拷贝所需字段和原始 KV bytes，不能把 response 指针或其中 data 指针留到 callback 之后。SDK API 注释未提供 response 指针生命周期保证，因此按 callback-only 临时借用处理。
- SDK 解析代码将 kKeyPowerUpCnt 的 value memcpy 到 uint32_t powerup_cnt，将 SN 与时间同步字段解析进设备状态结构。查询 API 的设备 key set 已包含所需字段，但 SDK 自带 info_get 示例的 PrintKey 当前只打印部分字段（SN、work state、core temp、firmware 等），没有打印 powerup_cnt/time_sync_type/time_offset/last_sync_time；示例输出缺项不代表查询响应缺字段。应自行实现完整 KV 解码并校验实际 MID-360 固件返回的 key 集合、长度和 ret_code。
- SDK 的 LivoxLidarInfoChangeCallback 给出 handle 和 LivoxLidarInfo（含 SN/dev_type/IP）；query callback 也返回 handle。建议诊断工具把 query 发起前后 host monotonic 时间、SDK handle、discovery SN/dev_type/IP、callback status/ret_code、完整 KV、接收时间一起落盘。由于查询响应与 packet stream 没有共同 sequence/barrier，单次 query 只能证明设备在查询响应时报告该状态，不能证明任一已排队 ROS sample 属于同一时刻/代次；启动后需重复查询并与 packet clock/driver instance 关联，且重连/设备状态变化立即使 session invalid。
- livox_ros_driver2 的 Lds::StoragePointData() 与 StorageImuData() 都以 SDK handle 通过 CacheIndex 查找同一个 LidarDevice/index；point 与 IMU 分别进入该设备的 data / imu_data 队列。Lddc 使用独立 DistributePointCloudData 与 DistributeImuData polling paths，再分别 PublishCustomPointcloud / PublishImuData。由此 SDK/driver 内部在入队前仍知道同一设备 handle，具备在 driver 边界关联两路流的基础；但当前 ROS CustomMsg 只写入 handle 作为 lidar_id，sensor_msgs/Imu 则不包含 handle/SN/powerup_cnt，且两个发布队列独立，ROS 消费者无法仅凭标准消息证明共同 session。未来 envelope 应在 Storage 入队或发布前附加不可混淆的同一 session token，并保留各流独立 packet timestamp 与 host monotonic receive time。
- 新的设计判断：独立 SDK2 诊断采集器在技术上可先行实现，不必修改 Point-LIO；但只可做只读 telemetry，不能自动重连/复位/开 gate。更完整的 session bridge 需要 driver fork/adapter，使 discovery、query response、point callback 和 IMU callback 在同一 handle/session registry 中绑定，并在 ROS 边界为 LiDAR/IMU 两路发布共同的 session metadata。Query result 必须在 callback 内复制，不能与缓存 sample 做未经验证的“最近时间匹配”。
- 验证边界：本轮为固定 SDK2 commit 与 livox_ros_driver2 源码静态审计；没有 MID-360 实机、没有 SDK callback 时序实验、没有 driver 修改、没有 Point-LIO 修改、没有 build/CTest/E2E 新证据。不能据此宣称 powerup_cnt 持久性、query 实时性上界或数据与查询原子绑定已经验证。
- 下一步：设计并实现一个独立只读 livox_session_probe 原型（先在 SDK2 官方 sample/独立工作区，不碰 Point-LIO）：设备发现时记录 SN/dev_type/handle；异步查询完整内部 KV；callback 中严格解码/深拷贝；周期性重新查询并记录 host monotonic；同时保存原始 packet callback 的 handle/time_type/timestamp 与 host monotonic。先做编译/静态单测与模拟响应解析测试；只有真实 MID-360 到位后才能做 reboot/powerup_cnt 及数据流关联实验。再评估 driver envelope adapter。



## Livox SDK/Driver 固定 release pin 复核（2026-12-26 / v0.3.497）

- 为避免将滚动 master 的静态审计误套到部署版本，本轮在项目已锁定 release commit 上重新核对：Livox-SDK2 v1.3.1 commit f5d9375f84efe2b15bc0a052d3e18482ed13adf4；livox_ros_driver2 1.2.6 commit 13eb05e4e6dd7a765b934d0c5fd6236676a57b49。
- SDK2 v1.3.1 的 include/livox_lidar_def.h 确认 LivoxLidarDiagInternalInfoResponse 是 ret_code(uint8_t)、param_num(uint16_t)、data[1] 的 packed response；LivoxLidarKeyValueParam 是 key(uint16_t)、length(uint16_t)、value[]。QueryLivoxLidarInternalInfoCallback 参数包含 status、handle、response*、client_data。LivoxLidarInfoChangeCallback 提供 handle 与 LivoxLidarInfo（dev_type、sn[16]、lidar_ip[16]）。
- SDK2 v1.3.1 的 MID-360 key set 明确含 kKeySn、kKeyPowerUpCnt、kKeyLocalTimeNow、kKeyLastSyncTime、kKeyTimeOffset、kKeyTimeSyncType；MID-360s 使用单独分支/key set。设备型号必须严格检查 dev_type，不得把 MID-360s/MID-360L 自动视为 MID-360。
- QueryLivoxLidarInternalInfo() 在 v1.3.1 中仍然先按 handle/device type 生成 key 请求，再经 SendCommand 注册 callback；API 返回值是命令提交状态，响应经异步 callback 到达。解析器必须按实际 response->param_num 遍历 data 中的 packed TLV，逐项检查剩余长度、重复 key、关键字段长度与 ret_code；不得直接 reinterpret_cast 未对齐/不完整缓冲区。callback 中立即深拷贝字段及原始响应 bytes。
- driver 1.2.6 固定 pin 的 Lds::StoragePointData() / StorageImuData() 均通过 (lidar_type, handle) 查同一个 CacheIndex，再写同一 LidarDevice 对象的独立 point / IMU queues。Lddc 的 DistributePointCloudData 与 DistributeImuData 是独立 polling paths，分别消费对应队列发布。SDK callback 层点云和 IMU都保留 handle，故 driver 内部可将两路 ingress 绑定到同一 registry/session；但 ROS 输出 CustomMsg 只暴露 lidar_id（内部索引），标准 sensor_msgs/Imu 没有对应设备 handle/SN/session token。不能据此声称 ROS 两路样本已经带有可验证共同 epoch。
- 固定 pin 的复核确认了 v0.3.496 的基本判断，但新增了必须落实的解析器约束：SDK header 使用 #pragma pack(1)，响应中 TLV 字段是 packed 数据；安全 parser 应使用 byte-wise little-endian 解码/边界检查，不能依赖宿主结构体对齐或直接 memcpy 未验证长度。
- 当前不在 robodog_bringup 或 Point-LIO 包中加入 SDK2 链接依赖。先在 navigation/livox_session_probe 建立 ROS-independent C++17 parser/core，使用固定协议字段常量和模拟响应 fixtures 测试 malformed/truncated/duplicate/missing/incorrect-length keys；SDK callback adapter 后续单独以固定 SDK2 v1.3.1 构建。这样主导航 colcon build 不会因 SDK2 尚未安装而被破坏。
- 本轮只完成固定 release 静态复核；未修改源代码、未执行 SDK build/CTest、未连接 MID-360。没有证明响应指针的官方生命周期，也没有证明 query response 与 packet stream 原子关联；仍按 callback-only 借用响应内存处理。
- 下一步：新增独立 navigation/livox_session_probe parser/core 与无外部依赖 CTest；先验证 TLV parser 与事件记录模型，再增加可选 SDK2 adapter（OFF by default，显式传入 SDK2 v1.3.1 include/library），最终才做硬件诊断。不得修改主 colcon package dependency，不得向 Point-LIO 输出 gate 提供 reopen/reset 调用。


## Livox MID-360 internal-info parser core（2026-12-26 / v0.3.498）

- 在 `navigation/livox_session_probe` 新增独立 ROS-independent C++17 parser core；不是 ROS package，不进入主 colcon build，不依赖 Livox SDK、ROS 2、Eigen 或第三方测试框架。
- 新增 `include/robodog_livox_session/internal_info_parser.hpp` 与 `src/internal_info_parser.cpp`。API 接受完整 packed response 的 byte pointer + 实际 byte length；按 ret_code(1B)、param_num(uint16 LE)、TLV(key uint16 LE / length uint16 LE / value) 逐字节解码，不做 packed struct reinterpret_cast。
- 严格拒绝 null/短 header、设备非零 ret_code、param_num 与剩余空间不符、截断 TLV header/value、任意重复 key、声明 TLV 结束后的 trailing bytes、缺少关键字段及错误字段长度。先验证 param_num 可容纳的最小 TLV header 数量，再 reserve，避免畸形小响应触发大额无意义分配。未知 key 保留原始 key/value，重复未知 key 同样拒绝。
- 依据固定 Livox-SDK2 v1.3.1 MID-360 定义，要求并检查：SN 0x8000/16B、powerup_cnt 0x8008/4B、local_time_now 0x8009/8B、last_sync_time 0x800A/8B、time_offset 0x800B/8B、time_sync_type 0x800C/1B。所有整数按 little-endian byte-wise 解码；time_offset 保留原始 uint64 wire bits，避免未定义/实现定义的有符号转换。
- 新增独立 CMake/CTest、合成 fixture 测试（10 组）：正常响应/未知字段保留、null/短 header、设备拒绝、param_num 预分配边界、截断 TLV header、截断 value、重复 key、trailing bytes、缺字段、错误字段长度。测试只针对合成字节，不代表设备固件或真实 SDK callback 行为。
- **关键限制保持显式：**SDK2 v1.3.1 query callback 提供 response 指针但不提供独立响应长度；本轮没有编写猜长度的 SDK adapter。未来必须在有可信 packet/transport length 的边界取得长度，或保持 adapter 不实现。callback 期间需要深拷贝；parser 不保存 SDK 指针，也不建立 query 与任一 LiDAR/IMU 样本的原子关联。
- 没有修改 Point-LIO、Nav2、bringup 或主 colcon 依赖；没有 MID-360 实机、SDK callback 时序实验、硬件 session/reboot 测试，也没有自动重连/reset/gate-open 能力。
- **VM build/CTest 尚未执行，不能标记 PASS。**用户拉取后在 VM 运行：
  ```bash
  cd ~/workspace/robdog_nav2
  cmake -S navigation/livox_session_probe -B /tmp/livox_session_probe_build \
    -DROBODOG_BUILD_TESTS=ON -DROBODOG_ENABLE_SANITIZERS=ON
  BUILD_RC=$?
  echo "configure_rc=$BUILD_RC"
  cmake --build /tmp/livox_session_probe_build --parallel 2
  BUILD_RC=$?
  echo "build_rc=$BUILD_RC"
  ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=print_stacktrace=1 \
    ctest --test-dir /tmp/livox_session_probe_build --output-on-failure
  TEST_RC=$?
  echo "ctest_rc=$TEST_RC"
  ```
- 下一步根据 VM 的编译/CTest 结果修正 parser；通过后再研究 SDK2 callback 实际可用的 bounded response length 传递路径，仍不接 Point-LIO reset 或输出 gate。


## Livox SDK2 response length forwarding path audit（2026-12-26 / v0.3.499）

- 对固定 SDK2 v1.3.1 commit `c0796f04c143143899c87a773d9f6b7136453c0b` 继续沿真实 ACK callback 路径审计，修正 v0.3.498 的表述：**public query callback 确实没有 length 参数，但 SDK 内部并没有丢失真实 payload length；长度在到达 callback 之前仍然可用。**
- 源码路径与证据：
  1. `DeviceManager::OnData()` 通过 `RecvFrom(..., kMaxBufferSize,...)` 获得 UDP datagram 的实际 `size`，再传给 `GeneralCommandHandler::Handler(..., buf, buf_size)`。
  2. `CommPort::ParseCommStream(buf, buf_size, &packet)` 调用 `SdkProtocol::CheckPreamble()`，其中检查 packet length 不超过接收 buffer size，并校验 CRC；`SdkProtocol::ParsePacket()` 将 `o_packet->data_len = sdk_packet->length - GetPacketWrapperLen()`。
  3. `GeneralCommandHandler::Handler()` 在 ACK 分支把完整 parsed `packet` 复制到 `command.packet`，因此 `command.packet.data_len` 仍是 SDK response payload 的边界长度。
  4. 当前代码只调用 `(*command.cb)(status, handle, command.packet.data)`；`CommandCallback::operator()` 形参也只有 status/handle/data，故最终 public callback 无法看到 length。也就是说，length 是在 SDK 的 ACK dispatch -> callback adapter 这一层被接口丢弃，而不是 UDP/协议解析层没有长度。
- 设计结论：可通过 SDK2 fork 增加 size-aware callback dispatch，将已经解析/验证的 `command.packet.data_len` 一起传给特定 callback；优先增加兼容性新接口/新 callback 类型，避免无差别破坏现有全部 callback ABI。诊断 callback 收到指针和长度后必须在 callback 期间深拷贝，再调用本项目 parser。不能使用 `sizeof(LivoxLidarDiagInternalInfoResponse)`（flexible-tail 的 `data[1]` 结构不表示完整响应长度），也不能由 `param_num` 单独推导总长度。
- 生命周期：`DeviceManager::OnData()` 的 UDP buffer 是局部 `unique_ptr<char[]> buf`，parsed packet 的 `data` 指向该 buffer；ACK dispatch 同步执行 callback。因此 response bytes 仅在当前 callback/dispatch 调用栈中借用，callback 必须立即深拷贝，禁止保存原始指针供异步线程后续读取。该判断来自 pinned SDK source call path，不是 SDK API 对外承诺。
- 解析器本身继续保持正确边界：它只接收 caller-supplied payload pointer + payload length；本轮没有实现 SDK adapter 或修改 SDK2 upstream/vendor tree。README 已更新为上述精确长度转发路径。
- **验证边界：**本轮是 pinned SDK2 v1.3.1 源码静态追踪；没有实际 SDK fork/build、没有 callback runtime test、没有 MID-360 硬件、没有 packet CRC/UDP 实机测试。不能宣称 SDK adapter 已实现或真实硬件 callback 已验证。
- 下一步：在独立 SDK adapter 设计中定义一个只用于 internal-info query 的 size-aware callback，沿 `GeneralCommandHandler` ACK dispatch 传递 `data_len`，保留原有 API ABI；增加 adapter-level synthetic callback test，确认 callback 收到的 size 与 parser input size 完全一致，并验证 callback 内深拷贝。SDK2 仍作为可选固定版本依赖，不进入主 colcon build；不连接 Point-LIO reset/re-arm。


## Livox SDK2 callback 路径二次审计与 packet-boundary 安全修正（2026-12-26 / v0.3.500）

- 对固定 Livox-SDK2 v1.3.1 commit `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 进一步检查所有 ACK 分发实现，修正 v0.3.499 的路径描述：配置式 MID-360 正常数据路径不是直接在 `GeneralCommandHandler::Handler(handle,...)` 调 callback，而是 `DeviceManager::OnData()` → `GeneralCommandHandler::Handler(dev_type,handle,...)` → `Mid360CommandHandler::Handle()` → `OnCommandAck()` → `command.cb`。前一个 Handler 重载的直接 ACK callback 路径主要用于 view/未完成设备配置场景，仍须兼容。
- `CommPacket::data_len` 确实在协议解析后保存在 `command.packet.data_len`，但 Mid360/HAP/Mid360s/Avia2/Mid360L 各 CommandHandler 的 ACK callback 当前也只传 status/handle/data。故 size-aware dispatch 必须覆盖所有 CommandHandler ACK、send-failure/timeout callback 路径，以及 GeneralCommandHandler 的直接 ACK 路径；只修改 GeneralCommandHandler 的一个 ACK 分支是不完整的。
- **重要安全审计更正：**固定 v1.3.1 的 `SdkProtocol::CheckPreamble(buf, buf_size)` 检查了 `buf_size >= preamble`、SOF/version、声明长度下限及 CRC16，但在计算 payload CRC32 前**没有验证 `packet->length <= buf_size`**。`CommPort::ParseCommStream()` 只是先调用 CheckPreamble 再调用 ParsePacket；`ParsePacket()` 也没有独立的声明长度上界检查。因此 v0.3.499 关于 CheckPreamble 已将 packet length 与接收 buffer size 比较的表述不正确。恶意或损坏的声明长度可能使 CRC32 读取超出 UDP datagram 缓冲区；必须先在 CheckPreamble 中验证声明长度不超过实际接收长度，并在 ParsePacket 再做防御性边界检查，之后才允许读取 payload/计算 CRC。
- `DeviceManager::OnData()` 使用 `RecvFrom(..., kMaxBufferSize,...)` 返回的正数 `size` 作为 UDP datagram 实际接收长度，并把它传入 Handler；该边界可用于 packet length 上界验证。解析后的 `CommPacket::data_len` 是 SDK packet 声明且通过 packet boundary 验证的 payload 长度。size-aware callback 必须将这个 payload 长度与 response pointer 一起传递，不能使用结构体 `sizeof` 或 `param_num` 推导。
- 更新后的兼容方案：保留现有 public callback typedef/function 不变，新增单独的 `QueryLivoxLidarInternalInfoWithSize` callback typedef/API；SDK 内部通过独立 size-aware callback adapter 派发实际 payload length，旧 callback 仍走原三参数调用。为避免破坏已有内部 CommandCallback 子类，优先使用派生 size-aware adapter + 统一 dispatch helper，而不是更改既有纯虚函数签名。callback 必须在当前同步 dispatch 栈内深拷贝响应 bytes。
- **当前状态仍是静态审计，不是实现或验证。**尚未修改 Livox SDK vendor tree、尚未生成/应用 SDK patch、尚未编译 SDK、尚未执行 callback synthetic test，也没有 MID-360 硬件。此前 parser core 的合成测试证据仍只证明 parser 自身，不覆盖 SDK transport bounds/callback dispatch。
- 下一步：为固定 SDK2 v1.3.1 生成可独立应用的补丁，包含 packet length 上界修复、独立 size-aware callback API/adapter、所有 ACK 结果路径统一 dispatch；增加针对 malformed packet length 与 size-aware callback 的测试或可自动化验证。补丁保持在本项目 `navigation/livox_session_probe/patches`，不改主 colcon 依赖、不改 Point-LIO、不连接 reset/re-arm/output gate。


## Livox SDK2 v1.3.1 bounded packet + size-aware callback patch（2026-12-26 / v0.3.501）

- 新增项目内独立补丁 `navigation/livox_session_probe/patches/0001-sdk2-v1.3.1-size-aware-callback-and-packet-bounds.patch`，目标严格固定为 Livox-SDK2 v1.3.1 commit `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`。补丁不把 SDK2 引入主 colcon workspace，也不修改 Point-LIO/driver。
- 补丁增加 `QueryLivoxLidarInternalInfoWithSize` 与新 callback typedef；原 `QueryLivoxLidarInternalInfo` 和既有 callback typedef 保持原签名。内部 `SizeAwareCommandCallback` 是独立派生类型，通过 `DispatchCommandCallbackWithSize` 识别并传递实际 `CommPacket::data_len`；既有 CommandCallback 基类纯虚接口未更改。未修改的三参数失败派发会让 size-aware callback 收到长度 0，避免猜测长度。
- ACK success dispatch 覆盖固定 pin 中实际存在的路径：GeneralCommandHandler 的直接 ACK 分支，以及 HAP、MID360、MID360s handler 的 ACK 分支。固定 pin 的 SDK CMake source list 不含后续版本的 Avia2/MID360L handler，因此本补丁不加入那些不属于该 pin 的路径。
- 补丁同时修复 pinned SDK 的 packet bounds：`CheckPreamble` 在 CRC32 payload 读取之前检查 `packet->length <= buf_size`，并要求声明长度至少覆盖 packet wrapper；`ParsePacket` 独立重复声明长度下界/上界检查。此前 v0.3.499 误称 CheckPreamble 已做上界检查，现已更正；这项防御检查是安全传递 response length 的前置条件。
- 增加 opt-in SDK CTest target `LIVOX_SDK_BUILD_TESTS=ON`，覆盖有效 packet round-trip、datagram 截断、声明长度大于接收 buffer、声明长度小于 wrapper，以及 size-aware callback 收到原始 payload 指针和实际长度/失败回调长度 0。默认关闭，不影响普通 SDK build。
- **验证状态：未验证。** 补丁文件已写入本项目 GitHub `nav`，但还没有在固定 SDK checkout 上执行 `git apply --check` / `git apply`，没有 SDK 编译、CTest 或 ASan 运行证据。不得宣称 patch 已应用或 SDK 已通过测试。测试 target 的 include/link/build 兼容性仍待 VM 实测；若 apply/build 失败，应根据完整日志修正补丁。
- 用户下一步先拉取项目 `nav` 更新，然后在 VM 只读定位 SDK2 source checkout（不要修改或覆盖任何现有 SDK tree）。确认其 HEAD 精确等于 pin 且 worktree clean 后，运行 `git apply --check`；通过后才在独立干净 SDK checkout 应用补丁、使用独立 build 目录配置 `-DLIVOX_SDK_BUILD_TESTS=ON`、build 并运行 `ctest --test-dir <build>/sdk_core --output-on-failure`。保持 Point-LIO output gate closed，不启动 Nav2/运动。

## Livox SDK2 patch isolated verification follow-up（2026-12-26 / v0.3.502）

- 用户在全新 verify4 checkout 上确认：固定 SDK2 v1.3.1 pin 可 clean clone，补丁 apply-check 与 apply 均成功；CMake configure 成功；livox_sdk_protocol_bounds_test 可执行文件编译成功。sdk_core/comm/define.h 新增 cstdint 已解决上一轮 std::uint8_t/std::uint16_t 编译错误。
- SDK 静态库继续编译时发现另一个上游头文件自包含缺陷：sdk_core/logger_handler/file_manager.h 声明 uint64_t GetDirTotalSize(...)，却未直接包含 cstdint。本轮已将该头文件的直接 include 修复追加到项目补丁；这属于 pinned SDK 的编译兼容性修复，不是 parser/callback 功能逻辑。
- 用户执行 ctest --test-dir "$BUILD" 时得到 No tests were found。该测试通过 sdk_core/CMakeLists.txt 注册，正确测试目录应为 "$BUILD/sdk_core"（README 中已有此路径）；根 build 目录没有对应 test registration。test_rc=0 不代表任何测试通过。
- 当前证据：patch apply PASS、configure PASS、protocol test target compile PASS；static library BUILD FAIL（缺少 file_manager.h 的 cstdint，补丁已更新但未验证）；CTest NOT RUN（路径错误）。shared library 未构建完成；没有符号检查、ASan 或真实设备测试。
- 下一步：在全新 verify5 clone 上应用更新补丁；build protocol test + static + shared targets；无论完整 build 结果如何，均单独运行 ctest --test-dir "$BUILD/sdk_core" --output-on-failure。检查两种库是否包含 QueryLivoxLidarInternalInfoWithSize 导出符号。不得在旧 verify4 工作树上叠加更新补丁；不得修改原始 SDK checkout。若 packet-boundary 测试通过，仍需加强用有效 CRC16 的 oversized-length fixture，避免当前修改长度字段同时破坏 CRC16、未独立证明 bounds check 先于 CRC32。

## Livox SDK2 patch verify5 failure and hunk correction（2026-12-26 / v0.3.503）

- verify5 fresh clone 上补丁未应用：git apply --check 在 sdk_core/logger_handler/file_manager.h:30 失败；后续 configure 实际针对未打补丁的 upstream source，故 LIVOX_SDK_BUILD_TESTS 未识别、test target 不存在、CTest 无 tests、符号检查为空。这些都不是 patched SDK build/test 结果。
- 根因：追加的 file_manager.h hunk 错把 cstdint 插在 map 后，且上下文未对应 pinned source。根据上游 SDK issue/PR 提供的兼容 diff，正确位置是在 header guard 后的空行之后、#include <string> 之前；本轮已将补丁 hunk 改为完整 guard/include 上下文：@@ -25,6 +25,7 @@，新增 cstdint。
- verify5 原始 SDK checkout status 无输出，保持干净。verify5 是失败的临时 clone，不要在其上手工修补或继续验证。
- 当前最新补丁尚待重新应用验证；下一步使用全新 verify6 clone，首先只做 git apply --check，通过后才 apply/configure/build。配置后检查 LIVOX_SDK_BUILD_TESTS 不再提示 unused；确认 build/sdk_core 存在 test registration，再构建测试和 static/shared libraries。测试必须从 ctest --test-dir "$BUILD/sdk_core" 执行。


## Livox SDK2 v1.3.1 packet-bounds patch verify9（2026-12-26 / v0.3.504）

- 用户在全新目录 `livox_sdk2_patch0001_verify9_20261226` 对固定 SDK2 v1.3.1 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 完成独立验证。原始 SDK checkout HEAD 与 pin 一致，`git status --short` 无输出；验证使用其 clone，不修改原始 checkout。
- 最新项目补丁 `navigation/livox_session_probe/patches/0001-sdk2-v1.3.1-size-aware-callback-and-packet-bounds.patch` 在 fresh clone 上 `git apply --check` 与 `git apply` 均成功；CMake configure 成功。
- 完整 SDK build 成功（`sdk_build_rc=0`）：静态库 `liblivox_lidar_sdk_static.a`、动态库 `liblivox_lidar_sdk_shared.so` 及 SDK samples 均构建完成；`livox_sdk_protocol_bounds_test` target 成功编译。
- 从正确目录 `build/sdk_core` 运行 CTest：`livox_sdk_protocol_bounds_test` 1/1 PASS（`ctest_rc=0`）。本轮 oversized declared-length fixture 在修改 packet length 后重新计算并写入有效 CRC16，因此能越过 header CRC16 校验；测试再要求 `CheckPreamble` 与 `ParsePacket` 都拒绝大于 datagram 实际长度的声明长度，覆盖 bounds check 先于 CRC32 payload read 的关键路径。
- 动态库符号检查确认导出 `QueryLivoxLidarInternalInfoWithSize` 及对应 `CommandImpl::QueryLivoxLidarInternalInfoWithSize(...)`；`symbol_check_rc=0`。
- 证据范围：这是固定 SDK 源码补丁在当前 VM/编译器环境下的 fresh-clone apply/build/单项 CTest/导出符号验证。编译日志仍有上游 spdlog/rapidjson 兼容性 warning，但不影响本轮成功退出。没有执行 ASan/UBSan，没有做 callback 运行时端到端/并发测试，没有连接 MID-360；没有证明 powerup_cnt 跨重启语义、设备 session epoch 或 LiDAR/IMU 样本原子绑定。
- 下一步：把注意力转到 size-aware callback 的运行时 dispatch 测试覆盖（尤其各 handler ACK 成功路径、timeout/send-failure 长度为 0、callback 内深拷贝和 response 生命周期），并评估对新 API 的 ABI/API 兼容性。保持 SDK2 为可选独立依赖，不引入主 colcon；Point-LIO 输出 gate 保持 Closed，不做自动 reset/re-arm。硬件到位后另行执行 MID-360 重启/断网/掉电和双流关联矩阵。


## Livox SDK2 verify12 sanitizer result and callback regression expansion（2026-12-26 / v0.3.505）

- 用户在全新固定 pin checkout `livox_sdk2_patch0001_verify12_20261226` 上完成补丁 apply、CMake configure、protocol-boundary test target 编译，并在 ASan/UBSan 环境运行 `ctest --test-dir "$BUILD/sdk_core" --output-on-failure`：1/1 PASS；本轮未出现此前 FastCRC32 非对齐 8-byte load 的 UBSan 报告。补丁中 `FastCRCsw.cpp` 的 Linux/non-Arduino `pgm_read_dword` 已改为 `std::uint32_t` + `memcpy` 精确读取 4 bytes，修复了原先将 32-bit CRC table entry 以 64-bit `unsigned long` 解引用的问题。verify12 的这项结果仅代表该单项测试在 sanitizer 环境通过，不等同于完整 SDK normal build。
- `log/log177.txt` 静态调用点审计确认：General direct ACK、HAP、MID360、MID360s 四处 success ACK dispatch 均传递 `command.packet.data_len`；这些 handler 的 null-data timeout、General timeout 与各 SendFailed 路径仍通过旧三参数接口，size-aware adapter 将无可信长度的旧接口调用转换为 `response_size=0`。这是 source-level call-site audit，不是实际 UDP/设备 ACK runtime test。
- 发现既有 synthetic callback test 的覆盖缺口：原测试只验证 size-aware success + 直接调用旧三参数 timeout adapter，没有明确验证 SendFailed 状态、status/handle 传递，也没有验证旧 `CommandCallback` 派生类通过统一 dispatcher 时仍保留原三参数语义。
- 已在项目补丁的 `sdk_core/tests/sdk_protocol_bounds_test.cpp` 扩展 regression coverage：size-aware success 检查 status/handle/data/length；显式 SendFailed 路径检查 null data + length 0；timeout 通过旧虚函数调用检查 length 0；另新增 legacy callback fake，验证 `DispatchCommandCallbackWithSize` 对非 size-aware callback 仍调用原三参数接口，且直接 failure callback 兼容。README 同步说明新增覆盖范围。
- **新增测试尚未在 VM 验证。** 当前仓库补丁 hunk 计数已按 191 行修正，但尚未在 fresh verify clone 上重新 `git apply --check`、编译或运行 CTest。不得把 verify12 旧版本 1/1 sanitizer PASS 当作新测试的 PASS。verify12 原始工作树不要叠加修改；下一步使用全新 verify13 clone，先验证补丁 apply-check/apply，再分别跑 normal full SDK build/CTest/symbol check 与 ASan/UBSan CTest。原始 pinned SDK checkout 必须保持 clean。
- 验证范围仍不包括实际 MID-360 ACK、真实设备响应、回调并发/重入、驱动侧 response 深拷贝、powerup_cnt 跨重启语义、LiDAR/IMU 同 session 证明或 Point-LIO reset/re-arm。Point-LIO 输出 gate 保持 Closed；SDK2 仍是独立可选依赖，不加入主 colcon build。


## Livox SDK2 patch verify13 normal build and callback regression tests（2026-12-26 / v0.3.506）

- 用户在全新隔离目录 `livox_sdk2_patch0001_verify13_20261226` 对固定 SDK2 v1.3.1 commit `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 完成补丁验证；原始 SDK checkout 的 HEAD 与 pin 一致，`git status --short` 命令在日志末尾没有输出（worktree 无可见改动）。
- 最新补丁 `git apply --check`、`git apply`、`git diff --check` 均成功；CMake Release configure 成功。
- **完整 normal SDK build 成功**：静态库、共享库、协议/回调测试目标及 SDK samples 全部构建完成，`build_rc=0`。第三方 spdlog/rapidjson 有编译 warning，但无 build failure。
- 从正确测试目录 `build-normal/sdk_core` 运行 CTest，`livox_sdk_protocol_bounds_test` 1/1 PASS。该单一测试可执行文件现在包含 packet length bounds、size-aware callback success/data/size、SendFailed length 0、legacy timeout fallback length 0，以及原三参数 CommandCallback compatibility 的 synthetic assertions。
- 本轮日志没有包含 ASan/UBSan 对这版新增 callback regression 的执行结果，也没有包含 shared/static 库导出符号检查结果；不要将 verify12 旧测试版本的 sanitizer PASS 或 verify9 旧补丁版本的符号检查，误记为 verify13 当前补丁的证据。应在 verify13 上补做独立 sanitizer 测试目标和符号检查。
- 本轮仍只验证 synthetic callback adapter/helper，不是四个 handler 的真实 ACK dispatch runtime test；四条 ACK 成功调用点传递 `command.packet.data_len` 的依据仍是 `log/log177.txt` 静态源码审计。没有真实 UDP/设备 ACK、并发/重入/回调生命周期压力测试、MID-360 实机、powerup_cnt 跨重启语义或 LiDAR/IMU 同 session 证明。
- 下一步：在 verify13 的独立 `build-asan` 目录以 ASan/UBSan 构建并运行同一 CTest；对 normal build 的 shared/static 库执行 `nm` 符号检查；确认原始 pinned SDK checkout 仍 clean。之后再考虑实际 handler dispatch test harness，不能把 helper unit test 扩大表述为 transport ACK 已验证。Point-LIO 输出 gate 继续保持 Closed；SDK2 仍为独立可选依赖，不进入主 colcon build。


## Livox SDK2 patch verify13 sanitizer and exported-symbol verification（2026-12-26 / v0.3.507）

- 用户在同一隔离 verify13 checkout 上补做独立 ASan/UBSan build：build-asan CMake configure 成功，livox_sdk_protocol_bounds_test 编译成功；使用 ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 与 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 运行 ctest --test-dir "$ASAN_BUILD/sdk_core" --output-on-failure，1/1 PASS，未报告 AddressSanitizer、LeakSanitizer 或 UndefinedBehaviorSanitizer 错误。
- 对 verify13 build-normal/sdk_core/liblivox_lidar_sdk_shared.so 执行 nm -D -C，确认导出 public QueryLivoxLidarInternalInfoWithSize 和 livox::lidar::CommandImpl::QueryLivoxLidarInternalInfoWithSize(...)；对 liblivox_lidar_sdk_static.a 执行 nm -C，同样确认 public API 与内部实现符号存在。此前 verify13 normal full SDK build 和 CTest 1/1 PASS 证据保持有效。
- 原始 SDK checkout ~/workspace/pointlio_raii_runtime_20261223_P0A6Pi_external/Livox-SDK2 HEAD 仍为固定 pin f5d9375f84efe2b15bc0a052d3e18482ed13adf4，git status --short 无输出；所有 patch/build/sanitizer 操作均在隔离 verify13 clone/build 目录完成。
- 当前结论：项目补丁在固定 SDK2 v1.3.1 源码上已具备 fresh-clone apply、完整 normal SDK build、packet/callback synthetic CTest、ASan/UBSan CTest、shared/static API 符号导出这组 VM 验证证据。该结论不包含 MID-360 实机行为或 ABI 兼容性跨平台验证。
- 尚未覆盖：当前 synthetic callback test 只验证统一 callback adapter/helper 的分派语义，不会驱动 General、HAP、MID360、MID360s handler 的真实 ACK transport 路径；四处 ACK success 传递 command.packet.data_len 目前仍来自源码静态审计。还没有验证真实 UDP response、callback 并发/重入/生命周期压力、response 深拷贝集成、MID-360 powerup_cnt 跨重启语义、LiDAR/IMU 同一 session 绑定或设备断网/重启/掉电矩阵。
- 下一步：为 pinned SDK2 构建可自动化的 handler ACK dispatch test harness，逐一覆盖 General direct ACK、HAP、MID360、MID360s 的成功长度传递，以及 timeout/SendFailed 长度为 0 和 legacy callback 兼容；如果固定 SDK 架构不便于安全注入 handler，先评估最小测试 seam，不要为测试大幅重构生产 SDK。保持 SDK2 为独立可选依赖，不引入主 colcon；Point-LIO OutputGate 继续 Closed，不触发 reset/re-arm，不发送机器人运动命令。


## Livox SDK2 handler-level synthetic ACK dispatch test harness（2026-12-26 / v0.3.508）

- 基于固定 Livox-SDK2 v1.3.1 commit f5d9375f84efe2b15bc0a052d3e18482ed13adf4 的 handler/header 源码，确认 HAP、MID360、MID360s 的 `Handle()` 是 public 入口，内部 `OnCommandAck()` 为 private；因此可从真实 public handler 分支注入合成 `Command`，无需 fake UDP socket 或修改生产 handler visibility。GeneralCommandHandler 的直接 ACK 路径可通过 `Init()`、`AddCommand()` 注册待确认命令，再由 `CommPort::Pack()` 生成有效 ACK packet，调用 public `Handler(handle,port,buf,size)`。
- 在项目独立 SDK patch 中新增 `sdk_core/tests/command_handler_ack_dispatch_test.cpp` 和 opt-in CTest target `livox_sdk_command_handler_ack_test`，链接 SDK shared library。测试设计覆盖 General direct ACK、HAP/MID360/MID360s public `Handle()` 的成功 ACK payload pointer/length 传递，以及各三种设备 handler 的 null-data timeout 转发；General direct path 另覆盖 `CommandsHandle()` 的 timeout 回调。既有 helper test 继续覆盖 SendFailed length 0 和 legacy callback 三参数兼容。
- 该测试是本地进程内 synthetic handler dispatch，不发送 UDP、不连接设备；可证明真实 handler 分支调用 size-aware dispatch 时的长度传递，但不证明 DeviceManager socket 收包/packet demux、真实设备 ACK、并发/重入或 callback borrowed-buffer 生命周期在驱动集成中的行为。
- README 已同步说明当前 verify13 对上一版 patch 的 normal build、CTest、ASan/UBSan 与 shared/static symbols 证据，并明确新 handler-level target 尚未在 fresh VM checkout 应用/编译/运行。补丁与 README 修改已提交 `nav`；本轮尚未运行 git apply、SDK build 或新 CTest，不得将 handler-level test 标记为通过。
- 下一步：用户在全新隔离 SDK clone（固定 pin）验证当前最新补丁 `git apply --check` / apply；若成功，configure tests on，完整 build，运行 `ctest --test-dir <build>/sdk_core --output-on-failure`，并单独回报 `livox_sdk_command_handler_ack_test`。随后再运行 ASan/UBSan。若编译/链接/测试失败，保留完整输出并修复补丁，不触碰原始 SDK checkout。Point-LIO OutputGate 保持 Closed，不做 reset/re-arm，不启动 Nav2 运动。


## Livox handler ACK test fixture final review（2026-12-26 / v0.3.509）

- 对新增 handler-level test source 做了进一步收紧：General direct ACK 不仅检查 callback 的 status/handle/response_size，还对从实际 `CommPort::Pack` → `GeneralCommandHandler::Handler` 路径解析出的 payload bytes 执行 `memcmp`；General timeout fixture 显式设置并验证原命令 handle，避免只检查默认零值。
- 对当前项目 SDK patch 的 18 个 unified-diff hunk 逐个核对 old/new 行计数，全部匹配；这是 patch 文本结构检查，不替代 `git apply --check`。最新 patch commit 包含新增 handler-level test target 与上述断言调整。
- 当前代码仍未在 VM fresh SDK clone 上应用或编译；下一步必须先 apply-check/apply，再执行 normal SDK full build 与两个 CTest target。不得将静态 hunk 检查记为 SDK patch apply/build PASS。


## Livox handler ACK test patch hunk-count correction（2026-12-26 / v0.3.510）

- `log/log180.txt` 在全新 Verify16 clone（SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`）中记录：补丁 apply-check/apply、`git diff --check` 和 Release configure 成功；完整 build 在编译 `sdk_core/tests/command_handler_ack_dispatch_test.cpp` 时失败，报错指向文件末尾 `main()` 中的 Mid360s 测试调用未闭合。协议边界测试目标编译成功并 1/1 PASS；handler ACK target 未生成，CTest 显示 Not Run（不是运行时测试失败）。
- 复核项目 patch 的最后一个新增文件 hunk：实际包含 151 行新增内容，但 unified-diff 头部误写为 `@@ -0,0 +1,149 @@`。该行数不匹配导致应用到 Verify16 的测试源文件只包含前 149 行，缺失最后两个闭合/调用行。已将补丁 hunk 计数修正为 `@@ -0,0 +1,151 @@`，提交 `82a1b1b6fd79b6380ef0e1577cd7f7a9dd28a290`（nav）。
- 当前结论：Verify16 **完整构建失败**，不能声称 handler ACK test 运行或通过；协议边界测试在该次构建留下的可执行文件上 1/1 PASS，但不足以抵消全构建失败。先前 Verify15 的 SegFault 观察也不能与本轮 Verify16 的源文件截断混为同一原因；需在修正后的新鲜 clone 中重新验证。
- 下一步：在用户 VM 对主仓库 `git pull --ff-only origin nav`，使用全新独立 Verify17 clone 固定 pin，重新执行补丁 `git apply --check` / apply、`git diff --check`，检查应用后的测试源文件末尾包含完整 Mid360s 调用和闭合括号；然后 Release full build、CTest 2/2。若 ACK test 再失败，先取 GDB backtrace，再定位运行时路径；只有 Release 全部通过后才执行包含两个测试目标的 ASan/UBSan build。不要复用 Verify15/16 的 build 结果，不修改原始 SDK checkout。Point-LIO OutputGate 保持 Closed，Livox patch 仍为独立可选依赖，不接入主 colcon。

## Livox sample-association verification + pinned driver integration blockers（2026-12-26 / v0.3.518）

- 用户已快进主仓库 `nav` 至 `f1087b68784c1e259fbf17e3bada822378a1d2e2`，新增 `SampleAssociationTracker` 后，在独立普通 build dir 完成 CMake configure/build（均 rc=0），三个 CTest（parser、metadata registry、sample association）**3/3 PASS**。
- 独立 ASan/UBSan build dir 同样 configure/build 成功，启用 leak detection 与 halt-on-error 后三个 CTest **3/3 PASS**，未见 sanitizer 报告。该证据只覆盖 x86 VM 上 ROS/SDK-independent C++17 parser/registry/association 合成测试，不覆盖真实 Livox 设备、SDK query callback 集成、ROS driver build、真实 UDP/IMU ingress 或可信 stream epoch。
- 对官方 `Livox-SDK/livox_ros_driver2` 固定 commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 继续只读审计，确认样本关联必须在 `LidarCommonCallback` 进入 `StoragePointData` / `StorageImuData` 时捕获，并随独立队列项保存。发现新的关键阻塞：点云 `QueuePushAny()` 未保存 `PointPacket.handle/lidar_type`，`QueuePrePop()` 也未恢复；ROS2 CustomMsg 后续读取当前 `lds_->lidars_[index].handle`，不是排队样本的身份，故不能安全关联 per-sample metadata。IMU 队列已复制 handle/type/timestamp/measurements，但需增加关联记录的同队列复制。
- 点云 ring queue 的 `rd_idx/wr_idx` 是 `volatile` 而非 C++ atomic/mutex；producer 与 poll thread 并发访问没有 C++ happens-before 保证。集成 patch 必须建立明确 SPSC 原子协议或互斥队列，并为 identity/association queue propagation 增加并发测试。
- 发现 shutdown blocker：`Semaphore::Wait()` 使用无超时条件变量等待 `count_ > 0`；`Lds::RequestExit()` 只设置标志，不 signal 点云/IMU semaphore；`DriverNode::~DriverNode()` 随后 join 两个 poll threads。若无新传感器数据且线程已睡在 Wait，退出路径可能无限等待。必须加入 shutdown-aware wake/close 语义与 deterministic no-data shutdown regression test，未验证前不能宣称 ingress quiesce barrier。
- 已新增 `navigation/livox_session_probe/DRIVER_INGRESS_AUDIT.md`，README 同步上述发现。driver audit 为固定源码静态审计，不是运行时 shutdown stress test；未修改 upstream driver、未构建 driver，也未触碰两个原始 driver checkout 或原始 SDK checkout。
- 下一步：在全新 driver clone + Verify18 patched SDK install prefix 上实现 size-aware query callback adapter（回调内按真实 response_size 深拷贝）、per-device pending/validated/fault registry、点云/IMU ingress capture 与队列传播、点云 identity preservation、companion per-sample association ROS2 message/topic、shutdown wake-up 和 point queue synchronization tests。现有 ROS sensor topics 保持兼容。所有关联字段仅为诊断/关联信息；process-local sequence 与 query generation 不是设备 epoch，`powerup_cnt` 跨重启语义仍未获证；`sample_admission_allowed=false`，Point-LIO OutputGate 继续 Closed，不 reset/re-arm，不启动 Nav2 motion。

## Livox driver queue/shutdown primitive draft（2026-12-26 / v0.3.519）

- 因固定版本 SDK/driver 回调并发模型尚未证实“每设备恰好一个点云 producer”，否决直接把 SPSC 原子队列用于 driver；改用 mutex-protected bounded queue 模型 `MutexRingQueue<T>`，测试设计覆盖 8 producers × 5000 samples + 1 consumer，检查每 producer 顺序、handle 和数据完整性。此选择优先保证多 producer 安全，性能影响需在真实 driver 上测量。
- 新增 `ShutdownSemaphore`，支持 binary signal、terminal close、close 唤醒所有 waiter、closed 后 wait 返回 false；测试通过 waiter_count 确认所有线程确实进入阻塞 wait 后再 close，避免用固定 sleep 作为唯一同步依据。
- standalone CMake 新增 `livox_mutex_ring_queue_tests` 与 `livox_shutdown_semaphore_tests`，测试目标总数现为 5（parser、registry、sample association、mutex ring queue、shutdown semaphore）。**新增两项尚未由用户 VM 构建/运行**，不可记录为 PASS。
- 新增草案 `navigation/livox_session_probe/patches/0002-driver-mutex-queue-and-shutdown.patch`，目标固定 upstream driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。意图：点云队列 mutex 串行化读写；初始化 storage/index；QueuePushAny 保存 handle/lidar_type、QueuePrePop 恢复；ROS2 CustomMsg 使用 queued `StoragePacket` 身份；Semaphore 增加 Close/Reopen、binary wake；RequestExit atomic + close 两个 semaphore；poll threads Wait false 后退出；拒绝退出开始后的新 ingress。
- 草案尚未经过 `git apply --check`，未应用于全新 driver clone，未编译或运行 driver；不要应用到两个现有 driver checkout。还需审查 QueuePop/QueuePrePop 与单 consumer 假设、队列初始化/销毁时机、callback in-flight 生命周期，以及 SDK `LivoxLidarSdkUninit()` 是否等待所有 callback 完成。
- 该草案不是完整 ingress quiesce barrier：RequestExit 只能阻止检查后到达的新队列写入；已经进入的 SDK callback 可能仍在途，SDK uninit 的 drain contract 未确认。metadata registry/association 仍未接入 driver 队列，companion ROS2 metadata messages 尚未实现。
- 下一步：用户 VM 先运行 5 项普通 + ASan/UBSan CTest，验证新 primitive 模型；随后在 fresh driver clone 对草案执行 `git apply --check`，逐个修正 hunk，再应用/构建/测试。只有 driver build 与 deterministic shutdown test 通过后，才继续 per-sample metadata ingress/queue propagation 和 ROS2 companion message。真实设备/硬件证据仍缺失，`sample_admission_allowed=false`，Point-LIO OutputGate Closed。

## Livox standalone concurrency sanitizer coverage correction（2026-12-26 / v0.3.520）

- 复核 CMake 后发现新建的 `test_shutdown_semaphore` 与 `test_mutex_ring_queue` 不链接 parser library，因此原有 sanitizer PUBLIC flags 不会自动传递到这两个目标。已在 CMake 为这两个 standalone concurrency tests 显式加入 ASan/UBSan compile + link flags；原 parser/registry/association targets 继续通过 parser target 继承 sanitizer flags。
- 将 shutdown semaphore 的 signal 测试也改为先轮询 `waiting_count()==1` 再 signal；close 测试同样确认 6 个 waiter 都已进入 wait 后再 close，两个测试不再依赖固定 sleep 判定线程是否已阻塞。
- 这些改动仍未在用户 VM 运行。下一次 sanitizer CTest 结果才可作为新增两个并发原语的 ASan/UBSan 证据。注意 ASan/UBSan 不等同 ThreadSanitizer；mutex queue 的并发正确性仍需实际 driver runtime/stress 证据。

## Livox driver patch artifact correction（2026-12-26 / v0.3.521）

- 复核手工编写的 unified diff 后，发现其 hunk 尚未经过真实 `git apply --check`，不应以可应用 patch 的形式交付。已删除 `patches/0002-driver-mutex-queue-and-shutdown.patch`，改为 `navigation/livox_session_probe/DRIVER_QUEUE_SHUTDOWN_PLAN.md` 作为实现设计与验证步骤；README 同步更正。**没有任何 upstream driver patch 被应用或构建**。
- 计划明确选用 mutex-protected bounded queue，而非 SPSC atomics，因为 SDK per-handle producer 数量尚未证明；队列操作需在同一 mutex 下重检容量、保存/恢复 handle 与 lidar_type，并由 popped StoragePacket 提供 CustomMsg lidar_id。
- 计划还要求队列指针/索引等成员显式初始化，Semaphore terminal Close 唤醒全部 poll waiters，Wait 返回 closed 状态，RequestExit 原子设置并关闭两个 semaphore。此 wakeup 不等于 SDK callback drain，也不构成 ingress quiesce barrier。
- 新增独立测试代码与 CMake sanitizer instrumentation 已完成，但尚待用户 VM 验证。下一步先跑五个 standalone CTest（普通与 ASan/UBSan）；之后再在 fresh pinned driver clone 中实现并实际生成/检查 patch，禁止将草案直接应用到现有 driver checkout。


## Livox concurrency test include-path correction（2026-12-26 / v0.3.522）

- 用户在 commit `94803ef58bd5d80c8ab26a345ddaa6eac3c70ab0` 上执行 standalone configure 成功，但 build 在 `test_shutdown_semaphore.cpp` 处失败：找不到 `robodog_livox_session/shutdown_semaphore.hpp`。根因是两个新增并发测试目标（`test_shutdown_semaphore`、`test_mutex_ring_queue`）没有链接导出项目 include path 的 parser library，也没有各自声明 `include/` 目录；其余三个测试通过链接 parser library 自动获得该 include path。
- 已在两个目标上显式添加 `target_include_directories(... PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)`，提交 CMake 修复。该次 CTest 的 5 项均为 **Not Run**，原因是构建失败后可执行文件未生成；不能记为测试运行失败或通过。
- 下一步用户拉取最新 `nav` 后，重新执行普通 configure/build/CTest；只有完整 build 成功后，再运行并发测试 repeat 20 次及 ASan/UBSan 全套五项。尚无新增并发测试 PASS 证据；driver 源码仍未修改/构建。


## Livox standalone concurrency primitives VM verification（2026-12-26 / v0.3.523）

- 用户在 VM 拉取修复后的 `ed3b83c9a15957793e332c274dbff58348cde60a`；standalone CMake configure 成功（rc=0），五个测试目标完整编译成功（rc=0），CTest **5/5 PASS**：internal-info parser、device metadata registry、sample association、shutdown semaphore、mutex ring queue。
- 本轮确认先前 include-path 修复有效，新增两个并发原语已在 Ubuntu 24.04 / GCC 13.3 x86 VM 上编译并通过单轮合成测试。此结果不是 ThreadSanitizer 证据，也不是 Livox SDK/ROS driver runtime、真实设备 ingress 或 no-data shutdown 证据。
- 下一步：先对两个并发测试执行 `--repeat until-fail:20`，再运行全套五项 ASan/UBSan build + CTest；通过后才进入 fresh pinned upstream driver clone 的真实代码集成。原始 driver/SDK checkout 保持不变；Point-LIO admission 仍关闭。



## Livox standalone concurrency repeat + ASan/UBSan verification（2026-12-26 / v0.3.524）

- 用户在主仓库快进至 `995c19dac68be23053967f968f479b5a724a43c4` 后，对独立普通 build dir 中的 `livox_shutdown_semaphore_tests` 与 `livox_mutex_ring_queue_tests` 执行 `ctest --repeat until-fail:20`：两项各 20 次，**40/40 次执行全部 PASS**，总耗时约 1.25 秒，`concurrency_repeat_rc=0`。
- 在独立 ASan/UBSan build dir 完成 configure（rc=0）、五个测试目标完整构建（rc=0），启用 LeakSanitizer/ASan/UBSan halt-on-error 后 parser、metadata registry、sample association、shutdown semaphore、mutex ring queue **5/5 PASS**，`sanitizer_ctest_rc=0`，未见 sanitizer 报告。
- 这证明 ROS-independent C++17 并发原语模型在当前 Ubuntu 24.04 / GCC 13.3 x86 VM 上通过 20 轮重复测试与 ASan/UBSan。它不是 ThreadSanitizer 证据，不覆盖 upstream driver 中的实际队列/信号量实现、SDK callback 并发与 uninit drain、ROS2 message、真实设备或 ingress quiesce。
- 已重新审阅固定 upstream driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的队列源码：`LidarDataQueue` 的 `storage_packet` 指针没有成员初始化，读写索引为 volatile；`QueuePrePop` 只复制 base_time/points_num/points，遗漏 StoragePacket 的 lidar_type/handle；`QueuePushAny` 也未保存 PointPacket 的 handle/lidar_type；QueuePop 的 pre-pop 与 index update 分离。此前静态审计结论得到直接源码复核。Semaphore 当前 Wait 无条件等待 count>0，Lds::RequestExit 只置退出标志，确有 no-data join hang 风险；但尚未做 driver runtime reproduction。
- 下一阶段转入 pinned driver 的独立集成实现：只在全新 clone 操作，不触碰两个现有 driver checkout；先实现并验证队列身份保存/恢复、队列同步与 close-aware semaphore/no-data shutdown。SDK callback in-flight drain 未获证明前，不将 wakeup 等同完整 ingress quiesce；metadata association/ROS envelope 应在上述基础通过后再接入。
- `sample_admission_allowed=false`，Point-LIO OutputGate 继续 Closed；不做 reset/re-arm，不启动 Nav2 motion。VM 证据不替代 ARM64/Orin、真实 MID-360 或 Lite3 硬件验证。


## Livox pinned driver queue/shutdown overlay implementation candidate（2026-12-26 / v0.3.525）

- 在主仓库新增 `navigation/livox_session_probe/upstream_driver_patch0001/`，目标固定 upstream `Livox-SDK/livox_ros_driver2@13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。采用完整文件 overlay 而非未经验证的 unified diff；只覆盖 8 个上游内部源文件，README/MANIFEST 提供文件列表与独立验证命令。**没有修改用户现有的两个 driver checkout**。
- 点云队列实现候选：
  - `LidarDataQueue` 增加 mutex，storage pointer/index/size 默认初始化；`Lds::lidars_` 数组 value-initialize。
  - Init/DeInit/Reset/Push/Pop/size/full/empty 操作加锁；Push 在同一锁内重检容量，避免先检查再写入竞态；QueuePop 在同一临界区复制完整 StoragePacket 并推进读索引。
  - `QueuePushAny` 保存 PointPacket 的 `lidar_type/handle`，并拒绝超过每 Ethernet packet 最大点数或非空点数却空指针的输入；QueuePop/PrePop 复制这些字段。
  - 旧 `QueuePrePop` / `QueuePopUpdate` 保留源兼容，但两次调用之间仍不是原子事务；固定 pin 内没有找到其调用者，新增代码只应使用 QueuePop。
- 退出路径实现候选：
  - Semaphore 变为 mutex-protected binary wake + terminal Close；Wait 返回 bool，Close 唤醒所有等待者，关闭后 Signal 不再产生 token。
  - Lds RequestExit 与 StorageImuData/StoragePointData/StorageLvxPointData/PushLidarData 使用同一 ingress mutex 串行化；RequestExit 返回前等待已进入 Storage 方法的调用完成，设置 atomic exit flag 并关闭两个 poll semaphores；后续进入 Storage 方法的调用被拒绝。
  - Lddc 两个 poll 入口检查 Wait 返回值与 exit flag，关闭唤醒后退出。
  - 代码审查中发现并修复了一个嵌套锁错误：StoragePointData/StorageLvxPointData 持有 ingress mutex 时改调内部 PushLidarDataLocked，公共 PushLidarData 自己加锁。
- 新增实际上游 queue/semaphore 源码的 standalone test harness：根目录 `CMakeLists.txt` 编译 overlay 中的 `ldq.cpp` 与 `semaphore.cpp`，测试样本 handle/type/base_time/point 保留、满/空/环回、4 producer + 1 consumer 共 10,000 项唯一性、6 waiter Close 唤醒、binary signal。测试使用 CHECK 而非 assert，Release/NDEBUG 下仍执行。
- **验证状态：候选代码尚未在本地或用户 VM 编译**。当前运行环境无法联网 clone upstream，因此不能声称 `git apply --check`、standalone CTest、ROS2 driver build 或 runtime shutdown 已通过。下一步用户只在新建独立目录 clone 固定 pin，copy overlay 后先运行 standalone CMake/CTest（建议 repeat 20），再做完整 ROS2 Jazzy package build；失败先回传首个编译错误。现有 SDK callback in-flight drain contract 仍未知，因此该 ingress mutex 只建立 driver Storage 方法级屏障，不代表 Livox SDK 全局 callback quiescence。
- 当前 overlay 还未包含 per-sample metadata association propagation、companion ROS2 messages、trusted source epoch fence；`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启用 Nav2 motion。VM 后续通过也不能替代 MID-360/Orin/ARM64/Lite3 实机验证。


## Pinned driver primitive test harness added（2026-12-26 / v0.3.526）

- 在 overlay 根目录新增独立 `CMakeLists.txt`，直接编译 overlay 的真实 `src/comm/ldq.cpp` 与 `src/comm/semaphore.cpp`，并引用 pinned checkout 中未修改的 `lidar_imu_data_queue.h`。测试源新增：队列身份/容量/环回，4 producer + 1 consumer 共 10,000 样本唯一性，6 个 waiter 的 Close 唤醒，以及 binary signal 行为。
- 测试断言统一改为自定义 `CHECK`，确保 Release/NDEBUG 构建时测试表达式仍会执行。复查确认测试文件中已无 `assert(...)`。
- 对 overlay 再次逐文件静态检查，修正 `StoragePointData` 在持有 ingress mutex 时误调用会二次加锁的公共 `PushLidarData` 问题，改为调用内部 `PushLidarDataLocked`；LVX 路径同样使用 locked helper。格式化日志字符串的换行转义也已修正。
- README 给出 standalone CMake/CTest 命令。当前仅完成 GitHub 文件静态检查；本地执行环境无法联网 clone 上游，**测试 harness 尚未编译运行，overlay 也未进行 ROS2 Jazzy 全包构建**。不得记录为 PASS。下一步用户在新路径 clone pin 后应用 overlay，先 standalone configure/build/CTest，再 driver colcon build。
- 保持 SDK callback drain 未证实、metadata/session 尚未传播、Point-LIO OutputGate Closed 的限制。

## Livox pinned driver overlay first VM build failure and harness correction（2026-12-26 / v0.3.527）

- 用户在 VM 新建独立 upstream driver clone，固定 commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，实际 HEAD 与预期完全一致；overlay 文件已复制到该 clone。两个原有 driver checkout 未被操作。
- `git diff --check` 在 overlay `src/lddc.cpp` 报 6 处 trailing whitespace；standalone Release CMake configure 成功，但 build 失败，两个编译单元均因找不到 pinned upstream 的 `lidar_imu_data_queue.h` 而停止。测试可执行文件未生成，CTest 未运行；不能记录为 primitive tests PASS。
- 根因：upstream header 位于 `src/comm/lidar_imu_data_queue.h`，standalone target 仅包含 upstream `src/`，缺少 upstream `src/comm/` include directory。已修正 overlay 根 `CMakeLists.txt`，补充 `${LIVOX_DRIVER_SOURCE_ROOT}/src/comm` include path；并清除 overlay `src/lddc.cpp` 行尾空白。
- 修复提交：CMake include path `b822f947a96bcf5dac3111f07704bd322e12bf33`；lddc whitespace `8bddc27a93eae863cf05761e2f59ba34418917a1`（均在 nav）。
- 当前状态：上述修复尚未由用户 VM 拉取/重跑；不得推断 build 已通过。下一步 pull 最新 nav，在同一个已确认 pin 的隔离 clone 上重新覆盖最新 overlay（不需要重新 clone），执行 `git diff --check`、Release configure/build、CTest repeat 20。若 primitive harness 通过，再做独立 ASan/UBSan 和完整 ROS2 Jazzy driver package build；完整 driver build 仍是后续门槛。SDK callback drain、metadata propagation、trusted epoch fence 尚未完成，Point-LIO OutputGate 保持 Closed，`sample_admission_allowed=false`。

## Livox pinned driver overlay primitive harness VM repeat verification（2026-12-26 / v0.3.528）

- 用户在 Ubuntu 24.04 / GCC 13.3 VM 拉取修复提交后，复核 upstream driver clone HEAD 与 pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 完全一致；仅刷新独立 clone 的 overlay 文件，未修改两个原有 driver checkout。
- `git diff --check` **PASS**（rc=0），先前 6 处 `src/lddc.cpp` trailing whitespace 已清除。
- standalone Release CMake configure **PASS**（rc=0）；测试目标完整编译链接 **PASS**（rc=0）；实际 overlay `ldq.cpp` / `semaphore.cpp` 与 pinned upstream `lidar_imu_data_queue.h` 编译进单一测试目标。
- `ctest --repeat until-fail:20`：`livox_pinned_driver_primitives_tests` **20/20 PASS**，总耗时约 0.50 秒，rc=0。覆盖队列 identity/capacity/wraparound、多 producer/consumer、semaphore binary signal 与 Close 唤醒 waiter。
- 这是 x86 VM 上 standalone 原语测试证据，不是 ThreadSanitizer；不代表完整 ROS2 Jazzy driver package build、运行时无数据 shutdown、SDK callback in-flight drain、设备 epoch/metadata 传播或真实 MID-360 设备验证。
- 下一步：先对该 standalone harness 做独立 ASan/UBSan configure/build/CTest；通过后，在同一 fresh pinned clone、隔离 install/build/log base 下执行完整 ROS2 Jazzy driver build，保留原始 driver checkout 不变。若 full build 通过，再设计 no-data poll-thread shutdown runtime test，并审查 SDK uninit callback drain contract。`sample_admission_allowed=false`，Point-LIO OutputGate 继续 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox pinned driver overlay ASan/UBSan verification pass（2026-12-26）

- 用户在固定 upstream driver clone（HEAD `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`）对应的 overlay standalone harness 上完成独立 Debug sanitizer 验证：CMake configure 成功（rc=0），测试目标构建成功（rc=0）；启用 AddressSanitizer、LeakSanitizer 与 UndefinedBehaviorSanitizer halt-on-error 后，`livox_pinned_driver_primitives_tests` **1/1 PASS**（rc=0），未报告 sanitizer 错误。
- 与此前 Release `ctest --repeat until-fail:20` 的 **20/20 PASS** 合并记录：当前实际 overlay 的 queue/semaphore primitives 已有 Release 重复测试及 ASan/UBSan 证据。证据范围仍是独立 CMake harness 编译实际 overlay 的 `ldq.cpp` / `semaphore.cpp`，不是完整 ROS2 driver build、ThreadSanitizer、SDK callback drain、no-data driver runtime shutdown 或真实 MID-360 验证。
- 用户执行 `colcon list --base-paths`，识别出 `livox_ros_driver2`（CMake）；该 pinned checkout 没有标准 `package.xml`，但有顶层 `CMakeLists.txt` 与 `build.sh`。因此不能直接假设普通 colcon package build 路径，需先只读审阅 CMake、`build.sh`、`package_ROS2.xml` 与 ROS2/SDK 依赖，再确定隔离构建命令。
- 下一步：只读打印上述构建入口和依赖配置；随后在当前 fresh clone 中使用独立 build/install/log base 构建 ROS2 Jazzy driver。不要运行会覆盖默认 `/usr/local` 或修改系统 SDK 的未经审阅脚本；两个既有 driver checkout 与原始 SDK checkout 保持不变。SDK callback in-flight drain contract 仍未确认；`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox ROS2 driver full Release build + no-device shutdown verification（2026-12-26 / v0.3.527）

- 用户在独立 staging 工作区 `~/workspace/livox_driver2_patch0001_staging_20261226`，以固定 upstream driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 和 queue/shutdown overlay 完成 ROS 2 Jazzy Release 全包构建：`colcon build --packages-select livox_ros_driver2` 成功（1 package，约 24.2s，rc=0）。构建使用隔离 build/install/log base 与 `/usr/local` SDK；CMakeCache 确认 SDK include/library 来自 `/usr/local`。生成 shared library 与 ROS2 node executable。
- 已验证 staging install overlay 可被 ROS2 正确解析；`ros2 pkg prefix livox_ros_driver2` 指向 staging install。driver .so 的 `ldd` 中 SDK 解析到 `/usr/local/lib/liblivox_lidar_sdk_shared.so`，ROS 与 generated message typesupport 依赖均解析到预期 Jazzy/staging 路径，没有观察到旧 underlay driver library 被加载。该 /usr/local SDK 未导出 Verify18 的 `QueryLivoxLidarInternalInfoWithSize` 扩展符号，但当前 driver 构建路径只使用普通 SDK init/uninit API。
- 对配置解析、LdsLidar Init/Start/DeInit、Lds constructor、DriverNode destructor、Lddc poll/PrepareExit 与析构进行源码核查：最小配置只需 `lidar_summary_info.lidar_type`；当值为 0 时跳过 Livox SDK init/start/uninit 分支。DriverNode destructor 调用 RequestExit、设置 exit promise 并 join 两个 poll threads；Lds::RequestExit 设置退出标志并 Close 两个 semaphore；poll 的 Wait 返回 closed 后退出。
- 用户在 staging 目录创建 `no_device_config.json`（`lidar_type: 0`），使用 `ROS_DOMAIN_ID=101` 启动 staging ROS2 node，运行约 8 秒后由 GNU timeout 发出 SIGINT。日志确认 `config lidar type: 0`、`Init lds lidar success!`、rclcpp SIGINT handler，以及随后 `lddc destory` 和 `lds destory`；没有出现 SDK init/uninit 或 DeInit “not initialized”错误日志。命令返回 `timeout_run_rc=124`，这是 timeout 到达期限的返回码，不能单独解释为进程异常；析构日志紧随 SIGINT，支持 graceful destructor path 完成。
- **验证范围**：Ubuntu 24.04 / x86-64 / ROS 2 Jazzy / Release staging install；完整 ROS2 driver package build 与一次 no-device SIGINT shutdown 路径通过。尚未进行多轮运行压力测试、ThreadSanitizer、真实设备断连/数据流 shutdown、SDK callback in-flight drain 语义验证或 MID-360 实机测试。SDK `LivoxLidarSdkUninit()` 是否等待全部 callback 完成仍未知；driver ingress mutex 屏障不能代替 SDK 全局 callback quiescence。LdsLidar::DeInitLdsLidar 未将 `is_initialized_` 复位，重复 DeInit/重新初始化语义仍需审查。
- 下一步：审阅 SDK pinned source 中 `LivoxLidarSdkUninit` 到 callback worker/UDP receive threads 的停止与 join 路径，明确回调排空保证；再设计 deterministic in-flight callback shutdown test。暂不接入 metadata sample association / companion ROS2 messages，除非 SDK 生命周期与 ingress barrier 的安全边界明确。metadata admission 仍关闭（`sample_admission_allowed=false`），Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion；VM 证据不替代 ARM64/Orin、真实 MID-360 或 Lite3 硬件验证。


## Livox SDK2 Uninit callback-drain audit: DeviceManager IOThread lifetime defect confirmed（2026-12-26）

- 用户对固定 SDK2 v1.3.1 Verify15 源码（基于 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，含 Verify18 size-aware ACK patch）完成只读检查。
- `DeviceManager::GetInstance()` 返回函数局部 static singleton；`detection_io_thread_`、`cmd_io_thread_`、`data_io_thread_` 是其 `shared_ptr<IOThread>` 成员。三个线程在 `Create*IOThread()` 中创建并 Start。
- `DeviceManager::Destory()` 对 socket 调用异步 `IOLoop::RemoveDelegate()`，关闭 socket、清理 channel/map、reset `comm_port_`，但没有显式 Join 三个 IOThread，也没有 reset 三个 thread shared_ptr。DeviceManager 析构函数仅再次调用 Destory；IOThread 析构中的 Join 因而不能证明在 SDK Uninit 返回前发生。
- `IOLoop::RemoveDelegate()` 通过 `PostTask()` 排队执行 `RemoveDelegateAsync`；IOLoop 在 Poll 返回后再执行 pending tasks。该 API 不是同步 callback drain barrier。
- `DataHandler::Handle()` 无锁读取并调用 point/IMU callback 与 client_data；`Set*Callback()` 和 `Destory()` 无相同同步保护。observer map 虽由 mutex 保护，但 Handle 持锁执行 observer callback，存在 callback 重入 observer API 的死锁风险。
- `GeneralCommandHandler::Destory()` reset `comm_port_` 并清理 handler/callback state；`Handler()` 使用 comm_port_，`LivoxLidarInfoChange()` 读取并调用 info-change callback/client_data，而 setter 与 Destory 对这些成员没有统一同步。若 IO callback 与 Destory 并发，存在数据竞争/生命周期风险。
- 结合此前已审阅的 `LivoxLidarSdkUninit()` 顺序（先 LoggerManager::Destory，再 DeviceManager::Destory，随后 DataHandler::Destory 与 GeneralCommandHandler::Destory），当前源码没有建立“先停止并 Join 全部 SDK IO callback 线程，再销毁 callback handlers/logger”的关闭屏障。结论为**源码级 callback-drain 缺陷/未安全关闭**；不宣称每次必现崩溃，也不把静态审计等同于运行时复现。
- 这使此前 driver `Lds::RequestExit()` ingress mutex/semaphore 保护的范围更加明确：只保护 driver Storage ingress 与 poll waiter，不构成 SDK 全局 callback quiescence。此前一次 no-device SIGINT 测试不覆盖 SDK 已启动且有在途 UDP/command callbacks 的关闭场景。
- **下一步 P0：**在独立 SDK overlay 中修复关闭顺序与 IOThread 生命周期：先阻止新回调/关闭 socket，再确保所有 SDK IO loops 停止并 Join、在途 OnData 完成，之后才销毁 DataHandler、GeneralCommandHandler、Logger；同时为 callback function/client_data 的注册、读取、撤销建立一致的同步/在途计数语义，避免在持锁状态执行用户回调造成重入死锁。新增 deterministic in-flight callback shutdown tests，并在 fresh pinned SDK clone 上做 Release、ASan/UBSan、ThreadSanitizer（若环境支持）验证。不要修改用户现有 SDK/driver checkout；在该屏障完成前 `sample_admission_allowed=false`，Point-LIO OutputGate 继续 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 callback-drain patch candidate prepared（2026-12-26）

- Added `navigation/livox_session_probe/patches/0002-sdk2-v1.3.1-callback-drain.patch`, targeting exact SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`; it is designed to apply after existing patch 0001 (size-aware callback + packet bounds).
- Patch candidate adds idempotent `ThreadBase::Join()`, `IOThread::StopAndJoin()` with one-time poll-resource teardown, and explicit stop/join/reset of DeviceManager's discovery + three IO thread owners before shared state is cleared.
- SDK Uninit is reordered into LoggerManager prepare (best-effort stop logger requests while sockets still work) -> DeviceManager thread/callback drain -> LoggerManager final destroy -> DataHandler destroy -> GeneralCommandHandler destroy. Logger device metadata accesses involved in prepare are protected by a dedicated mutex.
- Added opt-in POSIX regression test `sdk_core/tests/io_thread_shutdown_test.cpp`: a socketpair event enters a blocking OnData callback; a concurrent StopAndJoin must wait until release; repeated StopAndJoin is checked. Test is wired under existing `LIVOX_SDK_BUILD_TESTS` option added by patch 0001.
- Patch is **not yet applied, built, or tested**. It is an implementation candidate only. Next verification must use a fresh isolated clone at the exact pin, apply patch 0001 then 0002 with `git apply --check`, build Release and Debug ASan/UBSan, and run all SDK CTests repeatedly. Then run ThreadSanitizer if available and an isolated no-device / synthetic callback shutdown stress harness. No real MID-360 evidence.
- Static audit limitations remain: this barrier covers callbacks executed on DeviceManager's three IOThread loops and discovery worker; it does not establish safety for concurrent external API calls during Uninit or unrelated SDK-managed worker threads. Application must stop public API calls and call Uninit before process teardown. `sample_admission_allowed=false`; Point-LIO OutputGate remains Closed.


## Livox SDK2 callback-drain patch format correction（2026-12-26）

- 用户在全新 SDK2 clone 上确认固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，Patch 0001 检查与应用成功；Patch 0002 首次 `git apply --check` 在第 165 行报 `corrupt patch`，因此没有应用 Patch 0002，也没有开始构建。
- 根因定位为 Patch 0002 多个 unified-diff hunk header 的旧/新行数与实际 hunk 内容不一致。已按每个 hunk 的 context/add/delete 行重新计算计数，并更新 `0002-sdk2-v1.3.1-callback-drain.patch`；修复提交 `f830e0cc5431aee30fe4bc01fc736ab29c11cb38`。
- **修复后尚未由用户 VM 重新执行 `git apply --check`**。下一步先拉取该提交，在现有隔离 clone（已应用 Patch 0001、未应用 Patch 0002）仅执行 Patch 0002 check；若通过再 apply、`git diff --check`，并复核完整 diff。此阶段不 build，直到补丁应用与源码审查通过。


- 后续复查发现前次计数修正仍保留一个没有任何新增/删除行的 context-only hunk（仅用于定位 `DeviceManager::Destory()` 中未修改的尾部代码），该 hunk 没有补丁意义且触发 Git parser 在下一个 `diff --git` 边界报告 corrupt patch。已从 Patch 0002 删除该 no-op hunk，提交 `8ea3193d013ae7c25b1c350a0f422e5abd2bf71f`。此修订仍待用户 VM `git apply --check` 验证；不得视为补丁已通过。


## Livox SDK2 callback-drain patch logger hunk correction（2026-12-26）

- 用户拉取 `e60e732f1` 后，Patch 0002 的 `git apply --stat` 已通过，说明 unified-diff 文件可解析；但 `git apply --check` 在固定 SDK pin 的 `sdk_core/logger_handler/logger_manager.cpp:284` 失败，补丁未应用、未构建。
- 对照 SDK pin 源码确认问题不在 upstream 文件漂移，而在 Patch 0002 将 `StopAllLogger()` 的修改与位于文件后部的 `LoggerManager::Destory()` / `PrepareForShutdown()` 修改错误地合并进同一 hunk，并残留一段顺序错误的重复 StopAllLogger 删除 hunk。
- 已重新拆分为独立 hunk：只在 `StopAllLogger()` 内快照设备 handle；在真实 `Destory()` 定义前单独插入 `PrepareForShutdown()`；在 `Destory()` 开头调用 Prepare；在 handlers 清理后正确移除旧的 `StopAllLogger()` 调用。重新核对各 hunk 的增删/上下文行数，修订提交 `503efde3f4bcffa9325378ced96cff949e1ab29b`。
- 此修订仍未由用户 VM 验证。下一步只拉取 `nav` 并执行 `git apply --stat` 与 `git apply --check`；只有两者均通过，才 apply Patch 0002、`git diff --check` 并审阅实际源码 diff。**不得在补丁应用和源码复核前 build。**

## Livox SDK2 callback-drain patch source review correction（2026-12-26）

- 用户 VM 已确认 Patch 0002 可解析并可应用（此前 git apply --stat 与 git apply --check 均 rc=0），但应用后 git diff --check 因 logger_manager.cpp EOF 空行返回 rc=2。
- 对应用后的实际 diff 进行审查，发现 LoggerManager::PrepareForShutdown() 被插入 namespace livox::lidar 结束之后，属于成员函数定义命名空间错误，不能进入构建。已修订 patch：把函数定义移到 LoggerManager::Destory() 之前的 namespace 内，并移除新增源文件/补丁尾部多余空行。
- 回归测试的 stopper 启动同步改为 mutex/condition_variable 握手，并采用 50ms bounded wait 观察阻塞回调期间 StopAndJoin() 是否提前完成。该测试仍属于有界时序回归检查，不是形式化的调度证明；实际执行结果待 VM。
- 修订提交：739db8b8fde824a178d127e6f0dfe91334e7da21（namespace/EOF 修正）；4bc0d0766157cd463eb000134040f3ed21f180d3（测试同步与 hunk 计数修正）。
- 当前状态：最新补丁尚未由用户 VM 拉取、检查或应用；没有构建/测试证据。下一步用户 pull 最新 nav 后，在已应用 Patch 0001+旧版 Patch 0002 的隔离 SDK clone 中，先检查工作区与新旧 patch 的差异。因为旧版 Patch 0002 已应用，不能直接对同一工作区重复 apply 新版；应先在独立 clone 或用 git diff 回退仅 Patch 0002 的改动（保留 Patch 0001），再按最新 Patch 0002 重新 git apply --check、apply、git diff --check 和审阅。未经审阅不构建。SDK callback-drain 是否完整覆盖所有 SDK 回调路径仍未证明，Point-LIO OutputGate 保持 Closed，sample_admission_allowed=false。


## Livox SDK2 callback-drain patch unified-diff parser repair（2026-12-26）

- 用户已成功撤销此前应用的旧版 Patch 0002；git apply --reverse --check 与 reverse apply 均 rc=0，当前隔离 SDK clone 保留 Patch 0001 的修改与测试文件，Patch 0002 未应用。
- 新版 Patch 0002 在用户 VM 的 git apply --stat / --check 均于第 266 行报告 corrupt patch；检查发现残留一个空的 no-op hunk，且部分 hunk 行数需重新核对。
- 已删除 no-op hunk，并逐个按 unified-diff context/add/delete 行重新计算 hunk 头计数；最新修订提交 f6613407faa07c41af08965ae7a82f6096e4e9d1。重新解析确认所有 hunk 的声明行数与实际内容一致。
- 此次修订尚待用户 VM 拉取后验证 git apply --stat 与 git apply --check。检查通过、apply、git diff --check 和源代码复核完成前，不开始构建或测试。


## Livox SDK2 callback-drain patch logger context fix（2026-12-26）

- 用户 VM 已确认修订版 Patch 0002 可由 git apply --stat 解析，但 git apply --check 仅在 logger_manager.cpp:335 失败；补丁没有应用。
- 对照精确 SDK2 pin 的原始 logger_manager.cpp，定位为上下文字符串中的换行转义多了一层反斜杠：补丁写成双反斜杠，而上游源码是单反斜杠，导致该行无法匹配。已修复 Patch 0002，提交 0a14427184fd5f9f15485f0a80203fc5a05f7192。
- 下一步用户 pull 后，在仍处于 Patch 0001-only 的隔离 clone 上重跑 git apply --stat 与 git apply --check。若通过，再 apply 并执行 git diff --check 与源码审查；尚无 Patch 0002 应用/构建/测试证据。

### Patch 0002 logger hunk context correction
- VM verification confirmed SDK checkout's `logger_manager.cpp` exactly matches pinned HEAD and Patch 0001 does not touch it. `git apply --check --verbose` reached only the Patch 0002 logger callback context and failed while matching the escaped C++ string literal at line 335; `--recount` is not applicable to the new-file patch and reports a dependency error.
- Corrected Patch 0002 to insert `PrepareForShutdown()` immediately before the unique `LoggerManager::Destory()` definition, avoiding the escaped string literal entirely. This is a patch-context-only correction; Patch 0002 remains unapplied and unbuilt pending VM re-check.



## Livox SDK2 callback-drain patch parser correction (2026-12-26 / v0.3.532)

- 用户 VM 拉取 commit `cdd6bdcbf` 后，Patch 0002 的 `git apply --stat` 与 `git apply --check` 均在第 262 行报告 `corrupt patch`；Patch 0002 没有应用，SDK 工作区没有因该操作产生变化。
- 对 Patch 0002 的全部 unified-diff hunks 重新逐行核对，发现 `logger_manager.cpp` 中 `PrepareForShutdown()` 插入 hunk 声明新增 10 行，实际新增 11 行。已将 hunk header 从 `@@ -340,1 +340,10 @@` 修正为 `@@ -340,1 +340,11 @@`。
- 修订提交：`26481c86f64aae18dc2f21de657f5cfe70f0ed51`。下一步用户 pull 后只重跑 `git apply --stat` 与 `git apply --check --verbose`；若解析与上下文检查通过，再进行 apply、diff-check 和完整源码审查。仍未构建或测试 Patch 0002。


## Livox SDK2 callback-drain patch: failed-init rollback and discovery ordering（2026-12-26 / v0.3.533）

- 固定 SDK2 pin f5d9375f84efe2b15bc0a052d3e18482ed13adf4 的源码审计确认：LivoxLidarSdkInit() 在配置参数无效、配置解析失败、参数校验失败或 DeviceManager::Init() 失败时直接返回；is_initialized 只在完整成功后置 true，原 Uninit() 因而提前返回，可能遗留部分初始化 manager / IO threads。
- Patch 0002 增加 CleanupSdkAfterInitFailure()：停止并 join discovery worker，best-effort 准备 logger 停止请求，销毁 DeviceManager（排空 IO loops），随后销毁 LoggerManager、DataHandler、GeneralCommandHandler 并释放 SDK logger；Windows 路径在 WSAStartup 成功后也执行 WSACleanup。所有 Init 失败出口均走该回滚。
- 新增 DeviceManager::StopDetection()；两个 Init 路径均先清除停止标志再创建 discovery worker；正常 Uninit() 先停止 discovery，再发送 logger stop 请求，避免 discovery 在 logger 设备快照后继续注册设备。
- LoggerManager::Init() 重置 shutdown/destroy/cycle-delete 状态，支持失败回滚后的重新初始化。
- 该变更仍只是补丁源码，尚未在用户隔离 SDK clone 中 reverse/apply、编译或测试。必须先验证 git apply --stat / --check、实际 apply、git diff --check 和逐文件审阅，再进入构建。
- SDK 外部调用方仍须在 LivoxLidarSdkUninit() 前停止其他 SDK API 调用；本补丁不承诺并发 Uninit/API 调用安全。Point-LIO admission 仍关闭，sample_admission_allowed=false，OutputGate 保持 Closed。


## Livox SDK2 callback-drain patch logger Init anchor correction（2026-12-27 / v0.3.534）

- 用户在全新 verify3 clone 固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 上确认 Patch 0001 check/apply 均 rc=0；Patch 0002 的 `git apply --stat` 可解析，但 `git apply --check` 在 `logger_manager.cpp` 的 `LoggerManager::Init()` 锚点失败。Patch 0002 未应用，不能构建。
- 对照 GitHub 上该精确 pin 的原始文件，`LoggerManager::Init()` 定义位于第 69 行；Patch 0002 原 hunk 却声明从第 71 行开始，导致锚点位置不正确。已将 hunk 改为 `@@ -69,1 +70,4 @@`，新增状态重置行仍紧跟函数签名，提交 `ceed88a847386cb70fa8a2b754c72a852043e814`。
- 下一步在**新的独立 verify4 clone** 中重新从 pin 开始，依次应用 Patch 0001，再检查 Patch 0002 的 `--stat` / `--check --verbose`；不得在 verify3 目录重复应用。通过后再 apply、`git diff --check`、reverse-check 和逐文件审阅。尚无 Patch 0002 应用、编译或测试证据。
- 源码审计另确认 SDK Init 在 Windows 上先成功执行 WSAStartup 才进入 InitLogger 和后续失败分支，因此当前 Cleanup helper 的 WSACleanup 调用只覆盖 WSAStartup 成功后的失败路径；WSAStartup 自身失败仍走原始直接返回。
- 所有回调排空、并发 Uninit/API 调用、硬件数据路径仍未被验证；Point-LIO admission 继续关闭，`sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain patch logger Init multi-line context repair（2026-12-27 / v0.3.535）

- 用户在新建 verify4 clone 上再次确认：Patch 0001 check/apply 均 rc=0；Patch 0002 可解析（`git apply --stat` rc=0），但 `git apply --check --verbose` 仍仅在 `LoggerManager::Init()` hunk 匹配失败。Patch 0002 未应用，未构建。
- 上一轮仅调整 hunk 行号未解决匹配；现将该 hunk 扩展为函数签名 + 函数体开头的多行上下文，并将三个生命周期状态重置插入函数开头，提交 `d82066d2ac13c20f19b72122958a1b6aedb061db`。
- 下一步必须使用全新 verify5 clone（verify4 保留为证据现场），固定相同 SDK pin，先应用 Patch 0001，再执行 Patch 0002 `--stat` 与 `--check --verbose`。通过后才 apply、diff-check、reverse-check 和源码审阅。仍无 Patch 0002 build/test 证据。
- Point-LIO admission 保持关闭，`sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain patch unified-diff count repair（2026-12-27 / v0.3.536）

- 用户在 verify5 固定 SDK2 pin clone 上确认 Patch 0001 check/apply 均 rc=0；Patch 0002 在 `git apply --stat` 阶段即报 `corrupt patch at line 237`，未进入上下文匹配，也未应用/构建。
- 逐个核对 unified-diff hunk 发现 logger_manager.cpp 的 Init hunk 实际含 3 行旧上下文、6 行新内容，头部却声明 4/7 行。已修正为 `@@ -69,3 +70,6 @@`，提交 `3144949cf40cf95917625f2fd9366a3891b7ccb8`。其余 hunk 的声明计数核对一致；新文件 hunk 与末尾 hunk 的空行边界不属于 hunk 内容。
- 下一步使用全新 verify6 clone，重新应用 Patch 0001，再执行 Patch 0002 `--stat` / `--check --verbose`。只有解析和上下文检查均通过后才 apply 并审阅。无 Patch 0002 build/test 证据。
- Point-LIO admission 保持关闭，`sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain Patch 0002 apply verified（2026-12-27 / v0.3.537）

- 用户在全新 verify6 clone（SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`）确认 Patch 0001 `git apply --check` / apply 均 rc=0。
- Patch 0002 `git apply --stat`、`git apply --check --verbose`、apply、`git diff --check`、`git apply --reverse --check` 均 rc=0；10 个文件的 16 个 hunks 匹配成功（部分有偏移）；LoggerManager::Init 三个 lifecycle flag reset 已落在函数体内。
- 静态审查确认 IOLoop 单次 Loop 在 Poll 返回后会执行已排队任务，IOThread Join 等待当前 Loop 退出；DeviceManager 先排队 RemoveDelegate，再 join detection/cmd/data 三个 IO worker，然后才关闭 sockets/清理对象；检测线程先停止并 join。LoggerManager 的 devices_info map 访问已加 mutex；handlers_ 的回调访问依赖单一 command IO worker 串行执行，并且 Destory 在该 worker join 后进行。外部 SDK API 调用不得与 Uninit 并发，当前 patch 未提供该类并发保护。
- IOThread::Init 的 PollCreate 失败路径仍依赖 backend 对失败初始化的资源处理；Epoll PollCreate 只有 epoll_create 成功后才执行 WakeUpInit，失败时没有建立 epoll/wakeup 资源。后续如加入故障注入，应覆盖 Init 失败与部分 worker 创建失败。
- 新增 socketpair 阻塞 OnData synthetic test，属于时间窗回归测试（50ms），不是对所有 SDK callback 的形式化证明。
- 当前状态：Patch 0002 已应用、diff clean；尚未编译、尚未执行 CTest、ASan/UBSan 或 TSan；未进行 Windows/真实 MID-360 验证。OutputGate 保持 Closed，sample admission remains disabled。


## Livox SDK2 callback-drain Release build and CTest root discovery correction（2026-12-27 / v0.3.538）

- 用户在 verify6 的固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 上，按 Patch 0001 + Patch 0002 应用后的源码完成 Release configure 与完整 SDK/samples/test executable build；configure、build 均 rc=0。静态库、动态库、samples，以及 `livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test` 均成功编译。
- 用户在 build 根目录运行 `ctest -N` 得到 `Total Tests: 0`，repeat 与 shutdown test 命令均显示 `No tests were found!!!`。因此本次没有任何 CTest 执行证据；ctest rc=0 只是“没有测试”而非通过。根因是 Patch 0001 在 `sdk_core/CMakeLists.txt` 子目录调用 `enable_testing()`，但 SDK 顶层 `CMakeLists.txt` 没有生成顶层 CTestTestfile，根目录 CTest 不会递归发现子目录测试。
- 已修订 Patch 0001，在 SDK 顶层 `CMakeLists.txt` 加入 `enable_testing()`，保持现有 `LIVOX_SDK_BUILD_TESTS` 开关与 SDK 源码逻辑不变；提交 `751eefcbfa67fe4faa80d153cb37c62b6c7793f2`。该 patch 修订尚待用户在**全新 SDK pin clone** 上验证应用、重新 configure/build 和 CTest 发现/执行。
- 当前验证结论：Release compile/build PASS；CTest NOT RUN（0 tests discovered）；callback-drain runtime correctness 尚未由测试证明。下一步应先用全新 clone 应用修订 Patch 0001、Patch 0002，确认根目录 `ctest -N` 能发现 3 项测试，再运行全部测试并重复；之后再做 Debug ASan/UBSan 与可用时的 TSan。无真实 MID-360/Windows/Orin 证据；Point-LIO admission 继续关闭，`sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain verify8 Release build and CTest discovery（2026-12-27 / v0.3.539）

- 用户在全新 verify8 clone 对固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 执行 Patch 0001 与 Patch 0002 检查；Patch 0001 check/apply 通过，Patch 0002 `git apply --check --verbose` 的全部列出 hunks 均成功，随后工作树出现两组补丁预期的修改和 `sdk_core/tests/io_thread_shutdown_test.cpp`。
- 用户完成 Release configure 与完整 SDK/samples/test executable build，均显示成功（`configure_ok=1`、`build_ok=1`）。编译包含 shared/static SDK、samples，以及 protocol bounds、command-handler ACK、IO-thread shutdown 三个测试可执行文件。
- 关键进展：build 根目录 `ctest -N` 现已发现 **3 项测试**（`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`），修复了此前 CTest 根目录发现 0 项的问题。
- 本轮日志在 CTest discovery 后结束，没有出现实际 CTest 执行结果；因此三个测试均为 **built + discovered，NOT RUN**，不得记作 pass。日志第 4 节另出现 `git apply` 在 `sdk_core/CMakeLists.txt:145` 的 integrity error，但该节未保留足够命令上下文以确定具体是哪条 post-apply 检查；不能据此宣称 reverse-check 或 patch integrity 通过。下一步在现有 verify8 工作树先明确检查 `git diff --check`、Patch 0002 reverse-check 与关键 CMake diff，再执行 CTest repeat。
- Release build 中 spdlog `char8_t` 与 RapidJSON pragma 等既有兼容性 warnings 非致命；构建完成。
- 当前证据仅为固定 pin 的 x86 VM Release build 与测试发现；无 CTest 运行、ASan/UBSan、TSan、真实 MID-360、Windows 或 Orin 证据。Point-LIO admission 继续关闭，`sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain verify8 Release CTest execution（2026-12-27 / v0.3.540）

- 用户在 verify8 固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 的现有工作树上补充确认：`git diff --check` rc=0；Patch 0002 `git apply --reverse --check` rc=0，说明 Patch 0002 已应用且可反向识别。
- 审阅 `sdk_core/CMakeLists.txt` diff，确认三个回归测试目标和 `add_test` 注册均存在；build 根目录 `ctest -N` 发现 3 项测试：protocol bounds、command-handler ACK dispatch、IO-thread shutdown。
- 用户随后执行 `ctest --test-dir "$BUILD" --output-on-failure --repeat until-fail:20`，最终 **100% tests passed, 0 tests failed out of 3**；三项测试各重复 20 次，共 **60 次成功执行**，总耗时约 1.24s。IO-thread shutdown synthetic test 每次约 0.05s。
- 因此此前 v0.3.539 的“测试已发现但 NOT RUN”状态已更新为：固定 SDK2 pin + Patch 0001/0002 的 x86-64 VM Release build PASS；CTest discovery PASS；3/3 测试重复 20 轮 PASS；Patch 0002 reverse-check 与工作树 diff-check PASS。
- 本轮测试证据只覆盖三个已注册的合成/回归测试；IO-thread shutdown 测试验证阻塞 OnData callback 场景下 StopAndJoin 等待回调退出，不等于所有 SDK callback 路径或外部 API 并发调用安全的证明。尚未完成 Debug ASan/UBSan、TSan、Windows、真实 MID-360 UDP/关机循环或 Orin 验证。
- `log/log185.txt` 中包含一次针对 `sdk_core/CMakeLists.txt:145` 的 patch integrity error 输出，但日志命令拼接/上下文不完整；用户随后单独给出的明确结果是 `git diff --check` 与 Patch 0002 reverse-check 均 rc=0。保留该日志异常作为待解释的历史输出，不覆盖已确认的当前工作树检查结果，也不据此声称 Patch 0001 reverse-check 通过。
- 下一步：在同一 verify8 工作树配置独立 Debug ASan/UBSan build，先确认测试发现仍为 3 项，再完整构建并运行三项测试；若通过，再进行 TSan（若当前工具链/平台支持）。不进入真实数据 admission；Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain verify8 TSan runtime blocked（2026-12-27 / v0.3.543）

- 用户在 verify8 固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 工作树中，确认 Patch 0002 reverse-check 与源码 diff-check 均通过；使用独立 `build-tsan-audit1` 目录配置 GCC ThreadSanitizer Debug 构建。
- TSan CMake configure rc=0；完整 SDK、shared/static library、samples 与三个测试可执行文件均构建成功，build rc=0；CTest 正确发现 protocol bounds、command-handler ACK、IO-thread shutdown 三项测试。
- 实际运行三项测试均在启动约 0.01–0.02 秒时被 TSan runtime 终止，错误均为 `FATAL: ThreadSanitizer: unexpected memory mapping`；CTest 0/3，rc=8。该错误发生在测试逻辑开始前，当前 VM 的 TSan runtime/地址空间布局不兼容；**不能解释为代码数据竞争，也不能记作 TSan 通过或发现 race**。本轮只证明 TSan-instrumented SDK 与测试可编译链接，未获得有效动态 race 检测结果。
- 既有 verify8 Release 与 Debug ASan/UBSan 证据不受影响：各三项 CTest 每项重复 20 次通过（Release 60 + ASan/UBSan 60 次）。TSan 需在支持的宿主/容器/内核地址空间配置或兼容工具链上另行执行；不建议在当前 VM 无变化地重复同一运行。
- 本轮复核 Patch 0002 的线程所有权：正常 logger 收包路径由单一 cmd IO worker 调用，handlers_ 在三个 IO worker join 后才销毁；devices_info_ 使用 mutex，LoggerStopCallback 只修改该 map。仍有明确调用前置条件：外部控制线程串行调用 Uninit；不得从 SDK callback 内 self-join，也不得多个应用线程并发调用 Uninit。StopAndJoin 的顺序重复调用有测试，竞争并发调用没有保护。
- 初始化失败路径复核：CreateIOThread 的阶段失败发生在 socket/channel 创建之前；CreateChannel 部分失败发生在三个 IO worker 成功创建之后，因此当前 DeviceManager::Destory 的线程/通道清理顺序有相应对象基础。当前没有逐阶段故障注入证据。Linux epoll PollCreate 的显式 false 路径在 epoll_create 失败时尚未建立后续资源；不能据此声称已发现 PollCreate 失败泄漏。WakeUpInit 对 pipe/PollSetAdd 失败结果的处理仍需独立审计/故障注入。
- 状态边界：Patch 0002 仍是 x86 Linux callback-drain 候选；没有 TSan race-free 证明、真实 MID-360 停流/关机压力测试、Windows 或 ARM64/Orin 证据。Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 callback-drain follow-up: wakeup initialization failure propagation audit（2026-12-27 / v0.3.544）

- 对固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 的原始源码继续审计：`MultipleIOBase::WakeUpInit()` 当前为 void，调用 `WakeUpPipe::PipeCreate()` 后未检查返回值，随后调用 `PollSetAdd()` 也未检查返回值。
- Linux `MultipleIOEpoll::PollCreate()` 在 `epoll_create()` 成功后分配 pollset 并调用上述 WakeUpInit，然后无条件返回 true。因此 pipe 创建失败或 wake fd epoll 注册失败时，IOLoop/IOThread 仍可能被视为初始化成功，但 PostTask 的唤醒路径并未建立。这是一个已由源码定位的初始化失败传播缺口；尚未做故障注入或运行时复现。
- `WakeUpUninit()` 还假设 `wake_up_pipe_` 非空并直接取其 fd；失败回滚需先建立明确的“pipe 已创建/已注册”状态，避免对部分初始化对象执行无效移除或空指针访问。Linux epoll 路径应在 WakeUpInit 失败时撤销已创建的 epoll/pollset 资源并返回 false；其他 backend 的返回值传播也需同步审查，避免接口签名改变后出现行为不一致。
- README 已补充 SDK shutdown 调用前置条件：应用先停止所有外部 SDK API 调用；由单一外部控制线程调用 Uninit；不得从 SDK callback 内调用（可能 self-join），不得并发多线程调用 Uninit；callback-owned 状态须存活至 Uninit 返回。顺序重复 StopAndJoin 有合成测试，并发 StopAndJoin 未支持/未测试。
- 当前 Patch 0002 尚未修复 WakeUpInit 缺陷；本轮没有修改 SDK patch 内容，没有构建或测试。下一步先修复 bool 错误传播、partial-init rollback 与 WakeUpUninit 幂等性，再增加可注入 pipe-create / PollSetAdd 失败的 backend 测试，以及 IOThread/DeviceManager 分阶段初始化失败测试。不能把当前 Release/ASan/UBSan 通过结果外推为这些失败路径已覆盖。
- TSan 当前 VM 仍因 `unexpected memory mapping` 无法运行测试；Release 与 ASan/UBSan 既有结果保持有效但范围不变。无真实 MID-360、Windows、ARM64/Orin 证据。Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed。


## Livox SDK2 callback-drain wakeup init failure propagation patch revision（2026-12-27 / v0.3.545）

- 在 Patch 0002 末尾新增固定 SDK2 pin 的 source hunks：`MultipleIOBase::WakeUpInit()` 改为返回 bool；分别检查 `WakeUpPipe::PipeCreate()` 与 `PollSetAdd()`；任一失败均返回 false 并释放已创建的 wakeup pipe。
- `WakeUpUninit()` 增加空指针保护，并改为仅 reset unique_ptr、由 `WakeUpPipe` 析构函数关闭 descriptor，避免原路径显式 `PipeDestroy()` 后 unique_ptr reset 再次析构造成重复 close。
- epoll/poll/select/kqueue 的 `PollCreate()` 均检查 WakeUpInit 返回值；失败时回收各 backend 已分配的 pollset/epoll/kqueue 资源并返回 false。该改动是为覆盖不同编译后端，实际构建验证尚未执行。
- Patch 0002 更新提交：`60938a8f097d1cebc77de02885af6da202c15419`。目前只是将新 unified-diff hunks 写入补丁文件；尚未在固定 SDK pin clone 执行 `git apply --stat`、`git apply --check`、apply、diff-check、构建或测试。不能宣称该修复已生效。
- 下一步在新的独立 verify clone（避免覆盖 verify8 证据目录）固定 SDK pin，依次应用最新 Patch 0001 和最新 Patch 0002；先验证 patch parser/context，再检查实际 diff。若 apply 失败，保留现场并报告具体 hunk，不在原工作树盲目重试。通过后先编译，再为 PipeCreate/PollSetAdd 失败建立可控 fault-injection seam，覆盖各 backend PollCreate 回滚与 IOThread Init failure。
- README 已记录 shutdown API caller contract 与本次 patch-only 状态。外部 SDK API 必须在 Uninit 前停止；Uninit 由单一外部线程调用，不得从 SDK callback 内调用或并发调用。TSan 仍受当前 VM runtime mapping 错误阻断；sample admission=false，Point-LIO OutputGate 保持 Closed。


## Livox SDK2 wakeup init hunk context repair after verify9 check（2026-12-27 / v0.3.546）

- 用户在 verify9 固定 SDK2 pin clone 上确认 Patch 0001 check/apply 成功；Patch 0002 的既有 callback-drain hunks 均能匹配，但新增 wakeup backend hunks 全部在 `git apply --check --verbose` 阶段失败。Patch 0002 未应用，verify9 当前仍为 Patch 0001-only；没有构建。
- 对照精确 pin 原始源码发现上一版新增 wakeup unified-diff hunks 未带足够上下文，属于补丁生成错误，并非 pin 不匹配。已重新从该 pin 的原始文件生成六个文件的差异，加入三行上下文，修正实际旧/新行计数，并保持其余 Patch 0002 callback-drain 内容不变。
- 修订 Patch 0002 提交：`6b4662121e76e55267836b3e21819893cdf849fa`。新 hunk 目标仍为：WakeUpInit 返回 bool、检查 pipe create/PollSetAdd、WakeUpUninit 空指针安全且避免重复 PipeDestroy、epoll/poll/select/kqueue PollCreate 传播失败并回收部分资源。
- 该次重新生成只做了源码文本差异构造与补丁文件更新，**尚未**在 VM 验证 `git apply --stat` / `git apply --check`。下一步在 verify9 的 Patch 0001-only 工作树上拉取最新 nav 后，只运行 Patch 0002 stat/check；通过后再 apply、diff-check、review。若仍失败，不强制应用，不构建。
- TSan 仍未能在当前 VM 启动（unexpected memory mapping）；既有 Release 与 ASan/UBSan 结果范围不变。Point-LIO admission 仍 false，OutputGate 保持 Closed。


## Livox SDK2 callback-drain verify9 wakeup patch applied and Release build（2026-12-27 / v0.3.547）

- 用户上传 `log/log188.txt`。verify9 工作树 SDK HEAD 为固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`；源文件状态包含 Patch 0001 与 Patch 0002 涉及的修改，且 `git diff --check` 未报告错误。尤其 `multiple_io_base`、epoll、poll、select、kqueue 等 wakeup 初始化传播文件均已修改，表明修订后的 Patch 0002 已进入工作树；本日志没有保留 apply/check/reverse-check 命令的完整前置输出，因此不单独据此记录 Patch 0002 apply-check 或 reverse-check 通过。
- Release CMake configure rc=0，完整 SDK/shared+static libraries 与 samples build rc=0。编译出现 spdlog `char8_t`、RapidJSON pragma 等兼容性 warning，但无构建失败。
- 本轮 CMake configure 命令只设置 `CMAKE_BUILD_TYPE=Release`，没有设置 `-DLIVOX_SDK_BUILD_TESTS=ON`；该选项默认 OFF。因此 build 未包含三个 SDK regression test targets，根目录 `ctest -N` 显示 `Total Tests: 0`，重复测试命令输出 `No tests were found!!!`。CTest 返回 rc=0 只是无测试可运行，**不能记作测试通过**。
- 下一步在现有 verify9 源码工作树和独立 build 目录中重新 configure，明确添加 `-DLIVOX_SDK_BUILD_TESTS=ON`，再 build；首先要求 `ctest -N` 发现 protocol bounds、command-handler ACK dispatch、IO-thread shutdown 三项测试，随后执行 `ctest --output-on-failure --repeat until-fail:20`。不要重新 apply 已经进入工作树的补丁，也不要删除现有 build/source 数据。
- 本轮仅有 x86-64 VM Release 编译证据；没有新增 CTest、ASan/UBSan、TSan（当前 VM 仍有 unexpected memory mapping 阻断）、真实 MID-360/Windows/ARM64/Orin 证据。SDK 调用方仍须在 Uninit 前停止外部 API 调用，由单一外部控制线程调用 Uninit；Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed。



## Livox SDK2 callback-drain verify9 Release CTest pass and overlapping patch reverse-check clarification（2026-12-27 / v0.3.548）

- 用户在 verify9 固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 工作树中，先执行 Patch 0001/0002 反向检查：Patch 0001 reverse-check 在 `sdk_core/CMakeLists.txt:145` 失败；Patch 0002 reverse-check rc=0；`git diff --check` rc=0。
- 该 Patch 0001 reverse-check 失败有明确的补丁重叠原因：Patch 0001 在 `sdk_core/CMakeLists.txt` 新增了两个测试目标及其 `if(LIVOX_SDK_BUILD_TESTS)` 块；Patch 0002 又在同一个块内追加 `livox_sdk_io_thread_shutdown_test`。因此 Patch 0002 保持应用状态时，Patch 0001 的反向 hunk 上下文已被 Patch 0002 扩展，不能独立反向匹配。它不是 Patch 0001 源码修改缺失的证据，也不等同于 Patch 0001 应用失败。当前可确认 Patch 0002 reverse-check 与整体 diff whitespace check 通过；不应把两个补丁的独立 reverse-check 都记录为通过。若需要严格分层验证，应在临时副本中先反向 Patch 0002，再反向检查 Patch 0001，避免修改当前证据工作树。
- 用户重新配置 Release build 时显式加入 `-DLIVOX_SDK_BUILD_TESTS=ON`，configure rc=0；SDK shared/static、samples 与三个测试目标全部 build rc=0。根目录 `ctest -N` 发现 3 项：protocol bounds、command-handler ACK dispatch、IO-thread shutdown。
- `ctest --output-on-failure --repeat until-fail:20` 最终 **100% tests passed, 0 tests failed out of 3**；每项各运行 20 次，共 **60 次成功执行**，总耗时约 1.24s。此前 verify9 的 “0 tests discovered” 是配置选项遗漏；本次才是实际测试执行证据。
- 当前验证范围：固定 SDK2 pin + Patch 0001/0002 的 x86-64 Linux VM Release 编译与三个合成测试重复执行通过。不能外推为所有 SDK callback 路径、外部 API 并发 Uninit、故障注入回滚、TSan race-free、Windows、真实 MID-360 或 ARM64/Orin 已验证。TSan 仍受当前 VM `unexpected memory mapping` 阻断。下一步优先对 WakeUpInit/PollSetAdd 失败传播建立可控 fault-injection 测试，并在临时副本核对补丁分层；不在当前证据工作树反复撤销/重放补丁。
- Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed；不启用真实样本 admission、不 reset/re-arm、不启动 Nav2 motion。



## Livox SDK2 verify9 patch layering confirmed in disposable copy（2026-12-27 / v0.3.549）

- 用户在独立副本 `livox_sdk2_patch_layer_check_verify9_20261227` 中执行分层撤销：Patch 0002 `git apply --reverse --check` rc=0，反向应用 rc=0；随后 Patch 0001 `git apply --reverse --check` rc=0；副本 `git diff --check` rc=0。由此确认两个补丁在当前固定 pin 和应用状态下按逆序可独立撤销。当前 verify9 主证据工作树未被撤销或重放。
- Patch 0002 反向应用输出的 trailing-whitespace warning 定位到补丁第 17 行的删除行：原始上游 `ThreadBase::Join()` 日志输出语句本身在行尾有空白。该行是 diff 的 `-` 行，反向应用时恢复原始上游行才触发提示；它不是本补丁新增到最终源码的尾随空白。临时副本最终 `git diff --check` rc=0，故不为消除提示而篡改精确匹配上游的删除行。
- 结论：Patch 0001/0002 的层叠依赖问题已通过 disposable-copy 逆序撤销验证解决；verify9 Release build 与 3 项 CTest ×20（60/60）结果保持有效。当前尚未验证 WakeUpInit/PollSetAdd 故障注入、所有 backend 编译运行、TSan、真实 MID-360、Windows 或 ARM64/Orin。Point-LIO admission 继续 false，OutputGate 继续 Closed。


## Livox SDK2 wakeup-init deterministic failure injection seam added to Patch 0002（2026-12-27 / v0.3.550）

- 在 Patch 0002 中增加内部测试注入点：`MultipleIOBase::CreateWakeUpPipe()` 默认创建生产 `WakeUpPipe`，可由测试派生类替换；`WakeUpPipe::PipeCreate()` 改为 virtual，以允许确定性注入创建失败。生产默认行为不变，接口仅位于 SDK 内部实现头文件。
- 新增 POSIX `wakeup_init_failure_test.cpp`，直接编译固定 pin 的 `multiple_io_base.cpp` 与 Unix `wake_up_pipe.cpp`，避免链接共享 SDK 后重复定义内部类实现。测试分别注入 PipeCreate 失败与 PollSetAdd 失败，要求 `WakeUpInit/PollCreate` 返回 false、pipe 对象恰好析构一次，并在后续重复 cleanup 时不重复释放。
- 将测试注册进 Patch 0001 建立、Patch 0002 扩展的 `LIVOX_SDK_BUILD_TESTS` / UNIX 测试块。修订提交序列：`9c93906e`（初次注入 seam/test）、`c52a1cd5`（测试注册块修正）、`8b14235f`（测试自包含编译源）、`15c54718`（修正新增测试 hunk 行数）。
- **当前仅修改了补丁文本和文档，尚未在固定 SDK2 pin clone 上执行 patch parse/apply/check、编译或测试。** 下一步在新的独立验证副本上应用 Patch 0001/0002，先检查 unified-diff parser 和 `git apply --check`；通过后检查最终 CMake 目标确实包含 `multiple_io_base.cpp` 与 Unix wakeup 源，再 Release build/CTest。
- 当前测试设计只覆盖 `MultipleIOBase::WakeUpInit()` 的两个失败分支、对象释放次数与重复 cleanup。它尚未实例化实际 epoll/poll/select/kqueue backend，不能证明 backend `PollCreate()` 资源回滚、IOThread::Init 失败传播或内核 fd 泄漏。后续应在此基础上单独覆盖实际 Linux epoll PollCreate 回滚；非 Linux backend 需在对应平台构建/测试。
- 既有 verify9 Release 3 项 CTest ×20（60/60）结果仍有效，但不覆盖新加测试。TSan 当前 VM 仍被 `unexpected memory mapping` 阻断；无真实 MID-360、Windows 或 ARM64/Orin 新证据。Point-LIO `sample_admission_allowed=false`，OutputGate 保持 Closed，不开放 admission、不 reset/re-arm、不启动 Nav2 motion。


## Patch 0002 unified-diff structural audit after fault-injection seam（2026-12-27 / v0.3.551）

- 为避免同一文件的两个重叠 hunk 在应用时发生上下文/偏移问题，将 `multiple_io_base.cpp` 的 WakeUpInit 修复与 `CreateWakeUpPipe()` 注入 seam 合并为一个相对固定 SDK pin 的完整文件差异；修正 `multiple_io_base.h` hunk 旧/新行数及 SDK CMake 测试块行数。
- 对 Patch 0002 所有 unified-diff hunk 做结构计数，逐项核对 header 声明的 old/new 行数与实际 ` ` / `+` / `-` 行数；当前全部匹配。最新补丁修订 commit：`7333a052423ddde54e9600d7718343f1e783051d`。该检查只证明 diff 文本计数一致，**不等于** `git apply --check` 已在固定 pin clone 通过。
- 下一步：在新的独立 SDK2 pin 验证目录应用 Patch 0001、Patch 0002；先执行 `git apply --stat` 与 `git apply --check`，不通过则停止并保留现场；通过后 apply，再做 `git diff --check`、检查 CMake 测试目标和源码差异。随后 Release build、CTest discovery 与 repeat。新加 WakeUpInit failure test 未有任何运行证据。
- 验证边界不变：既有 verify9 3 项 CTest ×20 的 60/60 结果不覆盖新增故障注入测试；当前 VM TSan `unexpected memory mapping` 阻断仍在；没有 backend rollback、真实 MID-360、Windows、ARM64/Orin 新证据。Point-LIO `sample_admission_allowed=false`，OutputGate Closed。

## Livox SDK2 wakeup fault test ASan/UBSan pass and real epoll rollback coverage added（2026-12-27 / v0.3.552）

- 用户上传 log/log190.txt。独立 verify workspace livox_sdk2_wakeup_fault_verify_20261227 的 Debug ASan/UBSan 配置 rc=0、完整 SDK/shared+static libraries、samples 与四项测试 build rc=0；ctest -N 发现 4 项测试：protocol bounds、command-handler ACK dispatch、IO-thread shutdown、wakeup init failure。ctest --output-on-failure --repeat until-fail:20：4/4 项各执行 20 次，共 80/80 成功，ctest_rc=0。因此当前 x86-64 Linux VM 已有新增抽象 MultipleIOBase PipeCreate/PollSetAdd 故障注入测试的 ASan/UBSan 重复通过证据。
- 在 Patch 0002 的同一 wakeup_init_failure_test 中继续增加真实 Linux epoll backend 覆盖：测试目标直接编译 multiple_io_epoll.cpp 并定义 HAVE_EPOLL；测试派生 MultipleIOEpoll 注入 WakeUpPipe。一个分支使 PipeCreate 失败；另一个先创建真实 pipe，再关闭 read fd，使真实 epoll_ctl(EPOLL_CTL_ADD) 以 EBADF 失败；两分支检查 PollCreate 失败、pipe 析构恰好一次、重复 PollDestroy() 安全，以及 /proc/self/fd 计数无泄漏。成功分支检查正常 PollCreate/PollDestroy 和同一对象 cleanup 后再次初始化。
- Patch 0002 最新补丁更新提交：95ae5c97485a3263c3e6a6383d9c06daeeed81c9（添加 epoll backend test）；20f5cc96271ee3d606f6ed9e25e8ffc2bf8db92b（修正 CMake unified-diff hunk 行数）。对补丁的 39 个 unified-diff hunks 重新执行结构计数，old/new 行数全部匹配；确认新增测试源码 188 行、编译源包含 multiple_io_epoll.cpp 并启用 HAVE_EPOLL。
- 新增真实 epoll 测试目前只是补丁文本，尚未在固定 SDK2 pin clone 上执行 git apply --check、apply、编译或运行。用户的 log190 80/80 结果只对应此前的抽象 MultipleIOBase 测试版本，不覆盖刚添加的真实 epoll 测试。下一步在新的独立验证目录拉取 nav 最新补丁，依序验证 Patch 0001/0002 apply-check；通过后 Release 与 Debug ASan/UBSan build，确认 CTest 仍为 4 项并重复执行。若 git apply --check 失败，停止，不在现有 verify 工作树强制应用。
- 新 epoll 测试只覆盖 Linux epoll；poll/select/kqueue backend 仍没有对应实际资源回滚运行证据。/proc/self/fd 检查是 Linux VM 进程级 fd 数量回归测试，不构成所有异常路径/并发环境无泄漏的形式化证明。TSan 仍因 VM unexpected memory mapping 不能启动，不记为通过或 race 证据。
- 无真实 MID-360/Windows/ARM64/Orin 新证据。Livox 样本 metadata association 尚未接入 ROS driver/message，sample_admission_allowed=false；Point-LIO OutputGate 保持 Closed，不开放 admission、不 reset/re-arm、不启动 Nav2 motion。


## Livox SDK2 real epoll wakeup-init failure injection Debug ASan/UBSan verification（2026-12-27 / v0.3.553）

- 用户上传 `log/log191.txt`。独立 verify workspace 为 `livox_sdk2_epoll_verify_20261227`，SDK2 源码固定在 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，Patch 0001 + Patch 0002 已应用；本轮日志重点记录新增真实 Linux epoll backend 故障注入测试的 Debug ASan/UBSan 验证。
- Debug ASan/UBSan CMake configure rc=0；完整 SDK shared/static libraries、samples 与四个测试目标 build rc=0。编译日志含上游 spdlog `char8_t` 兼容性 warning 等，但未导致失败。
- CTest discovery 显示四项测试：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`。执行 `ctest --output-on-failure --repeat until-fail:20` 后 **4/4 测试各重复 20 次，共 80/80 成功执行**，最终 `100% tests passed, 0 tests failed out of 4`，CTest rc=0；未见 ASan/UBSan 报告。
- 新增 wakeup 测试已实际编译并运行 Linux `MultipleIOEpoll::PollCreate()`：注入 WakeUpPipe::PipeCreate 失败，以及创建真实 pipe 后关闭读端、使真实 `epoll_ctl(EPOLL_CTL_ADD)` 失败；检查 PollCreate 返回 false、pipe 恰好析构一次、重复 PollDestroy 安全、`/proc/self/fd` 计数回到基线；另有成功 PollCreate/PollDestroy 与同一对象清理后重新初始化分支。故障注入覆盖从抽象 base 层推进到实际 Linux epoll backend。
- **本轮 log191 没有提供 Release build/CTest 运行记录**；本次只能登记 Debug ASan/UBSan 80/80 结果，不能将其写成 Release + Debug 双配置通过。此前 verify8/verify9 的 Release 测试结果不包含本轮新增真实 epoll backend 测试版本。
- 证据范围：固定 SDK2 pin + Patch 0001/0002，在 x86-64 Linux VM 上完整 SDK Debug sanitizer 构建及合成故障注入测试。尚未覆盖 poll/select/kqueue backend 的实际资源回滚测试、所有 IOThread/DeviceManager 分阶段初始化失败、TSan（当前 VM 仍因 `unexpected memory mapping` 无法启动）、真实 MID-360 UDP/停流/关机压力、Windows 或 ARM64/Orin。/proc/self/fd 是 Linux 进程级回归检查，不是所有异常并发场景无泄漏的形式化证明。
- 下一步优先补齐相同源码版本的 Release build + CTest ×20；之后再评估其他 backend 与 IOThread/DeviceManager 阶段失败注入。不得把当前结果扩展解释为 SDK 所有 callback 路径 race-free 或设备 session 已可信。Livox sample admission 仍 false；Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 real epoll wakeup-init failure injection Release verification（2026-12-27 / v0.3.554）

- 用户在 VM 上基于独立 verify workspace `livox_sdk2_epoll_verify_20261227`，SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，应用 Patch 0001 + Patch 0002（含真实 Linux epoll wakeup-init 故障注入测试）完成 Release 验证。
- Release CMake configure rc=0；完整 SDK shared/static libraries、samples 与四个测试目标 build rc=0。日志中的 CMake minimum-version deprecation warnings 未阻断构建。
- CTest discovery 为四项：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`。执行 `ctest --output-on-failure --repeat until-fail:20`，四项各重复 20 次，**80/80 成功**，最终 `100% tests passed, 0 tests failed out of 4`，CTest rc=0。
- 与上一轮 log191 的 Debug ASan/UBSan 80/80 结合，本版本真实 epoll backend 测试目前有 Debug sanitizer 80/80 + Release 80/80 两组 VM 证据。Release 不启用 sanitizer；Debug 结果也不能替代 TSan。
- 证据范围仍限 x86-64 Linux VM、SDK2 固定 pin、合成故障注入；不代表 poll/select/kqueue backend 已覆盖，不代表 SDK 所有初始化阶段/回调路径均已验证无竞态，也不代表真实 MID-360 UDP/关机压力、Windows 或 ARM64/Orin 已验证。TSan 在当前 VM 仍因 `unexpected memory mapping` 无法启动。
- 下一步不重复相同 Release/Debug 测试；评估并补齐 poll/select backend（按平台可用性）真实资源创建失败/回滚测试，再评估 IOThread/DeviceManager 分阶段初始化失败注入。Livox sample admission 仍 false；Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 backend rollback follow-up source audit（2026-12-27 / v0.3.555）

- 基于最新 Patch 0002 与固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 的原始源码，完成 Linux poll 与 select backend 的初步审计。两者 `PollCreate()` 都在 WakeUpInit 前创建/初始化各自 poll state；新补丁在 WakeUpInit 失败时传播 false，其中 poll backend reset `pollset_`，select backend 清空 `rfds_ / wfds_`。这两条路径没有 epoll/kqueue 那样的独立 kernel poll descriptor 需要 close。
- poll backend 的 WakeUpInit 失败可用两种可控方式覆盖：注入 PipeCreate false；或传入无效容量使真实 backend `PollSetAdd()` 因容量检查失败，从而验证 WakeUpInit 的注册失败回滚。测试应在 Linux 直接编译 pinned `multiple_io_poll.cpp` 与真实 `multiple_io_base.cpp`，并检查 PollCreate=false、wakeup pipe 恰好析构一次、重复 PollDestroy 安全及 `/proc/self/fd` 回到基线。
- select backend 同样可在 Linux 编译测试，但其失败回滚仅清空 fd_set；需要检查实际 `PollSetAdd()` 失败分支及 descriptor bookkeeping。select 使用 fd_set，后续测试须确认测试环境的 fd 范围与宏/头文件配置，不能仅以抽象 base 测试代替。
- 当前新增真实 backend 证据仍只有 Linux epoll：Debug ASan/UBSan 80/80 + Release 80/80。poll/select/kqueue 尚未增加或运行实际 backend 测试；kqueue 属 BSD/macOS 平台路径，不能在当前 Linux VM 声称覆盖。
- 下一步先为 Linux poll backend 增加真实实现级故障注入测试并在固定 pin clone 应用 Patch 0001/0002 后编译、CTest ×20（Release + Debug ASan/UBSan）；若稳定，再补 select backend。此步骤是补丁代码变更与测试，尚无任何 poll/select 新测试通过证据。
- IOThread / DeviceManager 分阶段初始化失败注入暂缓到 poll/select backend 证据完成后；避免把 PollCreate 回滚单测误当作整个 IOThread/DeviceManager 生命周期覆盖。TSan 仍受当前 VM `unexpected memory mapping` 阻断；无真实 MID-360、Windows、ARM64/Orin 新证据。Livox `sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed。


## Livox SDK2 real poll backend wakeup-init rollback test implementation（2026-12-27 / v0.3.556）

- Patch 0002 新增 `sdk_core/tests/poll_wakeup_init_failure_test.cpp`，直接编译固定 SDK2 的真实 `multiple_io_poll.cpp`、`multiple_io_base.cpp` 与 Unix `wake_up_pipe.cpp`，测试类只替换 WakeUpPipe 创建/注入 PipeCreate 失败；PollSetAdd 失败由真实 backend 的容量 guard 触发（`PollCreate(-1)` 令 `max_poll_size_=0`），不是 mock PollSetAdd。
- 覆盖 PipeCreate 失败、真实 PollSetAdd capacity failure、正常创建销毁、重复 PollDestroy、销毁后再次 PollCreate；通过 `/proc/self/fd` 比较各路径前后 fd 数量，检查没有泄漏。
- CMake 在 UNIX + LIVOX_SDK_BUILD_TESTS 下注册独立 `livox_sdk_poll_wakeup_init_failure_test`，编译实际 poll backend，定义 `HAVE_POLL`；原 epoll 测试保持独立，未改变默认 SDK backend 选择。
- Patch 0002 更新 commit：`d6d68a28f0df948b75e0d4caed5ceb7df4905510`（测试加入）；`4506a3706cf8c0feb66f5c57f63c67a20cc7cc7f`（修正 CMake 注册）。统一 diff 当前 40 个 hunks，自动计数审计无 hunk 长度错误。
- 本节只记录实现与静态 patch 结构审计，**尚未在用户 VM 应用、编译或运行**；不能标记 poll 测试通过。下一步使用新的独立验证目录，从 SDK2 固定 pin 干净检出，依次应用 Patch 0001 与最新 Patch 0002，再执行 Debug ASan/UBSan 和 Release 构建/CTest ×20。
- 当前真实 backend 动态证据仍仅 epoll：Debug ASan/UBSan 80/80 + Release 80/80。poll 测试待运行；select/kqueue 仍未覆盖。TSan VM 启动失败、无真实 MID-360/Windows/ARM64/Orin 证据；sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 poll backend test compile correction（2026-12-27 / v0.3.557）

- 用户上传的 log/log192.txt 对应独立验证目录 livox_sdk2_poll_verify_20261227；SDK2 固定 pin 与 Patch 0001/0002 均成功检出、应用和源码注册检查。Debug ASan/UBSan configure rc=0。
- 完整 SDK shared/static libraries 编译到 77% 左右；新增 livox_sdk_poll_wakeup_init_failure_test.cpp 编译失败：std::unique_ptr<livox::lidar::pollfd[]> 的析构实例化时 livox::lidar::pollfd 为 incomplete type（unique_ptr.h:138）。因此 build rc=2，CTest 未执行；本轮不能登记 poll backend 测试通过。已有 SDK 源文件出现的 spdlog/RapidJSON warning 非本次失败原因。
- 初步定位为 poll backend 头文件依赖的系统 pollfd 声明未在测试 TU include SDK header 前可见。已在 Patch 0002 的 poll 测试源中把 #include <poll.h> 放到 multiple_io_poll.h 之前，保持生产源码与测试逻辑不变。Patch 0002 修订 commit：7bfa418a9c5239d87c4cc952cb7ccfc58fa48122。
- 下一步在现有独立 verify workspace 中不要重新 clone、不要重复 apply；先同步主仓库 Patch 0002 文件，再对现有 SDK 工作树只更新测试源 include 顺序（或在新临时验证副本重新应用补丁），重新执行 Debug build。通过后再确认 CTest discovery 为 5 项并执行 repeat；若仍报 incomplete type，应进一步检查 pinned multiple_io_poll.h 的声明与命名空间，不能把 include-order 修复预判为有效。
- 既有真实 epoll Debug ASan/UBSan 80/80 + Release 80/80 证据保持有效；新增 poll backend 尚无编译/运行证据。select/kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 仍未验证。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。

## Livox SDK2 poll backend compile root-cause correction（2026-12-27 / v0.3.558）

- 用户在现有独立验证目录对 Patch 0002 更新后的 poll 测试源执行 include-order 修订并重新构建。结果仍为 build rc=2；错误不止出现在测试 TU，而是在直接编译的固定 SDK2 原始 multiple_io_poll.cpp 中同时出现 POLLIN/POLLOUT/poll 未声明及 livox::lidar::pollfd incomplete type。
- 已从固定 SDK2 pin f5d9375f84efe2b15bc0a052d3e18482ed13adf4 的上游源码核实：multiple_io_poll.h 在 livox::lidar 命名空间内声明 std::unique_ptr<struct pollfd[]>，但未包含系统 <poll.h>；因此该 struct pollfd 被声明成命名空间局部不完整类型。原始 multiple_io_poll.cpp 也未包含 <poll.h>，并用未限定的 struct pollfd 与 poll()。
- Patch 0002 现在增加真实生产 backend 的修正：在 HAVE_POLL 条件下由头文件包含系统 <poll.h>；成员改为 std::unique_ptr<::pollfd[]>；实现中分配和局部变量显式使用 ::pollfd，调用显式限定为 ::poll。同时移除测试文件临时的 <poll.h> 前置 include，使测试验证 backend header 自身依赖完整。
- 最新 Patch 0002 更新包含上述修正及测试文件修订；这是基于源码诊断的待验证修复，尚未在干净 SDK2 pin clone 上完成 git apply --check、编译或 CTest。用户当前验证工作树中的上一次构建仍失败，不应把它当作修复后的结果。
- 下一步应从 SDK2 固定 pin 新建独立临时验证目录，依次应用 Patch 0001/0002 并检查 diff；先 Debug ASan/UBSan 完整 build，再确认 CTest 5 项并 repeat 20；随后 Release build/CTest ×20。若 patch apply 或编译失败，保留现场并根据完整错误继续修正。
- 证据边界不变：真实 Linux epoll backend 已有 Debug ASan/UBSan 80/80 与 Release 80/80；poll 尚未有成功编译/运行证据。select/kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 仍未验证。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。

## Livox SDK2 poll backend patch structural correction（2026-12-27 / v0.3.559）

- 对 v0.3.558 新增的 poll backend 生产源码修正执行统一 diff hunk 结构计数时，发现三个 hunk 的行数声明/上下文长度不匹配。已按固定 SDK2 pin 原始文件行号和实际上下文修正：multiple_io_poll.h 两处 hunk、multiple_io_poll.cpp 三处 hunk；重新检查 Patch 0002 全部 hunks，old/new 行数计数均匹配（无 hunk_errors）。
- 当前 Patch 0002 最新更新提交为 96e4296488c5abbf0af3e674b788c715e7859887（poll backend pollfd 类型/系统头文件修复及 diff hunk 计数修正）。此项只证明补丁文本结构计数一致；尚未证明 git apply --check 或实际编译成功。
- 下一步从新的独立 SDK2 固定 pin 验证目录应用 Patch 0001/0002，先做 apply-check、apply 与 git diff --check，再进行 Debug ASan/UBSan build + CTest ×20；成功后再做 Release build + CTest ×20。旧验证目录的构建失败状态保留，不覆盖、不把手工修改的测试源当作最终补丁证据。
- 真实 poll backend 尚无成功构建或测试结果。既有 epoll Debug ASan/UBSan 80/80 + Release 80/80 仍有效；select/kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 仍未验证。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。
## Livox SDK2 poll backend duplicate-path patch correction（2026-12-27 / v0.3.560）

- 用户在全新 SDK2 固定 pin 验证目录报告：Patch 0001 apply-check/apply rc=0；Patch 0002 apply-check rc=1，失败定位在 multiple_io_poll.cpp:43，未执行构建。
- 复核 Patch 0002 发现同一文件 multiple_io_poll.cpp 被分成两个独立 diff sections：较早 section 修改 PollCreate 中 WakeUpInit 失败回滚，后续 section 再修改同一函数内 pollfd 分配表达式。重复路径分段导致第二段在 git apply 时无法可靠匹配/应用。
- 已将 pollfd 分配、WakeUpInit 回滚、PollSetAdd 局部 pollfd、poll() 调用四处变更合并到同一个 multiple_io_poll.cpp diff section；头文件 multiple_io_poll.h 继续单独加入系统 <poll.h> 并将成员类型限定为 ::pollfd。此为补丁组织结构修正，尚未验证 apply-check/build。
- 最新 Patch 0002 提交将作为下一轮 clean pin apply 验证目标。此前用户失败目录保留不动；下一步应重新创建新的独立验证目录，确认 Patch 0001/0002 均 apply-check/apply 成功及 git diff --check，再运行 Debug ASan/UBSan build/CTest ×20。
- poll backend 尚无成功构建或测试证据；epoll Debug ASan/UBSan 80/80 + Release 80/80 保持有效。sample admission 继续 false，Point-LIO OutputGate 继续 Closed。

## Livox SDK2 poll backend patch hunk-context correction（2026-12-27 / v0.3.561）

- 用户在固定 SDK2 pin 的第三个独立验证目录确认 Patch 0001 apply-check/apply rc=0；Patch 0002 仍在 multiple_io_poll.cpp:56 apply-check 失败，未进入构建。原始源码显示 PollSetAdd 中的 `struct pollfd fds;` 位于第 56 行，前一版使用无上下文单行 hunk。
- 已将 PollSetAdd 的类型替换 hunk 扩展为包含完整函数上下文，并将 Poll() 的 poll 调用替换扩展为包含函数头与相邻语句的上下文；PollCreate 回滚 hunk 保持。此调整针对 Git hunk 定位/匹配可靠性，不改变预期代码语义。
- Patch 0002 本轮修订提交：a8ce809a3917b3377af3b621d45f6251e9950b3c。尚未由用户验证 apply-check/apply、编译或 CTest。
- 下一步新建第四个独立目录，固定 SDK2 pin，先应用 Patch 0001，再单独捕获 Patch 0002 的 apply-check 返回码（不要在 echo 后读取 `$?`），仅在 check 成功时 apply；成功后执行 `git diff --check` 并检查 poll 头/源代码，随后才开始 Debug ASan/UBSan build。
- 证据边界不变：真实 epoll backend Debug ASan/UBSan 80/80 + Release 80/80；poll 仍无成功应用/编译/测试证据。sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 poll backend unified-diff fragment correction（2026-12-27 / v0.3.562）

- 用户在 verify4 固定 pin checkout 上确认 Patch 0001 apply-check/apply rc=0；Patch 0002 因 unified diff fragment malformed 而未应用：`patch fragment without header`，指向 poll backend Poll() hunk。
- 复核发现 PollSetAdd hunk 的声明长度少计了末尾空白上下文行，导致下一条 Poll() hunk 被解析为 fragment without header。已将该 hunk old/new 行数由 15/15 修正为 16/16；没有改变源代码变更内容。
- Patch 0002 修订提交：2c1d0758fc5cdd83a89dcd7bb7f9143a4c91d84e。尚未在用户 VM 的干净 SDK2 checkout 上验证 apply-check/apply，也未编译或运行 CTest。
- 下一步新建 verify5，固定 SDK2 pin，依次应用 Patch 0001/0002；必须独立捕获各命令返回码。Patch 0002 应用成功后执行 diff --check 并核对 poll header/source，再进入 Debug ASan/UBSan build。
- 真实 epoll backend Debug ASan/UBSan 80/80 + Release 80/80 证据仍有效；poll backend 无成功应用/编译/测试证据。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 Linux select backend rollback test implementation（2026-12-27 / v0.3.565）

- 在 Patch 0002 中新增 `sdk_core/tests/select_wakeup_init_failure_test.cpp`，直接编译固定 SDK2 的真实 `multiple_io_select.cpp`、`multiple_io_base.cpp` 与 Unix `wake_up_pipe.cpp`；测试通过继承真实 select backend 仅注入 WakeUpPipe::PipeCreate 失败，不 mock PollSetAdd。
- 测试覆盖 PipeCreate 注入失败、以 `PollCreate(-1)` 令真实 select backend 的 capacity guard 拒绝 wakeup fd、成功创建/销毁、重复 PollDestroy、同一对象清理后重新 PollCreate，并通过 `/proc/self/fd` 检查 fd 数量回到基线。
- 源码审查同时发现 select backend 的 `PollSetAdd()` 在调用 `FD_SET` 前没有验证 fd 范围；超出 `FD_SETSIZE` 时可能越界写入 fd_set。Patch 0002 增加 `fd < 0 || fd >= FD_SETSIZE` 拒绝条件，并在非 Windows 编译路径显式包含 `<sys/select.h>`；测试用 `fd=FD_SETSIZE` 验证真实 backend 拒绝该描述符，不触发 FD_SET。
- CMake 在 UNIX + `LIVOX_SDK_BUILD_TESTS` 下新增 `livox_sdk_select_wakeup_init_failure_test` target，直接编译实际 select backend，定义 `HAVE_SELECT`。既有 epoll/poll targets 保持独立。
- 最新 Patch 0002 提交：`d316c951d5877dc6424bccbb3c6405131789298e`；对统一 diff 所有 hunks 执行 old/new 行数静态计数，`hunkErrors=[]`。此结果只证明 patch 文本的 hunk 结构计数自洽，尚未由用户在干净 SDK2 pin checkout 上完成 apply-check/apply、编译或运行。
- 下一步使用新的独立 SDK2 verify 目录，固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，依次应用 Patch 0001/0002，执行 `git diff --check`，核对 select source/header/CMake 与测试，再做 Debug ASan/UBSan 完整构建、CTest 6 项及 repeat 20；通过后再做 Release 同样验证。不要复用旧 verify5 build 目录或污染两个原始 driver checkout。
- 既有 epoll 与 poll Debug ASan/UBSan 100/100 + Release 100/100 证据保持有效；本节新增 select 仍为实现待验证。kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 未新增证据。Livox `sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 select backend patch apply-order correction（2026-12-27 / v0.3.566）

- 用户在已有隔离目录 `livox_sdk2_select_verify1_20261227/Livox-SDK2` 中确认 HEAD 为固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`；目录已存在导致再次 `git clone` 返回 128，但没有覆盖或删除目录。Patch 0001 的 `git apply --check` rc=0，`git diff --check` rc=0。
- 首次 Patch 0002 apply-check 报两个上下文错误：`sdk_core/CMakeLists.txt:169` 与 `sdk_core/base/multiple_io/multiple_io_select.cpp:22`。源码核对确认 CMake hunk 是有意依赖 Patch 0001 添加的 ACK test/CMake 段落；之前只执行 Patch 0001 apply-check、尚未真正应用 Patch 0001，就检查 Patch 0002，因此 CMake 上下文缺失。后续必须按顺序先 apply Patch 0001，再 check/apply Patch 0002，不能把两个补丁的 apply-check 都安排在任何一个 apply 之前。
- select.cpp 的 include hunk（旧行 22）原先排在 PollCreate hunk（旧行 34）之后，导致统一 diff hunk 顺序倒置；已将该文件的三个 hunks 按旧行号 22、34、45 递增排序。Patch 0002 最新提交 `d6864c8885a4041be3d7bc86331be523d062f332`，blob `8e3e067e8289fc27fa23dc3f34caf71bc8c69b62`。此修复尚未由用户 VM 重新 apply-check。
- 下一步在现有目录先检查工作树状态，确认没有已应用/用户改动；若干净，先对 Patch 0001 执行 `git apply`，再对最新 Patch 0002 执行 `git apply --check`，成功后才执行 `git apply` 并 `git diff --check`。若 Patch 0001 已应用，则通过 `git apply --reverse --check` 判断，不要重复应用。随后核对 CMake 六个测试目标、select include 与 FD_SETSIZE guard，再进行 Debug ASan/UBSan 构建和六项 CTest ×20；通过后再 Release。
- 当前仅是补丁顺序/上下文修复，不增加 select backend 的编译或运行证据。此前 Linux epoll/poll Debug sanitizer 与 Release 100/100 证据保持有效；select、kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 尚无新增验证。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 Linux poll backend Release verification（2026-12-27 / v0.3.564）

- 用户在独立验证目录 `livox_sdk2_poll_verify5_20261227` 的同一固定 SDK2 pin 源码工作树上执行 Release 验证；SDK HEAD 为 `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，`git diff --check` rc=0。Patch 0001/0002 的 apply-check/apply 已在上一轮 verify5 日志中确认均 rc=0；本轮未重新 clone 或重复应用补丁。
- Release CMake configure rc=0；完整 SDK shared/static libraries、全部 samples 与五个测试目标 build rc=0。编译日志包含上游 spdlog `char8_t`、RapidJSON pragma 与 CMake minimum-version deprecation warnings，均未阻断构建。
- CTest discovery 注册五项：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`（Linux epoll）与 `livox_sdk_poll_wakeup_init_failure_test`（Linux poll）。单轮 Release CTest **5/5 PASS**；`ctest --repeat until-fail:20` 五项各重复 20 次，**100/100 次执行通过**，`ctest_rc=0`、`ctest_repeat20_rc=0`。
- 结合 v0.3.563 同一源码版本 Debug ASan/UBSan 完整构建及 5 项测试 ×20（100/100）通过，Linux epoll 与 poll wakeup-init failure/cleanup 路径目前均有 Debug sanitizer 与 Release 两种配置的 x86-64 VM 合成测试证据。Release 本身未启用 sanitizer；TSan 仍未获得可运行证据。
- 证据边界：只覆盖固定 SDK2 pin + Patch 0001/0002 在当前 x86-64 Ubuntu VM 上的 Linux epoll/poll 指定测试路径；不代表 select/kqueue、Windows、TSan、ARM64/Orin、真实 MID-360 UDP/设备关机压力或所有 SDK 初始化失败路径已验证。poll 测试覆盖 PipeCreate 失败、真实 poll backend 容量检查导致的 PollSetAdd 失败、正常创建销毁、重复 PollDestroy 与重新初始化；不等于整个 SDK 生命周期无竞态或无泄漏的形式化证明。
- 下一步：审阅并补齐 Linux select backend 的实际资源创建/注册失败回滚测试；随后再评估 IOThread/DeviceManager 分阶段初始化失败注入。不要在当前 VM 重试 TSan（此前启动失败为 `unexpected memory mapping`）。Livox sample association 尚未接入 driver/ROS messages，`sample_admission_allowed=false`；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 Linux poll backend Debug sanitizer verification（2026-12-27 / v0.3.563）

- 用户在全新独立验证目录 `livox_sdk2_poll_verify5_20261227`，固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 上依次应用 Patch 0001 与 Patch 0002；两份补丁 apply-check/apply 均 rc=0，`git diff --check` rc=0。
- poll backend 头文件包含系统 `<poll.h>`，成员使用全局 `::pollfd`；实现分配、局部变量与 `::poll()` 均显式使用全局类型/函数。测试直接编译固定 SDK2 的真实 `multiple_io_poll.cpp`，不是 mock backend。
- Debug + ASan/UBSan 完整 SDK shared/static libraries、samples 与测试目标构建成功：configure rc=0、build rc=0。CTest 注册 5 项：protocol bounds、ACK dispatch、IOThread shutdown、epoll wakeup init failure、poll wakeup init failure。
- 单轮 CTest 5/5 通过；`ctest --repeat until-fail:20` 五个测试各重复 20 次，合计 100 次执行，全部通过（`ctest_repeat20_rc=0`）。日志未见 ASan/UBSan 报告。编译期间有上游 spdlog/RapidJSON/CMake 兼容性警告，不影响构建或测试。
- 此证据证明 x86-64 Ubuntu VM / GCC 13/14 环境下固定 SDK2 pin 的 Linux poll backend Debug 构建和指定失败/清理路径测试通过；不代表 Release、select/kqueue、Windows、TSan、ARM64/Orin、真实 MID-360 UDP 或真实设备回调生命周期验证。
- 下一步对同一 verify5 源码工作树执行 Release 全量构建、CTest 5/5 与 repeat 20；不要重新 clone 或重新应用补丁。sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 Patch 0002 select backend hunk-offset correction（2026-12-27 / v0.3.567）

- 用户在固定 SDK2 pin 的既有 verify 工作树中已成功应用 Patch 0001；Patch 0002 的 apply-check 仅在 `multiple_io_select.cpp` 的 include hunk 失败。用户提供的实际文件与 `HEAD` 原始文件字节一致，include 上下文本身完全匹配，工作树中该文件无本地 diff。
- 对照带行号内容发现该 include 实际位于原文件第 25–26 行，而 Patch 0002 hunk 错标为 `@@ -22,2 +22,5 @@`。将其修正为 `@@ -25,2 +25,5 @@`；其余 select.cpp hunk 与 CMake hunk 保持不变。此为补丁定位行号修正，不是 SDK 源码行为变更。
- **验证状态：** 仅完成补丁静态修正；用户需在已应用 Patch 0001 的 verify 工作树重新执行 Patch 0002 `git apply --check`，通过后再 apply。select backend 测试尚无 VM 构建/运行证据；不得宣称通过。


## Livox SDK2 Patch 0002 select include hunk exact-line correction（2026-12-27 / v0.3.568）

- 用户应用 v0.3.567 后，Patch 0001 reverse-check 成功，但 Patch 0002 select include hunk 仍无法 apply。重新按 `sed -n '20,32l'` 的实际行序计数：版权注释末尾之后有两个空行，`#include "multiple_io_select.h"` 实际为第 26 行（不是此前误判的第 25 行）。
- 将 Patch 0002 中该 hunk 从 `@@ -25,2 +25,5 @@` 修正为 `@@ -26,2 +26,5 @@`；只改变 unified diff 定位行号，不改变补丁代码内容。
- **验证状态：** Patch 0001 已由用户 `git apply --reverse --check` 验证处于已应用状态；Patch 0002 尚未通过 apply-check，也尚未应用。待用户拉取本次修正后再次执行 apply-check；不得提前宣称 select 测试通过。


## Livox SDK2 Patch 0002 select include hunk verified line-number fix（2026-12-27 / v0.3.569）

- 用户提供 `nl -ba` 的权威行号：`#include "multiple_io_select.h"` 在第 25 行，`#include <thread>` 在第 26 行。此前根据 `sed -n '20,32l'` 输出错误地将空行计数多算一行，导致 v0.3.567/568 的 hunk 起始行号均错误。
- Git `apply --verbose --check` 明确搜索的上下文只有这两行，字节内容与源码相同；本次将 hunk 起始位置改为 `@@ -25,2 +25,5 @@`，与 `nl -ba` 结果一致。
- 用户此次 verbose 检查显示 Patch 0002 其余多个文件/hunk 均能定位，唯一失败为 select.cpp include hunk。Patch 0001 reverse-check 已通过；Patch 0002 尚未应用。
- **验证状态：** 仅完成补丁定位修正。待用户拉取后再次 apply-check；通过后才可应用并进行 select backend 构建/测试。此前误判行号原因已明确记录，后续以 `nl -ba` 为准，不再根据截断 sed 片段推断行号。


## Livox SDK2 Patch 0002 select include hunk context-anchor correction（2026-12-27 / v0.3.570）

- 用户再次确认 Patch 0002 在 select.cpp include hunk 失败；verbose 输出明确其余 patch 文件/hunks 可匹配。此前以行号调整未解决问题，停止继续猜测行号。
- 将 include 插入 hunk 从两行 include 上下文改为以源文件中唯一的 `#ifdef HAVE_SELECT` 宏行作为锚点，并在该 guard 内加入非 Windows 的 `<sys/select.h>`。这保持 include 仅对 HAVE_SELECT 构建生效，并避免依赖 include 行号/相邻空白上下文。
- **验证状态：** 本次只更新补丁文本，尚未由用户重新 apply-check；Patch 0002 未应用，select 测试未构建/运行。若仍失败，下一步将用最小独立 hunk 复现并检查 Git index/worktree/补丁重复路径，不再盲改上下文。

## Livox SDK2 Patch 0002 select include hunk removal（2026-12-27 / v0.3.571）

- 用户在 livox_sdk2_select_verify1_20261227 的固定 SDK2 pin 工作树中，按顺序已应用 Patch 0001；最新 Patch 0002 apply-check 仍仅在 multiple_io_select.cpp 的 #ifdef HAVE_SELECT 单行锚点 hunk 失败，其余 hunks 均通过。
- 对照 SDK2 固定 pin 的原始文件，multiple_io_select.cpp 第 28 行确为 #ifdef HAVE_SELECT；Git apply 仍不能匹配该单行上下文。停止继续调整行号/锚点。
- 复核 select 编译条件：上游 livox_lidar_cfg.h 在 Windows 分支通过 winsock2.h 提供 select 类型；Linux 分支本来包含 sys/epoll.h 与 sys/time.h。此次新增的 <sys/select.h> 仅为新增 FD_SETSIZE guard 的补充 include，并非必要源代码改动；因此从 Patch 0002 删除整个 include 插入 hunk，保留 fd < 0 || fd >= FD_SETSIZE 防护与 select PollCreate 回滚逻辑。测试源文件仍显式 include <sys/select.h>。
- Patch 0002 新提交：0db04c7d3346ceb4baf8a99eddd5cd88c82ef758。此修改只移除一个冗余 include hunk，不更改 SDK 运行逻辑；尚未由用户重新 apply-check/apply，也未编译/运行 select 测试。
- 下一步在已应用 Patch 0001 的同一工作树执行 Patch 0002 git apply --check；成功后再 apply、git diff --check，核对 select source 与 CMake，之后 Debug ASan/UBSan 六项 CTest ×20，再做 Release。若仍有失败，先收集完整 git apply --verbose --check 与 git status --short，不再猜测上下文。
- Linux epoll/poll 既有 Debug ASan/UBSan 与 Release 100/100 证据不变；select 仍未验证。kqueue、TSan、真实 MID-360、Windows、ARM64/Orin 无新增证据。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 Linux select backend Debug sanitizer build fix（2026-12-27）

- 用户在独立目录 `livox_sdk2_select_verify1_20261227`、固定 SDK2 pin 上按顺序应用 Patch 0001 与 Patch 0002；Patch 0002 apply rc=0，`git diff --check` rc=0。
- Debug + ASan/UBSan CMake configure rc=0。完整 SDK shared/static library 与 Linux epoll/poll 相关测试目标均编译成功；全量 build 在新 select 测试源文件第 110 行失败：`READBLE_EVENT` 是宏，不能写成 `livox::lidar::READBLE_EVENT`，编译器报 `expected unqualified-id before numeric constant`。这是测试源码宏限定错误，不是 SDK library 编译失败。
- 已修正 Patch 0002 中新增测试代码：`invalid_fd.event = READBLE_EVENT;`，不再对宏使用命名空间限定。新 Patch 0002 提交 `e2f2f5865a342fae05ffe88129525cfc210b5893`，blob `daba6c0e11b286de3290da08ce117d87160c4023`。
- **验证状态：** 新修正尚未由用户拉取/应用；当前 VM verify 工作树仍包含旧版 Patch 0002 应用结果，不能直接继续 build 并声称已包含修复。CTest 显示六项已注册，但 select 测试未生成；ACK/IOThread 测试目标也未完成生成，因此本轮无 CTest 通过证据。
- 下一步：在主 repo `git pull --ff-only origin nav` 更新补丁文件；在已应用 Patch 0001/0002 的 verify SDK 工作树中只对 select test 这处做受控修正，或使用干净固定 pin 目录按顺序重放最新两份 patch。不得对已有应用状态直接重复 `git apply`。随后重跑 Debug build、确认六个测试二进制齐全，再执行 CTest 与 repeat 20。
- 现有 Linux epoll/poll Debug sanitizer 与 Release 测试证据不变；select 尚未通过编译/运行。TSan、kqueue、Windows、ARM64/Orin、真实 MID-360 设备均无新增证据。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 Linux select backend memcpy include correction（2026-12-27）

- 用户在既有 `livox_sdk2_select_verify1_20261227` Debug + ASan/UBSan 构建目录中修正 select 测试的 `READBLE_EVENT` 宏限定后，构建继续编译真实 `multiple_io_select.cpp`，随后失败于 `Poll()` 中 `memcpy` 未声明（编译器明确提示缺少 `<cstring>`）。此前 SDK shared/static library、epoll/poll 测试目标已成功构建；select 测试尚未完成，故没有 CTest 结果。
- 已在 Patch 0002 的 `multiple_io_select.cpp` 同一 diff section 顶部增加 `<cstring>`，使实际 select backend 翻译单元显式声明 `memcpy`；不依赖测试源文件或其他头文件的传递包含。补丁提交：7d57ed4d445e062ea0fba9e554af73ff510c6154；blob：5f0d179ff211f78c3e50accf3300c86d856d23f7。
- **验证状态：** 本轮只修正 Patch 0002 文本，用户现有 verify 工作树中的 `multiple_io_select.cpp` 尚未包含此 include。待拉取新 Patch 0002 后，在已应用 Patch 0001/0002 的工作树只增加该 include（不要重复应用补丁），重跑 Debug build；成功后确认六个测试二进制齐全，再执行 CTest 单轮与 repeat 20。之后再做 Release。
- 证据边界：select backend 仍未成功构建或测试；Linux epoll/poll 既有 Debug ASan/UBSan 与 Release 100/100 证据不变。TSan、kqueue、Windows、ARM64/Orin、真实 MID-360 无新增证据。Livox sample admission 继续 false，Point-LIO OutputGate 继续 Closed。


## Livox SDK2 Linux select backend Debug ASan/UBSan 验证通过（2026-12-27）

- 用户在固定 SDK2 pin 的 `livox_sdk2_select_verify1_20261227` 工作树中，按已应用 Patch 0001/0002 的状态，仅对现有 select 测试源修正 `READBLE_EVENT` 宏限定，并在 `multiple_io_select.cpp` 增加显式 `<cstring>`（对应最新 Patch 0002 已包含该 include 修正）。`git diff --check` rc=0。
- Debug + ASan/UBSan 全量 SDK 构建 `cmake --build ... --parallel 2` rc=0；shared/static SDK 库、samples 及六个 CTest 可执行文件均成功生成。
- CTest 六项全通过：protocol bounds、ACK dispatch、IOThread shutdown、generic wakeup init failure、Linux poll wakeup init failure、Linux select wakeup init failure；单轮 6/6 PASS。`--repeat until-fail:20` 六项各重复 20 次，合计 120/120 PASS，`ctest_repeat20_rc=0`。ASan `detect_leaks=1:halt_on_error=1` 与 UBSan `halt_on_error=1:print_stacktrace=1` 下未见 sanitizer 报告。
- **验证边界：** 这是 Linux x86-64 VM 上 Debug ASan/UBSan 的 SDK 源码/合成故障注入测试；尚需 Release 构建与 CTest repeat 20。未覆盖 kqueue、Windows、ARM64/Orin、真实 MID-360 UDP/设备行为或 TSan；不等同于 SDK 所有异步回调路径的并发关闭证明。Patch 0002 callback drain 的既定外部调用约束仍有效：应用须先停止外部 SDK 调用，在外部控制线程串行调用 Uninit，不得从 SDK callback 内调用，也不得并发多次 Uninit。
- Livox sample admission 仍 false；Point-LIO OutputGate 仍 Closed；不执行 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 Linux select backend Release 验证通过（2026-12-27 / v0.3.572）

- 用户在隔离工作树 `livox_sdk2_select_verify1_20261227/Livox-SDK2` 的独立 `build-release` 目录执行固定 SDK2 pin + Patch 0001/0002 的 Release 验证；CMake configure rc=0，完整 SDK 构建 rc=0，shared/static SDK 库、samples 与六个测试目标均构建成功。
- CTest discovery 正确注册六项：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`、`livox_sdk_poll_wakeup_init_failure_test`、`livox_sdk_select_wakeup_init_failure_test`。单轮 Release CTest **6/6 PASS**；`--repeat until-fail:20` 六项各重复 20 次，合计 **120/120 PASS**，`ctest_repeat20_rc=0`。
- Release 编译日志存在上游兼容性/警告项（spdlog `char8_t`、未使用参数、RapidJSON pragma、CMake 最低版本弃用提示等），但无编译错误；`git diff --check` rc=0。此前同一 verify 源码工作树的 Debug ASan/UBSan 全量构建与六项 CTest ×20（120/120）已通过，未见 sanitizer 报告。
- **当前证据结论：** Linux x86-64 VM 上，固定 SDK2 pin + Patch 0001/0002 的 Debug ASan/UBSan 与 Release 两种配置均完成全量构建；六项协议边界、ACK dispatch、IOThread shutdown、generic wakeup、Linux poll wakeup、Linux select wakeup 测试在两种配置下各重复 20 次通过。该结果增强了 Linux epoll/poll/select 与 callback-drain 指定合成路径的回归信心，但不是所有 SDK callback/外部 API 并发行为的形式化证明。
- 仍未覆盖 kqueue、Windows、TSan、ARM64/Orin、真实 MID-360 UDP/设备关机压力、所有 SDK 分阶段初始化失败路径。此前 TSan 在该 VM 启动时报 `unexpected memory mapping`，不能记为 TSan pass，也不据此判定代码存在 race。
- Patch 0002 外部调用约束继续有效：应用先停止外部 SDK 调用，再由外部控制线程串行调用 Uninit；不得从 SDK callback 内调用，也不得多个线程并发 Uninit。Livox sample association 尚未接入 driver/ROS messages，`sample_admission_allowed=false`；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。
- 下一步：在干净固定 pin clone 上重新验证 Patch 0001、Patch 0002 的严格 apply 顺序及 `git apply --check`，并核对生成的 patch 与当前验证工作树实际改动一致；随后审阅剩余 kqueue/跨平台与初始化失败路径，不把当前 Linux 测试结果外推为跨平台或真机证明。


## Livox SDK2 Patch 0001 unified-diff hunk-count correction（2026-12-27 / v0.3.573）

- 对 `navigation/livox_session_probe/patches/0001-sdk2-v1.3.1-size-aware-callback-and-packet-bounds.patch` 的当前 GitHub blob 做 unified-diff hunk old/new 行数静态计数，发现两个 hunk header 声明与实际 diff 内容不一致：
  - `include/livox_lidar_def.h`：原声明 `@@ -541,6 +541,15 @@`，实际计数为 old=7/new=16。
  - `3rdparty/FastCRC/FastCRCsw.cpp`：原声明 `@@ -29,11 +29,15 @@`，实际计数为 old=13/new=17。
- 已仅修正上述两个 hunk header 为 `@@ -541,7 +541,16 @@` 与 `@@ -29,13 +29,17 @@`；未改变任何源代码增删内容。Patch 0001 新提交：`4c68b2ac8ea549e5ca9bf1871dc163e1ba6d1838`。
- 同轮静态计数确认 Patch 0002 的 47 个 hunk old/new 行数均匹配。**静态计数不等于 Git apply 成功**；两份补丁仍须在固定 SDK2 pin 的全新 clone 中按顺序验证：先 apply Patch 0001，再对 Patch 0002 执行 apply-check，成功后 apply，最后 diff-check。
- 当前 Release 与 Debug ASan/UBSan 6 项测试 ×20（各 120/120）的 VM 证据针对用户实际构建的 verify 工作树；不能单独证明修正后的 Patch 0001 可从干净 pin 应用。待 clean apply-check/apply 结果回报后再更新该证据链。kqueue、Windows、TSan、ARM64/Orin、真实 MID-360 仍未验证；sample admission false，Point-LIO OutputGate 保持 Closed。

## Livox SDK2 Patch 0002 select backend Git-apply context regeneration（2026-12-27 / v0.3.574）

- 用户在干净 SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 的审计 clone 中，确认 Patch 0001 已应用，Patch 0002 的其他文件 hunk 可匹配，唯一失败为 `multiple_io_select.cpp`。
- 字节级核对确认源文件与 Git HEAD blob 完全一致（SHA256 `45e8e7708c9f16591e62435dcd3261f0757e710de0e3f9ef480666fed73acc6c`），旧补丁的两行 include 上下文也与源文件逐字节一致；换用 `git apply --recount` 仍失败。系统 `patch --dry-run` 虽以 fuzz 方式匹配三个 hunk，但其结果不作为 Git 应用成功证据。
- 用户从固定 pin 的原始 `multiple_io_select.cpp` 生成目标文件，再以 `diff -u` 产生带完整连续上下文的 select 差异。该独立差异 `git apply --verbose --check` rc=0，原始 SDK 文件未修改。差异保留 `<cstring>`、`WakeUpInit()` 失败时清理 fd sets 并返回 false，以及 `fd < 0 || fd >= FD_SETSIZE` 防护。
- 已将重新生成的三个 select hunks 替换进 Patch 0002；未改动其他文件差异和 SDK 逻辑。**当前状态：** GitHub 补丁文件已更新，但完整 Patch 0002 尚未在用户固定 pin clone 中重新执行 apply-check/apply；不得将此记录为完整补丁应用通过。
- 下一步：用户拉取最新 `nav` 后，在审计 clone 确认 Patch 0001 已应用（`git apply --reverse --check`），然后对最新 Patch 0002 执行 `git apply --verbose --check`；成功后再 apply，最后 `git diff --check`。随后核对六项 CTest 注册并重跑 Debug ASan/UBSan 与 Release 验证。此前 select Debug/Release 6 项 ×20 的测试证据属于先前人工修正过的验证工作树，不自动证明当前修订后的补丁文件能从干净 pin 重放。
- 证据边界不变：Linux x86-64 VM；kqueue、Windows、TSan、ARM64/Orin、真实 MID-360 与所有外部并发关闭场景未验证。SDK sample admission 仍 false，Point-LIO OutputGate 仍 Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 Patch 0002 clean-apply Release + Debug ASan/UBSan verification（2026-12-27 / v0.3.575）

- 用户在独立审计目录 `livox_sdk2_patch_apply_audit_20261227/Livox-SDK2` 对固定 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 完成 Patch 0001/0002 的严格顺序应用；Patch 0001 reverse-check 通过，Patch 0002 完整 `git apply --verbose --check` 对 22 个文件匹配成功，实际 apply rc=0，随后 `git diff --check` rc=0。select backend 源码确认保留 `<cstring>`、`WakeUpInit()` 失败回滚与 `FD_SETSIZE` 边界检查。
- 本轮最初使用 `-DBUILD_TESTING=ON` 时 CTest 显示 0 项；核对 SDK 的 `sdk_core/CMakeLists.txt` 后确认项目实际选项为 `LIVOX_SDK_BUILD_TESTS`。改用 `-DLIVOX_SDK_BUILD_TESTS=ON` 后 Release 与 Debug 两个独立 build dir 均正确注册六项测试；此前的 0 项是配置变量错误，不是测试失败。
- Release：CMake configure rc=0；完整 SDK shared/static library、samples 与六个测试目标构建 rc=0；单轮 CTest **6/6 PASS**；`--repeat until-fail:20` 六项各重复 20 次，**120/120 次执行通过**，rc=0。
- Debug + AddressSanitizer + UndefinedBehaviorSanitizer：CMake configure rc=0；完整 SDK 与六个测试目标构建 rc=0；在 ASan/UBSan 环境下单轮 CTest **6/6 PASS**；`--repeat until-fail:20` 六项各重复 20 次，**120/120 次执行通过**，rc=0；所提供日志未见 ASan/LeakSanitizer/UBSan 报告。
- 六项测试分别为：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`（Linux epoll）、`livox_sdk_poll_wakeup_init_failure_test`、`livox_sdk_select_wakeup_init_failure_test`。本轮因此在干净固定 pin 补丁重放后，补齐了此前仅在人工修正工作树上取得的 Release 与 Debug sanitizer 证据。
- 构建有上游 CMake 最低版本弃用提示等 warning，但未阻断构建。证据范围为当前 x86-64 Ubuntu VM、固定 SDK2 pin + Patch 0001/0002、指定 Linux epoll/poll/select 与合成 callback-drain/协议测试；不能外推为 TSan、kqueue、Windows、ARM64/Orin、真实 MID-360 UDP/设备关机压力、所有 SDK callback 或所有初始化失败路径已验证。此前 TSan 在该 VM 启动时报 `unexpected memory mapping`，仍不记为 TSan pass。
- Patch 0002 外部调用约束不变：应用须先停止外部 SDK 调用，再由外部控制线程串行调用 Uninit；不得从 SDK callback 内调用，也不得并发多次 Uninit。Livox sample association 尚未接入 driver/ROS messages，`sample_admission_allowed=false`；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。
- 下一步：保留当前干净 apply + Release/ASan/UBSan 证据；后续优先审阅 SDK kqueue/跨平台和分阶段初始化失败路径，或推进 driver integration 的真实 ingress/session 屏障设计。不要把本轮合成测试扩大解释为真实设备 session trust 或可安全 admission。

## M1 driver queued-sample identity preservation correction（2026-12-27 / v0.3.576）

- 对 `navigation/livox_session_probe/upstream_driver_patch0001/src/lddc.cpp` 进行第二轮 ingress-to-publication 审计，发现 queue overlay 虽已在 `StoragePacket` 中保存原始 `lidar_type` / `handle`，但 ROS2 `InitCustomMsg()` 仍使用当前 `lds_->lidars_[index].handle` 填写 `CustomMsg.lidar_id`。这会在样本排队后设备 index/handle 映射变化时重新引入 publication-time identity substitution，抵消队列身份保留的意义。
- 已修正为只根据出队样本的 `pkg.lidar_type` 校验设备类型，并使用同一 `StoragePacket` 的 `pkg.handle` 写入 `livox_msg.lidar_id`；不再从实时 Lds slot 读取设备身份。非 Livox 类型仍输出 0 并记录错误。
- GitHub `nav` 提交：`df8135f17208f9f8e92721e8a8ed545aa7419d0d`。本次仅完成源码修正和静态核对，**尚无用户 VM 的 overlay harness、driver build 或 ROS message runtime 测试结果**；不得标记该修复已通过构建/运行。
- 当前 overlay 仍未把 `SampleAssociationTracker` 接入 `StoragePointData()` / `StorageImuData()`，未将 association 随队列项传递，也没有 ROS companion association message。IMU 与 point cloud 的 handle/generation/sequence 对应关系尚未形成运行时证据；metadata query callback adapter、可信 stream epoch fence、SDK callback drain 与 ingress quiesce 的完整联锁仍未完成。
- 下一步用户拉取后，先检查 overlay diff，再运行现有独立 harness（actual overlaid `ldq.cpp` / `semaphore.cpp` 对 pinned driver headers），并在 fresh pinned driver clone 中重新应用 overlay、执行完整 ROS2 Jazzy build。随后实现 point/IMU association capture + queue propagation + companion message，并为 `CustomMsg.lidar_id` 绑定 queued handle 增加可回归验证。
- 安全约束不变：metadata query generation 和 process-local ingress sequence 不是设备 reboot/session epoch；`sample_admission_allowed=false`；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不将 synthetic ingress 视作可信输入，不启动 Nav2 motion。VM x86-64 证据不外推至 ARM64/Orin 或真实 MID-360。


## Livox per-sample association ingress and queue propagation build pass（2026-12-27 / v0.3.578）

- 用户在独立验证目录 `livox_driver2_m1_verify_20261227` 对固定上游 driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 应用 `apply_driver_sample_association_overlay.py`；脚本语法检查通过，成功应用关联集成改动，`git diff --check` 无报错。
- ROS 2 Jazzy 完整 driver 构建通过：CMake configure/generate 成功；`internal_info_parser.cpp`、`device_metadata_registry.cpp`、`sample_association.cpp`、`livox_ros_driver2.cpp`、`lddc.cpp`、`lds.cpp`、`ldq.cpp`、`lidar_imu_data_queue.cpp`、`semaphore.cpp` 等目标均成功编译；`liblivox_ros_driver2.so` 成功链接；最终 `Finished <<< livox_ros_driver2`，`1 package finished`。
- 唯一 stderr 为 PCL FindFLANN 的 CMake developer warning CMP0144；不是构建失败。
- 本证据只覆盖 x86-64 Ubuntu 24.04 / ROS 2 Jazzy 的 pinned driver 完整编译与安装。尚无本层队列关联传播的运行时回归测试、压力/并发测试或 ROS message publication 证据。
- 当前集成在点云 `StoragePacket` 和 IMU `ImuData` 中保存 `SampleAssociation`，并在 point/IMU ingress 分别 capture；association 目前仍未进入 ROS 消息，publisher 侧尚未向下游暴露 metadata generation / ingress sequence / metadata state。registry 只通过 `observe_device()` 建立 Unknown diagnostic entry，SDK internal-info query callback 尚未接入。
- 下一步先补齐基于 pinned driver 实际队列源码的 association 保真测试（包含 point queue、IMU queue、跨队列同 handle sequence 唯一性及 metadata 字段复制），再设计并实现 ROS companion association message/topic。不得把编译通过记为运行时保真或跨流同步通过。
- metadata generation 与 process-local ingress sequence 仍不是 reboot/session epoch；`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox association core tests and ingress wiring inspection pass（2026-12-27 / v0.3.579）

- 用户在 Ubuntu 24.04 / ROS 2 Jazzy VM 对 `navigation/livox_session_probe` 执行独立 CMake configure/build，均成功；CTest 五项全部通过（5/5）：internal info parser、device metadata registry、sample association、shutdown semaphore、mutex ring queue。
- 用户对独立 pinned driver 工作树进行源码检查，确认 ROS2 `Lds::CaptureSampleAssociation()` 调用共享 `association_tracker_`；IMU ingress 将 association 赋给 `ImuData::association`；点云 ingress 将 association 传入 `PushLidarData`，`QueuePushAny` 写入 `StoragePacket::association`；IMU queue Push 复制 association。此前完整 driver ROS2 Jazzy build 已通过。
- **证据边界：** 本轮 5/5 是 session core/parser/registry/shutdown semaphore/generic mutex ring queue 测试，不是 pinned Livox driver 的 `LidarDataQueue` 与 `LidarImuDataQueue` 实际 association queue round-trip 测试。源码检查证明字段接线存在，不证明 queue runtime copy/retention、跨 point/IMU ingress sequence 语义、队列并发或压力行为。
- 当前 `SampleAssociationTracker` 通过一个共享 tracker 为同一 handle 分配 per-handle process-local sequence；point 和 IMU ingress 分别 capture，因此正常情况下序号来自同一计数器，但尚未有 driver 级测试证明跨两条队列的实际保真。Metadata registry 目前通过 `observe_device()` 建立 Unknown entry，未接 SDK metadata query callback。
- 下一步：基于固定上游 driver pin 与当前 overlay，增加专用 CTest，直接编译实际 `src/comm/ldq.cpp` 和 `src/comm/lidar_imu_data_queue.cpp`，分别验证 point queue 与 IMU queue association 完整 round-trip、点云/IMU 同 handle sequence 单调且唯一、不同 handle sequence 独立、metadata snapshot 字段复制、队列多样本 FIFO 保真；并审计 point queue 对空点/容量边界及当前 lock 语义。测试通过前不声称 driver queue runtime pass。
- ROS companion association message/topic 与 SDK internal-info query callback 尚未实现；metadata generation / ingress sequence 不是 reboot epoch。继续保持 `sample_admission_allowed=false`、Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Pinned Livox driver queue association regression harness added（2026-12-27 / v0.3.580）

- 新增 `navigation/livox_session_probe/tests/test_driver_queue_association.cpp`，针对实际 driver queue API 编写回归测试：point queue association 全字段 round-trip、queued lidar identity/base_time/point payload、FIFO 与 ring wrap、满队列拒绝、point count/null pointer 输入拒绝；IMU queue association 全字段 round-trip 与 FIFO；共享 `SampleAssociationTracker` 在 point/IMU 两条队列间同 handle sequence 唯一、不同 handle sequence 独立；point 与 IMU 两队列各自 4 producer × 1500 samples 的并发写入后完整出队与关联/payload一致性检查。
- 扩展 `navigation/livox_session_probe/CMakeLists.txt`：新增可选 `ROBODOG_DRIVER_ROOT` cache path。设置后，CTest target 直接编译该独立 checkout 的实际 `src/comm/ldq.cpp`、`src/comm/lidar_imu_data_queue.cpp` 和 driver 内的 association/registry/parser sources；不编译复制版队列实现。默认未设置该路径时，原有 5 项 core tests 不受影响。driver queue test 支持现有 ASan/UBSan 开关。
- **当前状态：测试代码和 CMake wiring 已提交，尚未在用户 VM 编译/执行。** 它依赖已经运行 association overlay 的固定 pin driver 工作树，需确认 `ROBODOG_DRIVER_ROOT` 指向 `.../src/livox_ros_driver2`，其中存在 `src/robodog_livox_session` 和新签名的 `QueuePushAny(..., association)`。
- 建议先 Release 构建并运行单项 CTest；通过后再用独立 Debug ASan/UBSan build dir 重复。并发测试验证 queue container 的多 producer retention，不证明 ROS callback线程整体调度、SDK callback drain、实时deadline或跨设备物理时间同步。sequence只用于测试关联记录一致性，仍是 per-handle process-local ingress order。
- 本测试不调用真实 SDK、没有 ROS publisher/topic、没有 SDK metadata query callback；Unknown metadata 仍只用于诊断。不得据此打开 sample admission；`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox queue harness pin guard and sanitizer build integration（2026-12-27 / v0.3.581）

- 为可选 driver queue CTest 增加配置期 Git HEAD 校验：`ROBODOG_DRIVER_ROOT` 必须是固定 Livox ROS2 driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`；错误 pin 或非 Git checkout 会在 CMake configure 阶段 fail-fast。overlay 改动应保持为该 checkout 的未提交工作树改动。
- `ROBODOG_ENABLE_SANITIZERS=ON` 时，实际 driver queue sources 与测试 executable 均启用 ASan/UBSan instrumentation。
- 测试代码/构建集成尚待用户 VM 首次编译；尤其需要验证当前 overlay API 与真实 queue source 编译链接无误。不得将已提交测试视作测试通过。


## Driver queue CMake minimum-version compatibility correction（2026-12-27 / v0.3.582）

- 将 Git 可执行文件查找从 `find_program(... REQUIRED)` 改为 CMake 3.16 可用的显式查找与缺失时报错，保持 probe 工程声明的 CMake 最低版本兼容。
- 此次仅修正 CMake 配置语法兼容性；仍待用户 VM 对 Release 与 Debug ASan/UBSan driver queue target 实际 configure/build/CTest。


## Livox IMU queue slot retention regression fix（2026-12-27 / v0.3.583）

- 用户在固定上游 driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的实际 queue harness 首轮 Release CTest 中取得 5/6 PASS；新增 `livox_pinned_driver_queue_association_tests` 失败，64 次断言均为 IMU 出队 `out.slot == 3` 不成立。其余 parser、registry、tracker、shutdown semaphore、mutex ring queue 五项通过；真实 driver queue sources 编译链接成功。
- 对固定 pin 的上游 `src/comm/lidar_imu_data_queue.cpp` 进行源码核对：`LidarImuDataQueue::Push()` 复制 `lidar_type`、`handle`、时间戳与 IMU 数值，但遗漏 `ImuData::slot`。因此这是生产队列字段丢失，不是测试断言误设；`ImuData::slot` 在 Push 的局部 `ImuData data` 中未赋值，Pop 后读取属于不确定值。
- 已更新 `navigation/livox_session_probe/tools/apply_driver_sample_association_overlay.py`：在 IMU queue Push copy 中新增 `data.slot = imu_data->slot;`，并保留原有 association copy。现有回归测试中的 slot=3 断言继续保留，确保此类丢字段回归会失败。
- 本次修复仅提交 overlay 应用脚本；用户独立 pinned driver 工作树尚未重新应用该脚本，Release build/CTest、ASan/UBSan 均待重新验证。当前不得将 queue association harness 记为通过。下一步用户拉取后重跑 overlay script（幂等）、`git diff --check`、Release CTest 六项；通过后再跑独立 Debug ASan/UBSan。
- 安全边界不变：association 仅诊断/追踪，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion；本次 VM 证据仅限 x86-64。


## Overlay script indentation correction（2026-12-27 / v0.3.584）

- 用户执行 v0.3.583 overlay 更新后，`py_compile` 报 `IndentationError`（脚本第 71 行）。由于 shell 未设置 fail-fast，后续命令仍运行；独立 driver 工作树仅显示此前 association copy，尚未出现 `data.slot = imu_data->slot`。因此随后 CTest 实际运行的是旧目标/旧源码，64 项 slot 断言失败不能视为对 slot 修复的复测。
- 已修正 `apply_driver_sample_association_overlay.py` 中新插入 edit block 的缩进。此提交只修脚本语法/格式，不改变测试预期；slot copy 仍需在独立 pinned driver clone 中实际应用后重新编译验证。
- 下一步必须先单独执行 `python3 -m py_compile` 并确认 rc=0，再执行 overlay script；随后检查 driver queue source 同时含 `data.slot = imu_data->slot;` 与 `data.association = imu_data->association;`，检查 diff，再重建并运行六项 Release CTest。不得用未重新编译的旧 binary 结果记为修复验证。
- 当前 driver queue harness 仍未通过；ASan/UBSan 暂缓。安全门保持关闭。


## Livox pinned driver queue association Release pass and overlay idempotence correction（2026-12-27 / v0.3.585）

- 用户已从 `nav` 拉取脚本缩进修复；`python3 -m py_compile` 返回 `PY_COMPILE_RC=0`。overlay 成功应用到独立 Livox ROS2 driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。
- 用户核对 IMU queue source 时确认 `data.slot = imu_data->slot;` 已加入，association 字段也已复制；`git diff --check` 无报错。Release build 明确重新编译实际 pinned driver 的 `ldq.cpp`、`lidar_imu_data_queue.cpp`、association/registry/parser sources 并成功链接测试目标；六项 CTest **6/6 PASS**。该结果首次验证了 slot 保留修复和实际 driver point/IMU queue association harness。
- Diff 检查同时发现 overlay 脚本重复插入了 `data.association = imu_data->association;` 两次。根因是通用 `edit()` 幂等判断条件错误：`new` 文本包含 `old` 文本时，重复执行不会识别目标替换已存在。已将 guard 修正为只要完整 `new` 片段已存在即跳过，避免脚本重复应用时再次插入相同字段；修正提交：`ee8e76ca1c78270b5810493928d6a16f098cef40`。
- **注意：** 用户当前独立 driver 工作树尚未应用这次最新的幂等脚本修正；现有工作树 diff 中 association 行重复两次，但本轮 Release harness 仍通过。重复赋值不改变当前测试语义，但在后续 sanitizer/完整 driver build 前，应先拉取最新 `nav` 并重新运行脚本，确认重复赋值被规整为单行，再检查 `git diff --check`。
- 下一步：用户拉取提交 `ee8e76c` 后，重新运行 overlay script（此操作应跳过已存在的完整新片段，不再重复插入），检查 `lidar_imu_data_queue.cpp` 中 slot 与 association 各恰好一处；随后执行独立 Debug ASan/UBSan configure/build/CTest 六项。只有 sanitizer 通过后，再考虑完整 driver ROS2 build 与更高层运行验证。
- 证据边界：本轮仅为 x86-64 Ubuntu VM 的 Release actual-source queue harness 6/6；不是 TSan、ARM64/Orin、真实 MID-360、ROS topic publication、metadata query 或 session trust 验证。association 仍仅诊断/追踪，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Overlay rerun duplicate-line normalization hardening（2026-12-27 / v0.3.586）

- 对 v0.3.585 的幂等 guard 修正再次审阅后，发现仅将 `edit()` 改为“完整 new 片段已存在则跳过”还不足以清理用户当前工作树中已经存在的连续重复 association 行：目标片段作为子串存在时会跳过替换，但尾随的第二行仍保留。
- 已在 overlay 脚本中增加 IMU queue association copy 专项规范化：在通用 edit 后，将连续重复的 `data.association = imu_data->association;` 收敛为单行；同时保留通用 edit 的完整片段幂等判断。最新脚本提交：`3650e65c9f757e98cb9ad276ca09771cf25a364e`。
- 用户尚未拉取该提交。下一轮先拉取，执行 `py_compile` 与 overlay script，然后确认 `data.slot` 恰好 1 处、`data.association` 恰好 1 处，再进行独立 Debug ASan/UBSan build/CTest。此前 Release 6/6 结果仍有效，但发生在 source 中 association 重复两行的状态；该重复赋值不影响当轮测试语义。


## Livox actual driver queue ASan/UBSan pass and duplicate-normalizer correction（2026-12-27 / v0.3.587）

- 用户在固定 Livox driver pin 的独立工作树上运行 overlay 后，slot copy count=1，但 association copy count 仍为 2；`git diff --check` 通过。复核脚本发现前一版清理逻辑将换行符写成字面反斜杠序列，导致连续重复行检测未命中。已改为按物理行读取，仅折叠相邻且完全相同的 association copy 行，保留行尾格式；修正提交：`45de061758f06dd351547154bbb7ddb5166c578f`。
- 用户本轮 Debug `ROBODOG_ENABLE_SANITIZERS=ON` configure/build 成功；日志显示重新编译实际 pinned driver 的 `ldq.cpp`、`lidar_imu_data_queue.cpp` 与 association/registry/parser sources；六项 CTest **6/6 PASS**。结合上一轮 Release **6/6 PASS**，队列 harness 在 x86-64 VM 的 Release 与 ASan/UBSan 两种构建配置均通过。
- **源码清理尚未验证：** 用户当前 driver checkout 仍有两条连续 association copy 行；本轮 sanitizer 通过的是这份重复赋值源码。重复赋值对结果无影响，但不能把 sanitizer 结果误写为清理后源码的验证。用户拉取 `45de061` 后需重跑 overlay，确认 slot 与 association copy count 均为 1，再执行 `git diff --check`。清理后至少重建并重跑 ASan/UBSan 六项 CTest；Release 结果已有相同逻辑下的通过证据。
- 下一步优先完成 overlay 清理验证，然后运行完整 Livox ROS2 Jazzy driver build。association 仍没有 SDK internal-info query adapter 或 ROS companion topic；metadata/session trust 与跨流时序保证未建立。保持 `sample_admission_allowed=false`、Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。证据不外推至 TSan、ARM64/Orin 或真实 MID-360。


## Livox overlay duplicate-line normalizer escape correction（2026-12-27 / v0.3.588）
- 用户拉取 v0.3.587 后重跑 overlay，报告 `SLOT_COUNT=1`、`ASSOCIATION_COUNT=2`；此前 ASan/UBSan CTest 仍为 6/6 pass，但运行源码包含重复 association copy 行，不能记为清理后验证。
- 复核 v0.3.587 脚本发现物理行比较仍写成 `rstrip("\\\\r\\\\n")`，Python 将其解释为剥除反斜杠字符集合，而不是 CR/LF；因此相邻行未被归一化。已修正为 `rstrip("\\r\\n")`，即实际 CR/LF 字符，并保留只删除相邻完全相同赋值行的限制。修正提交：a31e6da0328bdb12014ad54fd3b9ea29a249253c。
- **待用户验证：** 拉取该提交后运行 `py_compile`、overlay、确认 slot/association copy count 均为 1、`git diff --check`；随后重建并运行 ASan/UBSan 六项 CTest。之前 6/6 结果仍有效，但不代表修复后的归一化路径已验证。


## Livox driver overlay duplicate normalization and ASan/UBSan clean-source regression pass（2026-12-27 / v0.3.589）
- 用户拉取 normalizer 修复后重新执行 overlay：`py_compile` rc=0，`SLOT_COUNT=1`、`ASSOCIATION_COUNT=1`，`git diff --check` rc=0。确认物理行重复清理已生效。
- 对清理后的 pinned driver 实际源码重新构建 ASan/UBSan queue-association harness，成功重编 `ldq.cpp`、`lidar_imu_data_queue.cpp`、association/registry/parser 源码；CTest **6/6 passed**，无 sanitizer 报告出现在用户提供的输出中。此次结果可记为 clean-source 回归通过。
- 证据边界：x86-64 Ubuntu VM、固定 upstream commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`、独立 overlay、实际 driver queue source；仅覆盖当前六项 parser/registry/association/semaphore/ring-queue/point+IMU queue 测试，不代表完整 ROS2 driver build、真实 MID-360 数据、SDK callback drain、TSan 或 ARM64/Orin。
- 下一步 M1：在同一独立 verify workspace 执行完整 ROS 2 Jazzy `livox_ros_driver2` package build，确认新增 ROS2 编译单元和消息依赖集成；仍保持 Unknown metadata diagnostic-only、`sample_admission_allowed=false`，不开放 Point-LIO 输入门。



## Livox ROS2 full-driver build exposed duplicate Lds association injection（2026-12-27 / v0.3.590）

- 用户在固定 Livox ROS2 driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`、Ubuntu 24.04 / ROS 2 Jazzy 独立验证工作树运行完整 package build，CMake configure/generate 成功，但 C++ 编译失败。错误集中在 overlay 修改的 `lds.h` / `lds.cpp`：`CaptureSampleAssociation()` 重复声明和重复定义，`StorageImuData()` 中 association 局部变量重复声明。PCL CMP0144 仅为 developer warning，不是失败原因。
- 用户随后执行的 `ros2 pkg prefix`、`ros2 pkg executables` 和 `find install/` 读取的是之前残留的 install tree；由于本轮 colcon build 返回 2，不得将这些残留安装文件视为当前源码构建成功或新产物。
- 根因定位到 overlay 脚本对 Lds 集成片段的重复注入未被现有 normalizer 覆盖。已更新 `apply_driver_sample_association_overlay.py`：增加 Lds 声明去重、按 C++ 花括号边界保留唯一 CaptureSampleAssociation 定义、StorageImuData ingress association block 规范化及严格唯一性 postcondition；若仍有重复则 fail-fast，不继续报告 overlay 成功。
- 本轮先后提交脚本修正：`7bd60ddbf22b0d0eecd951cea3b89e84a94b83de`（增加规范化）及 `b0fe6a62e6fab44c9c5aa689f5f0229e5e830e07`（修复规范化 helper 中换行匹配字面量）。当前 TaskPlan v0.3.590 记录失败证据与修复待验证状态。
- **待用户验证：** 拉取最新 `nav`；先对脚本执行 `py_compile`，在当前独立 pinned driver 工作树重跑 overlay；核对 `lds.h` 声明计数=1、`lds.cpp` 定义计数=1、`StorageImuData()` association 声明/捕获块各一份，并检查 `git diff --check`。随后完整重建 ROS 2 Jazzy driver。构建失败前的 install 产物不得用于 runtime 验证；成功后才重新检查 package prefix、executable 与 launch/config 安装文件。
- 安全边界不变：association 仅诊断/追踪，Unknown metadata 不可信；`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。当前证据仅为 x86-64 VM，不外推至 ARM64/Orin 或真实 MID-360。

## Livox Lds overlay normalizer syntax and IMU uniqueness postcondition fix（2026-12-27 / v0.3.591）

- 用户拉取 v0.3.590 后执行 overlay，py_compile 在脚本第 276 行报 SyntaxError: unexpected character after line continuation character。检查 GitHub 脚本发现 helper 调用与后续 subprocess.run 之间被写入字面量反斜杠-n，而非实际换行；因此脚本完全未执行，Lds header/source/StorageImuData 中的五项重复计数仍均为 2。git diff --check 通过仅表示工作树空白格式无问题，不代表 overlay 正确应用。
- 已修复脚本 main 中的实际换行，并加强 StorageImuData() 规范化后置条件：局部 association 声明、CaptureSampleAssociation(imu_data->handle, ...) 捕获调用、imu_data->association = association 赋值分别必须恰好出现一次，否则 fail-fast。提交：f437df2a3b48507f7ecb3d77b5ab6251289072e4。
- 待用户验证：拉取最新 nav；先执行 python3 -m py_compile；再运行 overlay，核对 Lds declaration/definition 各为 1、StorageImuData 三项计数各为 1、git diff --check 通过。只有这些检查通过后，才重新执行完整 ROS 2 Jazzy driver build。上轮构建失败后残留的 install 目录不得用于 runtime 结论。
- 安全边界不变：association 仅诊断/追踪，sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion；当前证据不外推至 ARM64/Orin 或真实 MID-360。


## Livox ROS2 Jazzy full-driver build and install verification pass（2026-12-27 / v0.3.592）

- 用户在独立 verify workspace `~/workspace/livox_driver2_m1_verify_20261227` 对固定上游 Livox ROS2 driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 与当前 sample-association overlay 执行完整 ROS 2 Jazzy package build。colcon 输出 `Summary: 1 package finished`，`COLCON_BUILD_RC=0`；C++ 编译/链接成功，实际编译包含 `lds.cpp`、`lddc.cpp`、`lidar_imu_data_queue.cpp`、metadata registry 与 sample association sources。
- build 后 source 当前 verify workspace install overlay，`ros2 pkg prefix livox_ros_driver2` 指向该 workspace 的 `install/livox_ros_driver2`；`ros2 pkg executables livox_ros_driver2` 返回 `livox_ros_driver2_node`；安装目录列出 MID360 配置与 `launch_ROS2` 下多个 launch 文件。此前重复 Lds 声明/定义及 StorageImuData 重复关联注入问题已不再阻挡完整 package build。
- 这首次验证当前 association overlay 与固定 Livox driver 在 Ubuntu 24.04 / ROS 2 Jazzy x86-64 VM 中完成全包构建和安装集成。用户最后复制的检查命令尾部被终端粘贴破坏，但完整 build rc、package prefix、executable 与安装文件输出均明确，不影响 build pass 结论。
- **证据边界：** 这是 x86-64 VM 上的源码构建/安装验证，不是设备在线验证；没有真实 MID-360 UDP 点云/IMU、SDK internal-info query callback、metadata validation、ROS companion association topic、Point-LIO admission 或 ARM64/Orin 证据。Unknown metadata 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。
- 下一步：对已安装 driver 执行无设备启动与 SIGINT 退出路径验证，确认启动日志、节点退出/析构路径和进程清理；该验证通过后，再推进 SDK metadata query callback 与真实 association/metadata 对外契约设计。不能因 no-device startup pass 而放开 Point-LIO 输入门。


## Livox installed no-device startup and SIGINT shutdown verification pass（2026-12-27 / v0.3.593）

- 用户在已构建安装的独立 verify workspace `~/workspace/livox_driver2_m1_verify_20261227` source ROS 2 Jazzy 与 driver install overlay，`ros2 pkg prefix` 指向该 workspace，`ros2 pkg executables` 正确列出 `livox_ros_driver2_node`。
- 使用独立最小配置 `no_device.json`（`lidar_summary_info.lidar_type=0`），在 `ROS_DOMAIN_ID=101` 下运行 `timeout --signal=INT --kill-after=5s 8s ros2 run livox_ros_driver2 livox_ros_driver2_node`。日志确认 Driver Version 1.2.6、raw lidar source、配置文件加载、`config lidar type: 0`、`Init lds lidar success!`。
- 到期后 `timeout` 发送 SIGINT，日志出现 rclcpp signal handler、`DistributeImuData is RequestExit`、`DistributePointCloudData is RequestExit`，随后 `lddc` 与 `lds` destructor 日志。返回码 `NO_DEVICE_RUN_RC=124` 与 timeout 到期预期一致；进程检查 `PROCESS_CHECK_RC=1`，未发现残留 `livox_ros_driver2_node`。
- **验证结论：** 固定 upstream pin + 当前 association overlay 在 Ubuntu 24.04 / ROS 2 Jazzy x86-64 VM 上通过全包构建/安装、无设备初始化、SIGINT shutdown/destructor 与无残留进程检查。不是实际 LiDAR 连接、SDK callback in-flight drain、真实设备断电/拔线或 ARM64/Orin 证据。
- 下一步进入 SDK internal-info 查询回调与 metadata registry 的生命周期/线程安全审计和实现：先明确 SDK 回调签名、响应对象所有权/生命周期、回调并发与 Uninit drain 顺序，再接入 registry 状态更新及 point/IMU association snapshot。必须继续保持 Unknown metadata diagnostic-only、`sample_admission_allowed=false`、Point-LIO OutputGate Closed；没有 metadata validation 与独立数据链验收前不得放行 Point-LIO。


## Livox SDK2 internal-info query callback and shutdown lifecycle audit（2026-12-27 / v0.3.594）

- 对固定 SDK2 upstream pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4` 及项目 Patch 0001/0002 进行逐项源码审计。原始 API 的 `QueryLivoxLidarInternalInfoCallback` 只提供裸 `LivoxLidarDiagInternalInfoResponse*`，没有响应字节长度；原始接收响应指向 `DeviceManager::OnData()` 的局部 UDP 接收缓冲区，不能在 callback 返回后保留。ACK callback 在 command I/O worker 的收包路径同步执行，timeout callback 由同一 command I/O loop 的 timer 路径执行。
- Patch 0001 增加兼容性 companion API `QueryLivoxLidarInternalInfoWithSize()` / `QueryLivoxLidarInternalInfoCallbackWithSize`，传递 `const uint8_t* + response_size`；ACK 分发路径通过 `command.packet.data_len` 传递实际 payload 长度，timeout dispatch 对 size-aware callback 传递空数据/0 长度。旧 callback ABI 保持不变。项目现有 `parse_internal_info_response(data,size)` 与 `copy_callback_response(data,size)` 可直接用于回调内限长检查、深拷贝及严格 TLV 校验；禁止使用旧 API 后从 `param_num` 推算缓冲区长度。
- Patch 0002 将三个 IO worker 的 `StopAndJoin()` 纳入 `DeviceManager::Destory()`，先排空当前 OnData/OnTimer callback，再清理 DeviceManager 与 command/data handlers；SDK Uninit 先停止 detection、准备 logger shutdown，再 Destroy DeviceManager，随后 Destroy logger/data/general command handlers。由此修正对原始 upstream 的关闭缺口判断：该缺口在未打补丁源码中存在，但当前候选 Patch 0002 已增加实际 join 屏障。调用约束仍是外部控制线程单次串行调用 Uninit；不能从 SDK callback 内调用，也不能并发多次 Uninit；传给 SDK 的 client_data/adapter 必须至少存活至 Uninit 返回。
- 线程安全结论：command ACK 与 timeout callback 在单一 command I/O worker 上串行；registry 自身仍须保持线程安全，因为 query begin、point ingress、IMU ingress 与 callback completion 来自不同线程。SDK callback 应只做状态检查、限长深拷贝和轻量 registry completion，不执行 ROS publish、阻塞等待或 Point-LIO reset。
- 尚未实现的关键集成前置条件：`DeviceMetadataRegistry::begin_mid360_query()` 要求可信 expected serial number；driver 的 `broadcast_code` 不能未经源码/配置契约确认就当作设备 SN。需要先明确从 SDK detection data / driver configuration 获得并绑定 expected SN 的来源，以及 query 启动/重试/去重与 handle 生命周期；随后才实现 query adapter。SDK handle 必须与 driver ingress handle 的映射保持一致。metadata query generation 只关联查询完成，不构成 reboot epoch 或 point/IMU ingress fence。
- 本轮为固定 pin 源码与候选补丁审计，不是新增用户 VM 测试。既有 Patch 0001/0002 Release、ASan/UBSan 合成测试证据仍按 v0.3.542 及相关条目限定；本轮未新增真机、ARM64/Orin、TSan 或设备断电/重启证据。
- 下一步：确认 expected SN 的权威来源及 driver SDK handle 对应关系；随后实现 size-aware SDK query adapter，callback 内调用 `copy_callback_response`，再以 generation 完成 registry 状态更新，并增加 callback timeout、null/oversize/truncated response、stale generation、duplicate query、Uninit drain 的集成测试。association 仍仅诊断/追踪，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 device-discovery identity callback patch prepared（2026-12-27 / v0.3.595）

- 已根据固定 SDK2 pin 源码确认：配置模式的 `GeneralCommandHandler::HandleDetectionData()` 在首次检测时取得 `DetectionData::sn[16]`，并保存到内部 `DeviceInfo::sn`；但现有 public API 没有可靠的首次发现 SN 回调。driver 的 `SetLivoxLidarInfoChangeCallback` 在 `LivoxLidarSdkInit()` 之后才注册，且其语义是后续 loader/config change，不适合作为首次检测 identity source。driver 配置 parser 也只读取 IP 与配置参数，不提供独立 expected SN。
- 新增 `navigation/livox_session_probe/patches/0003-sdk2-v1.3.1-device-discovery-callback.patch`：新增 `LivoxLidarDeviceDiscoveredCallback` 类型和 `SetLivoxLidarDeviceDiscoveredCallback()` API；SDK 首次创建某 handle 的 DeviceInfo 时，把 handle、dev_type、固定长度 SN bytes 与 IP 复制到临时 `LivoxLidarInfo`，同步通知应用。API 文档要求在 `LivoxLidarSdkInit()` 前注册；callback 在 command I/O worker 执行，info 指针仅 callback 期间有效，应用必须立即复制 SN，不能阻塞等待 SDK callback。
- 对 patch 0003 的 unified-diff hunk contexts/line counts 执行本地结构检查，并将 patch 0001、patch 0002、patch 0003 按顺序映射到固定 SDK2 pin 文件内容；8 个 patch 0003 hunks 均找到唯一匹配上下文，hunk line counts 全部一致。此检查不是 `git apply --check` 或编译，仍须用户在干净 pin checkout 实际应用和构建。
- README 已追加 patch 0003 用法、顺序与验证边界。尚未修改 pinned driver overlay 去注册新 callback，也尚未发起 metadata query；当前不声称 SDK patch 已 apply/build。后续应在 driver 的 `LdsLidar::InitLivoxLidar()` 中、`LivoxLidarSdkInit()` 之前注册发现 callback，callback 只把 SN/handle/device type 复制到线程安全队列或 registry；查询动作应从非 SDK callback 上下文发起，使用 Patch 0001 的 size-aware API，callback 内深拷贝实际响应长度，再完成 registry generation 状态更新。
- Handle 使用同一 SDK handle：SDK detection callback 的 handle 与 SDK point/IMU data callback 传入的 handle 是同一设备标识；driver ingress `PointPacket.handle` / `ImuData.handle` 直接来自 SDK data callback。仍需通过 driver 集成构建和测试确认 overlay 传递没有改变该身份。
- 安全边界不变：metadata query generation 不是 reboot epoch；首次发现 SN + query metadata 不能证明 in-flight UDP、队列或 ROS/DDS 样本属于同一硬件生命周期。association 仅诊断/追踪，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。

## Livox SDK2 patch-0003 application attempt and Release regression evidence review（2026-12-27 / v0.3.596）

- 用户上传的完整终端输出位于 `log/log192.txt`。验证工作树为 `~/workspace/livox_sdk2_patch_apply_audit_20261227/Livox-SDK2`，SDK HEAD 确认为固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`。
- 本轮命令粘贴/终端输入明显损坏：patch 检查命令后出现拼接文本 `fifi ...`，后续构建命令与状态回显也有 `echo "CONFIG_RC=$?"` / `echo "BUILD_RC=$?"` 这种回显即时 shell 状态而非保存变量值的写法。因此不能依据 `PATCH3_CHECK_RC=0` 认定 patch 0003 检查通过；同一段输出明确出现 `error: patch failed: include/livox_lidar_api.h:120`。也没有可信证据表明 patch 0003 已成功 apply。
- Patch 状态检查输出：patch 0001 reverse-check 在 `sdk_core/CMakeLists.txt:145` 失败（`PATCH1_REVERSE_RC=1`）；patch 0002 reverse-check 通过（`PATCH2_REVERSE_RC=0`）。因此当前 SDK 工作树不能被描述为已完整、干净地应用 patch 0001+0002；必须先只读检查工作树 diff/status 和 patch 状态，避免在未知/混合状态继续叠加 patch 0003。
- 在该 SDK 工作树上随后完成 Release configure/build，构建输出到 100%，生成 shared/static SDK library 与六个测试目标；CTest 六项全部通过（protocol bounds、command-handler ACK、IO-thread shutdown、epoll/poll/select wakeup-init-failure，6/6）。这可记录为该工作树当前源码状态下的 Release build/CTest pass；但由于 patch 状态不清，不能把它归因于 patch 0003，也不是 patch 0003 的验证。
- 下一步先执行只读诊断：`git status --short`、`git diff --stat`、`git diff -- sdk_core/CMakeLists.txt`，分别独立执行 patch 0001/0002 reverse-check 与 patch 0003 `git apply --check`，每条命令紧接着保存并打印 `$?`，不把多条命令粘贴成一段混杂管道。随后使用全新独立目录从精确 pin clone，按 0001 → 0002 → 0003 顺序逐个 `git apply --check`、逐个 apply，再 Release build/CTest；不修改或清理现有 audit checkout。
- 安全边界：patch 0003 尚未被证明应用或构建；没有 device-discovery callback runtime evidence。即使 Release 6/6 通过，也只是 x86-64 VM synthetic tests，不证明真实 MID-360 callback/UDP 行为、ARM64/Orin 或 session fencing。metadata association 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 Patch 0003 API hunk context correction after Patch 0001（2026-12-27 / v0.3.597）

- 用户上传的 log193 只读诊断确认 SDK 工作树仍固定在 f5d9375f84efe2b15bc0a052d3e18482ed13adf4；31 个已修改文件及未跟踪的 build-patch0003-release/、sdk_core/tests/ 均保留，未执行清理或覆盖。
- Patch 0002 reverse-check 通过；Patch 0001 reverse-check 仍仅在 sdk_core/CMakeLists.txt 失败，不能据此判定其余 Patch 0001 hunks 未应用。Patch 0003 git apply --verbose --check 明确显示：livox_lidar_def.h 可检查，general_command_handler.h、general_command_handler.cpp、livox_lidar_sdk.cpp 的 hunks 均可匹配；唯一失败是 include/livox_lidar_api.h 的 discovery setter hunk。rg 未在当前 SDK include/sdk_core 中找到 discovery callback 符号，说明该功能尚未部分落入此工作树。
- Patch 0001 已在 livox_lidar_api.h 增加 size-aware query API；Patch 0003 原 API hunk 仅以单行 setter 作为上下文，应用时未能匹配。已修正 Patch 0003 的 API hunk，改用 setter 前完整、稳定的 Doxygen 注释与声明作为上下文，避免仅依赖过短 hunk/原始行号。修正提交：c3c1cbb5c6d9218dc9caa4eb6f8f71824512d4e3。
- 尚未验证修正后的 Patch 0003。不要在当前混合 audit checkout 直接 apply。下一步在全新目录从固定 SDK pin 开始，依次验证并应用 Patch 0001、0002、0003；每个补丁分别记录 git apply --check、apply rc 与 git diff --check，随后 Release build/CTest。现有 audit checkout 和构建目录继续保留。
- 证据边界：本轮只更新补丁文本上下文，没有 SDK apply/build/runtime 证据。Patch 0003 callback 线程、SN 缓冲区语义、device-discovery 时序仍需在固定 pin 源码与集成测试中复核。metadata association 仍 diagnostic-only，sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 Patch 0003 API hunk re-anchored against Patch 0001 state（2026-12-27 / v0.3.598）

- 用户在全新固定 SDK2 pin checkout 中确认 Patch 0001 与 0002 均按序成功应用且各自 `git diff --check` 通过；Patch 0003 的唯一失败仍在 `include/livox_lidar_api.h`。
- 对照本地实际文件：Patch 0001 已在 `SetLivoxLidarInfoChangeCallback()` 之后插入 `QueryLivoxLidarInternalInfoWithSize()`；Patch 0003 原 hunk 虽以 setter 的完整 Doxygen 注释为上下文，但在组合状态下仍未匹配。终端输出显示行内容与空白可见形式相同，未发现 CRLF 或明显尾随空格证据；具体 Git apply 匹配失败原因仍未被证明。
- 已将 Patch 0003 API hunk 改为以 Patch 0001 保持不变的 `livox_status QueryLivoxLidarInternalInfo(...)` 声明作为唯一上下文，并在该声明之前插入 discovery callback API。新 hunk 预期旧行数 1、新行数 5，避免继续依赖 setter 周围的 Doxygen/context。
- 本次只修改 `0003-sdk2-v1.3.1-device-discovery-callback.patch`；尚未在 VM 验证新 hunk，也未应用 Patch 0003、构建 SDK 或运行 callback。不得将其记录为通过。
- 下一步：用户 pull 后，在**新的全新 checkout** 固定 SDK pin，依次 apply/check Patch 0001、0002、0003；每个 patch 分别保存 rc 并执行 `git diff --check`。原 `livox_sdk2_patch0001_0003_clean_20261227` 保留不动。只有三补丁完整 apply 后才进入 Release build/CTest。
- 安全边界不变：即使补丁通过构建，也不能据此证明真实 MID-360 callback/UDP 行为、ARM64/Orin 或硬件 session fencing；metadata association 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 Patch 0001–0003 clean application pass and discovery-worker context correction（2026-12-28 / v0.3.600）

- 用户在全新独立 checkout `~/workspace/livox_sdk2_patch0001_0003_clean2_20261227` 上确认基线 HEAD 精确为 SDK2 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，clone 与 detached checkout 均 rc=0。随后 Patch 0001、0002、0003 按顺序分别执行 `git apply --check`、实际 `git apply` 和 `git diff --check`，九项 rc 全部为 0；最终 diff 覆盖 32 个文件，约 430 insertions / 58 deletions，包含 `sdk_core/tests/`。
- 这首次证明当时仓库版本中的 Patch 0001+0002+0003 可以在干净固定 pin checkout 上顺序完整应用。该结果仍只是 patch application / whitespace gate，不是 SDK configure/build/CTest，更不是 callback runtime 或真实设备验证。clean2 checkout 应保留，不在其上重新应用或混入后续修改。
- 对固定 pin 的 `DeviceManager::CreateDetectionChannel()` 与 `CreateCommandChannel()` 复核发现：detection socket 与 broadcast detection socket 注册到 `detection_io_thread_->GetLoop()`；command/data channel 分别注册到各自 IO worker。因此 `GeneralCommandHandler::HandleDetectionData()` 中新增的 device-discovery callback 实际运行在 detection IO worker，而不是 command IO worker。此前 v0.3.595 对回调线程的描述不准确，现由本条及 README 修正；Patch 0003 API 注释也改为 detection IO worker。
- 同时核对 `HandleDetectionData()`：若 `devices_.find(handle)` 已存在，函数会在现有设备更新/handle/SN 冲突日志路径后提前返回；新增 callback 位于新 handle 的 `DeviceInfo` 首次建立分支。因此它按当前源码只在每个 handle 首次登记时调用，不会对同一 handle 的每次周期检测重复触发；同一 handle 后续 SN 冲突也不会触发新的 discovery callback。调用方不能把该 callback 当作 reboot/change event。
- callback 使用栈上临时 `LivoxLidarInfo discovered_info{}`；`sn[16]` 通过固定长度 memcpy 复制，指针仅在 callback 期间有效。消费者必须立即复制全部 16 字节并按 bounded bytes 处理，不得假设 NUL 终止。callback 应保持轻量、非阻塞；后续 metadata query 应由独立控制/工作队列发起。注册仍必须发生在 `LivoxLidarSdkInit()` 前。
- 为纠正错误线程注释，已更新 Patch 0003 与 `navigation/livox_session_probe/README.md`。**clean2 的成功应用记录发生在这次注释文字修正之前**；尽管补丁 hunk 上下文和代码变更未改变，仍须在新的 clean3 checkout 对最终 patch 0001→0002→0003 再做一次 apply/check/diff-check，之后才使用该 final patch set 运行 Release build 与六项 CTest。
- 下一步：保留 clean2；用户 pull 最新 nav 后创建新 clean3，从固定 pin 顺序应用最终版三个补丁。全部通过再做 SDK Release configure/build、确认六个 CTest 注册并运行全部六项；通过后再运行 ASan/UBSan 组合验证。不要在未构建前宣称三补丁 SDK 构建通过。
- 安全边界不变：此 patch application 不证明真实 MID-360 discovery callback 执行、设备 SN 语义/重启 epoch、UDP/point/IMU session fence、ARM64/Orin 或 Windows。association 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


- **v0.3.600 语义补充：** 继续审阅固定 pin 的 `VerifyNetSegment()` 发现，view mode 只做 host/lidar subnet 校验；configured mode 不在该函数按配置过滤检测设备。因此 Patch 0003 类型注释与 README 不再声称 callback 只报告“configured device”，改为“SDK 接受首次检测记录并为新 handle 建立 `DeviceInfo`”。它不是配置匹配结果、reboot event 或 identity-change event。相同 handle 后续 SN 不一致时 upstream 仅记录 conflict 并提前返回，不会重新触发该 callback。
- 因为最终 patch 文件在 v0.3.599 后又有一处**新增注释措辞**调整，clean2/此前 clean3 均不代表最终字节版本的应用证据。请在新 clean checkout 上对当前 Patch 0001→0002→0003 完整重做 apply/check/diff-check，再进行构建。


## Final SDK2 Patch 0001–0003 clean3 application pass（2026-12-28 / v0.3.601）

- 用户在新建的 `~/workspace/livox_sdk2_patch0001_0003_clean3_20261228` 验证最终版补丁栈；clone 与 detached checkout 成功，初始 HEAD 精确为 SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`。
- 最终版 Patch 0001、0002、0003 顺序应用，所有阶段均成功：三个 `git apply --check`、三个实际 `git apply`、三个 `git diff --check` 均为 rc=0，最终 `STACK_OK=1`。变更统计为 32 个文件、约 430 insertions / 58 deletions，包含 `sdk_core/tests/`。
- 此结果验证的是 v0.3.600 最终补丁字节版本的 fresh-pin sequential application 和 whitespace；不是 SDK configure/build/CTest。clean3 作为最终应用证据工作树保留，不重复应用 patch、不覆盖或清理。
- README 已同步为最终状态：patch stack fresh-apply pass；combined Release build + 六项 CTest pending；discovery callback 尚无 runtime evidence；仍未发起 SDK metadata query，也未集成到 ROS2 driver。
- 下一步在 clean3 新建独立 `build-release-final`，显式设置 `-DLIVOX_SDK_BUILD_TESTS=ON`、`-DCMAKE_BUILD_TYPE=Release`，执行 SDK 顶层完整 configure/build；先用顶层 `ctest -N` 确认六项全部注册，再运行单轮 CTest 及 `--repeat until-fail:20`。要求看到 shared/static SDK、samples 和六个测试目标均完成构建；CTest 未发现测试不能算通过。通过后，再在独立 Debug ASan/UBSan build dir 完成同样六项验证。
- 验证边界：Ubuntu 24.04 / ROS 2 Jazzy 主工作区当前不是本 SDK build 的测试范围；本 SDK 构建/合成 CTest 仅为用户 x86-64 Linux VM 的 fixed-pin patch stack 证据，不能外推到 ARM64/Orin、Windows、真实 MID-360 UDP、设备发现 callback 实时线程/重入或真实关机行为。Patch 0003 callback 的实际线程是 detection IO worker，报告首次为新 handle 建立 `DeviceInfo` 的 detection；同 handle SN conflict/reboot 不产生第二次 callback。metadata association 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## SDK2 Patch 0001–0003 combined Release build and CTest pass（2026-12-28 / v0.3.602）

- 用户在最终 clean3 工作树 `~/workspace/livox_sdk2_patch0001_0003_clean3_20261228`、SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`、Patch 0001→0002→0003 最终版完整应用状态下执行顶层 Release 构建。configure 使用 `-DCMAKE_BUILD_TYPE=Release -DLIVOX_SDK_BUILD_TESTS=ON`，返回 `CONFIG_RC=0`；顶层完整构建包含静态库、共享库、samples 和六个 CTest 目标，100% 完成并返回 `BUILD_RC=0`。
- CTest discovery `ctest -N` 返回 `DISCOVERY_RC=0`，明确注册六项：`livox_sdk_protocol_bounds_test`、`livox_sdk_command_handler_ack_test`、`livox_sdk_io_thread_shutdown_test`、`livox_sdk_wakeup_init_failure_test`（Linux epoll）、`livox_sdk_poll_wakeup_init_failure_test`、`livox_sdk_select_wakeup_init_failure_test`。
- Release 单轮 CTest 六项全部通过（6/6，`CTEST_RC=0`）。随后 `ctest --repeat until-fail:20` 对六项测试分别连续运行 20 次，累计 120 次执行全部通过（`REPEAT_RC=0`），没有 test failure。
- 构建输出存在旧版 bundled spdlog 的 `char8_t` C++20 compatibility warning、RapidJSON 诊断 pragma warning，以及项目 CMake 最低版本 deprecation warning；它们未导致 configure/build 失败。当前无证据表明这些 warning 是本次 patch 新引入，后续可独立评估，不阻塞本次 Release gate。
- **验证结论：** 最终 Patch 0001+0002+0003 组合在固定 SDK2 pin 的全新 clean3 checkout 上通过 patch sequential application、Release configure/build、六项 CTest 单轮及 20 次重复回归。证据范围为用户 Ubuntu 24.04 x86-64 VM 的 Release 构建与合成测试；不证明 ASan/UBSan、TSan、ARM64/Orin、Windows、真实 MID-360 UDP/设备发现 callback/设备断电或真实硬件关机行为。
- 下一步：在 clean3 中使用独立 build dir 进行 Debug ASan+UBSan configure/build，确认六项测试均注册并全部运行，再评估 sanitizer 输出。TSan 仍受该 VM GCC runtime 的 `unexpected memory mapping` 历史限制，不将其失败解释为 race，也不记录为通过。其后再推进 discovery callback 的 driver 集成及 metadata registry 查询适配；目前尚无该 callback 的真实设备 runtime evidence，亦未完成 SDK metadata query 集成。
- 安全边界不变：device-discovery callback 仅在 detection IO worker 首次为新 handle 建立 `DeviceInfo` 时触发，不能作为 reboot/identity-change 通知；临时 `LivoxLidarInfo*` 和固定 16-byte SN 必须在 callback 内深拷贝。metadata association 仍 diagnostic-only，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## SDK2 Patch 0001–0003 combined Debug ASan/UBSan gate pass（2026-12-28 / v0.3.603）

- 用户在最终 clean3 工作树 `~/workspace/livox_sdk2_patch0001_0003_clean3_20261228` 上确认 SDK2 固定 pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`，`git diff --check` 无输出；独立构建目录 `build-asan-ubsan-final` 起始不存在。终端开头有重复/粘连的命令文本，但后续显式保存变量的结果清晰：configure `ASAN_UBSAN_CONFIG_RC=0`。
- Debug ASan+UBSan 完整构建覆盖 SDK static/shared、samples 与六项 test executables，输出到 100%，`ASAN_UBSAN_BUILD_RC=0`。CTest discovery 明确列出六项，`ASAN_UBSAN_DISCOVERY_RC=0`。
- 环境变量 `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`、`UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1` 下，单轮 CTest 六项通过（6/6，`ASAN_UBSAN_CTEST_RC=0`）；`--repeat until-fail:20` 六项分别连续 20 次、合计 120 次执行通过（`ASAN_UBSAN_REPEAT_RC=0`）。用户提供输出中没有 ASan/LSan/UBSan 报告或 test failure。
- **验证结论：** 最终 Patch 0001+0002+0003 组合已在 Ubuntu 24.04 x86-64 VM 上通过 fixed-pin clean application、完整 Release 构建、六项 Release CTest + 20 次重复，以及独立 Debug ASan+UBSan 构建、六项 sanitizer CTest + 20 次重复。TSan 未通过也未重新尝试；历史 GCC TSan runtime `unexpected memory mapping` 仍是环境限制。上述均为合成测试，不证明实际 MID-360 UDP、发现 callback 运行、设备重启、ARM64/Orin、Windows 或硬件关机。
- 下一步从 SDK patch validation 转入 M1 driver integration。先审计 pinned driver 中 SDK init 前注册顺序、LdsLidar 的生命周期及退出顺序，再将 discovery callback 做成只复制固定 16-byte SN/handle/device type 到有界线程安全队列的轻量 callback；必须在 `LivoxLidarSdkInit()` 已返回成功后才允许独立 worker 发起 size-aware internal-info query，避免 discovery callback 在 Init 内被触发时 worker 与 SDK 初始化并行。worker 的停止、排空与 `LivoxLidarSdkUninit()` 顺序须证明不会遗留 SDK callback 指针或并发 Uninit。
- discovery SN 是 SDK 首次接受新 handle 时的检测报文身份字段，不是设备 restart/identity-change event；同 handle 后续 SN conflict 不会再次触发 callback。不能将 callback 当作 reboot epoch。查询结果与 SN 通过严格解析后只更新 metadata registry；registry generation 只关联查询 completion，不构成跨 point/IMU 的 sample epoch。association 继续诊断用途，`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox driver overlay baseline correction after pinned-source audit（2026-12-28 / v0.3.604）

- 完成 SDK2 最终 Patch 0001→0002→0003 组合的 Debug ASan+UBSan gate：固定 SDK pin clean3 的 configure/build/CTest discovery 均 rc=0；六项 CTest 单轮 6/6、`--repeat until-fail:20` 共 120 次通过，用户输出未见 sanitizer report。对应用户 VM 证据只适用于 Ubuntu 24.04 x86-64 合成测试；TSan、设备 runtime、ARM64/Orin 和物理 MID-360 仍未验证。
- 对固定 pinned Livox ROS2 driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的 GitHub 源码逐文件核对，发现当前 `apply_driver_sample_association_overlay.py` 部分点云接线 hunk 错误地假设 upstream `Lds::PushLidarDataLocked()` 存在；该 pin 的原始 `src/lds.h` / `src/lds.cpp` 实际只有公开的 `Lds::PushLidarData()`，不存在 `PushLidarDataLocked`。同时 registry/tracker 成员插入点不应锚定不存在的 locked-push 声明。
- 已修正 overlay 脚本：元数据 registry/tracker 成员改为锚定 pinned header 中真实的 `request_exit_` 成员；point ingress 改为在两处真实 `PushLidarData()` 调用前捕获 association，并将实际 `PushLidarData()` 实现及其 `QueuePushAny()` 调用扩展为携带 association。脚本不再引用 `PushLidarDataLocked`。
- **此 overlay script correction 尚未在全新 pinned driver clone 上执行或构建。** 先前已经通过的 driver build / queue harness 是之前 overlay 版本的用户 VM 证据，不能自动转移为这次脚本修正后的证据。后续必须新建独立 clean verify clone，确认 HEAD 精确 pin、运行当前脚本、检查 diff、构建和重跑 queue association CTest；保留此前 verify workspace 作为历史证据，不覆盖。
- Discovery callback 集成暂不直接叠加到旧 overlay：先把可重复的 base association overlay 在真实 pin 上重新跑通；随后再设计 callback 的轻量 bounded queue、SDK Init 成功后才启动 query worker、查询 context 生命周期及 worker-before-Uninit / SDK callback drain 顺序。发现 callback 仅用于复制 detection SN/handle/device type，不是 reboot event；size-aware metadata query 也不产生 point/IMU 跨流 session epoch。
- 安全不变量不变：association 只提供诊断元数据，`sample_admission_allowed=false`；Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox driver overlay queue-copy anchor correction and clean-source preflight（2026-12-28 / v0.3.605）

- 用户在全新 clone `~/workspace/livox_driver2_m1_verify2_20261228/src/livox_ros_driver2` 确认 driver HEAD 为精确 pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，clone/checkout rc=0。运行 overlay 时在 `src/comm/ldq.cpp` 的 queue-pop edit 失败：脚本错误期待 `storage_packet->points = source.points;`，但 pinned upstream 实际实现为 `QueuePrePop()`，分别复制 base_time、points_num 和 point vector。失败前已将部分头文件/核心文件写入 verify2；用户 `git diff --check` rc=0。该目录为**部分 overlay**，必须保留，不再重跑脚本或据其进行构建验收。
- 用户随后在部分 overlay 未完整应用的状态下执行 colcon，构建 rc=2。首要编译错误是 `robodog_livox_session/sample_association.hpp` 不在 include search path：此前脚本在修改 queue-pop hunk 时已提前退出，因此后续 CMake source/include directory 编辑从未执行。这不是完整 overlay 的构建结果，也不能用来评价完整 overlay 的编译正确性。
- 已依据 pinned upstream `src/comm/ldq.cpp` 修正两个真实数据传递位置：`QueuePrePop()` 从 ring slot 向 `StoragePacket` 拷贝 handle、lidar_type、association；`QueuePushAny()` 将 `PointPacket` 的 handle/lidar_type、base_time、association 写入 ring slot。旧的 `storage_packet->points = source.points` 和 `dest.points_num` 假设已移除。
- Overlay 脚本增加 preflight：要求 driver git 工作树干净，且检查 queue、Lds、CMake 所有关键 pinned-source anchors 在任何文件写入前均匹配；若不匹配，在修改前终止。由于 preflight 要求 clean clone，`package_ROS2.xml` 到 `package.xml` 的复制必须放在 overlay 成功后、colcon build 前执行。
- 顺带复核 SDK2 pinned `DeviceManager`：configured path 使用单个 `data_io_thread_`，多个数据 socket 注册到同一 IO loop，再由其 `OnData()` 顺序调用 DataHandler。Livox driver point ring queue 本身无 mutex，原 queue harness 的四个 producer 同时写同一个 point ring queue 不符合 pinned source 暴露的并发契约，是不合法的 MPSC 测试；已修正 harness：point ring retention 使用单线程串行 push/pop，独立对共享 SampleAssociationTracker 做四线程 sequence uniqueness 测试，IMU queue 仍保留其内部 mutex 支持的四线程 producer 测试。旧 harness 6,000 point multi-producer 通过结果不作为有效并发安全证据。
- 当前脚本与 harness 改动尚未在 VM 应用/构建/测试。下一步新建 clean3 verify workspace，从 exact driver pin 重新 clone；运行 overlay preflight + apply，确认 rc=0、git diff --check、diff stat；然后复制 ROS2 package.xml、完整构建 driver，再运行 association CTest（单轮及 ASan/UBSan）。verify2 保留为失败现场，不复用、不清理、不覆盖。
- SDK2 三补丁栈的 Release 与 Debug ASan/UBSan 验证继续有效；本条只影响 driver overlay/harness 后续证据。安全不变量保持：metadata/association diagnostic-only，`sample_admission_allowed=false`，不建立 reboot epoch，不做 Point-LIO reset/re-arm，OutputGate Closed，不启动 Nav2 motion。


## Livox driver overlay one-line Lds anchor and newline preservation correction（2026-12-28 / v0.3.606）

- 用户在新验证目录 ~/workspace/livox_driver2_m1_verify3_20261228/src/livox_ros_driver2 完成 pinned driver clone 与 detached checkout，HEAD 精确为 13eb05e4e6dd7a765b934d0c5fd6236676a57b49。新 overlay 在 preflight 阶段退出：src/lds.cpp 的真实 Lds::PushLidarData(PointPacket*, uint8_t, uint64_t) 定义位于单行，而 preflight 与后续 edit 两处均错误地要求旧式两行签名。脚本在 preflight 完成所有 clean-tree 检查后、任何 overlay 写入前失败；用户 git diff --check 返回 0，输出未见文件 diff。该 verify3 不属于部分 overlay；先确认 git status --short 仍为空，再在同一目录重试即可。与 verify2 的 queue-pop 失败不同，本轮没有任何文件被 overlay 改写。
- 已将 preflight 和实际函数 edit 的两个锚点都改为 pinned upstream 的精确单行函数签名。进一步直接对照 pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49 的八个上游文件，逐项验证 overlay preflight 的 22 个 critical anchors（包含补充的 src/lds.h comm/cache_index.h include 插入点），所有匹配数量均符合预期。
- 源码换行审计发现 pinned src/comm/ldq.cpp 与 src/lds.cpp 使用 CRLF。原脚本的 Path.read_text()/write_text() 会将 CRLF 改写为 LF，可能产生整文件换行 diff。已新增 read_source_text() / write_source_text()：以内存 LF 形式匹配和编辑，落盘时保持每个文件原本 LF/CRLF；normalize_livox_association_edits() 与 IMU queue duplicate-copy normalization 也统一使用该机制。对混合或裸 CR 换行采取 fail-fast，避免静默重写未知格式。
- 以上属于 GitHub 源码锚点审计与脚本修正，尚未在 VM 执行 overlay、构建或 CTest。此前 SDK2 patch 0001–0003 Release 与 ASan/UBSan 证据不受影响。下一步用户 pull 当前 nav，确认 verify3 git status --short 为空，运行 overlay；成功后检查 git diff --check、git diff --stat 及 CRLF 文件 diff，确认只有预期代码变更，再复制 package_ROS2.xml 为 package.xml 并构建固定 pin driver，最后运行 queue-association CTest（单轮及 sanitizer/repeat）。
- 安全边界不变：sample association 仅诊断用途，sample_admission_allowed=false；不建立 reboot/session epoch，不做 Point-LIO reset/re-arm，OutputGate 保持 Closed，不启动 Nav2 motion。


## Livox driver overlay CRLF-aware diff-check correction（2026-12-28 / v0.3.607）

- 用户在 ~/workspace/livox_driver2_m1_verify3_20261228/src/livox_ros_driver2 确认 exact pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，初始工作树干净。此次 overlay 已通过 source preflight，并执行文件复制/源码插入；在脚本最后 git diff --check 失败。输出中新增 CRLF 行均以 ^M 显示并被默认 Git whitespace 规则报告为 trailing whitespace，错误并非脚本内的 patch anchor 或编译错误。该目录现在已被修改，必须保留为 overlay/whitespace 失败现场；不可再次运行要求 clean checkout 的脚本，不可据此构建或把 overlay 记为通过。
- 在本地 Git fixture 中复现：默认 git diff --check 会把新增 CRLF 行的 CR 报为 trailing whitespace；使用 core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol 后，纯 CRLF 修改通过，而真实行尾空格仍然失败。
- 已修改 overlay 脚本末尾 whitespace gate，使用上述显式 whitespace 项并启用 cr-at-eol，确保保留 upstream CRLF 的同时仍检测实际尾随空白、文件末尾空白和 space-before-tab。脚本修正 commit 已进入 nav；README 同步记录。
- 该 Git 配置修正尚未在 VM 的新 clean clone 上运行。下一步创建全新 ~/workspace/livox_driver2_m1_verify4_20261228，clone 并 checkout pinned driver，确认 clean tree，再运行 overlay；必须看到 Python 脚本 rc=0、CRLF-aware git diff --check rc=0，审查 diff stat/numstat 及 ldq.cpp、lds.cpp 差异。只有完整成功后才复制 package_ROS2.xml 为 package.xml、执行 Jazzy colcon build，再构建和运行 queue-association CTest。
- verify2（queue-pop anchor 部分写入失败）与 verify3（本轮 CRLF default whitespace gate 失败）均为历史证据目录，全部保留，不重试、不清理。SDK2 patch 0001–0003 Release / ASan+UBSan 既有证据不受影响。
- 安全边界保持：association diagnostic-only，sample_admission_allowed=false；不建立 sensor reboot/session epoch，不执行 Point-LIO reset/re-arm，OutputGate Closed，不启动 Nav2 motion。


## Livox pinned ROS2 driver association overlay verify4 clean application pass（2026-12-28 / v0.3.608）

- 用户在新鲜工作树 ~/workspace/livox_driver2_m1_verify4_20261228/src/livox_ros_driver2 clone 并 detached checkout 固定 driver pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，clone/checkout 均 rc=0，HEAD 精确，初始 git status --short 为空。
- 当前 overlay script 成功执行，OVERLAY_RC=0；随后独立 CRLF-aware whitespace check git diff --check 返回 DIFF_RC=0。Diff 仅涉及 8 个文件，68 insertions / 7 deletions。src/comm/ldq.cpp numstat 为 8/1，src/lds.cpp 为 35/4，确认 CRLF 文件没有整文件换行转换；reviewed diff 只包含预期数据传递/ingress变更。
- Point path：StorageLvxPointData() 和 StoragePointData() 两处 ingress capture association；带 association 调用 Lds::PushLidarData()；后者将 association 传给 QueuePushAny()；point ring QueuePushAny() 写入 handle、lidar_type、association，QueuePrePop() 将其复制回 StoragePacket。IMU ingress 同样 capture association，并经已有 IMU queue copy path 传递。sample_admission_allowed 保持 false，未知 metadata 仅诊断。
- 该结果证明 fixed-pin source overlay application、intended diff 与 whitespace gate；尚未证明 ROS2 driver build 或 queue harness CTest。下一步在相同 verify4 overlay 完成后才执行 cp package_ROS2.xml package.xml，再以 ROS 2 Jazzy colcon build --packages-select livox_ros_driver2 --allow-overriding livox_ros_driver2 编译。随后在独立 CMake build directory 用 ROBODOG_DRIVER_ROOT=$SRC、ROBODOG_BUILD_TESTS=ON、ROBODOG_ENABLE_SANITIZERS=ON 构建六项 CTest，确认 discovery 后运行单轮及 --repeat until-fail:20；重点为直接编译该 pinned driver 的真实 ldq.cpp / lidar_imu_data_queue.cpp 的 livox_pinned_driver_queue_association_tests。
- verify2（旧 queue-copy anchor 部分写入）、verify3（默认 CRLF diff-check 误报）均保留为历史失败现场；verify4 为当前唯一可继续构建的 clean overlay。此前 SDK2 patch 0001–0003 Release、ASan/UBSan 证据不受影响。
- 安全边界：association 仍 diagnostic-only，sample_admission_allowed=false；无 reboot/session epoch 证明，不自动 reset/re-arm Point-LIO，OutputGate Closed，不启动 Nav2 motion。


## Livox verify4 driver build pass; ASan exposed queue-test contract mismatch（2026-12-28 / v0.3.609）

- 用户在 verify4（driver pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，base association overlay clean application）上复制 package_ROS2.xml 为 package.xml，ROS 2 Jazzy colcon build --packages-select livox_ros_driver2 --allow-overriding livox_ros_driver2 --cmake-args -DROS_EDITION=ROS2 -DDISTRO_ROS=jazzy 成功，DRIVER_BUILD_RC=0。PCL FindFLANN / CMP0144 developer warning 非致命。
- 独立 navigation/livox_session_probe ASan/UBSan 工程配置成功（TEST_CONFIG_RC=0）、构建成功（TEST_BUILD_RC=0），发现六项 CTest（TEST_DISCOVERY_RC=0）。前五项全部通过；livox_pinned_driver_queue_association_tests 失败，DRIVER_ASSOCIATION_CTEST_RC=8。输出首先显示 harness 期望 raw QueuePushAny() 在满队列时返回 0，但 pinned upstream 原实现无容量检查，随后 harness 将 points_num=101 却仍把 points 指向只有一个元素的栈变量，触发真实 ASan stack-buffer-overflow。该调用本身构造了越界的 synthetic input，不能用作有效数据样本，但也暴露了底层 queue push 入口缺少防御性检查。
- 对 pinned src/comm/pub_handler.cpp 的 PubHandler 审计发现，PointPacket.points_num 来自 GetLidarPointClouds(points_[id]) 的发布周期聚合 vector size；kMaxPointPerEthPacket=100 不是一个 queued PointPacket 的上限。不得在 queue ingress 将聚合点数限制为 100；有效测试必须为 101 个点分配完整的 backing vector 并验证 round-trip。
- 已修改 overlay script，为新签名 QueuePushAny(..., association) 加入 fail-closed 入口检查：queue/storage/data 非空、队列未满、points_num 非零、points 指针非空、association.handle 与 PointPacket.handle 匹配、sample_admission_allowed 必须为 false。该检查与 Lds::PushLidarData() 既有容量检查并存；point ring 仍遵循 pinned driver 的单 producer 运行模型。
- 已重写 queue harness 中容量/输入测试：满队列拒绝；构造并往返 101 个真实分配的聚合点；拒绝 null queue/data/points、零点 packet、association handle mismatch 和 sample_admission_allowed=true。测试不再把 kMaxPointPerEthPacket 错当聚合云上限。代码修改已推送 nav，但尚未在 VM 新 clone 应用、构建或 CTest。
- verify4 应保留为 base overlay clean + ROS2 driver build pass + 首轮 ASan test fail 的历史证据；不要在其上重跑 clean-tree-only overlay。下一步创建新 verify5 exact-pin clone，运行更新后的 preflight/overlay、CRLF-aware diff check、Jazzy driver build，随后重新 configure/build/discover/run 六项 ASan/UBSan CTest 和 --repeat until-fail:20。
- 安全边界不变：association diagnostic-only；sample_admission_allowed=true 的输入在 queue push boundary fail closed；Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox verify5 fixed-pin driver build and queue-association ASan/UBSan pass（2026-12-28 / v0.3.610）

- 用户在新建 ~/workspace/livox_driver2_m1_verify5_20261228/src/livox_ros_driver2 clone/checkout 固定 pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，clone、checkout 成功，HEAD 精确，初始树干净。修正后的 overlay 成功（OVERLAY_RC=0），CRLF-aware diff check 成功（DIFF_RC=0）。确认 QueuePushAny 新增 fail-closed validation 已准确写入，无点数100聚合上限。
- package_ROS2.xml -> package.xml 复制成功。固定 pin livox_ros_driver2 在 Ubuntu 24.04 / ROS 2 Jazzy 用户 VM 上 colcon build --packages-select livox_ros_driver2 --allow-overriding livox_ros_driver2 --cmake-args -DROS_EDITION=ROS2 -DDISTRO_ROS=jazzy 成功，DRIVER_BUILD_RC=0。唯一 stderr 是 PCL FindFLANN / CMP0144 developer warning，非致命。
- 独立 navigation/livox_session_probe ASan/UBSan build 配置成功（TEST_CONFIG_RC=0）、全部构建成功（TEST_BUILD_RC=0），CTest discovery 显示六项（parser、metadata registry、sample association、shutdown semaphore、mutex ring queue、pinned driver queue association）。单轮六项全部通过（6/6，DRIVER_ASSOCIATION_CTEST_RC=0）；--repeat until-fail:20 六项分别20次均通过，总计120次（DRIVER_ASSOCIATION_REPEAT_RC=0）。用户提供输出中未出现 ASan/LSan/UBSan 报告。
- 核心 pinned queue 测试直接编译 verify5 overlaid 的 upstream src/comm/ldq.cpp、src/comm/lidar_imu_data_queue.cpp 与 association registry/tracker 源码。已覆盖 point FIFO/wrap、metadata+association round-trip、ring full fail-closed、合法完整 backing storage 的101点发布周期聚合点云、null queue/data/points、zero point count、association handle mismatch、禁止 sample_admission_allowed=true、IMU FIFO与多 producer mutex queue，以及 tracker 四线程唯一序列。此前 verify4 的 ASan 报告源于错误的合成测试输入；修正后 verify5 六项 sanitizer test 全通过。
- 验证结论：driver fixed-pin source overlay、CRLF whitespace gate、Jazzy driver build、六项 ASan/UBSan CTest 单轮与20次重复均通过。范围仅为用户 Ubuntu24.04 x86-64 VM 与合成测试，不证明真实 MID-360 discovery/UDP、真实设备 query、ARM64/Orin、物理机器人安全或 Point-LIO reset/recovery。
- 同步完成 SDK2 discovery/query 生命周期源码审计：固定 driver LdsLidar::InitLivoxLidar() 当前在 LivoxLidarSdkInit() 成功之后才注册旧 SetLivoxLidarInfoChangeCallback。新 discovery callback 必须在 Init 前注册；它可能在 Init 内触发，必须在 detection IO worker 上只复制 handle、device type、固定16字节 SN 到有界非阻塞队列，不保留借用的 LivoxLidarInfo*，不解析、不查询、不等待。query worker 只能在 SDK Init 成功返回后启动并消费 Init 期间积压的事件。
- driver 关闭路径：DriverNode destructor 先 RequestExit、通知 future 并 join point cloud/IMU poll threads；随后 Lddc destructor 调用 PrepareExit -> LdsLidar::PrepareExit -> DeInitLdsLidar -> SDK Uninit。必须先 stop + join query worker，再调用 SDK Uninit；异步 query callback context 保留到 Uninit 返回后再释放。绝不从 SDK callback 线程调用 Uninit。
- 固定 SDK2 Patch 0002 的 Uninit 顺序源审计确认：StopDetection；LoggerManager PrepareForShutdown；DeviceManager Destory 并 StopAndJoin detection/command/data IO workers；之后才 Destroy logger、data handler、general command handler。IO线程 join 完成即 SDK callback drain barrier；Uninit 返回后可释放 query callback contexts。Query size-aware callback 的 response buffer 借用期仅限 callback，需要在 callback 内按 response_size 深拷贝并经严格 parser/registry 更新。
- SDK依赖部署缺口：SDK2 三补丁 fixed-pin Release 与 ASan/UBSan build/CTest 已通过，但目前没有证据表明该 patched SDK 已安装并被 ROS2 driver 采用。SDK sdk_core/CMakeLists.txt 安装 shared/static libraries 与 public headers。下一步先在最终 SDK clean3 checkout 下使用独立 install prefix 执行 cmake --install，核对该 prefix 的 include/livox_lidar_api.h 含新 callback/query API 且 lib/liblivox_lidar_sdk_shared.so 为 patched build；随后在 driver 构建显式指定该 prefix 下 include 与 shared library，防止误链接旧 /usr/local SDK。其后再接入 discovery bounded queue、post-init query worker、worker-before-Uninit 与 callback-context-after-drain 生命周期。
- 安全不变量：discovery callback 不是 reboot/identity-change event；同 handle 后续 SN conflict 不产生新 callback。registry generation 不构成跨流 sensor epoch；sample association diagnostic-only，sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox SDK2 isolated install pass and staged driver discovery/query overlay（2026-12-28 / v0.3.611）

- 用户在最终 SDK2 clean3 checkout `~/workspace/livox_sdk2_patch0001_0003_clean3_20261228` 对隔离安装前缀 `~/workspace/livox_sdk2_install_prefix_20261228` 执行 Release `cmake --install`，`SDK_INSTALL_RC=0`；shared/static libraries 与 public headers 均安装成功。安装后的头文件确认包含 discovery callback 和 size-aware query API 声明；`nm -D --defined-only | c++filt` 确认 `SetLivoxLidarDeviceDiscoveredCallback`、`QueryLivoxLidarInternalInfoWithSize` 两个导出符号存在，`SDK_SYMBOL_RC=0`。
- 复核 patched SDK lifecycle：`GeneralCommandHandler::Init()` 的两个初始化重载不会清除 discovery callback 字段；Patch 0003 在 `GeneralCommandHandler::Destory()` 中清除该 callback/client_data，而 SDK Uninit 在 Patch 0002 drain 并 join detection/command/data IO workers 后才调用 Destory。因此 driver 可在 `LivoxLidarSdkInit()` 前注册 callback，注册值不会被 Init 重置；Uninit 返回时 callback 字段已清除，且 IO callbacks 已排空。
- 新增独立 `BoundedDeviceDiscoveryQueue`：固定64条记录，每条仅 handle、device_type、16-byte SN；固定数组，不在 push 分配内存，短 mutex 临界区；支持 Init 前积压、FIFO、满队列 overflow 计数、close/discard/wakeup。新增 CTest 覆盖这些状态及可确定等待者已阻塞的关闭唤醒。新 test 尚未在 VM 运行。
- 新增第二阶段脚本 `apply_driver_sdk_discovery_overlay.py`，明确在 base `apply_driver_sample_association_overlay.py` 成功后执行。它把 discovery callback 注册到 SDK Init 之前；callback 只复制固定记录到 queue；Init 成功返回后才启动单 worker，按 handle 一次尝试调用 `QueryLivoxLidarInternalInfoWithSize()`；response callback 按 `response_size` 立即深拷贝并交给 strict parser/registry。expected SN 从16-byte bounded record 扫描，query失败不自动重试。
- 关闭顺序为 close/discard queue → join query worker → SDK Uninit；每个 query client context 在 Uninit 返回前保持稳定，依赖 Patch 0002 IO drain barrier，之后才释放。Uninit 不从任何 SDK callback 内调用。overflow 记录丢弃并计数，任何状态均不授予 sample admission。
- **当前为 GitHub source 变更，未在 VM 应用或构建。** 下一步创建全新 exact-pin driver clone，依次运行 base overlay 和 discovery overlay；然后复制 ROS2 package.xml，colcon build 显式指定 `-DLIVOX_LIDAR_SDK_LIBRARY=$SDK_PREFIX/lib/liblivox_lidar_sdk_shared.so` 与 `-DLIVOX_LIDAR_SDK_INCLUDE_DIR=$SDK_PREFIX/include`。核对 build CMakeCache、link command、`ldd`/runtime load path；standalone CMake应发现7项CTest，执行普通和ASan/UBSan回归，随后 no-device SIGINT teardown。
- 证据边界：SDK install/header/symbol pass 只证明本地 SDK artifact 安装完整；不证明 driver 已链接/加载、不证明真实 MID-360 discovery/query/UDP/Uninit行为、ARM64/Orin或硬件安全。discovery不是 reboot event，metadata query generation不构成 point/IMU session epoch；`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## Livox discovery/query overlay preflight hardening（2026-12-28 / v0.3.612）

- 对第二阶段 `apply_driver_sdk_discovery_overlay.py` 增加完整写入前锚点检查：除 base association overlay 状态外，逐一验证 Lds registry include/capture block、LdsLidar 头文件成员、source include/destructor、SDK Init/失败路径、worker 插入点、legacy callback 注册点和 Uninit block 均在预期 pinned/base-overlay 位置且恰好出现一次；检查已存在的 discovery/query marker，防止重复叠加。所有 checks 在复制新 helper header 或修改任何 driver 文件之前执行。
- 该修改降低了因锚点不匹配造成部分 overlay 写入的风险；仍需 fresh exact-pin checkout 执行才能确认实际 anchors 全匹配。此脚本以及 bounded queue CTest 目前都尚未在 VM 运行/构建。


## README SDK install-state correction（2026-12-28 / v0.3.613）

- README 中此前仍保留“patched SDK 尚未安装到隔离前缀”的历史前置说明；现根据用户 `SDK_INSTALL_RC=0`、安装头文件 API 声明检查及 shared-library 导出符号检查，将其更新为准确状态：SDK artifact 已安装且导出接口已确认，但 ROS2 driver 是否链接/运行时加载该前缀仍 pending。
- 不改变验证边界：SDK install/header/symbol pass 不等于 driver consumption、设备 runtime 或硬件验证。


## Discovery overlay preflight newline-anchor fix（2026-12-28 / v0.3.614）

- 静态复核第二阶段 overlay 的完整写入前锚点时，发现新增的多行 source anchors 在 Python 字符串中多转义了一层换行，可能会把实际 LF 文件片段错误地当作字面 `\\n` 查找，从而在修改前拒绝执行。
- 已将 preflight anchor 字符串统一修正为运行时真实换行，同时保持后续 `edit()` 操作中的 Python 换行转义不变。该修正尚未在 VM fresh clone 执行；下一步执行时应单独记录 preflight 结果。


## Livox discovery overlay ResetLdsLidar anchor correction（2026-12-28 / v0.3.615）

- 对照 pinned driver `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 原始 `src/lds_lidar.cpp`，确认 `ResetLdsLidar()` 是单行定义：`void LdsLidar::ResetLdsLidar(void) { ResetLds(kSourceRawLidar); }`。第二阶段 overlay 的 worker 插入点及对应 preflight 已改为该精确签名，避免在开始修改其他文件后才发现不匹配。
- 这仍是 source-anchor correction；尚未在 clean driver clone 运行。下一步先验证 base overlay，然后执行 discovery overlay，并保留完整 diff 供审查。


## Livox discovery callback exception boundary guard（2026-12-28 / v0.3.616）

- 将 detection discovery callback 的固定记录构造、16-byte SN copy 与 bounded-queue push 包入 catch-all，避免极端 mutex/system runtime 异常穿越 SDK 的 C callback boundary；正常路径仍不分配、不解析、不查询、不等待、不写日志。
- 该修改只强化 callback 异常边界，fresh driver overlay/build 证据仍 pending。


## Livox discovery adapter direct standard-library includes（2026-12-28 / v0.3.617）

- 为第二阶段生成的 `lds_lidar.cpp` 显式补齐 `<iostream>`（worker diagnostics）、`<utility>`（`std::move`）以及头文件中的 `<string>`，不再依赖 ROS/SDK 传递包含。无行为变化；driver build 尚 pending。


## Livox verify6 base overlay, patched SDK link and seven-test ASan/UBSan pass（2026-12-28 / v0.3.618）

- 用户在全新目录 ~/workspace/livox_driver2_m1_verify6_20261228/src/livox_ros_driver2 clone 并 detached checkout pinned driver commit 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，HEAD 精确，初始状态干净。主仓库已 fast-forward 到 5f3a87fde；原仓库 log/latest* 五个本地变化为 colcon log symlinks，保持不动。
- base apply_driver_sample_association_overlay.py 成功，BASE_OVERLAY_RC=0；CRLF-aware diff-check DIFF_CHECK_RC=0。diff 仅涉及8个文件，76 insertions / 8 deletions；基础 overlay 含 sample association 在 point/IMU ingress 捕获、queue 传播及 point queue fail-closed guard。
- 第二阶段 apply_driver_sdk_discovery_overlay.py 的完整 preflight 在任何写入前失败，错误锚点为 pinned src/lds_lidar.cpp DeInit block。根因是 Python preflight string 把 C printf("...!\\n") 内部转义按真实 newline 解析，未匹配源码里字面反斜线+n。用户的 verify6 git status --short 只有 base overlay 八个 tracked paths 和 copied base helper directory，没有第二阶段 lds_lidar.* 变更，因此 verify6 可继续作为 base overlay build/test 证据。现已修复第二阶段脚本锚点，仍待用户重新执行。
- 用户复制 ROS2 package manifest 后运行 Jazzy colcon build，DRIVER_BUILD_RC=0。虽然 discovery adapter 未应用，该构建确实证明 fixed-pin base association overlay 可编译。CMakeCache 明确 LIVOX_LIDAR_SDK_INCLUDE_DIR=/home/earl/workspace/livox_sdk2_install_prefix_20261228/include；LIVOX_LIDAR_SDK_LIBRARY=/home/earl/workspace/livox_sdk2_install_prefix_20261228/lib/liblivox_lidar_sdk_shared.so。生成的 build/livox_ros_driver2/CMakeFiles/livox_ros_driver2.dir/link.txt 也包含该隔离 shared library 的绝对路径。故已证实 base driver 构建的 link command 选择 patched SDK artifact；仍未凭此证明实际运行时加载。
- 用户首次 ldd 检查因 find ... -name 'liblivox_ros_driver2*.so*' | head -n1 选择了 liblivox_ros_driver2__rosidl_typesupport_fastrtps_c.so，不是主 liblivox_ros_driver2.so。该输出不能用于判断 driver 主库是否加载 SDK。下一步对 install/livox_ros_driver2/lib/liblivox_ros_driver2.so 精确执行 ldd 和 readelf -d 检查 DT_NEEDED/RUNPATH。
- 独立 ASan/UBSan 测试构建 TEST_BUILD_RC=0，CTest discovery 明确7项。单轮7/7 pass，TEST_CTEST_RC=0；--repeat until-fail:20 各7项连续20轮，共140/140，TEST_REPEAT_RC=0，提供输出没有 ASan/LSan/UBSan 报告。第6项验证新增 bounded discovery queue 本身（pre-init buffering/FIFO/overflow/close-wakeup/reopen）；第7项仍为实际 base-overlaid pinned queue 的 harness，编译 verify6 src/comm/ldq.cpp、src/comm/lidar_imu_data_queue.cpp 和 parser/registry/tracker 源码。由于第二阶段 discovery overlay 未应用，这7项不包含 driver callback/query worker 的集成编译或测试。
- 下一步：用户在 verify6 上再次运行修正后的 apply_driver_sdk_discovery_overlay.py，它要求 base overlay 已存在，且第二阶段所有 preflight anchors 匹配。成功后检查 diff/status/CRLF whitespace，再重新运行 colcon build（cache已有 isolated SDK path，但仍核对），并对主 driver .so 做 ldd/readelf。随后进行 no-device/SIGINT shutdown；确认 discovery overlay通过构建后才能记录该集成 compile pass。
- 验证边界：目前是 Ubuntu24.04 x86-64 VM 的 fixed-pin base overlay 编译、isolated SDK link selection、独立合成测试；没有真实 MID-360 discovery/query、真实 UDP、driver teardown/SIGINT、ARM64/Orin/物理机器人证据。metadata仍 diagnostic-only，sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## verify6 SDK discovery overlay application and Jazzy integration build（2026-12-28 / v0.3.619）

- 用户在 `~/workspace/robdog_nav2` 执行 fast-forward，`nav` 到达 `a4a12b6b8`（完整 commit `a4a12b6b8172447b5487965e6b6e4c95faae3444`），即包含 DeInit printf 字面 `\\n` anchor 修正的提交。
- 在既有 verify6 pinned driver checkout（driver HEAD `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，base association overlay 已成功）上，仅执行第二阶段 `apply_driver_sdk_discovery_overlay.py`，`DISCOVERY_OVERLAY_RC=0`。没有重跑 base overlay。CRLF-aware `git diff --check` 返回 `DIFF_CHECK_RC=0`。
- discovery/query overlay 后工作树变化为 10 个已修改 tracked 文件加 `src/robodog_livox_session/` helper directory；diff stat 为 310 insertions / 9 deletions。插入点包括 `OnDeviceDiscovered`、`OnInternalInfo`、`MetadataQueryWorker`、`StopMetadataQueryWorker` 及 metadata query contexts。
- ROS 2 Jazzy 下重新构建 `livox_ros_driver2`，`DISCOVERY_DRIVER_BUILD_RC=0`（目标构建约 10.9 s）。因此第二阶段 discovery callback/query worker 与 base overlay 已通过 pinned driver source 的编译集成；此前 7 项 ASan/UBSan CTest（7/7 + 20 轮 140/140）仍只覆盖 bounded queue 和 base queue harness，不覆盖真实 SDK callback/query worker runtime。
- 主库路径准确选择为 `install/livox_ros_driver2/lib/liblivox_ros_driver2.so`。其 `DT_NEEDED` 包含 `liblivox_lidar_sdk_shared.so`；`ldd` 在显式设置 `LD_LIBRARY_PATH=<SDK_PREFIX>/lib:<driver install lib>` 时解析到 `~/workspace/livox_sdk2_install_prefix_20261228/lib/liblivox_lidar_sdk_shared.so`。注意 `readelf -d` 输出没有 `RPATH` / `RUNPATH` 项，因此这次 ldd 是 environment-assisted resolution，并不证明没有该环境变量时默认 loader 搜索路径可找到 isolated SDK。下一次运行时验证须显式导出该 SDK `LD_LIBRARY_PATH`，并用 `LD_DEBUG=libs` 检查真实 ROS 进程加载路径。
- 源码集成顺序复核：discovery callback 在 `LivoxLidarSdkInit()` 前注册；callback 只复制 handle/device type/16-byte SN 并写入固定容量64记录队列；metadata worker 仅在 Init 成功后启动，每 handle 一次 query、当前不 retry；response callback 复制精确 `response_size` 字节后再交 registry；query context pointee 保持到 SDK Uninit 的 callback-drain barrier 之后。退出时先 close/discard queue 并 join query worker，再调用 SDK Uninit，最后清理 contexts。
- 当前下一门槛：在无 MID-360 设备连接的条件下启动 `msg_MID360_launch.py`，显式设置 patched SDK `LD_LIBRARY_PATH`，用 `LD_DEBUG=libs` 确认实际加载路径；随后 Ctrl+C，确认 idle discovery worker 能被 close/wakeup/join，SDK Uninit 正常返回且进程退出不挂起。
- 证据边界：到目前为止只有 fixed-pin driver overlay 应用、CRLF diff check、Jazzy 编译和 environment-assisted dynamic loader 解析。尚无 driver no-device startup/SIGINT 结果、真实 MID-360 discovery/query、真实 UDP、ARM64/Jetson Orin 或物理机器人验证。未证明默认无环境变量时的 loader path。
- 安全不变量未改变：discovery 是新 handle 首次识别通知而非 reboot/identity-change 事件；query generation 不是 point/IMU common session epoch；`sample_admission_allowed=false`；Point-LIO OutputGate 保持 Closed，不自动 reset/re-arm，不启动 Nav2 motion。


## verify6 no-device startup failure and SIGINT shutdown hang（2026-12-28 / v0.3.620）

- 用户从主仓库 fast-forward 到 aeb7969c6 后，在 verify6 source overlay/build 结果上执行 ros2 launch livox_ros_driver2 msg_MID360_launch.py。package prefix 指向 verify6 install，driver 主库存在。检查 launch 文件时使用了错误的 share/livox_ros_driver2/launch/ 路径；实际 CMake ament_auto_package(INSTALL_TO_SHARE config launch_ROS2) 安装目录为 share/livox_ros_driver2/launch_ROS2/。该路径检查错误不妨碍 ros2 launch 命令本身解析并运行 launch file。
- 进程实际加载 patched SDK 的证据通过：LD_DEBUG=libs log 显示 PID 2072372 对 /home/earl/workspace/livox_sdk2_install_prefix_20261228/lib/liblivox_lidar_sdk_shared.so 执行 calling init。这是 runtime loader path 的直接证据。
- driver 读取安装目录的 config/MID360_config.json（日志确认路径），输出 config lidar type 8，SDK 随即报 bind failed，driver 报 Failed to init livox lidar sdk. / Init lds lidar fail!。SDK2 pinned network_util.cpp 在 Linux CreateSocket 中将非空 netif 直接转成 IPv4 地址并传给 bind()；MID360_config.json 的 host IP 均为 192.168.1.5。如果该 IP 没有配置在 VM 接口上，预期 errno 是 EADDRNOTAVAIL；如果它确实存在，则应检查 SDK UDP bind 端口冲突。当前日志未包含 errno/地址/端口，故原因尚待 ip -4 -o addr show、ip route get 192.168.1.5、ss -H -lunp 或 bind syscall trace 确认，不将猜测记为结论。
- SDK Init 因 bind 失败返回 false，InitLdsLidar() 因而没有置 is_initialized_=true；query worker 在 SDK Init 成功后才创建，所以本次 worker 未启动，不能作为 idle worker close/wakeup/join 测试。需要进一步审查 SDK Init 局部失败回滚，避免部分 IO workers/sockets 在 DeviceManager::Init() 失败后残留。
- Ctrl+C 后 launch 等待 5s SIGINT、再等待 10s SIGTERM，最终 SIGKILL driver 子进程（exit code -9）。因此 DRIVER_SIGINT_RC=0 不是 clean-shutdown pass。该 hang 与已经审计过的 ROS driver poll threads 阻塞 semaphore wait 的缺陷一致：Lds::RequestExit() 仅置 flag，没有唤醒 pcd_semaphore_ / imu_semaphore_；DriverNode::~DriverNode() 随后 join 两个 poll threads。此次日志支持确认 no-device failure 场景仍可复现 shutdown hang，但尚未用 stack trace 证明唯一 hang 点。
- 当前需要分两条线处理：A) 查清 host IP/UDP bind errno，给 VM no-device test 准备只存在于 verify6 测试目录的 host-local config，不直接改 vendor default config；B) 在 driver third-stage overlay 中实现 shutdown-aware poll semaphore / RequestExit wake，增加真实 Semaphore + poll-loop shutdown regression test；另行审核 SDK Init failure rollback 后再复测失败初始化清理。
- 动态加载路径已解决；no-device SDK init、query worker runtime、正常 SIGINT/Uninit 仍未通过。安全不变量不变：无设备测试不允许通过伪造发现事件代替硬件；sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm，不启动 Nav2 motion。

## Livox pinned driver third-stage shutdown overlay（2026-12-28 / v0.3.621）

- 根据 verify6 no-device launch 输出，确认 SIGINT->SIGTERM->SIGKILL 的 poller hang 与已知 driver semaphore 缺陷一致，新增第三阶段 overlay 工具 navigation/livox_session_probe/tools/apply_driver_shutdown_overlay.py，要求 pinned driver HEAD 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，且 base association + SDK discovery/query 两阶段 overlay 已存在。
- 第三阶段改动计划：把 driver 实际 Semaphore 改为 terminal Close() + bool Wait()；Close() notify_all，Wait() 在 closed 时返回 false，Signal() 在 closed 后无效；Lds::RequestExit() 使用 atomic exit flag 并同时关闭 point-cloud / IMU semaphores；Lddc 两个 poll path 检查 Wait() 返回与退出 flag，DriverNode 析构 join 不再依赖后续 LiDAR 数据唤醒。
- 第三阶段还增加 sdk_initialized_ 生命周期状态，区分 SDK init 成功与更高层 Lds init 全部成功；DeInit 先 stop/join metadata worker，再仅在 SDK 已成功初始化时执行 Uninit，因此后续 driver setup 失败也可进入正常 SDK cleanup。SDK Init 自身返回 false 后的 SDK 内部部分初始化 rollback 仍是另一个待审查问题，不由该 driver overlay 假定已经解决。
- standalone probe 新增 test_driver_shutdown_semaphore.cpp，并在 ROBODOG_DRIVER_ROOT integration suite 中编译 pinned driver 实际 src/comm/semaphore.cpp；覆盖实际 Semaphore counting、多个等待者 Close 全部释放、Close 后 Wait/Signal 不能重开。CTest 在 stage3 applied checkout 下预期由7项增至8项。该测试和 overlay 尚未在 VM 执行，不能记录 pass。
- stage3 script / CTest / 文档发布在 nav 分支；VM 下一步先 git pull --ff-only origin nav，再在 verify6 上只执行第三阶段脚本（不重跑 base/discovery），审查 diff 并 build driver，然后用 ROBODOG_DRIVER_ROOT=verify6 配置 standalone ASan/UBSan suite，验证8项 CTest。
- 并行需诊断 bind failed：当前 MID360 config host IP 为 192.168.1.5；SDK Linux CreateSocket 将非空 host IP 直接 bind。本轮尚无 errno/本地 IPv4 地址/UDP port 状态。用 ip -4 -o addr show、ip route get 192.168.1.5、ss -H -lunp，必要时 strace bind，确认 EADDRNOTAVAIL 还是 EADDRINUSE；只在 verify6 独立目录生成临时 VM-local test config，不改安装/vendor 默认配置。
- no-device run 曾确认 LD_DEBUG 实际加载 isolated SDK prefix，但 SDK Init bind failed，query worker 未启动；SIGINT 后子进程 SIGKILL。loader path pass 单独保留，不等同 runtime init/worker/shutdown pass。
- 安全边界不变：metadata diagnostic only，sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。



## verify6 third-stage driver shutdown build and eight-test sanitizer result（2026-12-28 / v0.3.622）

- 用户在主仓库 fast-forward 到 4ec8c9fb7 后，对既有 verify6 pinned driver checkout 应用第三阶段 apply_driver_shutdown_overlay.py，SHUTDOWN_OVERLAY_RC=0；CRLF-aware git diff --check 为 SHUTDOWN_DIFF_CHECK_RC=0。base association 与 discovery/query 两个先前阶段保留，未重跑。
- 第三阶段新增实际 driver Semaphore Close()/bool Wait()，Lds::RequestExit 同时 close pcd/imu semaphore，request_exit 改 atomic，Lddc 两个等待点检查 Wait 返回；并加入 sdk_initialized_ 区分 SDK Init 成功与完整 driver Init 成功，允许后续 driver setup 失败时尝试 DeInit/Uninit。
- ROS2 Jazzy pinned driver target build 成功，SHUTDOWN_DRIVER_BUILD_RC=0。独立 ASan/UBSan probe 使用 ROBODOG_DRIVER_ROOT=verify6 配置，构建成功，CTest 显示8项（新增第8项 livox_pinned_driver_shutdown_semaphore_tests）；--repeat until-fail:20 全部通过，每项20次，共160/160，SHUTDOWN_TEST_REPEAT_RC=0，输出未见 ASan/LSan/UBSan 报告。第8项直接编译 verify6 pinned driver 的实际 src/comm/semaphore.cpp，覆盖 counting、多个 waiter close、close 后 terminal semantics。该测试不等于完整 ROS DriverNode 析构/poll-thread runtime test。
- bind 诊断：安装 config host_net_info 使用 192.168.1.5；VM 当前 ens33 地址为 192.168.255.128/24（另有 loopback/docker bridges），并无 192.168.1.5；ip route get 192.168.1.5 显示经 192.168.255.2 从 ens33、source 192.168.255.128 路由。说明 .5 不是本地已分配地址，SDK 若将其作为 bind local address 会失败，EADDRNOTAVAIL 是一个具体可能原因；但尚不能断定本次首先失败的 socket，因为 SDK CreateDetectionChannel 首先调用 CreateSocket(...,"255.255.255.255","") 创建 detection broadcast socket，其次才 bind config host IP。必须用 strace 记录 bind sockaddr+errno 确定首个失败的 bind 调用。
- 用户对相关 UDP 端口 56000、56101、56201、56301、56401、56501 的 ss -H -lunp 检查未找到匹配项；这减弱了该组端口已被本机 UDP listener 占用的可能，但不替代 bind trace。
- 第一次 SDK no-device launch 的 LD_DEBUG 仍证明真实加载 isolated patched SDK prefix；SDK Init bind failed，所以 post-init metadata worker 没启动。SIGINT 后 launch 先 SIGINT timeout、再 SIGTERM timeout，最后 SIGKILL。这不是正常退出 pass。第三阶段编译及 semaphore CTest 已通过，但尚未用完整 driver runtime 验证 SIGINT。
- 安装 launch 目录实际在 share/livox_ros_driver2/launch_ROS2/（CMake 安装 launch_ROS2），不是 share/livox_ros_driver2/launch/；launch 命令自身已成功解析运行。
- 后续步骤：先用 strace -f -e trace=bind -s 128 针对 driver executable 的短启动捕获首个失败 sockaddr/errno；在确认是哪次 bind 失败后再决定临时 VM-local host config 是否只需替换 192.168.1.5。不要把 255.255.255.255 bind 假设忽略。成功初始化前，不宣称 idle query worker 或 SDK Uninit runtime 已测试。之后再运行 no-device start/SIGINT，确认完整进程 clean exit。
- 仍待独立审查 SDK LivoxLidarSdkInit() 失败返回时部分已启动 IO threads / sockets 是否 rollback。Patch 0002 强化 Uninit drain，但 Public Uninit 在 SDK global is_initialized 为 false 时 early-return；Init partial failure rollback 尚未被本轮 compile/tests 覆盖。
- 安全不变量：sample_admission_allowed=false；Point-LIO OutputGate Closed；metadata diagnostic only；不自动 reset/re-arm，不启动 Nav2 motion。


## Third-stage overlay DeInit guard normalization（2026-12-28 / v0.3.623）

- 审阅用户 verify6 的第三阶段 insertion-point rg 输出时发现 DeInitLdsLidar() 中同一条件（!is_initialized_ && !sdk_initialized_）被生成两次；这是重复的 early return guard，不改变当前分支结果，但不应留在 overlay generator。
- 已修正 nav 分支 apply_driver_shutdown_overlay.py：后半段 DeInit rewrite 不再重复插入 guard，保留前一个 guard，并继续执行 sdk_initialized_ 条件下的 SDK Uninit。该修正只影响后续 fresh/stage2 checkout 上应用脚本的结果。
- 用户当前 verify6 已基于旧 generator 成功编译并完成 8/8 CTest ×20；当前本地 driver source 中重复 guard 仍存在，但功能冗余且 build 通过。后续若修订同一工作树，可用一个精确删除重复相邻 guard 的小修复；不需要为此重新创建历史 verify 目录。
- 进一步确认 Linux ip(7) 文档规定 INADDR_BROADCAST (255.255.255.255) 在 bind() 上与 INADDR_ANY 具有相同效果，因此 SDK detection broadcast socket 的该 bind 通常不是因为地址不属于接口而失败。MID360 config 中的 192.168.1.5 则确实不在 VM 地址清单中；若 SDK 下一次用它作为本地 bind 地址，EADDRNOTAVAIL 是高度可能原因。仍须 strace 捕获准确 bind() 和 errno 后定论。参考 Ubuntu 24.04 ip(7): https://manpages.ubuntu.com/manpages/noble/man7/ip.7.html


### verify6 GDB shutdown crash: spdlog ABI mismatch identified (2026-12-28 / v0.3.624)

The VM-local no-device run initialized the SDK successfully and returned from
`LivoxLidarSdkUninit()`, but GDB captured a SIGSEGV during process-exit
static destruction. The main-thread stack passes through fmt v9 memory buffer,
spdlog `log_msg_buffer`, circular queue, backtracer, logger, the SDK-owned
`std::shared_ptr<spdlog::logger>`, and finally `__run_exit_handlers`.

GDB's loaded libraries include system `libspdlog.so.1.12` and
`libfmt.so.9`. Source inspection of SDK pin
`f5d9375f84efe2b15bc0a052d3e18482ed13adf4` found that
`sdk_core/CMakeLists.txt` adds `../3rdparty/spdlog` to the SDK private
include path; its bundled `version.h` declares spdlog 1.3.1. The SDK logger
is therefore compiled against bundled 1.3.1 headers while the ROS 2 process
loads the system 1.12 shared library. This strongly matches upstream
Livox-SDK2 issue #44, which reports the same ROS 2 exit-time shared_ptr/logger
destructor failure and identifies the bundled-header/system-library mismatch.

A separate upstream issue #122 documents that SDK `UninitLogger()` calling
`spdlog::drop_all()` can destroy loggers owned by the application or other
libraries. The new overlay also removes this global-registry side effect.

Added `tools/apply_sdk_spdlog_abi_overlay.py` and
`tests/sdk_logger_abi_test.cpp`. Apply them to a fresh SDK checkout after
SDK patches 0001-0003. The overlay selects the system spdlog CMake package
on Unix, removes the bundled include path, links both SDK library variants
to `spdlog::spdlog`, creates an unregistered private logger, and makes
UninitLogger flush/reset only that SDK-owned logger. The CTest exercises
repeated init/uninit and checks that the application default logger survives.

This is a source-level diagnosis and committed overlay, not yet a build or
runtime pass. Preserve the previous clean3 SDK build/install prefix and
verify6 driver workspace. Use a fresh SDK checkout and fresh install prefix,
rebuild the pinned driver against that prefix, and repeat VM-local no-device
SIGINT. Require process RC=0 and no signal during static destruction.
SDK partial-Init rollback remains a separate unresolved issue.

Security invariant unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; metadata remains diagnostic only.


### verify6 clean SIGINT and next partial-init rollback guard (2026-12-28 / v0.3.625)

The user built the SDK in a new workspace with the system-spdlog ABI overlay.
Release build succeeded; all seven registered CTests passed through
`--repeat until-fail:20` (140 successful executions). SDK install succeeded.
CMakeCache selected `/usr/lib/x86_64-linux-gnu/cmake/spdlog`; the installed
SDK shared library NEEDED entries are `libspdlog.so.1.12` and `libfmt.so.9`,
and `ldd` resolves both to the system libraries.

The user then ran the existing verify6 ROS 2 driver against the new SDK
install prefix with the VM-local no-device config. SDK Init succeeded;
SIGINT reached the process; SDK Uninit returned; Lddc and Lds destructors
completed; GDB reported `[Inferior ... exited normally]`. This is the first
full no-device ROS 2 driver SIGINT clean-exit runtime pass after the
spdlog ABI repair. It confirms the earlier static logger destructor SIGSEGV
is absent in this test configuration. The driver binary remained the
previous verify6 build; its public SDK API is unchanged. GDB confirms it
loaded the new isolated SDK library.

Further source review of partial SDK Init cleanup found a boundary in the
existing Patch 0002 thread teardown: `ThreadBase::Join()` dereferences
`thread_->joinable()` in its else branch even when `thread_ == nullptr`.
The SDK cleanup path may call `IOThread::StopAndJoin()` for an allocated
IOThread whose Init failed before Start created a worker. A new
`tools/apply_sdk_init_failure_rollback_overlay.py` and two CTests are added:
one covers never-initialized and initialized-but-not-started IOThread objects;
the other triggers a real view-mode DeviceManager partial Init failure by
binding to an unassigned test-net host IP and repeats the failed Init twice
in one process. The overlay makes ThreadBase::Join null-safe.

These new rollback changes are source-only and not yet applied or tested.
Use a fresh SDK workspace and install prefix; retain the successful
spdlog-ABI SDK workspace and the original verify6 workspace. The
partial-init test does not send commands to a real LiDAR; it exercises
host-side socket/thread initialization and rollback only.

Safety invariants remain unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; no Nav2 motion.


## Partial-init rollback overlay compatibility correction (2026-12-28 / v0.3.626) (2026-12-28)

The first VM application exposed an overlay-anchor mismatch before any of
the new CTest targets were inserted. SDK patches 0001-0003 and the system
spdlog ABI overlay had applied successfully. The rollback overlay then
expected the pre-Patch-0002 `ThreadBase::Join()` body, but the freshly
patched SDK source already contained Patch 0002's null-safe form:
`quit_ = true`, an early return when `thread_` is null, conditional join,
and `thread_.reset()`. The earlier v0.3.625 note that Patch 0002 retained
a null dereference was incorrect; Patch 0002 itself already removed that
null dereference.

The overlay generator has now been corrected to match the post-Patch-0002
function exactly, retain its existing atomic assignment ordering, add only
an idempotence marker, and install the two intended regression tests.
Python string literals for CMake target references were also corrected so
the generator no longer emits invalid-escape SyntaxWarnings. Final source
fix is on `nav` at commit
`a45a6712c1c1f27906ea7c9ce84e32f65cf089f2`.

VM evidence from the first attempt:
- Release SDK build and install succeeded with patches 0001-0003 plus the
  spdlog ABI overlay. The registered suite still contained only the
  original seven CTests; `--repeat until-fail:20` passed all seven tests
  for 140 successful executions. This is a regression pass for the
  existing suite, not a pass for either new rollback test.
- The installed SDK resolves `libspdlog.so.1.12` and `libfmt.so.9` to
  the system libraries.
- The verify6 driver loaded this SDK install, then failed SDK Init at
  `bind failed` using the installed VM-no-device MID360 configuration.
  After Ctrl+C, Driver Lddc/Lds destruction messages appeared and GDB
  reported that the inferior exited normally. This is a failed-Init
  no-device process-exit observation; the log does not identify the
  failing bind sockaddr/errno and does not prove a successful SDK
  Init/Uninit cycle.
- Because the overlay stopped before adding its CTest targets, neither
  `livox_sdk_io_thread_unstarted_join_test` nor
  `livox_sdk_init_failure_rollback_test` was built or run.

Next verification must use a fresh SDK checkout/build/install workspace,
apply patches 0001-0003, the spdlog ABI overlay, and the corrected rollback
overlay in that order, then require nine registered CTests and run the
full suite repeatedly. Keep the first attempt workspace and the previously
successful spdlog-ABI/driver workspaces unchanged. The failed-init test is
host-side socket/thread cleanup only; no real MID-360 commands or motion.

Safety invariants remain unchanged: `sample_admission_allowed=false`;
Point-LIO OutputGate remains Closed; no Nav2 motion.

## SDK partial-init rollback eight-test repeat and CTest-registration correction (2026-12-28 / v0.3.627)

- 用户在 fresh workspace `~/workspace/livox_sdk2_init_rollback_verify2_20261228` checked out SDK pin `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`, applied SDK patches 0001-0003, system-spdlog ABI overlay, and corrected partial-init overlay. Both overlays returned success; `git diff --check` was clean. `ThreadBase::Join()` retained Patch 0002's null-safe implementation and original `quit_ = true` assignment ordering.
- Release SDK configure and build completed 100%. Both newly added executables (`livox_sdk_io_thread_unstarted_join_test` and `livox_sdk_init_failure_rollback_test`) compiled and linked.
- CTest registered **8**, not the expected 9: protocol bounds, command ACK, logger ABI, IOThread shutdown, wakeup init failure, poll wakeup init failure, IOThread unstarted join, SDK Init failure rollback. The select wakeup init-failure executable was visibly built, but its `add_test(NAME livox_sdk_select_wakeup_init_failure_test ...)` registration was missing. This happened because the overlay replaced its entire insertion anchor instead of preserving the anchor's existing test registration.
- The registered 8-test suite completed `ctest --repeat until-fail:20` with `100% tests passed, 0 tests failed out of 8`; all 160 registered test executions passed. The init-failure rollback case was Passed (not Skipped) in all 20 CTest runs. Its test body attempts two failing public SDK Init calls per process, hence 40 failed-Init cleanup attempts across the repeat run. The IOThread unstarted-join regression test also passed 20/20.
- SDK install succeeded. Installed shared library NEEDED `libspdlog.so.1.12` and `libfmt.so.9`, both resolved by `ldd` to system libraries.
- The existing verify6 ROS 2 driver, using the verify2 SDK install prefix and installed MID360 no-device config, reported `bind failed` / `Init lds lidar fail!`. After Ctrl+C, Driver Lddc/Lds destructors completed and GDB reported `[Inferior ... exited normally]`. This establishes clean process exit on the SDK failed-Init/no-device path; it does not show successful SDK Init/Uninit or identify the failing bind sockaddr/errno.
- Corrected `apply_sdk_init_failure_rollback_overlay.py` on `nav` to preserve the select wakeup test registration when inserting the two new CTests. The script's already-applied/idempotence check now also requires the legacy select CTest registration and reports missing registrations rather than silently accepting an incomplete CTest set. Source commits: `17b7b9e5ea391ad7ce6f818cf17dbaa569606e6d` (preserve select registration) and `4b85134c1243b5a254905dde391392bcbc749f85` (validate registration).
- The VM checkout used for this run predates this latest CMake-generator correction. To complete a nine-test verification without rebuilding the SDK, restore the missing select `add_test()` line in this verify2 SDK `sdk_core/CMakeLists.txt`, reconfigure the existing build directory, confirm `ctest -N` lists 9 tests, and rerun `--repeat until-fail:20`. Also validate a fresh overlay application on a clean SDK checkout before treating the corrected generator as VM-tested.
- Evidence boundary: Ubuntu 24.04 x86-64 VM only; no physical MID-360, real LiDAR discovery/data, ARM64/Orin, or robot motion test. The init-failure CTest exercises host-side SDK sockets/threads and sends no LiDAR commands. Safety invariants remain: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no Nav2 motion.


## SDK partial-init rollback nine-test repeat verification complete (2026-12-28 / v0.3.628)

- User restored the missing `livox_sdk_select_wakeup_init_failure_test` registration in the isolated verify2 SDK CMake file, reconfigured the existing Release build, and rebuilt successfully. The executable had already been built in the preceding run; this change restored only its CTest registration.
- `ctest -N` now lists all **9** expected tests: protocol bounds, command-handler ACK, logger ABI, IOThread shutdown, epoll wakeup Init failure, poll wakeup Init failure, select wakeup Init failure, IOThread unstarted join, and SDK Init failure rollback.
- Full suite command `ctest --output-on-failure --repeat until-fail:20` completed with `100% tests passed, 0 tests failed out of 9`; total test time 6.28 s. Each of the 9 tests passed 20 consecutive invocations: **180/180 executions**, with no skips. In particular, `livox_sdk_io_thread_unstarted_join_test` passed 20/20 and `livox_sdk_init_failure_rollback_test` passed 20/20. The latter performs two expected failed public SDK Init attempts in each process, so the repeated suite exercised 40 failed-Init rollback attempts.
- The completed Release build includes both SDK shared and static libraries and both added test executables. SDK install had succeeded in the immediately preceding run from the same verify2 build tree; this latest CMake-only CTest-registration correction did not alter SDK library source or ABI, and the latest turn did not rerun `cmake --install`.
- Dynamic dependency check from the preceding run showed the installed SDK shared library requires `libspdlog.so.1.12` and `libfmt.so.9`, both resolving to the system libraries.
- Separate driver runtime evidence from the preceding run remains: verify6 Driver loaded the verify2 SDK install, then failed SDK Init at `bind failed` with the installed VM no-device MID360 config. After Ctrl+C, Lddc/Lds destructors completed and GDB reported the inferior exited normally. This is a clean exit on the failed-Init/no-device path, not a successful SDK Init/Uninit runtime test; the failing bind sockaddr/errno remains unidentified.
- Assessment: the pinned Livox SDK source overlays (patches 0001-0003, system-spdlog ABI/private logger overlay, and partial-init rollback overlay) have now passed the complete nine-test repeated host-side regression suite on the Ubuntu 24.04 x86-64 VM. The two rollback-specific tests have direct repeated pass evidence. This closes the current SDK synthetic/host-side partial-init rollback verification gate.
- Evidence boundary: no physical MID-360 discovery, control, point-cloud or IMU data test; no ARM64/Jetson Orin build/runtime; no robot motion or Nav2 motion. The SDK Init failure CTest uses host-side UDP/socket/thread setup and sends no LiDAR commands. Do not extrapolate VM results to the target hardware.
- Safety invariants remain unchanged: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no automatic reset/re-arm; no Nav2 motion.

## Driver successful no-device Init/Uninit runtime verification preparation (2026-12-28 / v0.3.629)

- Source re-audit confirms the DriverNode lifecycle order: DriverNode::~DriverNode() calls Lds::RequestExit(), signals the exit promise, and joins point-cloud/IMU poll threads; subsequent Lddc::~Lddc() calls PrepareExit(), dispatching to LdsLidar::DeInitLdsLidar(). The stage-3 shutdown overlay closes both poll semaphores, and DeInitLdsLidar() stops/joins the metadata query worker before calling SDK Uninit. SDK Patch 0002 joins DeviceManager's detection/cmd/data IOThread workers before Uninit returns. These are source-level expectations; successful-init runtime evidence is still pending.
- Upstream pinned MID360 config schema was checked. In MID360.host_net_info, SDK ParseHostNetInfo() first maps cmd_data_ip to HostNetInfo.host_ip; if an explicit host_ip field exists, it overrides cmd_data_ip. DeviceManager uses that resolved local host IP for detection, command, point-cloud and IMU socket binds. Existing VM config value 192.168.1.5 is not assigned to the VM, which explains why this configuration cannot be used as the VM-local runtime config.
- For a VM-only no-device run, create a copy of the installed MID360_config.json under a new runtime evidence directory and update only MID360.host_net_info.cmd_data_ip (and host_ip only if that optional override field exists) to the IPv4 source address returned by ip route get toward the configured LiDAR IP. Leave lidar_configs[0].ip, all ports, data types and extrinsics unchanged. This is a local socket-bind test, not a claim that this VM address matches the future robot/LiDAR wiring.
- Added tools/apply_driver_lifecycle_diagnostics_overlay.py for the existing pinned driver stage-2 + stage-3 overlaid source. It adds non-functional console events for discovery callback registration, successful SDK Init / metadata worker start, metadata worker start/stop, and stop/join completion (including whether the thread was joinable). It preflights the fixed driver pin and required discovery/shutdown overlay markers, preserves CRLF, and runs git diff --check. Commit: d483455d2f3f3407e83fad3c2d5d574dfa3d2df7.
- The diagnostic overlay has not yet been applied or compiled in the VM. Preserve the completed verify6 and verify2 workspaces unchanged. Create a fresh verify7 driver clone at the pinned driver commit, then apply the sample-association, SDK discovery/query, shutdown, and lifecycle-diagnostics overlays in that order; build livox_ros_driver2 against SDK install livox_sdk2_init_rollback_verify2_20261228/install. Create a fresh config copy with the actual VM-local source IP; run the node directly under GDB (avoids launch-parent signal timeout behavior); wait for SDK Init and metadata worker start events; then Ctrl+C and require poller exit messages, metadata worker stopped + joined=true, SDK DeInit-complete output, Lddc/Lds destruction, GDB inferior exited normally, and no remaining threads. Use LD_DEBUG_OUTPUT to prove the running process loaded the verify2 SDK library.
- The SDK's no-device detection loop sends UDP discovery broadcast traffic (port 56000) on the selected VM network. It sends no device-directed query unless a LiDAR is actually discovered; metadata query handling is queued after discovery. Keep no physical MID-360 attached/reachable for this test. Do not interpret a successful empty-queue worker start as a real discovery/query/data test.
- Evidence boundary remains unchanged: no actual MID-360 discovery, directed device command, point-cloud/IMU stream, ARM64/Orin or physical robot validation. sample_admission_allowed=false; Point-LIO OutputGate Closed; no reset/re-arm; no Nav2 motion.


## Driver verify7 build preparation correction (2026-12-28 / v0.3.630)

- The user created fresh pinned Driver source at `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` and successfully applied the sample-association, SDK discovery/query, shutdown, and lifecycle-diagnostics overlays. The lifecycle diagnostics source and all overlay stages were reached.
- The first direct `colcon build` failed during CMake package metadata setup, before compiling the Driver: the pinned upstream source contains `package_ROS2.xml`, not a ready-to-use root `package.xml`. The ROS 2 manifest is a staging artifact generated by the upstream build script. The missing manifest also explains the secondary rosidl interface group complaint; no Driver artifact was produced.
- The official pinned Driver `build.sh jazzy` stages `package_ROS2.xml` as `package.xml`, copies `launch_ROS2/` to `launch/`, and passes `-DROS_EDITION=ROS2 -DDISTRO_ROS=jazzy` to colcon. It also deletes workspace-relative `../../build/`, `../../devel/`, and `../../install/`; therefore do not run the script in a verification workspace when its cleanup effects are not intended. Reproduce only the necessary staging steps manually, followed by an explicit colcon invocation with the ROS edition/distro and isolated SDK library/include arguments.
- The user's earlier CMake invocation did correctly select the verify2 SDK library and include prefix in CMakeCache, but omitted the ROS2 manifest/launch staging and ROS edition/distro arguments. Treat the CMake failure as an incomplete build procedure, not evidence of a source compile or SDK ABI failure.
- Because no install tree or Driver executable/shared library was created, subsequent config-copy, ldd, dynamic-loader, and GDB commands did not run. The missing config and empty logs are expected consequences, not separate runtime failures. Preserve `livox_driver2_m1_success_runtime_verify7_20261228` as the failed-attempt record; run the corrected procedure in a new verify8 workspace.
- The plain `git diff --check` output showing CRLF characters as trailing whitespace is an EOL-awareness issue: the overlays intentionally preserve the upstream source's CRLF convention and invoke diff-check with `cr-at-eol`. Do not normalize all driver files just to silence the default check. Use `git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --check` for this tree.
- Next gate: in a fresh verify8 checkout, apply the four Driver overlays in their required order, verify the pinned source and manifest files, copy `package_ROS2.xml` to `package.xml`, stage `launch_ROS2/` as `launch/`, clear stale workspace overlay prefixes before sourcing only `/opt/ros/jazzy`, and build with `ROS_EDITION=ROS2`, `DISTRO_ROS=jazzy`, and the verify2 SDK install prefix. Only after the Driver build succeeds should the VM-local config copy, local bind-port audit, GDB successful-Init/Uninit run, and dynamic-loader evidence be attempted.
- Evidence boundary: verify7 has no Driver build or runtime result. No actual MID-360, real discovery/query/data, ARM64/Orin, or motion evidence is added. Safety invariants remain `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no automatic reset/re-arm; no Nav2 motion.


## Driver verify8 successful no-device Init/Uninit GDB verification complete (2026-12-29 / v0.3.631)

- Fresh verify8 workspace: `~/workspace/livox_driver2_m1_success_runtime_verify8_20261228`. Pinned Livox ROS Driver2 source `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`; all four overlays (sample association, SDK discovery/query, shutdown, lifecycle diagnostics) applied in order. Correct ROS 2 Jazzy staging was completed manually: `package_ROS2.xml -> package.xml`, `launch_ROS2/ -> launch/`; CRLF-aware `git diff --check` passed.
- Driver build passed with `colcon build` for `livox_ros_driver2` against the isolated SDK install prefix from `livox_sdk2_init_rollback_verify2_20261228/install`. Installed Driver shared library, node executable, and MID360 config were present. CMakeCache selected the intended SDK include/library paths and ROS2/Jazzy settings. The only reported compiler-side diagnostic was a non-fatal PCL CMP0144 developer warning.
- A separate runtime config copy was created under `verify8/runtime_no_device/MID360_config.json`. Only the four non-empty `MID360.host_net_info` host IP fields were changed to the VM's assigned `192.168.255.128`; configured LiDAR IP `192.168.1.12`, ports, data types and extrinsics were retained. Original installed config remained unchanged. This is a VM-local socket-bind configuration, not target robot network configuration.
- Runtime loader verification with the SDK install prefix first in `LD_LIBRARY_PATH` resolved `liblivox_lidar_sdk_shared.so` from `livox_sdk2_init_rollback_verify2_20261228/install/lib`; SDK dependencies `libspdlog.so.1.12` and `libfmt.so.9` resolved to system libraries. The Driver binary has no embedded RPATH/RUNPATH, so this explicit runtime search path is required for this isolated run.
- Direct Driver node startup (ROS_DOMAIN_ID=96) read the no-device config, registered the device-discovery callback, completed SDK Init, started the metadata query worker, and printed `Init lds lidar success!`. On Ctrl+C, ROS handled SIGINT; point-cloud/IMU polling and metadata worker shutdown messages appeared; metadata worker stop reported `joined=true` on its first stop and `joined=false` on the subsequent idempotent stop; SDK printed `Livox Lidar SDK Deinit completely!`; Lddc and Lds destructors ran.
- GDB repeated the successful-init lifecycle run. GDB initially intercepted SIGINT; after configuring SIGINT to pass through to the inferior, ROS handled the signal and shutdown completed. All 23 observed threads (ROS executor/signal, FastDDS UDP/SHM, SDK IO/detection, Driver pollers, metadata worker and support threads) exited. GDB reported `[Inferior ... exited normally]`; subsequent `info threads` reported `No threads.` No crash, hang, or residual thread was observed. The initial GDB debuginfod source-download warning was unrelated to inferior execution.
- Interpretation: verify8 closes the pinned Driver's VM no-device successful-Init/normal-Uninit lifecycle gate, including worker/poller shutdown and process/thread cleanup. The repeated `joined=false` stop diagnostic is the expected second idempotent stop after the worker is no longer joinable; it is not a join failure. The successful SDK Init and empty metadata queue do not establish that a real MID-360 was discovered or queried.
- Evidence boundary: Ubuntu 24.04 x86-64 VMware only; no physical MID-360 discovery, device-directed command, point-cloud/IMU stream, ARM64/Jetson Orin build/runtime, physical robot, or Nav2 motion test. SDK discovery may emit UDP broadcast traffic on port 56000; no device-control command was intended. Keep `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no automatic reset/re-arm; no Nav2 motion. Preserve verify7 as the failed pre-compilation attempt and verify8 as the successful runtime evidence workspace.
- Next engineering focus: move from host-side lifecycle proof to the next bounded ingress validation gate (packet/sample association and admission contract review), while retaining explicit hardware-only gates for real MID-360 discovery and data, target ARM64/Orin ABI/runtime, and downstream Point-LIO integration. Do not repeat the completed verify8 build/GDB run without a code or configuration change.


## Livox registry ownership audit and sample-observation regression test (2026-12-29 / v0.3.632)

- Re-audited the pinned upstream inheritance: `LdsLidar final : public Lds`. The SDK discovery/query adapter's Begin/Complete/FailMetadataQuery wrappers are methods on Lds and use its base-class `metadata_registry_`; `Lds::CaptureSampleAssociation()` uses that same member. The suspected separate-registry defect is not present.
- The base sample-association overlay adds `observe_device(handle)` to the driver-local copy of DeviceMetadataRegistry. Its implementation only creates/finds the entry and sets the handle; it does not reset QueryPending, MetadataValidated, or Faulted fields. Because each point/IMU capture calls observe_device before snapshot, add a regression guard so future changes cannot accidentally erase query state on repeated sample ingress.
- Added `TestObserveDevicePreservesQueryStateAcrossSampleIngress` to `navigation/livox_session_probe/tests/test_driver_queue_association.cpp`. It checks Unknown entry creation, query pending generation and expected serial retention across repeated observation, association snapshot of QueryPending, sticky Faulted state/detail after a matching query failure and another observation, per-handle sequence progression, and `sample_admission_allowed=false`. Source commit: `50c71cbb61a4232323031c9058654bf266f05075`.
- The new test is **not yet VM-built or executed**. It belongs to the optional `livox_pinned_driver_queue_association_tests` CTest target and must be compiled against a fresh pinned Driver checkout with the base sample-association overlay applied. Do not infer a test pass from the earlier verify5/verify6 results; those predate this new group.
- Scope clarification: association is retained inside the Driver point/IMU queues, but there is not yet a companion ROS message/topic exposing it to Point-LIO. Treat this as internal diagnostic propagation only, not an external sample/session contract.
- Next step: new isolated verification workspace; exact driver pin; apply base association overlay; stage ROS2 manifest; configure the standalone test project with `ROBODOG_DRIVER_ROOT` set to the overlaid source; build and run the pinned-driver queue association CTest (then ASan/UBSan/repeat if the first run passes). No need to rerun the completed verify8 no-device lifecycle test. Keep `sample_admission_allowed=false`, Point-LIO OutputGate Closed, no automatic reset/re-arm, and no Nav2 motion.


## Driver sample-observation regression verified; unrelated shutdown target build incompatibility recorded (2026-12-29 / v0.3.633)

- User pulled source commit `ace1912f65bb270cd1a2f630e05032270e9fa973`, confirmed TaskPlan v0.3.632, cloned a fresh Driver checkout at exact pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`, and successfully applied the base sample-association overlay. CRLF-aware `git diff --check` passed; source inspection showed the new `observe_device()` implementation and `TestObserveDevicePreservesQueryStateAcrossSampleIngress` present.
- Standalone test project configured in Debug with sanitizers enabled and `ROBODOG_DRIVER_ROOT` pointing to that exact overlaid Driver checkout. The pinned-driver queue-association executable compiled and linked successfully.
- The full standalone build did not complete: the separate existing `test_driver_shutdown_semaphore.cpp` target expects `Semaphore::Wait()` to return bool and a `Semaphore::Close()` method, but the base sample-association-only overlay leaves the pinned upstream `Semaphore` API unchanged (`Wait()` returns void; no `Close()`). This is a cross-target test/overlay compatibility failure, not a failure in the queue-association target. CTest discovery after the interrupted build listed 8 registered tests, but several executables were absent because the build stopped; do not treat this as a full-suite run.
- Direct execution of `livox_pinned_driver_queue_association_tests` passed. `ctest --repeat until-fail:20` for that exact target completed 20/20 passes (about 2.38 s total). This includes the new regression group covering Unknown entry creation, QueryPending generation/expected-serial retention across repeated observation, QueryPending association capture, sticky Faulted state/detail after a matching failure and another observation, sequence progression, and `sample_admission_allowed=false`.
- Verification workspace: `~/workspace/livox_driver2_m1_registry_observe_verify1_20261229`; build directory `build-asan`. This is an Ubuntu 24.04 x86-64 VM sanitizer-enabled Debug target pass. It is not a full test-suite build, real-device test, ARM64/Orin test, or downstream Point-LIO integration result.
- Next engineering step: resolve the standalone harness's shutdown-semaphore target selection/overlay dependency explicitly, without weakening or silently excluding required shutdown coverage. Keep the current workspace unchanged. Separately, design the companion ROS association message/topic contract before implementation; internal queue retention is not yet a public Point-LIO interface. Preserve `sample_admission_allowed=false`, Point-LIO OutputGate Closed, no automatic reset/re-arm, and no Nav2 motion.


## Standalone driver test target dependency made explicit (2026-12-29 / v0.3.634)

- Follow-up source review traced the verify1 all-target build failure to CMake unconditionally registering `test_driver_shutdown_semaphore` whenever any pinned Driver root was supplied. That test specifically requires the terminal-close API from `apply_driver_shutdown_overlay.py`; a sample-association-only overlay correctly leaves upstream `Semaphore::Wait()` returning void and has no `Close()`.
- Updated `navigation/livox_session_probe/CMakeLists.txt` to inspect the pinned Driver semaphore header/source. It registers the shutdown-semaphore integration target only when both bool-returning Wait and Close declarations/definitions are present. A clean base-only checkout now reports the target as skipped; a partially applied shutdown API fails configuration explicitly instead of producing confusing compiler errors. Full four-stage verification still registers and runs the shutdown test.
- Source commit: `bbef2d326cfe9717a6054e153be5999692ffa78f`. This CMake correction has not yet been configured or built in the VM.
- Next verification: preserve verify1 unchanged. Create a fresh exact-pin checkout and apply only the base sample-association overlay; configure/build all standalone targets and confirm the CTest list omits only the pinned-driver shutdown test while retaining the queue-association target. Run the full registered suite and repeat the queue target. A separate full-overlay checkout remains required to validate the driver shutdown semaphore integration test. Keep sample admission false, Point-LIO OutputGate Closed, no reset/re-arm, and no Nav2 motion.


## 2026-12-29 Livox registry observation regression and ROS companion contract

- VM fresh verification `livox_driver2_m1_registry_observe_verify2_20261229` used pinned Driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` and the sample-association overlay only. Debug + ASan configure and all registered targets built successfully. Seven CTest targets passed 20 consecutive runs each: 140 successful executions, zero failures in the supplied output.
- New `TestObserveDevicePreservesQueryStateAcrossSampleIngress` regression verifies that repeated sample-side `observe_device()` preserves QueryPending and Faulted state, query generation, expected serial, fault detail, and continued `sample_admission_allowed=false`.
- Verify1's focused association target passed once and 20 repeats, but its all-target build exposed a test-registration mismatch: the shutdown integration target was registered without its required shutdown overlay. CMake now skips that optional target for a base-only checkout and treats a partial shutdown overlay as a configure-time error. Verify2 is the authoritative full-suite result; old verify directories were preserved.
- Added `navigation/livox_session_probe/DRIVER_ASSOCIATION_ROS_CONTRACT.md` as a design-only ROS 2 companion-message contract. Proposed message carries exact source header, SDK handle, metadata request generation, process-local ingress sequence, stable metadata-state constants, immutable diagnostic metadata, and permanently false sample-admission flag. Pair by `(handle, ingress_sequence)`, never timestamp alone. Publish one companion for each successfully published point-cloud storage packet and IMU sample, preserving existing data topics.
- Separate DDS data/association publications are not atomic. Any future Point-LIO consumer must use bounded exact-key pairing, detect missing/duplicate/mismatched records, expire unmatched entries, and fail closed. No ROS message/publisher or Point-LIO consumer has yet been implemented.
- Evidence scope: synthetic Ubuntu 24.04 x86-64 VM tests only. No real MID-360, ARM64/Orin, physical robot, or navigation motion evidence.
- Safety invariants unchanged: `sample_admission_allowed=false`; Point-LIO OutputGate Closed; no reset/re-arm; no Nav2 motion.


## Livox ROS 2 SampleAssociation companion overlay source added（2026-12-29 / v0.3.636）

- 新增 `navigation/livox_session_probe/tools/apply_driver_ros_association_overlay.py`，目标固定上游 Driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。该 overlay 必须在 `apply_driver_sample_association_overlay.py` 之后应用；完整 Driver 验证中建议依次应用 sample association、SDK discovery/query、shutdown、lifecycle diagnostics，最后应用 ROS association overlay。
- Overlay 源码新增 ROS 2 `msg/SampleAssociation.msg`，包含与数据消息完全一致的 Header、SDK handle、metadata request generation、process-local ingress sequence、固定 metadata-state wire constants、serial/powerup/time-sync 诊断字段、metadata_validated 和永久为 false 的 sample_admission_allowed；并注册到现有 `rosidl_generate_interfaces`。
- 在 pinned Driver ROS 2 Lddc 路径添加 point-cloud/IMU companion publishers。全局 topic 为 `livox/lidar_association`、`livox/imu_association`；multi-topic 模式在对应数据 topic 名称后追加 `_association`。关联消息从同一个 dequeued StoragePacket/ImuData 中取得不可变 association，并复制对应数据消息的精确 Header；不改变原始点云/IMU topic 名称和消息类型。
- 发布数据前 fail-closed 检查 association.handle 与队列样本 handle 一致、ingress_sequence 非零、metadata_state 与 metadata_validated 一致、QueryPending/MetadataValidated 的 query generation 非零、sample_admission_allowed 必须为 false，并预先确保 companion publisher 存在；数据消息发布后紧接发布 companion。DDS 两条消息仍非原子，消费者必须按 `(handle, ingress_sequence)` 精确配对，不可按 timestamp 单独配对。
- Overlay 及后续硬化提交：`0f30a43`、`4b9e6d7`、`286772c`、`9073a0d`、`2cb191a`。修改仅提交到 nav 分支；没有修改用户 VM 或旧 verify 目录。
- **验证状态：仅有 overlay 源码，尚未应用到新的 pinned Driver checkout，尚未编译、lint 或运行。** verify8 四-overlay build/no-device GDB lifecycle 结果不包含本次 ROS association overlay；之前 standalone 7 个测试重复 20 次也不覆盖 ROSIDL 或 publisher path。不得声称 ROS companion interface 已构建或发布成功。
- 下一步：创建全新 verify9 exact-pin Driver checkout；按顺序应用 base sample-association、SDK discovery/query、shutdown、lifecycle diagnostics、ROS association overlays；执行 CRLF-aware diff check；按 ROS 2 Jazzy 手动准备 package.xml/launch 并链接已验证 SDK install prefix；构建 Driver、检查生成的 SampleAssociation interface、运行完整 CTest/lint 与 no-device Init/Uninit。之后仍需确定性 publisher-path 测试覆盖 header/字段/state mapping、每条已发布数据恰好一条 companion、invalid/empty/drop path 和 multi-topic 命名。不得修改 verify1/2/7/8 既有现场。
- 证据范围：当前没有真实 MID-360 discovery/数据、Point-LIO 消费、ARM64/Orin 或真机证据。sample_admission_allowed 继续 false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不启动 Nav2 motion。


## verify9 首次 ROS association overlay 前置检查失败及脚本修正（2026-12-29 / v0.3.637）

- 用户在全新 `livox_driver2_m1_ros_assoc_verify9_20261229` 成功 clone 并 checkout pinned Driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。前四个 overlays（base sample association、SDK discovery/query、shutdown、lifecycle diagnostics）均成功应用。
- 第五个 `apply_driver_ros_association_overlay.py` 在任何 ROS overlay 修改前的 preflight 阶段停止：脚本错误要求 `storage_packet->association = association;`。实际 base overlay 在 push 侧写入 `queue->storage_packet[wr_idx].association = association;`，pop 侧读取 `storage_packet->association = queue->storage_packet[rd_idx].association;`。这是脚本 anchor 错误，不是 base overlay 丢失 association。
- 用户检查确认 `msg/SampleAssociation.msg` 不存在，且第五 overlay 未应用；ROSIDL/build/test 均未运行。后续因无 build 目录而出现的接口和测试错误是前置失败的连锁结果，不构成构建失败或测试失败。
- 修正提交：`adaa448`（`Fix ROS association overlay queue propagation preflight`），将 preflight 改为同时要求真实的 push/pop 两个精确 anchor。用户应只重跑第五 overlay，不得重跑前四个。
- 用户执行的 `colcon build/test --log-base ...` 参数顺序不符合当前 colcon CLI：`--log-base` 是顶层选项，应放在 `colcon` 后、子命令前（例如 `colcon --log-base "$VERIFY9/log" build ...`）。verify9 尚无 build/install 结果。
- 当前状态：verify9 前四个 overlays 已应用；第五 overlay尚未成功应用；无 ROS 2 companion build、CTest、no-device runtime 或真实设备证据。旧 verify 目录保持不变。


## ROS association overlay duplicate PointCloud2/CustomMsg anchor 修正（2026-12-29 / v0.3.638）

- verify9 第二次执行第五 overlay 时，preflight 已通过，且脚本成功写入 msg/SampleAssociation.msg、ROSIDL 注册、生成头文件 include、lddc.h 声明/成员，以及 lddc.cpp 中点云发布调用和 PointCloud2 函数签名；随后在 PointCloud2 fail-closed 发布块停止。用户输出中的消息文件和 lddc.h 新声明证明这是**部分应用**，不是“任何 ROS overlay 修改前停止”。此前 v0.3.637 对第一次失败的描述仅适用于第一次 preflight 失败，不适用于这次执行。
- 根因：上游 lddc.cpp 的 PointCloud2 与 CustomMsg 发布函数各有一个完全相同的 if (kOutputToRos) { publisher_ptr->publish(...); } 结构，原脚本对通用 PointCloud2 anchor 仍要求恰好 1 处，实际匹配到 2 处。不能简单把 count 改成 2，因为两个分支必须分别使用 cloud.header 和 livox_msg.header。
- 修正脚本为使用各自类型化的 publisher 声明作为上下文，分别精确定位 PointCloud2 与 CustomMsg 函数体；PointCloud2 companion 复制 cloud.header，CustomMsg companion 复制 livox_msg.header。修正同时保持 edit() 的幂等行为，允许在本次已部分修改的 verify9 checkout 上续跑。源码提交：87c9da81ba6238a6b0f180190f21cbc7e475d54b；随后修正 Python 字符串中的换行转义，最终提交：c4f748177e69d1f2109529cac94b9170291e641e。
- 以上仅是脚本源码静态修正，尚未由用户拉取、py_compile、续跑 overlay 或编译验证。verify9 保留当前部分应用状态；不要重建目录，也不要重跑前四个 overlays。用户拉取最新 nav 后，只需对原 DRIVER 执行第五 overlay；建议先运行 python3 -m py_compile 检查脚本，再执行 overlay，随后审查完整 diff 和 ROS publisher 实现。
- 尚未获得 ROSIDL build、Driver build、CTest、no-device runtime 或真实 MID-360 证据。后续构建命令必须使用 colcon --log-base "$VERIFY9/log" build ...（顶层选项置于子命令前）。安全不变量不变：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不启动 Nav2 motion。


## ROS association IMU rosbag-path isolation correction (2026-12-29 / v0.3.639)

- 源码审查确认 ROSIDL 消息命名空间与包名一致：package/project 为 `livox_ros_driver2`，生成 C++ 类型使用 `livox_ros_driver2::msg::SampleAssociation`；`livox_interfaces2` 是 rosidl CMake target 名称，不是消息命名空间。无需改动消息别名。
- 同时发现第五 overlay 将 IMU association publisher 的创建和验证放在 `output_type_` 分支判断之前，导致 ROS 2 rosbag 输出也依赖 companion ROS publisher/association，偏离原始 rosbag 路径。已修正 overlay 源：仅在 `kOutputToRos` 分支检查数据 publisher、association publisher 和样本 association；ROS 2 rosbag 分支不再依赖 companion publisher 或 association 验证。ROS 1 分支保持原有发布/rosbag行为，并保留空 publisher 防护。
- 修正仅改变 overlay 源码，尚未由用户拉取、应用或编译。verify9 当前已应用的旧版本源文件保持不动；不要在 verify9 上手工修补或重跑 overlay。下一轮在新建 verify10 exact-pin 工作区验证完整五 overlay 顺序，并覆盖 ROSIDL 生成、ROS build、rosbag 分支静态审查和 publisher-path deterministic tests。
- 数据与 companion 仍是独立 DDS publish，不具备原子性；消费者按 `(handle, ingress_sequence)` 配对并对缺失/重复/超时 fail-closed。安全约束不变：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不 reset/re-arm，不启动 Nav2 motion。

## Livox ROS 2 Jazzy generated-interface include variable correction (2026-12-29 / v0.3.640)

- verify11 的 ROS 2 Jazzy CMake configure 已到达 Generate 阶段，但因 LIVOX_INTERFACES_INCLUDE_DIRECTORIES 为 NOTFOUND 而失败；这不是 SDK、PCL 或 C++ 编译错误。用户日志末尾的 colcon exit status 0 来自随后执行的 echo，不能覆盖 colcon 已报告的 package failure。
- 固定 Driver pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49 的上游 CMakeLists.txt 在 Jazzy/Humble 分支调用 rosidl_get_typesupport_target() 并链接 cpp_typesupport_target，但没有设置 legacy LIVOX_INTERFACES_INCLUDE_DIRECTORIES；非 Jazzy 分支才通过 get_target_property() 设置该变量。之后 target_include_directories() 却无条件引用它，因此 Jazzy 下得到 NOTFOUND。
- 已修正 apply_driver_ros_association_overlay.py：在 Jazzy/Humble 分支的 typesupport target link 后显式设置 LIVOX_INTERFACES_INCLUDE_DIRECTORIES 为空。Jazzy 生成头文件的 include 路径由链接的 typesupport target 传递，不应再添加旧式 include path。此改动只更新 overlay 源码；verify11 当前工作树尚未应用修复，不能复用其失败 build tree 作通过证据。
- 下一步：用户快进 nav 后，在全新 verify12 exact-pin checkout 中重新应用全部 overlays（ROS association overlay 最后），完成 ROS2 staging，再执行 py_compile、overlay preflight/idempotence 检查和 Release build。构建命令必须独立保存真实 colcon 状态（例如紧接 colcon 命令读取 $?，不能先执行 echo）。成功后检查生成的 livox_ros_driver2/msg/sample_association.hpp、typesupport 链接、CTest 注册与完整测试结果。此修复未证明 ROS1、ARM64/Orin、真实 MID-360 或 Point-LIO 集成。
- 安全边界不变：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不启动 Nav2 motion。


## Livox ROS2 companion overlay manifest and copyright hygiene correction（2026-12-29 / v0.3.641）

- 用户上传 `log/log194.txt`：verify13 在固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 上，五个 overlay 全部应用后，ROS 2 Jazzy Release driver 构建/安装成功；真实 colcon exit status 为 0，`-DDISTRO_ROS=jazzy` 是必要配置。SampleAssociation ROSIDL 生成头文件与 typesupport 产物存在。
- CTest 注册 8 项：`cppcheck`、`pep257` 通过；`copyright`、`cpplint`、`flake8`、`lint_cmake`、`uncrustify`、`xmllint` 失败。不能把这六项全归为本次代码问题，也不能宣称 lint 全通过。
- `xmllint` 是明确的集成缺陷：package format 3 的 `package_ROS2.xml` 将 `member_of_group` 放在普通 `depend` 之前，导致后续 depend 标签违反 schema 顺序。修复 overlay 时将 `member_of_group` 移至全部依赖声明之后、`export` 之前，并用 XML parse + 元素顺序后置条件验证。ROS2 staging 时应在 overlay 之后再将 `package_ROS2.xml` 复制为 `package.xml`。
- `copyright` 报告新增的七个项目自有 C++ 文件缺失版权声明：三个 cpp、四个 hpp（包括 discovery queue）。overlay 为它们写入 `Copyright 2026 RobDog Navigation Project contributors` 与 `SPDX-License-Identifier: MIT`，并验证文件集合完整。未改写 RapidJSON 或 upstream launch。
- 剩余 lint 失败主要来自 pinned upstream RapidJSON、既有 launch 文件和 CMake 风格；uncrustify 在 RapidJSON 旧代码处直接 parser error。应保留为 upstream lint baseline，另行对项目自有新增文件做针对性检查，不得通过大范围格式化第三方源码消除报告。
- 本次 overlay/docs/TaskPlan 修改尚待提交后的用户 VM py_compile、全新 exact-pin clone 应用与幂等性、XML schema/lint、Release build 验证。verify13 及旧 verify 目录保持不变。
- 安全边界：`sample_admission_allowed=false`；Point-LIO OutputGate Closed；不自动 reset/re-arm；不启动 Nav2 motion；不启动真实 MID-360。


## ROS association overlay manifest repair idempotence hardening（2026-12-29 / v0.3.642）

- 对 v0.3.641 overlay helper 做提交前二次静态审查，发现通用 edit() helper 对空字符串 replacement 会因 `"" in source` 恒为真而提前返回；若直接用于删除原 member_of_group 节点会造成重复节点。已改为显式读取/计数/删除/插入逻辑，拒绝重复节点或不唯一的依赖/export 边界，并在第二次执行时保持幂等。
- 此修正仅更新 overlay 脚本和 TaskPlan；尚未在 VM 执行 py_compile 或 fresh clone。应以最新 nav 提交为准，先 py_compile，再在全新 exact-pin clone 应用五个 overlays，随后重复执行第五 overlay 检查幂等性，并验证 package_ROS2.xml 的 member_of_group 唯一且位于全部依赖之后、export 之前。
- verify13 与旧目录全部保留；安全不变量不变：sample_admission_allowed=false，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion 或真实 MID-360。


## ROS association manifest repair commit correction（2026-12-29 / v0.3.643）

- 在更新 v0.3.642 后复核 GitHub 分支实际内容，发现前一轮的修复 blob 未进入最终 tree；v0.3.642 所记录的 empty-replacement 修正并未真正提交到 nav。现已基于分支实际文件重新应用显式 XML 节点删除/重插逻辑，确保不调用 `edit(..., new="")`，避免空字符串匹配恒真导致 no-op。
- 当前提交将包含修正后的 overlay 脚本与本条 TaskPlan。提交后仍需 fetch_file 回读确认实际分支内容，再由用户在全新 verify clone 执行 py_compile 和应用测试。不得将该源码提交视为 overlay 验证通过。

## ROS association manifest repair repeat-run correction（2026-12-29 / v0.3.644）

- 用户在全新 verify14 中确认固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`；五个 overlays 首次应用均返回 rc=0，五个 Python 脚本语法检查通过。
- 第五 overlay 重复执行时，`repair_ros2_package_manifest()` 先删除已位于规范位置的 `member_of_group` 行，再尝试匹配 `apr` 依赖与 `export` 的原始空行边界；删除后留下额外空行，导致 anchor count=0。此次失败发生在 staging、XML/SPDX 验证和构建之前。
- 已修正 helper：若完整规范区块 `relocated` 已存在，则保持原文不动；只有尚未规范化时才删除旧位置的唯一 member 行并插入规范区块。这样重复执行不再改变空行边界；仍保留 XML 顺序与唯一性 postcondition。修复提交：`0be95627ed93c5dec722dc9e1ecd5c95ba4ab9ad`。
- 此次仅为脚本源码修复，**尚无 verify14 重复执行通过、manifest/XML/SPDX 检查、ROS2 build 或 CTest 结果**。verify14 保留现场，不复用；下一轮使用全新 verify15，固定 pin 后应用五个 overlays，再重复第五 overlay，确认幂等性和 manifest order，之后才 staging/build。
- 不修改上游 RapidJSON/launch；保留 verify13 lint baseline。安全边界不变：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion，不启动真实 MID-360。


## verify15 ROS 2 Jazzy build pass and CTest lint findings（2026-12-29 / v0.3.645）

- 用户在全新 livox_driver2_m1_ros_assoc_verify15_20261229 中固定 Driver pin 13eb05e4e6dd7a765b934d0c5fd6236676a57b49，按顺序应用全部五个 overlays；第五 overlay 二次执行返回 rc=0。ROS2 staging 后，package format-3 XML 依赖/member_of_group/export 顺序验证通过，七个项目自有 C++ 文件均已写入版权/SPDX 头，CRLF-aware diff check 通过。
- ROS 2 Jazzy Release driver 构建和安装通过：真实 DRIVER_BUILD_RC=0，1 package finished；livox_ros_driver2_node、liblivox_ros_driver2.so、SampleAssociation 生成头文件及 C/C++/FastRTPS/introspection/Python/Rust typesupport artifacts 均生成并安装。配置必须包含 -DDISTRO_ROS=jazzy。仅有非致命 PCL FindFLANN CMP0144 developer warning。
- 完整 CTest 注册 8 项，结果 3/8 PASS、5/8 FAIL、CTEST_RC=8：通过 cppcheck、pep257、xmllint；失败 copyright、cpplint、flake8、lint_cmake、uncrustify。因此 ROSIDL/driver build 和 manifest XML lint 已通过，但不能称完整 lint suite 通过。
- xmllint 由 verify13 的失败转为 verify15 通过，确认 manifest 顺序修复生效。
- copyright 不再报告七个新 C++ 文件缺失 copyright notice，但对它们仍报告 license=<unknown>；同时还报告上游缺少 CONTRIBUTING.md/LICENSE、上游 cmake/version.cmake 和 launch 文件缺失版权信息，以及 RapidJSON license unknown。现有 MIT SPDX 行未被 Jazzy ament_copyright 识别为受支持的 license 表达；下一步只处理项目自有文件的许可证识别，不改写第三方文件。
- flake8 检查的 14 个文件全部是 ROS1/ROS2 launch 脚本副本（launch/ 与 launch_ROS2/），报告 308 个既有 import/格式/引号问题；没有指出本次新建的 Python overlay 脚本。不得为通过 lint 而无差别重写上游 launch 文件。
- cpplint 的大量问题分布在 pinned upstream RapidJSON 和 Driver 原有源文件；本次新增的 robodog_livox_session headers 还存在 include-order 提示，ROS publisher/queue 改动所在文件也出现若干提示。下一步应将本次新增/修改代码的行级问题与原始 pin 基线分开，只修复本项目新增的 include/格式问题，不格式化整份上游文件。
- lint_cmake 报告 CMakeLists.txt 与 cmake/version.cmake 的 10 个格式/简化表达式问题，均位于上游文件范围；uncrustify 在第三方 RapidJSON document.h 的旧语法处以 parser error 70 终止，尚未完成对 Driver 源码的格式检查。
- verify15 目录保留，不复用或覆盖。当前已获得 x86_64 Ubuntu 24.04 / ROS 2 Jazzy build/install 证据及 CTest lint 结果；尚无 no-device runtime / SIGINT teardown、真实 MID-360、ARM64/Orin、Point-LIO consumer 或硬件证据。安全边界保持：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不启动 Nav2 motion 或真实 MID-360。
- 下一步优先对项目自有新文件的 license/header 和新增代码 lint 做窄范围修正/验证；保留上游 lint baseline。之后再单独安排 no-device startup/clean shutdown 验证，使用新目录，不复用 verify15。


## verify15 targeted owned-source lint diagnosis and correction (2026-12-29 / v0.3.646)

- 用户上传的定向检查输出确认：`ament_copyright --list-licenses` 列出 `mit`；对七个 `src/robodog_livox_session` 文件检查时，copyright holder 已识别，但 `SPDX-License-Identifier: MIT` 在当前 Jazzy ament_copyright 中仍被报告为 `license=<unknown>`。已将第五 overlay 的头文件处理改为调用 `ament_copyright --add-missing "RobDog Navigation Project contributors" mit`，让当前 ROS 发行版的工具生成其自身可识别的 MIT 头模板；该许可证意图与现有 MIT SPDX 声明一致。需要通过 fresh verify 确认工具实际改写结果和幂等性。
- 定向 cpplint 精确定位 10 个 include-order errors：`device_metadata_registry.hpp` 与 `sample_association.hpp` 将项目头放在标准 C++ include 之前。已在规范源文件中将项目 include 移到标准 include 之后；overlay 复制这些修正后的源文件。
- 定向 uncrustify 显示 7 个项目自有 C++ 文件全部与 ROS Jazzy 默认格式配置有差异。第五 overlay 现在在复制完成后仅对这 7 个文件执行 `ament_uncrustify --reformat`，不触碰上游 Driver 源码、RapidJSON 或 launch。格式化行为依赖已 source 的 ROS Jazzy ament 工具链；fresh clone 应在 ROS 环境中运行 overlay。
- 五个 overlay 脚本 `python3 -m py_compile` 全部通过。用户此次命令输出有 shell 粘贴/tee 片段损坏，部分结果文件未显示完整创建状态；但 copyright、cpplint、uncrustify 的逐项诊断和返回码均清楚。
- 已更新 `apply_driver_ros_association_overlay.py` 与两个 canonical headers；代码提交分别为 `db80bf3`、`4805d8c`、`ff4be26`。同步更新 `DRIVER_INGRESS_AUDIT.md` 和 `DRIVER_ASSOCIATION_ROS_CONTRACT.md` 记录发现与待验证修复。
- **修复尚未验证**：不得将 source commit 等同于 copyright/cpplint/uncrustify pass。下一步使用全新验证目录，固定 Driver pin，应用全部五个 overlays 并重复第五 overlay；检查七个文件 copyright/cpplint/uncrustify，检查幂等性与 CRLF-aware diff，然后 ROS2 Jazzy Release build 和完整 8 项 CTest。保留 verify15，不覆盖。
- 仍不处理 308 个上游 launch flake8 findings、上游 lint_cmake findings 或 RapidJSON parser/cpplint baseline；不批量格式化上游。没有 no-device runtime、真实 MID-360、ARM64/Orin、Point-LIO consumer 或硬件证据。`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion 或真实 LiDAR。


## verify16 overlay postcondition defect and correction (2026-12-29 / v0.3.647)

- 用户在全新 verify16 中固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，五个 overlay 的前四项全部返回 0；第五 overlay 首次返回 1。首次运行时 `ament_copyright` 已成功生成完整 MIT 许可文本，`ament_uncrustify --reformat` 已实际格式化全部七个文件，但该命令在报告并修复 divergence 时返回非零，Python `check=True` 因而中断第五 overlay。
- 用户继续单独运行工具确认：`ament_copyright` 对七个文件全部通过，`ament_cpplint` 全部通过，`ament_uncrustify` 检查模式全部通过。版权头样例含 Copyright holder、MIT permission 条款和 THE SOFTWARE warranty disclaimer，但没有 SPDX 行。因此第五 overlay 重复执行时，旧 postcondition 仅认 SPDX 行而失败。这是脚本后置条件错误，不是文件 lint 问题。
- 已修正第五 overlay（commit `3f34386af57e3b3849c6c604e05b9275112a60a3`）：`ament_uncrustify --reformat` 使用非强制检查模式执行，随后独立调用 `ament_uncrustify` 检查模式并要求成功；版权 postcondition 改为检查 copyright holder、MIT permission 语句和 MIT warranty disclaimer，不再要求工具生成时不存在的 SPDX 行。
- 同步更新 Driver ingress audit 与 ROS association contract，记录 verify16 结果和修复边界。**修复尚未验证**：必须新建 verify17，固定同一 Driver pin，应用全部五个 overlays，确认第五 overlay 首次及重复执行均为 0，再确认 copyright/cpplint/uncrustify、manifest、CRLF diff、ROS2 Release build 和完整 CTest。保留 verify16，不覆盖。
- verify16 未进行有效第五 overlay 完整完成后的 build/CTest；没有 no-device runtime、真实 MID-360、ARM64/Orin、Point-LIO consumer 或硬件证据。`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion 或真实 LiDAR。


## verify17 overlay syntax defect and correction (2026-12-29 / v0.3.648)

- 用户在全新 verify17 中固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`；前四个 overlays 首次应用均返回 0。第五 overlay 在 Python 解析阶段即失败：`apply_driver_ros_association_overlay.py` 第 529 行 MIT warranty 文本字符串包含多余反斜杠，导致 `SyntaxError: '(' was never closed`，因此首次和重复执行均未真正运行。
- 由于第五 overlay 未运行，七个项目自有 C++ 文件未执行版权头生成与格式化；本轮 targeted copyright/cpplint/uncrustify 失败是预期的未应用状态，不能据此判断 verify16 已修复的逻辑失效。ROS2 manifest XML 顺序检查也因 package manifest 未完成第五 overlay 修复而失败；CRLF-aware `git diff --check` 通过。
- 已修正脚本中 `THE SOFTWARE IS PROVIDED "AS IS"` 的 Python 字符串转义（提交 `7964797c784c2572c092aa3f123a173489dd5938`）。该修正目前只是源码层修复，尚未有 py_compile、overlay 首次/重复应用、定向 lint、XML、build 或 CTest 通过证据。
- verify17 保留现场，不复用。下一轮使用全新 verify18，先对五个 overlay 执行 `py_compile`，再按顺序应用全部五个 overlays，并重复第五 overlay；只有所有 overlay rc=0 后才 staging ROS2 package，再检查 copyright、cpplint、uncrustify、manifest dependency/member_of_group/export 顺序及 CRLF-aware diff。全部通过后才进行 ROS2 Jazzy Release build（必须传 `-DDISTRO_ROS=jazzy`）和完整 CTest。
- 不处理 pinned upstream RapidJSON、launch flake8 或上游 CMake lint baseline；不批量格式化上游。安全边界不变：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion 或真实 MID-360。


## verify18 ROS association overlay hygiene gates pass (2026-12-29 / v0.3.649)

- 用户在全新 `livox_driver2_m1_ros_assoc_verify18_20261229` 中固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。五个 overlay 脚本 `py_compile` 全部通过；五个 overlay 首次应用均返回 0；第五 overlay 重复应用也返回 0。首次运行按预期对七个项目自有 C++ 文件生成 Jazzy 可识别 MIT 版权文本并执行格式化，随后独立 uncrustify 检查通过；重复执行不再产生格式差异，证明第五 overlay 幂等性通过。
- ROS2 staging 成功；七个项目自有 C++ 文件的 `ament_copyright`、`ament_cpplint`、`ament_uncrustify` 定向检查全部通过；package format-3 XML 检查确认所有依赖项位于唯一 `member_of_group=rosidl_interface_packages` 之前，且其位于唯一 `export` 之前；CRLF-aware `git diff --check` 通过。
- verify18 本轮源码应用/卫生检查全部通过，已解除进入构建验证的阻断。下一步在同一 verify18 工作区使用独立 build/install/log 目录执行 ROS 2 Jazzy Release build，CMake 必须显式传入 `-DDISTRO_ROS=jazzy`；构建通过后执行完整 CTest，并如实区分项目自有源码 lint 与 pinned upstream launch/RapidJSON/CMake baseline。
- 本轮没有执行 build、CTest、no-device runtime、SIGINT teardown 或设备运行；不能将 overlay/lint 通过扩大为 ROSIDL build 或运行时通过。无真实 MID-360、ARM64/Orin、Point-LIO consumer 或硬件证据。安全边界保持：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion 或真实 LiDAR。


## ROS 2 association publisher-path test source added (2026-12-29 / v0.3.650)

- 在 `navigation/livox_session_probe/tests/test_livox_ros_association_publishers.cpp` 新增真实 ROS 2 publisher/subscriber GTest 源码，覆盖三个发布路径：PointCloud2、CustomMsg、IMU。测试创建普通 `rclcpp::Node`，不构造 `DriverNode` 或 `Lds`，不调用 SDK Init/Uninit，也不需要物理 LiDAR。
- 第五 overlay 现在把测试源码复制到 Driver 的 `test/`，对新增测试文件应用项目自有 MIT copyright/uncrustify hygiene，在 ROS2 BUILD_TESTING 中注册 `ament_cmake_gtest` target，并在 package manifest 增加 `test_depend=ament_cmake_gtest`。
- 为使普通节点可注入，ROS2 `Lddc::SetRosNode` 改为接收 `rclcpp::Node*`（DriverNode 仍可隐式转换）；ROS2 `cur_node_` 成员改为基类指针并在 Lddc 构造函数中显式置空。增加 friend fixture 仅开放测试调用现有私有发布函数，不复制发布逻辑。
- 测试覆盖 companion 与数据消息 Header 的 stamp/frame_id 一致、handle/generation/ingress_sequence/metadata 字段传递、IMU queue association 保留，以及 handle 不匹配或 `sample_admission_allowed=true` 时数据和 companion 均不发布。测试等待 DDS subscription discovery 后再发送，以降低本地发现竞态。
- 当前仅覆盖全局 topic 路径。multi-topic 路径仍依赖 `lds_->lidars_[index].handle`，而 `Lds` 构造会对未显式初始化的 C 风格点云队列调用 DeInitQueue；本轮不为测试构造 `Lds`，multi-topic 命名留待单独重构/验证。
- **本次只提交测试源码与 overlay 注册，尚未 py_compile、应用 overlay、编译 Driver 或运行 GTest/CTest。** 必须在全新 verify19 工作区固定 Driver pin，按顺序应用五个 overlay，执行 ROS2 staging、Release build、定向 publisher GTest 和完整 CTest。不得将源码提交描述为测试通过。
- 安全边界不变：测试 association 的 admission 始终 false；不创建 Point-LIO consumer，不开放 OutputGate，不自动 reset/re-arm，不发设备控制命令，不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin 或真实 MID-360。


## Publisher GTest generated-typesupport link hardening (2026-12-29 / v0.3.651)

- 对 ROS 2 Jazzy/Humble 的 GTest target 显式链接 `cpp_typesupport_target`，并显式声明 `std_msgs` ament target dependency；保留对 driver shared library 的链接和对 `LIVOX_INTERFACES` 生成目标的 build dependency。这样测试源直接包含 ROSIDL 生成消息头时，不依赖 driver 库私有链接依赖是否向消费者传播。
- 该修正仅为 CMake 源码防御性完善，尚未 py_compile/overlay/build/CTest 验证。后续 verify19 必须传 `-DDISTRO_ROS=jazzy`，确保 `cpp_typesupport_target` 按预期定义。


## verify19 首次执行的 overlay 脚本缺陷与重试约束 (2026-12-29 / v0.3.652)

- 用户在 verify19 的首次第五 overlay 执行中发现脚本调用 `shutil.copy2` 前未导入 `shutil`，触发 `NameError`。第五 overlay 在 pin 检查后、manifest 修复/源码 hygiene/ROS publisher 修改之前中断；重复执行同样中断。因此该次 verify19 并未实际安装 GTest 源码，也没有应用第五 overlay 的后续 ROS2 发布路径改动。
- 已在本次提交为 overlay 补充标准库 `import shutil`。下一次验证必须先拉取本提交，然后在同一 verify19 Driver checkout 中重跑第五 overlay；其前置四个 overlay 已经成功执行，不应重复应用到已修改的 checkout，除非 overlay 明确幂等且已核实。第五 overlay 成功后再执行 ROS2 staging、定向 hygiene、CRLF-aware diff check 和构建。
- 用户此次手动运行的版权/格式检查发生在第五 overlay 失败之后，检查的项目文件尚未经过第五 overlay 的 `ament_copyright --add-missing` 和 `ament_uncrustify --reformat`，故这些检查失败不构成已格式化项目源码的回归结论。
- 用户的普通 `git diff --check` 将 CRLF 的 `^M` 误判为新增行尾空白；此前约定的 CRLF-aware 检查应使用 `git -c core.whitespace=cr-at-eol diff --check`。仍须执行该检查并记录结果。
- colcon 的 `--log-base` 是全局选项，应放在子命令前：`colcon --log-base "$LOG" build ...`。此次 `DRIVER_BUILD_RC=2` 是参数解析错误，不是 C++ build 失败；GTest 和 CTest 尚未运行。
- 本次修复只补充 overlay import 与验证记录；没有宣称 GTest 或 build 已通过。安全边界不变：不连接真实设备、不发送控制命令、sample admission 保持 false。


## verify19 ROS publisher GTest compile diagnosis and access-shim correction (2026-12-29 / v0.3.653)

- 用户在 verify19 拉取 7f74c0b84 后确认 Driver checkout 仍固定在 13eb05e4e6dd7a765b934d0c5fd6236676a57b49。第五 overlay 的 shutil import 已修复，但执行在 postcondition 阶段失败：脚本把 friend class LddcRosPublishTest; 与 rclcpp::Node *cur_node_; 错误地要求存在于 lddc.cpp；两者实际属于 lddc.h。已将声明 postcondition 移至 header 检查，C++ 实现 postcondition 保留在 lddc.cpp。
- 同一轮手动执行第五 overlay 之后的 staging/hygiene 并不能证明 overlay 成功；由于 overlay 在源码编辑前中断，lddc.h 未添加 friend，GTest 源也仍直接调用 Lddc 私有方法。colcon 已进入真实编译，失败点正是这些私有 API 访问，不是 SDK、ROSIDL 生成或运行时问题。
- 进一步审查确认：TEST_F 生成的测试类是 fixture 的派生类，friend class LddcRosPublishTest; 不会把访问权限传递给派生测试类。已改用独立 LddcRosPublishTestAccess 窄接口类作为 Lddc 的 friend，由该 shim 静态包装现有私有 publisher getter/publish 方法；各测试体只调用 shim，不复制发布实现。
- 测试文件 comm/lidar_imu_data_queue.h include 移至 C/C++ include 分组前，修正 cpplint 的 include-order 报告。用户对 8 个文件一次性运行 ament_cpplint 时，测试文件被工具以 test/ 作为 root，导致额外 build/include_subdir 报告；该路径诊断需用 Driver package root 单独复核，不能为了迎合错误 root 而改成不自然的相对 include。
- 上述修正已写入本次 nav 源码变更；仍需用户拉取后在现有 verify19 中只重跑第五 overlay（不重跑前四个），确认首次和重复应用均为 0。随后对七个 owned source 文件运行 ament_cpplint，并以 cpplint --root="$DRIVER" 单独检查测试文件；再运行 CRLF-aware diff、Release build、定向 GTest 和完整 CTest。不得将本次 C++ 编译失败视为测试逻辑失败，也不得称测试通过。
- 安全边界保持：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发设备控制命令、不启动 Nav2 motion。x86_64 VM 编译/GTest 结果不替代 ARM64/Orin 或真实硬件验证。


## verify19 overlay failure stage and friend-access log correction (2026-12-29 / v0.3.654)

- 复核用户上传的完整输出后，修正 v0.3.653 中一处时间顺序描述：第五 overlay 并非在源码编辑前中断。它已完成测试源码复制、copyright/uncrustify hygiene、ROS2 manifest 修复、Lddc header 与实现编辑以及 GTest CMake 注册；失败发生在末尾 postcondition 检查阶段。因此 verify19 的 lddc.h 已含原先的 friend class LddcRosPublishTest 声明，且 ROS publisher 源码编辑已应用。
- 编译失败的真实根因是 C++ friend 不继承：TEST_F 生成的测试类派生自 LddcRosPublishTest fixture，但 fixture 的 friend 权限不传递给这些派生类。测试体直接调用私有 getter/publish 方法，因此仍被编译器拒绝。v0.3.653 新增的 LddcRosPublishTestAccess 独立 friend shim 正是针对该根因。
- overlay postcondition 的另一个独立错误是把 friend 与 cur_node_ 成员检查放在 lddc.cpp；现已改为检查 lddc.h。旧 verify19 工作区当前处于第五 overlay 已部分完整应用的状态；拉取修正后再次执行第五 overlay应由 edit() 的幂等判断保留已有修改，并更新 friend shim 与检查逻辑。前四 overlays 不得重跑。
- 用户的 cpplint 输出中 include-order 为测试文件真实问题，已调整 include 分组；include_subdir 报告与 ament_cpplint 对单独 test/ 路径选择的 root 有关，需以 Driver package root 对该测试文件单独运行 cpplint 复核，不应据此改写有效编译 include 路径。
- v0.3.653 的验证计划仍有效：第五 overlay 首次及重复执行、owned-source lint、CRLF-aware diff、Release build、定向 GTest、完整 CTest均待用户执行。没有测试通过结论；安全不变量保持不变。


## verify19 partially-applied friend declaration migration hardening (2026-12-29 / v0.3.655)

- 对照用户 verify19 的第五 overlay traceback 和当前 Driver 工作区状态复核后，发现重试还存在一个幂等性缺口：overlay 失败发生在最后 postcondition 阶段，但此前已把 lddc.h 的原始类声明改成 friend class LddcRosPublishTest。若直接重跑新版 overlay，单纯以原始 class/public anchor 插入 LddcRosPublishTestAccess 会找不到 anchor。
- 已将该步骤改为显式迁移逻辑：识别并替换 verify19 已有的旧 fixture friend 声明；对 fresh upstream header 则从原始 class/public anchor 插入；若新 shim 已存在则保持不变。该逻辑使同一个第五 overlay 可在 verify19 的部分完成状态继续执行，也可用于全新 clone。
- 这是脚本级修正，尚未由用户 py_compile 或实际重试验证。下一步拉取最新 nav 后，在原 verify19 checkout 只运行第五 overlay 首次及重复两次；不重跑前四个 overlays。若 overlay 通过，再进行 lint、CRLF diff、build、定向 GTest 和完整 CTest。
- 安全边界不变：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发设备控制命令、不启动 Nav2 motion。


## verify19 exported test bridge and runtime symbol failure (2026-12-29 / v0.3.656)

- verify19 的 GTest 启动阶段出现动态装载错误：undefined symbol Lddc::GetCurrentLidarAssociationPublisher(uint8_t)。这是测试二进制跨 shared-library 边界直接调用 Driver 内部私有方法的符号可见性问题，不是 GTest 断言失败。friend 访问权限只解决编译期访问控制，不能保证私有方法符号从 Driver DSO 导出。
- 为避免测试直接依赖这些内部符号，已将 shim 改为 Driver shared library 内的 out-of-line bridge：由 lddc.cpp 在同一 DSO 内调用真实私有 getter/publish 方法，bridge 方法仅在 BUILD_TESTING 的专用编译定义下生成，并对测试目标导出 visibility(default)。
- CMake 注册现在在 BUILD_TESTING 下向 Driver target 添加 PUBLIC BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE 定义，使 Driver 和 GTest 编译看到一致的 bridge 声明；overlay 通过幂等 edit 迁移已有 GTest CMake block。Header 中 bridge 类声明受专用宏保护，非测试构建不暴露这些方法。
- 测试源码移除 inline friend shim，改调用 Driver DSO 导出的 bridge；系统头文件先于项目头文件，lddc.h 使用相对 src 路径以适配 test/ 下 cpplint 的 include_subdir 检查。仍需 VM 验证该相对 include 可编译及定向 cpplint 通过。
- 仍待验证：第五 overlay 首次/重复均返回 0；项目自有源与测试文件 lint；Release build；定向 GTest 实际运行；完整 CTest。之前 livox_ros_association_publishers_test 的 undefined symbol 结果不得记作测试逻辑失败或通过。上游 RapidJSON、launch flake8 和 Driver-wide lint baseline 不处理、不批量格式化。
- 安全边界保持：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件验证。


## verify19 test-only bridge integration hardening (2026-12-29 / v0.3.657)

- 根据完整 verify19 输出，publisher GTest 在进程启动阶段报告 undefined symbol Lddc::GetCurrentLidarAssociationPublisher(uint8_t)，随后一次重新构建还出现测试体直接调用 Lddc 私有 getter/publish 方法的编译错误。两类错误分别涉及 DSO 符号导出和旧测试源未被迁移，不能当作测试断言失败。
- 最新修正将 friend shim 的方法定义移入 Driver DSO 的 lddc.cpp，声明放在 lddc.h，并对 bridge 方法显式设置 visibility(default)。桥接类仅在 BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE 宏下可见；CMake 在 BUILD_TESTING 注册 GTest 后向 Driver target 添加 PUBLIC 编译定义，传递给测试 target。这样测试目标调用导出 bridge，bridge 在同一 DSO 内调用真实私有方法。
- 修复了 overlay 顺序：测试 bridge 的 CMake 编译定义 edit 必须放在 GTest block 插入之后，才能同时支持 fresh checkout 和 verify19 已经部分应用的 CMake。overlay 复制测试源仍是每次执行，确保旧测试文件被新 bridge 版本覆盖。
- 测试源已移除 inline shim；系统头文件排在项目头文件之前，并将 lddc.h 改为相对 src 路径，以匹配 test/ 下 cpplint include_subdir 规则。项目头文件仍通过 Driver target 已有的 src include path 与相对路径解析；需由 VM 编译和 cpplint 实证。
- 本轮修改仅已提交到 nav，尚未由 VM py_compile、overlay 首次/重复、cpplint、Release build 或 GTest 验证。下一步用户拉取最新 nav 后，在现有 verify19 仅运行第五 overlay 首次及重复执行；不要重跑前四个 overlay。确认 overlay 成功后执行 targeted lint、CRLF-aware diff、build、GTest 和完整 CTest。
- 安全边界不变：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件验证。

## verify19 publisher GTest typesupport runtime diagnosis and overlay idempotency follow-up (2026-12-29 / v0.3.658)

- 用户在现有 verify19 工作区拉取 516ef2549e2b7cb6b5de73557f3bf67a927e1390 后，overlay5 首次应用返回 0，但重复应用失败：脚本判断完整 GTest block 不存在（因为其后续 compile-definition edit 已改变 block 文本），继而发现 BUILD_TESTING 插入 anchor 不唯一。该问题属于 overlay 幂等判断缺陷，不影响首次应用已成功的源码编辑。现改为以稳定的 ament_add_gtest(livox_ros_association_publishers_test 唯一标记判断是否已注册，并在首次/重复路径均检查完整 CMake postconditions。
- 用户的 Release build 成功（rc=0），nm -D -C 确认 LddcRosPublishTestAccess 的 7 个桥接符号均由 liblivox_ros_driver2.so 导出，说明上一轮私有方法 DSO 符号可见性问题已解决。定向 GTest 仍在进程装载阶段失败，报未解析的 rosidl_typesupport_cpp::get_message_type_support_handle<livox_ros_driver2::msg::SampleAssociation>()；这是 ROSIDL generated C++ typesupport 链接/动态依赖问题，不是 GTest assertion failure，当前不能记录 publisher-path GTest 通过。
- 测试文件 cpplint 发现一项 include-order：gtest/gtest.h 被归类到 C system include 组，必须位于 C++ 标准库头文件之前。已将其移到 <chrono> 等标准库头之前；需在 VM 复跑定向 cpplint。
- 下一步先拉取修正后的 nav，在现有 verify19 只重跑 overlay5（首次与重复）、测试文件 cpplint、CRLF-aware diff。随后用当前 build 的 ldd -r、readelf -d、link.txt、nm -D -C 对比确认 livox_interfaces2__rosidl_typesupport_cpp 是否进入测试程序 DT_NEEDED 且是否导出 SampleAssociation 的 type-support specialization；再针对确认的缺失链接边修正 CMake。不要重跑前四个 overlays，也不要把旧 build 的 GTest 失败解释为测试逻辑失败。
- 已有证据：Jazzy Release build rc=0；bridge 7 symbols exported。未通过/未验证：overlay5 repeat、cpplint、ROSIDL typesupport runtime load、publisher GTest、完整 CTest。PCL FindFLANN CMP0144 仅为 dev warning。安全边界不变：sample_admission_allowed=false；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发设备控制命令、不启动 Nav2 motion。x86_64 VM 结果不能替代 ARM64/Orin/真实硬件。


## verify19 full CTest lint_cmake ownership audit（2026-12-30 / v0.3.659）

- 用户上传的 verify19 完整 CTest 日志显示 9 项测试中 4 项通过、5 项失败；publisher association GTest 已在清理 LD_LIBRARY_PATH 后通过，完整 CTest 的其余失败集中在 copyright、cpplint、flake8、lint_cmake、uncrustify。此记录只处理其中 lint_cmake 的归属审计，不改变其他 lint 结论。
- 对照固定上游 Driver commit `13eb05e4e6dd7a765b934d0c5fd6236676a57b49` 的原始 `CMakeLists.txt` 与 `cmake/version.cmake`，确认报告中的 `CMakeLists.txt:1`（尾随空格）、`:60` / `:63`（ROS1 APR if/endif 旧格式）、`:187`（ROS1/ROS2 else 旧格式）、`:234` / `:237`（ROS2 APR if/endif 旧格式）均在 pinned upstream 文件中原样存在。ROS association overlay 的改动位于更后面的 ROSIDL 消息注册、typesupport include 初始化及 BUILD_TESTING GTest 区域，没有改动这些行。
- `cmake/version.cmake:13`、`:16` 的空格风格问题也逐行存在于 pinned upstream：`if (NOT DEFINED ...)` 与 `set (LIVOX_ROS_DRIVER2_VERSION ...)`。这些不是本项目 overlay 新增或修改的行。
- 因此，本轮 lint_cmake 报告的 10 个问题全部归类为 pinned upstream baseline；没有发现需要修复的 project-owned CMake 行。**不修改上游 CMake 文件，不通过批量格式化或调整 lint 配置掩盖 baseline。** 当前 overlay 新增的 GTest 注册、test target 链接与 BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE 编译定义不在 lint_cmake 报告行中。
- 证据范围：这是基于 pinned upstream 原始文件与 overlay 源码的行级归属审计，不是用户 verify19 工作区重新运行 lint_cmake 的新结果；完整 CTest 仍为 4/9 PASS、5/9 FAIL。ROS 2 Jazzy Release build 已通过，清洁动态库搜索路径下 association publisher GTest 已通过；不能把完整 CTest 描述为全绿。
- 后续优先处理仍未解决的真实集成问题或扩展 publisher-path 覆盖，不再投入时间修复上述 upstream lint baseline。安全边界保持：`sample_admission_allowed=false`；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不替代 ARM64/Orin/真实硬件验证。


## verify19 full CTest baseline separation and test-bridge lint hygiene (2026-12-30 / v0.3.659)

- 用户在 verify19 使用隔离的 `LD_LIBRARY_PATH` 执行完整 Driver CTest：9 项中 4 项通过（publisher GTest、cppcheck、pep257、xmllint），5 项失败（copyright、cpplint、flake8、lint_cmake、uncrustify）。定向 `livox_ros_association_publishers_test` 已独立通过，耗时约 0.73s；完整 CTest 中同一 GTest 也通过，耗时 1.00s。完整 CTest 的 rc=8 来自 lint，不是 publisher GTest。
- 审查完整 copyright 输出：54 项报告均指向 RapidJSON/msinttypes 第三方文件、缺失的上游 CONTRIBUTING.md/LICENSE、上游 cmake/version.cmake 和 14 个 launch/launch_ROS2 Python 文件；没有命中项目自有 robodog_livox_session 源文件或新增 publisher GTest 源文件。
- flake8 的 308 项只涉及 launch/ 与 launch_ROS2/ 的 14 个上游 launch 文件。lint_cmake 的 10 项只涉及 pinned upstream CMakeLists.txt 的既有空格/控制流风格和 cmake/version.cmake；逐行对照 pin 的原始 CMakeLists.txt，报告行 234/237 对应既有 `if (APR_FOUND)` / `endif (APR_FOUND)`，没有命中新加的 GTest CMake block。
- uncrustify 在第三方 `3rdparty/rapidjson/document.h` 的 SWITCH 解析错误处以 code 70 中止；该全量检查没有完成对后续文件的检查。项目自有 session 源与测试源此前由 overlay 的定向 hygiene 流程运行 ament_uncrustify 检查通过，不能将全量 uncrustify 失败误记为这些文件失败。
- cpplint 的完整日志显示项目自有 session 源与新增测试源无违规报告；但修改过的上游 `src/lddc.cpp`、`src/lddc.h` 存在既有上游告警，并发现新加的 test bridge 单行定义/声明过长，以及 association 实现新增标准库符号未显式 include 的告警。不能将整个 cpplint 失败归为上游基线，也不能批量格式化整个 Driver。
- 已在 overlay 脚本中把新增 `LddcRosPublishTestAccess` bridge 声明/定义改为多行格式，并为 `lddc.cpp` 显式加入 `<memory>`、`<string>`、`<utility>`、`<vector>` 标准库头。脚本修正已提交到 nav（commit `a381f94c082f308b829a4d38e840fc92b19f9e31`）；尚待用户在 verify20 新鲜 workspace 验证 py_compile、五层 overlays、定向 cpplint、Release build、publisher GTest 和完整 CTest。旧 verify19 不应重跑前四层 overlays。
- 下一步：创建全新 verify20 Driver checkout，按既定 pin 和顺序完整执行五个 overlays 与 ROS2 staging；先验证第五 overlay 幂等，再针对 `lddc.cpp/h` 复核剩余 cpplint 仅为上游基线/非新增代码，之后执行 Release build 和定向 GTest。完整 CTest仍可作为 baseline 记录，但不得通过修改/格式化 RapidJSON 或批量改动上游 launch/CMake 文件来追求全绿。
- 安全边界不变：`sample_admission_allowed=false`；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件验证。


## verify20 overlay cpplint follow-up for modified upstream publisher translation unit (2026-12-30 / v0.3.660)

- 继续拆分 verify19 cpplint 报告：`test/test_livox_ros_association_publishers.cpp` 与项目自有 `src/robodog_livox_session/` 文件未出现 cpplint 违规；`src/lddc.cpp` 和 `src/lddc.h` 因 overlay 修改而进入全包 lint 范围，既包含 pinned upstream 原有 include-subdir/header-guard/line-length/comment 风格告警，也包含新增 test bridge 的过长声明/单行定义和新增标准库依赖缺少直接 include 的告警。
- 已修复 overlay 生成的新增 bridge 代码格式：PointCloud2/CustomMsg bridge 声明拆分多行；7 个 bridge 定义拆分为多行函数体。并将 `lddc.cpp` 的 include block 按 own-header、C headers、C++ headers、project headers 分组排序，显式加入新增代码实际使用的 `<memory>`、`<string>`、`<utility>`、`<vector>`。
- 上述改动分两次提交到 nav：`a381f94c082f308b829a4d38e840fc92b19f9e31`（bridge format/direct includes）与 `a78b62b3bcd1976b5e76a57d9399d25fc2beb89a`（include order）。这些是 overlay script 的变更，尚未由 VM py_compile 或 Driver checkout 验证。
- 下一步使用全新 verify20 工作区和 pinned Driver checkout，按 SDK/Driver pin 及五层 overlay 顺序完整执行；第五层 overlay 要运行两次验证幂等性。随后运行 project-owned hygiene、对 lddc.cpp/h 的 cpplint 全量报告进行 baseline diff 归因、Release build、隔离 LD_LIBRARY_PATH 下定向 publisher GTest。完整 CTest 的四项上游 lint baseline 继续记录，不批量格式化上游源码。
- 安全边界不变：`sample_admission_allowed=false`；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件验证。


## Livox ROS association overlay verify20 failure and CMake check-order correction（2026-12-30 / v0.3.661）

- 用户在全新 verify20 工作区 `~/workspace/livox_driver2_m1_ros_assoc_verify20_20261230` 验证固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`。主仓库已快进至 `2508e7f75`；五个 overlay 脚本 `py_compile` 通过，overlay 1–4 均成功，ROS2 staging 成功。
- overlay 5 首次执行与重复执行均失败（分别 `OVERLAY5_FIRST_RC=1`、`OVERLAY5_REPEAT_RC=1`）。根因是脚本先 `require(cmake, ... BUILDING_LIVOX_ASSOCIATION_TEST_BRIDGE=1 ...)`，后执行 `edit(cmake, ... target_compile_definitions ...)`：全新工作树在第一次检查时必然缺少该行；失败后 GTest marker 已写入，重复运行又跳过整个 GTest block 插入，因而仍缺少 compile definition。不是 Driver pin 或前四个 overlay 的失败。
- verify20 已被部分修改（包括 ROS2 staging），不得继续编译或作为干净验证目录；保留作失败证据即可。
- 已在 `nav` 提交修复 `843b490380a7bd5dfdca15fe63fed42949cf7e02`（`Fix ROS association overlay CMake check ordering`）：将 compile-definition 的幂等 `edit()` 移到完整 CMake `require()` 之前，并注释说明先检查后插入造成首轮/重跑失败的原因。此提交仅修正 overlay 脚本顺序，尚无用户 VM 验证证据。
- 下一步：用户快进 `nav` 后，在全新 verify21 clone 重做五个 overlay；重点确认 overlay 5 首次和重复执行均 rc=0、CMake 中 compile definition 与 GTest registration 各恰好一份，再检查 ROS2 staging、cpplint 与 modified `lddc.cpp/.h`，之后才进行 Release build 和 targeted association GTest。不得在 verify20 上继续构建；不进行全量 upstream lint 修复，不修改 RapidJSON。Point-LIO OutputGate 继续 Closed，`sample_admission_allowed=false`，不连接真实设备、不自动 reset/re-arm、不启动 Nav2 motion。


## Livox ROS association overlay verify21 include-order repeat failure and idempotency correction（2026-12-30 / v0.3.662）

- 用户上传的 verify21 完整日志确认：固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`；py_compile、overlay 1–4、overlay5 首次应用均通过（各自 rc=0）。overlay5 已正确注册 bridge compile definition 与 publisher GTest，计数分别为 1；ROS2 staging rc=0。
- overlay5 重复应用失败（rc=1），具体在 `src/lddc.cpp` include-order edit：脚本按首轮 pinned upstream 原始 include block 查找 anchor，但首次运行后 include block 已重排；overlay 后置 uncrustify 又可能规范化 include 布局，导致 repeat 时既找不到旧 anchor，也不满足原始 new-block 字符串比较。此为幂等判断依赖格式化前字节布局的问题，不是编译错误。
- verify21 的普通 `git diff --check` 报告新增行尾 CR 字符。overlay 脚本内部已使用 `core.whitespace=...cr-at-eol` 运行 diff check 并通过，因此这是工作树 CRLF 与默认 Git whitespace 配置的差异；后续验证应使用脚本内置 CRLF-aware 检查，或显式执行 `git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --check`，不要将 CRLF 误判为源代码尾随空格。不得通过无差别 LF 转换制造整文件 diff。
- 已在 nav 提交 `85a2ccffc4b4428088c5af806b747dac00ddc5b8`（`Make ROS association include overlay idempotent`）：include block 首次应用仍使用 pinned source anchor；重复路径改用 overlay marker 加 required standard/project headers 完整性检查，不再依赖 formatter 后的精确 include 排列。该修正尚无用户 VM 验证。
- verify21 保留为部分应用的失败证据，不运行 build/CTest。下一步在全新 verify22 checkout，重做全部五层 overlay；要求 overlay5 首次/重复均 rc=0、bridge definition 与 GTest registration 各唯一一次、overlay 内置 CRLF-aware diff check 通过。随后定向 cpplint 与 Release build，再运行隔离 `LD_LIBRARY_PATH` 的 publisher GTest。不得在 verify21 上继续构建。
- 安全边界不变：`sample_admission_allowed=false`；Point-LIO OutputGate Closed；不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件验证。


## verify22 ROS association publisher GTest pass and multi-topic routing extension（2026-12-30 / v0.3.663）

- 用户在全新 `livox_driver2_m1_ros_assoc_verify22_20261230` 中固定 Driver pin `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，五层 overlay 与 ROS2 staging 已通过；ROS 2 Jazzy Release build 完成，`DRIVER_RELEASE_BUILD_RC=0`。SampleAssociation C++ header/IDL/JSON 及 C/C++/FastRTPS/introspection/Python/Rust 生成产物均已生成/安装。
- 测试程序 `ldd -r` 在隔离的 BUILD/SDK/ROS 路径下返回 0。第一次 GTest 运行未把 verify22 的 isolated install prefix 放入 `LD_LIBRARY_PATH`，虽 FastRTPS C++ typesupport .so 已存在于 build 和 install，运行时仍报无法加载 `liblivox_ros_driver2__rosidl_typesupport_fastrtps_cpp.so`，随后产生次级 `invalid allocator`。将 BUILD、BUILD/livox_ros_driver2、INSTALL/livox_ros_driver2/lib、SDK_PREFIX/lib 与 /opt/ros/jazzy/lib 加入清洁搜索路径后，CTest 1/1 PASS，GTest 的 PointCloud2、CustomMsg、IMU 三个测试均通过。此为运行环境搜索路径修正，不是发布器/allocator 代码缺陷。
- 当前 verify22 的通过范围是 x86_64 VM 上的 ROS2 Jazzy Release build、生成消息/typesupport、动态链接检查及三个 global-topic 合成 publisher-path 测试。未验证 multi-topic、真实 MID-360、无设备 Init/Uninit、设备生命周期、ARM64/Orin 或 Point-LIO consumer。
- 已扩展 `navigation/livox_session_probe/tests/test_livox_ros_association_publishers.cpp`，新增双设备 synthetic test：使用两个 IP-derived SDK handle，分别订阅并检查 per-device lidar、lidar_association、imu、imu_association topic，验证两个设备数据不串流、各自 companion Header 完全一致、association handle/sequence 字段正确。测试不构造 Lds、不调用 SDK Init/Uninit、不需要真实设备。测试源码提交：`0efa33d318c9ec43a8cc680a07bf69d2e7e4efd5`；随后更新 test bridge 以显式传递 device handle：`99977e34c77eaef9cad81491d35e942b3693173b`。
- 已新增第六层 overlay `navigation/livox_session_probe/tools/apply_driver_multi_topic_association_overlay.py`，固定 Driver pin，要求在前五层 overlay 后运行。它新增 handle-explicit ROS2 data/companion publisher getters，使用 queued sample handle 构造 per-device topic，避免为 publisher-path test 构造 Lds；对 publisher-array index 增加边界检查。脚本提交及修正：`37fdbeda617d63254d4272e6563f248d693fe74d`、`d720dc5d49bd361b78d6279baf66d8ca98b8efef`、`fca0db0fd58cd7e2b070d97b725916a93ede1600`。ROS association contract 更新：`dacd20bc60bbe5bbc1fd520a50dcbfd46ec2cf67`。
- **第六层 overlay 尚未由 VM py_compile、首次/重复应用、定向 lint、ROS2 Release build 或 GTest 验证。** 不得把源代码提交或测试源码存在视为 multi-topic 功能通过。下一步使用全新 verify23 exact-pin workspace，按顺序应用原五层 overlay，再应用第六层 overlay；验证第六层首次与重复均 rc=0、handle-explicit declarations/definitions 唯一且 source postconditions 完整、CRLF-aware diff check 通过。然后执行 ROS2 staging、定向 cpplint（区分新增代码与 pinned upstream baseline）、Release build、清洁 LD_LIBRARY_PATH 下 publisher GTest（预期 4 个测试用例），最后按需记录完整 CTest lint baseline。
- multi-topic GTest 通过后，下一阶段再验证 Driver 无设备 Init/Uninit 与 SIGINT clean shutdown；不连接真实 MID-360、不发设备控制命令、不执行真实设备 discovery 控制操作。安全边界不变：`sample_admission_allowed=false`，Point-LIO OutputGate Closed，不自动 reset/re-arm，不启动 Nav2 motion。x86_64 VM 证据不能替代 ARM64/Orin/真实硬件。


## verify24 Driver no-device SIGINT CTest pass and Point-LIO association-consumer audit start（2026-12-30 / v0.3.669）

- 用户在全新 `livox_driver2_m1_ros_assoc_verify24_20261230` 工作区固定 Driver HEAD `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`，overlay 1–7 的 py_compile、首次/重复应用及 postcondition 检查通过；ROS 2 Jazzy Release build 返回 `DRIVER_RELEASE_BUILD_RC=0`，生成 `livox_ros_driver2_node`。CTest discovery 找到 `livox_driver_no_device_sigint_shutdown`；定向 CTest 1/1 PASS，耗时 5.22 秒，`NO_DEVICE_SIGINT_CTEST_RC=0`。
- 此结果证明 x86_64 VM 上真实 Driver ROS2 node 在最小 `lidar_type=0` 无设备配置下能启动、运行 poller、收到 SIGINT 并 clean exit。该模式跳过 SDK Init 与设备发现；不证明 SDK Init/Uninit、真实 discovery、热插拔、MID-360、ARM64/Orin 或硬件时序。没有连接设备、发送控制命令或启动 Nav2 motion。
- Point-LIO 只读审计定位到干净源码 `pointlio_patch0010_clean_20261226/src/point_lio`，HEAD `8c847eb`（Bind live Point-LIO filters to owner-thread facade）。现有 `livox_pcl_cbk()` 在预处理后直接进入 `enqueue_lidar_frame()`；`imu_cbk()` 直接写入 `imu_deque`。当前订阅仅包括 LiDAR data topic（CustomMsg 或 PointCloud2）与 IMU topic，所检索源文件没有发现 association companion subscription/consumer 或 `sample_admission_allowed` 检查。因此，当前源码证据不能证明 Point-LIO 输入受 Driver association contract 保护；缺失/错配 companion 尚无入口层拒绝证据。
- 现有 `OutputGate` 是 owner-thread 输出发布门，初始状态 Closed，并以 mutex 序列化 fault/close/open 与受控发布；它本身不是 ingress admission gate。ROS 输出函数中可见 Cloud、Body Cloud、Map、Odometry/TF、Path 的 gated publication。当前尚未完成全量审计：需要核对 `open_after_quality_gate()` 的实际调用、gate 是否有可达开启路径、`enqueue_lidar_frame()` 和 IMU queue 写入的互斥范围、`sync_packages()` 消费/清队列边界，以及文件保存等非 ROS 输出副作用。
- 本轮 VM 输出在后半部分因命令/粘贴不完整，不能据此声称已完成全部输出通道及 reset/shutdown 审计。下一步只读检查上述符号引用和队列锁；之后再设计 association ingress adapter。不得提前把独立 DDS data/companion publication 当成原子传输；消费者必须以 handle + ingress_sequence 配对，并对 missing/duplicate/mismatch/header inconsistency/timeout fail-closed。
- 安全约束保持：Driver `sample_admission_allowed=false`；Point-LIO OutputGate 初始 Closed，不自动 reset/re-arm；不连接真实 MID-360、不发送设备控制命令、不启动 Nav2 motion。x86_64 VM 证据不替代 ARM64/Orin/真实硬件验证。
