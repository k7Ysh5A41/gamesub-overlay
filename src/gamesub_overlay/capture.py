"""WASAPI device/process loopback capture and real-time WAV file replay.

Sources deliver fixed 10 ms blocks of interleaved float32 PCM at the source's
own rate and channel count, stamped with the playout time on the QueryPerformanceCounter
clock in microseconds -- the clock the upstream worker uses (time.perf_counter_ns).
"""

import ctypes
from dataclasses import dataclass
import queue
import sys
import threading
import time

import numpy as np


def clock_us() -> int:
    return time.perf_counter_ns() // 1000


SOUND_THRESHOLD = 0.001  # about -60 dBFS: quieter than this counts as silence

# Default WAVEFORMATEXTENSIBLE speaker masks by channel count.
CHANNEL_MASKS = {1: 0x4, 2: 0x3, 3: 0x7, 4: 0x33, 5: 0x37, 6: 0x3F, 7: 0x13F, 8: 0x63F}


@dataclass
class Block:
    pcm: np.ndarray          # (frames, channels) float32
    rate: int
    playout_us: int          # time the first frame was played


class _Source:
    def __init__(self):
        self.blocks: queue.Queue[Block] = queue.Queue(maxsize=400)  # ~4 s
        self.dropped = 0
        self.rate = 0
        self.channels = 0
        self.name = ''
        self._recorder = None
        self._recorder_lock = threading.Lock()
        self.heard_sound = False   # anything above about -60 dBFS since this source opened

    @property
    def channel_mask(self) -> int:
        return CHANNEL_MASKS.get(self.channels, (1 << self.channels) - 1)

    def _emit(self, block: Block):
        if not self.heard_sound and len(block.pcm) and float(np.abs(block.pcm).max()) > SOUND_THRESHOLD:
            self.heard_sound = True
        with self._recorder_lock:
            if self._recorder is not None:
                self._recorder.write(block.pcm)
        try:
            self.blocks.put_nowait(block)
        except queue.Full:
            self.dropped += 1

    # -- "record while testing" ------------------------------------------------
    def start_recording(self, path) -> None:
        import soundfile as sf
        with self._recorder_lock:
            if self._recorder is not None:
                return
            self._recorder = sf.SoundFile(str(path), 'w', self.rate, self.channels, subtype='FLOAT')

    def stop_recording(self) -> None:
        with self._recorder_lock:
            if self._recorder is not None:
                self._recorder.close()
                self._recorder = None

    @property
    def recording(self) -> bool:
        return self._recorder is not None

    def close(self):
        self.stop_recording()


class _LiveSource(_Source):
    def _set_format(self, rate, channels):
        self.rate, self.channels = rate, channels
        self._frames = rate // 100
        self._pending = np.empty((0, channels), np.float32)
        self._pending_start_us = 0

    def _append(self, chunk, start_us, discontinuity=False):
        if discontinuity or not len(self._pending):
            self._pending_start_us = start_us
            self._pending = chunk
        else:
            self._pending = np.concatenate([self._pending, chunk])
        while len(self._pending) >= self._frames:
            head, self._pending = self._pending[:self._frames], self._pending[self._frames:]
            self._emit(Block(head, self.rate, self._pending_start_us))
            self._pending_start_us += self._frames * 1_000_000 // self.rate


PROCESS_AUDIO_MIN_BUILD = 19041  # Windows 10 version 2004


def process_audio_supported() -> bool:
    """Offer process loopback from the same build as OBS win-wasapi.

    The activation API is documented for 20348+, but also works on earlier
    Windows 10 builds. WASAPI activation decides whether capture can start.
    """
    if sys.platform != 'win32':
        return False
    version = sys.getwindowsversion()
    # Compatibility mode can report an older build than the installed kernel.
    return max(version.build, version.platform_version[2]) >= PROCESS_AUDIO_MIN_BUILD


class ProcessSource(_LiveSource):
    """Capture just the target window's process tree, independently of output devices."""

    def __init__(self, pid: int, name: str):
        super().__init__()
        from .paths import NATIVE
        import _overlapped
        self.pid = pid
        self.name = f'{name} (PID {pid})'
        self.error = ''
        self.started = threading.Event()
        self._set_format(48000, 2)
        capture = ctypes.CDLL(str(NATIVE / 'gs_process_audio.dll')).capture_process
        push = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint64, ctypes.c_int)
        capture.argtypes = (ctypes.c_uint32, ctypes.c_void_p, push)
        capture.restype = ctypes.c_int32
        self._lock = threading.Lock()
        self._stop = _overlapped.CreateEvent(None, True, False, None)
        self._thread = threading.Thread(target=self._run, args=(capture, push(self._packet)),
                                        name='process-loopback', daemon=True)
        self._thread.start()

    def _packet(self, data, frames, playout_us, discontinuity):
        if not frames:
            self.started.set()
            return 1
        try:
            if data:
                # WASAPI releases the packet as soon as this callback returns.
                raw = (ctypes.c_int16 * (frames * 2)).from_address(data)
                chunk = np.ctypeslib.as_array(raw).reshape(-1, 2).astype(np.float32)
                chunk *= 1 / 32768
            else:
                chunk = np.zeros((frames, 2), np.float32)
            self._append(chunk, playout_us or clock_us() - frames * 1_000_000 // self.rate, discontinuity)
            return 1
        except Exception as exc:
            self.error = str(exc)
            return 0

    def _run(self, capture, push):
        import _winapi
        try:
            hr = capture(self.pid, self._stop, push)
            if hr < 0 and not self.error:
                self.error = f'HRESULT 0x{hr & 0xffffffff:08X}'
        except Exception as exc:
            self.error = str(exc)
        finally:
            with self._lock:
                _winapi.CloseHandle(self._stop)
                self._stop = None

    def close(self):
        import _overlapped
        with self._lock:
            if self._stop is not None:
                _overlapped.SetEvent(self._stop)
        self._thread.join(timeout=2)
        super().close()


class LoopbackSource(_LiveSource):
    def __init__(self, device: int | None = None):
        super().__init__()
        import pyaudiowpatch as pyaudio
        self._pa = pyaudio.PyAudio()
        try:
            info = (self._pa.get_default_wasapi_loopback() if device is None
                    else self._pa.get_device_info_by_index(device))
        except Exception:
            self._pa.terminate()
            raise
        self.name = info['name']
        self.index = int(info['index'])
        self._set_format(int(info['defaultSampleRate']), int(info['maxInputChannels']))

        def callback(data, frames, time_info, status):
            now = clock_us()
            chunk = np.frombuffer(data, dtype='<f4').reshape(-1, self.channels)
            start_us = now - len(chunk) * 1_000_000 // self.rate
            self._append(chunk.copy(), start_us)
            return (None, pyaudio.paContinue)

        self._stream = self._pa.open(format=pyaudio.paFloat32, channels=self.channels, rate=self.rate,
                                     input=True, input_device_index=info['index'],
                                     frames_per_buffer=self._frames, stream_callback=callback)
        # "Default output device" follows Windows: when the default changes (headset plugged in,
        # USB speaker reconnected, streaming software...), the app reopens the new one.
        self.follows_default = device is None
        self.default_changed = False
        if self.follows_default:
            import threading
            self._watch_stop = threading.Event()
            threading.Thread(target=self._watch_default, name='default-device-watch', daemon=True).start()

    def _watch_default(self):
        import pyaudiowpatch as pyaudio
        while not self._watch_stop.wait(3.0):
            try:
                pa = pyaudio.PyAudio()      # a fresh instance sees the current default
                try:
                    name = pa.get_default_wasapi_loopback()['name']
                finally:
                    pa.terminate()
            except Exception:
                continue
            if name != self.name:
                self.default_changed = True
                return

    def close(self):
        if getattr(self, '_watch_stop', None) is not None:
            self._watch_stop.set()
        try:
            self._stream.stop_stream()
            self._stream.close()
        finally:
            self._pa.terminate()
            super().close()


class FileSource(_Source):
    """Replays a WAV/FLAC file in real time, as if it were playing on the speakers."""

    def __init__(self, path, start: float = 0.0, loop: bool = False):
        super().__init__()
        import soundfile as sf
        self._file = sf.SoundFile(str(path))
        self.name = f'file:{path}'
        self.rate = self._file.samplerate
        self.channels = min(self._file.channels, 8)
        self._file.seek(int(start * self.rate))
        self._loop = loop
        self._stop = threading.Event()
        self._play = threading.Event()
        self._thread = threading.Thread(target=self._run, name='FileSource', daemon=True)
        self._thread.start()

    def begin_playback(self):
        """Start the replay clock only after the selected recognition libraries have opened."""
        self._play.set()

    def pause_playback(self):
        self._play.clear()

    def _run(self):
        frames = self.rate // 100
        anchor = None
        while not self._stop.is_set():
            if anchor is None or not self._play.is_set():
                self._play.wait()
                if self._stop.is_set():
                    return
                anchor = clock_us()
                sent = 0
            pcm = self._file.read(frames, dtype='float32', always_2d=True)[:, :self.channels]
            if len(pcm) < frames:
                if not self._loop:
                    return
                self._file.seek(0)
                continue
            playout = anchor + sent * 1_000_000 // self.rate
            delay = (playout + frames * 1_000_000 // self.rate - clock_us()) / 1e6
            if delay > 0:
                time.sleep(delay)
            self._emit(Block(np.ascontiguousarray(pcm), self.rate, playout))
            sent += frames

    @property
    def finished(self) -> bool:
        return not self._thread.is_alive()

    def close(self):
        self._stop.set()
        self._play.set()
        self._thread.join(2)
        self._file.close()
        super().close()


def list_loopback_devices():
    import pyaudiowpatch as pyaudio
    pa = pyaudio.PyAudio()
    try:
        default = pa.get_default_wasapi_loopback()['index']
        return [(d['index'], d['name'], int(d['defaultSampleRate']), int(d['maxInputChannels']), d['index'] == default)
                for d in pa.get_loopback_device_info_generator()]
    finally:
        pa.terminate()


def probe_devices(seconds: float = 1.5, skip=()):
    """Listen to every loopback device at once for a moment; return [(index, name, peak)] loudest first."""
    import pyaudiowpatch as pyaudio
    pa = pyaudio.PyAudio()
    streams, peaks = [], {}
    try:
        for d in pa.get_loopback_device_info_generator():
            if d['index'] in skip:
                continue
            channels = int(d['maxInputChannels'])
            peaks[d['index']] = [d['name'], 0.0]

            def callback(data, frames, time_info, status, index=d['index']):
                pcm = np.frombuffer(data, dtype='<f4')
                if len(pcm):
                    peaks[index][1] = max(peaks[index][1], float(np.abs(pcm).max()))
                return (None, pyaudio.paContinue)
            try:
                streams.append(pa.open(format=pyaudio.paFloat32, channels=channels,
                                       rate=int(d['defaultSampleRate']), input=True,
                                       input_device_index=d['index'], stream_callback=callback))
            except Exception:
                peaks.pop(d['index'], None)
        time.sleep(seconds)
    finally:
        for stream in streams:
            try:
                stream.stop_stream()
                stream.close()
            except Exception:
                pass
        pa.terminate()
    return sorted(((i, name, peak) for i, (name, peak) in peaks.items()), key=lambda r: -r[2])
