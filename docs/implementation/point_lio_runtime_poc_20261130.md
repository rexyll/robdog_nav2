# Point-LIO Jazzy Runtime POC 实测记录

- 日期：2026-11-30
- 分支：`nav`
- 状态：**隔离 Docker x86_64 / ROS 2 Jazzy 构建与合成输入运行 POC 通过；同进程 Runtime Facade 尚未实现**
- 固定源码：
  - Point-LIO upstream `hku-mars/Point-LIO@97b0042e397ec71c327966abebff9b4b7e2c154a`
  - Intel ROS 2 port `open-edge-platform/edge-ai-suites@decbb06fc1b746b229957b66b92ab972e1f05609`，patches 0001–0003
  - Livox ROS Driver2 `13eb05e4e6dd7a765b934d0c5fd6236676a57b49`
  - Livox SDK2 `f5d9375f84efe2b15bc0a052d3e18482ed13adf4`

## 1. 隔离构建环境

- Docker 容器：`robodog-pointlio-jazzy-build-20261130`，镜像 `ros:jazzy-ros-base`，x86_64。
- 工作区挂载到容器 `/work`，日志挂载到 `/host_logs`；未挂载 docker.sock、用户 home 或主机系统目录。
- Livox SDK2 在 GCC 13 下以 `-O1 -DNDEBUG` 单独构建安装成功；O3 构建曾触发 GCC 13.3 ICE，不能把该失败归类为 OOM。
- Driver2 与 Point-LIO 均在 Jazzy 下构建成功，colcon 汇总为 2 packages finished。安装空间中两个 package prefix 和 `pointlio_mapping` 可执行文件均验证存在。
- 证据：`log28_driver2_pointlio_build_20261130_174419.txt`、`log29_pointlio_install_verify_20261130_174902.txt`。

## 2. MID-360 输入契约和运行前提

- Driver2 MID360 launch 使用 Livox CustomMsg，单话题模式发布 `/livox/lidar` 与 `/livox/imu`，LiDAR frame 为 `livox_frame`。
- Point-LIO MID360 YAML 需显式指定；launch 默认仍指向 Avia YAML。
- CustomMsg 的 header stamp/timebase 为基准时间，point offset_time 为纳秒偏移；Point-LIO 将 offset_time 除以 1e6 转换为内部毫秒。
- Driver2 IMU 原始字段按其源码注释为 gyro rad/s、acc g，并直接映射至 ROS Imu；Point-LIO 当前配置 `acc_norm: 1.0` 后再乘 9.81。真实设备输出单位、轴向与时钟同步仍须实测。
- 固定 Point-LIO 源码中的 `common.time_diff_lidar_to_imu` 在本版本没有接入实际补偿路径；`timediff_imu_wrt_lidar` 和 `time_lag_IMU_wtr_lidar` 保持初始化零值。不得把 YAML 参数当作已生效的时钟标定。
- MID-360 示例 IP 与用户 VM 网段不匹配；没有对示例 IP 启动驱动，没有更改 VM NIC/路由。
- 证据：`log30`–`log36`（具体文件名见仓库 log 目录）。

## 3. 无传感器启动与生命周期缺陷

- Point-LIO 使用指定 MID360 YAML 可启动，ROS graph 能发现 LiDAR/IMU subscriptions 与 Odometry/Cloud/Path publishers；没有真实输入时没有有效估计输出。
- 原始 Intel port 在受控 SIGINT/SIGTERM 退出时出现 Fast DDS/ROS entity teardown 异常或崩溃。域 ID 42 本身未解决问题；UDP-only Fast DDS profile 避免了 SHM 初始化异常，但未解决 teardown。
- GDB 证据将一次 SIGSEGV 定位到 Node destructor / Fast DDS unregister_type；源码审计发现 ROS node、publisher、TF broadcaster 的全局/静态生命周期与 `rclcpp::shutdown()` 次序存在风险。
- 证据：`log37`–`log48`。

## 4. POC 局部补丁（尚未纳入仓库）

隔离容器中的 `/work/src/point_lio/src/laserMapping.cpp` 有两组未提交改动：

1. **Lifecycle/shutdown patch**
   - 将退出标志改为 `volatile std::sig_atomic_t`，信号处理器仅设置退出标志，不在异步 signal handler 中调用 condition_variable。
   - 显式使用 SIGINT/SIGTERM 退出路径。
   - 显式按 executor、subscriptions、TF broadcaster、publishers、executor、node 的顺序释放 ROS 实体，再调用 `rclcpp::shutdown()`。
2. **Path consistency patch**
   - 每次发布 Path 时同步更新外层 header stamp/frame_id。
   - 限制 Path 历史长度为 2000，超出后移除最旧 pose。

- 两组补丁在 Docker 隔离环境中编译成功。
- Lifecycle patch 的 6 次 no-sensor SIGINT/SIGTERM 回归均以 exit code 0 退出；之后合成输入运行中，对指定 Point-LIO node PID 发 SIGTERM 也正常退出。
- Path patch 合成输入运行时检查：Path 104 条消息，路径长度 1–104，header/pose 时间戳差异 0、frame mismatch 0、时间顺序错误 0、路径上限错误 0，发布频率约 10 Hz。
- 一次 Path runtime 测试因终止 launch 父进程而返回 143，后续发现残留 Point-LIO 子进程；之后通过直接对 node PID 发 SIGTERM 的独立测试验证正常退出。不得把 launch 父进程 exit 143 记作 Point-LIO graceful shutdown pass。
- 证据：`log49`、`log50b`、`log51`、`log66`–`log68`。

**重要：** 上述补丁当前只存在于隔离 Docker 工作区，尚未导出成仓库 patch 文件、尚未加入 `scripts/prepare_point_lio_intel_ros2.sh` 的受控补丁链，也没有在 nav 分支提交。不能宣称它们已成为正式项目源码。

## 5. 合成输入运行证据

- 使用合成 IMU（约 200 Hz）与 Livox CustomMsg（约 10 Hz、每帧 512 points）驱动 Point-LIO。
- Point-LIO 完成其固定 100-sample IMU 初始化路径，发布 Odometry、registered cloud 与 Path。
- 输出频率约 10 Hz；Odometry 静止位姿接近零；Cloud 非空。
- Odometry pose/twist covariance 全零是消息默认值，因为固定 Point-LIO 发布代码没有赋值；不是有效的零不确定度估计。
- Path 外层 header 原本没有随消息更新；应用 Path patch 后时间戳/frame 一致。
- 这些合成数据只验证消息接入、执行路径、输出接口和软件生命周期；不能证明真实 MID-360、PTP、LiDAR-IMU 外参、算法精度、收敛或生产质量门通过。
- 证据：`log61`–`log68`。

## 6. 遗留进程收尾

- `log67` 终止 launch 父进程时遗留 PID 13165 的 Point-LIO 子进程。
- `log70` 对该 PID 发送 SIGTERM 后进程进入 Z 状态。
- `log71` 确认没有活跃 Point-LIO 进程；PID 13165 仍为 PPID 1 的僵尸记录。容器 PID 1 是 `sleep infinity`，不会主动 wait/reap。该僵尸不再执行代码，也不持有活跃 ROS 节点。
- 不应为清除该记录重启/删除容器；后续测试启动前检查活跃 Point-LIO 进程即可。

## 7. 当前结论与下一步

已通过：
- 固定来源的隔离 x86_64 / Jazzy build；
- Point-LIO no-sensor startup/ROS graph smoke；
- 合成 IMU + CustomMsg 输入及 Odometry/Cloud/Path 输出；
- Path header consistency；
- 经局部 lifecycle patch 的 SIGINT/SIGTERM graceful shutdown。

未通过/未完成：
- 补丁尚未导出、固化和纳入仓库；
- 同进程 Runtime Facade 尚未实现；
- 两种 ESEKF 模式的完整 x/P/context reset/readback 尚未实现；
- reset callback ordering、middleware old-message fencing、epoch/session generation tests 尚未实现；
- Point-LIO 真实 LiDAR convergence/residual/inlier metrics 尚未暴露/验证；
- 真实 MID-360、PTP/IMU 同步、外参、Orin/JetPack、Lite3 真机定位尚未验证。

**下一步严格按 TaskPlan：**
1. 从隔离容器导出 `laserMapping.cpp` 的 lifecycle + Path diff，核对只涉及预期文件，并计算 patch SHA256；先审阅再将补丁加入仓库固定 patch chain。
2. 将固定 Point-LIO source 的 estimator loop、ROS ingress、publishers 和 process entry 分层拆分为可测试内部运行单元；显式使用 SingleThreadedExecutor，并用测试锁定 callback→processing 的串行顺序。
3. 在同进程 facade 中实现 reset barrier、24D/30D x+P+context 完整清理/readback、old queued message fencing 和阶段故障注入；始终关闭输出。
4. 只有真实采集/仪器化证据到位后，才扩展 typed initialization gate；不将合成输入的通过结果当作生产初始化质量证据。
5. 在真实传感器与设备条件具备之前，不开放可信 Odometry covariance、TF 或 Nav2 定位输入。

