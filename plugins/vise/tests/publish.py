"""Run with GameSub's Windows Python. Exercise a real cross-process VISE HUD channel."""
from pathlib import Path
import os
import subprocess
import sys
import time

from PySide6.QtGui import QColor, QImage

from gamesub_overlay.vodka_hud import Channel

host = Path(sys.argv[1]).resolve()
with subprocess.Popen([host, '--live'], stdout=subprocess.PIPE, cwd=host.parent) as proc:
    pid = int(proc.stdout.readline())
    assert Channel.open(pid + 1) is None
    channel = Channel.open(pid)
    assert channel is not None
    image = QImage(1820, 1024, QImage.Format.Format_RGBA8888)
    image.fill(QColor(11, 30, 40, 77))
    image.setPixelColor(1024, 0, QColor(33, 0, 0, 77))
    try:
        for _ in range(100):
            channel.send(image, True)
            if channel.drawn:
                break
            time.sleep(.01)
        assert channel.drawn
    finally:
        channel.close()
    assert proc.wait(timeout=12) == 0
    assert Channel.open(pid) is None
print('Cross-process RGBA and draw acknowledgement OK')

# Send a real QML scene, then verify desktop fallback when the host exits.
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow
from gamesub_overlay import config, demo, hudstate, overlay
from gamesub_overlay.vodka_hud import HEADER

QQuickWindow.setSceneGraphBackend('software')
app = QGuiApplication(['hud', '-platform', os.getenv('QT_QPA_PLATFORM', 'offscreen')])
window = overlay.HudWindow()
window.resize(1920, 1080)
window.show_overlay()
state = hudstate.HudState(config.Settings(libraries=dict(radio=True, npc=True)))
state.caption = demo.sample_state('radio', 'zh-Hans')['caption']
window.set_state(state.snapshot())


def wait_for(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, 'HUD state transition timed out'
        loop = QEventLoop()
        QTimer.singleShot(30, loop.quit)
        loop.exec()


with subprocess.Popen([host, '--qml'], stdout=subprocess.PIPE, cwd=host.parent) as proc:
    pid = int(proc.stdout.readline())
    bridge = window.vodka_hud
    bridge.follow(pid)
    assert bridge.channel is not None and not bridge.active
    wait_for(lambda: bridge.active)
    seq = HEADER.unpack_from(bridge.channel.data)[1]
    state.caption = demo.sample_state('npc', 'zh-Hans')['caption']
    window.set_state(state.snapshot())
    wait_for(lambda: HEADER.unpack_from(bridge.channel.data)[1] != seq and bridge.active)
    wait_for(lambda: proc.poll() is not None)
    assert proc.returncode == 0
    wait_for(lambda: not bridge.active)
    bridge.follow(0)
    assert not bridge.timer.isActive() and bridge.channel is None
print('QML transparency, rendering acknowledgement and fallback OK')
