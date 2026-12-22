# PV GameSub 1.1.4

Linux adaptation for PengVIn, 2026-12-22. This distribution includes the modified application sources, tests, headers and build commands. Application code is distributed under GPL-3.0-only. See LICENSE and the original upstream NOTICE.md. The original notice describes the Windows project. The port changes the files listed here, including two upstream Python adapters.

## Origins

- [GameSub Overlay](https://github.com/k7Ysh5A41/gamesub-overlay/tree/09de4b4e37c13db102a2d3a5436ee045ec29345c) 0.3.2 provides the fingerprint worker, subtitle state, HUD patches, translations and samples.
- [Veyra LocalizationPlus](https://github.com/liusihang/Veyra-LocalizationPlus/tree/e30a697dae96af9f653718d1da785b0ba8f20e1b) provides the vendored GameSub engine, C++ libraries, QML and fonts. The original mapping is in upstream/UPSTREAM.json. Font licenses are included in upstream/hud/fonts.
- The included PengVIn ABI header is the version used by the Linux HardwareMonitor mod. The SDL bindings and Steam shortcut handling are adapted from the PV key editor. This package contains no PV executable and no game assets or matching databases.
- [LocalizationPlus release mirror](https://github.com/jimokulou2-ops/gamesub-overlay/releases/tag/localizationplus-db-2026.12.7) supplies the optional database ZIPs. The release catalog in tools/catalog.json is used to select installed entries. Expected sizes and SHA-256 values are pinned in tools/database.py.

- [Optional full data](https://github.com/liusihang/Veyra-LocalizationPlus/releases/tag/v2.2.5.9) uses the pinned parts in src/gamesub_overlay/download.py. Only GameSub database files are extracted. No player binaries or databases are included in this archive.
- The callback parameter names in src/pengvin_mod.h reflect the actual stream ID and frame count passed by the [decoder](https://github.com/LloydNicholson/PengVIn/blob/c45fc8ee08b57717234aa866d4393f092e1450c7/crates/pengvin-hle/src/modules/apu.rs) and [runtime](https://github.com/LloydNicholson/PengVIn/blob/c45fc8ee08b57717234aa866d4393f092e1450c7/crates/pengvin-runtime/src/mods/audio.rs). tools/apu.py uses a bounded 48 kHz timeline. The ABI layout is unchanged.

## Changes

- src/pv.c implements the ABI tap and canvas. It uses a nonblocking local packet socket for PCM and a private shared frame buffer for cropped RGBA. The child waits for the host to consume an image before overwriting it. Audio is never written back. In a busy system the plugin may drop recognition packets.
- tools/pv_output.py tracks the parent PV process and verifies PipeWire links before accepting playback data. If unavailable the bridge uses the existing APU input. Settings expose bilingual subtitles. hud_patch.py corrects the aspect ratio of the lyrics text cache.
- tools/bridge.py starts the worker, tracks configuration, renders the original QML offscreen, and saves local diagnostics. tools/settings.py is the native SDL2 Game Mode controller interface. It shares only local settings and diagnostic files with the mod.
- src/gamesub_overlay/config.py, paths.py, worker.py and hud_i18n.py adapt runtime discovery, manifest paths, settings, process I/O and cache handling. The Linux backend loads SQLite by its Linux library name in npc_native.py. police_discovery_process.py adds the bundled Python path for its isolated helper. Other upstream UI files are retained for source reference.
- Windows audio capture and the tray application are unused. The bundled interpreter is configured for this port. The application does not invoke pip. The optional HUD updater retrieves QML, JS, images and fonts from the selected official upstream release after explicit confirmation.
- tools/render.py uses QQuickRenderControl with a software ARGB32 target. tools/bridge.py retains the PV PCM source and mission session during credit-timeout restarts. tools/components.py implements opt-in full databases, subtitle and recognition updates and HUD checks. The Linux launcher sets the worker module paths explicitly, passes the real language root alongside its private manifest and uses the bundled shared libraries. HUD cache publication is serialized. Data updates never target an externally referenced library.

## Build and test on Linux x86-64

Run these from the unpacked source directory. The installed build does not require a compiler. To reconstruct runtime.zip, run `python3 -IB tools/build_runtime.py` before regenerating manifest.json. The accompanying runtime lock file records SHA-256 hashes for the interpreter and all packages. Native development requires GCC with C++20, glibc 2.34 or later and Python 3.11 or later. The GUI uses system SDL2, Cairo, Pango, SQLite and Opus. A CJK system font is recommended for the settings UI.

~~~bash
bash Build.sh
/usr/bin/python3 -I -B tools/rebuild_manifest.py
bash Install.sh --verify
unzip -q runtime.zip
chmod +x python/bin/python3.12
python/bin/python3.12 -I -B tests/settings_checks.py --sdl
python/bin/python3.12 -I -B tests/alpha_checks.py
python/bin/python3.12 -I -B tests/runtime_checks.py
bash tests/run.sh
bash tests/run.sh mixed
python/bin/python3.12 -I -B tests/bilingual_checks.py
python/bin/python3.12 -I -B tests/lyrics_checks.py
/usr/bin/python3 -I -B tests/install_checks.py
python/bin/python3.12 -I -B tests/apu_checks.py
~~~

The host fixture uses synthetic audio and a disposable HOME. Each run prints its test directory, which can be inspected for raw RGBA frames and removed afterwards. The bundled tests cover UI events, layout, the six previews, four locales, scene clearing and resolution changes, ABI entry, callback registration, unchanged PCM samples and bounded canvas output. They do not emulate an actual GPU presentation layer or validate recognition accuracy for real gameplay.

## Runtime

runtime.zip contains a relocatable [CPython 3.12.16 standalone build](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) and the shared Python packages listed in requirements-linux.txt. The list records the tested Linux versions, including differences from the upstream Windows pins. To replace these libraries, unpack runtime.zip and replace the corresponding files under python/lib/python3.12/site-packages, or install the listed wheels from [PyPI](https://pypi.org/) into a fresh standalone CPython tree. Repack the python folder as runtime.zip and regenerate manifest.json. The installer assigns execute permission to python/bin/python3.12 on the Linux filesystem.

Qt, PySide6 and Shiboken are used as replaceable shared libraries under LGPLv3. The LGPL text is included in LGPL-3.txt. Qt sources are available at [Qt 6.8.3](https://download.qt.io/archive/qt/6.8/6.8.3/submodules/) and [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.8.3). CPython and package license notices are in the runtime's standard library and package metadata directories.
