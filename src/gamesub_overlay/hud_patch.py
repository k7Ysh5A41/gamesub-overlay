"""Build a translatable copy of the upstream HUD QML without editing upstream/.

The copy lives in %LOCALAPPDATA%\\GameSubOverlay\\hud\\<hash>\\ (hash of the upstream QML/JS and of
PATCH_VERSION) and differs from upstream only in display code:

  * PoliceChannelOverlay.qml: every `text:` binding of the status card is wrapped in
    gsTr.t(...), except the subtitle lines (they already follow the subtitle language);
    width reservations measured on Chinese sample text use the translated text
  * GameSubCaption.qml: the 电台：/播客：/路人： prefixes go through gsTr.t
  * font paths point back to upstream/hud/fonts, so the fonts are not copied

Logic that compares Chinese values (unit === "路障" ...) is left alone. If upstream changes so
that a rule no longer matches, the unpatched HUD is used (Chinese labels) and the reason is
returned, instead of risking a broken overlay.
"""

from functools import cache
import hashlib
import logging
import os
from pathlib import Path
import re
import shutil
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication

from . import paths

PATCH_VERSION = 9
CJK = re.compile(r'[㐀-鿿]')
# `text:` bindings that show subtitles, not card labels (matched on their expression).
SUBTITLE_BINDINGS = ('ticker.', 'tickerText.', 'plate.singleLine(', 'plate.presented')
CONTINUES = ('?', ':', '||', '&&', '+', '.', ')')


def cache_root() -> Path:
    base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    return Path(base) / 'GameSubOverlay' / 'hud'


def _balanced(text: str) -> bool:
    depth = 0
    quote = None
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
        elif ch in '"\'':
            quote = ch
        elif ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
    return depth <= 0


def wrap_text_bindings(source: str) -> tuple[str, int]:
    lines = source.split('\n')
    out, i, wrapped = [], 0, 0
    binding = re.compile(r'^(\s*)text:\s*(.*)$')
    while i < len(lines):
        m = binding.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        indent, expr = m.groups()
        # Collect the whole binding expression.
        j = i
        if expr.strip() == '{':
            depth, j = 1, i + 1
            while j < len(lines) and depth > 0:
                depth += lines[j].count('{') - lines[j].count('}')
                j += 1
            j -= 1
        else:
            while j + 1 < len(lines):
                joined = '\n'.join([expr] + [lines[k] for k in range(i + 1, j + 1)])
                nxt = lines[j + 1].strip()
                if not _balanced(joined) or joined.rstrip().endswith(('?', ':', '||', '&&', '+', '(', ',')) \
                        or nxt.startswith(CONTINUES):
                    j += 1
                else:
                    break
        block = [expr] + lines[i + 1:j + 1]
        whole = '\n'.join(block)
        if any(marker in whole for marker in SUBTITLE_BINDINGS):
            out.extend(lines[i:j + 1])
        elif expr.strip() == '{':
            out.append(f'{indent}text: gsTr.t((function() {{')
            out.extend(lines[i + 1:j])
            out.append(lines[j].rstrip()[:-1] + '})())')   # the closing brace of the block
            wrapped += 1
        else:
            block[0] = f'{indent}text: gsTr.t({expr}'
            block[-1] = block[-1].rstrip() + ')'
            out.extend(block)
            wrapped += 1
        i = j + 1
    return '\n'.join(out), wrapped


# Width measurements of subtitle lines stay as they are (those lines are not translated here).
SUBTITLE_MEASURE = re.compile(r'\bline\b|singleLine|sourceText|value\.text')


def wrap_measures(source: str) -> tuple[str, int]:
    """advanceWidth(x) -> advanceWidth(gsTr.t(x)), so the card is sized for the translated text."""
    out, pos, count = [], 0, 0
    key = 'advanceWidth('
    while True:
        i = source.find(key, pos)
        if i < 0:
            break
        start = i + len(key)
        depth, j = 1, start
        while j < len(source) and depth:
            depth += {'(': 1, ')': -1}.get(source[j], 0)
            j += 1
        arg = source[start:j - 1]
        out.append(source[pos:start])
        if arg.startswith('gsTr.t(') or SUBTITLE_MEASURE.search(arg):
            out.append(arg)
        else:
            out.append(f'gsTr.t({arg})')
            count += 1
        out.append(')')
        pos = j
    out.append(source[pos:])
    return ''.join(out), count


# Police radio lines follow the caption colour (light colours only) and size.
POLICE_STYLE = (
    (r'(textObjectName: "policeCaptionPrimaryLine"\s*\n\s*color: )(.+)', r'\1(gsStyle?.plateColor || (\2))'),
    (r'(textObjectName: "policeCaptionSourceLine"\s*\n\s*color: )(.+)', r'\1(gsStyle?.plateSecondaryColor || (\2))'),
    (r'(readonly property int pxCaption: )(.+)', r'\1Math.round(\2 * (gsStyle?.scale ?? 1))'),
    (r'(readonly property int pxSource: )(.+)', r'\1Math.round(\2 * (gsStyle?.scale ?? 1))'),
)
LYRICS_STYLE = (
    (r'color:line\.current \|\| root.chineseCaption\(text\) \? "#FAFAFA" : "#E5E5E5"',
     'color:line.current ? gsStyle?.primaryColor ?? "white" : gsStyle?.secondaryColor ?? "white"'),
    (r'color:root.chineseCaption\(text\) \? "#FAFAFA" : "#E5E5E5"; strongOutline:',
     'color:gsStyle?.secondaryColor ?? "white"; strongOutline:'),
    (r'(\[\d+,\d+,\d+\]\[Math\.max\(0,Math\.min\(2,sizePreset\)\)\])', r'(\1*(gsStyle?.scale ?? 1))'),
)


def _apply(source: str, rules, name: str, counts=None) -> tuple[str, list[str]]:
    problems = []
    for i, (pattern, repl) in enumerate(rules):
        source, n = re.subn(pattern, repl, source)
        want = (counts or {}).get(i, 1)
        if n != want:
            problems.append(f'{name} style rule {i}: {n} matches, expected {want}')
    return source, problems


def patch_lyrics(source: str) -> tuple[str, list[str]]:
    return _apply(source, LYRICS_STYLE, 'lyrics', {2: 3})


def patch_police(source: str) -> tuple[str, list[str]]:
    source, problems = _apply(source, POLICE_STYLE, 'police')
    source, n = wrap_text_bindings(source)
    if n < 15:
        problems.append(f'only {n} police card text bindings found')
    source, n = wrap_measures(source)
    if n < 10:
        problems.append(f'only {n} width measurements found')
    # Upstream now measures the label column dynamically, including translated widths.
    return source, problems


CAPTION_STYLE = (
    ('color: root.npc || root.chinesePrimary ? "#FAFAFA" : "#F5F5F5"',
     'color: gsStyle ? gsStyle.primaryColor : "white"', 1),
    ('color: root.chineseSecondary ? "#FAFAFA" : root.npc ? "#E5E5E5" : "#FFFFFF"',
     'color: gsStyle ? gsStyle.secondaryColor : "white"', 1),
    ('styleColor: "black"', 'styleColor: gsStyle ? gsStyle.outlineColor : "black"', 1),
    ('[20,24,32][Math.max(0,Math.min(2,sizePreset))]', '(gsStyle ? gsStyle.basePx : 24)', 1),
    # The bottom band starts at a fixed 87.2% of the picture, which squeezes bilingual or larger
    # text. Let it grow upwards to fit the chosen size (the text stays anchored to the bottom).
    ('r.y+r.height*.872',
     'Math.min(r.y+r.height*.872, bottom-(9+(2+(secondary.length > 0 ? .8 : 0))*lineRatio'
     '*(gsStyle ? gsStyle.basePx : 24)*Math.min(r.width/1920,r.height/1080)))', 1),
)


def patch_caption(source: str) -> tuple[str, list[str]]:
    problems = []
    for old, new, count in CAPTION_STYLE:
        if source.count(old) != count:
            problems.append(f'caption style {old!r} found {source.count(old)} times, expected {count}')
        source = source.replace(old, new)
    for label in ('"电台："', '"播客："', '"路人："'):
        if source.count(f'qsTr({label})') != 1:
            problems.append(f'caption prefix {label} not found once')
        source = source.replace(f'qsTr({label})', f'gsTr.t({label})')
    return source, problems


# Keep the locale available even when only music or police is active.
def patch_root(source: str) -> tuple[str, list[str]]:
    return _apply(source, [(r'(uiLocale: root.state.uiLocale .*)', r'\1\n        subtitleLocale: root.state.uiLocale || "zh-Hans"')], 'HUD')


PATCHES = {'Hud.qml': patch_root, 'PoliceChannelOverlay.qml': patch_police, 'GameSubCaption.qml': patch_caption,
           'RadioLyricsOverlay.qml': patch_lyrics}


def _han_fallback(families) -> str:
    # Windows can shape text with the installed Source Han Sans SC 1.x glyph
    # indices and draw them with our 2.x outlines. Avoid registering both faces.
    installed = next((name for name in ('Source Han Sans SC', '思源黑体',
                                        'Source Han Sans SC Medium', '思源黑体 Medium')
                      if name in families), '')
    if not installed:
        return ''
    return next((name for name in ('Microsoft YaHei UI', '微软雅黑 UI', 'Microsoft YaHei', '微软雅黑')
                 if name in families), installed)


@cache
def _system_han_font() -> str:
    # Snapshot before the first QML load. On preview/reload the application's
    # own fonts will also appear in QFontDatabase.
    if sys.platform != 'win32':
        return ''
    family = _han_fallback(set(QFontDatabase.families()))
    if family:
        logging.getLogger(__name__).info('Source Han Sans SC already installed, using %s for HUD text', family)
    return family


_HAN_LOADER = re.compile(
    r'FontLoader\s*\{\s*id:\s*(\w+)\s*;\s*source:\s*"fonts/SourceHanSansSC-(?:Regular|Medium)\.otf"\s*;?\s*\}'
)


def _asset_urls(source: str, directory: Path) -> str:
    url = QUrl.fromLocalFile(str(directory)).toString(QUrl.ComponentFormattingOption.FullyEncoded)
    return re.sub(r'"(fonts|icons)/', lambda m: f'"{url}/{m[1]}/', source)


def patched_hud(directory: Path | None = None) -> tuple[Path | None, str]:
    """(path of the patched Hud.qml, '') or (None, reason) when the upstream QML cannot be patched."""
    directory = directory or paths.HUD_DIR
    assets = sorted(p for p in directory.iterdir() if p.suffix in ('.qml', '.js'))
    family = _system_han_font() if QGuiApplication.instance() else ''
    digest = hashlib.sha1(f'v{PATCH_VERSION}|{directory}|{family}'.encode())
    for f in assets:
        digest.update(f.name.encode())
        digest.update(f.read_bytes())
    target = cache_root() / digest.hexdigest()[:16]
    if PATCHES.keys() <= {f.name for f in assets} and all((target / f.name).is_file() for f in assets):
        return target / 'Hud.qml', ''
    problems = []
    texts = {}
    for f in assets:
        text = f.read_text('utf-8')
        if f.name in PATCHES:
            text, found = PATCHES[f.name](text)
            problems += [f'{f.name}: {p}' for p in found]
        if family and f.suffix == '.qml':
            # Retain the name/status bindings used by captions, police and lyrics.
            text = _HAN_LOADER.sub(
                rf'QtObject {{ id: \1; readonly property string name: "{family}"; '
                r'readonly property int status: FontLoader.Ready }', text)
        texts[f.name] = _asset_urls(text, directory) if f.suffix == '.qml' else text
    missing = set(PATCHES) - set(texts)
    if missing:
        problems.append('missing ' + ', '.join(sorted(missing)))
    if problems:
        return None, '; '.join(problems)
    tmp = target.with_name(target.name + '.tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for name, text in texts.items():
        (tmp / name).write_text(text, 'utf-8')
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    tmp.replace(target)
    for old in cache_root().iterdir():      # keep only the current version
        if old != target and old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
    return target / 'Hud.qml', ''


def layout_editor() -> Path:
    """Run Veyra's complete offline editor with standalone import instructions."""
    root = cache_root().parent / 'layout-editor'
    root.mkdir(parents=True, exist_ok=True)
    html = (paths.HUD_DIR / 'hud-layout-editor.html').read_text('utf-8')
    html = re.sub(r'<p>保存为 <code>hud-layout.json</code>.*?</p>',
                  '<p>保存 hud-layout.json，然后在 GameSub Overlay 托盘的显示菜单中选择自定义布局文件。</p>', html)
    html = html.replace('将 hud-layout.json 放入 GameSub/ui，重启后到设置开启自定义布局。',
                        '请在 GameSub Overlay 托盘的显示菜单中选择保存的布局文件。')
    html = html.replace('背景是实机截图。', '可选择本地游戏录像作为背景。')
    html = html.replace('默认截图', '默认背景').replace('实机游玩截图', '预览背景')
    # The optional gameplay still is not distributed with the open-source editor.
    html = html.replace('still.src="hud-preview-gameplay.jpg";', '''
    const canvas=document.createElement("canvas");
    canvas.width=960; canvas.height=540;
    const ctx=canvas.getContext("2d"), bg=ctx.createLinearGradient(0,0,0,540);
    bg.addColorStop(0,"#687787"); bg.addColorStop(.55,"#354050"); bg.addColorStop(1,"#1a2029");
    ctx.fillStyle=bg; ctx.fillRect(0,0,960,540);
    still.src=canvas.toDataURL();''')
    shutil.copytree(paths.HUD_DIR / 'hud-preview', root / 'hud-preview', dirs_exist_ok=True)
    page = root / 'hud-layout-editor.html'
    page.write_text(html, 'utf-8')
    return page
