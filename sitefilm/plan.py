"""Read and check film.json. All times in a plan are in beats, so cuts and clicks always land on the music."""
import json, re
from pathlib import Path

FPS = 30
DEVICES = {'desktop': dict(w=1280, h=760, dpr=1.6), 'phone': dict(w=400, h=760, dpr=2.2)}
SHAPES = {'wide': (1920, 1080), 'tall': (1080, 1920)}
VERBS = ('scroll', 'click', 'type', 'slide', 'select', 'hover', 'wait')
COLORS = dict(bg='#0a1512', bg2='#17382c', accent='#ffc45c', second='#6fd3a6')


class PlanError(Exception):
    """A problem in film.json that the author can fix."""


class Plan:
    def __init__(self, path):
        self.path = Path(path).resolve(); self.dir = self.path.parent
        try: d = json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError: raise PlanError(f'no plan at {self.path}')
        except json.JSONDecodeError as e: raise PlanError(f'{self.path.name} is not valid JSON: {e}')
        self.raw = d; self.name = d.get('name', 'film'); self.base = d.get('base', '').rstrip('/')
        self.brand = d.get('brand', {}); self.colors = {**COLORS, **self.brand.get('colors', {})}
        self.dir_ = d.get('dir', 'rtl'); self.scenes = d.get('scenes', []); self.music = d.get('music') or {}; self.people = d.get('people') or {}
        self.bpm = float(self.music.get('bpm', 100)); self.intro = d.get('intro_beats', 6); self.outro = d.get('outro_beats', 8)
        self.out = self.dir / d.get('out', 'out'); self.work = self.dir / 'work'
        e = self.errors()
        if e: raise PlanError('\n'.join(e))

    def frames(self, beats): return round(beats * 60 / self.bpm * FPS)

    def file(self, name): return (self.dir / name).resolve()

    def person(self, s): return self.people.get(s.get('as'), {})

    def devices(self, s): return s.get('on', ['desktop', 'phone'])

    def errors(self):
        E = []; seen = set()
        if not re.fullmatch(r'[A-Za-z0-9._-]+', self.name): E.append('name: use Latin letters, digits, dot, dash or underscore (it becomes a file name)')
        if not re.match(r'https?://', self.base): E.append('base: the address of the site, for example http://localhost:3000')
        if not self.brand.get('name'): E.append('brand.name is missing')
        if self.dir_ not in ('rtl', 'ltr'): E.append('dir must be rtl or ltr')
        if not 40 <= self.bpm <= 220: E.append('music.bpm must be between 40 and 220')
        for k, v in self.colors.items():
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(v)): E.append(f'brand.colors.{k}: write it as #rrggbb')
        for n, f in (('brand.logo', self.brand.get('logo')), ('music.file', self.music.get('file'))):
            if f and not self.file(f).exists(): E.append(f'{n}: no file at {self.file(f)}')
        for k, v in self.people.items():
            if not re.fullmatch(r'[a-z0-9-]+', k) or not isinstance(v, dict) or not v.get('label'): E.append(f'people.{k}: use small Latin letters for the key and give it a label')
        if not self.scenes: E.append('scenes: at least one scene is needed')
        for i, s in enumerate(self.scenes):
            w = f'scene {i + 1} ({s.get("id", "no id")})'
            if not re.fullmatch(r'[a-z0-9-]+', s.get('id', '')): E.append(f'{w}: id must be small letters, digits and dashes')
            if s.get('id') in seen: E.append(f'{w}: this id is used twice')
            seen.add(s.get('id'))
            if s.get('as') and s['as'] not in self.people: E.append(f'{w}: "as": "{s["as"]}" is not in people')
            if not s.get('title'): E.append(f'{w}: title is missing')
            b = s.get('beats', 8)
            if not isinstance(b, (int, float)) or b < 3: E.append(f'{w}: beats must be a number, 3 or more'); continue
            if not self.devices(s) or set(self.devices(s)) - set(DEVICES): E.append(f'{w}: "on" can hold desktop and phone')
            for a in s.get('do', []):
                v = [k for k in VERBS if k in a]
                if len(v) != 1: E.append(f'{w}: each action needs exactly one of {", ".join(VERBS)}: {a}'); continue
                if not isinstance(a.get('at'), (int, float)) or not 0 <= a['at'] < b: E.append(f'{w}: "at" must be a beat from 0 to {b}: {a}')
                if v[0] in ('type', 'select') and 'text' not in a: E.append(f'{w}: {v[0]} needs "text": {a}')
                if v[0] == 'slide' and not 0 <= a.get('to', -1) <= 1: E.append(f'{w}: slide needs "to" from 0 to 1: {a}')
        return E


def timeline(plan):
    """Scene starts in frames. Sums are made in beats and rounded once, so the beat never drifts."""
    b = plan.intro; T = []
    for s in plan.scenes: T.append(dict(s=s, a=plan.frames(b), n=plan.frames(b + s.get('beats', 8)) - plan.frames(b))); b += s.get('beats', 8)
    return T, plan.frames(b), plan.frames(b + plan.outro)
