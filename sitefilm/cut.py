"""Put the filmed scenes, the brand and the titles together and make the picture of the film."""
import base64, io, json, mimetypes, re, subprocess as sp
from pathlib import Path
from playwright.sync_api import sync_playwright
from .camera import launch
from .plan import FPS, SHAPES, PlanError, timeline

HERE = Path(__file__).parent


def uri(p): return f'data:{mimetypes.guess_type(str(p))[0] or "font/woff2"};base64,' + base64.b64encode(Path(p).read_bytes()).decode()


def own_ids(svg):
    """A second copy of the logo needs ids of its own: a gradient inside a hidden copy paints nothing."""
    for i in set(re.findall(r'\bid="([^"]+)"', svg)):
        svg = svg.replace(f'id="{i}"', f'id="{i}-2"').replace(f'url(#{i})', f'url(#{i}-2)').replace(f'href="#{i}"', f'href="#{i}-2"')
    return svg


def logo(plan):
    f = plan.brand.get('logo')
    if not f: return ''
    f = plan.file(f)
    if f.suffix.lower() == '.svg':
        s = re.sub(r'^.*?(<svg)', r'\1', f.read_text(encoding='utf-8'), flags=re.S)
        return re.sub(r'<script.*?</script>', '', s, flags=re.S | re.I)
    return f'<img src="{uri(f)}">'


def takes(plan, s, shape):
    """Which devices a scene shows: the wide film shows both, the upright one prefers the phone."""
    D = plan.devices(s); D = (['phone'] if 'phone' in D else D) if shape == 'tall' else D; out = {}
    for d in D:
        f = plan.work / d / s['id']; m = f / 'take.json'
        if not m.exists(): raise PlanError(f'scene {s["id"]} is not filmed on {d} yet: run "film" first')
        j = json.loads(m.read_text(encoding='utf-8')); out[d] = dict(dir=f.as_uri(), n=j['n'], w=j['w'], h=j['h'], cur=j['cur'], every=j['every'], clicks=j['clicks'])
    return out


def build(plan, shape):
    T, end, total = timeline(plan); S = []
    for t in T:
        s = t['s']; S.append(dict(id=s['id'], a=t['a'], n=t['n'], title=s['title'], accent=s.get('accent', ''), who=plan.person(s).get('label', ''), text=s.get('text', ''), zoom=s.get('zoom'), photo=uri(plan.file(s['photo'])) if s.get('photo') else '', dev=takes(plan, s, shape)))
    b = plan.brand; data = dict(sc=S, end=end, total=total, wide=shape == 'wide', rtl=plan.dir_ == 'rtl', beat=60 / plan.bpm * FPS, name=b['name'], latin=b.get('latin', ''), slogan=b.get('slogan', ''), last=b.get('last', ''), host=b.get('address', ''))
    h = (HERE / 'film.html').read_text(encoding='utf-8'); font = plan.file(b['font']) if b.get('font') else HERE / 'Vazirmatn-Variable.woff2'
    for k, v in dict(FONT=uri(font), LOGO=logo(plan), LOGO2=own_ids(logo(plan)), SHAPE=shape, DIR=plan.dir_, VARS=';'.join(f'--{k}:{v}' for k, v in plan.colors.items()), DATA=json.dumps(data, ensure_ascii=False).replace('</', '<\\/')).items(): h = h.replace(f'/*{k}*/', v)
    plan.work.mkdir(parents=True, exist_ok=True); f = plan.work / f'{plan.name}-{shape}.html'; f.write_text(h, encoding='utf-8')
    main = [next(iter(x['dev'].values())) for x in S]
    return f, dict(total=total / FPS, end=end / FPS, cuts=[x['a'] / FPS for x in S], clicks=[round((x['a'] + i) / FPS, 3) for x, m in zip(S, main) for i in m['clicks'] if i < x['n']])


def page(p, f, shape):
    w, h = SHAPES[shape]; b = launch(p, args=['--allow-file-access-from-files']); q = b.new_page(viewport=dict(width=w, height=h)); bad = []
    q.on('pageerror', lambda e: bad.append(str(e))); q.goto(f.as_uri()); q.evaluate('document.fonts.ready'); return b, q, bad


def stills(plan, shape, seconds=None, out=None):
    """A sheet of pictures: by default the middle of every scene, with both ends."""
    from PIL import Image
    f, j = build(plan, shape); N = j['cuts'] + [j['end']]; T = seconds or [j['cuts'][0] * .7] + [a + (b - a) * .62 for a, b in zip(N, N[1:])] + [j['total'] - 1]
    with sync_playwright() as p:
        b, q, bad = page(p, f, shape); I = []; k = .33 if shape == 'wide' else .3
        for t in T: q.evaluate('f=>render(f)', int(t * FPS)); I.append(Image.open(io.BytesIO(q.screenshot())).convert('RGB'))
        cut = q.evaluate('fits()'); b.close()
    I = [x.resize((int(x.width * k), int(x.height * k)), Image.LANCZOS) for x in I]; c = 3 if shape == 'wide' else 5
    o = Image.new('RGB', (c * (I[0].width + 6), -(-len(I) // c) * (I[0].height + 6)), '#777')
    for n, x in enumerate(I): o.paste(x, (n % c * (x.width + 6), n // c * (x.height + 6)))
    out = Path(out) if out else plan.work / f'{plan.name}-{shape}.png'; o.save(out)
    if bad: raise PlanError('page error: ' + bad[0])
    return out, cut


def picture(plan, shape, part=0, parts=1, log=print):
    """Render one part. Parts start at whole key frames, so they join without encoding again."""
    f, j = build(plan, shape); total = round(j['total'] * FPS); cut = lambda k: total if k == parts else total * k // parts // 30 * 30; o = plan.work / f'{plan.name}-{shape}-{part}.mp4'
    with sync_playwright() as p:
        b, q, bad = page(p, f, shape)
        ff = sp.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-g', '30', '-color_range', 'tv', '-vf', 'scale=out_range=tv', str(o)], stdin=sp.PIPE)
        for i in range(cut(part), cut(part + 1)):
            q.evaluate('f=>render(f)', i); ff.stdin.write(q.screenshot(type='jpeg', quality=95))
            if i % 300 == 0: log(f'{shape} {i}/{total}', flush=True)
        ff.stdin.close(); rc = ff.wait(); b.close()
    if rc or bad: raise PlanError('render failed: ' + (bad[0] if bad else 'ffmpeg'))
    return o
