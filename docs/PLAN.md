# The film plan · نقشه فیلم

`film.json` describes the whole film. All times are in **beats**: at 100 beats a minute one beat is 0.6 seconds. Paths are relative to the plan. A working plan: [`examples/zibato/film.json`](../examples/zibato/film.json).

## Film

| Key | Meaning | معنی |
|---|---|---|
| `name` | File name, Latin letters | نام فایل |
| `base` | Address of the site | نشانی سایت |
| `dir` | `rtl` or `ltr` | جهت نوشته |
| `brand.name`, `latin`, `slogan`, `last` | Words beside the logo; `last` only at the end | نام، نام لاتین، شعار، خط پایانی |
| `brand.logo` | SVG, PNG or WebP; an SVG with several parts gathers itself | لوگو |
| `brand.address` | Text in the browser bar | نوشته نوار مرورگر |
| `brand.colors` | `bg`, `bg2`, `accent`, `second` as `#rrggbb` | رنگ‌ها |
| `brand.font` | Another font file | فونت دیگر |
| `music.file` | A song of your own | آهنگ |
| `music.bpm` | Take it from the `beat` command | ضرب در دقیقه |
| `music.first`, `music.last` | First and last strong beat in seconds, if the measured ones are wrong | اصلاح شروع و پایان |
| `intro_beats`, `outro_beats` | Logo time, 6 and 8 by default | زمان لوگو |

## Pages and privacy

| Key | Meaning | معنی |
|---|---|---|
| `storage` | Values for localStorage before the page opens, such as a demo session or theme | نشست نمونه یا تم |
| `cookies` | Cookies: `{"name": "...", "value": "..."}` | کوکی |
| `hide`, `blur` | Lists of selectors to hide or blur | پنهان یا مات |
| `css` | Extra style for filming | استایل اضافه |
| `allow` | Paths that may receive POST and the like, for example `["/api/estimate"]`. All others are blocked | درخواست‌های مجاز |
| `theme` | `light` or `dark` | روشن یا تیره |
| `clock` | Fixed date and time, such as `2026-06-01T10:00:00` | تاریخ ثابت |
| `locale`, `timezone` | For example `fa-IR`, `Asia/Tehran` | زبان و ساعت |

## People

`people` holds the roles of the film. A scene takes one with `"as": "customer"`; its label stands above the title.

| Key | Meaning | معنی |
|---|---|---|
| `label` | Word on screen | نام نقش روی فیلم |
| `session` | File with the signed-in session, made by the `session` command | فایل نشست |
| `start` | Path where signing in begins, `/` by default | صفحه ورود |
| `storage` | localStorage values of this person only | مقدارهای همین نقش |

A session file opens the account. Keep it, and `storage` and `cookies` of a real account, out of any repository.

## Scene

| Key | Meaning | معنی |
|---|---|---|
| `id` | Small Latin letters | شناسه |
| `as` | A key of `people` | نقش این صحنه |
| `url` | Path after `base` | مسیر |
| `title`, `accent` | Two lines; the second is coloured | دو خط عنوان |
| `text` | One short line | یک خط کوتاه |
| `beats` | Length, 6 to 10 is comfortable | طول |
| `on` | `["desktop"]`, `["phone"]` or both (default) | دستگاه |
| `ready` | Selector that must be visible before filming | شرط آماده بودن |
| `css` | Extra style for this scene only, for example to leave out a box that is empty in the test data | استایل همین صحنه |
| `photo` | Quiet picture behind the frames | عکس زمینه |
| `zoom` | Camera: `[[beat, zoom, x, y], …]`, x and y from 0 to 1 | دوربین |
| `do` | Actions, below | کارها |

## Actions

Each has `at` and one verb. `only` limits it to `desktop` or `phone`. Selectors are CSS or `text=…`.

| Verb | Also | |
|---|---|---|
| `scroll`: selector or pixels | `over` (beats, default 2), `offset` (space above, default 90) | `"over": 0` at beat 0 starts the scene there |
| `click`: selector | `settle`: real milliseconds to wait for the service | Not visible in the film |
| `type`: selector | `text` | Never fills password fields |
| `slide`: range input | `to` from 0 to 1, `over` | |
| `select`: list | `text`: the option's label | |
| `hover`: selector | | |

The pointer starts moving 1.4 beats before a click, so leave about 2 beats between actions, and bring the target on screen first.

## When something goes wrong

| Message | Do |
|---|---|
| `nothing visible matches` | The selector is wrong, or the page did not load its data. A broken page is never filmed |
| `the page answered 500` | Restart the site |
| `no session file` | Run the `session` command for that person |
| The film shows the sign-in page | The session has ended. Run `session` again and film with `--force` |
| `blocked: POST /…` | Expected. If the scene needs it on your test copy, add the path to `allow` |
| `again: … crashed` | The computer is busy. It tries three times; close other work or use `--jobs 1` |
| `text is too long` | Shorten the title or line |
