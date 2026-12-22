# 在 Linux 上构建 PV GameSub

需要安装包时直接使用 [SteamOS 发行版](https://github.com/k7Ysh5A41/gamesub-overlay/releases/tag/linux-pv-v1.1.4)，按[安装指南](pv/README.txt)操作。以下步骤供从 Git 仓库构建和验证的开发者使用。

## 构建

使用 Linux x86-64、Git、Bash、GCC/G++（C++20）、GNU patch、unzip 和 Python 3.11 以上版本。运行时还需 SDL2、Cairo、Pango、SQLite、Opus、OpenGL、EGL、D-Bus 及 CJK 字体。CI 使用 Ubuntu 24.04，完整软件包清单见 [linux-pv.yml](../.github/workflows/linux-pv.yml)。在仓库根目录执行以下命令。

```bash
/usr/bin/python3 -IB linux/package.py
bash linux/verify.sh
```

在 `dist/` 生成 `PV-GameSub-1.1.4-linux-x86_64.zip` 和同名 `.sha256`。首次构建需联网。可用 `--cache "$HOME/.cache/gamesub-build"` 缓存经过 SHA-256 验证的依赖归档。版本清单在 [requirements-linux.txt](pv/requirements-linux.txt)，文件来源、长度和摘要在 [runtime-lock.json](pv/tools/runtime-lock.json)。生成的运行环境包含可替换的 CPython、Qt 等共享库。

## Windows 和 Linux 如何共用源码

1. 根目录的 `src/`、`translations/` 和 `upstream/` 仍由 Windows 构建使用。Linux 打包程序只把 Git 跟踪的文件复制到临时目录，再把 `linux/pv/` 的程序文件放进去。
2. [port.patch](port.patch) 仅应用到该临时副本。它处理 Linux 动态库、工作进程、可写路径、双语设置和歌词绘制。共享代码更新后如果补丁无法匹配，构建会停止。
3. [Build.sh](pv/Build.sh) 编译两个识别库与 `GameSubPV.so`。[build_runtime.py](pv/tools/build_runtime.py) 校验、裁剪并打包独立运行库。最终清单覆盖安装所需的源文件、原生库、测试和内层压缩包。
4. [verify.sh](verify.sh) 解压待发布的 ZIP，使用临时主目录和模拟 Steam 账号检查安装、升级、回退与卸载。它也运行手柄导航、四种语言、1440p 歌词字形、透明画布和合成音频回放测试。这些测试不能代替真实 PV 游戏会话中的 PipeWire 与硬件画面验证。

若从完整发行包重编译原生库，参阅 [SOURCES.md](pv/SOURCES.md)。更多依赖及授权见 [NOTICE.md](../NOTICE.md) 和 [LGPL-3.txt](pv/LGPL-3.txt)。

## 发行流程

Linux 版本以 [VERSION](VERSION) 和 [mod.toml](pv/mod.toml) 为准，使用 `linux-pv-vX.Y.Z` 标签。Windows 的 `v*` 标签与版本号独立。

- 在 `feature/veyra-linux-pv-X.Y.Z` 候选分支验证同一提交。仓库原有的 [release.yml](../.github/workflows/release.yml) 会编译和测试 Windows 便携版与 Vodka HUD。此阶段不会创建 Windows 发行版。
- 同时构建 Linux ZIP 并验证解压后的内容。两个流程都成功后，将 `main` 快进到通过验证的提交。
- 主分支检查两个流程的仓库、提交和候选分支，下载该次 Linux 构建产物，复核 SHA-256 后发布。保留 Windows 的 Latest 入口和既有发行附件。
