# LightFlow

**把每一步进展写在计划下面，为每天坚持的习惯点一盏灯。**

LightFlow 是一款本地优先的工作记录、番茄钟与习惯打卡应用，支持 **macOS**、**Windows（Tauri 2）** 以及可自托管的 **Web 2.0 网页端（桌面 & 手机 PWA）**。早上排好工作和生活计划，专注结束时顺手记下进展，晚上对照时间线复盘。桌面端数据默认保存在本机 SQLite，无需注册、离线可用；如需多端同步或外出记录，可在自己的 Cloudflare 账户部署同步服务。

[下载 Windows 1.8.1（x64）](https://github.com/gf997/LightFlow/releases/tag/v1.8.1) · [下载 macOS 1.7.1（Apple Silicon）](https://github.com/gf997/LightFlow/releases/tag/v1.7.1) · [核心功能](#核心功能) · [下载与安装](#下载与安装) · [快捷键](#快捷键) · [多端使用与自托管同步](#多端使用与自托管同步) · [版本记录](https://github.com/gf997/LightFlow/releases)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/1.8.0/Windows-dark.png">
  <img src="./docs/1.8.0/Windows-light.png" alt="LightFlow Windows 1.8.0（Tauri 2）主界面。左栏显示热力月历、专注统计与 8 枚宇宙徽章、长期待办，顶部是 30 灯星环、番茄钟和流光充能槽，下方为工作计划时间线、生活计划与复盘。" width="100%">
</picture>

**Windows 1.8.1 / Web 2.0**：[浅色晨光](docs/1.8.0/Windows-light.png) · [深色星海](docs/1.8.0/Windows-dark.png)　|　**macOS 1.7.1**：[浅色界面](LightFlow.png) · [深色界面](LightFlow-dark.png) · 截图均使用演示数据

<details>
<summary>展开查看 macOS 原生界面截图</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./LightFlow-dark.png">
  <img src="./LightFlow.png" alt="LightFlow macOS 主界面。左栏显示日历、专注统计与长期待办，顶部是点灯、番茄钟和充能。下方左侧按工作计划显示进展时间线，右侧是生活计划与复盘。" width="100%">
</picture>

</details>

## 功能一览

- **计划即时间线**：进展直接记在对应计划下面并自动标上时间，晚上展开即可复盘全天脉络。
- **键盘优先快记**：支持就地补记进展与底部 `#` 切换目标计划快记，记录过程不打断工作节奏。
- **番茄钟与专注统计**：计时完成自动累计当日时长，支持快捷补记、全屏心流模式（Windows / 网页端）、提示音与每日宇宙等级。
- **无惩罚的习惯点灯与充能**：遵循相关心理学原理，不设计任何惩罚，以鼓励和可持续为主要目标；每天打卡点亮一盏灯，再小的进步也能通过「充能」跨天累积成灯。
- **本地优先，可选多端同步**：macOS 与 Windows 桌面端默认离线保存在本地 SQLite；需要跨设备同步或随时随地记录时，可在自己的 Cloudflare 账户部署同步服务与 Web 2.0 网页端。

## 核心功能

### 1. 计划、进展时间线与复盘

主界面左侧通栏为**工作计划**，右侧为**生活计划**和**小结与复盘**；尚未确定日期的事项先放进侧栏**长期待办**，切换日期也能一直看到。工作与生活计划均支持勾选完成，也都能挂接带时间戳的进展。

以「完成调研报告初稿」为例，一天结束时展开计划即可看到完整过程，并对照记录在右下角写下明天的提醒（例如「先核对统计口径，再开始写正文」）：

> **完成调研报告初稿** ✓
>
> `09:10`　整理访谈记录，选出三个典型案例<br>
> `10:25`　发现两张图表的统计口径不一致<br>
> `11:20`　核对原始数据，按同一口径重做图表<br>
> `14:40`　发出初稿，等同事反馈

- **两种快记与就地修改**：在计划行点击 `＋`（macOS 也可在标题末尾按 `Tab`）即可就地写进展，回车自动标记时间；也可以锁定当前任务（浅橘色标记），随时按 `⌘3`（macOS）或 `Ctrl+3`（Windows）聚焦底部快记框直接提交（未锁定时默认选中最近记过进展的计划）。输入 `#` 或点击左侧计划名可临时切换，临时会议等计划外事项直接记入「其他进展」。工作/生活计划、嵌套进展与时间、其他进展、长期待办及充能备注均支持写入后直接点击（或点 `✎`）就地修改。
- **折叠与删除兜底**：单条计划超过 3 条进展时可点击计数收起。删除计划时，已有进展会自动移至当天的「其他进展」，不会丢失。
- **日历回看与导出**：通过侧栏月历回看任意一天；导出全部 TXT 时，每条进展都会带着时间戳缩进到所属计划下方，方便整理与 AI 复盘。

### 2. 番茄钟与专注统计

- **专注与休息节奏**：点击「开始专注」，默认 **25 分钟**专注、**5 分钟**短休息，支持 **15 分钟**长休息。macOS 版支持试听 14 种系统提示音与响铃时长设置；Windows 版与 Web 2.0 网页端支持一键进入**全屏心流模式（Zen Mode）**并内置清润合成提示音。
- **统计与手动补记**：完成一轮会自动计入当天时长；已完成的离线专注可从侧栏补记 25 分钟、50 分钟、1 小时或扣减/撤销，支持按「当日 / 本周 / 累计」查看时间投入。
- **每日宇宙等级**：**只取决于当天的专注时长**，每天从 `Lv.0 未启程` 重新出发（与下方习惯打卡的月亮、太阳分开计算）。侧栏以 8 枚彩色徽章展示解锁进度，彩色描边标出当前等级，未解锁徽章颜色较浅；点击等级名称或徽章可查看各级门槛与解锁状态。Windows 版与 Web 2.0 网页端的背景氛围光场也会随当前宇宙等级柔和变化。

<details>
<summary>查看全部宇宙等级（Lv.0 未启程 → Lv.8 多元宇宙）</summary>

| 等级 | 名称 | 当日专注时长达到 |
| :--- | :--- | ---: |
| Lv.0 | 未启程 | 0 分钟 |
| Lv.1 | 陨石 | 1 分钟 |
| Lv.2 | 月亮 | 50 分钟 |
| Lv.3 | 地球 | 1 小时 40 分钟 |
| Lv.4 | 太阳 | 3 小时 |
| Lv.5 | 银河系 | 4 小时 30 分钟 |
| Lv.6 | 宇宙 | 6 小时 |
| Lv.7 | 黑洞 | 8 小时 |
| Lv.8 | 多元宇宙 | 10 小时 |

</details>

### 3. 习惯打卡与充能

习惯打卡遵循相关心理学原理，**不设计任何惩罚**，以鼓励和可持续为主要目标——**再小的进步也值得被看见**。

选一个想坚持的习惯（例如每天阅读），完成后点击「点亮今日之灯 / 今日打卡」，灯泡亮起、30 灯环外圈多一颗亮点。每天可打卡一次；即使漏掉一天，之前点亮的灯依然完整保留，不会清零或倒扣。每轮共 30 盏灯，集齐后兑换 1 颗太阳并开始下一轮：

| 做了什么 | 得到什么 |
| --- | --- |
| 完成一次日常打卡 | 点亮 1 盏灯，打卡天数加 1 |
| 累计 5 次充能 | 额外点亮 1 盏灯（带飞光传导动画），打卡天数不变 |
| 每点亮 10 盏灯 | 获得 1 个月亮 |
| 集齐 3 个月亮 | 自动兑换 1 颗太阳，开始下一轮 |

- **用「充能」看见微小进步**：打卡之外值得肯定的小事——比如帮同事理清一个难题、回家时多走了一站——都可以点一次「充能」并附一句备注。充能支持跨天累积，每 5 次就能额外点亮 1 盏灯（例如阅读打卡 9 天，另外充能 7 次，合计点亮 10 盏灯并获得第 1 个月亮，剩余 2 次充能继续保留）。
- **改名与归档**：点击习惯名旁的编辑图标可修改习惯名称并保留全部打卡记录；macOS 端还支持「更换习惯」并将旧习惯归档在本机，随时可恢复。

## 下载与安装

### Windows（64 位 Windows 10 / 11）

基于 **Tauri 2 + 系统内置 Edge WebView2 + Rust 本地 SQLite** 构建，离线可用，支持深色星海 / 浅色晨光双主题、系统托盘右键快速充能与可选 Cloudflare 云同步（详见 [Windows 版说明](windows-tauri/README.md)）：

1. 按需下载 [LightFlow 1.8.1](https://github.com/gf997/LightFlow/releases/tag/v1.8.1) 中的任意一种安装包：
   - **安装版（推荐，NSIS，约 2.4 MB）**：[LightFlow-1.8.1-Windows-x64-setup.exe](https://github.com/gf997/LightFlow/releases/download/v1.8.1/LightFlow-1.8.1-Windows-x64-setup.exe)
   - **MSI 安装版（约 3.1 MB）**：[LightFlow-1.8.1-Windows-x64.msi](https://github.com/gf997/LightFlow/releases/download/v1.8.1/LightFlow-1.8.1-Windows-x64.msi)
   - **免安装单文件便携版（约 5.8 MB）**：[LightFlow-1.8.1-Windows-x64-portable.exe](https://github.com/gf997/LightFlow/releases/download/v1.8.1/LightFlow-1.8.1-Windows-x64-portable.exe)
2. **本地数据位置**：默认保存在 `%APPDATA%\PetFlow\petflow.db`，重装或升级不会覆盖个人记录。
3. **签名与校验说明**：安装包未经商业代码签名证书签名，首次运行若弹出 Windows SmartScreen 提示，请先核对发布页的 [SHA256SUMS.txt](https://github.com/gf997/LightFlow/releases/download/v1.8.1/SHA256SUMS.txt)，确认一致后再选择「更多信息 → 仍要运行」。

### macOS（Apple Silicon）

适用于 **Apple Silicon（M 系列）和 macOS 12 及以上版本**，无需安装 Python：

1. 下载 [LightFlow-1.7.1-macOS-arm64.dmg](https://github.com/gf997/LightFlow/releases/download/v1.7.1/LightFlow-1.7.1-macOS-arm64.dmg)，打开后将 `LightFlow` 拖入 `Applications`。
2. **从旧版升级**：请先完全退出旧版并备份本机数据库。旧版「工作进展」会保留在对应日期的「其他进展」中。
3. **签名与校验说明**：本版使用本地临时签名，未经 Apple Developer ID 签名或公证。安装前请核对[发布页](https://github.com/gf997/LightFlow/releases/tag/v1.7.1)的 SHA-256，并参阅 [Apple 的安全说明](https://support.apple.com/zh-cn/102445)；请勿关闭系统安全保护。

## 快捷键

| 操作 | macOS | Windows（Tauri 2） |
| --- | --- | --- |
| 在计划下记录进展 | 标题末尾按 `Tab`，或按 `⇧↩` | 点击计划行 `＋` 后回车提交 |
| 聚焦底部快记框 | `⌘3` | `Ctrl+3` |
| 在快记框切换计划 | `#` → `↑` / `↓` → `↩` | 输入 `#` 或点击计划名选择 |
| 提交进展 | `↩` | `Enter` |
| 放大工作计划、生活计划、小结与复盘 | `⌘1`、`⌘2`、`⌘4`，按 `Esc` 还原 | —（按 `Esc` 退出心流模式或弹窗） |
| 前一天、后一天、回到今天 | `⌘[`、`⌘]`、`⌘T` | `Ctrl+[`、`Ctrl+]`、`Ctrl+T` |
| 保存并同步 / 导出 TXT | `⇧⌘C` 复制当日、`⌥⌘E` 导出全部 | `Ctrl+S` 保存并同步，侧栏「导出 TXT」 |

## 多端使用与自托管同步

**macOS 与 Windows 桌面端默认均可离线使用，无需配置服务器。** 如果希望在 macOS、Windows 与手机浏览器之间无缝同步（例如外出时用手机网页写下进展或点亮习惯灯，回到电脑前自动同步到对应计划的时间线），可以在自己的 Cloudflare 账户部署自托管同步服务与 Web 2.0 网页端。

| 端 | 能做什么 | 技术与发布方式 |
| --- | --- | --- |
| macOS 桌面端 | 计划与进展、番茄钟、14 种提示音、打卡、充能、习惯归档、复盘和导出 | Python + PySide6，SQLite 本地存储。[下载 DMG（v1.7.1）](https://github.com/gf997/LightFlow/releases/tag/v1.7.1) |
| Windows 桌面端 | 本地 SQLite 离线存储、30 灯星环与飞光充能、番茄钟心流、计划时间线与原地编辑、复盘、系统托盘与云同步 | Tauri 2 + WebView2 + Rust SQLite。[下载安装包（v1.8.1）](https://github.com/gf997/LightFlow/releases/tag/v1.8.1) |
| 网页端（Web 2.0） | 深色星海 / 浅色晨光双主题、宽屏 Bento 与手机 4 Tab 自适应、点灯、飞光充能、番茄钟心流、计划时间线、复盘与热力月历 | 浏览器访问自托管网页，支持添加到手机/桌面 PWA |
| 同步服务 | 合并多端记录，保存云端副本（字段级 LWW，无 D1 迁移成本） | TypeScript + Cloudflare Workers + D1。[下载源码与建表脚本](cloud_worker-source.zip) |

- **本地优先**：桌面端均先保存到本机；开启自动同步后，修改记录会自动触发同步，且每 30 秒检查一次云端更新。
- **同步边界**：网页端需要联网使用；macOS 端的历史习惯归档仅保存在本机。
- **多端并发编辑建议**：多台设备交替编辑同一天的计划和复盘时，内容按字段级最后更新时间合并，建议先同步再继续写。

<details>
<summary>展开查看部署与连接步骤（Cloudflare Workers + D1）</summary>

1. 解压[同步服务源码](cloud_worker-source.zip)，创建 D1 数据库，按顺序执行 `migrations/` 里的建表脚本（从旧版同步服务升级到 Web 2.0 时无需重建表）。
2. 按 `cloudflare.config.ts` 中的说明填写数据库 ID，确认 D1 绑定名为 `DB`，将自己的 `SYNC_TOKEN` 配置为 Worker Secret 并部署 Worker。
3. 在桌面端配置同步：
   - **macOS**：进入「设置 → 云同步设置」，填入 Worker 的 HTTPS 地址与密钥，完成首次同步。
   - **Windows**：点击右上角「⚙️ 云同步设置」，填入同一 Worker 地址与密钥，可测试连接并开启 30 秒自动同步。
4. 在手机或电脑浏览器打开同一地址，用同一密钥连接即可使用 Web 2.0 网页端（密钥仅保存在当前浏览器本地，请仅在个人设备上使用）。

> 项目仅提供可自行部署的源码，不提供公共同步服务器。请勿将令牌、数据库或个人记录提交到公开仓库。

</details>

## 从源码运行

运行或构建前请先阅读下方许可条款。

### macOS 桌面端（Python + PySide6）

在 Apple Silicon Mac 上使用 Python 3.11 与 PySide6 6.9.3 测试通过。首次启动脚本会自动创建独立的 `.venv` 并安装依赖：

```bash
git clone https://github.com/gf997/LightFlow.git
cd LightFlow
bash run_macos.sh
```

运行测试或在本地构建应用包（产物输出在 `dist/`，公开安装镜像通过 [GitHub Releases](https://github.com/gf997/LightFlow/releases) 提供）：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -q
bash build_macos.sh
```

### Windows 桌面端（Tauri 2 + Rust）

需安装 [Rust 工具链](https://rustup.rs/)、Node.js 20+ 与系统内置 Microsoft Edge WebView2 Runtime（详细说明见 [windows-tauri/README.md](windows-tauri/README.md)）：

```powershell
# 1. 前端校验与 Rust 单元测试
node windows-tauri/tests/verify_frontend.mjs
cd windows-tauri/src-tauri
cargo test

# 2. 构建 Windows NSIS (.exe) 与 MSI (.msi) 安装包
npm install --global @tauri-apps/cli@^2
tauri build
```

仓库内置了 GitHub Actions 工作流 [.github/workflows/windows-tauri.yml](.github/workflows/windows-tauri.yml)，会在 `windows-latest` 上自动执行前端校验、`cargo test` 与安装包打包。

## 许可与贡献

本项目采用 [LightFlow Source-Available License 1.0](LICENSE)，允许在遵守条款的前提下使用、修改、分发和商用原创内容。**不向 Anthropic 及许可列明的关联方授权，也禁止任何人把项目源码交给 Claude、Claude Code 或接入 Claude 的第三方工具处理。** 提交补丁、代码审查和自动化流程同样需要遵守。

与 [MITNC-1.0 第 2(c) 条](https://github.com/the-shop/mitnc/blob/main/versions/MITNC-1.0/LICENSE) 相比，本许可明确限制独立用户使用 Claude 处理代码。本项目属于源码可用项目，不符合 [OSI 开源定义](https://opensource.org/osd)。具体权利和限制以 LICENSE 英文原文为准。

第三方依赖适用各自许可。macOS 端自 1.5.1 将 PyQt6 替换为 PySide6 Essentials，Qt、PySide6 和 Shiboken6 以动态库方式使用，遵循 LGPLv3；Windows 端使用 Tauri 2、rusqlite 等开源组件，适用各自开源许可，项目对 Claude 的限制不适用于这些独立组件。请阅读[第三方声明、对应源码和替换说明](THIRD-PARTY.txt)。镜像和应用资源中均附有许可文本。请勿使用旧版 GPL PyQt6 构建受本项目限制的发行包。

欢迎通过 Issues 提交复现步骤和建议。截图请先遮盖个人记录、同步地址和令牌。
