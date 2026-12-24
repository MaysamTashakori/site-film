---
name: site-film
description: «فیلم سایت», professional films of a running website or panel. The real pages are filmed frame by frame on desktop and phone (clicks, typing, sliders, charts, scroll) and cut with logo, titles, pointer, camera and music on the beat into 1920×1080 for presentations and 1080×1920 for Instagram. Use for «فیلم از کارکرد سایت», «فیلم‌برداری سایت», «کلیپ سایت», «موشن گرافیک», «ریلز محصول», «دموی ویدیویی», and for putting a song on ANY finished film («صداگذاری», «آهنگ روی فیلم», «موسیقی بگذار», add music to a video). Also product walkthrough, screen demo, app promo or launch film of any web product.
---

# فیلم سایت (site-film)

Films real pages, never mock-ups. The tool is the `sitefilm` package in this folder; the plan is one `film.json`. Every option: `docs/PLAN.md`. Working sample: `examples/zibato` (three roles: customer, stylist, manager).

Run commands from this folder: `python -m sitefilm <init|check|beat|session|film|still|cut|all|score> …`. Needs Python 3.10+, `requirements.txt`, a Chromium browser and ffmpeg.

## Method

1. **Know the product.** Open the pages at 1280×760 and 400×760. Pick 5 to 9 moments that show what it does, in the order a customer meets them.
2. **Prepare the site.** Local or test copy, made-up data, demo session through `storage`. For several roles use `people`: one session file each, made with `session` while the user signs in, or from the test accounts of a local copy. List private parts in `hide` or `blur`.
3. **Music.** With a song: `beat song.mp3`, and put `file` and `bpm` in the plan. Without one the tool makes its own.
4. **Write the plan.** 6 to 10 beats a scene, 30 to 60 seconds in all. Titles: subject, then one coloured line; one short text line.
5. **Try.** `film … --every 15`, then `still`. Look at the sheets yourself: right part of the page, nothing cut, nothing private, words fit.
6. **Make.** `all`. Then look at `still` again and play the files. State length, size and what was not checked.

Fix one scene with `film … --scene <id>`; unchanged scenes are kept.

## A song on a finished film

`python -m sitefilm score film.mp4 song.m4a` when the film already exists and only needs music. No plan is needed, and the order of the two files does not matter.

1. The changes of the picture are found, the beats of the song are laid on them, and the song closes with the last picture. A long song is shortened and a short one repeated by whole beats.
2. The picture is copied, never encoded again. The result is `film-song.mp4` beside the film; the original stays.
3. Options: `--out`, `--from 30` (start in the song), `--keep 1` (keep the voice of the film; the song steps back under it), `--cuts 3.6,8.4` and `--bpm` (when the measured ones are wrong).
4. Read the report: "18 of 23 picture changes on the beat". Below half, look at the cuts and give `--cuts`. A film cut at another tempo cannot match everywhere; say so.
5. For a user who does not type commands: `python -m sitefilm.drop` asks for the two files in windows.

If the film was made with this tool and its plan is at hand, set `music` in the plan and run `cut` instead: every cut is then exact.

## Rules

- Never fill a password, send, order or pay. Leave writes blocked; `allow` only calculation-like paths on a test copy.
- No names, numbers or messages of real people, no keys or server addresses on screen.
- Captions say only what the page shows. No invented customers or figures.
- The sample or demo is a real product of the user. Never invent a brand, shop or customer for it.
- Ask whether the design of the site is still changing; film after it has settled.
- When a product has several kinds of users, show each of them, and let one story run through all of them (the booking the customer makes is the one the stylist and manager see).
- One brand per film. Logo at both ends, small mark while running.
- One movement at a time: scroll, then point, then click. Two beats between actions.
- Zoom only where nothing at the edge gets cut.
- A song needs the permission of its owner for public posting: say so once. Never put a song in a repository.
- Two browsers at most at the same time.
- Publishing or posting needs the user's own yes.

## Why it works

- Virtual clock: `page.clock` moves 1/30 s a frame, and page animations are stepped with it. `pause_at` takes seconds.
- A scene stops with a clear message when its target is missing, so a broken page is never filmed.
- Each scene has its own browser; a crash costs one scene.
- Parts of the film start on whole key frames and join without encoding again.
