# 取证原始记录

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

2026-11-30，`adb shell`（root，KernelSU `u:r:ksu:s0`）只读执行。
所有命令都是 `cat` / `ls` / `grep` / `getprop` / `dmesg` 一类，没有改动设备状态。

## 1. 设备身份

```
$ adb shell 'id; getprop ro.product.device; uname -a; getprop ro.build.version.release'
uid=0(root) gid=0(root) groups=0(root),1004(input),... context=u:r:ksu:s0
nabu
Linux localhost 4.14.180-perf #21 SMP PREEMPT Sat Nov 28 16:25:11 UTC 2026 aarch64 Toybox
16
```

## 2. `/vendor/firmware` 里没有 Novatek 固件

```
$ ls -l /vendor/firmware/ | grep -iE 'novatek|nvt|nt3'
-rw-r--r-- 1 root root  87671 2009-01-01 08:00 NT36xxx_MP_Setting_Criteria_5953.csv
-rw-r--r-- 1 root root 114664 2009-01-01 08:00 NT36xxx_MP_Setting_Criteria_5957.csv

$ for d in /vendor /odm /system/etc /firmware /vendor/firmware_mnt /data/vendor; do
    find "$d" -maxdepth 4 -iname '*novatek*' -o -maxdepth 4 -iname '*nt36523*'
  done
（无输出）
```

`/vendor/firmware` 不是独立挂载点（属于只读 erofs 的 `/vendor`），
`/vendor/firmware_mnt` 是 vfat 只读分区（`/dev/block/sde9`），里面也没有。

## 3. 驱动与配置

```
$ wc -l /proc/modules
0 /proc/modules

$ ls /vendor/lib/modules | grep -iE 'nt3|touch|nvt'
（无输出）

$ zcat /proc/config.gz | grep -E 'EXTRA_FIRMWARE|NOVATEK|NT36|KPROBE|FUNCTION_TRACER|MODULE_SIG|MODULES=|FW_LOADER'
CONFIG_KPROBES=y
CONFIG_HAVE_KPROBES=y
CONFIG_MODULES=y
# CONFIG_MODULE_SIG is not set
CONFIG_FW_LOADER=y
CONFIG_EXTRA_FIRMWARE=""
CONFIG_FW_LOADER_USER_HELPER=y
CONFIG_FW_LOADER_USER_HELPER_FALLBACK=y
CONFIG_TOUCHSCREEN_NT36523_HOSTDL_SPI=y
# CONFIG_TOUCHSCREEN_NT36XX is not set
CONFIG_HAVE_FUNCTION_TRACER=y
# CONFIG_FUNCTION_TRACER is not set
CONFIG_KPROBE_EVENTS=y
# CONFIG_KPROBES_SANITY_TEST is not set
```

## 4. 内置固件符号

```
$ grep '_fw_' /proc/kallsyms | awk '{print $3}'
_fw_novatek_nt36523_k82_fw01_bin_bin
_fw_novatek_nt36523_k82_fw01_bin_name
_fw_novatek_nt36523_k82_fw01_pen_bin_bin
_fw_novatek_nt36523_k82_fw01_pen_bin_name
_fw_novatek_nt36523_k82_fw02_bin_bin
_fw_novatek_nt36523_k82_fw02_bin_name
_fw_novatek_nt36523_k82_mp01_bin_bin
_fw_novatek_nt36523_k82_mp01_bin_name
_fw_novatek_nt36523_k82_mp01_pen_bin_bin
_fw_novatek_nt36523_k82_mp01_pen_bin_name
_fw_novatek_nt36523_k82_mp02_bin_bin
_fw_novatek_nt36523_k82_mp02_bin_name
```

（`kptr_restrict=2`，地址全为 0，但符号名可见。）

## 5. 固件加载过程（dmesg）

```
$ dmesg | grep -iE 'nvt|novatek'
[    1.678779] [NVT-ts] nvt_driver_init 3815: driver init start
[    1.678911] [NVT-ts] nvt_ts_probe 2784: probe start
[    1.678925] [NVT-ts] nvt_ts_probe 2836: mode=0, max_speed_hz=15000000
[    1.678933] [NVT-ts] nvt_parse_dt 1190: novatek,irq-gpio=39
[    1.678938] [NVT-ts] nvt_parse_dt 1193: novatek,pen-support=1
[    1.678943] [NVT-ts] nvt_parse_dt 1196: novatek,wgp-stylus=1
[    1.678949] [NVT-ts] nvt_parse_dt 1203: SWRST_N8_ADDR=0x03F0FE
[    1.678954] [NVT-ts] nvt_parse_dt 1212: SPI_RD_FAST_ADDR=0x03F310
[    1.678959] [NVT-ts] nvt_parse_dt 1220: config-array-size: 2
[    1.678986] [NVT-ts] nvt_parse_dt 1286: tp hw version: 66
[    1.678991] [NVT-ts] nvt_parse_dt 1294: fw_name: novatek_nt36523_k82_fw01.bin
[    1.678996] [NVT-ts] nvt_parse_dt 1302: mp_name: novatek_nt36523_k82_mp01.bin
[    1.679000] [NVT-ts] nvt_parse_dt 1286: tp hw version: 54
[    1.679005] [NVT-ts] nvt_parse_dt 1294: fw_name: novatek_nt36523_k82_fw02.bin
[    1.701365] [NVT-ts] nvt_ts_check_chip_ver_trim 1981: This is NVT touch IC
[    1.701375] [NVT-ts] nvt_ts_probe 2924: Set default fw_ver=0, x_num=32, y_num=50, abs_x_max=1600, abs_y_max=2560, max_button_num=0!
[    1.701443] input: NVTCapacitiveTouchScreen as /devices/virtual/input/input3
[    1.701528] input: NVTCapacitivePen as /devices/virtual/input/input4
[    1.702187] [NVT-ts] nvt_flash_proc_init 1003: Succeeded!
[    1.702198] [NVT-ts] nvt_flash_proc_init 1007: Create /proc/NVTSPI
[   15.104088] [NVT-ts] nvt_get_panel_type 1331: This is CSOT Display Panel!
[   15.104093] [NVT-ts] nvt_get_panel_type 1355: match panle type, fw is [novatek_nt36523_k82_fw01.bin], mp is [novatek_nt36523_k82_mp01.bin]
[   15.104096] [mi-pen]: Force request firmware
[   15.104099] [NVT-ts] update_firmware_request 340: filename is novatek_nt36523_k82_fw01_pen.bin
[   15.244665] [NVT-ts] nvt_update_firmware 1021: Update firmware success! <140540 us>
[   15.244771] [NVT-ts] nvt_get_fw_info 818: fw_ver = 0x35, fw_type = 0x01, x_num=32, y_num=50
[  181.312088] [mi-pen]: Force request firmware
[  181.312090] [NVT-ts] update_firmware_request 340: filename is novatek_nt36523_k82_fw01_pen.bin
[  181.464548] [NVT-ts] nvt_update_firmware 1021: Update firmware success! <152308 us>
[  181.464789] [NVT-ts] nvt_get_fw_info 818: fw_ver = 0x35, fw_type = 0x01, x_num=32, y_num=50
```

要点：

* 探针 1.68 s；固件请求 15.10 s；同一开机 181.31 s 又刷一次。
* 请求的是 `novatek_nt36523_k82_fw01_pen.bin`（带 `_pen` 后缀），不是 `novatek_ts_fw.bin`。
* 刷写耗时约 140–152 ms，返回成功后回读 `fw_ver = 0x35`。
* `/proc/NVTSPI` 的权限是 `-r--r--r--`（**只读**），用户态没有刷写入口。

## 6. 输入节点

```
I: Bus=001c Vendor=0000 Product=0000 Version=0000
N: Name="NVTCapacitivePen"
P: Phys=input/pen
S: Sysfs=/devices/virtual/input/input4
H: Handlers=event4 cpufreq
B: PROP=2
B: EV=b
B: KEY=1c01 0 0 0 0 0
B: ABS=f000003
```

`EV=b` = `EV_SYN|EV_KEY|EV_ABS`；`KEY=0x1c01` 说明能力位里**声明**了 `BTN_TOOL_PEN`、`BTN_STYLUS`、`BTN_STYLUS2`
（与 2026-11-25 的实测结论一致：声明了但实际不会触发，因为固件不上报）。

## 7. 内核里的固件块（离线分析 `out/boot-k50.img`）

boot 镜像格式：Android boot header v3，`kernel_size=46665752`，内核**未压缩**，从文件偏移 0x1000 开始。
在 `.rodata` 里找到 8 个 196608 字节的 Novatek 固件块：

```
0x019E4F00  sha256=b479f4db…  ver=0x03
0x01A14F00  sha256=63c7a9e6…  ver=0x83
0x01A44F00  sha256=d66d15f3…  ver=0x19   <- 与 josb25 v25 相同
0x01A74F00  sha256=1cde0eb4…  ver=0x9A
0x01AA4F00  sha256=3d7936ef…  ver=0x0F
0x01AD4F00  sha256=b53d64b0…  ver=0x8F
0x01B04F00  sha256=8b845514…  ver=0x35   <- 与真机回读的 fw_ver 相同
0x01B34F00  sha256=44be1188…  ver=0x35
```

（版本字节位置：`FW_BIN_VER_OFFSET = fw_need_write_size - 4096 = 0x2F000`，
每个块的 `ver + ver_bar == 0xFF` 都成立。）

内核 `.rodata` 0x2292328 附近是这 8 个固件的名称表：

```
novatek_ts_fw.bin
novatek_ts_mp.bin
novatek_nt36523_k82_fw01_pen.bin
novatek_nt36523_k82_mp01_pen.bin
novatek_nt36523_k82_fw02.bin
novatek_nt36523_k82_mp02.bin
novatek_nt36523_k82_fw01.bin
novatek_nt36523_k82_mp01.bin
```

**注意：这个名称表顺序不等于数据块顺序。** 早期版本据此把 `0x01A44F00` 判成 `_pen` 并打了补丁，
真机实测无效（见第 10 节）。权威判定必须用 kallsyms 的地址顺序。

## 8. 25 字节补丁的落点（v0x19 构建）

josb25 的补丁文件里，代码记录写作 `:105920…`，但该记录前面有 `:020000040001F9` 之类的扩展段地址记录，
真实偏移是 **0x15920**。按 0x5920 打会改到无关数据。

正确的 25 个字节：

```
0x00018 59→FE   0x00019 AB→43   0x0001A F3→ED   0x0001B C0→C9
0x000FC 81→B0   0x000FD 70→28   0x000FE 1A→65   0x000FF 34→A9
0x00118 59→FE   0x00119 AB→43   0x0011A F3→ED   0x0011B C0→C9
0x001FC 31→00   0x001FD 07→5F   0x001FE 6C→13   0x001FF 16→8B
0x15924 84→02   0x15925 00→01   0x15926 10→00   0x15927 03→20
0x15928 00→10   0x15929 4C→03   0x1592B 01→4C   0x1592C 00→92
0x1592D 41→08
```

结果：

```
before sha256 = d66d15f3dff35292e42e0d301bf53a7fcea6b6fc1b93bca90bb66d765bcfba9b
after  sha256 = 851066943c2c0a77a53efb9b9892563c1c3f2a9ab24c8bb0bad5b561a53624d8
```

## 9. v0x19（第 2 块）与 v0x35（第 6 块）的关系

```
v25 里 16 字节代码窗口 1003004b84001003004c000100415a00 位于 0x15920
v0x35 里同样的 16 字节窗口                            位于 0x15B6C（+0x24C）
两镜像逐字节相同率：91046 / 196608 = 46.3%
窗口两侧一致率：±16 字节 99%，±64 字节 97%，±128 字节 97%，±1024 字节 59%
```

同一段格式化代码，可直接移植，CRC 需要重算。

## 10. 块归属的权威判定（v1 失败后补做）

`kptr_restrict=2` 让 `/proc/kallsyms` 的地址列全是 0，但**排序保留**（kallsyms 按地址排序输出）。
所以 `grep '_fw_novatek' /proc/kallsyms` 的**输出顺序**就是数据块的物理顺序：

```
$ adb shell sh /data/local/tmp/fs6.sh
_fw_novatek_ts_fw_bin_bin
_fw_novatek_ts_mp_bin_bin
_fw_novatek_nt36523_k82_fw01_bin_bin
_fw_novatek_nt36523_k82_mp01_bin_bin
_fw_novatek_nt36523_k82_fw02_bin_bin
_fw_novatek_nt36523_k82_mp02_bin_bin
_fw_novatek_nt36523_k82_fw01_pen_bin_bin
_fw_novatek_nt36523_k82_mp01_pen_bin_bin
```

（`_name` 符号是另一组，顺序与名称表一致，不要混用。）

把 8 个 `_bin` 符号按顺序对到镜像里升序排列的 8 个 blob：

| # | `_bin` 符号 | 镜像偏移 | fw_ver | SHA-256 前 16 位 |
| --- | --- | --- | --- | --- |
| 0 | `ts_fw` | `0x019E4F00` | 0x03 | `b479f4dba30bf6d2` |
| 1 | `ts_mp` | `0x01A14F00` | 0x83 | `63c7a9e6e09363a3` |
| 2 | `k82_fw01` | `0x01A44F00` | 0x19 | `d66d15f3dff35292` |
| 3 | `k82_mp01` | `0x01A74F00` | 0x9A | `1cde0eb4185bba27` |
| 4 | `k82_fw02` | `0x01AA4F00` | 0x0F | `3d7936efdcf1da86` |
| 5 | `k82_mp02` | `0x01AD4F00` | 0x8F | `b53d64b0aeef6033` |
| 6 | **`k82_fw01_pen`** | **`0x01B04F00`** | **0x35** | `8b845514621ebfd9` |
| 7 | `k82_mp01_pen` | `0x01B34F00` | 0x35 | `44be118864ebb570` |

一致性佐证：

* 第 0 块哈希等于上游 `novatek_ts_fw.bin` 的逐字节内容，而它在 kallsyms 里排第一；
* `ts_fw` 0x03 / `ts_mp` 0x83、`fw02` 0x0F / `mp02` 0x8F 都满足 `mp_ver = fw_ver | 0x80` 的成对关系；
* 真机 `/proc/nvt_fw_version = 53 = 0x35`，等于第 6 块（`_pen`）的版本字节。

**结论：驱动刷写的是第 6 块 `novatek_nt36523_k82_fw01_pen.bin`（v0x35），
v1 补的第 2 块（v0x19）从来没被写进控制器，所以无效。**

## 11. 正确的补丁（v0x35，第 6 块）

```
窗口 0x15B70: 84001003004c00010041 -> 020100201003004c9208
输入 sha256 = 8b845514621ebfd95759a0919f3aa3d825314abb478a7cad1c3fb4c6872b70b5
输出 sha256 = e2e6b55d0ea64b08e428beabdb4beebc78add91a9765328f159b699b0f5bfdf8
ILM 段: offset=0x200 size=109183，CRC 232d505d -> dadbe7e4
头 CRC: 0x000FC cc25a954 -> 3790701b ；0x001FC f66dc9f8 -> 0dd810b7
DLM 段: offset=0x22000 size=49551，CRC 341518a9（不变）
```

补丁前后四个 CRC 字段全部重新校验通过（脚本每次都会打印 before/after）。


