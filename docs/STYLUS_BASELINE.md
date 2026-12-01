# 旧内核基线 `stylus-fix-old`（仅修复断流，不叠加新特性）

> **AI 声明**：本文档由 AI 智能体（DeepSeek Harness）撰写与维护，可能包含错误、过时或未经复核的内容。
> 文中涉及刷写分区、替换内核、修改系统文件等不可逆操作，执行前请自行核对设备型号与命令，并做好备份；据此操作的风险由操作者承担。

> **状态说明**：`stylus-fix-old` 为本地实验分支，未推送到本仓库。本文档保留其构建参数与结论，供后续追溯。

设立该基线的目的：将"笔移动时蓝牙/音频断流"的修复与 `main` 上的其它改动隔离，便于二分定位，也便于回滚到接近原厂的行为。

## 构建参数（workflow_dispatch 时手动指定）

| 参数 | 值 | 含义 |
| --- | --- | --- |
| `source_branch` | **`nabu-w-oss`** | 最接近原厂的 4.14.180 基线树（无 KSU/SUSFS） |
| `perf_overlay` | **false** | 不叠加 BBR/BFQ/SCHED_DEBUG 那套 |
| `autosleep_default` | **false** | 不打 autosleep 默认 mem 补丁 |
| `localversion` | `-perf` | 保持与原厂一致的 release 命名 |

结果 = 原厂 4.14.180 行为 + 本分支上的 stylus 补丁。

## 说明：为什么不用 `nabu-v-oss`

上游 `nabu-v-oss` 是「基线源码快照」，**没有 `recovery/` 目录**（无 BUILD_PROFILE /
profile-reference.config / build-recovery.sh），本流水线的构建脚本无法直接跑；
要用它得另外补一套 defconfig 与打包逻辑，属于额外工作，等确认需要再做。

## 待办

- [ ] 收到 `stylus-diag.txt`（A 静置 / B 写字 两段）后落地 P1（printk 降级）/ P2（IRQ 亲和）/ P3（SPI 降频）
- [ ] 每落地一个补丁就在本分支跑一次 Actions，出包对比