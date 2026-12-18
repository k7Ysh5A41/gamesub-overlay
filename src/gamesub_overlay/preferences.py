"""Tray settings with an isolated, live preview of the real standalone HUD."""
from dataclasses import replace

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget)

from . import demo, hud_style
from .config import LIBRARIES
from .hud_i18n import HudTranslator
from .hudstate import HudState
from .i18n import tr
from .overlay import HudWindow


class Preferences(QDialog):
    def __init__(self, settings, language):
        super().__init__()
        self.setWindowTitle(tr('Subtitle settings and preview'))
        layout = QVBoxLayout(self)
        self.language = language
        self.values = {}
        self.state = HudState(replace(settings, libraries=dict.fromkeys(LIBRARIES, True)))
        self.view = HudWindow(HudTranslator(language), revision=settings.hud_revision)
        self.view.setFlags(Qt.WindowType.Widget)
        self.view.setColor(QColor('#354150'))
        preview = QWidget.createWindowContainer(self.view, self)
        preview.setFixedSize(672, 378)
        layout.addWidget(preview)
        form = QFormLayout()
        layout.addLayout(form)
        self.scene = QComboBox()
        for key, name in zip(demo.DEMO_KINDS, [tr('Radio'), tr('Pedestrians'), tr('Music'), tr('Police')]):
            self.scene.addItem(name, key)
        self.scene.currentIndexChanged.connect(self.refresh)
        form.addRow(tr('Preview'), self.scene)

        def choice(label, key, options):
            combo = QComboBox()
            for value, text in options:
                combo.addItem(text, value)
            combo.setCurrentIndex(max(0, combo.findData(getattr(settings, key))))
            combo.setObjectName(key)
            combo.currentIndexChanged.connect(lambda: self.change(key, combo.currentData()))
            form.addRow(label, combo)
            return combo

        mode = choice(tr('Text'), 'display_mode', [(0, tr('Translation first')), (1, tr('Original only')),
                                                   (2, tr('Bilingual'))])
        mode.setEnabled(language != 'en')
        choice(tr('Size'), 'size', [(-1, tr('Extra small')), (0, tr('Small')), (1, tr('Medium')),
                                    (2, tr('Large')), (3, tr('Extra large'))])
        choice(tr('Dialogue position'), 'position', [('belowOfficial', tr('Bottom')),
                                                     ('aboveOfficial', tr('Above the bottom')), ('top', tr('Top'))])
        choice(tr('Lyrics position'), 'music_position', [('right', tr('Right')), ('left', tr('Left')),
                                                         ('top', tr('Top')), ('bottom', tr('Bottom'))])
        colours = QHBoxLayout()
        self.colour = QPushButton()
        self.colour.clicked.connect(self.choose_colour)
        reset = QPushButton(tr('White (default)'))
        reset.clicked.connect(lambda: self.change('caption_color', ''))
        colours.addWidget(self.colour)
        colours.addWidget(reset)
        form.addRow(tr('Subtitle colour'), colours)
        motion = QCheckBox(tr('Reduce motion'))
        motion.setChecked(settings.reduced_motion)
        motion.toggled.connect(lambda enabled: self.change('reduced_motion', enabled))
        form.addRow(motion)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh()

    def choose_colour(self):
        colour = QColorDialog.getColor(hud_style.resolve(self.state.settings.caption_color), self, tr('Subtitle colour'))
        if colour.isValid():
            self.change('caption_color', colour.name())

    def change(self, key, value):
        self.values[key] = value
        setattr(self.state.settings, key, value)
        self.refresh()

    def refresh(self):
        s = self.state.settings
        self.colour.setText(hud_style.resolve(s.caption_color).name())
        self.view.style.update(s.caption_color, s.size)
        sample = demo.sample_state(self.scene.currentData(), self.language)
        self.state.caption = sample.get('caption')
        self.state.police = sample.get('policeStatus')
        self.state.music = sample.get('music')
        self.view.set_state(self.state.snapshot(self.view.devicePixelRatio()))

    def done(self, result):
        # Release the QML tree before Qt destroys the embedded window and its context objects.
        self.view.setSource(QUrl())
        super().done(result)
