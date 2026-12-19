"""Fetch line-timed (LRC) and word-timed (YRC) lyrics from NetEase Cloud Music.
python3 fetch_lyrics.py "歌名 歌手"      list candidates, pick the one whose length matches the audio
python3 fetch_lyrics.py --id 1970559943  fetch a known song id
Writes _lyrics/song.lrc, _lyrics/song.yrc (if available) and _lyrics/lyric_v1.json.
The text stays on disk and is read at render time; do not paste full lyrics into chat or code."""
import json, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / '_lyrics'
HDR = {'Referer': 'https://music.163.com', 'User-Agent': 'Mozilla/5.0'}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=20) as r:
        return json.loads(r.read().decode('utf-8'))


def audio_duration():
    p = HERE / 'audio.json'
    return json.loads(p.read_text())['duration'] if p.exists() else None


def search(q):
    url = 'https://music.163.com/api/search/get/web?' + urllib.parse.urlencode(dict(s=q, type=1, limit=10))
    songs = get(url).get('result', {}).get('songs', [])
    dur = audio_duration()
    rows = []
    for s in songs:
        d = s.get('duration', 0) / 1000
        rows.append((abs(d - dur) if dur else 0, s['id'], s['name'], '/'.join(a['name'] for a in s.get('artists', [])), d))
    for diff, sid, name, art, d in rows:
        print(f'{sid:>12}  {d:7.2f}s  {"Δ%+.2fs" % (dur - d) if dur else ""}  {name} - {art}')
    return rows


def fetch(sid):
    url = (f'https://music.163.com/api/song/lyric/v1?id={sid}'
           '&lv=-1&kv=-1&tv=-1&rv=-1&yv=-1&ytv=-1&yrv=-1')
    data = get(url)
    OUT.mkdir(exist_ok=True)
    (OUT / 'lyric_v1.json').write_text(json.dumps(data, ensure_ascii=False))
    lrc = data.get('lrc', {}).get('lyric', '')
    yrc = data.get('yrc', {}).get('lyric', '')
    (OUT / 'song.lrc').write_text(lrc)
    if yrc:
        (OUT / 'song.yrc').write_text(yrc)
    n_lrc = sum(1 for l in lrc.splitlines() if l.startswith('[') and l.split(']', 1)[-1].strip())
    n_yrc = sum(1 for l in yrc.splitlines() if l.startswith('['))
    print(f'id {sid}: {n_lrc} LRC lines, {n_yrc} word-timed YRC lines -> {OUT}')
    if not yrc:
        print('no YRC: lyrics.py will spread each LRC line evenly; alignment still works, the wipe is coarser')


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == '--id':
        fetch(int(sys.argv[2]))
    elif len(sys.argv) >= 2:
        rows = search(' '.join(sys.argv[1:]))
        if rows and audio_duration():
            best = min(rows)
            print(f'closest length: {best[1]} {best[2]}  (fetching it; rerun with --id to override)')
            fetch(best[1])
    else:
        print(__doc__)
