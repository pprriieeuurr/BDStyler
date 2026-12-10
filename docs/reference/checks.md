# Checks

Before it compiles a disc, BDStyler checks the project: in the **Compile disc** dialog, and with
`bdstyler-cli validate` ([the command line](../advanced-guide/07-command-line.md)). This page lists every
message of these checks, as the interface in English shows it, and what to do. In the messages, *name*,
*label*, *title*… stand for the name of the menu, the text of the button, the name of the title.

* An **error** (✗) stops the compilation: the **Compile** button of the dialog stays off, and
  `bdstyler-cli compile` stops before writing anything. On the command line, each one begins with
  `Error:`.
* A **warning** (⚠) does not: the disc is made, but something will not be as the project asks. On the
  command line, `Warning:`.

The checks of a finished disc (**Diagnose a disc…**, `bdstyler-cli inspect`) are another matter: see
[Checks and diagnosis](../advanced-guide/08-checks-and-diagnosis.md).

## Errors

### The project and its titles

| Message | What to do |
|---|---|
| The project contains no title to burn. | **Add videos…**. |
| “*name*” has no video yet: choose one or remove this title. | **Choose the video…** of the title, or **Remove the empty slots**. |
| The video of title “*name*” cannot be found (*path*): reopen the project to look for it in a folder. | The video was moved, renamed or deleted, or its drive is not plugged in. Reopen the project: BDStyler offers to look for it in a folder. |
| The designated main menu no longer exists. | **Set as main menu** on one of the menus. It can happen in a project file edited by hand. |
| “*name*” has two chapters at the same time. | In the **Title** pane, delete one of them. |
| A chapter of “*name*” goes past the end of the title. | Delete that chapter, or move it before the end. |
| “*name*”: subtitle file “*path*” cannot be found. | Put the file back, or remove the track and add the file again from where it is now. |
| “*name*”: stream *number* is not an audio track of the analyzed file. | The file has changed since it was analyzed: **Analyze again**, then choose its audio tracks again. |

### Menus

| Message | What to do |
|---|---|
| Menu “*name*” has no visible button: a disc menu needs at least one. | Add a **Button**, or show a hidden one, or delete the menu. |
| The menu “*name*” is *width* × *height*: only 1920 × 1080 menus can be burned. Choose 1920 × 1080 in its properties, then rearrange its elements. | As it says: a menu of another size cannot be burned yet. |
| The default button of “*name*” no longer exists. | In the properties of the menu, choose another **Default button**. |
| “*label*” extends beyond the *width*×*height* frame of menu “*name*”. | Move the item or make it smaller, so that it fits inside the menu. |
| “*label*” points to a button that is not in this menu. | **Automatic button navigation**, or choose its neighbors again in its properties. |
| The thumbnail of “*label*” refers to a deleted title. | In the properties of the button, choose another title for its thumbnail. |
| Menu “*name*”: the music file “*path*” cannot be found. | Put the file back, or choose the music of the menu again. |
| Duplicate identifier: *identifier* | Two items of a menu have the same identifier: this happens only in a project file edited by hand. Give one of them another identifier. |

### Actions

The action of a button, of the end of a title, or of the start of the disc. The message begins with
`Button “label”:`, `End of title “name”:` or `Disc startup:`.

| Message | What to do |
|---|---|
| … the target title does not exist. | The title was deleted: choose another action. |
| … the target menu does not exist. | The menu was deleted: choose another action. |
| … there is no menu to go to. | The action goes to the main menu, and the project has no menu. Add a menu; or, for a disc without menus, make the disc start on a title (see [Files and settings](../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)). |
| … chapter *number* requested, “*name*” only has *count*. | Choose a chapter that exists, or add chapters to the title. |
| … audio track number missing. | Choose the number of the audio track in the action, or another action. |

### What the computer lacks

| Message | What to do |
|---|---|
| Missing: “ffmpeg” (install ffmpeg, then set its folder in the Preferences or add it to the PATH). | See [Installing ffmpeg](../user-guide/en/02-installing.md#installing-ffmpeg). The same for “ffprobe”. |
| Missing: the “bdmvkit” Python library (pip install "bdstyler[bdmvkit]"). | Only when BDStyler runs from its source code: install it as the message says. |
| No ISO image: Missing: the “udfkit” Python library (pip install "bdstyler[udfkit]"). | The same; it stops only the ISO image, not the disc folder. |

### What the disc cannot hold

| Message | What to do |
|---|---|
| Frame rate of *rate* fps not supported (23.976, 25 or 29.97 only). | Choose 23.976, 25 or 29.97 for the disc. A rate of 24 can be chosen only on Android, by mistake: see [Compatibility and limits](../advanced-guide/10-compatibility-and-limits.md#known-problems-of-110). |
| Menu “*name*” at *width*×*height*: only 1920×1080 is supported. | As above, for the size of the menus. |

### Where the disc is written

These come when the compilation starts, from the folder and the image chosen.

| Message | What to do |
|---|---|
| The disc folder must be a full path: “*path*”. | Give a full path. |
| “*path*” is a file, not a folder. | Choose a folder. |
| The folder “*path*” is not empty: choose an empty or new folder. | BDStyler never writes over what a folder holds. |
| The ISO image must be a full path: “*path*”. | As for the folder. |
| The image “*path*” already exists. | Choose another name, or delete the old image first. |
| Files of the image “*name*” already exist next to it. | The `.sha256` and `.manifest.json` files of an older image: move or delete them. |
| The ISO image cannot be written inside the disc folder. | Choose another place for the image. |

## Warnings

### The disc

| Message | What it means |
|---|---|
| Volume name “*name*” replaced with “*label*” (A–Z, 0–9 and _, 32 characters at most). | The name that a computer shows for the disc. Nothing to do, unless you want another one. |
| The volume of “*path*” has only *free* free; depending on the encoding, the compilation may need up to *needed*. | Free some room, or choose another drive for the disc folder. |
| Video fitted to the BD-25: *rate* on average, below the *floor* advised for high definition. The picture will be degraded: choose a BD-50, or spread the titles over several discs. | Too much video for the disc: see [Video and audio](../advanced-guide/02-video-and-audio.md). |
| Video fitted to the BD-50: *rate* on average, below the *floor* advised for high definition. The picture will be degraded: spread the titles over several discs. | The same, on a BD-50. |

### Menus and buttons

| Message | What it means |
|---|---|
| Button “*label*” cannot be reached with the remote. | No arrow leads to it from the default button: **Automatic button navigation**, or set its neighbors. |
| “*label*” names itself as its own neighbor. | An arrow that stays on the button: choose another neighbor, or none. |
| Button “*label*” hidden: it is neither burned nor selectable. | As it says; show it if it should be there. |
| Button “*label*”: only the first destination is kept (a disc button makes a single jump). | Only in a project file edited by hand. |
| Menu “*name*”: video backgrounds are not burned yet, the background color is used. | Choose a color or a picture for the background. |
| Menu music: an experimental feature, read back by software and little tried on a player so far. | Try the disc on your player ([Menus in depth](../advanced-guide/04-menus-in-depth.md)). |
| Menu “*menu*”: background image “*image*” cannot be found; the background will be a plain color. | Put the picture back, or choose it again. |
| Menu “*menu*”: background image “*image*” cannot be read (damaged file or unknown format); the background will be a plain color. | Save the picture again as PNG or JPEG. |
| Menu “*menu*”: image “*image*” cannot be found; an “Image not found” marker will be burned in its place. | Put the picture back, or choose it again. |
| Menu “*menu*”: image “*image*” cannot be read (damaged file or unknown format); an “Image not found” marker will be burned in its place. | Save the picture again as PNG or JPEG. |

### Sound and subtitles chosen by a button

The message begins with `Button “label”:`. The disc remembers the **number** of the track chosen, for every
title played afterwards ([Menus in depth](../advanced-guide/04-menus-in-depth.md)).

| Message | What it means |
|---|---|
| audio track no. *number* requested, but the title it plays only has *count*. | Choose a track that the title has. |
| audio track no. *number* requested, but no title has that many (*count* at most). | The same, for a button that only chooses. |
| audio track *number* does not exist in “*title*”, which then plays its first track. | Some titles have fewer tracks: they play their first one. |
| the disc remembers the number of the track, not its language, and audio track *number* is not the same everywhere: “*track*” in “*title*”, “*other*” in “*other title*”. | Put the tracks in the same order in every title, if the button chooses a language. |
| subtitles no. *number* requested, but the title it plays only has *count*. | Choose a track that the title has. |
| subtitles no. *number* requested, but no title has that many (*count* at most). | The same, for a button that only chooses. |
| subtitle track *number* does not exist in “*title*”, which then keeps its “at start” subtitles. | Some titles have fewer subtitle tracks. |
| the disc remembers the number of the track, not its language, and number *number* is not the same everywhere: “*track*” in “*title*”, “*other*” in “*other title*”. | As for the sound. |
| choosing the audio without specifying the subtitles turns them off on some players (libbluray); add “Choose subtitles” to it. | As it says. |

And for the end of a title or the start of the disc: *where*: **an audio/subtitle setting on its own is
ignored (no destination).** — such an action must also go somewhere: a title, a chapter or a menu.

### The picture of a title

The message begins with `“title”:`.

| Message | What it means |
|---|---|
| *rate* fps converted to *disc rate* fps for the disc (frames duplicated or dropped: motion may judder). | See [the frame rate of the disc](../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc). |
| interlaced source, deinterlaced when encoding (bwdif). | As it says: the **Deinterlacing** choice of the title is on **Automatic** (or **Always**) and the analysis found the video interlaced. See [Video and audio](../advanced-guide/02-video-and-audio.md#interlaced-videos). |
| deinterlacing forced: the source is not announced as interlaced (slight loss of vertical sharpness). | The title is set to **Always deinterlace** (a file whose flag is wrong, or that was not analyzed): each picture loses a little vertical sharpness. Set it back to **Automatic** if the video is progressive. |
| interlaced source, encoded without deinterlacing (combing may be visible). | The title is set to **Do not deinterlace** and its video is interlaced: set it back to **Automatic** for a clean picture. See [Video and audio](../advanced-guide/02-video-and-audio.md#interlaced-videos). |
| native 1080i, the fields of the source are kept (*first field* first): experimental, not tried on a player yet. | The title is set to **Keep the fields (experimental)** and every condition is met (disc at 25 or 29.97 fps, 1920 × 1080 video of the same rate, 4:2:0, interlaced with a known field order). The video is written as real 1080i, nothing is deinterlaced. See [Real 1080i](../advanced-guide/02-video-and-audio.md#real-1080i-keeping-the-fields-experimental). |
| native 1080i impossible (*reasons*): the video is treated as in the automatic mode. | The title is set to **Keep the fields (experimental)** and a condition is not met. The reasons, separated by semicolons: *disc at N fps, 25 or 29.97 fps needed*; *title not analyzed*; *source not announced as interlaced*; *order of the fields unknown (analyze the file again)*; *picture of W×H, 1920×1080 needed*; *source at N fps, the disc is at M fps*; *colors in F, 4:2:0 needed* (or *color format unknown*). The title is then deinterlaced if the analysis says it is interlaced, and left as it is otherwise. Change what the reason says, or choose another **Deinterlacing**. |
| compliant video, but re-encoded: copying it as is is an experimental option of the title. | Nothing to do; **Copy without re-encoding (experimental)** would be faster and lossless. |
| video copied without re-encoding — experimental, to be checked on a player. Its chapters will go onto the nearest IDR pictures; if the check of the copy refuses it, it will be re-encoded. | As it says. |
| the video cannot be copied (*reasons*), it will be re-encoded. | The reasons name what does not fit the disc: H.264 1080p at 23.976 fps only, 16:9, the frame rate of the disc, and for the sound 48 kHz, 5.1 channels and 640 kb/s at most; and "deinterlacing requested" when the title is set to **Always deinterlace**, or "native 1080i requested" when it is set to **Keep the fields**: a copy goes through no filter and keeps the coding of the file. |

### The sound of a title

| Message | What it means |
|---|---|
| “*name*” has not been analyzed: the audio will be encoded as stereo AC-3. | Analyze the title (**Analyze again**). |
| “*name*”: audio track *number* (*description*) will be converted to *channels*-channel AC-3 (lossy). | A lossless track (TrueHD, DTS-HD MA, FLAC, PCM…) becomes Dolby Digital, as every track that is not AC-3. |

### The subtitles of a title

The message begins with `“title”:`.

| Message | What it means |
|---|---|
| “*file*” is not an SRT file: subtitle track ignored. | Convert it to SRT ([Subtitles](../advanced-guide/03-subtitles.md)). |
| unknown subtitle track #*number* (title not analyzed yet): ignored. | Analyze the title (**Analyze again**). |
| subtitles #*number* (*description*): ASS colors, fonts and positions are not kept (text, italics, bold, top or bottom of the picture only). | As it says. |
| PGS subtitles #*number* made for a *width*×*height* picture: not burned (scaling them is not available yet). | Picture subtitles of another size: use a text version of them, if you have one. |
| subtitles #*number* (*description*): this format is not converted to PGS yet, track ignored. | DVD or television subtitles: see [Subtitles](../advanced-guide/03-subtitles.md). |
| more than 32 subtitle tracks: the extra ones are ignored. | The most that a Blu-ray title holds. |

### Chapters

| Message | What it means |
|---|---|
| The chapters of “*name*” are not sorted. | Only in a project file edited by hand: the disc puts them in order. |

## The lines that are not problems

Under the messages, the dialog and `bdstyler-cli validate` say how the video will be encoded and how much
room the disc will take:

* **Video:** standard quality, constant (CRF 19); high quality, constant (CRF 17); fitted to the disc, with
  its average rate; or copied as is, without re-encoding (experimental).
* **Size:** the most that the disc can take, "enough to fit" on the disc chosen, or "perhaps more than" it
  holds — then the real size is checked at the end, and the "Fitted to the disc" video would fit for sure.
  Past 90 % of the room of the disc chosen, the line is marked ⚠ instead of ✓ and followed by a line that
  says: *No disc filled close to its capacity has been burned yet: keep some margin.*

## The size gauge

The **size gauge** of the main window ([The window](../user-guide/en/04-the-window.md#the-size-gauge)) is
shown as a text, "≤ 18.4 GB / BD-25", and a bar; its tooltip repeats these lines — **Size**, **Video**, what
"Fitted to the disc" would give when the size may be too much, the quality floor, the caution above — for
the project as it is, without waiting for the **Compile disc** dialog. It computes the same numbers. When
it has none, it reads **Size unknown** and its tooltip says why:

| Message | What to do |
|---|---|
| The size is unknown: the project cannot be compiled yet. *reason* | The reason is the first problem that stops the plan, one of the [errors](#errors) above: a title without a video, a menu without a button… Fix it. |
| The size is unknown: the length of a title or of a menu music is not known yet. Analyze the videos. | **Analyze again** the titles marked ? or ○; choose the music of a menu again if its length could not be read. |
| Nothing is left for the “Fitted to the disc” video: everything else (sound, subtitles, menus, copied videos) already fills a *disc*. | Choose a BD-50, or take tracks, subtitles or menu music out. The bar is red. |
| Video fitted to the *disc*: *rate* on average. (after a size that may be too much) | What **Fitted to the disc** would give: the average rate of the video, if you choose it. |
| No disc filled close to its capacity has been burned yet: keep some margin. | The size is above 90 % of the room of the disc: the bar is amber. |
