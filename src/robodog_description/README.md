# robodog_description

当前包提供一个**非物理、硬件无关**的 URDF/Xacro 根模型，供 ROS 2 description 加载与 bringup 接线验证。

## 当前模型边界

- 只有一个根 link：`base_link`。
- 不包含 Lite3 尺寸、质量/惯量、碰撞几何、关节、足端、传感器 link 或外参。
- 不发布 `map -> odom`、`odom -> base_link` 等定位 TF。
- 不可用于 Gazebo 动力学、碰撞/footprint 参数推导、Nav2 clearance 评估或真机控制。
- 传感器安装位置和姿态必须在设备 SKU、支架设计和实测标定确认后添加；禁止用零值/identity 外参冒充测量结果。

## 启动

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch robodog_description description.launch.py use_sim_time:=false
```

预期：`robot_state_publisher` 成功加载 `robot_description`。由于模型只有一个根 link、没有 joint，当前阶段不应期待它发布动态 TF 边；此步骤只验证模型解析和节点启动。

## 后续扩展 Gate

1. 锁定最终本体 SKU / 结构版本并取得可信 URDF 或尺寸图。
2. 核实 base frame 约定、关节名称/顺序/单位/方向和运动学树。
3. 取得 MID-360、双目、IMU、GNSS 天线的实际安装位姿与标定版本。
4. 将真实模型与 mock fixture 分离，建立独立仿真模型和实机模型。
5. 对 URDF/Xacro、TF 唯一发布者、frame 命名和传感器外参增加自动化测试。
