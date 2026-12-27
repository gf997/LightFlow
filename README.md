# LightFlow

**给每天的努力点一盏灯。**

LightFlow 是一款以本地存储为主的 macOS 习惯与工作记录工具。选一个想长期坚持的习惯，在同一个窗口里安排今天、记录进展、回顾一天。

## 下载安装

[下载 LightFlow 1.5.1 · macOS DMG](https://github.com/gf997/LightFlow/releases/download/v1.5.1/LightFlow-1.5.1-macOS-arm64.dmg) · Apple Silicon（M 系列）· macOS 12 或更高版本。无需安装 Python。打开镜像，把 LightFlow 拖入 Applications。升级前请退出旧版并备份数据。

此版本仅作本地签名，未经过 Apple Developer ID 签名或公证。若 macOS 拦截，请先核对[发布页](https://github.com/gf997/LightFlow/releases/tag/v1.5.1)的 SHA-256，并阅读 [Apple 的安全说明](https://support.apple.com/zh-cn/102445)。请勿关闭系统安全保护。

![LightFlow 的点灯、成就、充能与四个记录区，使用虚构的读书计划演示](LightFlow.png)

## 为什么用灯记录习惯

一本书读到一半，中间忙了两天，再翻开时，前面读过的页数依然算数。LightFlow 用同样的方式记录习惯。每天最多打一次主卡。漏掉一天，已经亮起的灯仍会留在环上。

**灯泡回答「今天做了吗」，外圈回答「这一轮走了多远」。** 例如，读书打卡 12 天，另外记下 8 次零碎的阅读收获。前 5 次充能奖励 1 盏灯，剩余 3 次留给下一次奖励。此时外圈显示 13 / 30，累计天数仍是 12 天。

| 操作 | 会发生什么 |
| --- | --- |
| 点击「今日打卡」 | 中央灯泡渐亮，外圈增加一盏。再次点击可以撤销 |
| 点击「充能」 | 可写一句备注，也可留空。跨天累计满 5 次，多亮一盏 |
| 达到 10、20、30 盏 | 本轮每 10 盏获得一个月亮。满 30 盏获得永久太阳，灯环进入下一轮 |
| 点习惯名旁的铅笔 | 改名保留记录。更换习惯会归档旧习惯，可从本机恢复 |

## 在一个窗口里过完一天

- **早上定计划**　工作和生活分栏书写。可以把没定日期的事放进长期待办。
- **白天记进展**　在工作进展中回车，自动加上时间。专注时长可按 25 分钟、50 分钟或 1 小时记账，也能自定义和撤回。
- **晚上做复盘**　对照早上的计划，在小结里记下收获。日历可以翻看旧记录，统计可以查看当日、本周和累计专注时长。
- **需要安静书写时**　按 ⌘1 至 ⌘4 放大对应编辑区，Esc 还原。⌘[ 和 ⌘] 切换日期，⌘T 回到今天。⇧⌘C 复制当日，⌥⌘E 导出全部记录。

## 从源码运行

在 Apple Silicon Mac 上用 Python 3.11 和 PySide6 6.9.3 测试。请先阅读下方许可。首次启动脚本会创建独立的 .venv 并安装依赖。

```bash
git clone https://github.com/gf997/LightFlow.git
cd LightFlow
bash run_macos.sh
```

单独执行测试，或为自己的 Mac 本地构建应用，分别使用以下命令。

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -q
bash build_macos.sh
```

本地构建产物位于 dist/。1.5.1 起，macOS 安装镜像通过 GitHub Releases 单独提供。

## 数据与同步

无需注册即可使用本地功能。LightFlow 沿用旧版 PetFlow 的 SQLite 数据库和偏好设置。**升级前请先退出旧版并备份整个数据目录**，无需重命名或移动数据库。

```text
~/Library/Application Support/PetFlow/petflow.db
```

云同步默认需要自行配置。可选的 [Cloudflare Worker、D1 建表脚本与手机网页源码](cloud_worker-source.zip) 独立提供。解压后请自行创建 D1、设置 PETFLOW_D1_ID、执行 migrations 中的 SQL，并通过 Worker Secret 设置 SYNC_TOKEN。桌面端在「设置 → 云同步设置」填入自己的 HTTPS 地址与令牌。不要把令牌、数据库或个人导出文件提交到 GitHub。历史习惯归档只保存在本机。同步服务未随本仓库部署。

## 许可与贡献

本项目采用 [LightFlow Source-Available License 1.0](LICENSE)，允许在遵守条款的前提下使用、修改、分发和商用原创内容。**不向 Anthropic 及许可列明的关联方授权，也禁止任何人把项目源码交给 Claude、Claude Code 或接入 Claude 的第三方工具处理。** 提交补丁、代码审查和自动化流程同样需要遵守。

与 [MITNC-1.0 第 2(c) 条](https://github.com/the-shop/mitnc/blob/main/versions/MITNC-1.0/LICENSE) 相比，本许可明确限制独立用户使用 Claude 处理代码。本项目属于源码可用项目，不符合 [OSI 开源定义](https://opensource.org/osd)。具体权利和限制以 LICENSE 英文原文为准。

第三方依赖适用各自许可。1.5.1 将 PyQt6 替换为 PySide6 Essentials。Qt、PySide6 和 Shiboken6 以动态库方式使用，遵循 LGPLv3，项目对 Claude 的限制不适用于这些独立组件。请阅读[第三方声明、对应源码和替换说明](THIRD-PARTY.txt)。镜像和应用资源中均附有许可文本。请勿使用旧版 GPL PyQt6 构建受本项目限制的发行包。

欢迎通过 Issues 提交复现步骤和建议。截图请先遮盖个人记录、同步地址和令牌。
