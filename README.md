<div align="center">

# GameSub Overlay

**GTA VI 的实时双语字幕工具**

电台与播客 · 同步歌词 · 路人对白 · 警用无线电

[![下载最新版](https://img.shields.io/github/v/release/k7Ysh5A41/gamesub-overlay?label=GameSub%20Overlay)](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest)
![Windows 10 / 11 x64](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-0078D4)
[![GPL 3.0](https://img.shields.io/badge/License-GPL--3.0-blue)](LICENSE)

[下载便携版](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest) · [首次使用](#首次使用) · [只采集游戏声音](#只采集游戏声音) · [Vodka 插件](#vodka-插件) · [English](#english)

</div>

GameSub Overlay 在本机将游戏声音与数据库中的音频指纹匹配，找到对应的台词、译文和时间轴。你可以只看中文、只看英文，或同时显示两种语言。能识别哪些内容取决于数据库的收录范围。

程序独立运行，无需安装 Veyra 或 Python。默认使用透明的桌面字幕窗口。需要录制或分享 `vodka.exe` 画面时，还可以选择游戏内字幕。

<table>
  <tr>
    <td width="50%"><img src="docs/images/podcast.webp" alt="电台播客画面中的双语对白"></td>
    <td width="50%"><img src="docs/images/lyrics.webp" alt="歌曲名称、歌手和逐行滚动的歌词"></td>
  </tr>
  <tr>
    <td align="center"><b>电台与播客</b>　主持人、嘉宾和广告对白</td>
    <td align="center"><b>歌曲</b>　曲名、歌手和同步歌词</td>
  </tr>
  <tr>
    <td><img src="docs/images/police-dispatch.webp" alt="按时间排列的警用无线电通话"></td>
    <td><img src="docs/images/police-card.webp" alt="嫌疑人特征、武器和增援信息"></td>
  </tr>
  <tr>
    <td align="center"><b>警频字幕</b>　按顺序显示调度员与警员的通话</td>
    <td align="center"><b>警情卡片</b>　汇总嫌疑人特征、武器和增援情况</td>
  </tr>
</table>

## 首次使用

1. 在 [GitHub 发行页](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest) 下载文件名以 `GameSubOverlay-` 开头、以 `-win64.zip` 结尾的主程序。将整个压缩包解压到可写目录，双击 `GameSubOverlay.exe`。设置入口在 Windows 通知区域的 **Aa** 图标，右键即可打开。
2. 按下表选择数据库，等待首次准备完成。程序包与数据库分开提供。
3. 以窗口化或无边框窗口模式运行游戏。右键 **Aa → 叠加位置**，选择自动跟随或指定游戏窗口。
4. 游戏中打开电台。默认启用**电台**和**歌曲**，需要路人对白或警用无线电时，在 **识别库** 勾选**路人**或**警频**。这两项会增加 CPU 和内存占用。

### 选择数据库

| 使用场景 | 启动向导中的选项 | 下载量与空间 |
| --- | --- | --- |
| 已有 GameSub 数据库 | **选择文件夹…**，选中含 `resources.json` 的数据库根目录 | 可以沿用原库 |
| 首次使用，想识别电台、歌曲、路人和警频 | **下载并校验数据库…** | 下载约 2.2 GB，预留 12 GB |
| 需要更新的警频数据和剧情歌词 | **完整数据库与剧情歌词…** | 下载约 4.67 GiB，预留 14 GiB |

标准库来自 [LocalizationPlus 数据库发行页](https://github.com/liusihang/Veyra-LocalizationPlus/releases?q=localizationplus-db)。下载中断后，重新选择相同的存放目录即可续传。若在准备阶段中断，请选择新生成的数据库目录。

完整版会校验 [Veyra 2.2.5.9](https://github.com/liusihang/Veyra-LocalizationPlus/releases/tag/v2.2.5.9) 的三个分卷，仅提取数据到新目录，保留旧库。不同显卡均可使用这些数据。后续可在 **更新** 菜单中分别检查字幕、识别指纹和 HUD 更新。

## 只采集游戏声音

Windows 10 版本 2004（内部版本 19041）及以上和 Windows 11 支持按进程采集。桌面字幕模式也可使用这项功能。

1. 在 **Aa → 叠加位置** 选择游戏窗口，例如 **跟随窗口：vodka.exe**。
2. 在 **音频来源** 选择 **跟随叠加窗口（仅该进程及其子进程）**。
3. 打开托盘菜单查看声音状态。显示 `vodka.exe (PID …)` 时，采集范围是该进程及其子进程。游戏关闭后采集暂停，窗口重新出现时自动恢复。

若状态显示扬声器或耳机名称，程序正在采集该输出设备的混音，浏览器或聊天软件也可能被录入。选择**整个显示器**、手动指定播放设备或使用较早的 Windows 版本时，采用设备混音。

## Vodka 插件

两个插件可以独立使用。只想看桌面字幕的用户可跳过本节。

| 目标 | 下载 | 安装位置与用途 |
| --- | --- | --- |
| 随游戏启动和退出 | [GameSubVodka](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/gamesub-vodka-v1.0.0) | 将 `mods` 合并到游戏目录，按[自动启停说明](plugins/vodka/README.md)填写主程序路径。只关闭由插件启动的 GameSub 实例。 |
| 在游戏画面内绘制字幕 | [GameSubHUD](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest)（实验性） | 下载 `GameSubHUD-…-vodka-win64.zip`，配合 [VISE 0.9.5](https://github.com/letilav0/VISE/releases/tag/v0.9.5) 安装到 `plugins`。参见[游戏内字幕说明](plugins/vise/README.md)。 |

在 **Aa → 叠加位置** 勾选 **通过 VISE 在 Vodka 内绘制字幕**。看到 **VISE：游戏内绘制中** 后，先录制一小段 `vodka.exe` 并回放，确认录屏软件能采集到字幕。部分工具会在字幕绘制前取帧。取消勾选或插件断开后，程序恢复桌面字幕。

## 字幕设置与排查

| 需要做什么 | 操作 |
| --- | --- |
| 切换双语、译文或原文 | **字幕显示 → 文字**，选择**双语**、**译文优先**或**仅原文** |
| 分别设置界面和字幕语言 | **语言 → 界面** 或 **语言 → 字幕**。未收录译文的内容会显示英文原文 |
| 调整字号、颜色和时间 | 打开**字幕设置与预览**检查效果。字幕过早或过晚时，调整**字幕时差** |
| 移动单个字幕区域 | 在**字幕显示**中打开 HUD 布局编辑器，保存 `hud-layout.json`，通过**使用自定义布局文件…**载入 |
| 没有字幕 | 先用**字幕设置与预览**检查显示，再确认托盘中的窗口、声音、数据库和识别库。独占全屏可能遮住桌面字幕 |
| 中文整行错字或出现方框 | 升级到 v0.3.2 或更高版本。仍在使用 v0.3.1 时也可安装[单文件字体补丁](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubOverlay-0.3.1-zh-font-fix.zip)，无需重下数据库 |
| 查看日志 | 按 `Win + R`，输入 `%APPDATA%\GameSubOverlay\overlay.log`。分享前请检查日志中的个人路径和设备信息 |

**升级主程序**时，先从托盘退出旧版，将新版完整解压到新目录。设置和数据库可以沿用。使用自动启停插件时，若主程序路径改变，请同步更新 `mods\GameSubVodka.path.txt`。发行包未进行代码签名，可用同名 `.sha256` 文件校验。

## English

GameSub Overlay matches GTA VI audio against a local fingerprint database and displays timed subtitles for radio, podcasts, music, pedestrians and police dispatch. The portable app runs on Windows 10/11 x64 and includes its own Python runtime.

1. Download the **GameSubOverlay** Windows ZIP from [Releases](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest). Extract the entire archive and run `GameSubOverlay.exe`.
2. Select an existing GameSub database or choose **Download and verify…**. Allow 12 GB free for the standard database or 14 GiB for **Full database and story lyrics…**.
3. Right-click **Aa** in the system tray. Choose the game under **Overlay position**, then select **Follow overlay window** under **Audio source** to capture only the game process and its children on Windows build 19041 or later.
4. Radio and songs are enabled by default. Enable pedestrians and police under **Recognition libraries**. Use **Language** to select the interface and subtitle languages independently.

Desktop subtitles work without plugins. GameSubVodka handles automatic startup and shutdown. The optional GameSubHUD plugin draws subtitles in Vodka through VISE. Check a short recording before sharing your game.

## 开发与致谢

[开发与构建](docs/DEVELOPMENT.md) · [上游适配记录](docs/VEYRA-0.3.md) · [历史性能测试](docs/BENCHMARK.md) · [参与翻译](translations/README.md)

本项目从 [jimokulou2-ops/gamesub-overlay](https://github.com/jimokulou2-ops/gamesub-overlay) v0.2.2 延续开发。识别引擎、原生检索库、HUD 和字幕数据来自 [Veyra-LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus)，其上游为 [Veyra-NRVideo](https://github.com/Likely7/Veyra-NRVideo)。当前同步版本记录在 [UPSTREAM.json](upstream/UPSTREAM.json)。

代码按 [GPL-3.0](LICENSE) 发布。项目使用 Qt / PySide6、OpenCC、NumPy、SciPy、Numba、PyAudioWPatch 等组件。详见[来源与许可](NOTICE.md)及[字体许可](upstream/hud/fonts/README.md)。便携包中附有 Python 和依赖项的许可证。

本项目与 Rockstar Games、Take-Two Interactive 及 Veyra 官方均无关联。
