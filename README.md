<div align="center">

# GameSub Overlay

**Understand every line the game throws at you.** Real-time subtitles for GTA VI on PC:
radio and podcasts, songs, pedestrians and the police radio.

[![Release](https://img.shields.io/github/v/release/k7Ysh5A41/gamesub-overlay?label=download)](https://github.com/k7Ysh5A41/gamesub-overlay/releases)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-lightgrey)
[![Translations](https://github.com/k7Ysh5A41/gamesub-overlay/actions/workflows/translations.yml/badge.svg)](https://github.com/k7Ysh5A41/gamesub-overlay/actions/workflows/translations.yml)

[Showcase](#showcase) · [Features](#features) · [Install](#install-and-use) · [Performance](#performance-and-testing) · [Languages](#languages-and-contributing) · [Credits](#credits-and-licenses) · [中文简介](#中文简介)

</div>

---

Most of what you hear in GTA VI never gets a subtitle: radio hosts and ads, the podcast in the car, songs,
pedestrians chatting on the street, the police dispatcher on the scanner.
**GameSub Overlay** listens to the sound your PC is playing, recognises which recording it is by **audio
fingerprint**, and draws its subtitles (and information cards) on top of the game.

You choose what the subtitles show: the **original English line**, a **translation** (Simplified or Traditional
Chinese today, more languages from the community), or **both**.

The desktop overlay runs in a separate transparent, click-through window. The optional [GameSubHUD plugin](plugins/vise/README.md) can also draw subtitles inside Vodka through the VISE HUD API.

> [!NOTE]
> The recognition engine, subtitle database and HUD come from
> [Veyra-LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus) (GameSub / LocalizationPlus).
> This project takes that feature out of the Veyra player and makes it a small standalone tool.

## Showcase

<table>
  <tr>
    <td width="50%"><img src="docs/images/podcast.webp" alt="Podcast subtitles"></td>
    <td width="50%"><img src="docs/images/lyrics.webp" alt="Song lyrics"></td>
  </tr>
  <tr>
    <td align="center"><b>Radio / podcasts</b>: hosts, guests and ads, with the speaker's name</td>
    <td align="center"><b>Songs</b>: title, artist and synced lyrics (previous / current / next line)</td>
  </tr>
  <tr>
    <td><img src="docs/images/police-dispatch.webp" alt="Police dispatch"></td>
    <td><img src="docs/images/police-card.webp" alt="Police card"></td>
  </tr>
  <tr>
    <td align="center"><b>Police radio</b>: every dispatch call, stacked in order</td>
    <td align="center"><b>Police card</b>: the reported crime, suspect description, weapons, units on the way</td>
  </tr>
</table>

<sub>Screenshots show the Chinese translation mode. In English mode the same places show the original lines.</sub>

## Features

| Library | What it covers | Shown as | Default |
|---|---|---|---|
| 📻 Radio / podcasts | Hosts, podcasts, ads | Bottom subtitles with speaker | On |
| 🎵 Songs | Music on the radio | Song card + scrolling lyrics on the right | On |
| 🚶 Pedestrians | Street conversations, phone calls | Bottom subtitles | Off (more CPU) |
| 🚓 Police radio | Dispatcher and officers | Call list + police card, top left | Off (more CPU) |

- **Ready to run**: unzip and double-click. No Python or anything else to install, no console window.
- **Follows the game window**: windowed, borderless, resolution changes, moving the window; hidden when the game is minimised.
- **Tray menu**: switch each library on or off; subtitle size, position, original / translation / both,
  timing offset and audio device.
- **Multilingual**: interface in English, 简体中文, 繁體中文 and Español (follows Windows by default);
  the subtitle language is chosen separately. The police card labels follow the subtitle language too.
- **Helpful hints**: tells you when it can't find the game window or the selected audio device is silent, with a one-click fix.
- **First-run wizard**: guides you through downloading the database and prepares it automatically.
- **Unobtrusive**: recognition runs at low priority; new versions are announced, never downloaded or installed by themselves.

## Install and use

### 1. Download the app

Get `GameSubOverlay-<version>-win64.zip` from
**[Releases](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest)** and extract it anywhere,
for example `D:\GameSubOverlay`. Avoid `Program Files`.

### 2. Prepare the database

Double-click `GameSubOverlay.exe`. In the first-run wizard, choose **Download and verify…**
and select a parent folder with at least 12 GB free. The app downloads the four database
archives from [LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus/releases?q=localizationplus-db),
checks each SHA-256 and prepares a separate `GameSub-<version>` folder. Allow about 2.2 GB
for the download and 7 GB for the prepared data. If interrupted during download, choose the
same parent folder to resume. If interrupted during preparation, choose the new database folder.

If you already have the four libraries, select **Choose folder…** and point it at your GameSub
folder. For a manual installation, extract all four ZIPs (Radio, Music, NPC and Police) into
the same directory first. The checked database release is `localizationplus-db-2026.12.7`.
For the newer police library and mission lyrics choose **Full database and story lyrics…**.
Allow 14 GiB free. This downloads and verifies three parts of the
[Veyra 2.2.5.9 full release](https://github.com/liusihang/Veyra-LocalizationPlus/releases/tag/v2.2.5.9)
(4.67 GiB total). Only data is extracted into `GameSub-Full-2.2.5.9` (about 7.28 GiB).
The NVIDIA archive supplies data usable on other GPUs too. Your old folder is preserved.

In **Updates**, check subtitles for the selected language, fingerprint patches and the HUD separately.
Patches depend on a compatible database. You can switch back to the bundled HUD.
To position individual elements, open the HUD layout editor from the tray, save `hud-layout.json`
in your browser and select **Use a custom layout file…**.

### 3. Play

Use **Subtitle settings and preview** in the tray menu to try different sizes, colours and positions.
Changes take effect on confirmation.

- Run the game in **windowed** or **borderless** mode. Exclusive fullscreen covers the overlay.
- The app lives in the tray (blue **Aa** icon); right-click for the menu. Pedestrians and police radio are switched on under **Recognition libraries**.
- On Windows 10 version 2004 (build 19041) or later, selecting a window under **Overlay position** also selects its process and child processes for audio. Automatic mode waits for a matching game window. If it closes, capture pauses until the window returns. **Audio source** lets you select a playback device instead. **Whole monitor** and older Windows versions use device audio.
- **Optional Vodka integration**. Download the separate GameSubHUD ZIP from Releases and install it with VISE 0.9.5. Under **Overlay position**, toggle **Draw inside Vodka with VISE** to switch display modes. Process audio works without VISE.
- Subtitles a bit early or late? Adjust **Subtitle timing**.

<details>
<summary><b>FAQ</b></summary>

| Problem | Fix |
|---|---|
| "Windows protected your PC" | Click **More info** → **Run anyway**. The app is not code-signed yet |
| Antivirus blocks it | `GameSubOverlay.exe` only starts `runtime\pythonw.exe`; allow the whole app folder |
| No subtitles at all | Tray → **Audio source**: pick the output device the game plays on; check the libraries you need are on |
| Subtitles not over the game | Tray → **Overlay position**: pick the game window by hand |
| Uninstall | Delete the app folder; settings are in `%APPDATA%\GameSubOverlay` |
| Wrong recognition to report | Turn on **Record while testing**, reproduce it, and attach the recording and a screenshot to an [issue](https://github.com/k7Ysh5A41/gamesub-overlay/issues) |

</details>

## Performance and testing

Recognition runs entirely on the CPU; **no GPU is used**. The table shows the cost of continuous searching
(before anything is recognised), which is what the backend pays the whole time the game runs.

Historical results for the previous engine (`feab65c4`). Test machine: AMD Ryzen 7 9700X (8 cores / 16 threads), 32 GB RAM, audio replayed in real time, whole process tree measured:

| Libraries on | CPU (cores) | Of the whole CPU | Memory |
|---|---:|---:|---:|
| Radio + songs (**default**) | 0.5 | ~3% | 1.1 GB |
| Pedestrians only | 1.5 | ~9% | 1.3 GB |
| Police radio only (standard search) | 0.9 | ~6% | 2.9 GB |
| All four | 2.6 – 2.8 | 16 – 18% | 3.1 GB |

- "1 core" is one logical core at 100%. The default (radio + songs) has next to no effect on frame rate.
- Pedestrians and police radio are opt-in. **Fast police scan** in the tray finds new calls sooner for about 0.3 more cores.
- Memory is mostly search indexes, memory-mapped, so Windows can page them out under pressure.

**Tests**

- End-to-end recognition test: a small self-built fingerprint library is replayed through the full recognition and display path.
- Translation format checks on every pull request.
- Portable build smoke test: every release is compiled and packaged from source on a clean Windows runner, then the
  packaged app runs the end-to-end test.

Methods and numbers: [docs/BENCHMARK.md](docs/BENCHMARK.md). Hit-rate and latency tests on real game recordings are in progress.

## Languages and contributing

### Supported languages

| Language | Interface | Subtitles | Police card |
|---|:---:|:---:|:---:|
| English | ✅ | ✅ original lines | ✅ |
| 简体中文 | ✅ | ✅ all libraries | ✅ |
| 繁體中文 | ✅ | ✅ radio, songs; pedestrians and police converted from Simplified | ✅ converted |
| Español | ✅ | 🚧 waiting for community translations (untranslated lines show the English original) | ✅ fixed labels; descriptions in English |
| Your language? | [Help translate](translations/README.md) | [Help translate](translations/README.md) | [Help translate](translations/README.md) |

### Adding a language

Translations are plain CSV sheets that open in Excel, LibreOffice or any text editor. No programming needed:

1. **Interface**: copy a `translations/<lang>/ui.csv` and fill in the `translation` column. New languages appear in the menu automatically.
   Police card and caption labels ("Dispatch", "Radio:" …) are in `translations/<lang>/hud.csv`; start from the English one.
2. **Subtitles**: a tool exports a comparison sheet from *your own* copy of the database (English, Chinese, empty
   translation). Fill it in, import it, and pick the language in game to see it.
3. **Submit** a pull request on GitHub. CI checks the format; it is merged after review.

Step-by-step guide: **[translations/README.md](translations/README.md)** (English and Chinese).

### Other ways to help

- 🐞 **Report problems** in [Issues](https://github.com/k7Ysh5A41/gamesub-overlay/issues) with a screenshot, ideally with a **Record while testing** recording
- 🧪 **Test on your setup**: different GPUs, resolutions, audio devices and game versions are all welcome
- 💻 **Code**: development setup, packaging and releases in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md); plans in [docs/ROADMAP.md](docs/ROADMAP.md)

## Credits and licenses

This project is released under **[GPL-3.0](LICENSE)** and would not exist without:

| Project | Used for | License |
|---|---|---|
| [**Veyra-LocalizationPlus**](https://github.com/liusihang/Veyra-LocalizationPlus) (GameSub / LocalizationPlus) by liusihang | Fingerprint engine, native search libraries, HUD, subtitle database | GPL-3.0 |
| [**Veyra-NRVideo**](https://github.com/Likely7/Veyra-NRVideo) by Likely7 | The project LocalizationPlus is based on | GPL-3.0 |
| [Source Han Sans](https://github.com/adobe-fonts/source-han-sans), [Roboto Condensed](https://fonts.google.com/specimen/Roboto+Condensed) | HUD fonts | SIL OFL 1.1 |
| [Qt](https://www.qt.io/) / [PySide6](https://doc.qt.io/qtforpython-6/) | Overlay window and UI | LGPL-3.0 |
| [CPython](https://www.python.org/), [NumPy](https://numpy.org/), [SciPy](https://scipy.org/), [Numba](https://numba.pydata.org/) / llvmlite | Runtime and signal processing | PSF, BSD |
| [OpenCC](https://github.com/BYVoid/OpenCC) ([opencc-python-reimplemented](https://github.com/yichen0831/opencc-python)) | Simplified → Traditional Chinese | Apache-2.0 |
| [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch), [python-soundfile](https://github.com/bastibe/python-soundfile), [python-sounddevice](https://github.com/spatialaudio/python-sounddevice), [zstandard](https://github.com/indygreg/python-zstandard), [psutil](https://github.com/giampaolo/psutil) | Audio capture, file I/O, system tools | MIT, BSD |

The code in `upstream/` is an unmodified copy of the upstream project, copyright its authors; see `upstream/UPSTREAM.json`.
The LocalizationPlus author distributes the database separately from the source tree. Details in [NOTICE.md](NOTICE.md). Third-party licenses shipped with the portable build are in
`runtime\LICENSE.txt` and `libs\*.dist-info`.

> Not affiliated with Rockstar Games, Take-Two Interactive or the Veyra project. GTA and related names are trademarks of their respective owners.

## 中文简介

**游戏字幕增强（GameSub Overlay）** 为 GTA VI PC 版的电台、播客、歌曲、路人对话和警方电台实时显示字幕：
可以只显示英文原文，也可以显示译文（目前有简体、繁体中文，其他语言由社区翻译），或两者同时显示。
程序根据游戏音频指纹匹配字幕和警情卡。桌面模式通过独立的透明窗口显示字幕，也可在 Vodka 中使用可选的游戏内字幕插件。

- **安装**时从 [Releases](https://github.com/k7Ysh5A41/gamesub-overlay/releases/latest) 下载便携版，解压并运行 `GameSubOverlay.exe`。
- 首次运行可选择“下载并校验数据库”，预留 12 GB 空间。已有四库可直接选择原来的数据库目录。
- 如需新版警频和剧情歌词，选“完整数据库与剧情歌词…”，预留 14 GiB。程序下载 Veyra 2.2.5.9 三个分卷（约 4.67 GiB），只提取数据到新目录，保留原库。无需安装播放器。
- Windows 10 版本 2004（内部版本 19041）及以上，在托盘“叠加位置”指定游戏窗口后，自动采集该窗口所属进程及子进程的声音。自动跟随时会等待匹配的游戏窗口，窗口关闭后暂停，重新出现时恢复。可在“音频来源”改选播放设备。“整个显示器”和旧系统使用设备混音。
- 使用 [GameSubHUD 游戏内字幕插件](plugins/vise/README.md)时，在“叠加位置”勾选或取消“通过 VISE 在 Vodka 内绘制字幕”即可切换显示方式。进程音频采集无需 VISE。[自动启停插件](plugins/vodka/README.md)可单独使用。
- 在托盘的“字幕设置与预览”里调整颜色、字号和位置。需要分别移动各模块时，打开 HUD 布局编辑器，在浏览器中保存 `hud-layout.json`，再通过“使用自定义布局文件…”导入。
- 在“更新”中分别检查当前语言的字幕、识别指纹和 HUD。没有匹配的指纹补丁时，可改用完整库。
- 界面支持简体中文、繁體中文、English、Español，字幕语言可单独选择。
- [本次上游适配与验证](docs/VEYRA-0.3.md) · [翻译指南](translations/README.md)
