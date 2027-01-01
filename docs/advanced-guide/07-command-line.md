# 7. The command line

`bdstyler-cli` makes a project from a template and videos, or from a DVDStyler project, and does without a
window what the **Compile disc**, **Diagnose a disc** and **Burn the disc** dialogs do: to make and compile
discs in a row, check a disc from a script, or burn on a machine without a screen.

## Where it is

| Installation | `bdstyler-cli` |
|---|---|
| Windows | `bdstyler-cli.exe`, next to `BDStyler.exe`: in `%LOCALAPPDATA%\Programs\BDStyler` for an installation for you alone (the default), in `C:\Program Files\BDStyler` for all users. The installer does not add that folder to the `PATH` |
| macOS | `BDStyler.app/Contents/MacOS/bdstyler-cli` |
| Linux | next to `BDStyler` in the archive |
| From source | `bdstyler-cli`, or `python -m bdstyler.cli` |

```powershell
& "$env:LOCALAPPDATA\Programs\BDStyler\bdstyler-cli.exe" --version
```

In the examples below, `bdstyler-cli` stands for that full path.

## What every command shares

* **Messages** are in the language of the **Preferences** (`language` in `settings.json`), the language of
  the system if none is chosen. To get them in another language without changing your own preferences,
  point `BDSTYLER_CONFIG_DIR` to a folder whose `settings.json` says so
  ([Files and settings](06-files-and-settings.md#the-configuration-folder)). `templates`, `new` and
  `import-dvdstyler` also take `--language` (`de`, `en`, `es`, `fr`, `it`), which sets the texts of BDStyler's
  templates and those that an import adds too.
* **Results** go to the standard output; **progress** goes to the error output, so that a result can be
  redirected to a file while the progress stays on screen.
* **Ctrl+C** stops a compilation, a reading or a burn cleanly.
* The menus and subtitles are drawn by Qt without a window: on Windows with the system's own platform, which
  opens nothing; elsewhere with the `offscreen` platform, which needs no display (a server without a screen
  will do). The environment variable `QT_QPA_PLATFORM` chooses another one.
* The settings of the disc — its type, the video quality, the look of the subtitles — are those of the
  project: [`new`](#new-a-project-from-a-template-and-videos) sets some of them when it makes one; otherwise
  change them in BDStyler (or in the project file) before compiling. For `validate`, `compile` and
  `inspect`, only the frame rate and the video format have an option, for one command:
  [`--frame-rate`](#another-frame-rate-for-one-command) and, experimental,
  [`--video-format`](#another-video-format-for-one-command-experimental).

### Exit codes

| Code | Meaning |
|---|---|
| 0 | success: the templates are listed, the project is written or can be compiled, the disc is compiled, the disc has no problem, the disc is burned |
| 1 | the project cannot be compiled, its compilation failed, the disc has problems, the burn failed or cannot be done, no burning tool could be opened, or a DVDStyler project holds neither a video nor a menu |
| 2 | wrong command line, project that cannot be read, template, video or file that `new` cannot take, DVDStyler file that cannot be read, image, folder or burner not found, disc of which nothing can be read |
| 130 | interrupted (Ctrl+C) |

## `templates`: the templates and what `new` can change

```text
bdstyler-cli templates [TEMPLATE] [--json] [--language CODE]
```

Since 2.1.0. Without `TEMPLATE`, names BDStyler's templates that have video slots
([Templates](05-templates.md)), then all of yours, each with its **key**, its name, the number of videos that
it takes, its video format when it is not 1080, its description, the colors of a template of BDStyler and the
number of linked files of one of yours:

```text
> bdstyler-cli templates
movie  “Movie”: 1 video
    A movie and a menu of 6 chapters, in the style of the cinema.
    Variants: red, gold, midnight
  …
series  “Series”: 6 videos
    6 episodes: each one goes back to the menu, and “Play all” plays them in a row.
    Variants: teal, amber, violet
  …
user:My series  “My series”: 6 videos
    Linked files: 1
```

`TEMPLATE` is a key, the name of one of your templates, or the path of a `.bdtemplate` file (one that is not
among your templates is read as it is: it has no links). With it, the command lists the menus of the template,
with what `new` can change in them: the background picture, the music, and the pictures and texts, **numbered**
as `--picture` and `--text` take them.

```text
> bdstyler-cli templates "My series"
user:My series  “My series”: 6 videos
Video format: 1080 (1920 × 1080)
Menu 1 “Main menu”
    music: none
    picture 1 “Thumbnail”: thumbnail.png (linked to C:\Pictures\thumbnail.png)
    text 1: “Season 1”
    text 2: “Series title”
    text 3 (button): “Play all”
    text 4 (button): “Episode 1”
    …
```

With `--json`, the same as data: a list without `TEMPLATE`, each entry with `key`, `name`, `description`,
`user`, `slots`, `video_format`, `variants` and `links`; with it, one object with these keys,
`links_out_of_date` and `menus`
(each with `number`, `name`, `background`, `music`, `pictures` and `texts`).

## `new`: a project from a template and videos

```text
bdstyler-cli new PROJECT VIDEO... --template TEMPLATE [options]
```

Since 2.1.0. Writes the project `PROJECT` (a `.bdstyler` file) made from a template: the videos fill its
slots, in the order of their names (“Episode 2” before “Episode 10”; in the order given with `--keep-order`),
the slots left empty are removed with the buttons that led to them, as **Remove the empty slots** does, and
the linked files of the template are used. The rate of the disc is the one that suits the videos (in the
window, the **Compile disc** dialog only suggests it). The videos are given one after the other, with no
option between them.

```text
> bdstyler-cli new season1.bdstyler "Episode 1.mkv" "Episode 2.mkv" --template "My series" --subtitles "Episode 1.mkv=ep1.srt"
   0%  Analyzing Episode 1.mkv
  50%  Analyzing Episode 2.mkv
Template: “My series” (user:My series)
“Episode 1”: Episode 1.mkv
“Episode 2”: Episode 2.mkv
4 unfilled slots removed, with the buttons that led to them.
Disc frame rate: 25
Project saved: C:\Videos\season1.bdstyler
> bdstyler-cli compile --out season1-disc --iso season1.iso season1.bdstyler
```

| Option | Effect |
|---|---|
| `--template TEMPLATE` | the template, as `templates` names it (required) |
| `--variant VARIANT` | the colors of a template of BDStyler, by their key (`gold`) or their number |
| `--name NAME` | the name of the project and of the disc; by default, that of the file |
| `--disc bd25\|bd50\|dvd5\|dvd9` | the disc aimed at: a Blu-ray disc, or a DVD for an [AVCHD disc](#a-dvd-instead-of-a-blu-ray-disc-avchd-experimental) (experimental, since 2.6.0) |
| `--quality standard\|high\|fit` | the quality of the video; `fit` fills the disc |
| `--video-format FORMAT` | `1080` or `720` (experimental); by default, that of the template |
| `--frame-rate RATE` | the rate of the disc, among those of its format |
| `--subtitle-size small\|normal\|large`, `--subtitle-color white\|yellow` | the look of the subtitles drawn from a text |
| `--background [MENU=]IMAGE` | the background picture of a menu (its name or number), or of every menu |
| `--video-background [MENU=]VIDEO` | a [video behind a menu](04-menus-in-depth.md#a-video-behind-a-menu), or behind every menu (experimental, since 2.8.0) |
| `--music [MENU=]SOUND` | the music of a menu, or of every menu |
| `--menu-length [MENU=]SECONDS` | how long the clip of a menu with music or a video lasts: 1 to 3600 seconds, or 0 for automatic (since 2.8.0); also how long a menu with an end action is shown before it |
| `--fade-in [MENU=]SECONDS`, `--fade-out [MENU=]SECONDS` | the [fades](04-menus-in-depth.md#the-length-of-a-menu-clip-and-the-fades-of-its-music) of the music of a menu: 0 to 60 seconds (since 2.8.0) |
| `--picture PICTURE=FILE` | replaces a picture laid on a menu: its number, else the name of its file, else that of the element |
| `--text TEXT=NEW` | replaces a text or the label of a button: its number, else the text itself, else the name of the element |
| `--names FILE` | gives the videos the names of a list, one per line, in the order of the slots ([names of the videos](05-templates.md#names-of-the-videos)) |
| `--subtitles VIDEO=FILE` | adds a subtitle file (SRT, ASS, SSA or WebVTT) to a video, named by its path or its file name |
| `--chapters VIDEO=FILE` | replaces the chapters of a video with those of a [chapter file](../user-guide/en/05-videos-and-titles.md#chapter-files) |
| `--keep-order` | the videos in the order of the command line |
| `--use-copies` | takes the copy of the template for a linked file that cannot be used, instead of stopping |
| `--overwrite` | replaces a project already there (only a project that BDStyler can open) |
| `--language CODE`, `--json` | the language of the messages and of the template; the result as JSON |

The `--background`, `--video-background`, `--music`, `--menu-length`, `--fade-in`, `--fade-out`, `--picture`,
`--text`, `--subtitles` and `--chapters` options can be given several times. A text is looked for as it is written, then
without regard to capitals: every text or button that has it is replaced. A reference that names nothing, a file
that cannot be used, two files for one menu or two chapter files for one video, or an element changed twice
stops the command, and nothing is written.

Without `MENU=`, an option applies to every menu that it can apply to; a menu named takes precedence over it.
`--background` and `--video-background` cannot both be given to one menu, nor both without `MENU=`.
`--menu-length` applies to the menus that have a music or a video behind them, or
[something to do at their end](04-menus-in-depth.md#the-end-of-a-menu) (a template can carry it; 0 gives a still
one 60 seconds, and a still one is shown 2 seconds at least; no option chooses the end itself), `--fade-in` and
`--fade-out` to
those that have a music, after what `--music` and `--video-background` of the same command put there; it is
an error if none can take them, if a menu named cannot, or if one of them is given twice for one menu or twice
for all. The seconds may be written with a point or a comma.

With `--names`, the texts and the buttons that show the name of a video take the new one, after what `--text`
replaced; a text given by `--text` no longer follows its video. A name of the list beyond the videos of the
template is left, with a warning; an empty line keeps the name of its video.

The chapter pages of an empty slot that are the disc's menu go with it, and the pages around them are joined; a menu
whose only buttons led to them goes too, the main menu aside
([Menus in depth](04-menus-in-depth.md#chapter-pages-as-the-discs-menu)). The
chapter buttons whose video has no such chapter are removed with the empty slots, and the command says how many. A
page of videos that has none left, and nothing but buttons to other menus, goes too, unless a menu or a video could no
longer be reached without it; a button to it that also chooses a sound or subtitle track stays, and shows the main
menu. The command says too when what a `--text` or a `--picture` replaced, or a menu that another option names,
was removed. If the project cannot be compiled yet (a menu left without a button, for instance), it is written
all the same and the command says why.

With `--json`, the result is an object with `project`, `template` (`key`, `name`), `name`, `titles` (`name`,
`video`), `removed_slots`, `removed_chapter_buttons`, `frame_rate`, `warnings` and `errors` (why it cannot be
compiled yet: an empty list otherwise).

## `import-dvdstyler`: a project from a DVDStyler project (experimental)

```text
bdstyler-cli import-dvdstyler FILE.dvds --out PROJECT [--overwrite] [--language CODE] [--json]
```

Since 2.11.0. Writes the project `PROJECT` (a `.bdstyler` file) made from a DVDStyler project, as **Import a
DVDStyler project…** does in the window
([what is converted](06-files-and-settings.md#importing-a-dvdstyler-project-experimental)). The videos are
analyzed; one that is missing or cannot be read is noted, and the project is still written. Missing files are
not searched for. It has never been tried on a project made with DVDStyler itself.

It prints the number of videos and menus, then a **Note:** line for each thing that was not converted as it
was, a reminder to check the menus, the buttons and the navigation before burning, and **Project saved:**.

| Option | Effect |
|---|---|
| `--out PROJECT` | the project to write, a `.bdstyler` file (required) |
| `--overwrite` | replaces an existing BDStyler project |
| `--language CODE` | the language of the texts that the import adds (menu names, buttons) and of the messages |
| `--json` | the same as data: `project` (`null` when nothing is written), `source`, `titles` (`name`, `video`), `menus` (names) and `notes` |

The exit code is 0 when the project is written, 1 when the DVDStyler project holds neither a video nor a menu
(nothing is written), 2 when the file cannot be read or is not a DVDStyler project, or when the output cannot
be written.

## `validate`: can the project be compiled?

```text
bdstyler-cli validate [--iso] [--json] [--video-format FORMAT] [--frame-rate RATE] PROJECT
```

Runs the checks of the **Compile disc** dialog: what blocks, what will be degraded, how the movies will be
encoded, and whether the disc chosen in the project holds them. With `--iso`, the ISO image is wanted too:
what it lacks blocks as well.

```text
> bdstyler-cli validate "Summer Holiday.bdstyler"
Warning: “Movie”: 25 fps converted to 23.976 fps for the disc: pictures dropped at a rate of 1 a second (one in 24), a slight jerk each time.
Video: standard quality, constant (CRF 19); the size depends on the pictures.
Size: 249 MB at most, enough to fit on a BD-25.
The project can be compiled.
```

With `--json`:

```json
{
  "project": "Summer Holiday.bdstyler",
  "ready": true,
  "errors": [],
  "iso_errors": [],
  "warnings": [
    "“Movie”: 25 fps converted to 23.976 fps for the disc: pictures dropped at a rate of 1 a second (one in 24), a slight jerk each time."
  ],
  "size_bound": 248827600,
  "size": "Size: 249 MB at most, enough to fit on a BD-25.",
  "video": "Video: standard quality, constant (CRF 19); the size depends on the pictures.",
  "video_rates": null
}
```

| Key | Meaning |
|---|---|
| `project` | the project, as given |
| `ready` | `true` if the project can be compiled |
| `errors` | what blocks the compilation |
| `iso_errors` | what blocks the ISO image only (blocking with `--iso`) |
| `warnings` | what will be degraded or deserves a look |
| `size_bound` | the most bytes the disc can take (every movie at the peak rate); `null` when it cannot be computed |
| `size` | that bound in words, compared with the disc chosen |
| `video` | how the movies will be encoded, in words |
| `video_rates` | with **Fitted to the disc**, the average video rate of each movie in bit/s; `null` otherwise, or while a length is unknown |

The messages are those of the checks ([reference](../reference/checks.md)).

## `compile`: make the disc

```text
bdstyler-cli compile --out FOLDER [--iso IMAGE] [--draft] [--video-format FORMAT] [--frame-rate RATE] PROJECT
```

Writes the disc folder `FOLDER` (empty or missing), and its ISO image with `--iso`. `--draft` encodes fast
and not to the Blu-ray rules: for a test, never for burning
([Video and audio](02-video-and-audio.md#draft-mode)).

```text
> bdstyler-cli compile --out disc --iso "Summer Holiday.iso" "Summer Holiday.bdstyler"
Warning: “Movie”: 25 fps converted to 23.976 fps for the disc: pictures dropped at a rate of 1 a second (one in 24), a slight jerk each time.
Video: standard quality, constant (CRF 19); the size depends on the pictures.
Size: 249 MB at most, enough to fit on a BD-25.
   0%  Analyzing sources
   0%  Encoding title 1/1: Movie
  …
  72%  Writing the disc: playlists, menus, index…
  82%  Analyzing PCRs: 00001.m2ts
  84%  Rewriting ATS: 00001.m2ts
  …
  90%  BDMV folder complete
  90%  Writing the ISO image
  96%  Computing SHA-256 checksums
  98%  Reading back and verifying the image
 100%  ISO image complete
Disc compiled in 0:12: …\Summer Holiday\disc — ISO image: …\Summer Holiday\Summer Holiday.iso (33 MB, read back and verified)
```

Beside the image, BDStyler writes two small files:

* `IMAGE.sha256`: the SHA-256 of the image, in the format of `sha256sum`, to check a copy of it
  (`sha256sum -c "Summer Holiday.iso.sha256"`, or `Get-FileHash` in PowerShell);
* `IMAGE.manifest.json`: the list of the files of the disc, with the sector where each one starts and its
  size, written by `udfkit`.

A compilation that fails or is stopped removes what it wrote ([How a disc is built](01-how-a-disc-is-built.md)).

### Video thumbnails (experimental)

When a button shows a picture of a video ([The video thumbnail of a
button](04-menus-in-depth.md#the-video-thumbnail-of-a-button), since 2.2.0), `compile` takes the pictures
**before** it draws the menus, one picture at a time, and prints the progress of that work on the error output
like the rest (`Extracting the thumbnails…`, a line at each 5 %). On the output it then adds, with the other
warnings, the experimental note (`Warning: Video thumbnails: experimental, never tried on a player…`), a warning
for each picture that could not be taken (the play sign is burned in its place, the compilation goes on), and a
line that counts them:

```text
Video thumbnails: 3 extracted, 1 kept with the play sign.
```

**Ctrl+C** during that work stops it at once (ffmpeg is stopped, nothing is written) and ends the command with
**130** like any other stop. A project without a thumbnail does none of this. `validate` says before anything is
extracted what would keep a picture (a video that is gone, a button too small, an instant after the end of the
video) without running ffmpeg; a compilation that is **refused afterwards** has already taken its pictures.

### Another frame rate for one command

`validate` and `compile` take `--frame-rate RATE`: the checks, or the disc, use that frame rate instead of
the one of the project, for this command only. The project file is never written, and the next command
without the option is back at the rate of the file.

```text
> bdstyler-cli validate --frame-rate 25 "Summer Holiday.bdstyler"
Warning: Disc at 25 fps: the format declares it as 1080i (the whole pictures that BDStyler encodes are flagged as interlaced); experimental, tried in part on a single player.
Video: standard quality, constant (CRF 19); the size depends on the pictures.
Size: 249 MB at most, enough to fit on a BD-25.
The project can be compiled.
```

The same project judged at 25 no longer warns that its 25 fps movie is converted, since the movie is at the
rate of the disc. It warns about the disc instead: a disc at 25 or 29.97 fps is written as 1080i (whole
pictures flagged as interlaced), which is experimental and **tried in part on a single player** (the
checklist has not been run), for every title of the project, and a disc at 23.976 does not carry that warning
([the frame rate of the disc](02-video-and-audio.md#the-frame-rate-of-the-disc)).

* A disc has three frame rates: **23.976**, **25** and **29.97**. `RATE` is a number of frames per second
  (`25`, `29.97`, `23.976`) or a fraction (`25/1`, `30000/1001`, `24000/1001`). A number within 0.01 frames
  per second of one of them is that one: `29.97` is 30000/1001.
* **`30` is not 29.97**: it is 30 frames per second, a rate that a disc does not have, and it is refused like
  any other (`24`, `50`, `59.94`, `60`…): `Error: Frame rate of 30.000 fps not supported (23.976, 25 or
  29.97 only).` and status 1, before anything is written. `validate` reports the same, in `errors` with
  `--json`. It is the refusal that a project holding such a frame rate in its file gets, and the option
  cures that project for the time of a command. (A 720p disc has 23.976, 50 and 59.94 instead:
  [`--video-format`](#another-video-format-for-one-command-experimental).)
* A `RATE` that is not a number of frames per second, or a fraction (`abc`, `0`, `-5`, `1/0`, `25 fps`),
  is a command line that cannot be used: one line on the error output and status 2, before anything starts.

`burn` has no such option: a disc that exists has its rate. `inspect` reads the rate of the disc; its
`--frame-rate` (with `--project`) only says what the project asked when the disc was compiled with that option.

### Another video format for one command (experimental)

`validate` and `compile` take `--video-format FORMAT`, `FORMAT` being `1080` or `720` (`1080p` and `720p` are
the same, in any case): the checks, or the disc, are those of a disc of that format, for this command only.
The project file is never written. **A 720p disc is experimental: one disc at 50 fps was played in part on one player (the checklist has not been run), and nothing else of it has been tried on a player.**

```text
> bdstyler-cli compile --video-format 720 --frame-rate 50 --draft --out disc "Summer Holiday.bdstyler"
Warning: 720p disc: experimental, tried in part on a single player, at 50 fps (1280×720 progressive at 23.976, 50 or 59.94 fps, menus in 1280×720). …
```

* The option is applied **in memory, before `--frame-rate`**, as the choice of the format changes a project in
  the window: the frame rate moves to the one of the new table that has the same cadence (a project at 25
  gives 50, a project at 50 gives 25, 23.976 stays), and the menus of the other size are converted, the
  elements moving and growing with the picture. `--frame-rate` is then read against the table of the new
  format: `--video-format 720 --frame-rate 25` is refused, with `Frame rate of 25 fps not supported (23.976,
  50 or 59.94 only).`, status 1 and nothing written.
* A 720p disc is written at **23.976**, **50** or **59.94** frames a second, its clips and its menus are
  1280 × 720, and the video format 5 is what `index.bdmv`, the clip information files and the PlayLists
  declare ([720p discs](02-video-and-audio.md#720p-discs-experimental)). A video is copied onto it only if it
  is already 1280 × 720 progressive at the rate of the disc (experimental), and an interlaced source is
  deinterlaced picture by picture: it does not become 50p.
* `--video-format 1080` on a project that is a 720p disc gives it back as a 1080 disc, at the rate of that
  table (50 gives 25).
* **`inspect --project`** takes both options, with the values that the disc was compiled with: a 720p disc is
  compared with a project that is a 720p disc, as written or through the options. Without them, a project that
  is a 1080 disc is compared with a 720p disc and the differences are reported as problems, not as a failure of
  the command.
* A value that is not a format (`abc`, `480`, `1080i`, an empty one) is a command line that cannot be used: one
  line on the error output and status 2, before anything starts. `--video-format` or `--frame-rate` without
  `--project` for `inspect` is the same.

### A DVD instead of a Blu-ray disc (AVCHD, experimental)

Since 2.6.0, a project whose disc is a DVD-5 or a DVD-9 (`new --disc dvd5`, or the **Disc** list of the
window) makes an **AVCHD disc** for that DVD: the same folder and ISO image, with navigation files of version
`0100`, video of 16 Mbit/s at most and AC-3 or LPCM sound at 48 kHz. `validate` and `compile` warn about it and
keep to those limits ([AVCHD discs on DVD](02-video-and-audio.md#avchd-discs-on-dvd-experimental)). The disc
type is the project's: no option changes it for one command. **No player was tried**; a Blu-ray player that
plays AVCHD discs is needed.

### The look of the subtitles has no option for one command

The size, the color, the outline, the margin, the box (experimental) and the **font** of the subtitles drawn
from a text (release 1.5) are settings of the project file, `disc.subtitle_size`, `disc.subtitle_color`,
`disc.subtitle_outline`, `disc.subtitle_margin`, `disc.subtitle_box` and `disc.subtitle_font` ([the project
file](06-files-and-settings.md#the-project-file)): `validate` and `compile` take them as the project holds
them, and no option changes one for a single command (`new` sets the size and the color of a project that it
makes). When the project names a font and draws subtitles from a
text, both commands ask Qt for the font families of the machine, once, and a family that the machine lacks is a
**warning**, in the text and in the `warnings` of `--json` (see [the
checks](../reference/checks.md#the-disc)); the compilation goes on with the usual font. For a project that
names no font, `validate` starts Qt only to read a picture that may be a drawing (SVG).

### The offset, the forced flag and the styles of a subtitle track have no option

The time offset of a subtitle track, its forced flag (experimental) and the choice to keep the styles of an ASS
or SSA track (experimental) (release 1.5) are settings of each track in the project file, `offset_ms`, `forced`
and `keep_styles` of `titles[].subtitle_tracks[]` ([the project file](06-files-and-settings.md#the-project-file)),
and no option of `validate` or `compile` changes one for a single command; the commands read them as the project
holds them. A subtitle **file** is accepted whatever its format (`.srt`, `.ass`, `.ssa` or `.vtt`): the format
is the suffix of the file, and no option names it. What `validate` says of them is in its `warnings` (and in
those of `--json`): the styles that a track keeps and the forced tracks, once for each movie (see [the
checks](../reference/checks.md)). The sentence that says how many subtitles an offset pushed out of the video is
not a check of the project: it is made when the cues are read, so `compile` prints it as a `Warning:` line and
`validate` cannot give it.

### The sound has no option

The **AC-3 bit rate** of the disc, the **loudness** of the disc (**Normalize the volume**, since 1.3.0, see
[Loudness normalization](02-video-and-audio.md#loudness-normalization)) and the **original sound** of a track
(experimental, see
[Keeping the original sound](02-video-and-audio.md#keeping-the-original-sound-experimental)) are settings
of the project file, `disc.ac3_bit_rate`, `disc.normalize_loudness` and the `audio_mode` of each audio track
([the project file](06-files-and-settings.md#the-project-file)). `validate` and `compile` take them as the
project holds them: there is no option that changes any of them for one command, as there is for the frame
rate. Change them in the application, which also says why a track cannot keep its original sound.

A project that has `disc.normalize_loudness` set to `true` is compiled with its sound brought to -23 LUFS: the
phase that measures the sound runs first, and its progress lines say what is measured ("Measuring the loudness
of title 1/3: Film"). `validate` tells, for each Dolby Digital track that a disc without the setting would
copy, that it is encoded again, and for each sound that is kept, that its volume is not set (in the text and
in the `warnings` of `--json`, see [the checks](../reference/checks.md#the-volume-of-the-disc)); it does not
run ffmpeg to measure, so it does not know whether a sound can be measured. An ffmpeg without the `ebur128`
filter stops `compile` with a message, before anything is encoded.

### The chapter menu has no command

Since 2.2.0, **the pages of a chapter menu are made in BDStyler, not by the command line**: the desktop application
and the Android application generate them and bring them up to date (**Generate the chapter menu…**, then **Update
the chapter menu**: [Menus in depth](04-menus-in-depth.md#chapter-menus-made-from-the-chapters-of-a-title)). There
is no sub-command and no option for it, neither on `new` nor on `compile`; `compile` takes the pages as the project
holds them, as it takes any menu.

What the command line does say is when the pages are out of date. `validate` and `compile` report, once for each
title whose chapters changed after its pages were made, the warning “the chapters of *title* have changed since
the chapter menu was made” ([the checks](../reference/checks.md#menus-and-buttons), `menu.chapters_stale`), in the
text and in `warnings` of `--json`. It never makes `ready` false and never stops `compile`: the disc is made with the
pages as they are. A project made from a template whose titles wait for their video is not judged until a video is
in each slot.

## `inspect`: check a finished disc

```text
bdstyler-cli inspect [--project PROJECT [--video-format FORMAT] [--frame-rate RATE]] DISC
```

Makes the diagnosis of **Diagnose a disc** and writes it as JSON. `DISC` is a disc folder (the one that
holds `BDMV`, or `BDMV` itself) or an ISO image.

* A **disc folder** is read back by the judges of BDStyler, written apart from its writer: its files are
  checked against one another, or, with `--project`, against what the project asks.
* An **ISO image** gets its UDF structures checked.
* For both, libbluray, the reference library for reading Blu-ray discs, opens the disc through
  `ffprobe bluray:`, if your ffprobe embeds it. It lists only the titles of at least three minutes, and
  reads the longest.

```text
> bdstyler-cli inspect --project "Summer Holiday.bdstyler" disc > report.json
```

| Key | Present | Meaning |
|---|---|---|
| `path`, `kind` | always | the disc given, and `folder` or `image` |
| `disc` | folder | the files read back: `root`, `index`, `mobj` (the movie objects and their commands), `playlists`, `clips`, `streams`, `backup_identical` |
| `compared` | folder | `true` when compared with a project |
| `checks` | folder | every check made, `{"ok": true, "text": "…"}`: what was verified, not only what failed |
| `udf` | image | `revision`, `metadata_partition`, `integrity`, `partitions`, and `lines` in words |
| `libbluray` | always | `skipped` (why, if it was not run), `opened`, `playlists`, `streams` (kind, codec, size, language), `problem` |
| `problems` | always | everything found wrong; empty for a good disc |

A few lines of `checks`, for the project above:

```text
index: 3 titles = 1 movies + 2 menus
title 1 (Movie): 'movie' playback
title 2 (menu Main menu): 'interactive' playback
First Playback: -> title 2 (expected 2)
Top Menu: -> title 2 (expected 2)
BACKUP/index.bdmv identical to index.bdmv
```

The exit code is 1 as soon as `problems` is not empty: a script can stop there.
[Checks and diagnosis](08-checks-and-diagnosis.md) says what the judges check, and what they cannot prove.

## `burn`: burn an image

```text
bdstyler-cli burn [--drive BURNER] [--speed SPEED] [--no-verify] [--no-eject] [--overwrite]
                  [--saved-settings] [--copies NUMBER] [--list-drives] [--system-tool] [--verify-only] [IMAGE]
```

Burns an ISO image on a blank or rewritable disc, a BD-R, a BD-RE or, since 2.6.0, a DVD (experimental,
[tried on a simulated drive only](09-burning-engine.md#a-dvd-kind-by-kind-experimental)), as **Burn the disc**
does: the image is written (a new BD-RE or DVD+RW is formatted first), a BD-R or a DVD±R is closed, the disc is
read back in full and compared with the image, then ejected. The image of a Blu-ray disc on a DVD is burned
after a warning, as few players are likely to read it there. `IMAGE` may also be a disc folder, the one that
holds `BDMV` ([below](#a-disc-folder-instead-of-an-image)).

| Option | Effect |
|---|---|
| `--list-drives` | names the burners of the machine and the disc each one holds, then stops |
| `--drive BURNER` | the burner to use, as `--list-drives` names it (`D:`, `/dev/sr0`); without it, the burner whose disc the image fits on, then one of the image's family (a Blu-ray image on a Blu-ray disc, an AVCHD one on a DVD), then one that erases nothing; when no disc seen suits, the burners still looking at theirs are waited for |
| `--speed SPEED` | a multiple (`2`, `4`, `6`…) of the disc's own speed (1× is 1.385 MB/s on a DVD) or `max`; without it, the careful speed: 2× at most on a BD, 4× on a DVD (2× on macOS) |
| `--overwrite` | erases a BD-RE, a DVD+RW or a DVD-RW that holds data, and burns it; without it, such a disc is refused |
| `--saved-settings` | (since 2.1.0) the burner, the speed and the ejection of the last burn of the **Burn the disc** window, where the other options do not say; a speed that the disc does not offer is left to the automatic one; not with `--system-tool` |
| `--no-verify` | does not read the disc back after the burn |
| `--no-eject` | leaves the disc in the drive (with `--copies`, the last one: see below) |
| `--copies NUMBER` | burns the image on that many discs in a row, from 1 to 99, changing the disc between two (below) |
| `--system-tool` | opens the burning tool of the system on the image instead, and returns at once (for a folder, the image it makes is kept beside the folder) |
| `--verify-only` | burns nothing: reads back a disc that was already burned and compares it with the image (below) |

```powershell
bdstyler-cli burn --list-drives
bdstyler-cli burn "Summer Holiday.iso"
bdstyler-cli burn --drive D: --speed 2 "Summer Holiday.iso"
bdstyler-cli burn --copies 3 "Summer Holiday.iso"
bdstyler-cli burn "D:\Discs\Summer Holiday"
```

**Ctrl+C** stops the burn: a BD-R or a DVD±R whose writing has begun is lost (a BD-R or a DVD+R is closed
properly), a rewritable disc can be burned again. Keep the careful speed unless you know your drive and discs:
[The burning engine](09-burning-engine.md) tells why.

### A disc folder instead of an image

```powershell
bdstyler-cli burn "D:\Discs\Summer Holiday"
bdstyler-cli burn --copies 2 "D:\Discs\Summer Holiday"
bdstyler-cli burn --system-tool "D:\Discs\Summer Holiday"
```

A folder that holds a `BDMV` folder (the disc that `compile --out` writes, or one that you made another way)
is burned like an image, through a temporary one: the command first writes the ISO image of the folder
(**Temporary image: SUMMER_HOLIDAY.iso (…)**, with its progress on the error output), burns it, then
erases it. The folder itself is never touched.

* **Room.** The image is a real file, as big as what the disc holds (up to 25 GB, or 50; 4.7 or 8.5 for a
  DVD): it is written in a
  directory of its own, `bdstyler-image-…`, beside the folder if its volume has the room, otherwise in the
  temporary folder of the system. The command says how much it lacks if no volume has the room. Allow
  for the time of the pass too: the burn starts only once the image is written. The folder is taken
  as it is (`.` and `..` are resolved, so `burn ..` names the folder above the one you stand in, and
  gives the image its name), and the image is never written *inside* it, which would put the directory
  of the image into the disc: for the root of a volume (`E:\`), whose parent is the root itself, the
  image goes to the temporary folder of the system. If the disc in the burner cannot take the image
  (no disc, already burned, too small for the files), the command says so **before** the image is
  written.
* **Names.** The image holds the names of the folder as Unicode text. A file or folder whose name is no
  text (bytes from an old archive that a Linux system keeps as they are) is refused before anything is
  written: the message shows the path with the stray bytes escaped (`\udcff`), and the file has to be
  renamed.
* **Erased whatever the end.** The directory goes when the burn is done, when it fails, and when
  **Ctrl+C** stops the command, during the image as well as during the burn. If something holds a file
  (a virus scanner, on Windows), the command tries again a few times, then names what is left for you to
  erase.
* **One image for all the copies.** With `--copies`, the image is written once and burned on every disc.
* **The check is against the image.** The read-back compares the disc with the temporary image that was
  burned, which proves the burn, not that the image is the folder: the image is written without the
  read-back that a compiled disc's image gets. Two images of one folder made at different times differ
  (each carries the time it was made, to the second), so the discs of two separate runs are not
  identical either.
* **`--system-tool` keeps the image.** The burning tool of the system goes on reading the file after the
  command has returned, and the command cannot know when it is done: the image is written beside the folder
  as `NAME.iso`, `NAME` being the volume name of the disc made from the folder's name, `SUMMER_HOLIDAY` for
  `Summer Holiday` (`NAME-2.iso`… if that name is taken), and the command tells you to erase it once the disc
  is burned. For the root of a volume there is no "beside" that is outside the folder: the command refuses
  (exit code 1) and asks you to burn without `--system-tool` (BDStyler then uses the temporary folder of
  the system) or to copy the disc into a folder.
* **`--verify-only` takes no folder** (exit code 2): there is no image to compare a disc with, since the
  one that was burned is gone and a new one would differ. Keep the ISO image of the compilation
  (`compile --iso`) if you want to check a disc later.
* A folder without a `BDMV` folder is refused, with the exit code 2.
* Only the simulated drive of the tests has run this: no disc was burned from a folder on a real burner.

### `--copies`: several discs in a row

```powershell
bdstyler-cli burn --copies 3 "Summer Holiday.iso"
```

Burns the same image on 3 discs, one after the other, with one burner. After each disc but the last, the
burner **ejects** the disc, the command says **Insert the next disc (copy 2 of 3).**, and it waits, as
long as it takes, until the burner holds another disc. Each copy is checked like a single burn
(`--no-verify` applies to all of them); the image is read from the disk each time.

* **The disc that was just burned, put back at once, is not taken for the next one.** A new disc is
  accepted only once the burner was seen without a disc (its tray open, or empty) since the burn, or
  when the disc reads a different media id; a disc that cannot be burned is named once, and the wait goes on.
  So a closed BD-R or DVD±R put back is refused (**already burned**), and a rewritable disc put back at once is
  not written over. The one disc that gets through is a **rewritable disc that was seen out of the drive**
  after the eject — the burner's own eject is enough — and put back: it counts as another disc, and is written
  again if `--overwrite` is given, so do not put the same one back. A rewritable disc that holds data is erased
  only with `--overwrite`; without it the series stops there.
  [The burning engine](09-burning-engine.md#between-two-copies) tells why the media id is not enough.
* **Eject.** The discs are ejected between the copies whatever the options: the command says so when
  `--no-eject` is given, which then only concerns the last copy. When a burner does not open its tray, the
  message says to take the disc out by hand.
* **No time limit.** The wait for a disc goes on until you insert one or press **Ctrl+C**: do not use
  `--copies` in a script that must never hang.
* **The series stops** at the first copy that fails, at a disc that the burner could not close, at
  **Ctrl+C**, and when the burner stops answering (five looks in a row fail). The command then says
  **Copies burned: 1 of 3**: a disc that was burned before the stop is good, one that was not closed does
  not count. At the end of a complete series: **3 copies burned.** and the **Duration:** of the burns
  (without the waits).
* The exit codes are those of a single burn: **0** when every copy is burned and closed, **1** when a copy
  fails or the series stops, **2** for a number that is not a whole number from 1 to 99 or for
  `--system-tool` and `--verify-only` given with it, **130** after **Ctrl+C**, during a burn or while
  waiting. `--copies 1` is a plain burn, with the same output.
* **macOS**: the command cannot look at the disc there (`hdiutil` checks the disc itself), so it cannot
  see that the disc was changed: more than one copy is refused (exit code 1), before anything is burned.
  Burn the copies one by one.
* Only the simulated drive of the tests has run this: no series was burned on a real burner (see
  [The burning engine](09-burning-engine.md)).

### `--verify-only`: check a disc without burning

```powershell
bdstyler-cli burn --verify-only "Summer Holiday.iso"
bdstyler-cli burn --verify-only --drive D: --no-eject "Summer Holiday.iso"
```

Reads the disc that is in the burner, from its first sector, and compares it with the image byte by byte,
as the check that ends a burn does. It is the way to look again, days later or in another drive, at a disc
that was burned before. **Nothing is ever sent to the disc**: the command only reads (see
[Checking a disc without writing](09-burning-engine.md#checking-a-disc-without-writing) for the commands
it sends).

* Only `--drive`, `--no-eject` and `--saved-settings` go with it. `--speed`, `--overwrite`, `--no-verify`,
  `--copies` and `--system-tool` mean nothing for a disc that is only read: the command names them and stops
  with the exit code 2, before it asks anything of the burner. A folder is not an image either (code 2).
* Without `--drive`, the burner is the first one whose disc can be the copy of the image: written (a closed
  BD-R or DVD±R, a rewritable disc that is not empty), of the image's family, large enough when the burner
  tells its size (it does not for a closed BD-R or DVD±R), and not a pressed DVD. Failing that, the written
  disc that comes closest, and without a written disc the first burner.
* The disc is ejected at the end, unless `--no-eject` is given. A disc that differs from the image is never
  ejected: it stays there for you to look at.
* The output is that of a burn without its **Disc:** line: **Burner:**, **Image:**, then **Disc verified:
  it is identical to the image.** and the **Duration:** — or an **Error:** line. A disc that holds more than
  its image (a BD-RE, which reads as large as its whole formatted area, or any disc longer than the image
  and the padding of its last 32-sector block) is said so: **Disc verified: the image (…) is found identical
  on the disc, which holds …; the rest was not compared.** The exit code is still 0: the image is proved,
  not what follows it.
* The exit codes are those of a burn: **0** when the disc is identical to the image, **1** when it differs,
  cannot be read, is blank, is smaller than the image, or when there is no disc or the burner is held by
  another program, **2** when the command makes no sense or the image or the burner cannot be found, **130**
  after **Ctrl+C**, which stops the reading and leaves the disc as it was.
* Like a burn, the check takes the drive: **files of the disc that another program holds open** make it
  answer that the burner is in use (on Linux, the disc is unmounted first). Close them and run it again.
* **macOS**: the command answers that macOS does not read a disc without burning it, and exits with 1.
  `hdiutil` checks a disc only while it burns it.
* Only the simulated drive of the tests has checked this command: it was never tried on a real burner (see
  [The burning engine](09-burning-engine.md)).

## Scripts

Compile every project of a folder, each one next to its project, and stop at the first failure
(PowerShell):

```powershell
$cli = "$env:LOCALAPPDATA\Programs\BDStyler\bdstyler-cli.exe"
foreach ($project in Get-ChildItem -Recurse -Filter *.bdstyler) {
    $base = Join-Path $project.DirectoryName $project.BaseName
    & $cli compile --out "$base-disc" --iso "$base.iso" $project.FullName
    if ($LASTEXITCODE -ne 0) { Write-Error "$($project.Name): exit code $LASTEXITCODE"; break }
}
```

The same in a Unix shell, then the check of each disc against its project:

```bash
for project in */*.bdstyler; do
  base="${project%.bdstyler}"
  bdstyler-cli compile --out "$base-disc" --iso "$base.iso" "$project" || exit 1
  bdstyler-cli inspect --project "$project" "$base-disc" > "$base-report.json" || echo "problems: $project"
done
```

Next: [Checks and diagnosis](08-checks-and-diagnosis.md).
