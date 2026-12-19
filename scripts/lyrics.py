"""Word-timed lyrics in recording time, and the pixel karaoke overlay.
Reads _lyrics/song.yrc (or song.lrc) at render time and applies _lyrics/align.json
(written by align.py, hand-edited for the lines it flags)."""
import re
from engine import *

_DIR = HERE / '_lyrics'
HIGHLIGHT = PROJECT.get('highlight', '')     # sung in K.blue instead of K.snow, e.g. the title phrase


class Line:
    def __init__(s, chars):
        s.chars = chars                      # [(char, t0, dur)], ' ' marks the half-line gap
        timed = [c for c in chars if c[0] != ' ']
        s.t0 = timed[0][1]
        s.end = timed[-1][1] + timed[-1][2]
        gap = next((i for i, c in enumerate(chars) if c[0] == ' '), None)
        s.half = chars[gap + 1][1] if gap is not None and gap + 1 < len(chars) else None
        s.text = ''.join(c[0] for c in chars)

    def phrase(s, p):
        """Start times of each char of phrase p in this line, or None."""
        i = s.text.find(p)
        if i < 0:
            return None
        return [s.chars[i + k][1] for k in range(len(p))]


def _is_lyric(txt):
    return txt.strip() and ' : ' not in txt and '：' not in txt and '版权' not in txt


def lrc_lines():
    """[(time, text)] from song.lrc, credits removed."""
    out = []
    for m in re.finditer(r'\[(\d+):(\d+(?:\.\d+)?)\]([^\n]*)', (_DIR / 'song.lrc').read_text()):
        if _is_lyric(m.group(3)):
            out.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3).strip()))
    return out


def raw_rows():
    """Official timing, untouched: one row per line of [(char, t0, dur)] with ' ' gaps."""
    rows = []
    if (_DIR / 'song.yrc').exists():
        for l in (_DIR / 'song.yrc').read_text().splitlines():
            if not l.startswith('['):
                continue
            row = []
            for a, d, txt in re.findall(r'\((\d+),(\d+),\d+\)([^(]*)', l):
                t0, dur = int(a) / 1000, int(d) / 1000
                core = txt.strip(' ')
                for k, ch in enumerate(core):
                    if ch != ' ':
                        row.append((ch, t0 + dur * k / len(core), dur / len(core)))
                if txt.endswith(' ') and row and row[-1][0] != ' ':
                    row.append((' ', None, 0))
            while row and row[-1][0] == ' ':
                row.pop()
            if row and _is_lyric(''.join(c[0] for c in row)):
                rows.append(row)
        return rows
    L = lrc_lines()
    for i, (t, txt) in enumerate(L):
        nxt = L[i + 1][0] if i + 1 < len(L) else t + 4
        chars = [c for c in txt if c != ' ']
        span = min(nxt - t - 0.3, 0.34 * len(chars))
        row, k = [], 0
        for c in txt:
            if c == ' ':
                if row and row[-1][0] != ' ':
                    row.append((' ', None, 0))
                continue
            row.append((c, t + span * k / len(chars), span / len(chars)))
            k += 1
        rows.append(row)
    return rows


def is_placeholder(row):
    """YRC lines whose chars all share one duration were filled in by hand upstream, not timed."""
    d = [round(c[2], 3) for c in row if c[0] != ' ']
    return len(d) > 2 and len(set(d)) == 1 and (_DIR / 'song.yrc').exists()


def _timed(row):
    return [c for c in row if c[0] != ' ']


def _template(rows, i):
    n = len(_timed(rows[i]))
    for j in (i + 4, i - 4, i + 2, i - 2, *range(len(rows))):
        if 0 <= j < len(rows) and j != i and not is_placeholder(rows[j]) and len(_timed(rows[j])) == n:
            return rows[j]
    return None


def align_config():
    p = _DIR / 'align.json'
    return json.loads(p.read_text()) if p.exists() else {}


def _load():
    raw = raw_rows()
    rows = raw
    cfg = align_config()
    off = cfg.get('offset', 0.0)
    shift = {int(k): v for k, v in cfg.get('shift', {}).items()}
    start = {int(k): v for k, v in cfg.get('start', {}).items()}
    fix = {tuple(map(int, k.split(':'))): v for k, v in cfg.get('fix', {}).items()}
    rows = [[c if c[0] == ' ' else (c[0], c[1] + shift.get(i, off), c[2]) for c in row] for i, row in enumerate(rows)]
    for i, row in enumerate(rows):
        if not is_placeholder(row):
            continue
        # placeholder timing: keep the measured/hand-set start, borrow the rhythm of a line sung to the same melody
        t0 = start.get(i, _timed(row)[0][1] - 0.35)
        timed = _timed(row)
        tpl = _template(rows, i)
        if tpl:
            tt = _timed(tpl)
            new = [(c[0], t0 + (u[1] - tt[0][1]), u[2]) for c, u in zip(timed, tt)]
        else:
            span = 0.34 * len(timed)
            new = [(c[0], t0 + span * k / len(timed), span / len(timed)) for k, c in enumerate(timed)]
        it = iter(new)
        rows[i] = [c if c[0] == ' ' else next(it) for c in row]
    for i in start:
        if not is_placeholder(raw[i]):
            d = start[i] - _timed(rows[i])[0][1]
            rows[i] = [c if c[0] == ' ' else (c[0], c[1] + d, c[2]) for c in rows[i]]
    for (i, k), (t0, d) in fix.items():
        idx = [j for j, c in enumerate(rows[i]) if c[0] != ' '][k]
        rows[i][idx] = (rows[i][idx][0], t0, d)
    return [Line(r) for r in rows]


LINES = _load()
STARTS_L = np.array([l.t0 for l in LINES])


def line_at(t):
    i = int(np.searchsorted(STARTS_L, t + 0.35, 'right')) - 1
    return (i, LINES[i]) if i >= 0 else (None, None)


def phrase_times(t, p):
    i, l = line_at(t)
    return l.phrase(p) if l else None


# ---------- overlay ----------
SUB_Y = H - 14
SPACE = 7


@lru_cache(None)
def _font():
    return ImageFont.truetype(FONT12, 12)


@lru_cache(None)
def _rows():
    a = np.array(_render('国')) > 127
    ys = np.nonzero(a.any(1))[0]
    return int(ys.min()) - 1, int(ys.max()) + 2


def _render(ch):
    im = Image.new('L', (28, 28), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    d.text((0, 6), ch, font=_font(), fill=255)
    return im


@lru_cache(None)
def _glyph(ch):
    """Glyph on a shared em box so strokes keep their height (一 stays mid-line)."""
    a = np.array(_render(ch)) > 127
    r0, r1 = _rows()
    w = max(1, int(round(_font().getlength(ch))))
    g = a[r0:r1, :w]
    cols = np.nonzero(g.any(0))[0]
    if len(cols):
        g = g[:, :cols.max() + 1]
    return g


@lru_cache(None)
def _layout(i):
    """Glyph masks and x offsets for line i, centred."""
    l = LINES[i]
    items, x = [], 0
    for ch, t0, d in l.chars:
        if ch == ' ':
            x += SPACE
            continue
        g = _glyph(ch)
        items.append((g, x, t0, d))
        x += g.shape[1] + 1
    w = x - 1
    ice = set()
    k = l.text.find(HIGHLIGHT) if HIGHLIGHT else -1
    if k >= 0:
        idx = [j for j, c in enumerate(l.chars) if c[0] != ' ']
        ice = {idx.index(j) for j in range(k, k + len(HIGHLIGHT))}
    return items, w, ice


@lru_cache(None)
def _windows():
    """Show each line from just before its first word until it is sung out; a line never
    replaces the previous one before that one has finished."""
    out = []
    for i, l in enumerate(LINES):
        a = l.t0 - 0.3
        if i:
            a = min(l.t0, max(a, LINES[i - 1].end))
        out.append([a, l.end + 0.6])
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0])
    return out


def overlay(img, t):
    win = _windows()
    for i, (a, b) in enumerate(win):
        if a <= t < b:
            fin = 1 if i and win[i - 1][1] >= a else (t - a) / 0.16
            fout = 1 if i + 1 < len(win) and win[i + 1][0] <= b else (b - t) / 0.16
            _draw_line(img, i, t, min(1, fin, fout))


def _draw_line(img, i, t, alpha):
    items, w, ice = _layout(i)
    x0 = W // 2 - w // 2
    gh = max(g.shape[0] for g, *_ in items)
    y0 = SUB_Y - gh // 2
    hw = w + 4
    body = np.zeros((gh + 4, hw), np.uint8)       # 0 none, 1 unsung, 2 sung, 3 sung highlight, 4 wipe head
    for k, (g, x, t0, d) in enumerate(items):
        h, gw = g.shape
        oy = 2 + (gh - h)
        f = 0.0 if t < t0 else (1.0 if t >= t0 + d else (t - t0) / max(d, 1e-3))
        cut = int(round(gw * f))
        sub = body[oy:oy + h, 2 + x:2 + x + gw]
        sung = 3 if k in ice else 2
        cols = np.where(np.arange(gw) < cut, sung, 1)
        sub[g] = np.broadcast_to(cols, g.shape)[g]
        if 0 < f < 1 and cut < gw:
            col_head = g[:, cut]
            sub[:, cut][col_head] = 4
    m = body > 0
    o = np.zeros_like(m)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            o |= np.roll(np.roll(m, dy, 0), dx, 1)
    o |= np.roll(np.roll(m, 2, 0), 1, 1) | np.roll(np.roll(m, 1, 0), 2, 1)
    pal = np.array([K.ink, K.grey, K.snow, K.blue, K.pale], np.uint8)
    H0, W0 = body.shape
    ys, xs = slice(max(0, y0 - 2), min(H, y0 - 2 + H0)), slice(max(0, x0 - 2), min(W, x0 - 2 + W0))
    by0, bx0 = ys.start - (y0 - 2), xs.start - (x0 - 2)
    bsub = body[by0:by0 + (ys.stop - ys.start), bx0:bx0 + (xs.stop - xs.start)]
    osub = o[by0:by0 + bsub.shape[0], bx0:bx0 + bsub.shape[1]]
    region = img[ys, xs]
    vis = BAYER[ys, xs] < alpha
    region[osub & vis] = K.ink
    mm = (bsub > 0) & vis
    region[mm] = pal[bsub[mm]]
