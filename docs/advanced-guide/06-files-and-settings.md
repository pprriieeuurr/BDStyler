# 6. Files and settings

## The project file

A project is a `.bdstyler` file: JSON in UTF-8, readable and editable with any text editor. It holds the
whole project — titles, chapters, tracks, menus and their elements, disc settings — but not the files that
it uses (videos, pictures, subtitles, music): it refers to them by their paths.

```text
{
  "format": "bdstyler-project",
  "schema_version": 16,
  "app_version": "2.12.0",
  "saved_in": "C:/Movies/Summer Holiday",
  "project": {
    "name": "Summer Holiday",
    "disc": { "volume_label": "BDSTYLER", "frame_rate": {"numerator": 24000, "denominator": 1001}, … },
    "titles": [ … ],
    "menus": [ … ],
    "top_menu_id": "aec3d890358a44b0aefb6a416c87b41c",
    "first_play": { "kind": "jump_menu", "menu_id": null, … },
    "coloring": { … }
  }
}
```

* Every field is described in the [reference](../reference/project-file.md).
* **Saving is atomic**: BDStyler writes a temporary file in the same folder, then puts it in place of the
  old one. A crash while saving never destroys the previous version.
* **Reading is tolerant**: an unknown field is ignored, and a missing field takes its default value. A field
  of the wrong kind stops the opening, with its exact path in the message, such as
  `menus[0].elements[2].rect.width: integer expected`.
* **Versions**: `schema_version` 16 is the current one, written by the versions after 2.11.0 (2.11 writes 15,
  2.8 to 2.10 write 14, 2.7 writes 13, 2.6 writes 12, 2.4 and 2.5 write 11, 2.3 writes 10, 2.2 writes 9). An older project is brought up to date
  when it opens: schema 1 to 2 makes its paths relative (below), schema 2 to 3 adds the disc type and the
  video quality (a BD-25 and the standard quality, what it was made with), schema 3 to 4 adds the guides of
  the menus and the groups of their elements (a project that had none has none), schema 4 to 5 adds the
  deinterlacing of each title (`auto`, what a title without the choice does), schema 5 to 6 adds the look of
  the subtitles (a project that had none gets the look that every disc had), and schema 6 to 7 adds the
  effects of the elements (none of them is on) and changes what the rotation of a shape means: a shape now
  turns about the center of its box, so a shape that was turned by a quarter gets the box that draws the
  same picture, and a rectangle or an ellipse, which ignored its rotation, loses it
  ([the project file](../reference/project-file.md#a-turned-shape)), schema 7 to 9 adds the pictures of
  the buttons (none: a project that had none has none, and its buttons stay boxes; schema 8 is the number of
  the release candidate 2.2.0rc1, below), schema 9 to 10 adds the shape of the buttons (all of them
  rectangles), schema 10 to 11 adds the pop-up menu of each title (a project that had none has none),
  schema 11 to 12 changes nothing (schema 12 adds the DVD discs, which an older project does not have),
  schema 12 to 13 adds the links of the texts to the names of the videos (a project that had none has none),
  schema 13 to 14 adds the length of the menu clips, the fades of their music, the length of the videos
  behind them and the boxes of the labels placed apart (a project that had none has none), schema 14 to
  15 changes nothing (schema 15 adds lists of titles played in a row, tracks chosen by language, **Resume
  playback** and slideshows, which an older project does not have), and schema 15 to 16 changes nothing either
  (schema 16 adds the outline and the shadow of the labels of the buttons, which an older project does not
  have);
  the menus of an older project are drawn as they were, to the pixel. A project from a later
  version of BDStyler is refused, with a message that says so: BDStyler 1.0, which writes schema 3, refuses a
  schema 4 file the same way, BDStyler 1.1 and 1.2, which write schema 4, a schema 5 one, BDStyler 1.3, 1.4 and
  the first two betas of 2.0, which write schema 5, a schema 6 one, BDStyler 1.5, 1.6 and 2.0.0b3, which write
  schema 6, a schema 7 one, BDStyler 2.0 (from 2.0.0rc1) and 2.1, which write schema 7, a schema 8 to 16
  one, the release candidate 2.2.0rc1, which writes schema 8, a schema 9 to 16 one, BDStyler 2.2, which
  writes schema 9, a schema 10 to 16 one, BDStyler 2.3.0, which writes schema 10, a schema 11 to 16 one,
  BDStyler 2.4 and 2.5, which write schema 11, a schema 12 to 16 one, BDStyler 2.6, which writes schema 12,
  a schema 13 to 16 one, BDStyler 2.7, which writes schema 13, a schema 14 to 16 one, BDStyler 2.8 to 2.10,
  which write schema 14, a schema 15 or 16 one, and BDStyler 2.11, which writes schema 15, a schema 16 one,
  rather than open it and drop its guides and groups, the deinterlacing of its titles, the look of its
  subtitles, the effects of its elements, the pictures or the shapes of its buttons, the pop-up menus of its
  titles, the links of its texts to the names of the videos, the lengths, fades and label boxes of its menus,
  what 2.11.0 added, or the outline and the shadow of its button labels when it saves it again, or draw its
  turned shapes another way.
  * **Schema 6 has two meanings**, because two versions took the number: release 1.5 gave it to the look of
    the subtitles (below) when 2.0.0b3 had already given it to the effects of the elements, which went to
    schema 7 when the two lines met. A shape of a schema 6 file that carries `gradient` or `shadow` was
    written by 2.0.0b3: the migration to schema 7 leaves it as it is, since it turns about the center of its
    box already. **Releases 1.5 and 1.6 open a file of 2.0.0b3** (it says schema 6, which they know)
    **and know none of its effects: they drop them when they save it again**, without a word, so such a file
    is to be opened by 2.0.0rc1 or later, which saves it as schema 7.
  * **Schema 5** also holds the video format of the disc (`disc.video_format`, `1080` or `720`), an optional
    field like the others of that version: a file without it is a 1080 disc, so a project of 1.1 opens as it
    was, and the size of the menus that 1.1 kept in the settings of the disc is no longer read, the menus
    having their own. It holds the sound too, in five more optional fields that change nothing for a file
    without them: `disc.ac3_bit_rate` (`"auto"`, or `"192"` to `"640"` kb/s: the rate of every track
    converted to AC-3), `disc.normalize_loudness` (`true` or `false`, since 1.3.0: whether every sound that
    BDStyler encodes is brought to the same level, -23 LUFS; `false` without it), the `audio_mode` of each
    audio selection of a title (`"auto"`, or `"keep"` to keep the original sound, experimental), and the
    `bit_depth` and `channel_layout` of each audio stream of the analysis (`null` when the file does not
    say, or when it was analyzed before 1.3.0: **Analyze again** fills them). A value of `ac3_bit_rate` or
    `audio_mode` that is not in the list, or a `normalize_loudness` that is not `true` or `false`, stops the
    opening, with its path. See [Video and audio](02-video-and-audio.md#what-becomes-of-each-track) and the
    [reference](../reference/project-file.md).
  * **Schema 6** (release 1.5) holds the look of the subtitles that BDStyler draws from a text: the width of
    their outline (`disc.subtitle_outline`, `"thin"`, `"normal"` or `"thick"`) and their distance from the
    edge of the picture (`disc.subtitle_margin`, `"low"`, `"normal"` or `"high"`), whether a black box is
    drawn behind the text (`disc.subtitle_box`, `true` or `false`, experimental), and the family of their
    font (`disc.subtitle_font`, a text, empty for the usual font of the machine), optional fields too: a
    schema 5 file has the normal ones, no box and no font, the look that every disc had, and is written
    again with all four. It was the one bump of release 1.5: the fields that its other features add are
    optional with a default, and share it. Five of them belong to a subtitle track
    (`titles[].subtitle_tracks[]`): the `color` and the `size` of the track (`null`: the disc's), its
    `offset_ms` (whole milliseconds, `0`: positive delays the track, negative advances it, an hour either
    way at most), its `forced` flag (`false`, experimental) and its `keep_styles` (`false`, experimental; an
    ASS or SSA track keeps its colors and places). A file saved without them loads with the defaults and
    compiles to the disc it always did; a value of the wrong kind is refused with its path, and an
    `offset_ms` that is a whole number but out of range is refused with the path of the track and a message
    that names `offset_ms`. The [reference](../reference/project-file.md#subtitle-track) lists them.
  * **Schema 7** holds the effects of the elements
    ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)), optional fields too: a project
    without any looks the same. Every file saved by 2.0 (from 2.0.0rc1) or 2.1 says schema 7, whatever the
    project uses, so that every earlier version refuses it rather than open it and drop the effects.
  * **Schema 8** is the number of the release candidate 2.2.0rc1. It holds the pop-up menu of a title
    (`titles[].popup`, a menu or `null`), which the releases of 2.2 and 2.3 do not have: they open a file of
    that candidate when no title has a pop-up menu, and **refuse it when one has**, since they would drop the
    menu when the project was saved again. 2.4.0 opens every file of the candidate and keeps its menus
    ([the reference](../reference/project-file.md#the-files-of-220rc1)).
  * **Schema 9** (release 2.2.0) holds the pictures of the buttons, optional fields too: a button of a
    project that has none is drawn as a box, as before. A button has `style.image_path` (a picture for its
    three states), `style.image_fit` (`"cover"`, `"contain"` or `"stretch"`, how the picture fills the
    button) and, in each of its three states, `image_path` (the picture of that state, which wins over the
    shared one); a path is written like the others of the file, relative to the project when it is in its
    folder or below it, and is found again, relinked or reported missing with them
    ([Paths, and moving a project](#paths-and-moving-a-project)). Every file saved by 2.2.0 says schema 9,
    whatever the project uses, so that every earlier version refuses it rather than open it and drop the
    pictures. It is the one bump of release 2.2.0: the other fields that release adds are optional with a
    default, and share it. The [reference](../reference/project-file.md#button-style) lists them.
  * **Schema 10** holds the shape of the buttons, an optional field too: `style.shape`, `"rectangle"` (the
    default) or another of the shapes of the decorations, the same in the three states. A button of a
    project that has none is a rectangle, as before. Every file saved by 2.3.0 says schema 10, whatever the
    project uses, so that every earlier version, 2.2 included, refuses it rather than open it and drop the
    shapes.
  * **Schema 11** (release 2.4.0) holds the pop-up menu of each title (`titles[].popup`, experimental,
    [Menus in depth](04-menus-in-depth.md#pop-up-menus)): a menu written like those of the disc, or `null`,
    which a file without the field gets. Every file saved by 2.4.0 says schema 11, whatever the project
    uses, so that every earlier version refuses it rather than open it and drop these menus.
  * **Schema 12** (release 2.6.0) holds the discs on DVD: the values `"dvd5"` and `"dvd9"` of
    `disc.disc_type` (AVCHD, experimental). Every file saved by 2.6.0 says schema 12, whatever its disc, so
    that every earlier version refuses it.
  * **Schema 13** (release 2.7.0) holds the links of the texts to the names of the videos: the optional
    field `name_title_id` of a text element and of a button
    ([Templates](05-templates.md#names-of-the-videos)), absent or empty for a text that
    follows no name. Every file saved by 2.7.0 says schema 13, whatever the project uses, so that every
    earlier version refuses it rather than open it and drop the links.
  * **Schema 14** (release 2.8.0) holds the length of the clip of a menu (`menus[].clip_duration_ms`), the
    fades of its music (`fade_in_ms`, `fade_out_ms`), the length of the video behind it
    (`background.video_duration_ms`) and the box of a label apart from the picture of its button
    (`label_rect`), optional fields that a project without them does not need
    ([the reference](../reference/project-file.md#menu)). Every file saved by 2.8.0 says schema 14, whatever
    the project uses, so that every earlier version refuses it rather than open it and drop them.
  * **Schema 15** (release 2.11.0) holds the lists of titles played in a row (`title_ids`), the tracks chosen
    by language (`language`), **Resume playback** and the photo slideshows (`titles[].slideshow`, experimental)
    ([the reference](../reference/project-file.md#action)). Every file saved by 2.11.0 says schema 15,
    whatever the project uses, so that every earlier version, 2.10.6 included, refuses it.
  * **Schema 16** (the versions after 2.11.0) holds the outline and the shadow of the label of a button
    (`text_outline_width`, `text_shadow` and their fields in [the style of a button](../reference/project-file.md#button-style)),
    optional fields whose defaults draw nothing; and what follows a menu once it has been shown for its length
    (`menus[].end_action`, experimental). Every file saved by those versions says schema 16, whatever the project
    uses, so that every earlier version, 2.11.0 included, refuses it rather than open it and drop them.
* Identifiers (`id`) are 32 hexadecimal characters, colors are written `#RRGGBBAA` (the last two digits
  are the opacity), times are in milliseconds, positions and sizes in pixels of the menu.

### Paths, and moving a project

When a project is saved, the files kept **in its folder, or below it**, are written relative to it
(`videos/film.mkv`); the others keep their full path, and `saved_in` records the folder the project was
saved in.

When a project opens:

* a relative path starts from the folder where the project is now;
* a full path is kept if the file is there; otherwise it is looked for at the same place relative to the
  project as when it was saved: a project moved with its videos is found again, even on another drive or
  another system (`C:/…` becoming `/home/…`);
* a file still not found is listed in **Missing files**, where **Search a folder…** finds the files by
  their names in a folder you choose; a video found there for the background of a menu is measured again.

So keep the videos, pictures, subtitles and music of a project in its folder, or in folders inside it:
the whole folder can then be moved, copied to another computer or to a phone, and opened there.

## Importing a DVDStyler project (experimental)

Since 2.11.0, BDStyler can make a project from a DVDStyler project (a `.dvds` file): on the desktop with
**Import a DVDStyler project…** (the **Open** page of the **File** view, under **Open a project…**; the
command search; the **File** menu on macOS), or with
[`bdstyler-cli import-dvdstyler`](07-command-line.md#import-dvdstyler-a-project-from-a-dvdstyler-project-experimental).
It was written from DVDStyler's file format and has **never been tried on a project made with DVDStyler
itself**: check the menus, the buttons and the navigation before burning.

In the window, after the question about unsaved changes, choose the `.dvds` file. BDStyler offers to search
for the files that are missing, analyzes the videos and opens the result as a project not yet saved (the
`.dvds` file is never written), then lists, in **DVDStyler project import**, everything that it did not
convert as it was. Cancelling, or a file with neither a video nor a menu, keeps the open project.

What comes out:

* Each video file becomes a title named after it; a DVD title made of several videos becomes several titles,
  each going on to the next. The chapters are those of DVDStyler, else the file's; a video whose start was
  cut on the DVD (0.5 s or more) is burned whole, with a chapter there that the buttons jump to (not in a
  second or later video of a DVD title whose own chapters start further on: a note then says that the cut is
  not applied). SRT, ASS, SSA and WebVTT subtitle files become tracks; one whose name gives no language takes
  the one that the DVD gave it.
* Each menu keeps its background (color, picture or video), its music, its texts, pictures, rectangles and
  ellipses, and its buttons with their text or picture, colors, arrow keys and default button. A 4:3 menu sits
  in the middle of the 16:9 picture, between black bands. The DVD's "highlighted" color becomes the selected
  state and its "selected" color the activated one (a yellow border marks the selected button when the DVD
  showed no difference); a text button grows when the text would not fit.
* What the buttons and the ends of the videos do: play a title or a chapter, open a menu, play all, resume,
  choose a sound or subtitle track; what the disc starts with. A DVD "play all" button becomes **Play titles
  in a row**, from the DVD title that it starts to the last one of its titleset (of the disc when it played
  all titlesets), also when videos have buttons of their own, which play as they did on the DVD; when it
  covers a single DVD title, that title simply plays. In such a list, a video whose start was cut on the DVD
  plays from its beginning, and a note says so. A DVD "resume" button that goes nowhere else becomes **Resume
  playback** (experimental). A menu without a button that only led elsewhere (an intro) is left out; any
  other gets a **Back** button (**Play** on the main menu).
* The disc takes 25 images per second for PAL, 29.97 for NTSC, else 23.976, then the rate that suits the
  videos, as when they are added.

Not converted, and listed: slideshows, still pictures used as videos, files joined together (only the first is
taken), web addresses, an end cut, fades, crop and padding, video filters, "no transcoding", pauses, chapter
commands, separate audio files, commands before a title or a menu, how long a menu shows and what it does when
it ends, conditional scripts and registers, videos before or after a menu, menus over several video pages,
"remember last button", menu-level actions, animations, cuts of menu videos, rotation (except of shapes), SVG
drawings, scaling and skew, gradients (their first color stays), buttons that activate themselves, the
underlines and frames of buttons (a border or a color change instead), other subtitle formats, DVDStyler's
subtitle font and the DVD's encoding settings.

Paths are read as written (relative to the `.dvds` folder), else a file of the same name next to the `.dvds`
is taken. A background known only by its name is also looked for where DVDStyler is usually installed (these
folders were not checked on a computer with DVDStyler), and the list then advises copying it next to the
project. Nothing in the file is executed; a file larger than 10 MiB, too complex, or declaring a DOCTYPE or
XML entities is refused. The Android app does not import DVDStyler projects.

## The configuration folder

BDStyler keeps its own files in one folder:

| System | Folder |
|---|---|
| Windows | `%APPDATA%\BDStyler` |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler`, or `$XDG_CONFIG_HOME/bdstyler` |

The environment variable `BDSTYLER_CONFIG_DIR` replaces it: for a portable installation (BDStyler and its
settings on a USB stick), or to try something without touching your own settings.

```text
settings.json        the preferences
logs/                the journal
recovery/            the recovery copies
templates/           your templates, one .bdtemplate file each
template-links/      what your templates keep as links to your files, one .json file each
template-files/      the pictures and musics of the projects made from your templates
```

Uninstalling BDStyler leaves this folder in place; delete it by hand to remove everything.

### Preferences: `settings.json`

```json
{
  "format": "bdstyler-settings",
  "version": 1,
  "tools_dir": "C:/Tools/ffmpeg/bin",
  "language": "en",
  "recent_projects": ["C:/Movies/Summer Holiday/Summer Holiday.bdstyler"],
  "interface": null,
  "appearance": "system",
  "accent": "blue",
  "system_title_bar": false,
  "output_dir": "D:/Discs",
  "compile_iso": true,
  "names_file": "C:/Movies/titles.txt",
  "use_names_file": true,
  "burn_drive": "D:",
  "burn_speed": null,
  "burn_eject": true,
  "grid_step": 10
}
```

| Field | Meaning |
|---|---|
| `tools_dir` | the folder of ffmpeg and ffprobe; `null`: those found in the `PATH` |
| `language` | `en`, `fr`, `de`, `es` or `it`; `null`: the language of the system. Taken into account at the next start |
| `recent_projects` | the last ten projects opened or saved, the most recent first |
| `interface` | the interface chosen in BDStyler 1.x, `modern` or `legacy`, or `null`: BDStyler 2.0 has a single interface; it keeps the value as it found it, for a 1.x version that shares the preferences |
| `appearance` | the look of the interface: `system` (dark or light as the system is, and again when it changes; dark where the system says nothing), `dark` or `light`; `null`: `system` (it was `dark` in the betas of 2.0) |
| `accent` | the main color of the interface: `blue`, `teal`, `green`, `purple`, `pink`, `red`, `orange`, `graphite`, or a color `#rrggbb`; `null`: `blue` |
| `system_title_bar` | `true` keeps the title bar of Windows instead of the one that BDStyler draws (other systems always keep theirs); `false` by default. Taken into account at the next start |
| `output_dir` | the folder that **Compile disc** proposes its outputs in, as a complete path; `null` (the default): next to the project, else in the videos folder. While that folder is missing (a drive that is unplugged), it is kept and the outputs are proposed as if it were `null`, which the checks of the window say |
| `compile_iso` | "Also create an ISO image" as the person last chose it, in the window (kept when a compilation starts) or in **Preferences**; `true` by default |
| `names_file` | the list of the names of the videos chosen on the **New** page or with **Name the videos from a list**, as a complete path; `null`: none |
| `use_names_file` | whether a project made from a template takes the names of its videos from that list: the check box of the **New** page; `false` by default |
| `burn_drive` | the burner of the last burn, by its location (`D:`, `/dev/sr0`) or, when it has none, by its name; `null`: none yet. The burn window preselects it when it is still there |
| `burn_speed` | the speed asked for the last burn, in thousands of bytes per second (`17984` is 4× on a Blu-ray disc); `null`: automatic. Kept even when a disc does not offer it |
| `burn_eject` | whether the tray opens at the end of a burn; `true` by default |
| `grid_step` | the step of the grid of the menu editor, which is also the step its snapping falls back on: `5`, `10`, `20` or `40` pixels of the menu; `10` by default. Chosen with the **View** button of the status bar, **Grid step** |

BDStyler writes this file itself: **Preferences** sets the ffmpeg folder, the folder and the ISO image of
the compiled discs, the appearance, the main color, the title bar (on Windows) and the language, the star of
the **Compile disc** window sets the folder of the discs too, the **View** button of the status bar sets the appearance, the
main color and the grid step too, the recent projects follow your work, and the burn window saves its burner,
its speed and its ejection when a burn starts. The file is written atomically at each change; a file that is
missing, unreadable or partly wrong never stops BDStyler: what cannot be read takes its default value (a
`burn_speed` that is not a whole number above zero is the automatic speed, a `burn_eject` that is not
`true` or `false` is `true`, a `grid_step` that is none of 5, 10, 20 and 40 (a text, `20.5`, `true`) is 10).

Three things about the burn fields:

* They belong to the computer, not to a project: a `.bdstyler` file never carries a burner, and nothing
  about them changes the project format.
* Whether the disc is **verified** after a burn is deliberately *not* stored. A BD-R or a DVD±R is written
  once and its read-back is the only proof that it is good, so every burn window opens with the box ticked;
  unticking it lasts as long as that window. A `burn_verify` key that you add to the file is ignored (and
  dropped at the next write).
* The command line reads them only with `bdstyler-cli burn --saved-settings`: otherwise it takes the burner
  whose disc suits the image best ([`burn`](07-command-line.md#burn-burn-an-image)), at the automatic speed,
  and ejects, unless its options say otherwise, so that a script does the same thing every time.

The ffmpeg folder applies to the whole of BDStyler: it is put at the head of the `PATH` of the program, so
that the analysis, the encoding, `bdmvkit` and the programs that BDStyler starts all use the same ffmpeg.

### The journal

`logs/bdstyler.log` records what BDStyler did: its version and the system, the projects opened and saved,
the steps of each compilation as its dialog showed them, the burns, and the details of every unexpected
error. It grows to one megabyte, then becomes `bdstyler.log.1`, and so on up to `.3`; the oldest one goes.
`logs/crash.log` receives what Python could still say when BDStyler stopped for good (a crash in a
library, for instance).

The journal stays on the computer: **BDStyler never sends anything anywhere**. It contains the names of
your files and folders: read it before you attach it to a report. **Open the log folder**, on the **Help**
page of the **File** view, opens its folder.

### Recovery copies

While a project has unsaved changes, BDStyler writes a copy of it every minute, and before each
compilation, into `recovery/` — never over the project file itself: saving stays your decision. The copy is
removed when the project is saved, when its changes are given up, and when BDStyler closes normally.

A copy still there at the next start comes from a session that ended badly (a crash, a power cut, a killed
process): BDStyler offers it (**Project recovery**). A copy is a JSON file:

```text
{
  "format": "bdstyler-recovery",
  "saved_at": "2026-12-06T14:03:27",
  "project_path": "C:/Movies/Summer Holiday/Summer Holiday.bdstyler",
  "name": "Summer Holiday.bdstyler",
  "document": { … the project file, its paths written in full … }
}
```

`project_path` is `null` for a project never saved. Each running BDStyler holds a lock on its own copies:
only the copies of a session that no longer runs are offered, never those of a BDStyler still open. A copy
that cannot be read is left where it is, never deleted.

## Settings the interface does not show yet

One setting of the disc has no field in the desktop interface of BDStyler: the name of the disc. The
**Disc** tab of the Android application shows it; on a computer, change it in the project file. (The frame
rate of the disc, `disc.frame_rate`, has had a list in the **Compile disc** dialog since 1.3.0: see
[Video and audio](02-video-and-audio.md#the-frame-rate-of-the-disc). What the disc does when it is put in
has a box in the **Title** tab: [below](#what-the-disc-does-when-it-is-put-in).)

| Setting | Field | Default | Values |
|---|---|---|---|
| Name of the disc | `disc.volume_label` | `"BDSTYLER"` | any text; on the disc, letters A–Z, digits and `_`, 32 characters at most ([How a disc is built](01-how-a-disc-is-built.md#the-iso-image)) |

To change it safely:

1. Save the project and close it in BDStyler (or quit BDStyler).
2. Make a copy of the `.bdstyler` file.
3. Open the file in a plain-text editor (Notepad on Windows, for instance), change the value, and save it
   in UTF-8.
4. Open the project in BDStyler. If the file is no longer valid JSON, or a value has the wrong kind,
   BDStyler says where; put the copy back if needed.

A disc named after the wedding:

```json
"disc": {
  "volume_label": "OUR_WEDDING",
  …
}
```

The volume label can be checked without compiling: `bdstyler-cli validate` warns when it is changed for the
disc ([The command line](07-command-line.md)).

## What the disc does when it is put in

The **Play when the disc starts** box of a title (in the **Playback** section of its **Title** tab, and in
the right-click menu of the title) makes it the start of the disc, and unticking it puts back the main menu
([Menus in depth](04-menus-in-depth.md#main-menu-first-play-and-top-menu)). The project file takes what the
box does not offer: a start on a **chapter** of a title (the box of that title then shows ticked). Do as for
the volume label (steps 1 to 4 above) and give `first_play` the `id` of the title, taken from its entry in
`titles`, and the number of the chapter:

```json
"first_play": {
  "kind": "play_chapter",
  "title_id": "491a82817921474d9c694e6fa82186dd",
  "menu_id": null,
  "chapter_number": 2,
  "stream_number": null
}
```

`"kind": "jump_title"` plays the title from its start, as the box does. `"kind": "jump_menu"` with
`"menu_id": null` puts back the main menu, and with the `id` of a menu goes to that menu.

Next: [The command line](07-command-line.md).
