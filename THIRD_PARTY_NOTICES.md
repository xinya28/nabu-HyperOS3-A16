# 第三方组件与许可声明

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

本项目（仓库根目录的 CI 配方、配置片段、补丁与脚本）以 **GPL-2.0-only** 发布，全文见 [LICENSE](LICENSE)；
`pen/` 子目录中的自有代码以 **MIT** 发布，见 [pen/LICENSE](pen/LICENSE)。

内核源码位于 `kernel-src` 分支（上游内核树的单提交快照）；构建时由 GitHub Actions 直接克隆该分支。
下列组件的著作权归各自作者所有，其许可条款独立于本项目；构建产物（`Image`、`boot.img`、AnyKernel3 zip）
作为上游作品的衍生作品，一并受相应许可约束。

## 内核源码

| 项目 | 许可 | 用途 |
|---|---|---|
| [Linux kernel](https://www.kernel.org/) | GPL-2.0 | 基础内核 |
| [PerezChilli/android_kernel_xiaomi_nabu](https://github.com/PerezChilli/android_kernel_xiaomi_nabu) | GPL-2.0 | 本项目使用的 nabu 内核树（分支 `nabu-w-oss-bks`） |

构建产物对应源码的获取方式：上述上游仓库 + `kernel` 分支的 `patches/` 与 `configs/` 中的补丁和配置片段，
按 [README](README.md) 记录的输入参数即可复现。GPL-2.0 第 3 条要求的源码提供义务由这两部分共同满足。

## KernelSU 与管理器

| 项目 | 许可 | 用途 |
|---|---|---|
| [tiann/KernelSU](https://github.com/tiann/KernelSU) | GPL-2.0 | KernelSU 上游 |
| [Baka-SU/BakaSU](https://github.com/Baka-SU/BakaSU) | GPL-2.0 | 内核内置的 KernelSU 下游实现，以及配套管理器 APK |

管理器的改包名 / 去特征版本由本项目的 CI（`.github/workflows/build-manager.yml`）在上游源码基础上
自动化修改并重新签名，其衍生作品同样受 GPL-2.0 约束。

## 笔侧键修复（`pen/`）

| 项目 | 许可 | 用途 |
|---|---|---|
| [josb25/crdroid-nabu-pen-buttons](https://github.com/josb25/crdroid-nabu-pen-buttons) | MIT | 固件级侧键修复的逆向结论、NDS32 指令语义与 CRC 参考值 |
| [FlowerLing/dell-pen-bridge-liuqin](https://github.com/FlowerLing/dell-pen-bridge-liuqin) | 见上游仓库 | PN7522W 桥接方案的早期实现 |

`pen/` 不分发任何 Novatek 固件二进制，脚本仅对用户自有设备上的镜像做字节级修改。
完整声明见 [pen/NOTICE.md](pen/NOTICE.md)。

## 刷写与打包工具

| 项目 | 许可 | 用途 |
|---|---|---|
| [AnyKernel3](https://github.com/osm0sis/AnyKernel3) | 见上游仓库 | 生成可刷写的 AnyKernel3 zip |
| `tools/repack_boot.js` | GPL-2.0 | 本项目自写，用于替换 `boot.img`（header v3）中的内核 |

## 其他

- Android 是 Google LLC 的商标。本项目与小米、Google、KernelSU 上游维护者均无隶属关系。
- 本项目仅供个人设备研究与自用；刷写自定义内核可能导致设备无法启动、数据丢失或保修失效，风险自负。
