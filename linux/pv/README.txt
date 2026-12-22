PV GameSub 1.1.4
SteamOS · x86-64 · PengVIn 原生模组

安装前

你需要能正常运行游戏的原生 PengVIn，以及 SteamOS 桌面上的原生 Steam 客户端。模组使用 PV ABI 1.4 的音频回调和画布。它只给当前用户安装，保留 PV 启动方式、更新通道和图形设置。安装程序需要系统 Python 3.11 或更新版本，程序自带识别和绘制所需的 Python 运行库。主目录预留约 1 GiB，另计下载包和数据库占用。

安装或升级

1. 在普通桌面退出游戏、PV 启动器和字幕设置。从 Steam 菜单彻底退出 Steam，让安装器能写入快捷方式。
2. 将完整的 PV-GameSub 文件夹解压到主目录。保留内层 runtime.zip。打开有 Install.sh 的文件夹，右键在此处打开终端，执行

   bash Install.sh

3. 返回游戏模式，打开「非 Steam 游戏 → PV GameSub 字幕设置」。保持强制兼容工具关闭。左上角应显示 1.1.4。
4. 按 Y 到「数据库」，选择「下载已启用的库」。首次使用默认开启电台和歌曲。已有数据库的用户可参考下方的导入方法。
5. 回到主列表按 B 或 F10 保存退出，再使用原本的 PV 游戏入口。进入游戏后，先听一段已收录的电台内容。插件在本地查找音频指纹和对应时间轴，未收录的对白没有字幕。

已有安装的用户也可以按上述步骤升级。安装器替换程序和模组，沿用已安装的数据库、设置与快捷方式。升级保留当前语言模式。自定义过 PV_MODS_DIR 或 PV_STEAM_USER 时请沿用原值。

选哪种数据库

• 已有完整目录。选择「数据库 → 使用已有 GameSub 目录」，选到直接包含 resources.json 的那一层。外部目录保持只读，游戏期间必须一直挂载。仅有 prepare-needed.txt 的目录需先完成初始化，或改用 ZIP 导入。
• 在线下载。在「识别与声音」开启所需内容，再到「数据库」选择「下载已启用的库」。已就绪的库会跳过。标准 ZIP 支持续传，按 B 取消后可再次选择下载。
• 从 Windows 准备标准库。运行随包的 Download-DB.cmd，选 1 下载电台和音乐，选 2 加入路人，选 3 下载四库。在 SteamOS 选择「数据库 → 从文件夹导入 ZIP」，选中 GameSub-DB 文件夹。保留压缩包原名。已有原始 ZIP 的用户可以跳过下载步骤。
• 标准库的电台约 36 MB，音乐约 51 MB，路人约 83 MB，警务约 2 GB。警务库需要解压、建索引并校验，建议预留 12 GB。标准库镜像见
  https://github.com/jimokulou2-ops/gamesub-overlay/releases/tag/localizationplus-db-2026.12.7
• 剧情歌词需要完整库。选择「完整库与剧情歌词」下载三个分卷，合计约 4.67 GiB，建议预留 14 GiB。也可在 Windows 运行 Download-DB.cmd 选 4，将 GameSub-Full 文件夹交给「导入完整库三分卷」。保留 .001、.002 和 .003 的原名。程序校验并提取数据，不运行分卷内的播放器。标准库可继续保留。
• 在「数据库」中还可检查字幕、音频指纹或 HUD 更新。字幕更新以当前字幕语言为准。HUD 更新会加载上游版本的 QML 和 JS，确认来源后再安装。可选择「恢复内置 HUD」。更新指纹中断时选择「恢复中断的指纹更新」。引用外部库时先切回本机库再更新。

手柄和键盘

• LB / RB 或 Q / E 切页。方向键或左摇杆选择，左右调整，A 或回车确认。LT / RT 大步调节数值。Y 进入数据库，X 打开预览，左右切场景。B 或 Esc 返回，主列表按 B 或 F10 保存退出。
• 「字幕样式」第一项「双语字幕」适用于歌词、路人、警用播报和电台。选择简体中文或繁體中文作为字幕语言即可对照译文与原文。只有一份文字或两者一致时只显示一行。关闭双语后可切换译文优先或仅原文。字幕时间偏移为正时提前显示。
• 「歌词与警务」可单独改歌词大小、位置和警情卡显示。警用播报的字幕和警情卡分别控制。预览仅演示样式，无法验证音频识别。
• 「画面与布局」可改渲染高度、透明度与画幅限制。自定义布局优先于预设的位置。支持导入 hud-layout.json，手动调整后按 X 预览。想恢复预设位置时选择「取消自定义布局」。
• 修改语言、音源或数据库后会重新启动识别。切回游戏后需要重新匹配当前内容。

使用中的声音和画面

插件优先读取当前 PV 进程的 PipeWire 播放流，核对进程与音频连接后读取前左、前右和中置声道。需要 pw-dump、pw-cat 和 WirePlumber。无法确认连接时使用 PV 的 APU 解码回调。识别不改变原来的播放声道，不会自动选择麦克风或全桌面混音。默认不保存声音。

侧边歌词按画布比例绘制，动画目标为每秒 60 次刷新。游戏基础帧率、画布接收速度和本机负载都会影响可见帧率。警务和路人识别会额外占用 CPU 和内存，不需要时可以关闭。

排查

1. PV 没有运行时设置里显示「未连接」是正常的。若进入游戏仍未连接，先在 PV 日志中搜索 GameSubPV，确认实际使用的 mods 目录及 ABI 支持。
2. 能看到加载提示时，到「运行诊断」检查输入状态、已加载的库和识别事件。只缺某类字幕时检查对应的开关和数据库。歌曲漏识别时可尝试关闭「电台与歌曲立体声筛选」。警务进程冷启动超时可尝试在识别进程内搜索警频。
3. 「运行诊断 → 导出诊断 ZIP」可选一个可写目录。诊断含最近的状态和日志，不含音频与数据库。分享前请检查个人路径。WAV 录音默认关闭，手动开启后每分钟可能产生约 35 MB，测试结束请关闭。
4. 手动检查下载需要 curl、CA 证书和 OpenSSL 3。系统还需 SDL2、Cairo、Pango、SQLite、Opus 和支持中文的字体。

安装路径和维护

程序和设置入口   ~/.local/share/PengVIn/GameSub/program/
默认模组位置     ~/.local/share/PengVIn/mods/GameSubPV/
配置             ~/.config/PengVIn/GameSub/settings.json
本机数据库       ~/.local/share/PengVIn/GameSub/databases/
上次会话         ~/.local/share/PengVIn/GameSub/state/last.json
识别日志         ~/.local/share/PengVIn/GameSub/state/bridge.log
下载日志         ~/.local/share/PengVIn/GameSub/state/database.log

模组目录自定义时，将 PV_MODS_DIR 设为实际 mods 目录的绝对路径。多账号无法自动确定时，将 PV_STEAM_USER 设为 Steam userdata 下的数字账号目录名。修改快捷方式前，安装器会在 shortcuts.vdf 旁保存原文件的副本。

仅校验安装包，在解压目录执行 bash Install.sh --verify。
卸载时退出 Steam、字幕设置及 PV，执行 bash Uninstall.sh。移除程序、插件和当前账号的设置入口，保留设置、数据库、诊断和录音。

源码、构建与授权见 SOURCES.md、NOTICE.md、LICENSE 和各依赖的许可证。

English

Exit Steam, PengVIn and GameSub in desktop mode. Extract the outer archive into your home directory, keep runtime.zip intact and run bash Install.sh without sudo. Open PV GameSub 字幕设置 from your Steam library and change 偏好设置 → 界面语言 to English. Press Y to manage databases. Select the folder containing resources.json or download the enabled libraries. Enable bilingual subtitles on the Subtitles tab, save with F10 and launch PengVIn as usual. To remove the mod, exit Steam and PengVIn and run bash Uninstall.sh. Personal settings and databases are retained.
