# 笔侧键修复：Dell PN7522W

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

戴尔 PN7522W 触控笔的两个侧键，在小米平板 5（`nabu`，Novatek NT36523）上恢复工作。

> **仓库位置**：本目录原为独立仓库 `xinya28/nabu-pn7522w`，内容已完整并入本仓库的 `pen/` 目录，
> 原仓库随后删除，此处为唯一维护位置。修复本身也已进入
> [`kernel-src`](../../tree/kernel-src) 分支的内核源码，由 CI 构建自带。

**摘要**：侧键功能缺失并非驱动缺失或内核不支持所致。触控控制器固件在格式化笔上报时，将按钮字段固定写入 0。
修复方式为替换固件中三条 NDS32 指令（10 字节窗口内的 9 个字节），并重算两个级联头的 CRC（16 字节）。
该固件以内置固件方式编译进内核，因此 `/vendor/firmware` 覆盖与 KernelSU 模块均无效，只能修改 boot 镜像内嵌的固件块。

> **状态**：v2 镜像已在真机验证通过（2026-11-30）——前侧键上报 `BTN_STYLUS`、后侧键上报
> `BTN_STYLUS2`，各 2 次按下 / 2 次抬起，书写期间无杂散按键，`ABS`/压力数据正常。
> 构建侧已确认 `kernel-src` 的镜像自带该补丁。详见 [docs/VALIDATION.md](docs/VALIDATION.md)。

> **使用侧键还需打开一项开关**：在「完美横屏应用计划」模块里进入
> **（水龙）第三方触控笔管理和二代笔驱动** 并打开。不打开时侧键事件不会产生，内核补丁再对也收不到按键。
> 该开关的实际作用机制尚未取证（可能是让 ROM 侧主动向控制器请求笔按键报告）。
>
> **耗电尚未测试**：侧键方案（固件补丁 + 常驻事件监听）对续航的影响还没有实测数据。

---

## 1. 设备与环境

| 项目 | 值 |
| --- | --- |
| 设备 | 小米平板 5 `nabu`，SM8150-AC |
| 系统 | HyperOS 3 / Android 16 移植版，`OS3.0.304.0.WNSCNXM` |
| 内核 | `4.14.180-perf #21 SMP PREEMPT Sat Nov 28 16:25:11 UTC 2026`（自编 v1.1.0，clang 20.1.8 / LLD 20.1.8） |
| Root | KernelSU（ReSukiSU `v4.2.0-rc3-7b65bde-offline`），`adb shell` 直接是 root |
| 触控 | Novatek NT36523，CSOT 屏，`novatek,pen-support=1` |
| 笔 | Dell PN7522W（AES 笔；顶部蓝牙键与侧键是两套机制） |

## 2. 取证要点

完整命令与输出见 [docs/FORENSICS.md](docs/FORENSICS.md)。这里只留结论。

### 2.1 驱动是内核内置的

`/proc/modules` 0 行、`/vendor/lib/modules` 无触控 `.ko`、`CONFIG_TOUCHSCREEN_NT36523_HOSTDL_SPI=y`。

### 2.2 固件不在文件系统，而是编进内核

`/vendor/firmware` 里只有两颗 `NT36xxx_MP_Setting_Criteria_*.csv`，全盘搜不到 Novatek 的 bin；
但 kallsyms 里有 16 个 `_fw_novatek_*` 符号（`firmware/Makefile` 的 `fw-shipped-$(CONFIG_TOUCHSCREEN_NT36523_HOSTDL_SPI)` 机制）。

**关键：`/vendor/firmware` 覆盖一定无效，且不是时序问题。** 4.14 的 `drivers/base/firmware_class.c`：

```c
static int _request_firmware_prepare(...)
{
        if (fw_get_builtin_firmware(firmware, name, dbuf, size)) {   /* 1168: 先查内置 */
                return 0; /* assigned */
        }
        ...
}
static int _request_firmware(...)
{
        ret = _request_firmware_prepare(&fw, name, device, ...);
        if (ret <= 0) /* error or already assigned */                /* 1236 */
                goto out;                                            /* 不会往下走 */
        ret = fw_get_filesystem_firmware(device, fw->priv);           /* 1239 */
```

请求名命中内置固件表时直接返回，文件系统路径从未被查询，因此任何挂载时机的 overlay 均无效。

### 2.3 加载时序与真实固件名

```
[   15.104088] [NVT-ts] nvt_get_panel_type 1331: This is CSOT Display Panel!
[   15.104093] [NVT-ts] nvt_get_panel_type 1355: match panle type, fw is [novatek_nt36523_k82_fw01.bin], ...
[   15.104096] [mi-pen]: Force request firmware
[   15.104099] [NVT-ts] update_firmware_request 340: filename is novatek_nt36523_k82_fw01_pen.bin
[   15.244665] [NVT-ts] nvt_update_firmware 1021: Update firmware success! <140540 us>
[   15.244771] [NVT-ts] nvt_get_fw_info 818: fw_ver = 0x35, fw_type = 0x01, x_num=32, y_num=50
```

驱动每次开机把 `_pen` 那份刷进控制器；`/proc/NVTSPI` 是 `-r--r--r--`，用户态没有刷写入口。

### 2.4 内置固件块的权威归属（v1 失败的根因）

kallsyms 按地址排序，地址被 `kptr_restrict=2` 清零但**顺序保留**，所以 `grep '_fw_novatek' /proc/kallsyms` 的输出就是数据块的物理顺序：

```
_fw_novatek_ts_fw_bin_bin
_fw_novatek_ts_mp_bin_bin
_fw_novatek_nt36523_k82_fw01_bin_bin
_fw_novatek_nt36523_k82_mp01_bin_bin
_fw_novatek_nt36523_k82_fw02_bin_bin
_fw_novatek_nt36523_k82_mp02_bin_bin
_fw_novatek_nt36523_k82_fw01_pen_bin_bin
_fw_novatek_nt36523_k82_mp01_pen_bin_bin
```

对上内核镜像里 8 个 196608 字节 blob 的升序偏移：

| # | 镜像内偏移 | 名字 | fw_ver | SHA-256（前 16 位） |
| --- | --- | --- | --- | --- |
| 0 | `0x019E4F00` | `novatek_ts_fw.bin` | 0x03 | `b479f4dba30bf6d2` ← 与上游同名文件逐字节相同 |
| 1 | `0x01A14F00` | `novatek_ts_mp.bin` | 0x83 | `63c7a9e6e09363a3` |
| 2 | `0x01A44F00` | **`novatek_nt36523_k82_fw01.bin`** | **0x19** | `d66d15f3dff35292` |
| 3 | `0x01A74F00` | `novatek_nt36523_k82_mp01.bin` | 0x9A | `1cde0eb4185bba27` |
| 4 | `0x01AA4F00` | `novatek_nt36523_k82_fw02.bin` | 0x0F | `3d7936efdcf1da86` |
| 5 | `0x01AD4F00` | `novatek_nt36523_k82_mp02.bin` | 0x8F | `b53d64b0aeef6033` |
| 6 | `0x01B04F00` | **`novatek_nt36523_k82_fw01_pen.bin`** | **0x35** | `8b845514621ebfd9` |
| 7 | `0x01B34F00` | `novatek_nt36523_k82_mp01_pen.bin` | 0x35 | `44be118864ebb570` |

三项相互独立的证据：

* 第 0 块哈希与上游 `novatek_ts_fw.bin` 相同，且该符号在 kallsyms 中排第一，说明"升序偏移 ↔ 升序地址"成立；
* `fw_ver` 成对关系：`ts_fw` 0x03 / `ts_mp` 0x83（`|0x80`）、`fw02` 0x0F / `mp02` 0x8F（`|0x80`）；
* 设备回读 `/proc/nvt_fw_version = 53 = 0x35`，与第 6 块（`_pen`）的版本字节一致。

**v1 镜像的补丁施加于第 2 块（v0x19，非 pen 版），而驱动实际刷写的是第 6 块（v0x35），故未生效。**
名称表顺序（`ts_fw, ts_mp, fw01_pen, mp01_pen, fw02, mp02, fw01, mp01`）与实际数据块顺序不同，
v1 的错误在于将名称表顺序误作数据顺序。

### 2.5 kprobe 为什么也不能修侧键

这台内核启用了 `CONFIG_KPROBES=y`（旧 moon 内核未启用），但 2026-11-26 的内核打印探针显示
笔帧 `point_data[77] & 0x03` 恒为 0，即 kprobe 可读取的按钮状态本身为零。因此侧键只能在固件层修复。

## 3. 补丁做了什么

josb25 的逆向结论（[docs/repair 摘要](https://github.com/josb25/crdroid-nabu-pen-buttons/blob/main/docs/repair.md)）：
控制器内部已经把两个侧键解出来了（笔对象 `+0x40`，`+0x41` 是电池 ID），
但常规上报格式化函数往上报缓冲 `+0x4c` 里写了 0。架构是 **Andes NDS32**：

```asm
; 原始（10 字节：84 00 10 03 00 4c 00 01 00 41）
movi55 r0, 0            ; 按钮字段被清零
sbi    r0, [r6+0x4c]    ; r6 = 上报缓冲，+0x4c = 按钮字节
lbi    r0, [r2+0x41]    ; r2 = 笔对象，+0x41 = 电池 ID

; 替换（10 字节：02 01 00 20 10 03 00 4c 92 08）
lhi    r0, [r2+0x40]    ; 低字节 = 已解码的按钮，高字节 = 电池 ID
sbi    r0, [r6+0x4c]
srli45 r0, 8            ; 把电池值还原回 r0，后续分支不变
```

两段等长，后续地址不变。主机驱动本来就读 `point_data[77]` 的 bit0/bit1 并映射成
`BTN_STYLUS` / `BTN_STYLUS2`，不需要新 ABI。上报校验和已经覆盖 `+0x41..+0x4d`，自动包含新填入的按钮字节。

改动会破坏级联头 CRC，必须重算（CRC-32/MPEG-2，poly `0x04c11db7`，init `0xffffffff`，不反射、不异或）：

| 字段 | 偏移 |
| --- | --- |
| ILM 段 CRC | `0x18` 与 `0x118` |
| 头 CRC（覆盖前 252 字节） | `0xFC` 与 `0x1FC` |

合计 **9 个指令字节 + 16 个 CRC 字节 = 25 字节**。DLM 段不动，其 CRC 不变。

### 3.1 两块固件的两个规格

| | `..._fw01.bin` | `..._fw01_pen.bin` |
| --- | --- | --- |
| fw_ver | 0x19（josb25 的 v25） | 0x35 |
| 指令窗口 | `0x15924` | `0x15B70` |
| ILM 段 | `0x200`，109183+1 字节 | 同左 |
| 输入 SHA-256 | `d66d15f3…ba9b` | `8b845514…70b5` |
| 输出 SHA-256 | `85106694…4d8` | `e2e6b55d…f8` |
| 补丁后 ILM CRC | `c9ed43fe` | `dadbe7e4` |
| 补丁后头 CRC | `a96528b0` / `8b135f00` | `3790701b` / `0dd810b7` |
| 设备是否刷它 | **否** | **是（每次开机）** |

`_fw01.bin` 的规格与 josb25 公布的输入/输出哈希、以及其文档里的四个 CRC 值**逐项一致**，
用来证明本仓库的 CRC 实现与它等价；但它不是本机实际运行的固件。

## 4. 选定路线

**改 boot 镜像里那份内置固件（25 字节），让驱动在下次开机把补丁版刷进控制器。**

* `/vendor/firmware` 覆盖：已由源码级证伪（见 2.2）；
* kprobe 桥接：其可读取的按钮状态恒为零（见 2.5）；
* 固件哈希与 josb25 验证过的构建同源，补丁窗口逐字节一致，无需重编内核或重新逆向；
* 驱动每次开机都会重新刷写该固件，**固件可自愈**；回滚仅需刷回原 boot 镜像。

**未采用 KernelSU 模块方案的原因**：模块只能做文件 overlay，而该路径在内核中被短路（见 2.2）；
提供无法生效的模块会误导使用者。

## 5. 用法

```sh
# 打 boot 镜像（默认只补设备实际刷写的那块：_fw01_pen）
python3 scripts/patch_boot.py --input boot.img --output boot-pen.img --manifest m.json

# 两块都补（备用；非 pen 那块在 nabu 上不会被刷写）
python3 scripts/patch_boot.py --input boot.img --output boot-pen-all.img --all

# 只处理单个固件 blob
python3 scripts/patch_firmware.py --input fw.bin --output fw.patched.bin
```

脚本会：校验输入哈希属于已知构建（否则拒绝）→ 校验指令窗口原值 → 重算 CRC 并**逐项验证补丁后两个级联头与两段 CRC**
→ 校验输出哈希 → 断言整份镜像只有 25（或 50）字节变化且全部落在固件块内。

刷入（**需用户确认**）：

```sh
adb shell getprop ro.boot.slot_suffix        # 确认 slot
fastboot flash boot boot-pen.img
```

验证：

```sh
adb push scripts/verify_pen.sh /data/local/tmp/
adb shell sh /data/local/tmp/verify_pen.sh 20
```

详见 [docs/VALIDATION.md](docs/VALIDATION.md)。

## 6. 验证程度

**已离线验证**：真机只读取证；内核镜像与真机一致；块归属（kallsyms 顺序、哈希、版本号三重证据）；
CRC 实现与 josb25 文档数值逐项吻合；两个规格的补丁输出哈希确定；整份镜像仅 25/50 字节变化，且全部落在固件块内。

**已实测（v1，施加于错误的固件块）**：设备正常开机、触控正常、`_pen` 固件刷写成功，但侧键无事件
（`BTN_STYLUS` / `BTN_STYLUS2` 各 0 次），与"块归属错误"的判断一致。

**已实测（v2，施加于实际刷写的固件块）**：2026-11-30 刷入 `boot_a`，设备正常开机；按前侧键、后侧键各两次，
`getevent` 记录到 `BTN_STYLUS` 2 次按下 / 2 次抬起、`BTN_STYLUS2` 2 次按下 / 2 次抬起；
书写期间无杂散按键；`ABS_X` 1440 个采样与压力数据正常。详见 [docs/VALIDATION.md](docs/VALIDATION.md)。

**已确认（构建侧）**：`kernel-src` 分支已包含修改后的 `.ihex`；CI 构建 `nabu-kernel-src-52` 的 `Image`
中已补丁窗口 1 处、未补丁窗口 5 处（旧镜像为 0 / 6），即构建产物自带该修复。

**未验证**：v0x35 的上报校验和范围未做反汇编确认（见风险 2）；未进行长时间书写压力测试。

## 7. 风险

1. **指令语义（已实测，残余风险低）**：补丁窗口与 v0x19 完全一致，周边 ±128 字节相同率 97%；
   v0x35 实测侧键正确上报、书写数据无异常。但两个固件为不同构建（整份字节相同率约 46%），
   不能排除该函数在其他工况下的细微差异。
2. **校验和范围（低至中）**：v0x19 的上报校验和覆盖 `+0x41..+0x4d`，本仓库未对 v0x35 反汇编确认范围一致。
   若 v0x35 的校验和范围不含 `+0x4c`，特定工况下可能出现笔坐标或压力异常，可通过刷回原镜像回滚。
3. **刷写风险**：改动位于 `.rodata` 内由哈希锁定的 25 字节，不涉及内核代码。最坏结果为无法开机或触控失效，
   刷回原 boot 镜像即可恢复；控制器将在下次开机时被驱动刷回原厂固件。
4. **控制器刷写失败**：驱动重试 3 次；失败时触控可能停留在 bootloader 状态，刷回原镜像可恢复。
5. **功能边界**：本补丁仅使固件将已解码的侧键状态写入上报帧；应用是否使用 `BTN_STYLUS` / `BTN_STYLUS2` 由应用决定。

## 8. 与参考仓库的关系、致谢与许可

### 致谢

本目录的工作建立在下列项目之上，特此致谢：

* **josb25** — [crdroid-nabu-pen-buttons](https://github.com/josb25/crdroid-nabu-pen-buttons)（MIT）：
  指令替换方案、NDS32 指令语义分析、CRC 算法与四个 CRC 参考值均来自该项目；
  本仓库的 CRC 实现以该项目公布的数值逐项校验，未复用其源码文件。
* **FlowerLing** — [dell-pen-bridge-liuqin](https://github.com/FlowerLing/dell-pen-bridge-liuqin)：
  PN7522W 桥接方案的早期实现；其"笔帧中无按钮位"的探针结论是本项目转向固件路线的依据。
* **KernelSU / ReSukiSU / BakaSU** — 本设备 Root 与管理器实现。

### 与参考仓库的关系

* [xinya28/dell-pn7522w-bridge-nabu](https://github.com/xinya28/dell-pn7522w-bridge-nabu)（fork 自上述 liuqin 项目，已归档）：
  顶部蓝牙键的桥接仍由该实现负责。
* Novatek 固件为厂商二进制，本仓库**不分发固件**；脚本仅处理用户自有设备上的镜像。

### 许可

本目录自有代码以 MIT 发布，见 [LICENSE](LICENSE)；第三方声明见 [NOTICE.md](NOTICE.md)。
