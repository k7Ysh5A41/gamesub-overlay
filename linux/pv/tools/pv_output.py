# SPDX-License-Identifier: GPL-3.0-only
"""Optional live PCM from this bridge's PengVIn parent, via native PipeWire.

Requires the PengVIn playback node and WirePlumber. Never try a generic
recording device, a sink monitor, PulseAudio, or an automatic target.
"""

import json
import os
import re
import secrets
import select
import subprocess
import threading
import time
from collections import deque
from contextlib import contextmanager

import numpy as np

_DUMP = "/usr/bin/pw-dump"
_CAT = "/usr/bin/pw-cat"
_RETRY = 1.0
_CHANNELS = 3
_FRAME = _CHANNELS * 4
_BLOCK = 480 * _FRAME
_PERIOD = 10_000
_GUARDS = ("node.dont-fallback", "node.dont-reconnect", "node.dont-move")
_END = re.compile(br"(?m)^(?:\[[^\r\n]*)?\]\r?\n")


class _Unavailable(Exception):
    """Only static reason codes may cross the status boundary."""


def _us():
    return time.monotonic_ns() // 1000


def _uint(value):
    if type(value) is int:
        return value if 0 < value < 0xffffffff else None
    if isinstance(value, str) and re.fullmatch("[1-9][0-9]{0,9}", value):
        return _uint(int(value))
    return None


def _owned(props, pid):
    # pipewire.sec.* is set by the local daemon from the client's credentials.
    # A matching self-reported application.process.id alone is insufficient.
    return (_uint(props.get("pipewire.sec.pid")) == pid
            and str(props.get("pipewire.sec.uid")) == str(os.getuid())
            and _uint(props.get("application.process.id", pid)) == pid)


def _env():
    # Python is started by the plugin with a minimal environment. Do not
    # inherit alternate remotes, targets, or arbitrary PipeWire options.
    runtime = "/run/user/" + str(os.getuid())
    return {"XDG_RUNTIME_DIR": runtime, "PIPEWIRE_RUNTIME_DIR": runtime,
            "PIPEWIRE_REMOTE": "pipewire-0", "PATH": "/usr/bin:/bin", "LANG": "C"}


def _raw_option():
    # pw-cat 0.3.85 / 1.0 / 1.2 write raw frames for '-'. Newer versions
    # (e.g. 1.4.9) require --raw, otherwise stdout may be a container file.
    help_text = subprocess.run([_CAT, "--help"], env=_env(), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               check=True, timeout=1).stdout
    required = (b"--record", b"--target", b"--properties", b"--channel-map", b"--format")
    if not all(opt in help_text for opt in required):
        raise _Unavailable("unsupported")
    return ["--raw"] if b"--raw" in help_text else []


def _record_args(serial, name):
    if _uint(serial) is None:
        raise _Unavailable("no-target")
    props = {key: True for key in _GUARDS}
    props.update({"node.name": name, "node.passive": True, "stream.capture.sink": False,
                  "stream.dont-remix": True})
    return [_CAT, "--record", *_raw_option(), "--rate=48000", "--channels=3",
            "--channel-map=FL,FR,FC", "--format=f32",
            "--target=" + str(serial), "--properties=" + json.dumps(props), "-"]


@contextmanager
def _child(argv):
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0, env=_env())
    try:
        os.set_blocking(proc.stdout.fileno(), False)
        yield proc
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def _recv(proc):
    data = os.read(proc.stdout.fileno(), 65536)
    if not data:
        raise _Unavailable("disconnected")
    return data


class _Graph:
    """Only keep the client, node and link facts needed for authorization."""

    def __init__(self):
        self.pending = bytearray()
        self.clients = {}
        self.nodes = {}
        self.links = {}

    def feed(self, chunk):
        # pw-dump -m prints consecutive JSON arrays. Only the outer closing
        # bracket is at column zero. Retain split UTF-8 and partial updates.
        self.pending.extend(chunk)
        if len(self.pending) > 16 * 1024 * 1024:
            raise _Unavailable("graph-size")
        while match := _END.search(self.pending):
            rows = json.loads(self.pending[:match.end()])
            del self.pending[:match.end()]
            if not isinstance(rows, list):
                raise _Unavailable("graph-format")
            for row in rows:
                idx = row["id"]
                if type(idx) is not int or idx < 0:
                    raise _Unavailable("graph-id")
                for table in (self.clients, self.nodes, self.links):
                    table.pop(idx, None)
                info = row.get("info")
                if info is None:  # removal / unrelated registry object
                    continue
                kind = row["type"]
                if kind == "PipeWire:Interface:Client":
                    self.clients[idx] = info["props"]
                elif kind == "PipeWire:Interface:Node":
                    self.nodes[idx] = (info["props"], info["state"])
                elif kind == "PipeWire:Interface:Link":
                    source = _uint(info["output-node-id"])
                    dest = _uint(info["input-node-id"])
                    if not source or not dest:
                        raise _Unavailable("graph-link")
                    self.links[idx] = (source, dest, info["state"])
            yield None

    def target(self, pid):
        if not any(c.get("application.name") == "WirePlumber" for c in self.clients.values()):
            return None
        matches = []
        for idx, (p, state) in self.nodes.items():
            client = _uint(p.get("client.id"))
            if (state == "running" and p.get("media.class") == "Stream/Output/Audio"
                    and p.get("node.name") == "pengvin-audio" and p.get("media.role") == "Game"
                    and _uint(p.get("application.process.id", pid)) == pid
                    and _owned(self.clients.get(client, {}), pid)):
                matches.append((idx, _uint(p.get("object.serial")), client))
        if len(matches) != 1:
            return None
        idx, serial, client = matches[0]
        if not serial or not idx:
            return None
        if sum(_uint(p.get("object.serial")) == serial for p, _ in self.nodes.values()) != 1:
            return None
        return idx, serial, client

    def playback(self, node):
        return {(idx, dst) for idx, (src, dst, state) in self.links.items()
                if src == node and state == "active"}

    def linked(self, target, name, cat_pid):
        matches = [(idx, p, state) for idx, (p, state) in self.nodes.items()
                   if p.get("node.name") == name]
        if not matches:
            return False
        if len(matches) != 1:
            raise _Unavailable("unsafe-node")
        idx, p, state = matches[0]
        if (p.get("media.class") != "Stream/Input/Audio"
                or _uint(p.get("target.object")) != target[1]
                or any(str(p.get(key)).lower() != "true" for key in _GUARDS)
                or str(p.get("stream.capture.sink", False)).lower() != "false"):
            raise _Unavailable("unsafe-node")
        client = self.clients.get(_uint(p.get("client.id")))
        if client is None:
            return False
        if not _owned(client, cat_pid):
            raise _Unavailable("unsafe-client")
        incoming = [(src, link_state) for src, dst, link_state in self.links.values()
                    if dst == idx]
        if any(src != target[0] for src, _ in incoming):
            raise _Unavailable("unsafe-link")
        return (state == "running" and bool(incoming)
                and all(link_state == "active" for _, link_state in incoming))


class OutputTap:
    """Asynchronous optional source. Empty reads never authorize broader capture."""

    def __init__(self, parent_pid):
        self.detail = ""
        self._pid = parent_pid
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._queue = deque(maxlen=20)
        self.status = "stopped"

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.status = "waiting"
        self._thread = threading.Thread(target=self._run, name="pv-output", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
        self._reset("stopped")

    def _reset(self, status):
        with self._lock:
            self._queue.clear()
            self.status = status

    def read(self):
        """Drain up to 20 (float32[480, 3] FL/FR/FC, monotonic_us) tuples."""
        with self._lock:
            if self._stop.is_set() or self._pid != os.getppid():
                self._queue.clear()
                return []
            cutoff = _us() - 200_000
            result = [block for block in self._queue if block[1] >= cutoff]
            self._queue.clear()
            return result

    def _run(self):
        while not self._stop.is_set():
            try:
                if type(self._pid) is not int or self._pid <= 1 or self._pid != os.getppid():
                    raise _Unavailable("parent")
                with _child([_DUMP, "--monitor", "--no-colors"]) as monitor:
                    self._watch(monitor)
            except _Unavailable as exc:
                self._reset(str(exc))
            except FileNotFoundError:
                self._reset("no-tools")
            except (OSError, subprocess.SubprocessError, ValueError, TypeError,
                    AttributeError, KeyError, RecursionError):
                self._reset("unavailable")
            if self._stop.wait(_RETRY):
                break
        self._reset("stopped")

    def _watch(self, monitor):
        graph = _Graph()
        self.status = "waiting"
        while not self._stop.is_set() and self._pid == os.getppid():
            if not select.select([monitor.stdout], [], [], 0.05)[0]:
                continue
            for _ in graph.feed(_recv(monitor)):
                pass
            if graph.pending:
                continue
            target = graph.target(self._pid)
            if target is None or not graph.playback(target[0]):
                # Static diagnostic codes only, never save graph or device names.
                pv = [(p, state) for p, state in graph.nodes.values() if p.get("node.name") == "pengvin-audio"]
                if not any(c.get("application.name") == "WirePlumber" for c in graph.clients.values()):
                    self.detail = "session-manager"
                elif not pv:
                    self.detail = "missing-node"
                elif all(state != "running" for _, state in pv):
                    self.detail = "not-playing"
                elif target is None:
                    self.detail = "unverified-owner-role-or-serial"
                else:
                    self.detail = "no-active-playback-link"
                self.status = "no-target"
                continue
            name = "pv-gamesub-" + secrets.token_hex(12)
            self.detail = ""
            self.status = "linking"
            argv = _record_args(target[1], name)
            if self._stop.is_set() or self._pid != os.getppid():
                return
            if select.select([monitor.stdout], [], [], 0)[0]:
                continue
            with _child(argv) as cat:
                try:
                    self._stream(monitor, graph, target, cat, name)
                finally:
                    self._reset("waiting")
            return

    def _stream(self, monitor, graph, target, cat, name):
        # Adding a nonexclusive capture link must leave all pre-existing
        # playback connections active. Never create, replace or move those.
        playback = graph.playback(target[0])
        verified = False
        audio = bytearray()
        skipped = 0
        deadline = _us() + 2_000_000
        previous = 0
        while not self._stop.is_set() and self._pid == os.getppid():
            if _us() > deadline:
                raise _Unavailable("timeout")
            sources = [monitor.stdout] if graph.pending else [monitor.stdout, cat.stdout]
            ready = select.select(sources, [], [], 0.05)[0]
            if monitor.stdout in ready:
                for _ in graph.feed(_recv(monitor)):
                    if graph.target(self._pid) != target:
                        raise _Unavailable("target-lost")
                    if not playback.issubset(graph.playback(target[0])):
                        raise _Unavailable("playback-lost")
                    linked = graph.linked(target, name, cat.pid)
                    if verified and not linked:
                        raise _Unavailable("link-lost")
                    if linked and not verified:
                        # Discard all bytes queued before verifying every link.
                        while select.select([cat.stdout], [], [], 0)[0]:
                            skipped += len(_recv(cat))
                            if self._stop.is_set() or _us() > deadline:
                                raise _Unavailable("timeout")
                        verified = True
                        skipped = -skipped % _FRAME
                        self.status = "linked"
                continue  # Drain graph changes before reading any PCM.
            if cat.stdout not in ready or graph.pending:
                continue
            chunk = _recv(cat)
            if not verified:
                skipped += len(chunk)
                continue
            deadline = _us() + 1_000_000
            if skipped:
                n = min(skipped, len(chunk))
                chunk = chunk[n:]
                skipped -= n
            audio.extend(chunk)
            count = len(audio) // _BLOCK
            if not count:
                continue
            pcm = np.frombuffer(bytes(audio[:count * _BLOCK]), dtype="<f4").reshape(count, 480, _CHANNELS)
            del audio[:count * _BLOCK]
            start = _us() - count * _PERIOD
            if previous and abs(start - previous - _PERIOD) < 30_000:
                start = previous + _PERIOD
            start = max(start, previous + _PERIOD)
            blocks = [(block.copy(), start + i * _PERIOD) for i, block in enumerate(pcm)]
            previous = blocks[-1][1]
            with self._lock:
                if not self._stop.is_set():
                    self._queue.extend(blocks)
                    self.status = "pipewire"
