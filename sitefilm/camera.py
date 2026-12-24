"""Film the real pages frame by frame. The page runs on a virtual clock: each frame moves it 1/30 s, so its own
animations come out smooth on any computer. Requests that would change data are blocked unless the plan allows them."""
import hashlib, json, sys, time
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, Error
from .plan import DEVICES, FPS, PlanError

TAIL = 18    # extra frames filmed after a scene, for the change to the next one
LEAD = 1.4   # beats the pointer needs to reach its target
STEP = """()=>{for(const a of document.getAnimations()){if(!a.__h){try{a.pause()}catch(e){}a.__h=1}
 const e=a.effect&&a.effect.getComputedTiming().endTime,t=(a.currentTime||0)+1000/30;try{if(isFinite(e)&&t>=e)a.finish();else a.currentTime=t}catch(e){}}}"""
VALUE = """(e,v)=>{const p=e instanceof HTMLSelectElement?HTMLSelectElement:HTMLInputElement;Object.getOwnPropertyDescriptor(p.prototype,'value').set.call(e,v);
 e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}"""
RANGE = "e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height,+(e.min||0),+(e.max||100),+e.value,getComputedStyle(e).direction,+(e.step||1)||1]}"


def ease(u): return 0 if u <= 0 else 1 if u >= 1 else u * u * u * (u * (6 * u - 15) + 10)


def launch(p, **k):
    for ch in (None, 'chrome', 'msedge'):
        try: return p.chromium.launch(channel=ch, **k) if ch else p.chromium.launch(**k)
        except Error as e: err = e
    raise PlanError('no browser found. Run: python -m playwright install chromium\n' + str(err).split('\n')[0])


def stamp(plan, s, dev):
    d = plan.raw; keep = {k: d.get(k) for k in ('base', 'storage', 'cookies', 'hide', 'blur', 'css', 'allow', 'clock', 'locale', 'timezone')}
    keep['person'] = {k: v for k, v in plan.person(s).items() if k != 'label'}
    return hashlib.sha1(json.dumps([keep, s, dev, DEVICES[dev], plan.bpm, 1], sort_keys=True).encode()).hexdigest()


class Take:
    """One scene on one device."""
    def __init__(self, plan, browser, s, dev):
        self.plan, self.s, self.dev, d = plan, s, dev, DEVICES[dev]; r = plan.raw; self.w, self.h = d['w'], d['h']; self.blocked = []
        who = plan.person(s); state = plan.file(who['session']) if who.get('session') else None
        if state and not state.exists(): self.fail(f'no session file {state}. Make it with: python -m sitefilm session {plan.path.name} --person {s["as"]}')
        self.ctx = browser.new_context(storage_state=str(state) if state else None, viewport=dict(width=d['w'], height=d['h']), device_scale_factor=d['dpr'], locale=r.get('locale', 'fa-IR' if plan.dir_ == 'rtl' else 'en-US'),
                                       timezone_id=r.get('timezone', 'Asia/Tehran' if plan.dir_ == 'rtl' else 'UTC'), service_workers='block', reduced_motion='no-preference', color_scheme=r.get('theme', 'no-preference'))
        store = {**r.get('storage', {}), **who.get('storage', {})}
        if store: self.ctx.add_init_script('for(const [k,v] of Object.entries(' + json.dumps(store, ensure_ascii=False) + '))if(localStorage.getItem(k)===null)localStorage.setItem(k,typeof v=="string"?v:JSON.stringify(v))')
        if r.get('cookies'): self.ctx.add_cookies([dict(url=plan.base, **c) if 'url' not in c and 'domain' not in c else c for c in r['cookies']])
        allow = r.get('allow', [])
        def gate(route):
            q = route.request
            if q.method in ('GET', 'HEAD', 'OPTIONS') or any(urlparse(q.url).path.startswith(a) for a in allow): return route.continue_()
            self.blocked.append(f'{q.method} {urlparse(q.url).path}'); route.abort()
        self.ctx.route('**/*', gate); self.q = self.ctx.new_page(); self.q.set_default_timeout(20000)

    def fail(self, msg): raise PlanError(f'scene {self.s["id"]} on {self.dev}: {msg}')

    def open(self):
        q, s, r = self.q, self.s, self.plan.raw; q.clock.install(**({'time': r['clock']} if r.get('clock') else {}))
        res = q.goto(self.plan.base + s.get('url', '/'), wait_until='load')
        if res and res.status >= 400: self.fail(f'the page answered {res.status}')
        try: q.wait_for_load_state('networkidle', timeout=6000)
        except Error: pass
        if s.get('ready'): self.find(s['ready'])
        css = 'html{scroll-behavior:auto!important}::-webkit-scrollbar{display:none}' + r.get('css', '') + s.get('css', '')
        if r.get('hide'): css += ','.join(r['hide']) + '{visibility:hidden!important}'
        if r.get('blur'): css += ','.join(r['blur']) + '{filter:blur(9px)!important}'
        q.add_style_tag(content=css); q.evaluate('document.fonts.ready')
        for y in range(0, min(q.evaluate('document.documentElement.scrollHeight'), 9000), 500): q.evaluate(f'scrollTo(0,{y})'); q.wait_for_timeout(60)   # wake the lazy parts
        q.evaluate('scrollTo(0,0)'); q.wait_for_timeout(500)

    def find(self, sel):
        l = self.q.locator(sel + ' >> visible=true').first
        try: l.wait_for(state='visible', timeout=8000)
        except Error: self.fail(f'nothing visible matches "{sel}"')
        return l

    def shoot(self, folder, every=1):
        q, plan, s = self.q, self.plan, self.s; F = plan.frames; self.open(); n = F(s.get('beats', 8)) + TAIL; folder.mkdir(parents=True, exist_ok=True)
        for f in folder.glob('*.jpg'): f.unlink()
        A = [dict(a, f=F(a['at']), verb=next(k for k in ('scroll', 'click', 'type', 'slide', 'select', 'hover', 'wait') if k in a)) for a in s.get('do', []) if a.get('only', self.dev) == self.dev]; A.sort(key=lambda a: a['f'])
        y = 0.0; pos = None; cur = []; mark = []; scroll = None; first = A[0] if A else None
        if first and first['verb'] == 'scroll' and first['f'] == 0 and first.get('over') == 0: y = self.goal(first); q.evaluate('y=>scrollTo(0,y)', y); A = A[1:]; q.wait_for_timeout(500)
        q.clock.pause_at(q.evaluate('Date.now()') / 1000 + 1.5)   # seconds, not milliseconds
        lead = max(1, F(LEAD)); start = None
        for i in range(n):
            press = 0
            for a in A:
                k = i - a['f']; v = a['verb']; over = max(1, F(a.get('over', 2)))
                if v == 'scroll':
                    if k == 0: scroll = (y, self.goal(a), a['f'], over)
                    continue
                if v == 'wait': continue
                if k < -lead or (v not in ('slide', 'type') and k > lead): continue
                if k == -lead: a['l'] = self.find(a[v]); start = pos or (self.w * .5, self.h * .9)
                if k < 0:
                    x1, y1 = self.point(a); u = ease((k + lead) / lead); pos = (start[0] + (x1 - start[0]) * u, start[1] + (y1 - start[1]) * u); continue
                if 'l' not in a: a['l'] = self.find(a[v]); pos = self.point(a)
                if k == 0:
                    pos = self.point(a); mark.append(i)
                    if v == 'click': q.mouse.move(*pos); q.mouse.click(*pos)
                    elif v == 'hover': q.mouse.move(*pos)
                    elif v == 'type':
                        if a['l'].get_attribute('type') == 'password': self.fail('password fields are never filled')
                        q.mouse.click(*pos)
                    elif v == 'select': a['l'].select_option(label=a['text'])
                    elif v == 'slide': a['r'] = a['l'].evaluate(RANGE)
                    if v in ('click', 'select'): q.wait_for_timeout(a.get('settle', 700))   # real time for the service to answer; the film does not see it
                press = max(press, 1 if 0 <= k < 5 or (v == 'slide' and k <= over) else 0)
                if v == 'type' and k >= 3 and k % 3 == 0:
                    m = min(len(a['text']), k // 3)
                    if a['l'].input_value() != a['text'][:m]: a['l'].fill(a['text'][:m])
                if v == 'slide' and k <= over:
                    r = a['r']; to = r[4] + (r[5] - r[4]) * a['to']; x = r[6] + (to - r[6]) * ease(k / over); x = r[4] + round((x - r[4]) / r[8]) * r[8]; a['l'].evaluate(VALUE, str(int(x) if x == int(x) else round(x, 4)))
                    if k % 6 == 0: q.wait_for_timeout(a.get('settle', 60))
                    u = (x - r[4]) / ((r[5] - r[4]) or 1); u = 1 - u if r[7] == 'rtl' else u; b = a['l'].bounding_box(); pos = (b['x'] + 9 + u * (b['width'] - 18), b['y'] + b['height'] / 2)
            if scroll: y = scroll[0] + (scroll[1] - scroll[0]) * ease((i - scroll[2]) / scroll[3]); q.evaluate('y=>scrollTo(0,y)', y)
            cur.append([round(pos[0], 1), round(pos[1], 1), press] if pos else None); q.clock.run_for(33 + (i % 3 == 0)); q.evaluate(STEP)
            if i % every == 0: q.screenshot(path=str(folder / f'{i:04d}.jpg'), type='jpeg', quality=90, animations='allow')
        return dict(n=n, w=self.w, h=self.h, cur=cur, clicks=mark, every=every, blocked=sorted(set(self.blocked)), stamp=stamp(plan, s, self.dev))

    def point(self, a):
        b = a['l'].bounding_box()
        if not b: self.fail(f'"{a[a["verb"]]}" went away while filming')
        x, y = b['x'] + b['width'] * (.5 if a['verb'] != 'type' else (.85 if self.plan.dir_ == 'rtl' else .15)), b['y'] + b['height'] / 2
        if a['verb'] == 'slide':
            r = a['l'].evaluate(RANGE); u = (r[6] - r[4]) / ((r[5] - r[4]) or 1); x = b['x'] + 9 + (1 - u if r[7] == 'rtl' else u) * (b['width'] - 18)
        elif not (0 <= y <= self.h) and a['f'] is not None and getattr(self, '_warn', None) != a[a['verb']]:
            self._warn = a[a['verb']]
        return x, y

    def goal(self, a):
        t = a['scroll']; q = self.q; top = q.evaluate('document.documentElement.scrollHeight-innerHeight')
        if isinstance(t, (int, float)): y = t
        else: y = q.evaluate('scrollY') + self.find_any(t).bounding_box()['y'] - a.get('offset', 90)
        return max(0, min(top, y))

    def find_any(self, sel):
        l = self.q.locator(sel).first
        try: l.wait_for(state='visible', timeout=8000)
        except Error: self.fail(f'nothing visible matches "{sel}"')
        return l


def sign_in(plan, name, device='desktop', log=print):
    """Open a window, let the person sign in, and keep the session in the file named in the plan. The tool never sees the password."""
    who = plan.people.get(name)
    if not who or not who.get('session'): raise PlanError(f'people.{name}.session: write the file to keep the session in, for example "private/{name}.json"')
    f = plan.file(who['session']); f.parent.mkdir(parents=True, exist_ok=True); d = DEVICES[device]
    with sync_playwright() as p:
        b = launch(p, headless=False); c = b.new_context(viewport=dict(width=d['w'], height=d['h'])); q = c.new_page(); q.goto(plan.base + who.get('start', '/')); log('sign in in the window, then press Enter here'); input()
        c.storage_state(path=str(f)); b.close()
    log(f'session kept in {f}. It opens the account: do not share it or commit it')


def attempt(plan, s, dev, folder, every):
    """A browser of its own for each scene, so a crash costs one scene and nothing else."""
    with sync_playwright() as p:
        b = launch(p)
        try: return Take(plan, b, s, dev).shoot(folder, every)
        finally:
            try: b.close()
            except Exception: pass


def film(plan, only=(), device=None, every=1, force=False, log=print):
    """Film every scene; one that has not changed since the last run is kept."""
    done = []
    for s in plan.scenes:
        for dev in plan.devices(s):
            if (only and s['id'] not in only) or (device and dev != device): continue
            d = plan.work / dev / s['id']; m = d / 'take.json'
            if m.exists() and not force:
                j = json.loads(m.read_text(encoding='utf-8'))
                if j['stamp'] == stamp(plan, s, dev) and j['every'] <= every: log(f'{s["id"]:<14} {dev:<8} kept'); continue
            t = time.time(); m.unlink(missing_ok=True)
            for go in range(1, 4):
                try: j = attempt(plan, s, dev, d, every); break
                except PlanError: raise
                except Exception as e:      # the browser crashed: a busy computer, not a wrong plan
                    if go == 3: raise PlanError(f'scene {s["id"]} on {dev}: {str(e).splitlines()[0]}')
                    log('  again:', str(e).splitlines()[0][:140]); time.sleep(2)
            m.write_text(json.dumps(j), encoding='utf-8')
            done.append((s['id'], dev)); log(f'{s["id"]:<14} {dev:<8} {j["n"]} frames, {time.time() - t:.0f} s' + (f'   blocked: {", ".join(j["blocked"][:4])}' if j['blocked'] else '')); sys.stdout.flush()
    return done
