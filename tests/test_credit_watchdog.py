"""Regression cases for Veyra #6 and the standalone worker/Qt boundary."""
import queue
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from gamesub_overlay import app, worker
from gamesub_overlay.config import Settings
from gamesub_overlay.hudstate import HudState
from gamesub_overlay.worker import CreditWatchdog, Worker


def test_idle_and_delayed_host_are_not_slow_audio():
    watch = CreditWatchdog()
    assert not watch.tick(0, False)
    assert not watch.tick(120_000, False)
    watch.progress(120_000)
    assert not watch.tick(120_020, True)
    assert not watch.tick(124_020, True)
    assert watch.wait_ms == 20
    watch.acknowledge(124_021)
    assert not watch.tick(124_040, False)
    assert watch.wait_ms == 0


def test_worker_stall_counts_responsive_ticks_across_host_stall():
    watch = CreditWatchdog()
    watch.progress(0)
    for ms in range(0, 1001, 20):
        assert not watch.tick(ms, True)
    assert not watch.tick(6000, True)
    assert watch.wait_ms == 1000
    for ms in range(6020, 8000, 20):
        assert not watch.tick(ms, True)
    assert watch.tick(8000, True)


def test_resume_grace_and_partial_credit_near_deadline():
    watch = CreditWatchdog()
    watch.progress(0)
    for ms in range(0, 3000, 20):
        assert not watch.tick(ms, True)
    assert not watch.tick(6000, True)
    assert not watch.tick(6020, True)
    assert not watch.tick(6100, True)
    watch.acknowledge(6101)
    for ms in range(6120, 9120, 20):
        assert not watch.tick(ms, True)
    assert watch.tick(9120, True)


def test_retry_budget_requires_sustained_recovery():
    assert [CreditWatchdog(n).retry_delay for n in range(4)] == [5, 15, 30, 0]
    watch = CreditWatchdog(3)
    watch.acknowledge(10_000)
    watch.acknowledge(69_999)
    assert watch.retry_delay == 0
    watch.acknowledge(70_000)
    assert watch.retry_delay == 5


def test_poll_detects_even_a_blocked_writer_and_skips_quit_write(monkeypatch):
    w = Worker.__new__(Worker)
    w._lock = threading.Condition()
    w._stop = threading.Event()
    w._credits = CreditWatchdog()
    w._in_flight = 512
    w.ready = True
    w.error = ''
    w.events = queue.Queue()
    w.proc = Mock()
    w.proc.poll.return_value = None
    now = 0
    monkeypatch.setattr(worker, 'clock_us', lambda: now * 1000)
    for now in range(0, 3000, 100):
        assert not list(w.poll_events())
    w._handle(dict(event='credit', bytes=128))
    assert w._in_flight == 384
    for now in range(3000, 5900, 100):
        w._handle(dict(event='credit', bytes=0))
        assert not list(w.poll_events())
    now = 5900
    failure, = w.poll_events()
    assert failure['event'] == '_failed' and failure['retry_delay'] == 5
    assert not list(w.poll_events())
    w.close()
    w.proc.stdin.write.assert_not_called()
    w.proc.kill.assert_called_once()


@pytest.mark.parametrize('cancel', [False, True])
def test_retry_discards_stale_hud_and_respects_manual_stop(monkeypatch, cancel):
    overlay = app.OverlayApp.__new__(app.OverlayApp)
    overlay._credit_retry = None
    overlay.state = HudState(Settings())
    overlay.state.police = {'old': True}
    overlay._got_result = True
    overlay.window = Mock()
    overlay.window.devicePixelRatio.return_value = 1
    overlay._set_status = Mock()
    overlay._start_worker = Mock()
    overlay.demo_mode = False
    overlay.source = source = Mock(default_changed=False, recording=True)
    overlay.worker = old = Mock()
    old.poll_events.return_value = [dict(event='_failed', retry_delay=5, retry_count=1),
                                    dict(event='caption', source='obsolete')]
    monkeypatch.setattr(app, 'time', SimpleNamespace(monotonic=lambda: now))
    now = 10
    overlay._tick()
    old.close.assert_called_once()
    assert not overlay._got_result and not overlay.state.has_police
    assert overlay.state.caption is None
    source.close.assert_not_called()
    now = 14.99
    overlay._tick()
    overlay._start_worker.assert_not_called()
    if cancel:
        overlay.stop()
    now = 15
    overlay._tick()
    if cancel:
        overlay._start_worker.assert_not_called()
        source.close.assert_called_once()
    else:
        overlay._start_worker.assert_called_once_with(credit_retries=1)
        assert overlay.source is source
