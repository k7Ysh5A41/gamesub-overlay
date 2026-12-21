import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

from gamesub_overlay import hud_i18n, hud_patch, paths


def test_templates_and_segments():
    t = hud_i18n.Translator('en', {'红色': 'red', '白人男性': 'white male'})
    assert t.translate('刚刚') == 'Just now'
    assert t.translate('5秒前') == '5s ago'
    assert t.translate('请求追加特警') == 'Requesting more SWAT'
    assert t.translate('空中单位在途') == 'Air unit en route'
    assert t.translate('4-8-4 警力') == 'Unit 4-8-4'
    assert t.translate('红色T恤') == 'Red T-shirt'                      # segmented
    assert t.translate('白人男性，中等身高和体型') == 'White male, medium height and build'
    assert t.translate('40多岁的黑人女性') == 'Black female in their 40s'
    assert t.translate('电台：') == 'Radio: '                           # trailing space kept
    assert t.translate('完全未知的词') == '完全未知的词'
    assert '完全未知的词' in t.unknown
    assert t.translate('plain English') == 'plain English'


def test_spanish_falls_back_to_english():
    t = hud_i18n.Translator('es')
    assert t.translate('刚刚') == 'Ahora'
    assert t.translate('钉带已设置') == 'Banda de clavos colocada'
    assert t.translate('多辆巡逻车无法继续执勤') == 'Several patrol cars out of action'


def test_traditional_and_simplified():
    assert hud_i18n.Translator('zh-Hant').translate('调度中心') == '調度中心'
    simplified = hud_i18n.Translator('zh-Hans')
    assert not simplified.active and simplified.translate('调度中心') == '调度中心'


def test_title_case():
    assert hud_i18n.title_case("fabiola's unisex salon on nw 7th ave") == "Fabiola's Unisex Salon on NW 7th Ave"


def test_patches_apply_to_upstream_hud():
    police, problems = hud_patch.patch_police((paths.HUD_DIR / 'PoliceChannelOverlay.qml').read_text('utf-8'))
    assert problems == []
    assert 'metrics.advanceWidth(line+ch)' in police                      # subtitle measurements untouched
    caption, problems = hud_patch.patch_caption((paths.HUD_DIR / 'GameSubCaption.qml').read_text('utf-8'))
    assert problems == [] and 'gsTr.t("电台：")' in caption


def test_wrap_skips_subtitle_lines():
    src = '\n'.join(['Item {', '    HudText {', '        text: ticker.singleLine', '    }',
                     '    HudText {', '        text: root.label', '    }', '}'])
    out, n = hud_patch.wrap_text_bindings(src)
    assert n == 1
    assert 'text: ticker.singleLine' in out and 'text: gsTr.t(root.label' in out


@pytest.fixture(scope='module')
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_patched_hud_loads(app):
    from gamesub_overlay import overlay
    translator = hud_i18n.HudTranslator('en')
    win = overlay.HudWindow(translator)
    assert win.patched and not win.patch_problem, win.warnings
    win.load(hud_i18n.HudTranslator('zh-Hans'))      # also patched: the caption style needs it
    assert win.patched and not win.patch_problem, win.warnings


def test_installed_han_family_selection():
    assert not hud_patch._han_fallback({'Source Han Sans SC VF', 'Microsoft YaHei UI'})
    assert hud_patch._han_fallback({'Source Han Sans SC', 'Microsoft YaHei UI'}) == 'Microsoft YaHei UI'
    assert hud_patch._han_fallback({'思源黑体 Medium', '微软雅黑'}) == '微软雅黑'
    assert hud_patch._han_fallback({'Source Han Sans SC Medium'}) == 'Source Han Sans SC Medium'


def test_han_font_collision_changes_cache_and_skips_both_static_fonts(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QObject
    from gamesub_overlay import demo, overlay

    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setattr(hud_patch, '_system_han_font', lambda: '')
    original, problem = hud_patch.patched_hud()
    assert not problem
    assert 'SourceHanSansSC-Medium.otf' in original.with_name('GameSubCaption.qml').read_text('utf-8')

    monkeypatch.setattr(hud_patch, '_system_han_font', lambda: 'Microsoft YaHei UI')
    cached, problem = hud_patch.patched_hud()
    assert not problem and cached != original
    for name in ('GameSubCaption.qml', 'PoliceChannelOverlay.qml', 'RadioLyricsOverlay.qml'):
        source = cached.with_name(name).read_text('utf-8')
        assert 'SourceHanSansSC-' not in source
        assert 'Microsoft YaHei UI' in source
    assert 'SourceHanSans-VF.ttf.ttc' in cached.with_name('PoliceChannelOverlay.qml').read_text('utf-8')
    win = overlay.HudWindow()
    win.resize(1920, 1080)
    state = dict(demo.sample_state('npc'), displayMode=2)
    win.set_state(state)
    app.processEvents()
    npc = next(c for c in win.hud.findChildren(QObject, 'gameSubCaption') if c.property('npc'))
    assert npc.property('prefix') == '路人：'
    assert npc.property('uiFont') == 'Microsoft YaHei UI'
    assert npc.property('primary') == state['caption']['translation']
    assert npc.property('secondary') == state['caption']['original']
    assert win.patched and not win.warnings


def test_caption_style_patch_and_colours():
    from gamesub_overlay import hud_style
    caption, problems = hud_patch.patch_caption((paths.HUD_DIR / 'GameSubCaption.qml').read_text('utf-8'))
    assert problems == []
    assert 'gsStyle.primaryColor' in caption and 'gsStyle.basePx' in caption and '#FAFAFA' not in caption
    style = hud_style.CaptionStyle()
    assert (style.primaryColor, style.outlineColor, style.basePx) == ('#FAFAFA', '#141418', 27.0)
    style.update('black', 3)
    assert style.primaryColor == '#141418' and style.outlineColor == '#F2F2F2' and style.basePx == 38.0
    style.update('#123456', -1)
    assert style.primaryColor == '#123456' and style.basePx == 20.0
    style.update('not a colour', 99)
    assert style.primaryColor == '#FAFAFA' and style.basePx == 27.0


def test_mission_lyrics_reach_hud_and_expire(monkeypatch):
    from gamesub_overlay import hudstate
    from gamesub_overlay.config import Settings
    monkeypatch.setattr(hudstate, 'clock_us', lambda: 1000)
    state = hudstate.HudState(Settings())
    song = dict(audio_id='test', title='Test', current_index=1, valid_until_us=1500,
                cues=[dict(index=1, start_seconds=0, end_seconds=3, original='Line')],
                lyrics_source='mission')
    state.apply(dict(event='music', music=song))
    assert state.snapshot()['music']['lyricsSource'] == 'mission'
    state.apply(dict(event='music', music={**song, 'lyrics_source': 'radio'}))
    assert state.snapshot()['music']['lyricsSource'] == 'radio'
    monkeypatch.setattr(hudstate, 'clock_us', lambda: 1500)
    state.expire()
    assert state.snapshot()['music'] is None


def test_cache_includes_script_and_tracks_changes(tmp_path, monkeypatch):
    from shutil import copytree
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    hud = tmp_path / 'test #hud'
    copytree(paths.HUD_DIR, hud, ignore=lambda *args: ['fonts', 'icons', 'hud-preview'])
    monkeypatch.setattr(paths, 'HUD_DIR', hud)
    cached, problem = hud_patch.patched_hud()
    assert not problem
    js = hud / 'HudLanguage.js'
    assert cached.with_name(js.name).read_bytes() == js.read_bytes()
    assert '%23hud/icons/' in cached.with_name('PoliceChannelOverlay.qml').read_text('utf-8')
    assert '"fonts/' not in cached.with_name('MissionLyric.qml').read_text('utf-8')
    js.write_text('// new version', 'utf-8')
    changed, problem = hud_patch.patched_hud()
    assert not problem and changed != cached
    assert changed.with_name(js.name).read_text('utf-8') == '// new version'


def test_preferences_preview_isolated_from_live_settings(app):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QComboBox
    from gamesub_overlay.config import Settings
    from gamesub_overlay.preferences import Preferences
    settings = Settings()
    dialog = Preferences(settings, 'zh-Hans')
    dialog.show()
    sizes = dialog.findChild(QComboBox, 'size')
    sizes.setCurrentIndex(sizes.findData(3))
    assert dialog.view.style.basePx == 38
    for index in range(dialog.scene.count()):
        dialog.scene.setCurrentIndex(index)
        app.processEvents()
        assert dialog.view.has_content and not dialog.view.warnings
    dialog.reject()
    assert settings.size == 1 and not settings.libraries['police']
    assert dialog.values == {'size': 3}
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_police_idle_reset_reaches_standalone_hud(monkeypatch):
    from gamesub import veyra_worker
    from gamesub.config import Config
    from gamesub.multi import MultiEngine
    from gamesub_overlay import hudstate
    from gamesub_overlay.config import Settings

    state = hudstate.HudState(Settings(libraries={'police': True}))
    stream = veyra_worker._Stream(Config(), stack_police=True)
    stream.epoch = 1
    engine = MultiEngine([], priority_verify=False)

    def receive(kind, **event):
        if kind == 'police':
            state.apply(dict(event=kind, **event))

    monkeypatch.setattr(veyra_worker, '_write', receive)
    monkeypatch.setattr(hudstate, 'clock_us', lambda: now)
    try:
        engine.police.apply(dict(confirmed=True, occurrence=1, updatedAt=10,
                                 updates=dict(location=dict(place='旧地点'))))
        for now in (10_000_000, 129_999_999):
            stream.publish(engine, now)
            assert state.snapshot()['policeStatus']['location']['place'] == '旧地点'
        now = 130_000_000
        stream.publish(engine, now)
        assert state.snapshot()['policeStatus'] is None
    finally:
        engine.close()
