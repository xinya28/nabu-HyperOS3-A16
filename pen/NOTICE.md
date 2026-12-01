# 第三方声明

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

本目录不分发任何 Novatek 固件二进制，也不包含第三方源代码的副本。
`scripts/patch_firmware.py` / `scripts/patch_boot.py` 只对**用户自己设备上**的镜像做到字节修改，
改动数据以补丁规格文件的形式记录（`patches/fw01-pen-v0x35.json`、`patches/fw01-v0x19.json`）。

## 1. josb25/crdroid-nabu-pen-buttons

* 仓库：https://github.com/josb25/crdroid-nabu-pen-buttons
* 许可：MIT（其生成器代码）
* 本仓库使用的内容：
  * 指令替换数据（`84001003004c00010041` → `020100201003004c9208`）及其 NDS32 语义分析
    （来自其 `docs/repair.md`：`movi55/sbi/lbi` → `lhi/sbi/srli45`，笔对象 `+0x40`、上报缓冲 `+0x4c`）；
  * 固件完整性模型：两个 256 字节级联头、ILM 段 `0x200`、CRC-32/MPEG-2（poly `0x04c11db7`，
    init `0xffffffff`，不反射、不异或），以及其公布的输入/输出哈希与四个 CRC 参考值
    （`c9ed43fe` / `a96528b0` / `8b135f00`）。
* 未使用的内容：其 `scripts/patch_firmware.py` 源码文件、`patches/0001-*.patch` 文件本体、
  release 里的固件产物。本仓库 `scripts/firmware_patch.py` 是独立实现，
  但用其公布的数值做了逐项交叉校验。
* 该项目的补丁数据描述的是 **Novatek 厂商固件**的字节，MIT 不改变厂商固件自身的授权条款。

## 2. xinya28/dell-pn7522w-bridge-nabu

* 上游：https://github.com/FlowerLing/dell-pen-bridge-liuqin
* 本仓库使用的内容：**只有结论**——其 `NABU_PORT.md` 记录的内核打印探针结果
  （笔帧 `point_data[77] & 0x03` 恒为 0）。
* 未使用其 C 代码，也不需要它的 kprobe 桥接（本机固件路线与它互不冲突，顶部蓝牙键仍由它负责）。

## 3. 内核源码引用

`docs/` 中引用的 `drivers/base/firmware_class.c` 与 `firmware/Makefile` 片段来自
Linux 4.14（GPL-2.0）以及 Xiaomi 的 nabu 内核树，仅作事实引用与说明之用，未在本仓库中再分发。
