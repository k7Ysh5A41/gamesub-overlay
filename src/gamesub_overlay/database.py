"""Locate the user's GameSub database and run upstream's one-time preparation step.

Users download the LocalizationPlus database ZIPs themselves and extract them into one
GameSub folder. That folder first holds only the compressed distribution and a
prepare-needed.txt marker; `gamesub.prepare_resources` expands it (about 7 GB) and writes
resources.json plus prepare-ready.txt. We run that step for the user in the background.
"""

import os
import re
from pathlib import Path
import shutil

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from . import paths

# Our copy of the database releases (.github/workflows/mirror-database.yml); the original is UPSTREAM_PAGE.
DOWNLOAD_PAGE = 'https://github.com/jimokulou2-ops/gamesub-overlay/releases?q=mirror'
UPSTREAM_PAGE = 'https://github.com/liusihang/Veyra-LocalizationPlus/releases?q=database'
REQUEST = 'prepare-needed.txt'
READY = 'prepare-ready.txt'
MANIFEST = 'resources.json'
NEEDED_FREE_BYTES = 12 * 1024 ** 3


def pack_languages(root: Path) -> set[str]:
    """Discover Veyra drop-ins without importing the recognition engine into Qt."""
    try:
        return {p.name for p in (root / 'languages').iterdir()
                if re.fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}', p.name)
                and not p.is_symlink() and p.is_dir()
                and any((p / f'{rid}.sqlite').is_file() for rid in ('radio', 'music', 'npc', 'police_unified'))}
    except OSError:
        return set()


def _is_root(folder: Path) -> bool:
    return (folder / MANIFEST).is_file() or (folder / REQUEST).is_file()


def find_root(folder: Path) -> Path | None:
    """The GameSub folder itself, or a GameSub folder directly inside the chosen one."""
    folder = Path(folder)
    if _is_root(folder):
        return folder
    for child in (folder / 'GameSub', *sorted(p for p in folder.iterdir() if p.is_dir())) if folder.is_dir() else ():
        if _is_root(child):
            return child
    return None


def needs_prepare(root: Path) -> bool:
    request = root / REQUEST
    if not request.is_file():
        return not (root / MANIFEST).is_file()
    try:
        return (root / READY).read_bytes() != request.read_bytes() or not (root / MANIFEST).is_file()
    except OSError:
        return True


def is_ready(root: Path) -> bool:
    return (root / MANIFEST).is_file() and not needs_prepare(root)


def low_space(root: Path) -> bool:
    try:
        return shutil.disk_usage(root).free < NEEDED_FREE_BYTES
    except OSError:
        return False


class PrepareJob(QObject):
    """Runs `python -m gamesub.prepare_resources <root>` without a console window."""
    output = Signal(str)
    finished = Signal(bool, str)   # ok, last message

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = Path(root)
        self.last = ''
        self.proc = QProcess(self)
        exe, extra_env = paths.background_python()
        env = QProcessEnvironment.systemEnvironment()
        for key, value in extra_env.items():
            env.insert(key, value)
        env.insert('PYTHONPATH', str(paths.BACKEND) + os.pathsep + env.value('PYTHONPATH', ''))
        env.insert('PYTHONUNBUFFERED', '1')
        env.insert('PYTHONIOENCODING', 'utf-8')
        self.proc.setProcessEnvironment(env)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.setProgram(exe)
        self.proc.setArguments(['-m', 'gamesub.prepare_resources', str(self.root)])
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._done)
        self.proc.errorOccurred.connect(self._error)

    def start(self):
        self.proc.start()

    def cancel(self):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.kill()   # preparation resumes from verified files next time

    def running(self) -> bool:
        return self.proc.state() != QProcess.ProcessState.NotRunning

    def _read(self):
        text = bytes(self.proc.readAllStandardOutput()).decode('utf-8', 'replace')
        for line in text.splitlines():
            if line.strip():
                self.last = line.strip()
                self.output.emit(self.last)

    def _done(self, code, _status):
        ok = code == 0 and is_ready(self.root)
        self.finished.emit(ok, self.last)

    def _error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finished.emit(False, self.proc.errorString())
