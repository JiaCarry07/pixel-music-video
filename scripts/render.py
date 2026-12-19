"""Timeline, compositor and renderer.
python3 render.py sheet          contact sheets of every shot (_sheet_XX.png)
python3 render.py lyricsheet     two frames per lyric line with its subtitle (_lyr_XX.png)
python3 render.py grid 12 40.5   chosen seconds at 2x in one image (_grid.png)
python3 render.py at 12.3        single frames at 3x (_at_<t>.png)
python3 render.py preview        640x360 preview.mp4
python3 render.py final          1920x1080 master at project.json "out"
"""
import sys, time, subprocess as sp
from multiprocessing import Pool
import imageio_ffmpeg
from PIL import Image, ImageDraw
from scenes import *
from lyrics import LINES, overlay

SRC = str((HERE / PROJECT['audio']).resolve())
OUT = str((HERE / PROJECT.get('out', f"../{PROJECT.get('title', 'MV')}_像素MV.mp4")).resolve())


def _cut(t):
    """Cut just ahead of a sung onset, on the beat when one is close."""
    j = int(np.argmin(np.abs(BEATS - t)))
    return float(BEATS[j]) if -0.15 <= BEATS[j] - t <= 0.05 else t - 0.04


def L(i):
    return _cut(LINES[i].t0)


def Hh(i):
    return _cut(LINES[i].half)


# (start time, scene, transition-in); each shot runs until the next one starts.
# Replace with the storyboard: one row per lyric line, a second row at Hh(i) when the line's
# second half carries its own image, interludes on bar(n). Comment each row with a paraphrase
# of the line it illustrates (never the lyric text itself).
# A ('montage', t0, t1, [(scene, lt_offset_beats), ...]) row splits t0..t1 into quick flash cuts.
PLAN = [(0.0, intro, 'cut')]
for _i, _l in enumerate(LINES):
    PLAN.append((L(_i), sing_line, 'dissolve'))
    if _l.half:
        PLAN.append((Hh(_i), sing_half, 'cut'))
PLAN.append((LINES[-1].end + 0.6, end_card, 'dissolve'))


def build():
    rows = []
    for row in PLAN:
        if row[0] == 'montage':
            _, a, b, shots = row
            n = len(shots)
            for j, (fn, off) in enumerate(shots):
                t0 = _cut(a + (b - a) * j / n) if j else a
                rows.append((t0, fn, 'flash' if j % 2 == 0 else 'cut', off * SPB))
        else:
            rows.append((row[0], row[1], row[2], 0.0))
    rows.sort(key=lambda r: r[0])
    E = []
    for k, (t0, fn, tin, lt0) in enumerate(rows):
        t1 = rows[k + 1][0] if k + 1 < len(rows) else DUR + 0.01
        E.append(dict(t0=t0, t1=t1, fn=fn, tin=tin, lt0=lt0, T=t1 - t0))
    return E


ENTRIES = build()
STARTS = np.array([e['t0'] for e in ENTRIES])

# scene -> (cx, cy): render that scene as a 2x crop around (cx, cy) so character-scale shots
# read at 1080p without mixing pixel densities inside one frame. A scene may also return
# dict(zoom=(cx, cy)) or dict(shake=(dx, dy)) per frame.
ZOOM = {}


def draw_entry(e, t):
    img = canvas()
    s = S(t, 0, e['T'], lt=e['lt0'] + (t - e['t0']))
    s.t = t
    res = e['fn'](img, s) or {}
    z = res.get('zoom', ZOOM.get(e['fn']))
    if z:
        cx = int(min(max(z[0], W // 4), W - W // 4)); cy = int(min(max(z[1], H // 4), H - H // 4))
        img = img[cy - H // 4:cy + H // 4, cx - W // 4:cx + W // 4].repeat(2, 0).repeat(2, 1)
    if 'shake' in res:
        dx, dy = res['shake']
        if dx or dy:
            img = np.roll(img, (dy, dx), (0, 1))
            if dx > 0: img[:, :dx] = img[:, dx:dx + 1]
            if dx < 0: img[:, dx:] = img[:, dx - 1:dx]
            if dy > 0: img[:dy] = img[dy:dy + 1]
            if dy < 0: img[dy:] = img[dy - 1:dy]
    return img


def frame(t):
    i = max(0, int(np.searchsorted(STARTS, t, 'right')) - 1)
    e = ENTRIES[i]
    img = draw_entry(e, t)
    dt = t - e['t0']
    if e['tin'] == 'dissolve' and i > 0 and dt < 0.42:
        prev = draw_entry(ENTRIES[i - 1], t)
        q = ease(dt / 0.42)
        img = np.where(BAYER < q, img, prev)
    elif e['tin'] == 'flash' and dt < 0.3:
        flash(img, 1.3 * (1 - dt / 0.3))
    overlay(img, t)
    return img


def render_index(n):
    return to_rgb(frame(n / FPS)).tobytes()


def nframes():
    return int(math.floor(DUR * FPS))


def tiles_png(tiles, prefix, per=12, cols=4):
    for k in range(0, len(tiles), per):
        chunk = tiles[k:k + per]
        rows = (len(chunk) + cols - 1) // cols
        im = Image.new('RGB', (cols * (W + 4), rows * (H + 14)), (30, 30, 34))
        d = ImageDraw.Draw(im)
        for j, (lab, rgb) in enumerate(chunk):
            x, y = (j % cols) * (W + 4), (j // cols) * (H + 14)
            im.paste(Image.fromarray(rgb), (x, y + 12))
            d.text((x + 2, y), lab, fill=(230, 230, 230))
        im.save(f'{prefix}_{k // per:02d}.png')
    print(prefix, (len(tiles) + per - 1) // per, 'sheets')


def encode(path, scale, crf, preset):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    n = nframes()
    vf = f'scale={W * scale}:{H * scale}:flags=neighbor:out_color_matrix=bt709:out_range=tv,format=yuv420p'
    cmd = [ff, '-v', 'warning', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', SRC, '-map', '0:v', '-map', '1:a', '-vf', vf,
           '-c:v', 'libx264', '-preset', preset, '-tune', 'animation', '-crf', str(crf),
           '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709',
           '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
           '-c:a', 'aac', '-b:a', '320k', '-shortest', '-movflags', '+faststart',
           '-metadata', f"title={PROJECT.get('title', '')} · 像素MV", '-metadata', f"artist={PROJECT.get('artist', '')}", path]
    enc = sp.Popen(cmd, stdin=sp.PIPE)
    t0 = time.time()
    with Pool(max(2, (os.cpu_count() or 4) - 1)) as pool:
        for j, buf in enumerate(pool.imap(render_index, range(n), chunksize=8)):
            enc.stdin.write(buf)
            if j % 480 == 0:
                print(f'{j}/{n} frames  {time.time() - t0:.0f}s', flush=True)
    enc.stdin.close()
    enc.wait()
    print('done', path, f'{time.time() - t0:.0f}s')


def entry_at(t):
    return ENTRIES[max(0, int(np.searchsorted(STARTS, t, 'right')) - 1)]


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'sheet'
    if mode == 'sheet':
        tiles = []
        for i, e in enumerate(ENTRIES):
            for t in [e['t0'] + e['T'] * f for f in (0.35, 0.85)]:
                tiles.append((f"{i} {e['fn'].__name__} {t:.1f}", to_rgb(frame(t))))
        tiles_png(tiles, '_sheet')
    elif mode == 'lyricsheet':
        tiles = []
        for i, l in enumerate(LINES):
            for t in ([l.t0 + 0.9, l.half + 0.9] if l.half else [l.t0 + 0.9, (l.t0 + l.end) / 2 + 0.6]):
                tiles.append((f"L{i} {t:.1f} {entry_at(t)['fn'].__name__}", to_rgb(frame(t))))
        tiles_png(tiles, '_lyr')
    elif mode == 'grid':
        ts = [float(a) for a in sys.argv[2:]]
        im = Image.new('RGB', (2 * (W * 2 + 4), ((len(ts) + 1) // 2) * (H * 2 + 16)), (30, 30, 34))
        d = ImageDraw.Draw(im)
        for j, t in enumerate(ts):
            x, y = (j % 2) * (W * 2 + 4), (j // 2) * (H * 2 + 16)
            im.paste(Image.fromarray(to_rgb(frame(t))).resize((W * 2, H * 2), Image.NEAREST), (x, y + 14))
            d.text((x + 2, y + 1), f"{t:.2f} {entry_at(t)['fn'].__name__}", fill=(230, 230, 230))
        im.save('_grid.png')
    elif mode == 'at':
        for a in sys.argv[2:]:
            Image.fromarray(to_rgb(frame(float(a)))).resize((W * 3, H * 3), Image.NEAREST).save(f'_at_{a}.png')
    elif mode == 'preview':
        encode(str(HERE / 'preview.mp4'), 2, 20, 'veryfast')
    elif mode == 'final':
        encode(OUT, 6, 14, 'slow')
