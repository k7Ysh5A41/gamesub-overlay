**Windows 10/11 x64 便携版** · [English](#english)

### 下载与升级

- **[GameSubOverlay-0.3.1-win64.zip](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.1/GameSubOverlay-0.3.1-win64.zip)** 包含主程序、桌面字幕和进程音频采集。使用这三项功能只需下载此包。
- **[GameSubHUD-0.1.0-vodka-win64.zip](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.1/GameSubHUD-0.1.0-vodka-win64.zip)** 是可选的 Vodka 游戏内字幕插件（实验性），需配合 [VISE 0.9.5](https://github.com/letilav0/VISE/releases/tag/v0.9.5) 使用。

先退出旧版，将主程序完整解压到新目录，运行 `GameSubOverlay.exe`。已有设置和数据库可以沿用，首次使用可从托盘下载数据库。无需再安装 v0.3.0 测试补丁。若使用[自动启停插件](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/gamesub-vodka-v1.0.0)，移动主程序后记得更新 `mods\GameSubVodka.path.txt`。

### 只采集游戏声音

1. 进程音频采集的最低 Windows 内部版本从测试版的 20348 下调到 19041（Windows 10 版本 2004）。
2. 右键托盘 **Aa → 叠加位置**，选择游戏窗口。自动跟随现在也能识别 `vodka.exe`。在 **音频来源** 选择 **跟随叠加窗口（仅该进程及其子进程）**，托盘状态会显示程序名和 PID。
3. 窗口关闭时暂停采集，重新出现时自动连接。选择“整个显示器”、手动选择播放设备或使用更早的系统时，采集设备混音。

### 切换字幕显示方式

桌面字幕无需额外插件。要在 Vodka 内绘制字幕，请安装 VISE 的 Windows Runner Bundle，将插件包里的 `plugins` 文件夹合并到 `vodka.exe` 所在目录，并在启动器中启用 `GameSubHUD.asi`。在 **叠加位置** 勾选或取消 **通过 VISE 在 Vodka 内绘制字幕** 即可切换。插件失去响应时恢复桌面字幕。[安装与排查](https://github.com/k7Ysh5A41/gamesub-overlay/blob/v0.3.1/plugins/vise/README.md)

插件已通过 Windows 模拟宿主测试，尚未在真实游戏中验证。部分录屏或分享软件可能在字幕绘制前取帧，请先试录确认。两个包均未进行代码签名，可用对应的 `.sha256` 文件校验。

### English

Download **GameSubOverlay-0.3.1-win64.zip** for the full portable app. Quit any older version, extract to a new directory and launch `GameSubOverlay.exe`. Existing settings and databases can be reused. The first-run database download is separate.

Windows 10 version 2004 (build 19041) and later can capture just the selected window's process tree. Select the game under **Overlay position**, then choose **Follow overlay window** under **Audio source**. Check the executable name and PID in the tray menu. Automatic detection now includes `vodka.exe`.

**GameSubHUD-0.1.0-vodka-win64.zip** is an optional experimental VISE plugin for in-game subtitles. Install VISE 0.9.5, copy the included `plugins` folder into the directory containing `vodka.exe` and enable it in the launcher. Toggle **Draw inside Vodka with VISE** under **Overlay position**. Desktop subtitles and process audio work independently of VISE. The plugin was tested with a simulated Windows host. Check a short recording before streaming, as some capture tools sample the frame before the HUD is drawn. Both archives are unsigned and include companion SHA-256 downloads.
