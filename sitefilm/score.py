"""Put a song on a film that is already finished: find its cuts, lay the beats on them, and copy the picture untouched."""
import json, subprocess as sp, wave
from pathlib import Path
import numpy as np
from .plan import PlanError
from .sound import R, load, measure, lay, level

RATE, SONGS = 30, {'.m4a', '.mp3', '.wav', '.flac', '.aac', '.ogg', '.opus', '.wma'}


def probe(f):
    r = sp.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,codec_name,width,height,duration:stream_disposition=attached_pic', '-of', 'json', str(f)], capture_output=True)
    if r.returncode: raise PlanError(f'cannot read {f}')
    r = json.loads(r.stdout); v = [s for s in r['streams'] if s['codec_type'] == 'video' and not s.get('disposition', {}).get('attached_pic')]
    return dict(video=v[0] if v else None, sound=any(s['codec_type'] == 'audio' for s in r['streams']), seconds=float((v[0] if v else {}).get('duration') or r['format']['duration']))


def pair(a, b):
    """Film and song, in whichever order they were given."""
    for f in (a, b):
        if not Path(f).is_file(): raise PlanError(f'there is no file {f}')
    a, b = sorted((Path(a), Path(b)), key=lambda f: f.suffix.lower() in SONGS)
    if a.suffix.lower() in SONGS or not probe(a)['video']: raise PlanError('one of the two files must be a film')
    if not probe(b)['sound']: raise PlanError(f'{b.name} has no sound')
    return a, b


def cuts_of(film):
    """Moments when the whole picture changes, as (second, strength): where the change starts, also for a dissolve or a slide."""
    W, H = 48, 48; r = sp.run(['ffmpeg', '-v', 'error', '-i', str(film), '-map', '0:v:0', '-vf', f'fps={RATE},scale={W}:{H},format=gray', '-f', 'rawvideo', '-'], capture_output=True)
    f = np.frombuffer(r.stdout, np.uint8).reshape(-1, W * H).astype(np.float32); g = 9
    if r.returncode or len(f) < RATE: raise PlanError(f'cannot read the picture of {film}')
    d = np.abs(f[g:] - f[:-g]).mean(1); step = np.r_[0, np.abs(np.diff(f, axis=0)).mean(1)]; low = max(4, 4 * float(np.median(d))); out = []
    for i in np.argsort(-d):
        if d[i] < low: break
        if any(abs(i - k) < 1.2 * RATE for k, *_ in out): continue
        w = step[i:i + g + 1]; s = i + int(np.argmax(w > .25 * w.max())); out.append((i, s / RATE, float(min(d[i], 25))))
    return sorted((round(t, 3), s) for _, t, s in out)


def grid(cuts, bpm, total):
    """The beat grid that most changes of the film fall on; returns first cut, last cut and all cuts, moved onto it."""
    B = 60 / bpm; C = [c for c in cuts if B <= c[0] <= total - 2 * B]
    if not C: return None
    z = sum(s * np.exp(2j * np.pi * t / B) for t, s in C); ph = float(np.angle(z) / (2 * np.pi) * B); snap = lambda t: ph + round((t - ph) / B) * B
    on = [abs(t - snap(t)) for t, _ in C]; return [snap(t) for t, _ in C], sum(e < .1 for e in on), len(C)


def longer(x, m, need):
    """Repeat whole bars of the middle until the strong part lasts `need` seconds."""
    B = 60 / m['bpm']; have = m['last'] - m['first']; bar = 4 * B; k = int((have - 2 * bar) / bar)
    if k < 2: raise PlanError('the song is too short to be repeated')
    a = m['first'] + bar; hop = k * bar; x = x.copy(); n = int(.012 * R)
    while m['last'] - m['first'] < need:
        p, q = int((a + hop) * R), int(a * R); u = np.linspace(0, np.pi / 2, 2 * n)[:, None]; head = x[:p + n].copy(); tail = x[q - n:].copy(); head[-2 * n:] = head[-2 * n:] * np.cos(u) + tail[:2 * n] * np.sin(u)
        x = np.concatenate([head, tail[2 * n:]]); m = {**m, 'last': m['last'] + hop}
    return x, m


def duck(song, own, keep):
    """The film's own sound stays; the song steps back while something is heard in it."""
    def smooth(v, n): c = np.cumsum(np.pad(v.astype(np.float64), (n // 2 + 1, n - n // 2 - 1))); return np.maximum(0, np.r_[c[n:], np.full(n, c[-1])][:len(v)] - c[:len(v)]) / n
    e = np.sqrt(smooth((own ** 2).mean(1), int(.05 * R))); hot = np.clip(smooth(e > max(.01, .25 * np.percentile(e, 95)), int(.35 * R)) * 2, 0, 1)
    return song * (1 - .7 * hot)[:, None] + own * keep


def score(film, song, out=None, start=None, cuts=None, bpm=None, keep=0.0, log=print):
    film, song = pair(film, song); out = Path(out) if out else film.with_name(f'{film.stem}-song.mp4'); p = probe(film); total = p['seconds']
    if out.resolve() in (film.resolve(), song.resolve()): raise PlanError('give the new film a name of its own')
    if keep and not p['sound']: raise PlanError('the film has no sound of its own to keep')
    m = measure(song); m['bpm'] = bpm or m['bpm']; B = 60 / m['bpm']; x = load(song)
    if start is not None:
        if not 0 <= start < m['last'] - 8 * B: raise PlanError(f'--from must be between 0 and {m["last"] - 8 * B:.0f}')
        m['first'] += max(0, round((start - m['first']) / B)) * B
    g = grid([(t, 1) for t in cuts] if cuts else cuts_of(film), m['bpm'], total); C, on, n = g or ([0.0], 0, 0)
    end = max(C[-1], total - 8 * B) if C[-1] < total - 12 * B else C[-1]; end = C[0] + round((end - C[0]) / B) * B     # the song closes with the last picture
    need = end + 3 * B - C[0]
    if m['last'] - m['first'] < need: x, m = longer(x, m, need)
    y = lay(x, m, C, end, total)
    if keep: o = load(film); o = np.pad(o[:len(y)], ((0, max(0, len(y) - len(o))), (0, 0))); y = duck(y / max(1e-6, np.sqrt((y ** 2).mean())) * .12, o / max(1e-6, np.sqrt((o ** 2).mean())) * .12, keep)
    out.parent.mkdir(parents=True, exist_ok=True); tmp = out.with_name(out.stem + '.part.wav'); half = out.with_name(out.stem + '.part.mp4')
    try:
        y, _ = level(y, -14.5)
        with wave.open(str(tmp), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes((y * 32767).astype('<i2').tobytes())
        r = sp.run(['ffmpeg', '-v', 'error', '-y', '-i', str(film), '-i', str(tmp), '-map', '0:v:0', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(half)], capture_output=True)
        if r.returncode: raise PlanError('the picture could not be copied to mp4: ' + r.stderr.decode(errors='ignore')[-300:])
        q = probe(half)
        if not q['sound'] or abs(q['seconds'] - total) > .2: raise PlanError('the finished file is not as long as the film')
        half.replace(out)
    finally:
        for f in (tmp, half): f.unlink(missing_ok=True)
    log(f'{out}\n  {total:.1f} s, picture copied unchanged, {m["bpm"]:g} beats a minute' + (f', {on} of {n} picture changes on the beat, first at {C[0]:.2f} s, song closes at {end:.2f} s' if n else ', no clear cut found: the song starts with the film'))
    return dict(out=out, cuts=C, end=end, on=on, found=n, m=m)
