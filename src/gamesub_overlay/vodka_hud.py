"""Publish only GameSub's transparent QML item to the selected Vodka VISE HUD."""

import ctypes
from ctypes import wintypes
import logging
import mmap
from struct import Struct
import sys

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QImage

log = logging.getLogger('gamesub_overlay')
LIMIT = QSize(2048, 1024)  # two VISE canvases
MAGIC = 0x31485347
HEADER = Struct('<7I')  # magic, sequence, sent ms, width, height, fit 16:9, drawn ms
MAX_AGE = 600

if sys.platform == 'win32':
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.OpenMutexW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.GetTickCount.restype = wintypes.DWORD
    kernel.ReleaseMutex.argtypes = kernel.CloseHandle.argtypes = [wintypes.HANDLE]


class Channel:
    """The plugin creates the mapping and mutex. Neither side waits on the other."""

    @classmethod
    def open(cls, pid):
        if sys.platform != 'win32':
            return None
        name = f'Local\\GameSubHUD.v1.{pid}'
        guard = kernel.OpenMutexW(0x100001, False, name + '.lock')  # SYNCHRONIZE | MUTEX_MODIFY_STATE
        if not guard:
            return None
        try:
            data = mmap.mmap(-1, HEADER.size + 2048 * 1024 * 4, tagname=name + '.frame')
        except OSError:
            kernel.CloseHandle(guard)
            return None
        if HEADER.unpack_from(data)[0] != MAGIC:
            data.close()
            kernel.CloseHandle(guard)
            return None
        return cls(guard, data)

    def __init__(self, guard, data):
        self.guard, self.data = guard, data
        self.last = None
        self.drawn = 0

    def close(self):
        self.send(None, False)
        self.data.close()
        kernel.CloseHandle(self.guard)

    def send(self, image, fit):
        wait = kernel.WaitForSingleObject(self.guard, 0)
        if wait not in (0, 0x80):  # signalled or abandoned
            return
        try:
            self.write(image, fit, kernel.GetTickCount())
        finally:
            kernel.ReleaseMutex(self.guard)

    def write(self, image, fit, now):
        _, seq, _, _, _, _, ack = HEADER.unpack_from(self.data)
        if image is None:
            HEADER.pack_into(self.data, 0, MAGIC, 0, now, 0, 0, fit, 0)
            self.last, self.drawn = None, 0
            return
        if self.last != image or not seq:
            seq = ((seq + 1) & 0xffffffff) or 1
            self.data[HEADER.size:HEADER.size + image.sizeInBytes()] = image.constBits()
            self.last = image
        HEADER.pack_into(self.data, 0, MAGIC, seq, now, image.width(), image.height(), fit, ack)
        self.drawn = ack


class VodkaHud:
    def __init__(self, window):
        self.window = window
        self.timer = QTimer(window, interval=66, timeout=self._poll)
        self.pid = 0
        self.channel = self.pending = None
        self.active = False
        self.fit = True

    def follow(self, pid, fit=True):
        self.fit = fit
        if pid == self.pid:
            return
        if self.channel:
            self.timer.stop()
            self.channel.close()
            self.channel = None
            self._inside(False)
            if self.pending is not None:
                self.pending.ready.disconnect(self._ready)
                self.pending = None
        self.pid = 0
        if pid:
            self.channel = Channel.open(pid)
            if self.channel:
                self.pid = pid
                self.timer.start()
                log.info('VISE HUD connected to PID %d', pid)

    def _inside(self, active):
        if self.active != active:
            self.active = active
            # Keep the scene visible to Qt for grabbing, hide only its desktop presentation.
            self.window.setOpacity(0.0 if active else 1.0)

    def _poll(self):
        if not self.channel:
            return
        if not self.window.has_content or not self.window.isVisible():
            if self.channel.last is not None:
                self.channel.send(None, self.fit)
            self._inside(False)
            return
        # Fall back to the external window if the renderer stops acknowledging frames.
        ack = self.channel.drawn
        self._inside(bool(ack) and (kernel.GetTickCount() - ack) % 2**32 < MAX_AGE)
        if self.pending is None:
            size = self.window.size() * self.window.devicePixelRatio()
            if size.isEmpty():
                return
            if size.width() > LIMIT.width() or size.height() > LIMIT.height():
                size.scale(LIMIT, Qt.AspectRatioMode.KeepAspectRatio)
            self.pending = self.window.rootObject().grabToImage(size)
            if self.pending:
                self.pending.ready.connect(self._ready)

    def _ready(self):
        result, self.pending = self.pending, None
        if not result or not self.channel or not self.window.has_content:
            return
        image = result.image()
        if image.isNull():
            return
        if image.width() > LIMIT.width() or image.height() > LIMIT.height():
            image = image.scaled(LIMIT, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.channel.send(image.convertToFormat(QImage.Format.Format_RGBA8888), self.fit)
