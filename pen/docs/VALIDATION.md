# 验证记录

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

只写实际观察到的东西。没做过的明确标 **未验证**。

## 1. 环境

| 项 | 值 |
| --- | --- |
| 设备 | 小米平板 5 `nabu`（SM8150-AC，设备序列号已隐去） |
| 内核 | `4.14.180-perf #21 SMP PREEMPT Sat Nov 28 16:25:11 UTC 2026` |
| 取证 | 2026-11-30，`adb shell`（root）只读执行 |
| 镜像 | 基线 `out/boot-k50.img` = `f1275757836bbc2b9edb64d388673cf015f6c4b7cfe88ec2a22d8b0a63885dae` |

## 2. v1 实测结果：补丁生效了，但补错了块

v1 镜像 `76b8b1f7…3bbee`（基于同一基线，从 `out/boot-k50.img` 产出）已由用户刷入 `boot_a`，结果：

| 观察 | 结果 |
| --- | --- |
| 刷写 / 开机 | 正常 |
| `_pen` 固件刷写 | 成功：`filename is novatek_nt36523_k82_fw01_pen.bin` → `Update firmware success! <153130 us>` |
| `/proc/nvt_fw_version` | 仍为 `fw_ver=53`（0x35） |
| `getevent` 900 秒抓包（17183 行） | `BTN_STYLUS` 0 次、`BTN_STYLUS2` 0 次；只有 `BTN_DIGI` 56、`BTN_TOUCH` 82 |
| 内核 dmesg | 无按钮相关日志 |

**原因（已定位）**：v1 补的是内核镜像 `0x01A44F00` 处那块，
它对应 `novatek_nt36523_k82_fw01.bin`（fw_ver **0x19**）；
而驱动实际请求并刷入的是 `novatek_nt36523_k82_fw01_pen.bin`（fw_ver **0x35**，位于 `0x01B04F00`），
所以控制器里跑的仍是未打补丁的固件。`fw_ver` 一直是 53 正好印证了这一点。

判定依据（可复核）见 [FORENSICS.md 第 10 节](FORENSICS.md)：
`grep '_fw_novatek' /proc/kallsyms` 的**文件顺序**即数据块地址顺序
（`kptr_restrict=2` 清零地址但保留排序），8 个 `_bin` 符号的顺序是
`ts_fw, ts_mp, fw01, mp01, fw02, mp02, fw01_pen, mp01_pen`。

## 3. v2 离线验证（已做）

对正确的块 `novatek_nt36523_k82_fw01_pen.bin`（`0x01B04F00`，fw_ver 0x35）打补丁：

```
窗口 0x15B70: 84001003004c00010041 -> 020100201003004c9208
输入 SHA-256: 8b845514621ebfd95759a0919f3aa3d825314abb478a7cad1c3fb4c6872b70b5
输出 SHA-256: e2e6b55d0ea64b08e428beabdb4beebc78add91a9765328f159b699b0f5bfdf8
变化字节: 25（9 指令 + 16 CRC）
```

补丁前后两个级联头与两段 CRC 全部通过：

```
[before] hdr@0x000 header_crc=cc25a954 ok=True | sec0(0x200,109183)=232d505d ok=True | sec1(0x22000,49551)=341518a9 ok=True
[before] hdr@0x100 header_crc=f66dc9f8 ok=True | sec0(0x200,109183)=232d505d ok=True | sec1(0x22000,49551)=341518a9 ok=True
[after]  hdr@0x000 header_crc=3790701b ok=True | sec0(0x200,109183)=dadbe7e4 ok=True | sec1(0x22000,49551)=341518a9 ok=True
[after]  hdr@0x100 header_crc=0dd810b7 ok=True | sec0(0x200,109183)=dadbe7e4 ok=True | sec1(0x22000,49551)=341518a9 ok=True
```

### 3.1 CRC 实现的交叉校验

同一套 CRC 代码作用在 josb25 验证过的 v0x19 构建上，得到
`ILM=c9ed43fe`、头 CRC `a96528b0` / `8b135f00`，
与其 `docs/repair.md` 里“Patched”一列的四个值**逐项一致**，
输出哈希也等于其公布的 `85106694…4d8`。→ 本仓库的 CRC 实现与该已验证实现等价。

### 3.2 指令窗口的同源性

v25 与 v0x35 两份镜像在窗口两侧的字节一致率：

| 范围 | 一致率 |
| --- | --- |
| ±16 字节 | 99% |
| ±64 字节 | 97% |
| ±128 字节 | 97% |
| ±256 字节 | 82% |
| ±1024 字节 | 59% |
| 全文件 | 46% |

窗口本身（`84 00 10 03 00 4c 00 01 00 41`）逐字节相同，
即 `movi55 r0,0 / sbi r0,[r6+0x4c] / lbi r0,[r2+0x41]` 三条指令的寄存器与偏移都一致，
这是“同一格式化函数、可直接移植”的主要依据。

### 3.3 产出的镜像

| 镜像 | 改动的块 | 变化字节 | SHA-256 |
| --- | --- | --- | --- |
| `boot-pen-v2.img` | 只改 `_fw01_pen`（v0x35） | 25 | `b7aa91de0bab2831a86e567de33f19067778c9eab6f2f70559a0aa13acd464df` |
| `boot-pen-v2-all.img` | `_fw01`（v0x19）+ `_fw01_pen`（v0x35） | 50 | `c98f0a2f6c73abf5aef23a8ba05c242b3d3ca6af8974f7972db79fa0afdbe47d` |
| 基线（回滚用） | — | — | `f1275757836bbc2b9edb64d388673cf015f6c4b7cfe88ec2a22d8b0a63885dae` |

两个镜像都由 `scripts/patch_boot.py` 从基线产出，脚本断言变化字节全部落在固件块内。

## 4. 真机验证步骤

验证结果见第 5 节；本节记录可复现的操作步骤。

```sh
fastboot flash boot boot-pen-v2.img      # 或 boot-pen-v2-all.img
adb push scripts/verify_pen.sh /data/local/tmp/
adb shell sh /data/local/tmp/verify_pen.sh 20
```

**需要用户做的动作**（脚本等 20 秒）：

1. 笔尖悬停在屏上方 5 mm 内（保证 `ABS_DISTANCE` 有值）；
2. 画一小段（确认笔本身在报 `ABS_X/ABS_Y`）；
3. 按靠前的侧键，松开；再按靠后的侧键，松开；
4. 各再来一次，凑够 4 次按下/抬起。

**要看到的输出**：

```
BTN_STYLUS  行数: 4
BTN_STYLUS2 行数: 4
结果: 侧键已上报（固件路线生效）
```

### 4.1 v2 仍不生效时的排查顺序

1. **`/proc/nvt_fw_version` 有没有变？** 仍是 0x35 属正常（我们没改版本字节）。
2. **换 `boot-pen-v2-all.img` 再试一次**：它同时补了非 pen 的 `_fw01`（v0x19，josb25 实测有效的那份）。
   如果 all 版生效而单块版不生效，说明控制器实际跑的是非 pen 固件，与 `fw_ver=53` 的表面证据矛盾，
   需要重新查 `nvt_get_fw_info` 读的是哪一段。
3. **抓内核 dmesg**：`dmesg | grep -iE 'nvt|mi-pen'`，确认刷写是否仍成功、有没有新增错误。
4. **验证笔上报本身没坏**：`getevent -l /dev/input/event4` 应仍有 `ABS_X/ABS_Y/BTN_TOOL_PEN/BTN_DIGI`；
   如果笔坐标或压力异常，说明指令替换在 v0x35 上语义不等价（见 README 风险 2），立即回滚。
5. **回滚**：`fastboot flash boot out/boot-k50.img`。

如果 5 步都做完仍无侧键事件，下一步是把 v0x35 的格式化函数完整反汇编
（Andes NDS32；GNU binutils 2.40 支持该架构），核对 `+0x40`/`+0x4c` 偏移与上报校验和范围，
而不是继续猜偏移。

## 5. v2 真机结果（2026-11-30 17:17）：侧键已工作

v2 镜像 `b7aa91de0bab2831a86e567de33f19067778c9eab6f2f70559a0aa13acd464df` 刷入 `boot_a`
（`fastboot flash boot_a`），设备正常开机，`sha256sum /dev/block/by-name/boot_a` 回读一致。
dmesg 显示 `novatek_nt36523_k82_fw01_pen.bin` 两次刷写均成功（开机 20 s 与 63 s，`Update firmware success`）。

用户按前侧键两次、后侧键两次，`getevent -l /dev/input/event4` 900 秒抓包结果：

| 观察 | 结果 |
| --- | --- |
| `BTN_STYLUS` DOWN / UP | 2 / 2 |
| `BTN_STYLUS2` DOWN / UP | 2 / 2 |
| 书写期间的杂散 `BTN_STYLUS*` | 0 |
| 书写数据 | `ABS_X` 1440 采样、`SYN_REPORT` 2320 次、`ABS_PRESSURE` 正常，跨度 86.9–122.7 s |

原始事件序列（内核单调时间戳，秒）：

```
89.201  BTN_STYLUS   DOWN
89.367  BTN_STYLUS   UP
90.834  BTN_STYLUS   DOWN
91.317  BTN_STYLUS   UP
92.401  BTN_STYLUS2  DOWN
92.867  BTN_STYLUS2  UP
94.318  BTN_STYLUS2  DOWN
94.817  BTN_STYLUS2  UP
```

**结论**：固件路线成立；README 风险 2 里对 v0x35 `+0x40` 的推断正确（实测无杂散按键，书写不受影响）。

## 6. 仍未做的事

* **补丁已进内核源码**：`xinya28/nabu-os3-a16` 的 `kernel-src` 分支已包含修改后的
  `firmware/novatek_nt36523_k82_fw01_pen.bin.ihex`（commit `ef1527d`），CI 构建
  `nabu-kernel-src-52` 的 `Image` 里已补丁窗口 = 1、未补丁窗口 = 5（旧镜像为 0 / 6），
  即构建自带该修复；仅在此提交之前构建的镜像不含该修复；
* 未对 v0x35 做完整反汇编（只做了窗口与周边字节对比）；
* 未验证 v0x35 的上报校验和范围是否与 v25 完全相同（短时间书写未出现坐标/压力异常，但没有长时间压测）；
* 未实现 KernelSU 模块（原因见 README 第 4 节）。
