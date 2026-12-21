"""Run the unmodified upstream recognition backend (`python -m gamesub veyra-worker`)
and feed it PCM over its VASR pipe protocol, exactly as Veyra's GameSubController does.

Threads:
  * pump: moves audio blocks from the capture source into the worker's stdin,
          honouring the worker's byte credits and fencing discontinuities with epochs
  * reader: parses the worker's NDJSON stdout into events for the UI thread
"""

import json
import logging
import os
import queue
import struct
import subprocess
import sys
import threading
import time

from . import paths
from .capture import Block, FileSource, clock_us
from .config import Settings, write_enabled_manifest
from .i18n import tr

HEADER = struct.Struct('<IIQqII')
MAGIC = 0x52534156
CONFIG, RESET, AUDIO, QUIT, GAP = 1, 2, 3, 4, 5
PROTOCOL_V1, PROTOCOL_PCM = 1, 2
MAX_PAYLOAD = 16384
MAX_AUDIO_AGE_US = 500_000
DISCONTINUITY_US = 120_000
TOLERATED_FORWARD_GAP_US = 300_000
STARTUP_TIMEOUT_S = 180.0

CREATE_NO_WINDOW = 0x08000000
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000

log = logging.getLogger(__name__)


class CreditWatchdog:
    """Veyra's GameSubCreditWatchdog, sampled by the host while draining events.

    Count responsive time with unacknowledged PCM, never time spent suspended.
    Only the retry count crosses a worker restart.
    """

    RETRY_SECONDS = (5, 15, 30)

    def __init__(self, retries=0):
        self.retries = retries
        self.last_tick = None
        self.last_progress = 0
        self.healthy_since = None
        self.wait_ms = 0
        self.resume_after = 0

    def progress(self, now):
        self.last_progress = now
        self.wait_ms = 0

    def acknowledge(self, now):
        self.progress(now)
        if self.healthy_since is None:
            self.healthy_since = now
        if now - self.healthy_since >= 60_000:
            self.retries = 0

    def tick(self, now, pending):
        previous = self.last_tick
        self.last_tick = now
        if not pending:
            self.wait_ms = 0
            return False
        if previous is not None:
            if now - previous >= 250:
                self.resume_after = now + 250
            else:
                self.wait_ms += max(0, now - max(previous, self.last_progress))
        return self.wait_ms >= 3000 and now >= self.resume_after

    @property
    def retry_delay(self):
        return self.RETRY_SECONDS[self.retries] if self.retries < len(self.RETRY_SECONDS) else 0


def frame(kind: int, epoch: int, playout_us: int = 0, payload: bytes = b'') -> bytes:
    return HEADER.pack(MAGIC, kind, epoch, playout_us, len(payload), 0) + payload


class Worker:
    """One backend process bound to one audio source. Events are read with poll_events()."""

    def __init__(self, settings: Settings, source, language: str = 'zh-Hans', subtitle_pack: dict | None = None,
                 mission_session=None, credit_retries=0):
        self.settings = settings
        self.source = source
        self.events: queue.Queue[dict] = queue.Queue()
        self.status = tr('Loading subtitle resources…')
        self.error = ''
        self.ready = False
        self.startup_s = None
        self.epoch = 1
        self.npc_mode_revision = 0
        self._reset_pending = True
        self._config_pending = True
        self._native_pcm = False
        self._in_flight = 0
        self._credits = CreditWatchdog(credit_retries)
        self._credit_stalled = False
        self._last_audio_end_us = 0
        self._lock = threading.Condition()
        self._stop = threading.Event()
        self._stderr_tail = b''
        self._started = time.monotonic()

        manifest = write_enabled_manifest(settings, subtitle_pack)
        env = dict(os.environ)
        env['PYTHONPATH'] = str(paths.BACKEND)
        env['PYTHONIOENCODING'] = 'utf-8'
        env['OPENBLAS_NUM_THREADS'] = '1'
        env['OMP_NUM_THREADS'] = '1'
        if mission_session:
            env['GAMESUB_MISSION_SESSION'] = str(mission_session)
        env['GAMESUB_OBS_PORT'] = '0'
        if sys.platform == 'win32' and paths.COMPAT_DLL.is_file():
            env['GAMESUB_COMPAT_LIBRARY'] = str(paths.COMPAT_DLL)
            # Upstream only auto-enables isolated police discovery when the DLL sits
            # next to its package; we keep the DLL apart, so opt in explicitly.
            env.setdefault('GAMESUB_GROUPED_COMPAT', '1' if settings.police_in_process else 'process')
        if sys.platform == 'win32' and paths.STREAM_DLL.is_file():
            env['GAMESUB_STREAM_NATIVE_DLL'] = str(paths.STREAM_DLL)
        env['GAMESUB_POLICE_FAST_SCAN'] = '1' if settings.police_fast_scan else '0'
        python, extra_env = paths.background_python()
        env.update(extra_env)
        cmd = [python, '-X', 'utf8', '-u', '-m', 'gamesub', '--resources', str(manifest),
               '--language', language, 'veyra-worker']
        flags = CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS if sys.platform == 'win32' else 0
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     cwd=str(manifest.parent), env=env, creationflags=flags, bufsize=0)
        self._threads = [threading.Thread(target=f, name=n, daemon=True) for f, n in
                         ((self._read_stdout, 'GameSub-reader'), (self._read_stderr, 'GameSub-stderr'),
                          (self._pump, 'GameSub-pump'))]
        for t in self._threads:
            t.start()

    # -- public ------------------------------------------------------------------
    def poll_events(self):
        # The writer may itself be blocked in a full OS pipe. The UI timer
        # can still detect that stall without imposing a deadline on UI stalls.
        with self._lock:
            if self.ready and not self._stop.is_set():
                now = clock_us() // 1000
                if self._credits.tick(now, self._in_flight):
                    self._credit_stalled = True
                    delay = self._credits.retry_delay
                    log.warning('audio credit timeout: pending=%d bytes, age=%d ms, observed=%d ms, retry=%d s',
                                self._in_flight, now - self._credits.last_progress, self._credits.wait_ms, delay)
                    self._fail(tr('The recognition process could not keep up with the audio; matching stopped'),
                               retry_delay=delay, retry_count=self._credits.retries + 1)
        while True:
            try:
                yield self.events.get_nowait()
            except queue.Empty:
                return

    @property
    def alive(self) -> bool:
        return self.proc.poll() is None

    def set_offset(self, offset_ms: int):
        with self._lock:
            self.settings.offset_ms = max(-5000, min(5000, int(offset_ms)))
            self._config_pending = True

    def set_npc_mode(self, mode: int):
        with self._lock:
            if self.settings.npc_mode != mode:
                self.settings.npc_mode = mode
                self.npc_mode_revision += 1
                self._config_pending = True

    def close(self):
        self._stop.set()
        with self._lock:
            self._lock.notify_all()
        try:
            if self.alive and not self._credit_stalled:
                self.proc.stdin.write(frame(QUIT, self.epoch))
                self.proc.stdin.close()
                self.proc.wait(2)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if self.alive:
            self.proc.kill()
            self.proc.wait(2)

    # -- protocol ----------------------------------------------------------------
    def _fail(self, message: str, **details):
        if not self.error:
            self.error = message
            self.events.put(dict(event='_failed', message=message, **details))
        self._stop.set()

    def _config_payload(self) -> bytes:
        s = self.settings
        cfg = dict(protocol=PROTOCOL_PCM if self._native_pcm else PROTOCOL_V1, offset_ms=s.offset_ms,
                   media_stereo_filter=s.media_stereo_filter,
                   npc_mode='completion' if s.npc_mode == 1 else 'precision',
                   npc_mode_revision=self.npc_mode_revision, caption_size=max(0, min(2, s.size)),   # the backend knows 0-2; larger/smaller sizes are ours
                   caption_position=['belowOfficial', 'top', 'aboveOfficial'].index(s.position)
                   if s.position in ('belowOfficial', 'top', 'aboveOfficial') else 0)
        if self._native_pcm:
            cfg.update(sample_rate=self.source.rate, channels=self.source.channels,
                       channel_mask=self.source.channel_mask, sample_format='f32le')
        return json.dumps(cfg, separators=(',', ':')).encode()

    def _write(self, data: bytes):
        self.proc.stdin.write(data)

    def _markers(self) -> list[bytes]:
        out = []
        if self._reset_pending:
            out.append(frame(RESET, self.epoch))
            self._reset_pending = False
        if self._config_pending:
            out.append(frame(CONFIG, self.epoch, 0, self._config_payload()))
            self._config_pending = False
        return out

    def _new_epoch(self):
        self.epoch += 1
        self._reset_pending = True
        self._config_pending = True
        self._last_audio_end_us = 0
        self.events.put(dict(event='_gap', epoch=self.epoch))

    def _credit_limit(self) -> int:
        # The original 128 ms of audio in flight, at the negotiated format.
        return max(MAX_PAYLOAD, self.source.rate * self.source.channels * 4 * 128 // 1000)

    def _pump(self):
        try:
            while not self._stop.is_set():
                with self._lock:
                    while not self.ready and not self._stop.is_set():
                        self._lock.wait(.1)
                        if time.monotonic() - self._started > STARTUP_TIMEOUT_S:
                            self._fail(tr('Timed out loading subtitle resources'))
                if self._stop.is_set():
                    return
                try:
                    block: Block = self.source.blocks.get(timeout=.1)
                except queue.Empty:
                    continue
                payload = block.pcm.astype('<f4', copy=False).tobytes()
                with self._lock:
                    while self._in_flight + len(payload) > self._credit_limit() and not self._stop.is_set():
                        self._lock.wait(.05)
                    if self._stop.is_set():
                        return
                    # Recheck freshness after waiting for space, including on resume.
                    if clock_us() - block.playout_us > MAX_AUDIO_AGE_US:
                        if self._last_audio_end_us:
                            self._new_epoch()
                        continue
                    if self._last_audio_end_us:
                        gap = block.playout_us - self._last_audio_end_us
                        if gap < -DISCONTINUITY_US or gap > TOLERATED_FORWARD_GAP_US:
                            self._new_epoch()
                    # Build the frames under the lock but write them after releasing it:
                    # the reader thread needs the lock to apply credits, and the worker
                    # stops reading stdin if its stdout (credits) is not drained.
                    out = self._markers()
                    frames = len(block.pcm)
                    self._last_audio_end_us = block.playout_us + frames * 1_000_000 // block.rate
                    step = max(1, MAX_PAYLOAD // (4 * self.source.channels)) * 4 * self.source.channels
                    if not self._in_flight:
                        self._credits.progress(clock_us() // 1000)
                    for i in range(0, len(payload), step):
                        part = payload[i:i + step]
                        stamp = block.playout_us + (i // (4 * self.source.channels)) * 1_000_000 // block.rate
                        self._in_flight += len(part)
                        out.append(frame(AUDIO, self.epoch, stamp, part))
                self._write(b''.join(out))
        except (OSError, ValueError) as exc:
            if not self._stop.is_set():
                self._fail(tr('Could not send audio to the recognition process: {error}', error=exc))

    def _read_stderr(self):
        for chunk in iter(lambda: self.proc.stderr.read(4096), b''):
            self._stderr_tail = (self._stderr_tail + chunk)[-4000:]

    def _read_stdout(self):
        buffer = b''
        try:
            for chunk in iter(lambda: self.proc.stdout.read(65536), b''):
                buffer += chunk
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    if line.strip():
                        self._handle(json.loads(line))
        except ValueError:
            self._fail(tr('Could not read data from the recognition process'))
        code = self.proc.wait()
        if not self._stop.is_set():
            tail = self._stderr_tail.decode('utf-8', 'replace').strip().splitlines()[-3:]
            self._fail(tr('The recognition process exited ({code})', code=code) + (': ' + ' '.join(tail) if tail else ''))

    def _start_audio(self):
        with self._lock:
            if self.ready or self._stop.is_set():
                return
            self.ready = True
            self.startup_s = time.monotonic() - self._started
            self._config_pending = True
            if isinstance(self.source, FileSource):
                self.source.begin_playback()
            self._lock.notify_all()

    def _handle(self, event: dict):
        kind = event.get('event')
        if kind == 'credit':
            with self._lock:
                refund = min(self._in_flight, int(event.get('bytes', 0)))
                if refund > 0:
                    self._in_flight -= refund
                    self._credits.acknowledge(clock_us() // 1000)
                    self._lock.notify_all()
            return
        if kind == 'ready':
            self._native_pcm = PROTOCOL_PCM in event.get('audio_protocols', [])
            if not event.get('reports_resource_status') or not isinstance(self.source, FileSource):
                self._start_audio()
        elif kind == 'error':
            issues = event.get('issues') or []
            detail = '；'.join(f"{i.get('channel')}: {i.get('message') or i.get('part')}" for i in issues)
            self._fail(tr('Subtitles: {detail}', detail=detail or str(event.get('message', ''))[:240]))
            return
        elif kind == 'resource_status':
            loading, loaded = event.get('loading', 0), event.get('loaded', 0)
            issues = event.get('issues') or []
            if loaded and not loading and not self.ready:
                self._start_audio()
            self.status = (tr('Loading subtitle resources…') if loading else tr('Listening') if loaded
                           else tr('No subtitle resources available'))
            if issues:
                self.status += ' ' + tr('(some resources are not ready)')
        elif kind in ('caption', 'music', 'police'):
            # Ignore results from an older epoch, offset or NPC policy.
            s = self.settings
            if (event.get('epoch') != self.epoch or event.get('offset_ms') != s.offset_ms
                    or event.get('npc_mode', 'precision') != ('completion' if s.npc_mode == 1 else 'precision')
                    or event.get('npc_mode_revision', 0) != self.npc_mode_revision):
                return
        self.events.put(event)
