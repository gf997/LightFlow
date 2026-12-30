# LightFlow Windows（Tauri 2 + WebView2）

**本地优先、零注册离线可用、复用 LightFlow Web 2.0「流光 · 星轨」视觉与光影特效的轻量 Windows 桌面端。**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/1.8.0/Windows-dark.png">
  <img src="../docs/1.8.0/Windows-light.png" alt="LightFlow Windows 1.8.0 主界面（深色星海与浅色晨光自适应）" width="100%">
</picture>

[浅色晨光](../docs/1.8.0/Windows-light.png) · [深色星海](../docs/1.8.0/Windows-dark.png) · 截图使用演示数据

## 特性亮点

- **精致视觉与光影动效**：深色星海（默认）与浅色晨光双主题、随当日宇宙专注等级平滑演变的背景氛围光场、卡片微距高光跟随、30 灯星环 SVG、5 格流光充能槽及**满 5 格跨卡片金色飞光传导**、8 阶矢量宇宙等级徽章、全屏心流模式（内置 Web Audio API 温润提示音），同时提供「极简省电」一键切换。
- **本地优先 SQLite 存储**：数据保存在 `%APPDATA%\PetFlow\petflow.db`，与 LightFlow macOS 端和自托管 Cloudflare Workers 同步服务数据结构 100% 兼容，离线可用。
- **完整日常工作流与原地编辑**：工作计划 / 生活计划与嵌套进展时间线、所有计划标题 / 进展文字与时间戳 / 其他进展 / 长期待办 / 充能备注均支持写入后直接点击（或点击 `✎`）原地编辑、删除计划自动保留进展至「其他进展」、底部 `#` 快记栏、小结与明日提醒自动防抖保存、互动热力月历与一键导出全部 TXT。
- **原生 Windows 桌面集成**：基于系统内置 Edge WebView2 封装，体积轻量；支持单实例防多开、系统托盘常驻与右键「⚡ 快速充能 +1」、关闭隐藏到托盘不中断番茄钟计时，以及桌面快捷键（`Ctrl+3` 聚焦快记、`Ctrl+[` / `Ctrl+]` / `Ctrl+T` 切换日期、`Ctrl+S` 保存并同步、`Esc` 关闭浮层）。
- **可选 Cloudflare 双向云同步**：在右上角「⚙️ 云同步设置」填入自己的 Worker 地址与 `SYNC_TOKEN`，支持测试连接、手动双向同步与 30 秒自动同步。

## 从源码构建（Windows 10 / 11）

前置依赖：
- [Rust 工具链（rustup）](https://rustup.rs/)（含 MSVC 构建工具）
- Node.js 20+（用于安装 Tauri CLI 与运行前端校验）
- Windows 10/11 系统内置 Microsoft Edge WebView2 Runtime

```powershell
# 1. 运行前端校验与 Rust 单元测试
node windows-tauri/tests/verify_frontend.mjs
cd windows-tauri/src-tauri
cargo test

# 2. 安装 Tauri CLI 并打包 Windows 安装包（NSIS .exe 与 .msi）
npm install --global @tauri-apps/cli@^2
tauri build
```

构建产物位于：
- NSIS 安装包：`windows-tauri/src-tauri/target/release/bundle/nsis/`
- MSI 安装包：`windows-tauri/src-tauri/target/release/bundle/msi/`

也可通过仓库中的 GitHub Actions 工作流（`.github/workflows/windows-tauri.yml`）在云端自动构建并下载安装包。

## 许可

遵循仓库根目录的 [LightFlow Source-Available License 1.0](../LICENSE)。
