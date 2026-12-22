# GameSub Overlay

**给 GTA VI 里的声音配上字幕。** 在车里听电台访谈或跟着歌曲看逐行歌词，走到街上看路人对白，追逐时读警用频道的播报和警情卡。可以只看译文、只看原文，也可以上下两行对照。

[Windows 使用指南](#windows)　·　[SteamOS 使用指南](#steamos)　·　[数据库怎么选](#data)　·　[常见问题](#help)　·　[English](#english)

| 运行环境 | 下载完整安装包 | 从哪里打开设置 |
| --- | --- | --- |
| Windows 10 / 11 x64 | [GameSub Overlay 0.3.2 · 便携版](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubOverlay-0.3.2-win64.zip) | 右键任务栏通知区域的 **Aa** |
| Linux x86-64 · SteamOS 原生 PengVIn | [PV GameSub 1.1.4 · 原生模组](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/linux-pv-v1.1.4/PV-GameSub-1.1.4-linux-x86_64.zip) | Steam 库里的 **PV GameSub 字幕设置** |

两个平台分别编号。下载页面提供 [Windows 校验文件](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/v0.3.2) 和 [Linux 校验文件](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/linux-pv-v1.1.4)。请解压完整安装包，GitHub 自动生成的 Source code 不含运行环境。

![游戏中电台访谈的双语字幕效果](docs/images/podcast.webp)

[查看滚动歌词](docs/images/lyrics.webp)　·　[查看警用播报](docs/images/police-dispatch.webp)　·　[查看警情卡](docs/images/police-card.webp)

## 先听一段电台

第一次使用，保留默认开启的电台和歌曲即可。准备好数据库后，找一段连续的电台节目，让它播放几秒。GameSub 在本机用音频指纹查找对应的节目和播放位置，再按时间轴显示文字。数据库没有收录的内容不会自动转写。

<a id="windows"></a>
### Windows

1. 解压到可写目录，双击 `GameSubOverlay.exe`。看到托盘中的 **Aa** 后，在首次启动向导中下载数据库，或选中已有数据库的根目录。
2. 以窗口化或无边框模式进入游戏。右键 **Aa → 叠加位置**，选中实际游戏窗口。使用 Vodka 时，选择 `vodka.exe`。
3. 打开 **音频来源 → 跟随叠加窗口**。状态栏出现程序名和 PID，表示正在采集该进程及其子进程的声音。此模式支持 Windows 10 构建 19041 及以上和 Windows 11。若显示设备名称，该设备播放的其他声音也会进入识别。
4. 打开 **语言 → 字幕** 选择译文语言，再到 **字幕显示 → 文字** 选择 **双语**。在 **字幕设置与预览** 里调整大小、颜色和时差。

**使用 Vodka 时，可以单独选装以下功能。** 桌面字幕和按进程采集都可以直接使用。

| 想要的效果 | 组件 | 设置方法 |
| --- | --- | --- |
| 跟着游戏启动和退出 | [GameSubVodka](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/gamesub-vodka-v1.0.0) | [把插件放进 mods 并指定主程序位置](plugins/vodka/README.md) |
| 将字幕画进游戏画面 | [GameSubHUD 0.1.0](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubHUD-0.1.0-vodka-win64.zip) · 实验性 | [按说明安装 VISE 0.9.5 和插件](plugins/vise/README.md)，在 **叠加位置** 开启游戏内绘制。录制前先回放一段短片确认字幕可见 |

<a id="steamos"></a>
### SteamOS 与 PengVIn

适用于原生 Steam、KDE 桌面和支持模组 ABI 1.4 音频回调与画布的 PengVIn。插件在 PV 启动时载入，字幕直接画在游戏里。无需 Proton 或额外的桌面字幕窗口。

1. 切到普通桌面，退出游戏、PV 启动器和 Steam。把压缩包解压到主目录下，保留内层 `runtime.zip`。在 `PV-GameSub` 文件夹打开终端，以普通用户执行 `bash Install.sh`。
2. 回到游戏模式，在 **非 Steam 游戏** 中打开 **PV GameSub 字幕设置**。按 **Y** 进入 **数据库**，选择 **下载已启用的库**。也可以直接引用已经初始化的库。
3. 转到 **字幕样式**，把 **字幕语言** 设为简体中文或繁體中文，按 **A** 切换 **双语字幕**。按 **X** 可以预览，按 **B** 或 **F10** 保存并退出。
4. 从原来的 PV 入口启动游戏。插件优先读取当前 PV 进程的 PipeWire 播放流，无法确认音频连接时使用 PV 的 APU 回调。无需开启麦克风或桌面混音。

**升级**时退出相关程序，解压新包并再次运行 `bash Install.sh`。已有设置和数据库会保留，包括当前的单语或双语选择。[手柄操作、离线导入、卸载和目录位置](linux/pv/README.txt)

<a id="data"></a>
## 数据库怎么选

程序包和字幕数据库单独提供。已下载的数据可以复用。识别时使用本地文件，下载和更新才需要联网。

| 你已有的内容或想看的字幕 | 选择方法 | 下载和空间 |
| --- | --- | --- |
| 已经用过 GameSub | 选中直接包含 `resources.json` 的已初始化目录。引用外部盘时，游戏期间保持挂载 | 无需重复下载 |
| 只听电台和歌曲 | SteamOS 在 **识别与声音** 保留默认两项，下载已启用的库 | 合计约 87 MB |
| 电台、歌曲、路人和警用频道 | Windows 选 **下载并校验数据库**。SteamOS 开启四项后下载，已有的可跳过 | 标准四库约 2.2 GB，建议预留 12 GB |
| 还需要剧情剪辑的歌词时间轴 | 选择 **完整库与剧情歌词**。三个分卷全部校验后提取数据 | 约 4.67 GiB，建议预留 14 GiB |

**有库还需开启对应识别。** 路人和警用频道默认关闭。Windows 在 **Aa → 识别库** 勾选，SteamOS 在 **识别与声音** 开启。两项都会增加处理器和内存占用。

只有四个原始 ZIP 时，在 SteamOS 的 **数据库 → 从文件夹导入 ZIP** 中选择存放它们的文件夹，保留原始文件名。也可先在 Windows 运行 Linux 包内的 `Download-DB.cmd`，选 `3` 下载标准四库，再把 `GameSub-DB` 文件夹交给 SteamOS 导入。

<a id="help"></a>
## 从画面判断问题

| 看到的情况 | 先检查什么 |
| --- | --- |
| 预览正常，进游戏没有字幕 | 预览使用示例内容。先确认有音频输入和已加载的库，再试一段已收录的电台节目。Windows 检查托盘中的窗口和 PID，SteamOS 查看 **运行诊断** |
| 能看歌词，却没有警用播报 | 确认警务库已完成索引，并开启警务识别。警情卡有独立的显示开关 |
| 开了双语却只有一行 | 检查字幕语言和译文是否存在。只有一种文本或两种文本相同时只显示一行 |
| Windows 桌面能看见，游戏里看不见 | 检查是否跟随了启动器窗口，改选游戏进程。独占全屏时试用无边框窗口 |
| Windows 中文变成错字或方框 | 使用 0.3.2 完整包。保留 0.3.1 的用户可单独安装[字体补丁](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/v0.3.2) |
| SteamOS 没有加载提示 | 检查 PV 日志里是否出现 `GameSubPV`，确认当前 mods 目录和 ABI。仅打开设置时显示“未连接”属于正常情况 |

反馈问题时，请写明平台、版本、已启用的库和出现问题的声音类型。Windows 日志在 `%APPDATA%\GameSubOverlay\overlay.log`。SteamOS 可从 **运行诊断 → 导出诊断 ZIP** 保存记录。分享前请检查里面的本机路径和设备信息。

<a id="english"></a>
## English quick start

GameSub matches game audio against a local fingerprint database. It displays timed subtitles for radio and podcasts, songs, pedestrians and police dispatch. Coverage depends on the recordings and translations in your database.

- **[Windows x64](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/v0.3.2)** — Extract the full win64 ZIP and run `GameSubOverlay.exe`. Choose a database in the setup wizard. Right-click **Aa** in the system tray, select the game window under **Overlay position**, then select **Follow overlay window** under **Audio source**. Choose **Bilingual** in the subtitle text options.
- **[SteamOS x86-64](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/linux-pv-v1.1.4)** — Exit Steam and PengVIn in desktop mode. Extract the complete archive, keep `runtime.zip` intact and run `bash Install.sh` inside `PV-GameSub` without sudo. Open **PV GameSub 字幕设置** in the Steam library. To switch the interface to English, go to **偏好设置 → 界面语言**. Press **Y** to download or import data. Select **Subtitles → Bilingual subtitles**, save and launch PengVIn as usual.
- **Existing data** — Select the initialized folder containing `resources.json`. Radio and music are enabled by default. Enable pedestrian and police recognition separately. For mission lyrics choose the full three-part database.

## 参与开发

[构建 Windows 便携版](docs/DEVELOPMENT.md) · [构建并测试 Linux 模组](linux/README.md) · [贡献翻译](translations/README.md) · [上游版本记录](upstream/UPSTREAM.json)

本项目从 [jimokulou2-ops 的 GameSub Overlay](https://github.com/jimokulou2-ops/gamesub-overlay) v0.2.2 延续开发。音频指纹引擎、原生检索库、字幕界面与数据库来自 [Veyra-LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus)，其上游为 [Veyra-NRVideo](https://github.com/Likely7/Veyra-NRVideo)。

项目采用 [GPL-3.0](LICENSE)。参阅[第三方组件](NOTICE.md)、[字体许可](upstream/hud/fonts/README.md)和 [Linux 运行库来源](linux/pv/SOURCES.md)。本项目独立维护，与 Rockstar Games、Take-Two Interactive 及 Veyra 官方均无隶属关系。
