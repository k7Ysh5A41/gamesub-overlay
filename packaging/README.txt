GameSub Overlay {version}
========================

[中文] GTA VI 音纹识别字幕叠加层：听游戏声音，自动显示电台、歌曲、路人对话和警方电台的字幕。

使用方法
1. 把整个压缩包解压到一个文件夹（路径不要太深，不要放在 Program Files 里）。
2. 双击 GameSubOverlay.exe。程序在屏幕右下角的托盘里（“Aa”图标），没有命令行窗口。
3. 第一次运行会提示准备数据库：
   选择“下载并校验数据库…”，指定一个存放新库的父目录。下载中断后选择同一父目录可续传。
   标准库下载约 2.2 GB，自动准备后约 7 GB，请预留 12 GB。
   想用新版警频和剧情歌词，请改选“完整数据库与剧情歌词…”，预留 14 GiB。
   该选项下载 Veyra 2.2.5.9 的三个分卷（共约 4.67 GiB），仅提取数据，保留原库。无需安装播放器。
   如果已有四库，直接点击“选择文件夹…”并选择数据库目录。
4. 游戏请用“窗口化”或“无边框窗口”。独占全屏时叠加层会被游戏盖住。
5. 右键托盘图标可以开关识别库、调整字幕位置和大小、选择语言和音频设备。
   Windows 10 版本 2004（内部版本 19041）及以上，在“叠加位置”指定窗口即采集该进程及子进程的声音。
   窗口关闭后暂停，重新出现时恢复。可在“音频来源”改选播放设备。旧系统或“整个显示器”使用设备混音。
   可在托盘确认音频来源是否显示游戏进程名及 PID。进程音频和桌面字幕无需安装 VISE。
   可选的 GameSubHUD 插件可从同一发行页单独下载。安装 VISE 和该插件后，在“叠加位置”切换“通过 VISE 在 Vodka 内绘制字幕”。
6. 在托盘中打开 HUD 布局编辑器，在浏览器中保存 hud-layout.json，再通过“使用自定义布局文件…”导入。
7. 在“更新”菜单中单独检查字幕、识别指纹和 HUD。若没有匹配的指纹补丁，可使用完整数据库。

常见问题
- 程序尚未进行代码签名。请从本仓库发行页下载，并用同名 .sha256 文件核对压缩包。
- 设置保存在 %APPDATA%\GameSubOverlay；删除程序文件夹即可卸载。

[English] Audio-fingerprint subtitle overlay for GTA VI: it listens to the game and shows subtitles
for radio, songs, pedestrians and police radio.

How to use
1. Extract the whole ZIP into a folder (not under Program Files).
2. Double-click GameSubOverlay.exe. It lives in the notification area (the "Aa" icon), with no console window.
3. On the first start it asks for the database:
   Choose "Download and verify…" and select a parent directory. Choose it again to resume a download.
   The standard download is about 2.2 GB (7 GB prepared). Keep 12 GB free.
   For updated police data and mission lyrics choose "Full database and story lyrics…". Keep 14 GiB free.
   This downloads three Veyra 2.2.5.9 parts (4.67 GiB total) and extracts just the data into a new folder.
   If already installed, use "Choose folder…" to select the existing database.
4. Run the game in windowed or borderless mode; exclusive fullscreen covers the overlay.
5. Right-click the tray icon for libraries, subtitle position and size, languages and the audio device.
   On Windows 10 version 2004 (build 19041) or later, choose a window in Overlay position to hear only its process tree.
   Capture waits if the window closes. Use Audio source to switch to a playback device.
   Older Windows versions and Whole monitor use the playback device mix.
   The audio status shows the process name and PID. Desktop subtitles and process audio work without VISE.
   The optional GameSubHUD plugin is available on the same release page. After installing it and VISE,
   toggle "Draw inside Vodka with VISE" under Overlay position.
6. Open the HUD layout editor in the tray menu. Save hud-layout.json, then select "Use a custom layout file…".
7. Check subtitles, fingerprints and HUD separately in Updates. Fingerprint patches require a matching database.

Notes
- The app is unsigned. Download it from our GitHub releases and verify the ZIP against its .sha256 file.
- Settings are stored in %APPDATA%\GameSubOverlay. To uninstall, delete this folder.

Source code, issues and translations: https://github.com/k7Ysh5A41/gamesub-overlay
License: GPL-3.0 (see LICENSE and NOTICE.md). Third-party licenses are in runtime\LICENSE.txt and in the
*.dist-info folders under libs.
