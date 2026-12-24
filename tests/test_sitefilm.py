import copy, functools, http.server, json, math, shutil, struct, subprocess as sp, tempfile, threading, unittest, wave
from pathlib import Path
import numpy as np
from sitefilm import camera, cut, score, sound
from sitefilm.plan import Plan, PlanError, timeline, FPS

SAMPLE = Path(__file__).parent.parent / 'examples' / 'zibato'


class Base(unittest.TestCase):
    def setUp(self): self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True); shutil.copy(SAMPLE / 'logo.svg', self.tmp); self.raw = json.loads((SAMPLE / 'film.json').read_text(encoding='utf-8'))
    def plan(self, **k): d = {**copy.deepcopy(self.raw), **k}; f = self.tmp / 'film.json'; f.write_text(json.dumps(d), encoding='utf-8'); return Plan(f)


class PlanTest(Base):
    def test_second_logo_has_ids_of_its_own(self):
        from sitefilm.cut import own_ids
        s = own_ids('<svg><defs><linearGradient id="g"/></defs><path fill="url(#g)"/><use href="#g"/></svg>')
        self.assertEqual(s, '<svg><defs><linearGradient id="g-2"/></defs><path fill="url(#g-2)"/><use href="#g-2"/></svg>')

    def test_sample_is_valid(self): p = self.plan(); self.assertEqual({p.person(s)['label'] for s in p.scenes}, {'مشتری', 'آرایشگر', 'مدیر سالن'})
    def test_starter_is_valid(self): shutil.copy(Path(camera.__file__).with_name('starter.json'), self.tmp / 's.json'); Plan(self.tmp / 's.json')
    def test_all_mistakes_are_named_at_once(self):
        s = [dict(id='A b', title='', beats=1), dict(id='x', title='t', **{'as': 'nobody'}, do=[dict(at=99, click='#a'), dict(at=1, clik='#a'), dict(at=1, slide='#a')])]
        with self.assertRaises(PlanError) as e: self.plan(base='nothing', scenes=s)
        for w in ('base', 'id must be', 'title is missing', 'beats must', '"at" must', 'exactly one of', 'slide needs', 'not in people'): self.assertIn(w, str(e.exception))
    def test_cuts_stay_on_the_beat(self):
        for bpm in (73.5, 100, 128):
            p = self.plan(music=dict(bpm=bpm)); T, end, total = timeline(p); b = p.intro
            for t in T: self.assertLess(abs(t['a'] / FPS - b * 60 / bpm), .5001 / FPS); b += t['s']['beats']
            self.assertEqual(T[-1]['a'] + T[-1]['n'], end); self.assertGreater(total, end)


class SoundTest(Base):
    def song(self, bpm, start, beats, tail=2):
        R = 22050; x = np.zeros(int((start + beats * 60 / bpm + tail) * R)); t = np.arange(int(.16 * R)) / R; k = np.sin(2 * np.pi * 90 * t) * np.exp(-14 * t) + np.random.default_rng(1).standard_normal(len(t)) * np.exp(-60 * t) * .5
        for i in range(beats): s = int((start + i * 60 / bpm) * R); x[s:s + len(k)] += k[:len(x) - s] * .5
        f = self.tmp / f's{bpm}.wav'
        with wave.open(str(f), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((np.clip(x, -1, 1) * 32000).astype('<i2').tobytes())
        return f
    def test_measures_tempo_and_beats(self):
        for bpm in (84, 100, 126):
            m = sound.measure(self.song(bpm, 3, 60)); self.assertAlmostEqual(m['bpm'], bpm, delta=.2); self.assertAlmostEqual(m['first'], 3, delta=.09); self.assertAlmostEqual(m['last'], 3 + 59 * 60 / bpm, delta=.15)
    def test_song_starts_on_the_first_cut(self):
        f = self.song(100, 3, 90); y = sound.lay(f, dict(bpm=100, first=3, last=3 + 89 * .6), [3.6, 8.4], 24, 28.8); e = np.abs(y[:, 0]); R = sound.R
        self.assertLess(e[int(2.9 * R):int(3.55 * R)].max(), .02); self.assertGreater(e[int(3.59 * R):int(3.75 * R)].max(), .2)
        for beat in range(4, 36): t = 3.6 + beat * .6; self.assertGreater(e[int((t - .01) * R):int((t + .1) * R)].max(), .1, f'no beat at {t}')     # the shortened middle keeps the grid
    def test_own_bed_is_not_silent_and_not_clipped(self):
        o = self.tmp / 'o.wav'; sound.make(self.plan(), dict(cuts=[3.6, 8.4], clicks=[5.0], end=14, total=18), o)
        with wave.open(str(o)) as w: y = np.frombuffer(w.readframes(w.getnframes()), '<i2'); self.assertAlmostEqual(w.getnframes() / w.getframerate(), 18, places=2)
        self.assertGreater(np.abs(y).max(), 6000); self.assertLess(np.abs(y).max(), 28000)


class ScoreTest(SoundTest):
    test_measures_tempo_and_beats = test_song_starts_on_the_first_cut = test_own_bed_is_not_silent_and_not_clipped = None
    def film(self, cuts, total, tone=False):
        """Plain grey pictures that change at the given seconds, and a tone from 4 to 6 seconds when asked."""
        f = self.tmp / 'film.mp4'; s = ['-f', 'lavfi', '-i', f"aevalsrc='.3*sin(2*PI*1700*t)*between(t,4,6)':d={total}"] if tone else []
        raw = b''.join(bytes([40 * (sum(k / 30 >= c - .001 for c in cuts) % 5)]) * 4096 for k in range(int(total * 30)))
        sp.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '64x64', '-r', '30', '-i', '-', *s, '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-shortest', str(f)], input=raw, check=True); return f
    def picture(self, f): return sp.run(['ffmpeg', '-v', 'error', '-i', str(f), '-map', '0:v', '-c', 'copy', '-f', 'md5', '-'], capture_output=True, check=True).stdout
    def beats(self, f, times):
        e = np.abs(sound.load(f)).max(1); R = sound.R
        for t in times: self.assertGreater(e[int((t - .06) * R):int((t + .1) * R)].max(), 3 * e[int((t + .3) * R):int((t + .4) * R)].max() + .01, f'no beat at {t}')
    def test_song_lands_on_the_cuts_of_a_finished_film(self):
        cuts = [2.3, 6.5, 10.1, 14.9, 19.1]; f = self.film(cuts, 24); r = score.score(f, self.song(100, 3, 90), log=lambda *a: 0)
        self.assertEqual((r['found'], r['on']), (5, 5)); np.testing.assert_allclose(r['cuts'], cuts, atol=.05); self.beats(r['out'], cuts); self.assertEqual(self.picture(f), self.picture(r['out'])); self.assertEqual(r['out'].name, 'film-song.mp4'); self.assertEqual(list(self.tmp.glob('*.part.*')), [])
    def test_short_song_is_repeated_on_the_beat(self):
        f = self.film([2.4, 7.2, 40.8], 45); r = score.score(self.song(100, 1, 24), f, log=lambda *a: 0); self.beats(r['out'], [2.4 + .6 * i for i in range(0, 64)])
    def test_own_sound_stays_when_asked(self):
        f = self.film([2.4, 7.2], 12, True); s = self.song(100, 1, 40); tone = lambda o: abs((sound.load(o)[int(4.5 * sound.R):int(5.5 * sound.R), 0] * np.exp(-2j * np.pi * 1700 * np.arange(sound.R) / sound.R)).mean())
        a, b = (tone(score.score(f, s, self.tmp / f'{k}.mp4', keep=k, log=lambda *a: 0)['out']) for k in (0, 1)); self.assertGreater(b, 10 * a)
    def test_song_steps_back_only_under_the_own_sound(self):
        R = sound.R; own = np.zeros((6 * R, 2)); own[2 * R:4 * R] = .1; y = score.duck(np.ones((6 * R, 2)), own, 0)[:, 0]
        self.assertAlmostEqual(y[3 * R], .3, places=2); self.assertAlmostEqual(y[R], 1, places=2); self.assertAlmostEqual(y[5 * R], 1, places=2); self.assertLess(y[2 * R], .4)
    def test_wrong_files_are_named(self):
        s = self.song(100, 1, 24); f = self.film([2.4], 6)
        for a, b, o in ((s, s, None), (f, self.tmp / 'no.mp3', None), (f, s, f)):
            with self.assertRaises(PlanError): score.score(a, b, o)


class BrowserTest(Base):
    @classmethod
    def setUpClass(cls):
        class H(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                if self.path != '/who': return super().do_GET()
                self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write((self.headers.get('Cookie') or 'nobody').encode())
            def do_POST(self): cls.posts.append(self.path); self.send_response(200); self.end_headers()
        cls.posts = []; cls.site = Path(tempfile.mkdtemp()); (cls.site / 'index.html').write_text('<body style="margin:0;height:3000px"><button id="go" style="position:absolute;top:300px;left:100px;width:200px;height:60px" onclick="fetch(\'/save\',{method:\'POST\'}).catch(()=>0);this.textContent=\'done\'">send</button><input id="n" style="position:absolute;top:420px;left:100px"><input type="password" id="pw" style="position:absolute;top:500px;left:100px"><div id="far" style="position:absolute;top:1500px">far</div>', encoding='utf-8')
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(cls.site))); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); shutil.rmtree(cls.site, True)
    def one(self, do, **k): return self.plan(base=f'http://127.0.0.1:{self.srv.server_port}', scenes=[dict(id='a', url='/', title='عنوان', accent='دوم', text='متن', beats=5, on=['desktop'], do=do)], **k)
    def test_click_is_on_time_and_writes_are_blocked(self):
        p = self.one([dict(at=2, click='#go'), dict(at=4, scroll='#far', over=1)]); camera.film(p, every=30, log=lambda *a, **k: 0); j = json.loads((p.work / 'desktop/a/take.json').read_text())
        self.assertEqual(j['clicks'], [36]); self.assertEqual(j['blocked'], ['POST /save']); self.assertEqual(self.posts, []); self.assertAlmostEqual(j['cur'][36][0], 200, delta=2); self.assertAlmostEqual(j['cur'][36][1], 330, delta=2)
        self.assertEqual(camera.film(p, every=30, log=lambda *a, **k: 0), [])     # nothing changed, nothing filmed again
        for shape in ('wide', 'tall'): f, bad = cut.stills(p, shape); self.assertTrue(f.exists()); self.assertEqual(bad, [])
        with camera.sync_playwright() as w:     # the stage must not slide while the film runs
            f, _ = cut.build(p, 'wide'); b, q, bad = cut.page(w, f, 'wide'); X = []
            for i in (60, 280, 420): q.evaluate('f=>render(f)', i); X.append(q.evaluate("(()=>{const r=document.querySelector('.tint').getBoundingClientRect();return [r.x,r.y,scrollX,scrollY]})()"))
            try: b.close()
            except Exception: pass
        self.assertEqual(X, [[0, 0, 0, 0]] * 3); self.assertEqual(bad, [])
    def test_each_person_has_a_session_of_their_own(self):
        P = {k: dict(label=k, session=f'private/{k}.json') for k in ('ann', 'bob')}; (self.tmp / 'private').mkdir()
        S = [dict(id=k, url='/who', title=k, beats=3, on=['desktop'], do=[], **{'as': k}) for k in P]; p = self.plan(base=f'http://localhost:{self.srv.server_port}', scenes=S, people=P)
        with self.assertRaisesRegex(PlanError, 'sitefilm session'): camera.film(p, every=60, log=lambda *a, **k: 0)
        for k in P: (self.tmp / f'private/{k}.json').write_text(json.dumps(dict(cookies=[dict(name='me', value=k, domain='localhost', path='/', expires=-1, httpOnly=True, secure=False, sameSite='Lax')], origins=[])))
        with camera.sync_playwright() as w:
            b = camera.launch(w); T = []
            for s in p.scenes: t = camera.Take(p, b, s, 'desktop'); t.open(); T.append(t.q.inner_text('body'))
            try: b.close()
            except Exception: pass
        self.assertEqual(T, ['me=ann', 'me=bob'])
    def test_missing_target_and_password_stop_the_film(self):
        for do, w in (([dict(at=2, click='#nothing')], 'nothing visible'), ([dict(at=2, type='#pw', text='x')], 'password')):
            with self.assertRaisesRegex(PlanError, w): camera.film(self.one(do), every=30, log=lambda *a, **k: 0)


if __name__ == '__main__': unittest.main()
