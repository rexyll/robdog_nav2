# 定位与感知传感器输入契约矩阵（工作基线）

- 日期：2026-11-29
- 状态：Working Draft；不是硬件验收或接口冻结
- 唯一进度台账：[TaskPlan.md](../../TaskPlan.md)
- 适用分支：`nav`
- 原则：未采购/未实测的硬件接口均标记为待确认；synthetic/mock 数据不得进入真实定位链；未知时间域、frame、单位或协方差时 fail closed。

## 1. 契约字段

每个输入至少必须携带或能由可信 adapter 明确提供：

1. 来源身份：设备型号/序列号或逻辑源 ID、固件/驱动版本、连接代次、进程 session。
2. 测量语义：物理量、坐标约定、单位、参考点（sensor origin / antenna phase center / base origin）。
3. 时间：measurement timestamp、clock ID/time scale、host monotonic receive timestamp、同步状态、数据年龄、乱序/重复检测。
4. 坐标：`frame_id`、必要的 `child_frame_id`、外参版本、TF 可用性和 authority。
5. 不确定度：协方差类型/单位/坐标系、是否包含交叉项、来源估计器是否已融合其他传感器。
6. 质量：设备状态、有效标志、饱和/遮挡/退化、丢包/序号间隙、创新量/跳变和恢复状态。
7. 生命周期：启动/停止、热插拔、重连、时钟重置、session 切换和故障锁存策略。
8. 证据：源码/规范、单测、VM、仿真/回放、目标平台台架、真机封闭场地等级。

## 2. 当前输入契约矩阵

| 输入 | 预期测量与用途 | 目标 ROS 表达（候选） | 时间与 frame 必须满足 | 协方差/质量要求 | 当前证据与状态 |
|---|---|---|---|---|---|
| Lite3 base/leg odometry | 本体连续 pose/twist；优先作为局部运动估计来源 | `nav_msgs/Odometry` | 明确 source clock、采样时间；`header.frame_id` 与 `child_frame_id`；确认输出参考点是否为 base_link | pose/twist covariance 真实且有估计语义；查明内部是否已融合 IMU、足端接触/滑移 | 当前仓库只有 mock topic publisher、只读 freshness monitor 和 transport-agnostic telemetry envelope；没有已确认的厂商 SDK gateway/真实 legged odom。厂商接口/固件/时间/协方差待书面确认 |
| Lite3 IMU | 高频角速度、线加速度；姿态仅在来源可信时使用 | `sensor_msgs/Imu` | 原始轴向、ENU/NED、单位、frame、采样时刻/clock ID、bias 与同步必须确认 | orientation covariance[0] = -1 表示 orientation unavailable；不能将未知姿态伪装为有效；噪声/偏置需标定 | mock IMU 明确 orientation unavailable 且 covariance 置大；无真实 IMU 输入证据；厂商 IMU 与 MID-360 IMU 的融合关系待确认 |
| Lite3 joint/contact | 关节状态、足端接触/滑移和步态阶段；为四足状态估计提供辅助观测 | `sensor_msgs/JointState` + 待定义 contact/status interface | 关节名/顺序、单位、时间戳、frame/足端定义、每条腿标识需来自厂商规范 | 关节位置/速度有效性、接触置信度、滑移质量、缺失关节处理 | mock JointState 故意为空，不猜测关节名/位置；telemetry envelope 只验证元数据，不解释 vendor payload；真实接口待确认 |
| MID-360 LiDAR | 几何定位（Point-LIO）与三维障碍感知（costmap） | LIO 输入优先 Livox CustomMsg；感知可另用 PointCloud2 | 逐点 offset_time、header/timebase、clock ID、IMU-LiDAR 同步；`lidar_link` 外参；deskew 使用测量时刻 TF | 点有效率、丢包、range/intensity、时间单调性、外参和点云畸变指标 | POC 固定来源/补丁/CI 文档存在；当前 VM 未安装 point_lio，默认 POC workspace 不存在；无 MID-360 实物/bag/PTP 证据。不得使用示例外参作为本机参数 |
| MID-360 内置 IMU | 与 LiDAR 同步的 LIO 惯性输入；第一轮 Point-LIO POC 优先同设备 IMU | `sensor_msgs/Imu`（由驱动输出） | 必须证明与 LiDAR timebase 可比较；采样率、clock source、单位、轴向、延迟/offset | 噪声密度、random walk、饱和范围和协方差需来自设备资料/实测 | 驱动/算法配置参考存在；无实物和真实同步测量；不得与 Lite3 IMU 未经分析直接混合 |
| 双目左/右 RGB | 立体深度、视觉里程计候选和语义感知 | `sensor_msgs/Image` + `CameraInfo`；后续 disparity/PointCloud2 | 硬件同步或量化时间差；左右内参/畸变/外参、optical frame、曝光/rolling/global shutter | disparity confidence、无效深度掩码、深度随距离误差、低纹理/玻璃/反光/弱光退化 | 两台 See3CAM 型号为技术预选、无镜头且未采购；镜头、基线、同步、标定和 ROS driver 均未确认 |
| ZED-F9P GNSS | 全局位置约束/地理航点；不用于近距离避障 | 内部先使用 `GnssObservation` + `GnssQualityStatus`；未来通过 Gate 后转换 `NavSatFix` | GPST source timestamp 与 clock ID；host monotonic receive；GPS week+iTOW；UTC 映射、host sync、天线相位中心 frame/lever arm | RTK Fixed 状态、协方差合法性、固定解连续样本、位置跳变、数据年龄；Float/Single/unknown 不得沿用 Fixed 精度 | ROS 节点和消息已安装/源码存在；VM ROS graph 空；没有 F9P 设备数据；quality joiner 已有但 NavSatFix/EKF handoff 未实现；trusted leap allowlist 空，保持 fail-closed |
| 主机时钟证据 | 证明 host SystemTime 与 UTC 的同步状态，支撑 GNSS UTC stamp policy | `HostTimeSyncStatus` | CLOCK_MONOTONIC、boot ID、sequence、source ID、offset/uncertainty、freshness | source ID 必须来自部署 allowlist；未知/未同步/故障/过期全部拒绝 | ROS 消息与只读监测节点存在；不能证明 PHC/PTP/chrony 实机已验证；当前 allowlist/Gate 仍关闭 |

## 3. 估计器与 TF ownership

### 3.1 局部状态（候选架构，不是已批准实现）

- 局部估计目标输出：连续 `odom → base_link`。
- 第一输入优先级：厂商明确支持且经验证的 legged odometry/body velocity + 经语义核实的 IMU/接触状态。
- 若厂商无可信 odometry：独立评估 Point-LIO + MID-360 内置 IMU；本机 POC workspace 尚不存在，不能视为已准备好。
- `robot_localization` 只能融合其输入契约实际满足的状态量；不负责四足足端接触、滑移识别或步态/落足规划。
- 若厂商 odometry 已融合 Lite3 IMU，不得将同一 IMU 的高度相关派生信息按独立测量重复融合。
- Point-LIO 当前输出 covariance/twist 的完整性问题必须先解决；不得将缺失协方差补成看似精确的数值。

### 3.2 全局位置（候选架构，不是已批准实现）

- RTK 经质量、时间、UTC/GPST、坐标和天线杆臂 Gate 后，投影到局部 Cartesian frame。
- 全局定位负责 `map → odom`，局部状态估计负责 `odom → base_link`。
- 单天线 GNSS 不提供静止可靠 yaw；heading 必须来自经过标定的 IMU/其他可信来源。
- map→odom 的 global EKF、SLAM、AMCL 等 authority 必须由定位仲裁明确唯一化。

### 3.3 TF authority 规则

| TF edge | 唯一 owner（目标） | 约束 |
|---|---|---|
| `map → odom` | global localization authority（待选定） | GNSS/SLAM/地图定位不能无协调地同时发布 |
| `odom → base_link` | local state estimator | 只允许一个实时发布者 |
| `base_link → sensor_link` | URDF + robot_state_publisher 或单一静态 TF owner | 实测外参与 URDF 一致；不得重复静态发布 |
| `lidar_link ↔ imu_link` | URDF/标定产物 | Point-LIO 配置必须与 TF 同源同版本 |
| `base_link → gnss_antenna_link` | URDF/标定产物 | 天线相位中心杆臂须进入 GNSS 投影/定位计算且不可重复补偿 |

Mock TF 仅用于隔离的软件链路测试。切换到真实 estimator 时必须关闭同一 child frame 的 mock broadcaster。

## 4. 时间与质量 Gate（所有来源通用）

- 不混用 ROS Time、SystemTime、CLOCK_MONOTONIC、设备计数器、GPST/UTC，除非有明确可审计映射。
- measurement time 与 receive time 分开保存；receive time 只用于传输新鲜度，不代替测量时间。
- 重启/热插拔/设备时钟回退必须通过 session/connection generation 或 boot ID fence。
- 乱序、重复、过期、时钟未知、frame 未知、单位未知、协方差未知或损坏的数据不得进入状态估计。
- 所有协方差必须说明变量顺序、单位、frame、是否含交叉项和来源；禁止用任意小值掩盖未知。
- 传感器降级时显式降低融合权限/限速/停车，不通过保留最后一条数据伪装实时状态。

## 5. 验收等级与证据

| 等级 | 证据 | 允许的结论 |
|---|---|---|
| L0 | 文档、接口定义、固定版本源码审计 | 契约定义或源码能力存在 |
| L1 | 单元/集成测试 | 对测试输入的逻辑行为符合预期 |
| L2 | Ubuntu 24.04 + ROS Jazzy VM build/runtime | x86_64 VM 软件行为 |
| L3 | Gazebo/rosbag 回放和独立真值指标 | 指定仿真/数据集场景表现 |
| L4 | Jetson Orin + 真实传感器台架 | 指定设备/安装/时钟环境的接口与性能 |
| L5 | Lite3 真机封闭场地 | 指定步态、地面、速度、负载和环境范围内的实测表现 |

当前 GNSS 节点安装/接口发现属于 L2 软件安装可见性，不是节点运行或设备链路验收。Point-LIO 的 CI 构建证据不等于当前 VM 已安装或 L4 通过。

## 6. 待关闭事项（进入真实定位链前）

1. 厂商书面确认 Lite3 当前固件的 base odometry、IMU、joint、contact/slip、timestamp、clock、frame、units、covariance 和内部融合关系。
2. MID-360 数据手册/驱动版本锁定、PTP/timebase/逐点时间、IMU-LiDAR offset、安装外参和动态 deskew 实测。
3. 双目镜头选型、基线、硬件同步能力、内外参标定和目标场景深度误差预算。
4. F9P 固件/USB/RTCM 来源、GPST/UTC/leap source、天线相位中心和 lever arm、RTK 质量门限实测。
5. 根据可信输入选择 local estimator；明确是否需要 robot_localization，避免重复融合同源估计量。
6. 对每条 TF edge 建立唯一 owner、启动顺序、生命周期和故障转移测试。
7. 真实数据的 bag schema、真值来源、APE/RPE、延迟/丢包/恢复测试和安全停止 Gate。

在以上 Gate 关闭前，Nav2 运动控制链不得使用未验证传感器状态驱动真机。
