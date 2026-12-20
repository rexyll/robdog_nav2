# Nav2 端到端输入链与运动接口审查

- 审查基线：`nav` @ `e8cec3b0ce327ff4ba07de36a9a7c6857ca13ef0`
- 日期：2026-12-20
- 类型：仓库静态代码/设计文档审查；不是 VM 运行时图验证或硬件验证
- 唯一进度台账：[TaskPlan.md](../../TaskPlan.md)

## 1. 结论

当前仓库已具备可构建、可测试的 Nav2 Mock 软件骨架，以及 Action Gateway、Command Coordinator、速度仲裁、Velocity Smoother、Collision Monitor 和故障注入测试。用户 VM 已在上述基线前一提交验证 `robodog_bringup` 完整 CTest 19/19 通过。

真实导航输入链与运动执行链仍未闭合。Mock Bringup 使用合成底盘/扫描数据、静态 `map -> odom`，并明确关闭模拟器运动；Lite3 bridge 现阶段只有合成状态发布与只读遥测监测。当前没有证据表明工程已连接真实 MID-360、See3CAM 双目、ZED-F9P、真实 Lite3 里程计或经厂商批准的运动命令接口。

因此，包级 CTest 通过只证明当前软件测试路径通过，不能解释为真实机器人已具备安全导航条件。

## 2. 现有软件链路

| 子系统 | 当前代码/配置行为 | 证据边界 |
|---|---|---|
| 机器人描述 | Mock Bringup include `robodog_description/description.launch.py` | 项目 URDF/TF 骨架；不代表实物安装外参已校准 |
| 局部底盘状态 | Mock Bringup 启动 `mock_navigation_simulator.py` | 合成 odometry/TF；不是 Lite3 estimator |
| 全局定位 TF | Mock Bringup 启动静态 `map -> odom` publisher | 只适用于静态 Mock map；不是 SLAM、GNSS 或 global EKF |
| 避障观测 | Mock simulator 发布合成 `LaserScan`；Nav2 costmap 与 Collision Monitor 消费 scan | 不是 MID-360 Driver 2 实测数据或经标定的点云链 |
| Nav2 规划/控制 | 自定义 Launch 组织 controller、planner、behavior、BT Navigator、smoother、Collision Monitor、docking server | 组件/话题接线由软件测试覆盖；不证明传感器质量 |
| 任务与权限 | Action Gateway、Command Coordinator、Arbiter 仲裁 NAV/DOCK | VM 集成测试覆盖权限与速度选择；不等于硬件执行器已接入 |
| 最终速度输出 | Arbiter -> Velocity Smoother -> Collision Monitor -> 项目 `/cmd_vel` | Mock Bringup 未连接经厂商批准、经过安全验证的 Lite3 motion sink |
| Lite3 状态接口 | `robodog_lite3_bridge` 提供 synthetic state publisher、只读 freshness monitor 和 telemetry contract helper | 不连接 vendor SDK/DRDDS，不发布运动命令 |
| 相机/RTK | 已有选型与标定/时间同步设计 | Mock Bringup 未启动 See3CAM、ZED-F9P 驱动，也未完成视觉/RTK 融合 |

## 3. 定位与传感器输入缺口

### 3.1 `odom -> base_link`

Nav2 需要连续、可信的局部状态与本体变换。Mock 中该变换来自合成 simulator。生产来源必须择一并用实测数据验证：

1. **厂商腿式 odometry**：先确认当前 Lite3 Venture 固件/SDK 是否提供正式 base pose/velocity、frame、source timestamp、covariance 和质量字段。Legacy Lite3_ROS 的 `/leg_odom2` 不能推定为当前 sdk_deploy 固件必然提供。
2. **Point-LIO 备用路线**：若没有可用厂商 odometry，使用 MID-360 CustomMsg（保留逐点时间）和其内置 IMU；完成时间同步、IMU-LiDAR 外参、输出 frame/covariance 和 POC 评估后，才考虑发布生产 `odom -> base_link`。
3. **Stereo VIO 后备路线**：两台普通 See3CAM 相机需完成左右目内外参、同步、camera-to-IMU 时间关系和 ARM64 运行验证；不得将普通 2D 相机当作 RGB-D。

当前 Point-LIO Jazzy 工作仍是独立 POC/工程化工作，尚无 Jetson AGX Orin + 真实 MID-360 实机准入证据。

### 3.2 `map -> odom`

Mock 使用静态零变换，仅为固定测试地图建立参考坐标。生产系统需要明确全局参考来源与连续性：经确认的地图定位/SLAM 对齐，或经验证的 RTK + local odometry 全局融合（frame、datum、时间与 covariance 均核验后再引入 global EKF）。

ZED-F9P 单天线位置数据不能被当作静止航向；RTK 也不是近距离障碍观测。不能把 Mock 静态 TF 直接带入生产 bringup。

### 3.3 障碍观测

Mock 的 `/scan` 是合成 LaserScan。生产 MID-360 输入需要完成：

- Driver/SDK/固件版本固定与实际话题/消息类型核对；
- Livox CustomMsg 每点 `offset_time` 与 IMU 时间戳语义核验；
- `lidar_link`、`imu_link` 与 `base_link` 外参标定；
- 点云预处理/地面处理/动态障碍策略与 costmap observation source 的消息类型接线；
- 输入 stale、frame 错误、时间跳变或驱动退出时的停止行为验证。

不能仅凭当前 LaserScan 仿真测试证明 PointCloud2/CustomMsg 的实际避障效果。

## 4. Lite3 命令边界

当前 Lite3 资料区分 Legacy Lite3_ROS（Foxy）和 Current sdk_deploy（DRDDS）两套不同接口：

- Current SDK 的 `/JOINTS_CMD` 是低层关节命令，不是 Nav2 `geometry_msgs/Twist`。
- `/rl_deploy/cmd_vel` 受策略 `command_state` 约束；不得将 Nav2 `/cmd_vel` 直接 remap 到该话题。
- Foxy motion host 与 Jazzy Nav2 host 不假设 DDS 原生互通；版本化非 DDS telemetry gateway 仍是 Proposed 设计。
- 当前 Lite3 gateway 协议不实现运动命令平面。运动输出必须等厂商确认 SDK mode、command state、E-stop、底层 watchdog、限幅和停止路径后单独设计。
- 物理急停和独立底层 watchdog 不能由 ROS 诊断节点或 Nav2 软件状态替代。

## 5. 分阶段 Gate

| Gate | 需要关闭的证据 | 未关闭前的限制 |
|---|---|---|
| A. 本体/厂商接口 | 型号、固件、SDK、motion host/AGX 拓扑、正式 odometry 与运动接口的书面确认 | 不接真实 motion command |
| B. 局部定位 | 可信 odometry 来源、frame、source clock、covariance、连续性、足滑/冲击场景评测 | 不将模拟 odom 标记为生产定位 |
| C. LiDAR 感知 | MID-360 实际驱动、逐点时间、IMU 同步、外参和 costmap 数据链验证 | 不把合成 scan 测试当作真实避障验证 |
| D. 全局定位 | RTK datum、天线位置/杆臂、坐标系、航向来源、时间同步与 map alignment 验证 | 不发布未经验证的生产 `map -> odom` |
| E. Stereo VIO | 相机内外参、双目同步、camera-IMU offset、弱纹理/弱光/运动模糊评测 | 不依赖未标定图像做定位 |
| F. 运动执行 | 厂商批准的命令通道、模式握手、command lease/expiry、限幅、watchdog、E-stop 和停止路径台架测试 | Nav2 运动命令保持禁用 |

## 6. 只读 Navigation Input Contract Monitor

新增 `navigation_input_monitor.py` 与纯逻辑模块 `navigation_input_contract_core.py`。监测内容：

- `nav_msgs/Odometry`：接收新鲜度、`header.frame_id`、`child_frame_id`、时间戳、有限数值、姿态四元数和 6×6 covariance 的结构/正半定性；
- `sensor_msgs/LaserScan`：接收新鲜度、frame、扫描参数、ranges 与 intensities 长度，以及 NaN/负无穷值；正无穷按 LaserScan no-return 语义允许；
- TF：检查 `map -> odom` 可查询与未来时间戳；`odom -> base_link` 额外检查动态 TF age。参数 `map_to_odom_max_age_sec=0` 表示该边只检查可查询/非未来，供 Mock 静态 map transform 使用；生产动态全局定位必须设置正的年龄门限；
- 发布 `diagnostic_msgs/DiagnosticArray`，状态包括 NOT_RECEIVED/FRESH/STALE/INVALID。

该 monitor 只提供可观测性，不发布 TF、不修改输入数据、不发布 `cmd_vel`、不自动开放 motion gate。其诊断通过不代表真实传感器可信度或真机安全认证。

## 7. 审查来源

- `src/robodog_bringup/launch/nav2_mock_bringup.launch.py`
- `src/robodog_bringup/launch/navigation_launch_robodog.py`
- `src/robodog_bringup/scripts/mock_navigation_simulator.py`
- `config/nav2/nav2_mock_params.yaml`
- `src/robodog_lite3_bridge/robodog_lite3_bridge/mock_state_publisher.py`
- `src/robodog_lite3_bridge/robodog_lite3_bridge/topic_contract_monitor.py`
- `src/robodog_lite3_bridge/robodog_lite3_bridge/telemetry_contract.py`
- `docs/implementation/lite3_bridge_interface.md`
- `docs/implementation/lite3_gateway_protocol.md`
- `docs/implementation/odometry_fallback_strategy.md`

本审查为静态代码/文档梳理。本轮没有新执行 VM、硬件或实时导航测试。
