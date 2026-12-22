"""Build the Linux x86-64 runtime using only pinned, verified archives.

Run with Python 3.11+ from the source package. No wheel entry point, setup
script or bundled interpreter is executed. --cache retains verified downloads.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile
import time
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB = "python/lib/python3.12/"
SITE = LIB + "site-packages/"


def fetch(item, cache):
    url = item["url"]
    file = cache / url.rsplit("/", 1)[1]
    if file.parent != cache or not url.startswith(("https://files.pythonhosted.org/packages/",
                                                    "https://github.com/astral-sh/python-build-standalone/releases/")):
        raise ValueError("Invalid archive URL")
    if not file.exists():
        for attempt in range(3):
            try:
                with tempfile.TemporaryDirectory(dir=cache) as scratch:
                    tmp = Path(scratch) / "download"
                    with urllib.request.urlopen(url, timeout=120) as src, tmp.open("wb") as out:
                        while chunk := src.read(1024 * 1024):
                            if out.tell() + len(chunk) > item["size"]:
                                raise ValueError("Oversized archive: " + file.name)
                            out.write(chunk)
                    if tmp.stat().st_size != item["size"]:
                        raise OSError("Incomplete download: " + file.name)
                    verify(tmp, item)
                    tmp.replace(file)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    else:
        verify(file, item)
    print("Verified", file.name, flush=True)
    return file


def verify(file, item):
    with file.open("rb") as stream:
        if file.stat().st_size != item["size"] or hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
            raise ValueError("Invalid download, remove from cache and retry: " + item["package"])


def cpython_file(name):
    if name.startswith(LIB):
        return not (name[len(LIB):].startswith(("config-", "ensurepip/", "idlelib/", "tkinter/",
                                               "turtledemo/", "site-packages/")) or "/__pycache__/" in name)
    return name in ("python/bin/python3.12", "python/lib/libncursesw.so.6",
                    "python/lib/libpython3.12.so.1.0", "python/lib/libpython3.so")


def qt_file(name):
    # The HUD is rendered into an offscreen target. Keep the modules, plugins
    # and QML trees used by this port, excluding the Qt development kit.
    if "/" not in name:
        return not name.startswith("Qt") or name.split(".")[0] in {
            "QtCore", "QtDBus", "QtGui", "QtNetwork", "QtOpenGL", "QtQml",
            "QtQuick", "QtQuickControls2", "QtTest", "QtWidgets",
        }
    if name.startswith("Qt/lib/"):
        return name.startswith(("Qt/lib/libicu", "Qt/lib/libQt6Core", "Qt/lib/libQt6DBus",
                                "Qt/lib/libQt6Gui", "Qt/lib/libQt6Network", "Qt/lib/libQt6OpenGL",
                                "Qt/lib/libQt6Qml", "Qt/lib/libQt6Quick", "Qt/lib/libQt6Svg",
                                "Qt/lib/libQt6Test", "Qt/lib/libQt6Widgets", "Qt/lib/libQt6XcbQpa"))
    if name.startswith("Qt/plugins/"):
        return name.split("/")[2] in {"iconengines", "imageformats", "platforminputcontexts",
                                      "platforms", "tls", "xcbglintegrations"}
    if name.startswith("Qt/qml/QtQuick/"):
        sub = name[len("Qt/qml/QtQuick/"):]
        return "/" not in sub or sub.startswith(("Layouts/", "Shapes/", "Window/"))
    return name.startswith(("support/", "Qt/qml/Qt/", "Qt/qml/QtQml/", "Qt/qml/builtins.qmltypes"))


def wheel_file(name):
    if "/__pycache__/" in name:
        return False
    if name.startswith("PySide6/"):
        return qt_file(name[len("PySide6/"):])
    return "/tests/" not in name and ".data/" not in name


def copy_member(z, name, src):
    path = PurePosixPath(name)
    if (not name.startswith("python/") or ".." in path.parts or str(path) != name
            or "\\" in name or name in z.NameToInfo):
        raise ValueError("Unexpected runtime member: " + name)
    info = zipfile.ZipInfo(name, (2026, 12, 11, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (0o100755 if name == "python/bin/python3.12" else 0o100644) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    with src, z.open(info, "w") as out:
        shutil.copyfileobj(src, out, 1024 * 1024)


def package(z, archive):
    if archive.suffix == ".whl":
        with zipfile.ZipFile(archive) as wheel:
            for entry in sorted(wheel.infolist(), key=lambda e: e.filename):
                if not entry.is_dir() and wheel_file(entry.filename):
                    copy_member(z, SITE + entry.filename, wheel.open(entry))
        return

    # srt 3.5.3 ships as pure Python source only. Map its license and metadata
    # directly instead of invoking a build backend with unpinned dependencies.
    srt_files = {
        "srt.py": "srt.py",
        "srt_tools/__init__.py": "srt_tools/__init__.py",
        "srt_tools/utils.py": "srt_tools/utils.py",
        "PKG-INFO": "srt-3.5.3.dist-info/METADATA",
        "LICENSE": "srt-3.5.3.dist-info/licenses/LICENSE",
        "srt.egg-info/top_level.txt": "srt-3.5.3.dist-info/top_level.txt",
    }
    with tarfile.open(archive, "r:gz") as tar:
        for entry in tar:
            if not entry.isfile():
                continue
            if archive.name == "srt-3.5.3.tar.gz":
                rel = entry.name.removeprefix("srt-3.5.3/")
                if rel in srt_files:
                    copy_member(z, SITE + srt_files[rel], tar.extractfile(entry))
            elif cpython_file(entry.name):
                copy_member(z, entry.name, tar.extractfile(entry))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="optional persistent download cache")
    args = parser.parse_args()
    items = json.loads((HERE / "runtime-lock.json").read_text("utf-8"))
    requirements = (ROOT / "requirements-linux.txt").read_text("utf-8").splitlines()
    if [x["package"] for x in items] != ["cpython==3.12.16", *requirements]:
        raise ValueError("runtime-lock.json and requirements-linux.txt do not match")
    with tempfile.TemporaryDirectory(dir=ROOT) as scratch:
        cache = args.cache or Path(scratch) / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            archives = list(pool.map(lambda x: fetch(x, cache), items))
        tmp = Path(scratch) / "runtime.zip"
        with zipfile.ZipFile(tmp, "w") as out:
            for archive in archives:
                package(out, archive)
            for name in ("python/bin/python3.12", SITE + "srt.py", SITE + "PySide6/QtQuick.abi3.so"):
                out.getinfo(name)
        tmp.replace(ROOT / "runtime.zip")
    print("Built runtime.zip", (ROOT / "runtime.zip").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
