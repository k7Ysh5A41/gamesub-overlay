from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gamesub_overlay import app, overlay
from gamesub_overlay.config import MONITOR, Settings


@pytest.fixture
def tray(monkeypatch):
    ui = app.OverlayApp.__new__(app.OverlayApp)
    ui.settings = Settings(fit_16x9=False)
    ui.replay = ui.demo_mode = False
    ui.worker = ui.source = ui._target_hwnd = ui._window_seen_at = None
    ui._window_audio_pid = ui._credit_retry = None
    ui._target_pid = 0
    ui.window, ui.state = Mock(), Mock()
    ui.tray, ui._notify, ui.save = Mock(), Mock(), Mock()
    ui._start_worker, ui._apply_subtitle_language = Mock(), Mock()
    ui.ensure_data_dir = Mock(return_value=True)
    target = SimpleNamespace(hwnd=None, pids={}, minimized=False)
    monkeypatch.setattr(app, 'process_audio_supported', lambda: True)
    monkeypatch.setattr(overlay, 'find_window', lambda patterns: target.hwnd)
    monkeypatch.setattr(overlay, 'window_pid', lambda hwnd: target.pids.get(hwnd, 0))
    monkeypatch.setattr(overlay, 'process_name', lambda pid: 'game.exe')
    monkeypatch.setattr(overlay, 'is_minimized', lambda hwnd: target.minimized)
    monkeypatch.setattr(overlay, 'client_rect', lambda hwnd: None)
    monkeypatch.setattr(overlay, 'monitor_rect', Mock())
    monkeypatch.setattr(app, 'LoopbackSource', Mock())
    monkeypatch.setattr(app, 'ProcessSource', Mock(side_effect=lambda pid, name: Mock(pid=pid)))
    return ui, target


def test_wait_follow_minimize_exit_and_relaunch(tray):
    ui, target = tray
    ui.start()
    assert ui._window_audio_pid == 0
    assert ui.source is None and not ui._start_worker.called
    assert ui._health_lines()[0].startswith('…')
    target.hwnd, target.pids = 42, {42: 200}
    ui._update_geometry()
    old = ui.source
    app.ProcessSource.assert_called_once_with(200, 'game.exe')
    target.minimized = True
    ui._update_geometry()
    assert ui.source is old
    target.minimized = False
    target.hwnd, target.pids = None, {}
    ui.worker = worker = Mock()
    ui._update_geometry()
    old.close.assert_called_once()
    worker.close.assert_called_once()
    assert ui.source is None and ui._window_audio_pid == 0
    target.hwnd, target.pids = 70, {70: 300}
    ui._update_geometry()
    assert ui.source.pid == 300
    assert ui._start_worker.call_count == 2
    app.LoopbackSource.assert_not_called()


def test_reused_handle_resolves_the_chosen_window_again(tray):
    ui, target = tray
    ui.start()
    target.hwnd, target.pids = 42, {42: 200}
    ui._set_target('game.exe')
    original = ui.source
    target.hwnd, target.pids = 50, {42: 999, 50: 300}
    ui._update_geometry()
    original.close.assert_called_once()
    assert ui.source.pid == 300
    assert ui._target_hwnd == 50


def test_selecting_window_switches_audio_and_device_override_persists(tray, tmp_path):
    ui, target = tray
    ui.settings.device = 7
    ui.start()
    app.LoopbackSource.assert_called_once_with(7)
    target.hwnd, target.pids = 10, {10: 20}
    ui._set_target('game.exe')
    app.ProcessSource.assert_called_once_with(20, 'game.exe')
    ui.source.recording = False
    ui._set_audio_source(None)
    app.LoopbackSource.assert_called_with(None)
    ui.settings.save(tmp_path / 'settings.json')
    ui.settings = Settings.load(tmp_path / 'settings.json')
    assert not ui._use_window_audio
    ui.source.recording = False
    ui._set_audio_source('window')
    assert ui.source.pid == 20
    ui._set_target(MONITOR)
    assert ui._window_audio_pid is None
    assert ui.source is app.LoopbackSource.return_value


def test_activation_error_waits_for_new_target_without_capturing_system_audio(tray):
    ui, target = tray
    target.hwnd, target.pids = 10, {10: 20}
    ui._update_geometry()
    app.ProcessSource.side_effect = OSError('activation failed')
    ui.start()
    ui._update_geometry()
    ui._notify.assert_called_once()
    app.ProcessSource.assert_called_once()
    app.LoopbackSource.assert_not_called()
    assert ui.source is None and ui._window_audio_pid == 20


def test_unsupported_windows_keeps_device_and_replay_stays_independent(tray, monkeypatch):
    ui, target = tray
    monkeypatch.setattr(app, 'process_audio_supported', lambda: False)
    target.hwnd, target.pids = 10, {10: 20}
    ui._set_target('game.exe')
    ui.start()
    app.LoopbackSource.assert_called_once_with(None)
    monkeypatch.setattr(app, 'process_audio_supported', lambda: True)
    monkeypatch.setattr(app, 'FileSource', Mock())
    ui.replay, ui.replay_start, ui.loop = 'sample.wav', 0, False
    ui.start()
    ui._set_target('other.exe')
    app.FileSource.assert_called_once_with('sample.wav', 0, False)
    app.ProcessSource.assert_not_called()


def test_closed_or_unconfigured_app_stays_stopped(tray):
    ui, target = tray
    ui.ensure_data_dir.return_value = False
    ui.start()
    target.hwnd, target.pids = 10, {10: 20}
    ui._update_geometry()
    app.ProcessSource.assert_not_called()
    ui.ensure_data_dir.return_value = True
    ui.start()
    ui.stop()
    target.hwnd, target.pids = 11, {11: 21}
    ui._update_geometry()
    assert ui.source is None
    app.ProcessSource.assert_called_once()
