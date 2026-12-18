"""Tray actions for independently updating the HUD, subtitle packs and fingerprints."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QMessageBox, QProgressBar, QVBoxLayout

from . import hud_updates
from .i18n import tr
from .resource_client import update_data


class _Progress(QDialog):
    def reject(self):
        # Do not interrupt a database transaction by closing the progress window.
        pass


def _run_task(title, action):
    dialog = _Progress()
    dialog.setWindowTitle('GameSub Overlay')
    dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(title))
    bar = QProgressBar()
    bar.setRange(0, 0)
    layout.addWidget(bar)
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(action)
        timer = QTimer(dialog)
        timer.timeout.connect(lambda: dialog.accept() if job.done() else None)
        timer.start(120)
        dialog.exec()
        return job.result()


def _activate(app, revision):
    previous = app.window.revision
    try:
        app.window.revision = revision
        app.window.load(app.translator)
        if app.window.revision != revision:
            raise ValueError(app.window.patch_problem)
        app.settings.hud_revision = revision
        app.save()
    except Exception:
        app.window.revision = app.settings.hud_revision = previous
        app.window.load(app.translator)
        raise
    finally:
        app._pushed_revision = -1


def _hud(app):
    offer = _run_task(tr('Checking HUD version…'), lambda: hud_updates.latest(app.window.revision))
    if not offer:
        QMessageBox.information(None, 'GameSub Overlay', tr('The HUD is up to date.'))
        return
    tag, revision = offer
    confirm = tr('Download and run the HUD code from liusihang/Veyra-LocalizationPlus {tag}? '
                 'You can restore the bundled HUD from Updates.', tag=tag)
    if QMessageBox.question(None, 'GameSub Overlay', confirm,
                            defaultButton=QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
        _run_task(tr('Verifying HUD files…'), lambda: hud_updates.install(revision))
        _activate(app, revision)


def _choose(result, title):
    labels = {'current': tr('Up to date'), 'newer': tr('Newer version installed'),
              'full-required': tr('No matching fingerprint patch'),
              'incompatible-audio': tr('Requires a different fingerprint database'),
              'different-tier': tr('Different subtitle edition'), 'missing-audio': tr('Missing audio database'),
              'unpublished': tr('No published update'), 'failed': tr('Check failed')}
    dialog = QDialog()
    dialog.setWindowTitle(title)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(tr('Choose one available update. Recognition pauses during installation.')))
    items = QListWidget()
    items.setMinimumWidth(460)
    layout.addWidget(items)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    install = buttons.addButton(tr('Install selected update'), QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    ready = {}
    for rid, row in result.get('resources', {}).items():
        mode = row['mode']
        if mode == 'available':
            label = tr('Available · {size} MiB', size=f"{row['bytes'] / 1048576:.2f}")
            ready[items.count()] = (rid, row['selection'])
        else:
            label = labels.get(mode, mode)
        items.addItem(f'{rid}  —  {label}')
        if row.get('detail'):
            items.item(items.count() - 1).setToolTip(str(row['detail']))
    if not items.count():
        items.addItem(tr('No published update'))
    items.currentRowChanged.connect(lambda idx: install.setEnabled(idx in ready))
    install.setEnabled(False)
    if ready:
        items.setCurrentRow(next(iter(ready)))
    if dialog.exec():
        return ready.get(items.currentRow())


def run(app, kind):
    if kind == 'restore':
        return _activate(app, '')
    if kind == 'hud':
        return _hud(app)
    root = Path(app.settings.data_dir).resolve()
    lang = app.subtitle_language
    title = tr('Subtitle updates · {language}', language=lang) if kind == 'subtitles' else tr('Fingerprint updates')
    result = _run_task(title, lambda: update_data(root, kind, lang))
    choice = _choose(result, title)
    if not choice:
        return
    if app.source and app.source.recording:
        QMessageBox.warning(None, title, tr('Stop recording before updating.'))
        return
    if kind == 'recognition' and QMessageBox.question(
            None, title, tr('Close other programs using this database. Apply the fingerprint update?'),
            defaultButton=QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
        return
    rid, selection = choice
    app.stop()
    try:
        result = _run_task(tr('Installing verified data…'),
                           lambda: update_data(root, kind, lang, resource=rid, selection=selection))
        row = result.get('resources', {}).get(rid, {})
        if row.get('mode') not in ('baseline', 'patch', 'current'):
            raise ValueError(row.get('detail') or row.get('mode') or result['status'])
    finally:
        app.start()
    QMessageBox.information(None, title, tr('Installed the update for {resource}.', resource=rid))
