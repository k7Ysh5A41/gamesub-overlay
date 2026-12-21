# GameSub HUD for Vodka · 0.1.0 测试版

让录屏或分享工具捕获 vodka.exe 时也能看到字幕。GameSub 仍在外部识别声音、排版和翻译。
GameSubHUD.asi 通过 VISE 的 HUD 回调，在游戏的 DX12 画面中绘制透明字幕。此插件只负责绘制。

## 安装

1. 关闭 Vodka 和 GameSub。需要 [GameSub Overlay v0.3.0](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/v0.3.0)
   的 Windows x64 完整便携版或基于该版本的窗口音频测试版。保留现有数据库和配置，先备份程序目录。
2. 在 Vodka 上安装 [VISE 0.9.5](https://github.com/letilav0/VISE/releases/tag/v0.9.5) 的
   **VISE-Runner-Bundle-0.9.5-windows-x64.zip**，按 VISE 说明使用安装程序并选择 vodka.exe 的目录。
   已安装兼容版本可跳过。需要 ABI 1.10 的 DX12 画布。若已有其他加载器，请先核对 VISE 的兼容说明。
3. 将补丁中 GameSubOverlay 文件夹**里面的内容**复制到 GameSubOverlay.exe 旁，合并目录并覆盖同名文件。
4. 把补丁中 Vodka 文件夹里的 plugins 目录复制到 vodka.exe 旁。最终路径为
   <code>plugins\GameSubHUD.asi</code>。在启动器 Mods → VISE 中启用该插件。
   已有的 <code>mods\GameSubVodka.dll</code> 继续负责自动启停，两者可以同时使用。
5. 启动游戏和 GameSub。右键托盘 Aa → 叠加位置 → 跟随窗口 → vodka.exe，
   勾选“通过 VISE 在 Vodka 内绘制字幕”。自动跟随也支持 vodka.exe。

## 确认录制效果

在有字幕时打开“叠加位置”。看到“VISE：游戏内绘制中”表示插件已收到图像并成功提交绘制。
录制一小段只捕获 vodka.exe 的视频，回放并确认有字幕。也可以退出普通 GameSub 后在主程序目录
运行 <code>.\GameSubOverlay.exe --demo</code>，用示例字幕测试，无需游戏音频或数据库。

- 若显示未连接，检查版本、插件目录、启用状态和叠加目标。若一直等待画面，请确认有字幕内容且 VISE 的 DX12 HUD 可用。
- 有些录屏或分享方式在 VISE 绘制前取帧。若录制文件缺字幕，可试用软件的“捕获第三方叠加层”选项或切换窗口捕获方式。
- 窗口最小化、切换目标或停用插件时会停止向原目标发送图像。绘制失去响应后，GameSub 恢复桌面叠加。
  取消勾选可切回原模式。卸载插件时先关闭游戏，再移除 GameSubHUD.asi。
- 测试包未签名。不会向插件传输桌面截图、游戏画面或音频。字幕画布按比例缩放至最多 2048×1024，约每秒更新 15 次。

## 开发和验证

下载同一 VISE 发行页的 **Developer SDK**。使用 Windows x64、CMake、VS 2022 和项目的 uv 环境。
从仓库根目录运行以下命令，将 SDK 路径换成包含 vise.h 的目录。

    cmake -S plugins/vise -B build/vise -A x64 -DVISE_INCLUDE_DIR=D:/VISE/include -DGAMESUB_HUD_TEST=ON
    cmake --build build/vise --config Release
    ctest --test-dir build/vise -C Release --output-on-failure
    uv run --frozen python plugins/vise/tests/publish.py build/vise/Release/hud_host.exe

离线测试使用模拟 VISE 宿主。它验证真实插件、跨进程图像、QML 更新和回退，不覆盖实际游戏和录屏软件的取帧时机。
构建工作流见 .github/workflows/vodka-hud.yml。GameSub 适用仓库的 GPL-3.0 许可，VISE 接口许可见 VISE-LICENSE.txt。
