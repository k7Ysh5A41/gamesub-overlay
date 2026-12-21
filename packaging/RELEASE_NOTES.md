**Windows 10/11 x64 便携版** · [English](#english)

### 中文字幕乱码修复

修复了 Windows 已安装同名思源黑体时，中文台词和“路人：”等标签可能整行显示为错字或方框的问题。程序现在会避免重复加载同名字体，优先使用系统微软雅黑。未检测到冲突时继续使用随包字体。桌面字幕与 Vodka 游戏内字幕共用这项修复。

### 选择一个下载

- **正在使用 v0.3.1**　下载 [中文字体修复补丁](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubOverlay-0.3.1-zh-font-fix.zip)。从托盘退出 GameSub，把 ZIP 里的 `src` 文件夹合并到 `GameSubOverlay.exe` 所在目录，覆盖 `src\gamesub_overlay\hud_patch.py`，再启动程序。补丁只替换这一个文件，版本号仍显示 v0.3.1。已经安装同一补丁的用户无需重复操作。
- **首次安装、从其他版本升级或需要完整 v0.3.2**　下载 [v0.3.2 完整便携版](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubOverlay-0.3.2-win64.zip)。退出旧版，将完整包解压到新目录并运行 `GameSubOverlay.exe`。此包已含修复，无需另装补丁。使用[自动启停插件](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/gamesub-vodka-v1.0.0)时，若移动主程序，请更新 `mods\GameSubVodka.path.txt`。

两种方式都可以沿用已有设置和数据库。无需卸载字体、清理缓存或重新下载数据库。首次使用可以从托盘下载数据库。右键托盘 **Aa → 字幕设置与预览 → 路人** 可检查中文显示。

### 可选的游戏内字幕

[GameSubHUD 0.1.0](https://github.com/k7Ysh5A41/gamesub-overlay/releases/download/v0.3.2/GameSubHUD-0.1.0-vodka-win64.zip) 仍为实验性功能，配合 [VISE 0.9.5](https://github.com/letilav0/VISE/releases/tag/v0.9.5) 使用。已安装该插件的用户无需更换。桌面字幕和进程音频无需插件。[安装与排查](https://github.com/k7Ysh5A41/gamesub-overlay/blob/v0.3.2/plugins/vise/README.md)

便携包同时修正了 README.txt 在部分编辑器中出现多余空行的问题。下载附件均未进行代码签名，可用相应的 `.sha256` 文件校验。

### English

This release fixes garbled Chinese text when Windows already has a static Source Han Sans SC face installed. Desktop and in-game subtitles share the fix. No font removal, cache cleanup or database download is needed for existing installations.

- **Already using v0.3.1** — Exit GameSub and extract `GameSubOverlay-0.3.1-zh-font-fix.zip` beside `GameSubOverlay.exe`, merging the `src` directory. Only `src/gamesub_overlay/hud_patch.py` changes. The displayed version remains v0.3.1.
- **Full installation** — Extract `GameSubOverlay-0.3.2-win64.zip` to a new directory and launch `GameSubOverlay.exe`. The fix is included. Existing settings and databases are compatible.

The optional experimental GameSubHUD plugin remains at 0.1.0. Existing users can keep it. The archives are unsigned and include companion SHA-256 downloads.
