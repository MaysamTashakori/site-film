# site-film

**Turn a running website into a finished film: desktop and phone frames, titles, pointer, camera moves and music that lands on the cuts.**

[فارسی](README.md)

![Sample film](docs/demo.gif)

The tool opens the real pages, clicks, types and scrolls, and films them frame by frame. You get `wide` (1920×1080, desktop and phone together, for talks and sites) and `tall` (1080×1920, phone frame, for reels). The sample is [Zibato Online](https://zibatoonline.ir), a Persian salon-booking platform, seen by three people: customer, stylist and salon manager. Full films: [wide](docs/zibato-wide.mp4) · [tall](docs/zibato-tall.mp4).

## Why it looks smooth

The page runs on a virtual clock. Every frame moves it by 1/30 second, so its own animations, counters and charts play evenly however slow the computer is.

## What it does

- **On the beat.** Times in a plan are beats, so cuts and clicks always land on the music.
- **Your song or its own.** It measures the song, puts the first strong beat on the first cut and the song's ending on the closing logo. Without a song it makes a quiet bed in code, with nothing to license.
- **Music for a finished film.** `score film.mp4 song.mp3` finds the cuts of any film and lays the beats on them. The picture is copied, not encoded again; `--keep 1` keeps the voice and lowers the song under it.
- **A real phone view.** The tall film is shot at phone size. It is not a crop.
- **Several people in one film.** Each scene opens with the account of one role, and the role is named above the title.
- **Careful by default.** Requests that would change data are blocked, password fields are never filled, and private parts can be blurred or hidden.
- **Right-to-left and left-to-right.** Vazirmatn is included.
- **Quick to fix.** Only a scene that changed is filmed again.

## Install

You need Python 3.10+ and [ffmpeg](https://ffmpeg.org/download.html).

```bash
git clone https://github.com/MaysamTashakori/site-film
cd site-film
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Film your own site

1. `python -m sitefilm init my-film` makes a folder with a plan.
2. Fill in the address, name, logo, colours and scenes in `film.json`. Every option is in [docs/PLAN.md](docs/PLAN.md).
3. `python -m sitefilm film my-film/film.json --every 15` is a quick trial; `still` makes a sheet of pictures.
4. When the sheet looks right, `all` makes the films.

For pages behind a sign-in, add `people` to the plan and run `python -m sitefilm session my-film/film.json --person customer`. A window opens, you sign in yourself, and the session stays in `private/`, which git ignores.

The full plan of the Zibato film, with ten scenes: [examples/zibato/film.json](examples/zibato/film.json).

![Sheet of scenes](docs/sheet.png)

## Use it as a Claude skill

Put the folder in `~/.claude/skills/site-film` and ask for a film of your site. [SKILL.md](SKILL.md) holds the method.

## Good to know

- Film a test copy with made-up data, never real customers.
- A published song needs its owner's permission. This repository contains no songs.
- The Zibato film was shot on a local copy with test salons and customers. The Zibato name and logo are not covered by the code licence.

Code: [MIT](LICENSE). Vazirmatn font: [OFL](docs/Vazirmatn-OFL.txt). Made by Maysam Tashakori.
