"""Tray application: owns the audio source, backend worker, HUD state and overlay window."""

from datetime import datetime
import logging
from pathlib import Path
import queue
import threading
import tempfile
import time

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import (QAction, QActionGroup, QColor, QCursor, QDesktopServices, QFont, QGuiApplication,
                           QIcon, QPainter, QPixmap)
from PySide6.QtWidgets import QApplication, QColorDialog, QFileDialog, QMenu, QMessageBox, QProgressDialog, QSystemTrayIcon

from . import __version__, demo, i18n, overlay, paths
from .capture import (FileSource, LoopbackSource, ProcessSource, PROCESS_AUDIO_MIN_BUILD, SOUND_THRESHOLD,
                      list_loopback_devices, probe_devices, process_audio_supported)
from .config import LIBRARIES, MONITOR, Settings, any_library_enabled, settings_dir
from .hudstate import HudState, load_custom_layout
from .i18n import tr
from .languagepacks import installed_pack, libraries_with_language
from . import hud_i18n, hud_style
from . import database, download, subpack, updates
from .worker import Worker

log = logging.getLogger('gamesub_overlay')

APP = 'GameSub Overlay'
WINDOW_HINT_AFTER_S = 60      # no game window this long after starting -> suggest choosing one
AUDIO_HINT_AFTER_S = 20       # game window present but silence this long -> look for the right device


def _short_names():
    return dict(radio=tr('Radio'), music=tr('Music'), npc=tr('Pedestrians'), police=tr('Police'))


def _library_names():
    return dict(radio=tr('Radio / podcasts'), music=tr('Song lyrics'),
                npc=tr('Pedestrian NPCs (more CPU)'), police=tr('Police radio (more CPU and memory)'))


def _icon() -> QIcon:
    icon_file = paths.ROOT / 'assets' / 'icon.ico'     # same picture as GameSubOverlay.exe
    if icon_file.is_file():
        return QIcon(str(icon_file))
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor('#1f6feb'))
    p.setPen(QColor(0, 0, 0, 0))
    p.drawRoundedRect(4, 4, 56, 56, 12, 12)
    p.setPen(QColor('white'))
    p.setFont(QFont('Segoe UI', 30, QFont.Weight.Bold))
    p.drawText(pix.rect(), 0x84, 'Aa')  # AlignCenter
    p.end()
    return QIcon(pix)


class OverlayApp:
    def __init__(self, app: QApplication, settings: Settings, *, replay=None, replay_start=0.0,
                 loop=False, demo_mode=False, settings_path=None):
        self.app = app
        self.settings = settings
        self.settings_path = settings_path
        self.replay = replay
        self.replay_start = replay_start
        self.loop = loop
        self.demo_mode = demo_mode
        # Preserve story-song progress across worker restarts, never across game sessions.
        self._mission_session = tempfile.TemporaryDirectory(prefix='gamesub-')
        self.source = None
        self.worker: Worker | None = None
        self._credit_retry: tuple[float, int] | None = None
        self.status = ''
        i18n.set_language(self.ui_language)
        i18n.install_qt_translations(app)
        self.state = HudState(settings)
        self.translator = hud_i18n.HudTranslator(self.subtitle_language, settings.data_dir or None)
        self.caption_style = hud_style.CaptionStyle(settings.caption_color, settings.size)
        self.window = overlay.HudWindow(self.translator, self.caption_style, settings.hud_revision)
        self._updating_resources = False
        self._pushed_revision = -1
        self._last_police_push = 0
        self._target_hwnd = None
        self._target_pid = 0
        self._is_vodka = False
        self._window_audio_pid = None  # None = inactive, 0 = waiting for a window, >0 = selected PID
        self._demo_index = 0
        # first-run hints: shown at most once per session
        self._started_at = time.monotonic()
        self._window_seen_at = None
        self._got_result = False
        self._window_hint_done = False
        self._audio_hint_done = False
        self._probe_results: queue.Queue = queue.Queue()
        self._message_action = None
        self._downloading = False
        self._prepare_job: database.PrepareJob | None = None
        self._update: tuple[str, str] | None = None     # (version, page) of a newer release
        self._update_results: queue.Queue = queue.Queue()

        self.tray = QSystemTrayIcon(_icon())
        self.tray.setToolTip(APP)
        self.menu = QMenu()
        self.tray.setContextMenu(self.menu)
        self.menu.aboutToShow.connect(self._build_menu)
        self.tray.messageClicked.connect(self._on_message_clicked)
        self.tray.show()

        self.timer = QTimer(interval=33, timeout=self._tick)
        self.geometry_timer = QTimer(interval=250, timeout=self._update_geometry)
        self.hint_timer = QTimer(interval=1000, timeout=self._check_hints)
        self._update_geometry()
        self.window.show_overlay()
        self.timer.start()
        self.geometry_timer.start()
        if demo_mode:
            self._apply_subtitle_language()
            self.demo_timer = QTimer(interval=4000, timeout=self._next_demo)
            self.demo_timer.start()
            self._next_demo()
            self._set_status(tr('Demo mode: sample subtitles, no recognition'))
        else:
            self.hint_timer.start()
            self.start()
            QTimer.singleShot(15000, self._check_for_update)

    # -- languages ---------------------------------------------------------------------
    @property
    def ui_language(self) -> str:
        return self.settings.ui_language or i18n.system_language()

    @property
    def subtitle_language(self) -> str:
        return self.settings.subtitle_language or self.ui_language

    @property
    def subtitle_pack(self):
        """Installed community subtitle pack for the subtitle language, if any (not for Chinese)."""
        lang = self.subtitle_language
        if lang in ('zh-Hans', 'zh-Hant', 'en') or not self.settings.data_dir:
            return None
        return installed_pack(Path(self.settings.data_dir), lang)

    def _apply_subtitle_language(self):
        """Libraries without a translation in the subtitle language show their original English lines."""
        lang = self.subtitle_language
        if self.translator.language != lang or self.translator.data_dir != (self.settings.data_dir or None):
            self.translator.save_unknown(self._untranslated_file())
            self.translator = hud_i18n.HudTranslator(lang, self.settings.data_dir or None)
            self.window.load(self.translator)      # HUD labels follow the subtitle language
        if lang == 'zh-Hant' and self.settings.data_dir:
            # pedestrians and police only ship Simplified Chinese: convert them for display
            self.state.convert = hud_i18n.traditional().translate
            self.state.convert_libraries = set(LIBRARIES) - libraries_with_language(Path(self.settings.data_dir),
                                                                                     'zh-Hant')
        else:
            self.state.convert, self.state.convert_libraries = None, set()
        if lang == 'en':
            self.state.force_original = True
        else:
            # The worker validates locale, schema and audio revision before choosing
            # a drop-in, manifest or community pack. It emits originals on fallback.
            self.state.original_only = set()
        self.state.revision += 1

    def _untranslated_file(self) -> Path:
        return settings_dir() / f'hud-untranslated-{self.translator.language}.txt'

    # -- lifecycle ---------------------------------------------------------------------
    def save(self):
        self.settings.save(self.settings_path)

    def _set_status(self, text: str):
        self.status = text
        self.tray.setToolTip(f'{APP}\n{text}'[:127])

    def _notify(self, text: str, action=None, warning=False):
        """Tray balloon; `action` runs when the user clicks it."""
        self._message_action = action
        icon = QSystemTrayIcon.MessageIcon.Warning if warning else QSystemTrayIcon.MessageIcon.Information
        self.tray.showMessage(APP, text, icon, 15000)

    def _on_message_clicked(self):
        action, self._message_action = self._message_action, None
        if action:
            action()

    def _popup_menu(self):
        self._build_menu()
        self.menu.popup(QCursor.pos())

    # -- database --------------------------------------------------------------------
    def ensure_data_dir(self) -> bool:
        """True when the database is ready. Otherwise guides the user or prepares it, and returns False
        (start() runs again by itself once a folder was chosen or preparation finished)."""
        if self._prepare_job:
            self._set_status(tr('Preparing the database…'))
            return False
        root = Path(self.settings.data_dir) if self.settings.data_dir else None
        if root and database.is_ready(root):
            return True
        if root and (root / database.REQUEST).is_file():
            self._begin_prepare(root)
            return False
        self._set_status(tr('No database folder set'))
        self._ask_for_database()
        return False

    def _ask_for_database(self):
        box = QMessageBox(QMessageBox.Icon.Information, APP, tr(
            'Choose an existing GameSub folder or download a database. The standard download is 2.2 GB. '
            'The full download includes updated police data and story lyrics.'))
        full = box.addButton(tr('Full database and story lyrics…'), QMessageBox.ButtonRole.ActionRole)
        choose = box.addButton(tr('Choose folder…'), QMessageBox.ButtonRole.AcceptRole)
        install = box.addButton(tr('Download and verify…'), QMessageBox.ButtonRole.ActionRole)
        page = box.addButton(tr('Open the download page'), QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(choose)
        while True:
            box.exec()
            if box.clickedButton() is page:
                QDesktopServices.openUrl(QUrl(database.DOWNLOAD_PAGE))
                continue
            if box.clickedButton() is full:
                self.download_database(full=True)
            elif box.clickedButton() is install:
                self.download_database()
            elif box.clickedButton() is choose:
                self.choose_data_dir()
            return

    def download_database(self, *, full=False):
        """Keep the active folder until the new release has finished preparing."""
        if self._downloading or self._prepare_job:
            return
        if full and QMessageBox.question(None, APP, tr(
                'Download Veyra 2.2.5.9 (4.67 GiB) and keep only the database? '
                'Both GPU types can use this data. Allow 14 GiB free. Your existing folder will be kept.'),
                defaultButton=QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        folder = QFileDialog.getExistingDirectory(None, tr('Choose a folder for a new database'))
        if not folder:
            return
        parent = Path(folder)
        if database.low_space(parent, full=full):
            QMessageBox.warning(None, APP, tr('At least 14 GiB of free space is required.') if full
                                else tr('At least 12 GB of free space is required.'))
            return
        self._downloading = True
        dialog = QProgressDialog(tr('Checking for database updates…'), tr('Cancel'), 0, 0)
        dialog.setWindowTitle(APP)
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.show()
        events = queue.Queue()
        cancelled = threading.Event()
        dialog.canceled.connect(cancelled.set)

        def progress(name, done, total):
            if cancelled.is_set():
                raise InterruptedError()
            events.put(('progress', (name, done, total)))

        def run():
            try:
                version, files = download.full_release() if full else download.latest()
                progress(version, 0, sum(f.size for f in files))
                target = download.install(parent, version, files, progress, cancelled=cancelled.is_set, full=full)
                events.put(('ready', target))
            except Exception as exc:
                events.put(('error', str(exc)))

        def poll():
            while not events.empty():
                event, data = events.get_nowait()
                if event == 'progress':
                    if not cancelled.is_set():
                        name, done, total = data
                        if name == 'ZIP':
                            dialog.setRange(0, 0)
                            dialog.setLabelText(tr('Extracting verified database files…'))
                            continue
                        dialog.setMaximum(1000)
                        dialog.setLabelText(f'{name}   {done // 1048576} / {total // 1048576} MiB')
                        dialog.setValue(done * 1000 // total)
                    continue
                timer.stop()
                self._downloading = False
                dialog.deleteLater()
                if cancelled.is_set():
                    return
                if event == 'error':
                    QMessageBox.warning(None, APP, tr('Database download failed: {error}', error=data))
                elif database.is_ready(data):
                    self.set_and_restart(data_dir=str(data))
                else:
                    self._begin_prepare(data)
                return

        timer = QTimer(dialog)
        timer.timeout.connect(poll)
        timer.start(150)
        self._download_dialog = dialog
        threading.Thread(target=run, daemon=True).start()

    def _begin_prepare(self, root: Path):
        if database.low_space(root):
            QMessageBox.warning(None, APP, tr('Preparing the database needs about 12 GB of free space on that '
                                              'drive. Free some space if preparation fails.'))
        job = self._prepare_job = database.PrepareJob(root)
        job.output.connect(lambda line: self._set_status(tr('Preparing the database…') + '\n' + line))
        job.finished.connect(self._prepare_finished)
        self._set_status(tr('Preparing the database…'))
        self._notify(tr('Preparing the database for first use. This takes a few minutes; subtitles start by '
                        'themselves when it is done.'))
        job.start()

    def _prepare_finished(self, ok: bool, message: str):
        job, self._prepare_job = self._prepare_job, None
        if job:
            job.deleteLater()
        if ok:
            if job:
                self.settings.data_dir = str(job.root)
                self.save()
            self._notify(tr('The database is ready.'))
            self.start()
        else:
            self._set_status(tr('Preparing the database failed: {error}', error=message or '?'))
            self._notify(self.status, self._popup_menu, warning=True)

    # -- updates -----------------------------------------------------------------------
    def update_component(self, kind):
        from . import component_dialog
        if self._updating_resources or self._downloading or self._prepare_job:
            return
        self._updating_resources = True
        try:
            component_dialog.run(self, kind)
        except Exception as exc:
            log.exception('component update failed')
            QMessageBox.warning(None, APP, tr('Update failed: {error}', error=str(exc)[:500]))
        finally:
            self._updating_resources = False

    def _check_for_update(self, manual=False):
        if not manual and (not self.settings.check_updates
                           or time.time() - self.settings.last_update_check < updates.CHECK_EVERY_S):
            return
        self.settings.last_update_check = time.time()
        self.save()

        def run():
            self._update_results.put((manual, updates.newer_release()))
        threading.Thread(target=run, daemon=True).start()

    def _show_update(self, manual: bool, found):
        if found:
            self._update = found
            self._notify(tr('GameSub Overlay {version} is available. Click here to open the download page.',
                            version=found[0]), self._open_update_page)
        elif manual:
            self._notify(tr('You have the latest version ({version}).', version=__version__))

    def _open_update_page(self):
        QDesktopServices.openUrl(QUrl(self._update[1] if self._update else updates.RELEASES_PAGE))

    def start(self):
        self.stop()
        if self.demo_mode:
            self._apply_subtitle_language()
            self._next_demo()
            return
        if self.settings.data_dir:   # compile community translations if they changed (no-op otherwise)
            subpack.ensure_built(Path(self.settings.data_dir), self.subtitle_language)
        self._apply_subtitle_language()
        if not self.ensure_data_dir():
            self._set_status(tr('No database folder set'))
            return
        if not any_library_enabled(self.settings):
            self._set_status(tr('All recognition libraries are turned off'))
            return
        self._open_source()

    @property
    def _use_window_audio(self):
        s = self.settings
        if self.demo_mode or self.replay or s.target_process == MONITOR or not process_audio_supported():
            return False
        return s.device is None if s.follow_window_audio is None else s.follow_window_audio

    def _open_source(self):
        try:
            if self.replay:
                self.source = FileSource(self.replay, self.replay_start, self.loop)
            elif self._use_window_audio:
                self._window_audio_pid = self._target_pid
                if not self._target_pid:
                    self._set_status(tr('Waiting for the overlay window to capture its audio…'))
                    return
                name = overlay.process_name(self._target_pid) or self.settings.target_process or 'Game'
                self.source = ProcessSource(self._target_pid, name)
            else:
                self.source = LoopbackSource(self.settings.device)
        except Exception as exc:  # device missing, unsupported format...
            if self._window_audio_pid:
                self._window_audio_error(str(exc))
                return
            log.exception('could not open the audio device %r', self.settings.device)
            self._set_status(tr('Could not open the audio device: {error}', error=exc))
            self._notify(self.status, self._popup_menu, warning=True)
            return
        log.info('listening to %s (%s)', self.source.name, type(self.source).__name__)
        self._start_worker()

    def _window_audio_error(self, error):
        pid = self._window_audio_pid
        self.stop()
        self._window_audio_pid = pid  # retry on a new target or manual restart, never open system audio
        log.error('window audio failed for PID %s: %s', pid, error)
        self._set_status(tr('Cannot capture window audio ({error}). Check Audio source.', error=error))
        self._notify(self.status, self._popup_menu, warning=True)

    def _start_worker(self, credit_retries=0):
        lang = self.subtitle_language
        session = f'mission-{self._window_audio_pid}.json' if self._window_audio_pid else 'mission.json'
        try:
            self.worker = Worker(self.settings, self.source, lang, subtitle_pack=self.subtitle_pack,
                                 mission_session=Path(self._mission_session.name) / session,
                                 credit_retries=credit_retries)
        except Exception as exc:
            self._set_status(tr('Could not start the recognition backend: {error}', error=exc))
            self._notify(self.status, warning=True)
            self.source.close()
            self.source = None
            return
        self._set_status(tr('Loading subtitle resources…'))

    def _stop_worker(self):
        if self.worker:
            self.worker.close()
            self.worker = None
        self._got_result = False
        self.state.clear()
        self._pushed_revision = -1

    def stop(self):
        self._window_audio_pid = None
        self._credit_retry = None
        self._stop_worker()
        if self.source:
            self.source.close()
            self.source = None

    def restart(self):
        recording = self.source.recording if self.source else False
        self.start()
        if recording and self.source:
            self.toggle_recording(True)

    def quit(self):
        self.timer.stop()
        self.geometry_timer.stop()
        self.window.vodka_hud.follow(0)
        self.translator.save_unknown(self._untranslated_file())
        if self._prepare_job:
            self._prepare_job.cancel()   # resumes from the verified files next time
        self.stop()
        self.save()
        self.tray.hide()
        self.app.quit()

    # -- periodic work ---------------------------------------------------------------
    def _tick(self):
        if isinstance(self.source, ProcessSource) and self.source.error:
            self._window_audio_error(self.source.error)
            return
        if getattr(self.source, 'default_changed', False):
            log.info('default output device changed (was %s), reopening', self.source.name)
            self.restart()
            return
        if self._credit_retry and time.monotonic() >= self._credit_retry[0]:
            _, retries = self._credit_retry
            self._credit_retry = None
            self._start_worker(credit_retries=retries)
        w = self.worker
        if w is not None:
            for event in w.poll_events():
                kind = event.get('event')
                if kind == '_failed':
                    if delay := event.get('retry_delay'):
                        # Keep the device and any active recording. Discard the
                        # old worker's events and clear its on-screen state.
                        if isinstance(self.source, FileSource):
                            self.source.pause_playback()
                        self._stop_worker()
                        self._credit_retry = (time.monotonic() + delay, event['retry_count'])
                        self._set_status(tr('Recognition timed out. Retrying in {seconds} s…', seconds=delay))
                        break
                    log.error('recognition backend failed: %s', event['message'])
                    self._set_status(event['message'])
                    self._notify(event['message'], warning=True)
                    self.stop()
                    break
                if kind == '_gap':
                    self.state.on_gap()
                else:
                    if kind in ('caption', 'music') and (event.get('source') or event.get('translation')
                                                         or (event.get('music') or {}).get('audio_id')):
                        self._got_result = True
                    self.state.apply(event)
            if self.worker is not None:
                self._set_status(self._status_text(w))
        if not self.demo_mode:
            self.state.expire()
        police_tick = self.state.has_police and (self._ms() - self._last_police_push >= 250)
        if self.state.revision != self._pushed_revision or police_tick:
            self._pushed_revision = self.state.revision
            self._last_police_push = self._ms()
            self.window.set_state(self.state.snapshot(self.window.devicePixelRatio()))

    def _status_text(self, w) -> str:
        names = _short_names()
        on = [names[n] for n in LIBRARIES if self.settings.libraries.get(n)]
        off = [names[n] for n in LIBRARIES if not self.settings.libraries.get(n)]
        status = w.status + '\n' + tr('On: {names}', names=', '.join(on))
        if off:
            status += '; ' + tr('off: {names}', names=', '.join(off))
        if self.subtitle_language not in ('en', 'zh-Hans', 'zh-Hant') and self.state.original_only:
            missing = [names[n] for n in LIBRARIES if n in self.state.original_only]
            status += '\n' + tr('No {language} subtitles for {names}; showing the original English',
                                language=i18n.language_name(self.subtitle_language),
                                names=', '.join(missing))
        if self.source and self.source.recording:
            status += ' ' + tr('(recording)')
        if isinstance(self.source, FileSource) and self.source.finished:
            status += ' ' + tr('(replay finished)')
        return status

    @staticmethod
    def _ms():
        return time.monotonic() * 1000

    def _update_geometry(self):
        s = self.settings
        rect = None
        hidden = False
        if s.target_process != MONITOR:
            patterns = [s.target_process] if s.target_process else s.game_processes
            hwnd = self._target_hwnd
            # A recycled HWND must not redirect capture to an unrelated process.
            if (not hwnd or not self._target_pid or overlay.window_pid(hwnd) != self._target_pid
                    or overlay.is_minimized(hwnd)):
                hwnd = self._target_hwnd = overlay.find_window(patterns)
                self._target_pid = overlay.window_pid(hwnd)
                self._is_vodka = bool(self._target_pid and overlay.process_name(self._target_pid).lower() == 'vodka.exe')
            if hwnd:
                if self._window_seen_at is None:
                    self._window_seen_at = time.monotonic()
                if overlay.is_minimized(hwnd):
                    hidden = True
                else:
                    phys = overlay.client_rect(hwnd)
                    if phys is not None:
                        rect = overlay.physical_to_logical(phys)
            else:
                self._window_seen_at = None
        if self._window_audio_pid is not None and self._window_audio_pid != self._target_pid:
            # Match the exact window used for placement, even when several copies of an
            # executable are running. Drop all old audio, worker events and HUD state.
            self.stop()
            self._open_source()
        publish = s.vodka_hud and self._is_vodka and rect is not None and not hidden
        self.window.vodka_hud.follow(self._target_pid if publish else 0, s.fit_16x9)
        if hidden:
            if self.window.isVisible():
                self.window.hide()
            return
        if rect is None:
            rect = overlay.monitor_rect(s.monitor)
        if s.fit_16x9:
            rect = overlay.fit_aspect(rect)
        self.window.place(rect)
        if not self.window.isVisible():
            self.window.show_overlay()
        self.window.keep_on_top()

    @property
    def following(self) -> str:
        if self._target_hwnd and self.settings.target_process != MONITOR:
            return 'game'
        return 'monitor'

    # -- hints -------------------------------------------------------------------------
    def _check_hints(self):
        while not self._update_results.empty():
            self._show_update(*self._update_results.get_nowait())
        if self._prepare_job:
            return
        now = time.monotonic()
        # 1. No game window: once a subtitle was recognised, or a minute after starting.
        if (not self._window_hint_done and self.settings.target_process != MONITOR and not self._target_hwnd
                and (self.worker is not None or self._window_audio_pid == 0)
                and (self._got_result or now - self._started_at > WINDOW_HINT_AFTER_S)):
            self._window_hint_done = True
            name = self.settings.target_process
            text = (tr('Waiting for the overlay window to capture its audio…') if self._window_audio_pid == 0
                    else tr('No window of {name} was found.', name=name) if name
                    else tr('No game window was found, so subtitles cover the whole monitor.'))
            self._notify(text + '\n' + tr('Click here to choose the window to follow.'), self._popup_menu)
        # 2. Game window present but the chosen device has been silent since recognition started.
        #    Once any sound was heard the check stops, so pause menus and quiet scenes never trigger it.
        src, w = self.source, self.worker
        if (not self._audio_hint_done and isinstance(src, LoopbackSource) and w is not None and w.ready
                and self._window_seen_at is not None and not src.heard_sound
                and now - max(self._window_seen_at, self._started_at + (w.startup_s or 0)) > AUDIO_HINT_AFTER_S):
            self._audio_hint_done = True
            current = src.index
            threading.Thread(target=lambda: self._probe_results.put((current, probe_devices(1.5))),
                             name='probe-devices', daemon=True).start()
        try:
            current, results = self._probe_results.get_nowait()
        except queue.Empty:
            return
        if not isinstance(self.source, LoopbackSource) or self.source.index != current or self.source.heard_sound:
            return
        loud = [r for r in results if r[2] > SOUND_THRESHOLD and r[0] != current]
        if loud:
            index, name, _ = loud[0]
            self._notify(tr('No game sound on "{current}", but "{other}" is playing sound.',
                            current=self.source.name, other=name) + '\n' + tr('Click here to switch to it.'),
                         lambda: self._set_audio_source(index))
        else:
            self._notify(tr('No game sound detected on "{current}". Check that the game is not muted, '
                            'or choose the device under Audio source.', current=self.source.name), self._popup_menu)

    def _next_demo(self):
        kind = demo.DEMO_KINDS[self._demo_index % len(demo.DEMO_KINDS)]
        self._demo_index += 1
        sample = demo.sample_state(kind, self.subtitle_language)
        self.state.caption = sample.get('caption')
        self.state.music = sample.get('music')
        self.state.police = sample.get('policeStatus')
        self.state.revision += 1

    # -- actions -------------------------------------------------------------------------
    def toggle_library(self, name: str, on: bool):
        self.settings.libraries[name] = on
        self.save()
        self.restart()

    def record_dir(self) -> Path:
        return Path(self.settings.record_dir or (Path.home() / 'Music' / 'GameSubOverlay'))

    def toggle_recording(self, on: bool):
        if not self.source:
            return
        if on:
            folder = self.record_dir()
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"gameplay-{datetime.now():%Y%m%d-%H%M%S}.wav"
            self.source.start_recording(path)
            self._record_path = path
            self._notify(tr('Recording started: {path}', path=path))
        else:
            self.source.stop_recording()
            self._notify(tr('Recording saved: {path}', path=getattr(self, '_record_path', '')))

    def set_and_restart(self, **values):
        for k, v in values.items():
            setattr(self.settings, k, v)
        self.save()
        self.restart()

    def set_display(self, **values):
        for k, v in values.items():
            setattr(self.settings, k, v)
        self.save()
        self.caption_style.update(self.settings.caption_color, self.settings.size)   # live, no reload
        self.state.revision += 1

    def preview_settings(self):
        from .preferences import Preferences
        dialog = Preferences(self.settings, self.subtitle_language)
        if dialog.exec() and dialog.values:
            self.set_display(**dialog.values)
        dialog.deleteLater()

    def choose_caption_color(self):
        current = hud_style.resolve(self.settings.caption_color)
        color = QColorDialog.getColor(current, None, tr('Subtitle colour'))
        if color.isValid():
            self.set_display(caption_color=color.name())

    def set_ui_language(self, code: str):
        self.settings.ui_language = code
        self.save()
        i18n.set_language(self.ui_language)
        i18n.install_qt_translations(self.app)
        if not self.settings.subtitle_language:
            self.restart()          # subtitles follow the interface language
        elif self.worker:
            self._set_status(self._status_text(self.worker))

    def set_subtitle_language(self, code: str):
        self.set_and_restart(subtitle_language=code)

    def set_offset(self, value: int):
        self.settings.offset_ms = max(-5000, min(5000, value))
        self.save()
        if self.worker:
            self.worker.set_offset(self.settings.offset_ms)
        self.state.clear()

    def set_npc_mode(self, mode: int):
        if self.worker:
            self.worker.set_npc_mode(mode)
        else:
            self.settings.npc_mode = mode
        self.save()

    def choose_data_dir(self):
        folder = QFileDialog.getExistingDirectory(None, tr('Choose the GameSub database folder'), self.settings.data_dir)
        if not folder:
            return
        root = database.find_root(Path(folder))
        if root is None:
            QMessageBox.warning(None, APP, tr('There is no GameSub database in that folder. Extract all four database '
                                              'ZIP files into one folder and choose that folder.'))
            return
        self.set_and_restart(data_dir=str(root))

    def open_layout_editor(self):
        from .hud_patch import layout_editor
        try:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(layout_editor()))):
                raise OSError(tr('Could not open the layout editor.'))
        except OSError as exc:
            QMessageBox.warning(None, APP, str(exc))

    def choose_layout(self):
        path, _ = QFileDialog.getOpenFileName(None, tr('Choose a HUD layout file'), '', 'hud-layout.json (*.json)')
        if not path:
            return
        layout = load_custom_layout(path)
        if layout is None:
            QMessageBox.warning(None, APP, tr('Invalid layout. Your current layout was kept.'))
            return
        self.settings.custom_layout = path
        self.save()
        self.state.custom_layout = layout
        self.state.revision += 1

    def choose_layout_clear(self):
        self.settings.custom_layout = ''
        self.save()
        self.state.custom_layout = None
        self.state.revision += 1

    # -- menu ------------------------------------------------------------------------------
    def _check(self, menu, text, checked, slot, enabled=True):
        action = QAction(text, menu, checkable=True, checked=checked, enabled=enabled)
        action.toggled.connect(slot)
        menu.addAction(action)
        return action

    def _radio_group(self, menu, options, current, slot, enabled=True):
        group = QActionGroup(menu)
        for value, text in options:
            action = QAction(text, menu, checkable=True, checked=value == current, enabled=enabled)
            action.triggered.connect(lambda _=False, v=value: slot(v))
            group.addAction(action)
            menu.addAction(action)

    def _health_lines(self) -> list[str]:
        """Checklist at the top of the menu: recognition, game window, sound, subtitles."""
        ok, bad, wait = '✓', '✗', '…'
        w, src = self.worker, self.source
        if self._window_audio_pid == 0:
            return [f'{wait} ' + tr('Waiting for the overlay window to capture its audio…')]
        if self._credit_retry:
            lines = [f'{wait} ' + tr('Recognition: starting')]
        elif w is None:
            lines = [f'{bad} ' + tr('Recognition: stopped')]
        elif not w.ready:
            lines = [f'{wait} ' + tr('Recognition: starting')]
        else:
            lines = [f'{ok} ' + tr('Recognition: running')]
        if self.settings.target_process == MONITOR:
            lines.append(f'{ok} ' + tr('Window: whole monitor'))
        elif self._target_hwnd:
            lines.append(f'{ok} ' + tr('Window: game found'))
        else:
            lines.append(f'{bad} ' + tr('Window: no game window (covering the monitor)'))
        if src is None:
            if self._window_audio_pid is None:
                lines.append(f'{bad} ' + tr('Sound: no audio device'))
        elif isinstance(src, (LoopbackSource, ProcessSource)):
            lines.append((f'{ok} ' if src.heard_sound else f'{bad} ')
                         + (tr('Sound: {name}', name=src.name) if src.heard_sound
                            else tr('Sound: nothing heard from {name}', name=src.name)))
        else:
            lines.append(f'{ok} ' + tr('Sound: replaying a file'))
        if w is not None:
            lines.append((f'{ok} ' + tr('Subtitles: recognised')) if self._got_result
                         else (f'{wait} ' + tr('Subtitles: none recognised yet')))
        return lines

    def _build_menu(self):
        m, s = self.menu, self.settings
        m.clear()
        for line in self._health_lines():
            m.addAction(QAction(line, m, enabled=False))
        if self.worker is None and self._window_audio_pid != 0:  # stopped: include the reason as well
            for line in (self.status or APP).splitlines():
                m.addAction(QAction(line, m, enabled=False))
        m.addSeparator()

        libs = m.addMenu(tr('Recognition libraries'))
        names = _library_names()
        for name in LIBRARIES:
            self._check(libs, names[name], s.libraries.get(name, False),
                        lambda on, n=name: self.toggle_library(n, on), enabled=not self.demo_mode)
        libs.addSeparator()
        self._check(libs, tr('Fast police scan (finds calls sooner, about 0.3 more CPU cores)'), s.police_fast_scan,
                    lambda on: self.set_and_restart(police_fast_scan=on))
        self._check(libs, tr('Run police search in the recognition process (for slow startup)'),
                    s.police_in_process, lambda on: self.set_and_restart(police_in_process=on))
        self._check(libs, tr('Filter off-centre radio and music'), s.media_stereo_filter,
                    lambda on: self.set_and_restart(media_stereo_filter=on))
        npc = libs.addMenu(tr('Pedestrian mode'))
        self._radio_group(npc, [(1, tr('Completion (default)')), (0, tr('Precision (fewer false matches)'))],
                          s.npc_mode, self.set_npc_mode)

        self._check(m, tr('Record while testing'), bool(self.source and self.source.recording),
                    self.toggle_recording, enabled=self.source is not None)

        lang = m.addMenu(tr('Language'))
        system = i18n.language_name(i18n.system_language())
        ui = lang.addMenu(tr('Interface'))
        self._radio_group(ui, [('', tr('Follow Windows ({language})', language=system))] +
                          list(i18n.ui_languages().items()), s.ui_language, self.set_ui_language)
        sub = lang.addMenu(tr('Subtitles'))
        current_ui = i18n.language_name(self.ui_language)
        options = [('', tr('Same as interface ({language})', language=current_ui))]
        codes = list(i18n.SUBTITLE_LANGUAGES)
        codes += [c for c in subpack.languages_with_translations() if c not in codes]
        local = database.pack_languages(Path(s.data_dir)) if s.data_dir else set()
        codes += sorted(local - set(codes))
        for code in codes:
            label = i18n.language_name(code)
            if code == 'en':
                label += ' ' + tr('(original lines)')
            elif code not in ('zh-Hans', 'zh-Hant') and code not in local and installed_pack(Path(s.data_dir), code) is None:
                label += ' ' + tr('(not installed, shows English)')
            options.append((code, label))
        self._radio_group(sub, options, s.subtitle_language, self.set_subtitle_language)

        m.addAction(tr('Subtitle settings and preview'), self.preview_settings)
        disp = m.addMenu(tr('Subtitle display'))
        self._radio_group(disp.addMenu(tr('Text')), [(0, tr('Translation first')), (2, tr('Bilingual')),
                                                     (1, tr('Original only'))],
                          s.display_mode, lambda v: self.set_display(display_mode=v),
                          enabled=not self.state.force_original)
        self._radio_group(disp.addMenu(tr('Size')), [(-1, tr('Extra small')), (0, tr('Small')), (1, tr('Medium')),
                                                     (2, tr('Large')), (3, tr('Extra large'))], s.size,
                          lambda v: self.set_display(size=v))
        colors = disp.addMenu(tr('Subtitle colour'))
        presets = [('', tr('White (default)')), ('black', tr('Black')), ('pink', tr('Pink')),
                   ('blue', tr('Blue')), ('yellow', tr('Yellow'))]
        custom = s.caption_color not in dict(presets)
        self._radio_group(colors, presets + ([(s.caption_color, tr('Custom ({color})').format(color=s.caption_color))]
                                             if custom else []),
                          s.caption_color, lambda v: self.set_display(caption_color=v))
        colors.addSeparator()
        colors.addAction(QAction(tr('Custom colour…'), colors, triggered=self.choose_caption_color))
        self._radio_group(disp.addMenu(tr('Dialogue position')),
                          [('belowOfficial', tr('Bottom')), ('aboveOfficial', tr('Above the bottom')),
                           ('top', tr('Top'))], s.position, lambda v: self.set_display(position=v))
        self._radio_group(disp.addMenu(tr('Lyrics position')),
                          [('right', tr('Right')), ('left', tr('Left')), ('top', tr('Top')), ('bottom', tr('Bottom'))],
                          s.music_position, lambda v: self.set_display(music_position=v))
        self._radio_group(disp.addMenu(tr('Police status card')), [(1, tr('Show')), (0, tr('Hide'))],
                          s.police_display_mode, lambda v: self.set_display(police_display_mode=v))
        self._radio_group(disp.addMenu(tr('Police radio position')),
                          [('topLeft', tr('Top left')), ('bottomRight', tr('Bottom right')),
                           ('aboveMinimap', tr('Above the minimap')), ('belowWanted', tr('Below the wanted stars'))],
                          s.police_radio_position,
                          lambda v: self.set_display(
                              police_radio_position=v,
                              police_position=v if v in ('topLeft', 'bottomRight') else s.police_position,
                              police_status_position=v if v in ('topLeft', 'bottomRight') else s.police_status_position))
        self._check(disp, tr('Reduce motion'), s.reduced_motion, lambda on: self.set_display(reduced_motion=on))
        disp.addAction(tr('Open HUD layout editor…'), self.open_layout_editor)
        disp.addAction(tr('Use a custom layout file…'), self.choose_layout)
        if s.custom_layout:
            disp.addAction(tr('Stop using the custom layout'), self.choose_layout_clear)

        off = m.addMenu(tr('Subtitle timing: {offset} ms', offset=f'{s.offset_ms:+d}'))
        for delta in (-500, -100, 100, 500):
            text = tr('Later by {ms} ms', ms=-delta) if delta < 0 else tr('Earlier by {ms} ms', ms=delta)
            off.addAction(text, lambda d=delta: self.set_offset(s.offset_ms + d))
        off.addAction(tr('Reset'), lambda: self.set_offset(0))

        place = m.addMenu(tr('Overlay position'))
        found = ' ' + tr('(game window found)') if self.following == 'game' and not s.target_process else ''
        self._radio_group(place, [('', tr('Automatic: follow the game window') + found),
                                  (MONITOR, tr('Whole monitor'))] +
                          [(name, tr('Follow window: {name}', name=name)) for name in self._window_choices()],
                          s.target_process, self._set_target)
        place.addSeparator()
        self._check(place, tr('Keep inside the 16:9 picture'), s.fit_16x9,
                    lambda on: (setattr(s, 'fit_16x9', on), self.save(), self._update_geometry()))
        self._check(place, tr('Draw inside Vodka with VISE'), s.vodka_hud,
                    lambda on: (setattr(s, 'vodka_hud', on), self.save(), self._update_geometry()))
        if self._is_vodka and s.vodka_hud:
            hud = self.window.vodka_hud
            if hud.active:
                message = tr('VISE: drawing in the game')
            elif hud.channel:
                message = tr('VISE: waiting for a HUD frame')
            else:
                message = tr('VISE: no plugin, using the desktop overlay')
            place.addAction(message).setEnabled(False)
        screens = QGuiApplication.screens()
        if len(screens) > 1:
            mon = place.addMenu(tr('Monitor'))
            self._radio_group(mon, [(i, f'{i + 1}: {sc.name()}') for i, sc in enumerate(screens)], s.monitor,
                              lambda v: (setattr(s, 'monitor', v), self.save(), self._update_geometry()))

        if not self.replay and not self.demo_mode:
            dev = m.addMenu(tr('Audio source'))
            try:
                devices = list_loopback_devices()
            except Exception:
                devices = []
            choices = []
            if not process_audio_supported():
                dev.addAction(tr('Window audio requires Windows build {build} or later',
                                 build=PROCESS_AUDIO_MIN_BUILD)).setEnabled(False)
            elif s.target_process == MONITOR:
                dev.addAction(tr('Choose a window under Overlay position to capture its audio')).setEnabled(False)
            else:
                choices.append(('window', tr('Follow overlay window (process and children)')))
            self._radio_group(dev, choices + [(None, tr('Default output device'))] +
                              [(i, tr('{name} ({rate} Hz, {channels} ch)', name=name, rate=rate, channels=ch))
                               for i, name, rate, ch, _ in devices],
                              'window' if self._use_window_audio else s.device, self._set_audio_source)

        m.addSeparator()
        m.addAction(tr('Database folder…'), self.choose_data_dir).setEnabled(not self._prepare_job)
        m.addAction(tr('Download and verify…'), lambda: self.download_database()).setEnabled(
            not self._downloading and not self._prepare_job and not self.demo_mode)
        m.addAction(tr('Full database and story lyrics…'), lambda: self.download_database(full=True)).setEnabled(
            not self._downloading and not self._prepare_job and not self.demo_mode)
        m.addAction(tr('Open the recordings folder'), lambda: self._open(self.record_dir()))
        m.addAction(tr('Open the settings folder'), lambda: self._open(settings_dir()))
        m.addAction(tr('Restart recognition'), self.restart)
        m.addSeparator()
        if self._update:
            m.addAction(tr('Download version {version}…', version=self._update[0]), self._open_update_page)
        upd = m.addMenu(tr('Updates'))
        available = not (self._downloading or self._prepare_job or self._updating_resources)
        data_ready = available and not self.demo_mode and bool(s.data_dir) and database.is_ready(Path(s.data_dir))
        upd.addAction(tr('Update subtitles…'), lambda: self.update_component('subtitles')).setEnabled(data_ready)
        upd.addAction(tr('Update fingerprints…'), lambda: self.update_component('recognition')).setEnabled(data_ready)
        upd.addAction(tr('Update HUD…'), lambda: self.update_component('hud')).setEnabled(available)
        if s.hud_revision:
            upd.addAction(tr('Restore bundled HUD'), lambda: self.update_component('restore')).setEnabled(available)
        upd.addSeparator()
        self._check(upd, tr('Check for new versions automatically'), s.check_updates,
                    lambda on: self.set_display(check_updates=on))
        upd.addAction(tr('Check now'), lambda: self._check_for_update(manual=True))
        upd.addAction(tr('Open the releases page'), self._open_update_page)
        m.addAction(tr('Quit (v{version})', version=__version__), self.quit)

    def _window_choices(self):
        names = {name for _, name, _ in overlay.top_level_windows() if name and name.lower() not in (
            'explorer.exe', 'textinputhost.exe', 'applicationframehost.exe', 'systemsettings.exe')}
        if self.settings.target_process and self.settings.target_process != MONITOR:
            names.add(self.settings.target_process)
        return sorted(names, key=str.lower)

    def _set_target(self, name: str):
        previous = self._use_window_audio
        self.settings.target_process = name
        if not self.demo_mode and not self.replay and process_audio_supported():
            self.settings.follow_window_audio = name != MONITOR
        self._target_hwnd = None
        self._target_pid = 0
        self._is_vodka = False
        self._window_seen_at = None
        self.save()
        changed = previous != self._use_window_audio
        if changed:
            self._window_audio_pid = None  # start() below handles the mode change
        self._update_geometry()
        if changed:
            self.start()

    def _set_audio_source(self, value):
        if value == 'window':
            self.set_and_restart(follow_window_audio=True)
        else:
            self.set_and_restart(follow_window_audio=False, device=value)

    @staticmethod
    def _open(path: Path):
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
