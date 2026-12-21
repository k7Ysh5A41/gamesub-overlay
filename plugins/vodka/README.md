# GameSubVodka

Windows x64 原生插件，适用于 [Vodka](https://github.com/skuza-oss/vodka) 和 [GameSub Overlay](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest)。插件包不包含游戏、Vodka、GameSub 主程序或数据库。

## 安装

1. 退出游戏和手动启动的 GameSub。将压缩包里的 `mods` 文件夹合并到 `vodka.exe` 所在目录。确认文件是 `mods\GameSubVodka.dll`，避免多套一层 `mods`。
2. 用记事本打开 `mods\GameSubVodka.path.txt`，填入现有便携版启动器的完整路径，例如 `D:\游戏工具\GameSubOverlay\GameSubOverlay.exe`。只填一行，保存为 UTF-8，支持中文、空格和 Windows「复制文件地址」带的双引号。保留原来的程序目录、设置和数据库即可。
3. 如果把整个便携版放在 `vodka.exe` 旁的 `GameSubOverlay` 文件夹中，可将路径文件留空或删除。此时插件会使用 `GameSubOverlay\GameSubOverlay.exe`。
4. 在 Vodka 启动器的 Mods 中启用原生模组和 GameSubVodka，启动游戏。加载由 `vodka.exe` 触发，单独打开或关闭启动器不会触发。无需 ViceHook 或 VISE。
5. 如需跟随窗口，在游戏窗口出现后，右键 Aa → 叠加位置 → 「跟随窗口：vodka.exe」。从 v0.3.1 起，默认自动匹配名单已包含 vodka.exe。可选的[游戏内字幕插件](../vise/README.md)单独安装。

## 行为与排查

- 启动时拉起一次 GameSub。中途手动退出 GameSub 后，本次游戏内不会自动重启。已手动运行的实例会保持独立。
- 当 vodka.exe 正常退出、崩溃或被强制结束时，Windows 会强制结束插件启动的 GameSub 进程树，包括识别子进程。退出前先完成数据库更新、保存布局或停止录音，以免中断写入。
- 如未看到 Aa，先查看 `mods\GameSubVodka.log` 的最近一次启动结果。没有日志时检查原生模组是否启用、目录是否可写、实际进程名是否为 vodka.exe。Win32=2 常见于启动器路径错误。启动器已拉起但程序未出现时，直接运行 GameSubOverlay.exe 检查，并查看 `%APPDATA%\GameSubOverlay\overlay.log`。
- 停用可在游戏关闭后禁用该模组，或移除 GameSubVodka.dll 和同名的路径、日志文件。

## 构建与测试

在仓库根目录使用 CMake 和 Visual Studio x64 工具链执行

```powershell
cmake -S plugins/vodka -B build/vodka-native -A x64 -DVODKA_SMOKE_TEST=ON
cmake --build build/vodka-native --config Release
ctest --test-dir build/vodka-native -C Release --output-on-failure
```

仅分发 Release 目录中的 GameSubVodka.dll。测试使用模拟的宿主、短时启动器和后台进程，不需要游戏。插件依据 [Vodka 原生加载机制](https://github.com/skuza-oss/vodka/blob/6a4f304a73eb96a7ba3504a956ec93f4d6527614/apps/larp/src/mods.rs) 编写。Windows 的独立作业对象只管理本次拉起的进程树。
