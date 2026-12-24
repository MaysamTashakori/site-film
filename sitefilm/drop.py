"""«صداگذاری فیلم»: for a double click, or a film and a song dropped on the launcher. No typing."""
import subprocess as sp, sys
from pathlib import Path
from tkinter import Tk, filedialog, messagebox
from .plan import PlanError
from .score import SONGS, score

NAME = 'صداگذاری فیلم'


def free(film):
    """A name that is not taken, next to the film."""
    n, out = 1, film.with_name(f'{film.stem}-song.mp4')
    while out.exists(): n += 1; out = film.with_name(f'{film.stem}-song-{n}.mp4')
    return out


def main(files, show=True):
    root = Tk(); root.withdraw(); root.attributes('-topmost', True); files = [Path(f) for f in files[:2]]
    song = next((f for f in files if f.suffix.lower() in SONGS), None); film = next((f for f in files if f != song), None)
    film = film or filedialog.askopenfilename(title='فیلم را انتخاب کنید', filetypes=[('Film', '*.mp4 *.mov *.mkv *.webm *.m4v')])
    song = song or (film and filedialog.askopenfilename(title='آهنگ را انتخاب کنید', filetypes=[('Song', ' '.join('*' + s for s in sorted(SONGS)))]))
    if not film or not song: return 1
    print('...', flush=True)
    try: out = score(film, song, free(Path(film)))['out']
    except (PlanError, OSError) as e: messagebox.showerror(NAME, f'انجام نشد.\n\n{e}'); return 1
    if show:
        messagebox.showinfo(NAME, f'فیلم آماده است:\n{out.name}')
        if sys.platform == 'win32': sp.Popen(f'explorer /select,"{out}"')
    return 0


if __name__ == '__main__': sys.stdout.reconfigure(encoding='utf-8'); sys.exit(main([f for f in sys.argv[1:] if f != '--quiet'], '--quiet' not in sys.argv))
