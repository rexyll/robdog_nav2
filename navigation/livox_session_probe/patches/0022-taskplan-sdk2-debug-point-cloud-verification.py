#!/usr/bin/env python3
"""Prepend the verified SDK2 0017-0021 result to TaskPlan.md without rewriting its history."""

from pathlib import Path
import sys

HEADER = "## SDK2 Pack output bounds and Detection fail-closed patch 0015 / ACK test contract patch 0016 ASan/UBSan verification（2027-01-02 / v0.3.690）"
SECTION_MARKER = "## SDK2 DebugPointCloud lifecycle/file I/O recovery patches 0017–0021 ASan/UBSan verification（2027-01-02 / v0.3.691）"
BACKUP_NAME = "TaskPlan.md.v0.3.691.bak"

SECTION = """## SDK2 DebugPointCloud lifecycle/file I/O recovery patches 0017–0021 ASan/UBSan verification（2027-01-02 / v0.3.691）

- canonical SDK 工作区：`~/workspace/livox_sdk2_init_rollback_verify2_20261228/Livox-SDK2`；固定 SDK HEAD：`f5d9375f84efe2b15bc0a052d3e18482ed13adf4`。主仓库 nav 分支新增并应用补丁脚本：0020 commit `b16c2652c5cf0308a027527f3dfbf060fa950985`，0021 commit `39b0c43c9569810abee32737b344cefa7ae183f3`。0017–0021 均已在 canonical SDK 工作区应用；各补丁均采用独立备份，不覆盖既有备份。
- 0017 为 DebugPointCloudManager/Handler 增加生命周期同步与明确 Shutdown/Stop；Manager 保护设备/handler/path 状态，停止 handler 时避免持有 manager 锁等待线程；Handler 管理自有 worker thread，Stop 通知并 join，Enable 可幂等启停；SDK init rollback 和正常 Uninit 均调用 DebugPointCloudManager::Shutdown()。
- 0018 修复文件 I/O 失败恢复：新增 CloseFile() 统一关闭并清理 file handle/size/name；文件打开失败、header/data 写入或 flush 失败时 fail-closed、清理队列并关闭文件；达到文件大小限制时停止并关闭；写入前检查剩余容量，避免越界跨过最大文件大小。测试通过 Linux `/proc/1` 触发不可创建文件的路径，验证失败停止 StoreData admission，并允许显式重试后再次 fail-closed。
- 0019 修复生命周期测试的可变缓冲区类型；0020 在测试 main 中显式 InitLogger()/UninitLogger()。此前 ASan 报错定位为测试 harness 未初始化全局 logger，而不是生产 file_handle_ 空指针；0020 后单项生命周期测试通过。0021 将 race-test serial 格式从 `%03lu`/unsigned long 改为 `%03u`/unsigned int，消除 `-Wformat-truncation` 编译警告，不改变当前 0–7 序列号内容。
- 0020/0021 脚本均固定 SDK HEAD，并在写入前检查目标锚点及备份是否已存在；0020 独立备份为 `debug_point_cloud_lifecycle_test.cpp.0020_debug_point_cloud_test_logger_init.bak`；0021 独立备份为 `debug_point_cloud_lifecycle_test.cpp.0021_debug_point_cloud_test_serial_format.bak`。0019 原备份 SHA256 为 `7fab41e87e084fae3fb22fe54617568eb12a15b3c7d4fda533d49ab5a7c9ef1c`，用户核验仍与当前文件不同。SDK 全部 dirty/untracked 修改、build/log 目录及历史备份均保留。
- isolated Debug ASan/UBSan build：`build-0012-isolated-asan-ubsan`。0020 应用后生命周期测试目标构建成功，focused CTest 1/1 PASS；生命周期测试 `--repeat until-fail:20` 为 20/20 PASS；当时完整 CTest 10/10 PASS。0021 应用后目标重新构建成功且上述格式警告消失；生命周期测试再次 `--repeat until-fail:20`，20/20 PASS；最终完整 CTest 10/10 PASS、0 failures（`FULL_CTEST_RC=0`）。
- 0021 后 `git diff --check` 返回 0。最终测试源 `sdk_core/tests/debug_point_cloud_lifecycle_test.cpp` SHA256：`9a965485f6419508b3a07393d1c986e74f739d60306291621d4ecc1ab5f90c10`。用户输出中的 SDK tracked diff 对该测试文件没有显示内容，因为该测试源位于 untracked `sdk_core/tests/`；这不影响其已实际编译并由 CTest 执行的证据。
- 结论范围：当前 x86_64 Ubuntu VM 的 isolated ASan/UBSan 配置下，DebugPointCloud 生命周期、Stop/Enable、Manager 并发访问、文件打开失败/重试 fail-closed 测试通过；0021 后 SDK 全部 10 项 CTest 通过。没有 ASan/UBSan 报错；测试目标编译警告已消除。该证据不代表 TSAN、ARM64/Jetson Orin、真实 MID-360、真实磁盘故障/设备时序、长期运行或 Nav2 E2E 已验证。
- 保留 canonical SDK 全部 dirty/untracked 文件、所有历史及本轮独立备份和构建/日志目录；不执行 `git reset`/`git clean`，不覆盖或删除任何备份。无真实 MID-360 连接、无设备控制命令、无 Nav2 motion。下一步先基于当前完整测试证据进行源码审计与下一项测试设计，不为增加重复次数而无目的地重跑。

""";

def main():
    if len(sys.argv) != 2:
        print("usage: {} <robdog_nav2-directory>".format(sys.argv[0]), file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).expanduser().resolve()
    target = repo / "TaskPlan.md"
    if not target.is_file():
        print("TASKPLAN_NOT_FOUND: {}".format(target), file=sys.stderr)
        return 2
    raw = target.read_bytes()
    text = raw.decode("utf-8")
    if not text.startswith(HEADER):
        print("TASKPLAN_VERSION_ANCHOR_MISMATCH", file=sys.stderr)
        return 2
    if SECTION_MARKER in text:
        print("SECTION_ALREADY_PRESENT", file=sys.stderr)
        return 2
    backup = target.with_name(BACKUP_NAME)
    if backup.exists():
        print("BACKUP_ALREADY_EXISTS: {}".format(backup), file=sys.stderr)
        return 2

    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    section_bytes = SECTION.replace("\n", newline.decode("ascii")).encode("utf-8")
    backup.write_bytes(raw)
    target.write_bytes(section_bytes + raw)
    if not target.read_bytes().startswith(section_bytes):
        print("POST_WRITE_VALIDATION_FAILED", file=sys.stderr)
        return 3
    print("TASKPLAN_SECTION_0691_APPLIED")
    print("UPDATED TaskPlan.md")
    print("BACKUP {}".format(BACKUP_NAME))
    return 0


if __name__ == "__main__":
    sys.exit(main())
