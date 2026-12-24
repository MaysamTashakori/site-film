"""Sound of the film: a song of your own laid on the cuts, or a quiet bed made here from sine waves and noise (no licence needed)."""
import re, subprocess as sp, wave
import numpy as np
from .plan import PlanError

R = 48000


def load(path, rate=R, ch=2):
    r = sp.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', str(ch), '-ar', str(rate), '-'], capture_output=True)
    if r.returncode or not r.stdout: raise PlanError(f'cannot read the song {path}')
    return np.frombuffer(r.stdout, np.float32).reshape(-1, ch)


def measure(path):
    """Beats a minute, first strong beat, last strong beat and length of a song."""
    sr, hop, win = 22050, 256, 1024; x = load(path, sr, 1)[:, 0]; n = (len(x) - win) // hop
    if n < 400: raise PlanError('the song is shorter than five seconds')
    w = np.hanning(win); M = np.empty((n, win // 2 + 1), np.float32)
    for i in range(0, n, 2000): j = np.arange(i, min(i + 2000, n)); M[j] = np.log1p(100 * np.abs(np.fft.rfft(x[j[:, None] * hop + np.arange(win)] * w, axis=1)))
    on = np.r_[0, np.maximum(0, np.diff(M, axis=0)).sum(1)]; on = np.maximum(0, on - np.convolve(on, np.ones(87) / 87, 'same')); fr = sr / hop
    size = 1 << (2 * n - 1).bit_length(); ac = np.fft.irfft(np.abs(np.fft.rfft(on - on.mean(), size)) ** 2)[:n]; ac /= ac[0]; lag = np.arange(n)
    def score(b): L = 60 * fr / b; return sum(np.interp(L * k, lag, ac) for k in (1, 2, 4, 8) if L * k < n) * np.exp(-.5 * (np.log2(b / 105) / .9) ** 2)
    bpm = max(np.arange(60, 181, .5), key=score); bpm = max(np.arange(bpm - .5, bpm + .51, .05), key=lambda b: sum(np.interp(60 * fr / b * k, lag, ac) for k in (4, 8, 16, 32) if 60 * fr / b * k < n))
    if abs(bpm - round(bpm)) < .16: bpm = round(bpm)
    B = 60 / bpm * fr; t = np.arange(n); phase = max(np.arange(0, B, .5), key=lambda p: np.interp(np.arange(p, n - 1, B), t, on).sum())
    G = np.arange(phase, n - 1, B); lev = np.array([np.sqrt(np.mean(x[int(g * hop):int((g + B) * hop)] ** 2)) for g in G]); hot = np.where(lev > .6 * np.percentile(lev, 75))[0]; off = win / 2 / sr
    return dict(bpm=round(float(bpm), 2), first=round(float(G[hot[0]] / fr + off), 2), last=round(float(G[hot[-1]] / fr + off), 2), seconds=round(len(x) / sr, 1))


def lay(song, m, cuts, end, total):
    """Put the first strong beat on the first cut and the song's own ending on the closing logo; the middle is shortened by whole beats."""
    x = song if isinstance(song, np.ndarray) else load(song); B = 60 / m['bpm']; T = np.arange(int(total * R)) / R; a = m['first'] - cuts[0]; z = m['last'] + B - (end + 4 * B)
    def take(o): i = ((T + o) * R).astype(int); y = x[np.clip(i, 0, len(x) - 1)]; y[(i < 0) | (i >= len(x))] = 0; return y
    y = take(a); k = round((z - a) / B)
    if k > 0:                                               # longer than the film: jump k beats ahead, where both sides sound most alike
        c0 = cuts[0]; N = int((end - c0) / B); best = None; seg = int(B * R)
        for j in range(max(1, N // 4), max(2, N - 2)):
            p, q = int((c0 + j * B + a) * R), int((c0 + (j + k) * B + a) * R)
            if q + seg > len(x): break
            f = lambda s: np.log1p(np.abs(np.fft.rfft(x[s:s + seg].mean(1), 1 << 15))[:4000].reshape(-1, 20).mean(1)); d = float(np.abs(f(p) - f(q)).mean())
            if best is None or d < best[0]: best = (d, j)
        if best: c = c0 + best[1] * B - .012; u = np.clip((T - c) / .03 + .5, 0, 1)[:, None]; y = y * np.cos(u * np.pi / 2) + take(a + k * B) * np.sin(u * np.pi / 2)
    elif k < 0: y = y * np.clip((m['last'] - a - T) / (4 * B), 0, 1)[:, None] if m['last'] - a < total else y   # shorter: fades where it ends
    return y * np.minimum(1, T / .8)[:, None] * np.clip((total - T) / .9, 0, 1)[:, None]


def bed(bpm, cuts, end, total, clicks):
    N = int(total * R); L = np.zeros((N + R * 6, 2)); rng = np.random.default_rng(7); beat = 60 / bpm; hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    def add(t, x, pan=0.0, g=1.0):
        i = int(t * R)
        if 0 <= i < N: k = min(len(x), len(L) - i); L[i:i + k, 0] += x[:k] * g * np.cos((pan + 1) * np.pi / 4); L[i:i + k, 1] += x[:k] * g * np.sin((pan + 1) * np.pi / 4)
    def pad(m, d):
        t = np.arange(int(d * R)) / R; e = np.minimum(1, t / 1.3) * np.minimum(1, (d - t) / 1.9); return sum(np.sin(2 * np.pi * hz(m) * k * (1 + dt) * t + p) / k ** 1.9 for k in (1, 2, 3) for dt, p in ((-.0016, 0), (.0017, 1.3))) * np.sin(e * np.pi / 2) ** 2
    def pluck(m): t = np.arange(int(1.6 * R)) / R; return (np.sin(2 * np.pi * hz(m) * t) + .32 * np.sin(4 * np.pi * hz(m) * t) * np.exp(-6 * t)) * np.exp(-3.1 * t) * np.minimum(1, t / .004)
    t = np.arange(int(.4 * R)) / R; kick = np.sin(2 * np.pi * (46 * t + 38 * (1 - np.exp(-28 * t)) / 28)) * np.exp(-9 * t); t = np.arange(int(.05 * R)) / R; tick = (np.sin(2 * np.pi * 2300 * t) * .5 + rng.standard_normal(len(t)) * .35) * np.exp(-130 * t)
    n = int(.75 * R); w = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / R); w = np.fft.irfft(w * np.exp(-((np.log(f + 1) - np.log(1100)) / .7) ** 2), n); w = w / np.abs(w).max() * np.sin(np.linspace(0, np.pi, n)) ** 2.4
    CH = [(0, 7, 12, 16), (-3, 4, 9, 16), (-7, 5, 9, 12), (-5, 2, 11, 14)]; b = 0; off = cuts[0] % (4 * beat)
    while off + (b - 1) * 4 * beat < total:
        s = off + (b - 1) * 4 * beat; c = CH[b // 2 % 4]
        if b % 2 == 0:
            for j, k in enumerate(c): add(max(0, s), pad(57 + k - 12 * (j == 0), 8 * beat + 1.9), (-.5, .4, -.2, .5)[j], .05)
        if cuts[0] - .1 < s < end:
            for j, k in enumerate((0, 2, 1, 3, 2, 1, 3, 2)): add(s + j / 2 * beat, pluck(69 + c[k]), (-.45, .45)[j % 2], .06 * (1, .6)[j % 2])
            for j in range(4): add(s + j * beat, kick, 0, .15 if j % 2 == 0 else .08)
        b += 1
    for t in cuts + [end]: add(t - .3, w, 0, .075)
    for t in clicks: add(t, tick, 0, .16)
    T = np.arange(N) / R; return L[:N] * (np.minimum(1, T / .5) * np.clip((total - T) / 1.6, 0, 1))[:, None]


def level(y, want):
    """The same loudness for every film, with a soft ceiling; returns the sound and the loudness it had."""
    s = sp.run(['ffmpeg', '-hide_banner', '-y', '-f', 'f32le', '-ar', str(R), '-ac', '2', '-i', '-', '-af', 'ebur128', '-f', 'null', '-'], input=y.astype(np.float32).tobytes(), capture_output=True).stderr.decode(errors='ignore'); lu = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', s)[-1])
    y = np.clip(y * 10 ** ((want - lu) / 20), -4, 4); return np.where(np.abs(y) > .7, np.sign(y) * (.7 + .14 * np.tanh((np.abs(y) - .7) / .14)), y), lu


def make(plan, j, out):
    """Write the sound file at a level that phones and Instagram play evenly."""
    f = plan.music.get('file')
    if f: m = measure(plan.file(f)); m.update({k: plan.music[k] for k in ('bpm', 'first', 'last') if k in plan.music}); y = lay(plan.file(f), m, j['cuts'], j['end'], j['total'])
    else: y = bed(plan.bpm, j['cuts'], j['end'], j['total'], j['clicks'])
    want = -14.5 if f else -16; y, lu = level(y, want)
    with wave.open(str(out), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes((y * 32767).astype('<i2').tobytes())
    return lu, want
