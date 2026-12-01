<div align="center">

# nabu-os3-a16

### 小米平板 5（nabu / SM8150-AC）· HyperOS 3 / Android 16 · 4.14.180 内核

![powered by dsh](https://img.shields.io/badge/powered_by-dsh-4D6BFE?style=flat-square&logo=deepseek&logoColor=white)
![device](https://img.shields.io/badge/device-nabu_%2F_Xiaomi_Pad_5-orange?style=flat-square)
![source](https://img.shields.io/badge/source-HyperOS_3_%2F_Android_16-blue?style=flat-square)
![kernel](https://img.shields.io/badge/kernel-4.14.180_%2B_nabu_drivers-blue?style=flat-square)
![CI](https://img.shields.io/badge/CI-GitHub_Actions-green?style=flat-square)
![license](https://img.shields.io/badge/license-GPL--2.0--only-orange?style=flat-square)

</div>

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

小米平板 5（nabu）移植版 HyperOS 3 / Android 16 的内核、KernelSU 管理器与配套修复。
仓库以 `main` 为索引页，实际内容按分支与目录划分。

> 本仓库原名 `nabu-HyperOS3-A16`，2026-11-30 更名为 `nabu-os3-a16`。

## 分支

| 分支 | 内容 |
|---|---|
| [`kernel`](../../tree/kernel) | 内核构建流程、配置片段、补丁与打包工具 |
| [`kernel-src`](../../tree/kernel-src) | 内核源码快照（单根提交，CI 直接从此构建；已含笔侧键固件修复） |
| [`su-manager`](../../tree/su-manager) | KernelSU 管理器构建（改包名 / 去特征） |

## 目录

| 目录 | 内容 |
|---|---|
| [`pen/`](pen/) | Dell PN7522W 触控笔侧键修复：固件级补丁、取证记录、脚本与真机验证 |

## 发布

| 产物 | 位置 |
|---|---|
| 内核镜像（boot.img / AnyKernel3 / Image） | [Releases](../../releases) |
| KSU 管理器 APK（原版 / 改包名版） | [Releases](../../releases) |
| KSU 工具箱（调度 / 电池显示 / ADB 常驻 / 侧键） | [nabu-os3-a16-toolbox](https://github.com/xinya28/nabu-os3-a16-toolbox) 的 Releases |

发布约定：**经过真机验证的产物发布为正式 release；未在真机验证（仅构建与签名校验通过）的产物发布为 pre-release**，并在发布说明中标注验证范围。

## 相关仓库

| 仓库 | 用途 |
|---|---|
| [nabu-os3-a16-toolbox](https://github.com/xinya28/nabu-os3-a16-toolbox) | 配套 KSU 工具箱：调度、电池容量、ADB 保活、侧键四合一模块（`nabu_toolbox`），WebUI 内开关 |
| [nabu-os4-port](https://github.com/xinya28/nabu-os4-port) | HyperOS 4 移植线，独立仓库，与本仓库互不依赖 |
| [dell-pn7522w-bridge-nabu](https://github.com/xinya28/dell-pn7522w-bridge-nabu)（已归档） | 早期 kprobe + uinput 桥接尝试，已被 `pen/` 的固件方案取代 |

## 已知结论

- KernelSU 必须使用同系管理器（ReSukiSU / BakaSU 系，UAPI `35286`），官方 v0.9.5 与 KernelSU-Next 均不匹配
- 熄屏休眠需屏幕状态门控：熄屏才允许挂起，亮屏立即禁止，否则使用中会周期性熄屏
- `/proc/kallsyms` 默认为全局可读，是内核被识别的指纹，已在构建中收紧为 `0400`
- 笔侧键事件由触控控制器固件决定，驱动本身支持 `BTN_STYLUS` / `BTN_STYLUS2`；详见 [`pen/`](pen/)

详见 [`kernel`](../../tree/kernel) 分支的 README 与 `docs/`。

## 致谢

- [josb25/crdroid-nabu-pen-buttons](https://github.com/josb25/crdroid-nabu-pen-buttons)（MIT）：笔侧键的固件级逆向结论、NDS32 指令语义与 CRC 算法，`pen/` 的修复建立在其工作之上
- [FlowerLing/dell-pen-bridge-liuqin](https://github.com/FlowerLing/dell-pen-bridge-liuqin)：PN7522W 桥接方案的早期实现，`dell-pn7522w-bridge-nabu` 由它派生
- [Baka-SU/BakaSU](https://github.com/Baka-SU/BakaSU)、[ReSukiSU](https://github.com/ReSukiSU/ReSukiSU)、[tiann/KernelSU](https://github.com/tiann/KernelSU)：管理器与内核侧 Root 实现
- [PerezChilli/android_kernel_xiaomi_nabu](https://github.com/PerezChilli/android_kernel_xiaomi_nabu)：内核源码基线
- SUSFS 及其维护者：Root 隐藏相关内核补丁

## 许可

仓库根目录内容与内核构建产物以 [GPL-2.0-only](LICENSE) 发布；`pen/` 子目录中的自有代码以 MIT 发布，见 [pen/LICENSE](pen/LICENSE)。
第三方组件与源码获取方式见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
