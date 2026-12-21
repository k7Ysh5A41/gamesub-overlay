**Windows 10/11 x64 便携版** · [English instructions](#english)

### 下载与升级

下载下方的 **GameSubOverlay-0.3.0-win64.zip**，完整解压到新目录，双击 `GameSubOverlay.exe`。右键托盘「Aa」可选择识别库、音频来源和字幕语言。建议使用窗口化或无边框窗口。

- **已有 Beta 版**　先从托盘退出旧版。Beta 版内部版本号同为 0.3.0，请手动下载本次完整包。已有数据库和个人设置可以沿用，无需重新下载完整库。
- **首次安装**　数据库单独下载。标准四库约 2.2 GB，请预留 12 GB。需要新版警频和剧情歌词时，选择「完整数据库与剧情歌词…」，下载约 4.67 GiB，请预留 14 GiB。程序只提取数据，无需安装 Veyra 或 Python。
- **Vodka 用户**　[自动启停插件](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/gamesub-vodka-v1.0.0)单独提供。若更换主程序目录，请同步修改 `mods\GameSubVodka.path.txt`。

### 主要变化

- 同步 [Veyra-LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus/tree/e30a697dae96af9f653718d1da785b0ba8f20e1b) 的警频识别、警情卡、剧情歌词和多语言资源支持，增加立体声过滤选项。
- 警情卡在 30 秒无新情报时收起。按音频时间连续 120 秒无有效更新时，清除本轮警情和识别历史。
- 界面短暂卡顿不会耗尽音频处理超时。识别进程持续不响应时，分别等待 5、15、30 秒重试，最多三次。
- 支持数据库断点续传、SHA-256 校验、独立更新字幕、识别指纹和 HUD。指纹增量更新需要上游提供匹配的补丁。
- 可从托盘预览字幕设置、打开布局编辑器并导入自定义布局。

程序尚未进行代码签名。可用下方同名 `.sha256` 文件核对 ZIP。真实游戏中的识别率和延迟仍会受音频设备与游戏混音影响。

### English

Download **GameSubOverlay-0.3.0-win64.zip** for Windows 10/11 x64. Quit the previous version, extract the full ZIP into a new folder and run `GameSubOverlay.exe`. Beta users should upgrade manually because the internal version is also 0.3.0. Existing settings and databases can be reused.

The database is separate. Choose **Download and verify…** for the standard libraries (2.2 GB, allow 12 GB free) or **Full database and story lyrics…** for the updated police data and mission lyrics (4.67 GiB, allow 14 GiB free). No separate player or Python installation is required.

This release adds police incident expiry, recovery from recognition stalls, mission lyrics, stereo filtering, per-component updates and a HUD layout editor. The optional Vodka plugin is distributed separately. The app is unsigned. Verify the archive against its companion SHA-256 file.
