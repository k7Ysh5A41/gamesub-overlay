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

import hashlib
import os
from pathlib import Path
import re
import shutil

from PySide6.QtCore import QUrl

from . import paths

PATCH_VERSION = 8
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


def _asset_urls(source: str) -> str:
    url = QUrl.fromLocalFile(str(paths.HUD_DIR)).toString(QUrl.ComponentFormattingOption.FullyEncoded)
    return re.sub(r'"(fonts|icons)/', lambda m: f'"{url}/{m[1]}/', source)


def patched_hud() -> tuple[Path | None, str]:
    """(path of the patched Hud.qml, '') or (None, reason) when the upstream QML cannot be patched."""
    assets = sorted(p for p in paths.HUD_DIR.iterdir() if p.suffix in ('.qml', '.js'))
    digest = hashlib.sha1(f'v{PATCH_VERSION}|{paths.HUD_DIR}'.encode())
    for f in assets:
        digest.update(f.name.encode())
        digest.update(f.read_bytes())
    target = cache_root() / digest.hexdigest()[:16]
    if all((target / f.name).is_file() for f in assets):
        return target / 'Hud.qml', ''
    problems = []
    texts = {}
    for f in assets:
        text = f.read_text('utf-8')
        if f.name in PATCHES:
            text, found = PATCHES[f.name](text)
            problems += [f'{f.name}: {p}' for p in found]
        texts[f.name] = _asset_urls(text) if f.suffix == '.qml' else text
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
