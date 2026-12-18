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
| “*name*” has two chapters less than two pictures apart (*time* and *time*): the disc would keep only one, and the chapter buttons would go to the wrong place. Move them apart or remove one. | On the disc a chapter starts on a picture: two chapters on the same picture are one. Two pictures are 83 ms at 23.976 frames per second, 80 ms at 25 and 67 ms at 29.97. |
| The first chapter of “*name*” (*time*) is less than two pictures after the start of the video, where the disc always starts a chapter: only one of the two would remain, and the chapter buttons would go to the wrong place. Put it at 0 or remove it. | The disc always has a chapter at the very start of a title, whether the project has one there or not. |
| A chapter of “*name*” goes past the end of the title. | Delete that chapter, or move it before the end. A title whose duration is not known (0) is not checked here: the build checks it against the video itself. |
| “*name*”: subtitle file “*path*” cannot be found. | Put the file back, or remove the track and add the file again from where it is now. |
| “*name*”: stream *number* is not an audio track of the analyzed file. | The file has changed since it was analyzed: **Analyze again**, then choose its audio tracks again. |

### Menus

| Message | What to do |
|---|---|
| Menu “*name*” has no visible button: a disc menu needs at least one. | Add a **Button**, or show a hidden one, or delete the menu. |
| The menu “*name*” is *width* × *height*, the disc is *disc width* × *disc height*: convert it to the format of the disc (its elements are moved and resized). | The menu is not the size of the disc: all the menus of a disc have the size of its video format, 1920 × 1080 or, experimentally, 1280 × 720. Click **Convert to the disc format** in the properties of the menu (one undo step: the rectangles, the size of the letters, the outlines, the corners and the guides are scaled by 2/3 or 3/2). Changing the video format of the disc in the **Compile** window converts all the menus at once. |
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
| … the target title does not exist. | The title was deleted: choose another action. For **Disc startup:**, in a project saved by an earlier version, tick **Play when the disc starts** on any title, then untick it: the disc starts on the main menu again (deleting the title or the menu that starts the disc no longer leaves such a start). |
| … the target menu does not exist. | The menu was deleted: choose another action. For **Disc startup:**, do the same as for a title. |
| … there is no menu to go to. | The action goes to the main menu, and the project has no menu. Add a menu; or, for a disc without menus, tick **Play when the disc starts** on a title and give every title an **At the end** that goes to no menu (see [Menus in depth](../advanced-guide/04-menus-in-depth.md#main-menu-first-play-and-top-menu)). |
| … chapter *number* requested, “*name*” only has *count*. | Choose a chapter that exists, or add chapters to the title. |
| … audio track number missing. | Choose the number of the audio track in the action, or another action. |

### What the computer lacks

| Message | What to do |
|---|---|
| Missing: “ffmpeg” (install ffmpeg, then set its folder in the Preferences or add it to the PATH). | See [Installing ffmpeg](../user-guide/en/02-installing.md#installing-ffmpeg). The same for “ffprobe”. |
| Missing: the “bdmvkit” Python library (pip install "bdstyler[bdmvkit]"). | Only when BDStyler runs from its source code: install it as the message says. |
| No ISO image: Missing: the “udfkit” Python library (pip install "bdstyler[udfkit]"). | The same; it stops only the ISO image, not the disc folder. |

| This “ffmpeg” cannot measure loudness: it lacks the filter “*name*”. | Only when **Normalize the volume** is ticked (since 1.3.0): the compilation stops, before anything is encoded, when it starts to measure the sound. Use an ffmpeg that has the `ebur128` filter (a full build has it), or untick the box. See [Loudness normalisation](../advanced-guide/02-video-and-audio.md#loudness-normalisation). |

### What the disc cannot hold

| Message | What to do |
|---|---|
| Frame rate of *rate* fps not supported (23.976, 25 or 29.97 only). | Choose 23.976, 25 or 29.97 for the disc ([the frame rate of the disc](../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc)). A project file can hold another rate (24, for instance, that the Android editor of 1.2.0 and the versions before it offered); `bdstyler-cli compile --frame-rate 25` writes it at one of the three. |
| Menu “*name*” at *width*×*height*: only 1920×1080 is supported. | As above, for the size of the menus: the same two ways to convert a menu. |
| Frame rate of *rate* fps not supported (23.976, 50 or 59.94 only). | The disc is a 720p disc (`video_format` is `"720"` in the project file, or `--video-format 720` of the command line) and its rate is one of a 1080 disc, 25 or 29.97. Choose 23.976, 50 or 59.94 ([720p discs](../advanced-guide/02-video-and-audio.md#720p-discs-experimental)): changing the format of a project does it for you (25 becomes 50), and `--video-format 720` of the command line takes the rate of the new table before `--frame-rate` is applied. |
| Menu “*name*” at *width*×*height*: only 1280×720 is supported. | The same for the size of the menus of a 720p disc: **Convert to the disc format** in the properties of the menu, or choose the video format again in the **Compile** window, which converts every menu. |
| Frame rate of *rate* fps not supported on a 720p disc. | Told when a 720p disc is written at a rate that its table does not hold, whatever the way the plan was made. Choose 23.976, 50 or 59.94. |
| The pop-up menu is not supported yet on a 720p disc. · Menu “*name*”: an animated background is not supported yet on a 720p disc. | What a 720p disc does not write yet (experimental): the pop-up menu and the video background of a menu. Take them off, or write the disc at 1080. |
| “*name*”: the forced copy of the video is impossible (*reasons*). Untick “Force the copy (at your own risk)” for the video to be re-encoded, or fix what prevents it. | The title is set to **Copy without re-encoding** with **Force the copy (at your own risk)** ticked, and the disc cannot take that video as it is: the *reasons* are those of the warning “the video cannot be copied” ([the picture of a title](#the-picture-of-a-title)): another codec, size, scan type or frame rate than the disc's, a title that is not analyzed or has no video track, a deinterlacing that is asked for (**Always deinterlace**; **Native 1080i** too, but only for a video that is not interlaced). When the video is the format of a disc that is not the project's, the last reason names the disc: “the disc must be 720p at 50 fps, to be set in the compile window”. A forced copy is made or the compilation stops (since 1.4.1): the video is not encoded in its place. Untick the box to have it re-encoded, choose a disc of the format of the video (a 1280 × 720 video wants a 720p disc, at its rate), or change the setting. The same sentence stops the compilation when the clip, once written, cannot go onto the disc as it is: two chapters that fall on the same key picture, a clip that does not start on an IDR picture and whose first picture cannot be made one (the reason is told: “does not start with an IDR picture, and its first picture could not become one: *reason*”), a picture of another size than the disc's, a clip that ffmpeg cannot make. The title reads **✗ forced copy impossible** in the lists of titles for what the plan can tell (a title that is not analyzed reads **? not analyzed**, and one that has no video track **✗ no video track**; the error is the same). |
| “*name*”: the sound that is kept leaves less than 4 Mbit/s for the picture (the stream of a disc carries 48). | The title keeps sounds (LPCM, DTS) whose rates add up to more than the stream of a disc can hold beside a picture: the picture of an encoded title is held to what the sound leaves of the stream (at most 40 Mbit/s, as it always was), and below 4 Mbit/s the disc is not written. Set one of the sounds back to automatic, or keep fewer of them. Six channels at 192 kHz in 24 bits already take 27.6 Mbit/s, a DTS-HD Master Audio track up to 24.5 Mbit/s (its rate is the estimate of 1.5 times the one that the file gives, or 24.5 Mbit/s without one). |
| “*name*”: audio track *number* of *file* can no longer be kept as it is (*reason*). Analyze the title again. | Told when the writing starts, before anything is encoded: the file has changed since its analysis (a DTS that is now another kind, a lossless sound whose rate, depth or channels are not the same, a track that has gone), so that the sound of the plan would be declared wrongly. **Analyze again** the title and check what it keeps. |
| The installed “bdmvkit” library cannot write a 720p disc: it lacks *names*. | The version of `bdmvkit` that is installed is not the one that BDStyler is pinned to, and does not hold what a 720p disc needs. Install the pinned version (`pip install "bdstyler[bdmvkit]"`); nothing is written. |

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
| Disc at *rate* fps: the format declares it as 1080i (whole pictures are flagged as interlaced); experimental, tried in part on a single player. | Only for a disc at 25 or 29.97 fps (never at 23.976): the writer records such a disc as 1080i, whatever the titles are, so that a player that does not accept it is possible. Such discs, at 25 and at 29.97, were played in part on one player (a Panasonic DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles, with no delay; the checklist has not been run). Nothing to do: it is told once for the disc, and does not stop the compilation. Choose 23.976 fps in the **Frame rate** list to avoid it. See [Real 1080i](../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental). |
| 720p disc: experimental, tried in part on a single player, at 50 fps (1280×720 progressive at 23.976, 50 or 59.94 fps, menus in 1280×720). An interlaced source is deinterlaced picture by picture: its motion keeps its original rate, it does not become 50p. | Only for a 720p disc (`video_format` is `"720"` in the project file), told once for the disc. A 720p disc at 50 fps was played in part on one player (a Panasonic DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles, with no delay; the checklist has not been run); 720p at 23.976 and at 59.94 was not tried on a player. An interlaced video is not turned into 50p or 59.94p: each picture keeps the motion of its own rate and is shown twice. See [720p discs](../advanced-guide/02-video-and-audio.md#720p-discs-experimental). |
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
| *rate* fps converted to *disc rate* fps for the disc: *what is done*. | The video is not at the frame rate of the disc, so pictures are dropped (a faster video) or shown twice (a slower one); the sound, the chapters and the subtitles do not move. *What is done* gives the numbers: how many pictures a second, one in how many, and whether the pictures that stay are evenly spaced ("one picture in two dropped at regular intervals, half of the positions of the motion are lost", "only one picture of the source in 4 is kept, at regular intervals", "pictures dropped at a rate of 1 a second (one in 24), a slight jerk each time") or move by uneven steps ("moving on by 2 or 3 pictures of the source in turn; uneven steps of motion, visible judder"). A video whose average rate is far from the one its file announces (a phone or a screen recording, which writes a picture only when something moves) says instead: “variable frame rate (*average* fps on average) converted to *disc rate* fps for the disc: each picture of the disc shows the picture of the source that is closest in time; pictures are repeated or dropped, without a pattern (uneven steps of motion).”: no picture is chosen in advance for it, because a count of pictures would not keep the motion of a video whose pictures do not come at regular times. A progressive video at a whole multiple of the rate of the disc (50 on 25, 59.94 or 60 on 29.97, 100 on 25) whose title was analyzed before 1.3.0 has no average rate: the plan cannot tell a steady video from a variable-rate one, chooses no picture itself and leaves the choice to the rate filter, which in a Matroska file can move by uneven steps of 1, 2 and 3 pictures (a visible judder; the same material in an MP4 or a transport stream is regular). The warning then says: “about one picture of the source in 2 is kept, but the choice is left to the rate filter (the average frame rate of the source is not known) and can go by uneven steps, with a possible judder; analyze the file again for a choice at regular intervals.” **Titles › Analyze again** gives the average, and the regular sentences above. A video that is 0.2 % from the rate of the disc (24 on 23.976, 30 on 29.97) says "one picture dropped every 42 s or so, imperceptible" (24 on 23.976; every 33 s or so for 30 on 29.97). On a disc at 25 or 29.97, a progressive video at twice its rate (50 on 25, 59.94 or 60 on 29.97) also says: "The “Native 1080i (experimental)” choice of the title keeps all of the motion." Choose the frame rate of most of your videos in the **Frame rate** list of the dialog. See [how a video at another frame rate is converted](../advanced-guide/02-video-and-audio.md#how-a-video-at-another-frame-rate-is-converted). |
| interlaced source, deinterlaced when encoding (bwdif). | As it says: the **Deinterlacing** choice of the title is on **Automatic** (or **Always**) and the analysis found the video interlaced. See [Video and audio](../advanced-guide/02-video-and-audio.md#interlaced-videos). |
| deinterlacing forced: the source is not announced as interlaced (slight loss of vertical sharpness). | The title is set to **Always deinterlace** (a file whose flag is wrong, or that was not analyzed): each picture loses a little vertical sharpness. Set it back to **Automatic** if the video is progressive. |
| interlaced source, encoded without deinterlacing (combing may be visible). | The title is set to **Do not deinterlace** and its video is interlaced: set it back to **Automatic** for a clean picture. See [Video and audio](../advanced-guide/02-video-and-audio.md#interlaced-videos). |
| native 1080i, the fields of the source are kept (*first field* first): experimental, tried in part on a single player. | The title is set to **Native 1080i (experimental)** and every condition is met (disc at 25 or 29.97 fps, 1920 × 1080 video of the same rate, 4:2:0, interlaced with a known field order). The video is written as real 1080i, nothing is deinterlaced. Played in part on one player at 25 fps (a Panasonic DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles, with no delay; the checklist has not been run); native 1080i at 29.97 was not tried on a player. See [Real 1080i](../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental). |
| *rate* fps converted to *disc rate* fps for the disc: real fields, 1080i: *n* positions of motion a second, the top field first; experimental, not tried on a player. | The title is set to **Native 1080i (experimental)**, the disc is at 25 or 29.97 fps and the video is progressive at twice that rate (50 on 25, 59.94 or 60 on 29.97, within 0.4 %). Each picture of the video becomes one field, nothing is dropped, and the video is written as real 1080i; the title has no other note about its rate or its fields. The size, the colors and the format of the video do not matter: they are fitted before the fields are made. See [Real 1080i](../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental). |
| native 1080i impossible (*reasons*): the video is treated as in the automatic mode. | The title is set to **Native 1080i (experimental)** and a condition is not met. The reasons, separated by semicolons: *disc not specified*; *disc at N fps, 25 or 29.97 fps needed* (the only reason given when the disc is not at 25 or 29.97 fps); *720p disc: native 1080i only exists at 25 or 29.97 fps on a 1080 disc* (the only reason given on a 720p disc, whatever the video: a 720p disc has no fields); for an interlaced video, *title not analyzed*, *order of the fields unknown (analyze the file again)*, *picture of W×H, 1920×1080 needed*, *source at N fps, the disc is at M fps*, *colors in F, 4:2:0 needed* (or *color format unknown*); for a progressive video, *source at N fps: a disc at M fps needs a progressive source at 2M fps or an interlaced one at M fps*, *source frame rate unknown, the disc is at M fps*, *source frame rate irregular (A fps on average for N announced)* (a variable-rate video: its pictures do not come at the rate that would make the fields) or *average frame rate of the source unknown (analyze the file again)* (a file analyzed before 1.3.0). The title is then deinterlaced if the analysis says it is interlaced, and left as it is otherwise. Change what the reason says, or choose another **Deinterlacing**. |
| compliant video, but re-encoded: copying it as is is an experimental option of the title. | Nothing to do; **Copy without re-encoding (experimental)** would be faster and lossless. |
| video copied without re-encoding (*format*) — experimental, to be checked on a player. Its chapters will go onto the nearest key pictures; if the check of the copy refuses it, it will be re-encoded. | As it says; *format* is the row of the table of what a copy takes (since 1.3.0): “1920×1080 progressive at 23.976 fps”, “1440×1080 progressive (pixels 4:3) at 23.976 fps”, “1920×1080 interlaced at 25 fps” or “at 29.97 fps”, “1280×720 progressive at 23.976 fps” (or 50, or 59.94). **Only the first has been played by a player**; the others have not been tried on any. For an interlaced video the warning adds “The fields of the source are kept” and says that a refused copy will be re-encoded as the deinterlacing of the title asks (the title then has none of the notes about its deinterlacing or its fields, which only an encoding has). The check of the copy itself, picture by picture, is made when the disc is written, and a refusal is among the warnings that the compilation ends with ([the copy and its rules](../advanced-guide/02-video-and-audio.md#copy-without-re-encoding-experimental)). When the title keeps an LPCM or DTS sound that is heavy, the check also holds the peak rate that the copy announces to what the sound leaves of the stream of the disc (it is 40 Mbit/s otherwise): “peak rate of *n* Mbit/s announced (*limit* at most with the sound kept as is)”, and the video is re-encoded. |
| forced copy of the video, without re-encoding (*format*) — experimental, at your own risk: the checks of the level, of the reference frames, of the HRD, of the slices and of the key pictures are skipped, and a player may refuse it. Its chapters will go onto the nearest key pictures; two chapters on the same key picture will stop the compilation. If the video starts with an I picture that is not an IDR picture, that picture becomes an IDR picture without re-encoding (the pictures that precede it on the screen are dropped); if that is impossible, the compilation stops. | The title is set to **Copy without re-encoding** with **Force the copy (at your own risk)** ticked (since 1.4.0), and the disc takes the video. When the analysis found something against a copy (the level, the profile, the sampling, the bit rate…, the shape of the picture: “4:3 picture (16:9 expected)”, “picture shape not given (16:9 expected)”), the message ends with “Checks of the analysis skipped: *reasons*.”; for an interlaced video it adds “The fields of the source are kept.” The clip itself is examined when the disc is written: only what the disc declares (the size of the picture, a first picture that is, or can be made, an IDR picture) can stop a forced copy, and what the examination finds against the other checks is told afterwards: “forced copy of the video, in spite of what the check of a copy finds against it (*reasons*)”. The title reads **⚠ forced copy** in the lists of titles. |
| the video cannot be copied (*reasons*), it will be re-encoded. | The reasons say what does not fit the disc. For a title whose copy is forced, the same reasons stop the compilation instead (the error “the forced copy of the video is impossible”, above), and the reasons end with the disc to choose when the video is the format of another disc than the project's (“the disc must be 720p at 50 fps, to be set in the compile window”). *copy limited for now to H.264 in …* lists the formats that the disc takes, from the table: on a 1080 disc “1920×1080 progressive at 23.976 fps, 1440×1080 progressive (pixels 4:3) at 23.976 fps, 1920×1080 interlaced at 25 or 29.97 fps”, on a 720p disc “1280×720 progressive at 23.976, 50 or 59.94 fps”; a video of the other format is refused, which is how a 720p video on a 1080 disc and a 1080 video on a 720p disc go (a disc has one format). *24 frames per second: the disc does not declare them* is the 24p video, which `bdmvkit` has no format for. Then the shape of the picture (*16:9 expected*; *picture shape not given* for an anamorphic video whose pixels are not stated), *frame rate of N fps, the disc is at M fps* (a copy is made only at the rate of the disc: a 25 fps interlaced video on a 25 disc, not on a 23.976 one), “deinterlacing requested” when the title is set to **Always deinterlace**, and “native 1080i requested” when it is set to **Native 1080i** and the video is progressive or not analyzed (an interlaced video that the copy accepts is copied with its fields: that is what the choice asks for). A video that ffprobe reads as progressive but whose pictures are flagged interlaced (the 25 and 29.97 discs of BDStyler itself) is refused as *progressive frame rate 25 not allowed at 1920×1080*; a video coded as separate fields is only seen once the clip is made. The sound has no part in any of this: it is copied or converted by its own rules. |
| “*name*”: to keep the copy all the same, tick “Force the copy (at your own risk)” in the title panel. | The copy of a title that is not forced was refused (the warning above, or after the examination of the clip when the disc is written), and forcing it would lift every reason that the examination sees: the message says where the box is (the Android application, which has none, does not say it). It is not told when the reason is the disc itself (another format or frame rate), a filter that is asked for, two chapters on the same key picture (counted as they would be once the pictures that lead the first one are left out) or a first picture that cannot be made an IDR picture: the box would not help. It is a look, not a promise: for a video that starts on an I picture that is not an IDR picture, the look at the head of the clip covers its first 64 pictures, and a refusal found later in the clip (a gap in the numbers of the pictures, a second set of parameters, a difference found by the check by decoding) still stops the forced copy, with its own reason and nothing left on the disk. |
| “*name*”: *n* chapter(s) on an I picture that is not an IDR picture (open GOP); not tried on a player. · “*name*”: the video was copied a second time, with the parameter sets (SPS, PPS) repeated at its key pictures so that each of its chapters has a key picture of its own [and its first picture can become an IDR picture]; not tried on a player. | Notes of the compilation about a video **copied** without re-encoding whose key pictures are not all IDR pictures. A chapter goes on a key picture that a decoder can start from: an IDR picture, or an I picture that opens a GOP of an open-GOP stream (x264's `open-gop`) when it carries a recovery point SEI message and the parameter sets (SPS, PPS) ahead of it; a P picture, an I picture without the message or without the sets takes no chapter. The first note counts the chapters that sit on the second kind of picture, which no player was tried with. The second note says why the copy was made a second time: because two chapters would have shared a key picture (the I pictures of the open GOPs lacked the sets, which is the first wording), because the first picture of a forced copy has none ahead of it and cannot become an IDR picture without them (a film cut before its first IDR picture, from a Matroska or MP4 file: the second wording, “so that its first picture can become an IDR picture”), or both (the third). The chapters are the reason where the I pictures of the open GOPs lacked the sets (x264 writes them once into a Matroska or MP4 file, and ffmpeg puts them back ahead of IDR pictures, and from its version 7.1 of pictures that carry a buffering period message): the clip was made a second time with the sets written once ahead of every key picture, examined again, and kept because it holds the same pictures with a delimiter ahead of each, no set written twice or lost, and nothing else changed. The second copy is made when nothing else keeps the copy from the disc at the level of a forced copy, and also, for a copy that is not forced, when the checks that a forced copy skips refuse it (it then tells whether **Force the copy** would keep it, and the video is encoded after it). When it is not kept, or when two chapters share a key picture all the same, the copy is refused (or stops the compilation if it is forced) with “the chapters at *time* and at *time* would fall on the same key picture” followed by how many key pictures the video has where a chapter can go and the largest gap between two neighbours (or that it has only one), the number of I pictures that cannot take a chapter for want of the message or of the sets, and why the sets could not be repeated. Move or delete one of the chapters, or choose a video with a key picture closer. A forced copy of a video that does not start on an IDR picture is refused for this before its first picture is converted, so that nothing is rewritten and no second copy is made for nothing (the numbers are those of the clip as the conversion would make it, whose first picture is a key picture of its own); a video whose key pictures lack the parameter sets is still copied a second time first, for the sets may part the chapters. |
| “*name*”: the video started with an I picture that is not an IDR picture; that picture became an IDR picture, without re-encoding (*n* picture(s) dropped, picture numbers redone *up to the next IDR picture, at t s* / *over the whole video, which has no other IDR picture*); not tried on a player. | Note of the compilation of a **forced** copy (since 1.5.0) whose video starts on an I picture that is not an IDR picture: a film cut in the middle of a group of pictures by a tool that cuts without encoding (x264’s `open-gop` leaves such pictures at every key point). A disc starts a clip on an IDR picture (its first chapter is there), so the clip is rewritten (`bdmv/idr_start.py`) after ffmpeg has copied it and before the arrival times are corrected: the slices of the first picture become IDR slices, the pictures that follow it in the stream but precede it on the screen, up to 16, are dropped (they refer to what the cut removed), and the numbers of the pictures that follow are made again up to the next IDR picture, or to the end of the video when there is none, so that pictures that stay are the very pictures of the source and nothing is decoded or encoded. The result is checked by decoding up to 15 seconds of both clips, and the examination of the clip then goes on as for any copy. The note says how many pictures were dropped and up to where the numbers were made again. A copy that is not forced is not rewritten: it is refused (“does not start with an IDR picture”), and the video is encoded, as it always was. The rewriting reads the clip and writes a new one beside it before it replaces it: it needs the room of one more copy of the clip in the work folder, and takes about a second for every 40 to 70 MB where the numbers of the whole video are redone. Not tried on a player. |
| “*name*”: the forced copy of the video is impossible (does not start with an IDR picture, and its first picture cannot become one: *reason*). | The video starts on an I picture that is not an IDR picture and the module could not make it one, so the compilation stops (the sentence of the error above). The reason is the module’s: CAVLC data that would have to be shifted by a number of bits that is not a multiple of 8 (which is what x264 writes without `cabac`), a video flagged as interlaced (coded as fields, in MBAFF, or whole frames that are only flagged, as BDStyler itself writes at 25 and 29.97), a gap in the picture numbers, a leading picture that a picture which stays refers to, more than one set of parameters, parameter sets that are missing ahead of the first picture (in which case the copy with the sets repeated, above, is tried first), or a decoder that shows a difference in the pictures it checked. The clip is deleted and nothing is left on the disk; untick the box to have the video re-encoded. |
| “*name*”: the forced copy of the video is impossible (its first picture is an IDR picture, but the first transport packet does not say that a player may start there (the random access indicator is missing)). | The video starts on an IDR picture, but the first packet of its clip lacks the random access indicator, so the examination does not take the clip for one that starts on an IDR picture. Nothing is wrong with the picture and the module has nothing to convert; the indicator is not set for the video, so the copy is refused, forced or not (a copy that is not forced gets the same reason in “copy of the video refused after examination”, is re-encoded and is not advised to tick the box). The clip is deleted and nothing is left on the disk. |

### The sound of a title

| Message | What it means |
|---|---|
| “*name*” has not been analyzed: the audio will be encoded as stereo AC-3. | Analyze the title (**Analyze again**). |
| “*name*”: audio track *number* (*description*) will be converted to *channels*-channel AC-3 (lossy). | A lossless track (TrueHD, DTS-HD MA, FLAC, PCM…) becomes Dolby Digital, as every track that is not AC-3. Told only for a lossless sound that really is converted: a track that is kept (below) says nothing of the kind. |
| “*name*”: audio track *number* is kept as *sound* — experimental, never tried on a player. | The track is set to **keep** (`audio_mode` of the track in the [project file](project-file.md#audio-track)) and is a lossless sound that the disc takes as Blu-ray LPCM: *sound* gives the arrangement, the depth and the rate, such as “LPCM 5.1 24 bits 96 kHz”. It is written bit for bit, at the rate and the depth of the source, with no resampling, and takes room from the picture: see the peak rate below. The sound is encoded, so it is padded with silence like any other and lasts as long as the video. The message of 1.3.0 says “never tried on a player”; one player has played such a track since ([QUALIFICATION §5](../QUALIFICATION.md)). |
| “*name*”: audio track *number* is copied as *sound* — experimental, never tried on a player. A copy is not completed with silence: if this sound is shorter than the film, it stops before the end. | The track is set to **keep** and is a DTS: it is copied as it is and declared to the disc as DTS, DTS-HD High Resolution or DTS-HD Master Audio, as its profile says. Only a DTS with its profile known is copied (**Analyze again** gives it), and never DTS Express, E-AC-3 or TrueHD. The message of 1.3.0 says “never tried on a player”; one player has played such a track since ([QUALIFICATION §5](../QUALIFICATION.md)). |
| “*name*”: audio track *number* (*description*) cannot be kept (*reason*); it will be converted to AC-3 *channels* channels. | The track is set to **keep** and the format of the disc does not take its sound as it is: the track is converted to AC-3 as if it were automatic. The *reason* is one of: *mono track: the disc would declare it as stereo*; *channel layout “…”: Blu-ray LPCM cannot carry it* (2.1, 3.1, 4.1, 5.0 with back channels, 6.0, 6.1, hexagonal…: ffmpeg would drop or remix a channel); *n channels with no known layout* (only 2, 6 and 8 channels are taken without a layout: **Analyze again**); *sample rate of … kHz: Blu-ray LPCM needs 48, 96 or 192 kHz* (44.1 and 88.2 kHz are not resampled), *DTS without the HD extension is at 48 kHz*, *DTS-HD needs 48, 96 or 192 kHz*; *n channels at 192 kHz: Blu-ray LPCM carries 6 at most at that rate*; *sample depth unknown: analyze the file again*, *floating-point samples*, *n-bit samples* (above 24 bits); *7.1 at 24 bits: ffmpeg's pcm_bluray encoder writes wrong samples* (always refused, whatever the version of ffmpeg); for a DTS, *unknown DTS variant*, *DTS Express*, *DTS 96/24*, *n channels (7.1 at most)*; and for any other codec (AAC, E-AC-3, an AC-3 the disc does not take…) the reason that the analysis gives for converting it. A lossless sound that is refused is also told to be converted *with a loss*, as above. |

These messages are the project's. Once the disc is written, a **diagnosis** of it (**Diagnose a disc…**,
`bdstyler-cli inspect`) also reads back what the disc *declares* for each sound track of a movie that keeps a
DTS or an LPCM sound: three more checks for that movie, which name the place that disagrees, if one does. A
disc whose sound tracks are all AC-3 has none of them. See [what the judges
check](../advanced-guide/08-checks-and-diagnosis.md#the-sound-tracks-a-movie-keeps).

### The volume of the disc

Told only when **Normalize the volume** is ticked in the **Compile disc** dialog (`disc.normalize_loudness` in
the [project file](project-file.md#disc), since 1.3.0): a disc without it says none of these. See
[Loudness normalisation](../advanced-guide/02-video-and-audio.md#loudness-normalisation). The first three are
told by the checks before the compilation (and by `bdstyler-cli validate`); the others during it, among the
warnings of the compilation.

| Message | What it means |
|---|---|
| “*name*”: audio track *number* (*description*) would be copied as it is; to set its volume to -23 LUFS, it is encoded again as *layout* AC-3 at *rate* kb/s, with a small loss. | `title.audio_reencoded_loudness`. The track is a Dolby Digital sound that follows the rules, which a disc without the setting copies as it is; a copy cannot be adjusted, so it is decoded and encoded again as AC-3, with a small loss of quality, at the **AC-3 bit rate** of the disc. Untick the box to copy it again, or set the track to keep its sound to leave it as it is. |
| … ; its channel layout changes from *source* to *layout*. | The same, for a track of 1, 3, 4 or 5 channels: a sound that is encoded is written as 5.1 from six channels and as stereo below, so it becomes stereo. |
| “*name*”: the volume of audio track *number* (*sound*) is not set: a sound kept as it is is never touched, so this track keeps the level of its file and the disc will not be even for it. | `title.audio_not_normalized`. The track keeps its original sound (a DTS copied, an LPCM track, or a Dolby Digital track set to keep): the volume is only set by encoding, and this sound is not encoded. It stays at the level of its file. |
| The volume of *the track or the menu music* is not set: *why*; the sound is encoded with no gain, at the level of its source. | The sound could not be measured, so it gets no gain and keeps its own level: it is silent, or too quiet (under -70 LUFS) or too short (under about 400 ms) to be measured; its format changes while it plays; or ffmpeg could not read it, which the message says. It is still **encoded**: a Dolby Digital track that the checks announced as encoded again (first rows) is not put back to a copy, since that was decided before the measure. It never makes the compilation fail. |
| The volume of *the track or the menu music* is set to *x* LUFS and not to -23: a larger gain would push its peaks above -2 dBTP. | A sound with sharp peaks is given the largest gain that keeps its true peak at -2 dBTP, and no more: it ends under the target, at the level said. |
| The volume of *the track or the menu music* is set to *x* LUFS and not to -23: this sound is so quiet that it would be raised by 30 dB at most. | A very quiet sound is raised by 30 dB, the most that BDStyler applies, and reaches the level said. |

A sound that lands within 0.5 LU of the target is not mentioned. The level was verified by software
measurement (ffmpeg's `ebur128` meter, about 1 LU of precision) and not tried on a player.

### The subtitles of a title

The message begins with `“title”:`.

| Message | What it means |
|---|---|
| “*file*” is not an SRT file: subtitle track ignored. | Convert it to SRT ([Subtitles](../advanced-guide/03-subtitles.md)). |
| unknown subtitle track #*number* (title not analyzed yet): ignored. | Analyze the title (**Analyze again**). |
| subtitles #*number* (*description*): ASS colors, fonts and positions are not kept (text, italics, bold, top or bottom of the picture only). | As it says. |
| PGS subtitles #*number* made for a *width*×*height* picture: not burned (scaling them is not available yet). | Picture subtitles of another size: use a text version of them, if you have one. |
| PGS subtitles #*number* made for a *width*×*height* picture, the disc is *disc width*×*disc height*: not burned (scaling them is not available yet). | The same on a 720p disc: only picture subtitles made for 1280×720 are copied, and the usual ones are 1920×1080. Use a text version of them: it is drawn for the picture of the disc. |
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
