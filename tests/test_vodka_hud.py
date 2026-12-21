import json
from unittest.mock import Mock

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

from gamesub_overlay import app, overlay
from gamesub_overlay.config import GAME_PROCESSES, Settings
from gamesub_overlay.vodka_hud import Channel, HEADER, MAGIC


def test_rgba_unchanged_frames_and_clear():
    data = bytearray(HEADER.size + 16)
    ch = Channel(None, data)
    image = QImage(2, 2, QImage.Format.Format_RGBA8888)
    image.fill(QColor(11, 22, 33, 44))
    ch.write(image, True, 500)
    assert HEADER.unpack_from(data) == (MAGIC, 1, 500, 2, 2, 1, 0)
    assert data[HEADER.size:] == bytes([11, 22, 33, 44]) * 4
    HEADER.pack_into(data, 0, MAGIC, 1, 500, 2, 2, 1, 501)
    ch.write(image.copy(), True, 550)
    assert ch.drawn == 501
    assert HEADER.unpack_from(data)[1:3] == (1, 550)
    other = image.copy()
    other.fill(QColor(99, 0, 0, 255))
    ch.write(other, False, 560)
    assert HEADER.unpack_from(data)[1:6] == (2, 560, 2, 2, 0)
    ch.write(None, False, 590)
    assert HEADER.unpack_from(data) == (MAGIC, 0, 590, 0, 0, 0, 0)


def test_vodka_added_to_old_default_only(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'game_processes': GAME_PROCESSES[:-1]}))
    assert 'vodka.exe' in Settings.load(path).game_processes
    Settings(game_processes=['custom.exe'], vodka_hud=False).save(path)
    saved = Settings.load(path)
    assert saved.game_processes == ['custom.exe'] and not saved.vodka_hud


def test_only_send_to_visible_selected_vodka(monkeypatch):
    ui = app.OverlayApp.__new__(app.OverlayApp)
    ui.settings = Settings()
    ui._target_hwnd = ui._window_seen_at = ui._window_audio_pid = None
    ui._target_pid = 0
    ui.window = Mock()
    follow = ui.window.vodka_hud.follow
    pid, minimized = 120, False
    monkeypatch.setattr(overlay, 'find_window', lambda _: 5)
    monkeypatch.setattr(overlay, 'window_pid', lambda hwnd: pid)
    monkeypatch.setattr(overlay, 'process_name', lambda p: 'Vodka.EXE' if p == 120 else 'example.exe')
    monkeypatch.setattr(overlay, 'is_minimized', lambda hwnd: minimized)
    monkeypatch.setattr(overlay, 'client_rect', lambda hwnd: QRect(0, 0, 2560, 1080))
    monkeypatch.setattr(overlay, 'physical_to_logical', lambda rect: rect)
    ui._update_geometry()
    follow.assert_called_with(120, True)
    minimized = True
    ui._update_geometry()
    follow.assert_called_with(0, True)
    minimized = False
    ui.settings.vodka_hud = False
    ui._update_geometry()
    follow.assert_called_with(0, True)
    ui.settings.vodka_hud = True
    ui.settings.fit_16x9 = False
    ui._update_geometry()
    follow.assert_called_with(120, False)
    pid = 121
    ui._update_geometry()
    follow.assert_called_with(0, False)
