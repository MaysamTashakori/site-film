"""site-film: film a running website on desktop and phone.

  python -m sitefilm init  my-film                 a new folder with a plan to fill in
  python -m sitefilm check film.json               read the plan and say what is wrong
  python -m sitefilm beat  song.mp3                beats a minute, first and last strong beat
  python -m sitefilm session film.json --person NAME  sign in once in a window and keep the session for the film
  python -m sitefilm film  film.json [--every 15]  film the pages (unchanged scenes are kept)
  python -m sitefilm still film.json               a sheet of pictures, to look at before rendering
  python -m sitefilm cut   film.json [--shape wide|tall] [--jobs 2]   render the film with sound
  python -m sitefilm all   film.json               film, sheet and cut
  python -m sitefilm score film.mp4 song.mp3 [--out new.mp4] [--from 30] [--keep 1] [--cuts 3.6,8.4]
                                                   put a song on a finished film, on its cuts"""
import argparse, json, shutil, subprocess as sp, sys
from pathlib import Path
from .plan import Plan, PlanError, SHAPES, timeline, FPS


def join(plan, shape, jobs, log=print):
    from . import cut, sound
    kid = [sp.Popen([sys.executable, '-m', 'sitefilm', '_part', str(plan.path), '--shape', shape, '--part', str(k), '--jobs', str(jobs)]) for k in range(jobs)]
    if any([k.wait() for k in kid]): raise PlanError('render failed')
    _, j = cut.build(plan, shape); w = plan.work / f'{plan.name}-{shape}.wav'; lu, want = sound.make(plan, j, w); lst = plan.work / f'{plan.name}-{shape}.txt'
    lst.write_text(''.join(f"file '{plan.name}-{shape}-{k}.mp4'\n" for k in range(jobs))); plan.out.mkdir(parents=True, exist_ok=True); o = plan.out / f'{plan.name}-{shape}.mp4'
    sp.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(w), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(o)], check=True)
    r = json.loads(sp.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height', '-of', 'json', str(o)], capture_output=True, check=True).stdout); v = next(s for s in r['streams'] if s['codec_type'] == 'video')
    if (v['width'], v['height']) != SHAPES[shape] or len(r['streams']) != 2 or abs(float(r['format']['duration']) - j['total']) > .2: raise PlanError(f'the finished file is not as planned: {r}')
    log(f'{o}  {v["width"]}x{v["height"]}  {float(r["format"]["duration"]):.1f} s  {o.stat().st_size / 1e6:.1f} MB  sound {want} LUFS')


def main(argv=None):
    a = argparse.ArgumentParser(prog='sitefilm', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('do', choices=['init', 'check', 'beat', 'session', 'film', 'still', 'cut', 'all', 'score', '_part']); a.add_argument('target'); a.add_argument('song', nargs='?')
    a.add_argument('--shape', choices=list(SHAPES)); a.add_argument('--jobs', type=int, default=2); a.add_argument('--part', type=int, default=0); a.add_argument('--every', type=int, default=1); a.add_argument('--scene', action='append', default=[]); a.add_argument('--device', choices=['desktop', 'phone']); a.add_argument('--force', action='store_true'); a.add_argument('--at'); a.add_argument('--person'); a.add_argument('--out')
    a.add_argument('--from', type=float, dest='start', help='second of the song to start from'); a.add_argument('--keep', type=float, default=0, help='how much of the own sound of the film stays, 0 to 1'); a.add_argument('--cuts', help='seconds of the cuts, if the measured ones are wrong'); a.add_argument('--bpm', type=float)
    o = a.parse_args(argv)
    try:
        if o.do == 'init':
            d = Path(o.target)
            if (d / 'film.json').exists(): raise PlanError(f'{d / "film.json"} is already there')
            d.mkdir(parents=True, exist_ok=True); shutil.copy(Path(__file__).with_name('starter.json'), d / 'film.json'); (d / '.gitignore').write_text('work/\nout/\nprivate/\n'); print('fill in', d / 'film.json'); return 0
        if o.do == 'beat':
            from .sound import measure
            m = measure(o.target); print(json.dumps(m)); print(f'one beat = {60 / m["bpm"]:.3f} s. In film.json: "music": {{"file": "...", "bpm": {m["bpm"]}}}'); return 0
        for x in ('ffmpeg', 'ffprobe'):
            if not shutil.which(x): raise PlanError(f'{x} is not installed')
        if o.do == 'score':
            from .score import score
            if not o.song: raise PlanError('score needs a film and a song')
            score(o.target, o.song, o.out, o.start, [float(x) for x in o.cuts.split(',')] if o.cuts else None, o.bpm, o.keep); return 0
        p = Plan(o.target); shapes = [o.shape] if o.shape else list(SHAPES)
        if o.do == 'session':
            from .camera import sign_in
            sign_in(p, o.person, o.device or 'desktop'); return 0
        if o.do == '_part':
            from .cut import picture
            picture(p, o.shape, o.part, o.jobs); return 0
        T, end, total = timeline(p); print(f'{p.name}: {len(p.scenes)} scenes, {total / FPS:.1f} s, {p.bpm:g} beats a minute')
        if o.do in ('film', 'all'):
            from .camera import film
            film(p, o.scene, o.device, o.every, o.force)
        if o.do in ('still', 'all'):
            from .cut import stills
            for s in shapes:
                f, bad = stills(p, s, [float(x) for x in o.at.split(',')] if o.at else None, o.out if o.shape else None); print('sheet', f, *(['  ! ' + b for b in bad] or ['  all words fit']), sep='\n' if bad else ' ')
        if o.do in ('cut', 'all'):
            for s in shapes: join(p, s, max(1, o.jobs))
        return 0
    except PlanError as e: print(e, file=sys.stderr); return 1


if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8')
    sys.exit(main())
