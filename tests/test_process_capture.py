import os
import time
from types import SimpleNamespace

import numpy as np
import pytest

from gamesub_overlay import capture
from gamesub_overlay.capture import ProcessSource, process_audio_supported


@pytest.mark.parametrize('build, kernel_build, supported', [
    (18363, 18363, False),
    (19040, 19040, False),
    (19041, 19041, True),
    (19045, 19041, True),
    (9200, 19041, True),  # compatibility mode
    (20348, 20348, True),
    (22631, 22621, True),
])
def test_window_audio_build_gate(monkeypatch, build, kernel_build, supported):
    version = SimpleNamespace(build=build, platform_version=(10, 0, kernel_build))
    monkeypatch.setattr(capture, 'sys', SimpleNamespace(platform='win32', getwindowsversion=lambda: version))
    assert process_audio_supported() is supported


def test_window_audio_not_offered_outside_windows(monkeypatch):
    monkeypatch.setattr(capture, 'sys', SimpleNamespace(platform='linux'))
    assert not process_audio_supported()


def test_process_packets_are_copied_split_and_timestamped():
    src = ProcessSource.__new__(ProcessSource)
    super(ProcessSource, src).__init__()
    src._set_format(48000, 2)
    samples = np.tile(np.array([-32768, 16384], dtype=np.int16), (720, 1))
    assert src._packet(samples.ctypes.data, len(samples), 100000, 0)
    samples.fill(0)  # WASAPI can now recycle the buffer
    assert src._packet(None, 240, 115000, 0)
    a, b = src.blocks.get_nowait(), src.blocks.get_nowait()
    assert a.rate == 48000 and a.pcm.dtype == np.float32 and a.pcm.shape == (480, 2)
    assert np.all(a.pcm == [-1, .5]) and src.heard_sound
    assert (a.playout_us, b.playout_us) == (100000, 110000)
    assert np.all(b.pcm[:240] == [-1, .5]) and not b.pcm[240:].any()
    assert src._packet(None, 120, 120000, 0)
    assert src._packet(None, 480, 700000, 1)
    assert src.blocks.get_nowait().playout_us == 700000
    assert src.blocks.empty()


@pytest.mark.skipif(not process_audio_supported(), reason='Requires Windows 10 version 2004 or later')
def test_native_capture_can_stop_while_silent():
    src = ProcessSource(os.getpid(), 'pytest')
    try:
        deadline = time.monotonic() + 12
        while not src.error and not src.started.wait(.05) and time.monotonic() < deadline:
            pass
        if src.error in {'HRESULT 0x88890010', 'HRESULT 0x80070426', 'HRESULT 0x80070422'}:
            pytest.skip(f'Windows Audio service unavailable ({src.error})')
        assert not src.error
        assert src.started.is_set()
    finally:
        src.close()
    assert not src._thread.is_alive()
