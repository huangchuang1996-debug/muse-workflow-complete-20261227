# MANIFEST — muse-workflow-complete-20261227 打包清单

打包日期：2026-12-27。目标：新建私有仓 `muse-workflow-complete-20261227`。完整包不脱敏，含提示词库与训练媒体；凭据/密钥真值、嵌套 .git、缓存、备份文件排除（安全底线）。

## archives/

| 包 | 大小（字节） | 包内文件数 | SHA256 |
|---|---:|---:|---|
| skills-complete.zip | 1,439,410,995（约1.44GB） | 77,611 文件 + 2 符号链接 + 16,558 目录条目，未压缩 2,546,960,431 字节，顶层 `custom-skills/` | `5bd0ac69f4ddb583607cc7340a292bd498034c417c532cdb4a2e3aed086d1a25` |
| training-complete.zip | 1,136,984,465（约1.14GB） | 15,404 文件 + 399 目录条目，解压后 1,405,633,009 字节，顶层 `m01-t2/` | `49ce610a3862b30686842c0ba2023da64bac66f6775df29e63a6201e6545b018` |

两包均未超 1.9GB，未拆分。UTF-8 文件名标记：skills 包 419 个非 ASCII 文件名、training 包 9,545 个非 ASCII 文件名全部带 UTF-8 flag。

校验（两包均通过）：`unzip -t` 退出码 0（No errors detected in compressed data）；Python `testzip()` 返回 None（无坏文件）。SHA256 已由主线复算，与上表一致。

## docs/

| 文件 | 大小（字节） | 内容 |
|---|---:|---|
| README.md | 5,027 | 统一计数口径（2026-12-27，stats.json：已装登记2,368/实际跑通18）、结构、快速开始 |
| INVOCATION.md | 8,018 | 调用方式：硬门槛流程、--route 与 skill_search 组合、A–E 层级、交付自检三问、三个漏调用反例、软编排无强制局限 |
| INSTALL.md | 4,721 | 放置位置、rebuild_index.py 重建、--route 验证样例、no-API 边界 |
| TRAINING-SUMMARY.md | 5,851 | M01-T2 任务书要点、46组走势（45组153.67/200未达标、自评无盲评）、已验证方法、封顶原因 |
| KNOWN-GAPS.md | 4,084 | 394路由缺口、18/2368跑通、11无frontmatter、48名实不符等 |
| CHANGELOG.md | 2,812 | 2026-12-27 首版含什么/排除什么 |

## 排除清单（实际排除量）

skills-complete.zip 共排除 3,947 个文件条目：
- `*.bak*` 备份文件 2,662 个
- `__pycache__` 237 个目录 / 902 个文件
- `node_modules` 13 个目录 / 280 个文件条目
- 嵌套 `.git` 3 个目录 / 103 个文件
- `*.pyc`（__pycache__ 之外）0 个

training-complete.zip 共排除 21 个文件（源 15,425 → 包内 15,404）：
- `notes/LOCK`（源文件保留未删）
- `__pycache__/`、`*.pyc`、`*.log` 全部

包内复查排除模式命中 0。

## 疑似密钥核查结论

3 个文件均为示例假值，已入包，无文件因此排除：
- `prompt-library-video/data/neopen__story-shot-agent/README.md`、`README_en.md`：docker run 示例里的 API_KEY 占位符，`sk-` 后为同一字符重复填充。
- `figure-studio/evals/evals.json`：名为 `repo-credential-url-strip` 的评测夹具，`ghp_` 后为重复字符填充的假 token。

## 说明

- 本地打包准备，未上传、未删任何原件。
- 两包均超 GitHub 单文件 100MB 上限，上传须走 Release 附件（单文件上限 2GB，两包均在限内），不能直接 commit 进仓库。
