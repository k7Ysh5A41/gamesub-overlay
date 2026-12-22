## PV GameSub 1.1.4

适用于原生 PengVIn 的 SteamOS x86-64 用户。下载 **PV-GameSub-1.1.4-linux-x86_64.zip**，内含插件、运行环境、设置界面和源码。字幕数据库单独下载或导入。Windows 用户请继续使用 [GameSub Overlay 0.3.2](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/v0.3.2)。

### 安装与升级

1. 普通桌面模式下退出 PV、GameSub 设置和 Steam。将外层 ZIP 解压到主目录，保留 `runtime.zip`。
2. 在 `PV-GameSub` 文件夹打开终端，运行 `bash Install.sh`，无需 sudo。已有设置、数据库和当前字幕语言模式会保留。
3. 回到游戏模式，打开 **PV GameSub 字幕设置**。按 **Y** 选择数据库。默认启用电台和音乐，需要路人或警用频道时先在 **识别与声音** 开启相应选项，再下载或导入对应库。
4. 在 **字幕样式 → 双语字幕** 切换原文与译文对照。按 **X** 预览，**B** 或 **F10** 保存退出。使用原来的游戏入口即可。

### 本版内容

- 电台、歌曲、路人和警用播报均支持双语。修复侧边歌词字体上下压扁的问题，保留单语选择和独立的警情卡开关。
- 直接在 PV 画布绘制字幕，动画按 60 Hz 调度。实际刷新受游戏帧率和系统负载影响。
- 优先读取当前 PV 进程的 PipeWire 播放流，无法确认连接时回退到 APU 音频回调。支持标准四库、剧情歌词分卷和只读外部数据库。
- 需要原生 Steam、系统 Python 3.11 及以上和支持 ABI 1.4 音频回调与画布的 PengVIn。安装器不会切换 PV 更新通道或改动 HDR 插件。

[详细操作与卸载](https://github.com/k7Ysh5A41/gamesub-overlay/blob/linux-pv-v1.1.4/linux/pv/README.txt) · [构建与验证](https://github.com/k7Ysh5A41/gamesub-overlay/blob/linux-pv-v1.1.4/linux/README.md)

### English

This release targets native PengVIn on SteamOS x86-64. Exit Steam and PengVIn in desktop mode, extract the outer ZIP and run `bash Install.sh` from `PV-GameSub`. Keep `runtime.zip` intact. Open **PV GameSub 字幕设置** in Steam, select **偏好设置 → 界面语言 → English** and press **Y** to select your database. Enable **Subtitles → Bilingual subtitles** to show translated and original text together. Existing settings and data are preserved. Windows downloads and the Windows updater remain independent.
