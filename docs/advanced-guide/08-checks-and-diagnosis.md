# 8. Checks and diagnosis

BDStyler checks a disc three times: before it is made, while it is made, and once it is finished. None of
these checks proves that a given player reads the disc: only that player does. They catch, before a disc
is burned, what can be known without one.

## Before: the checks of the Compile disc dialog

The **Checks** list of the **Compile disc** dialog — and `bdstyler-cli validate` — gathers:

* the **validation of the project**: titles without a video, chapters beyond the end of a video or at the
  same time, buttons outside their menu, buttons of a pop-up menu that overlap (in any menu, a button whose
  text is apart from its picture and overlaps another), arrows and actions that lead nowhere, missing files,
  menus without a button…
* the **plan of the disc**: what each video, sound track and subtitle track will become, and what will be
  lost on the way (a frame rate converted, an interlaced video deinterlaced, kept as fields (experimental) or left interlaced when you asked for it, a
  lossless track turned into AC-3, a copy refused);
* the **limits of the disc writer**: the frame rate of the disc, the size of the menus, the room left for
  the video **Fitted to the disc**;
* the **tools**: ffmpeg and ffprobe found, and an ffmpeg with x264 (`libx264`);
* the **outputs**: an empty or missing disc folder, an ISO image that can be written, the free space of
  their drives, and the size of the disc against the disc chosen.

An **error** (✗) blocks the compilation; a **warning** (⚠) does not, but says what will not be as you may
expect. Each message names the title, the menu or the button concerned. The
[reference](../reference/checks.md) lists every check with its message and what to do.

The titles of the **Titles & videos** list of the side panel show some problems as you work: the dot before
each one is green for a video that meets the Blu-ray rules, amber for one that does not (it will be
converted) or for a copy that you forced, red for a file without a video track or for a forced copy that the
disc cannot take (the compilation would stop at it) and gray for one not analyzed yet, and a slot still
waiting for its video says **(to choose)**. The tooltip of a title says it in words. And the
[simulation](../user-guide/en/08-trying-the-disc.md) plays the disc as its commands will: the best way to
check the navigation and the tracks before compiling.

## While the disc is made

* The videos are analyzed again just before they are encoded: a file changed since it was added is seen as
  it is now, and every chapter must start before the end of the picture as measured then.
* A copied video is examined picture by picture, and encoded after all if it breaks a rule
  ([Video and audio](02-video-and-audio.md#copy-without-re-encoding-experimental)).
* The subtitle streams are written by BDStyler, segment by segment, within the limits that the trials
  taught ([Subtitles](03-subtitles.md#the-pgs-stream)).
* Once the folder is written, its real size is compared with the disc chosen.
* The ISO image is read back block by block, and its SHA-256 computed.

## After: Diagnose a disc

**Diagnose a disc** in the **File** view (or with **Search for a command**, **Alt+Q**), **Diagnose the
disc** at the end of a compilation, and `bdstyler-cli inspect` read a finished disc back.

### The judges

The disc is written by `bdmvkit` and its image by `udfkit`. It is read back by **judges written
separately**, from the public descriptions of the formats and the reading order of libbluray, without
reusing the code of either library or of BDStyler's writer: a mistake shared by a writer and its own
reader would go unnoticed.

* **The files of a disc folder** — index, movie objects and their HDMV commands, PlayLists, clip
  information, transport streams, the IG streams of the menus — are read back and checked.
* **With a project** (**Compare with the open project**, `--project`), the disc is compared with what the
  project asks: the titles and their order, the chapters, the menus and their buttons, their positions,
  their three pictures, their neighbors, their destinations, the track settings, First Play and Top Menu.
  What the project expects is derived from the plan by code of its own, not by the writer: a mistake of the
  writer in reading the plan is not repeated by the judge.
* **Without a project**, the files are checked against one another: lengths, references, entry points.
* **An ISO image** has its UDF structures checked: the volume recognition sequence, the anchors at sectors
  256 and at the end, the volume descriptors, the partition maps (with the metadata partition), the
  integrity descriptor, and the checksum, CRC and location of each descriptor. The file system itself is
  not walked.

The diagnosis lists every check it made, not only those that failed. For the
[sample project](07-command-line.md#inspect-check-a-finished-disc), 130 checks, among them:

```text
index: 3 titles = 1 movies + 2 menus
First Playback: -> title 2 (expected 2)
title 1: 6 chapter marks (expected 6)
menu Main menu: picture held forever (still_mode=2)
menu Main menu / 'Play': selected object 1 of (400, 96), decodable
menu Chapters / 'Chapter 2': chapter 2 of title 1 -> PLAY_PL_PM (1, 2) (expected (1, 2))
clip 00001: EP table (31 entries) == real keyframes (31)
clip 00001: arrival times never go back
clip 00002: palette 0 of the buttons defines entries up to 254 (expected: 254 at most, 255 stays transparent)
BACKUP/index.bdmv identical to index.bdmv
```

### The sound tracks a movie keeps

When a movie keeps a DTS, a TrueHD or an LPCM sound (the **Original sound (experimental)** choice of an audio
track, [Keeping the original sound](02-video-and-audio.md#keeping-the-original-sound-experimental)), the
judges also read what the disc *says* each of its sound tracks is. They compare it with the plan, track
by track, for every sound track of that movie, the AC-3 ones included: **three more checks for the
movie**, one for each place that declares it.

* **the PlayList** (`.mpls`) and **the clip information** (`.clpi`): the PID, the coding type (AC-3,
  DTS, DTS-HD, TrueHD, LPCM) and the attributes — the channel arrangement and the sampling frequency — of
  each track. The first sound track is on PID 0x1100, the next ones follow;
* **the program table of the clip** (the PMT, inside the `.m2ts`): the PID and the stream type of
  each track. A player reads the type there, among other places, to know which decoder a track needs.

```text
title 1: MPLS: sound tracks (PID, coding type, attributes) 0x1100 0x81 0x61, 0x1101 0x82 0x61, 0x1102 0x80 0x64 (expected 0x1100 0x81 0x61, 0x1101 0x82 0x61, 0x1102 0x80 0x64)
title 1: clip 00001 CLPI: sound tracks (PID, coding type, attributes) 0x1100 0x81 0x61, 0x1101 0x82 0x61, 0x1102 0x80 0x64 (expected …)
title 1: clip 00001 PMT: sound tracks (PID, stream type) 0x1100 0x81, 0x1101 0x82, 0x1102 0x80 (expected …)
```

Here an AC-3 5.1, a DTS 5.1 and an LPCM 5.1 at 96 kHz: coding types 0x81, 0x82 and 0x80, attributes
0x61 (a 5.1 sound at 48 kHz) and 0x64 (a 5.1 sound at 96 kHz). A track in the wrong place, a wrong type or
rate, a missing or an extra track makes the check of that place fail and only that one, and the line
says what was found and what was expected. These checks only judge what a disc *declares*: that a
player plays a DTS, a TrueHD or an LPCM track is not something they can say (the sound of a kept track is
experimental and has been tried on one player only, and a TrueHD on none). A disc whose sound tracks are all AC-3, which is
every disc made without that choice, gets none of these checks: its report is the one it always was.

### The tracks a movie starts with

The judges run the commands of the disc as a player would, registers and conditions included: before any
choice, then after each button that chooses a track, which the disc remembers. They find which sound and
subtitle tracks each movie starts with, and judge each one **twice**: by the number that the commands ask
for, as libbluray takes it, and by the first track that the PlayList lists, which a set-top player such as
the LG BD350 plays or shows whatever the number
([How a disc is built](01-how-a-disc-is-built.md#commands)).

### Titles in a row, languages and Resume

Since 2.11.0, when the disc is compared with a project that uses them, the judges also run:

* a button that plays [titles in a row](04-menus-in-depth.md#titles-played-in-a-row) to the end of the last
  movie; a movie that another button starts afterwards (or that the disc or **Top Menu** starts) must then
  end as it does alone (`the movie ends as alone, after a list`);
* a button that chooses a [language](04-menus-in-depth.md#sound-and-subtitles-chosen-by-language) as one that
  chooses a number: the movies that it starts and those started afterwards must play the first track of that
  language (`sound in fre`, `subtitles in eng`);
* on a disc that [resumes](04-menus-in-depth.md#resume-playback-experimental) (experimental): only the
  objects that play a movie may ask to be suspended, the jumps to a menu must keep the movie that is left, and
  **Resume playback** must go back to it with its tracks, and do nothing when there is none (the lines start
  with `resume:`).

A disc that uses none of them gets the report it always did. As everywhere, this is what the commands ask of
a player, not what a given player does.

### The pop-up menus

When a movie has a [pop-up menu](04-menus-in-depth.md#pop-up-menus) (experimental, since 2.4.0) and the disc
is compared with its project, the judges look for the menu where a player does, and run its buttons:

* **is it there, and whole?** In every PlayList that plays the movie, the menu must be the IG stream of a
  sub-path of type 3, whose clip holds nothing else, and nothing may forbid the pop-up key. That clip must
  hold one whole menu, which says of itself that it is read before the movie starts, waits for the key, and
  has no time-out. The menu must start at a time of the movie, let the arrows, OK and the pop-up key do their
  work, and none of the buttons that a key reaches may act by itself;
* **is it the menu of the project?** Its buttons are counted, and compared with those of the plan: their
  positions, their pictures, their neighbors, the one selected first. No two may overlap, nor have the same
  number or the same number key; an arrow must lead to a button of another group, or nowhere; what is drawn
  around them must do nothing and be out of reach of the arrows. The second button, hidden behind that of a
  chapter ([How a disc is built](01-how-a-disc-is-built.md#pop-up-menus-experimental)), must have its place and
  its pictures, be out of reach of the keys, put it back and close the menu;
* **what does each button do?** Its commands are run in each of these PlayLists, where a track does not
  always have the same place: the tracks chosen, the subtitles shown or hidden, the chapter, reached without
  the movie being started again, and the menu, which must close. They are run twice: as far as a set-top
  player runs them, nothing after the jump to a chapter nor after the end of the menu, the hidden button then
  doing its part; and to their end, as VLC runs them, without the hidden button, which another key can keep
  from running there. Both must come to the same. A command that a button has no reason to run there is a
  fault too: another page or another button selected, a button of another group shown or hidden, a value read
  from a register that the button has not set. The choice must then be the one that the next movies start
  with, and the tracks that the button does not choose must be there what they would have been without it.

```text
title 1: PlayList 00001: its pop-up menu is the IG stream of a sub-path (clip 00006)
title 1: PlayList 00001: lets the pop-up key work
title 1: clip 00006: one whole pop-up menu, read before the movie starts (out_of_mux, popup, epoch_start)
title 1: clip 00006: 37 buttons, no number and no number key given twice
title 1: clip 00006: each arrow leads to a button of another group, or nowhere
title 1: clip 00006: 4 relays, each behind its button, that no key reaches
pop-up menu of title 1: 12 buttons (expected 12)
pop-up menu of title 1 / 'English': plays sound track 2, leaves the subtitles as they are
pop-up menu of title 1 / 'English': the menu closes
pop-up menu of title 1 / 'English': the same in the 6 PlayLists of the movie
pop-up menu of title 1 / 'English': sound track 2 kept by the movies
pop-up menu of title 1 / 'English': the tracks that it does not choose stay as they are in the next movies
pop-up menu of title 1 / '2': goes to chapter 2, the movie not started again
```

On such a disc, a movie without a pop-up menu must have none (`title 2: no pop-up menu`). A disc without any
gets no line about them. Without a project, the report only says which movies have such a menu, on the line
of their PlayList, after the chapters and the tracks.

### libbluray

Then libbluray, the library that VLC, Kodi and many players use, opens the disc through `ffprobe
bluray:`, if your ffprobe was built with it (the "full" builds of gyan.dev for Windows are). It lists
only the titles of at least three minutes, and reads the longest: a short test disc shows no title there,
which is not a problem.

### What no check can prove

* that a given set-top player reads the disc: players differ, and some refuse what the format allows;
* that a burned disc reads well in every drive: the burn compares the disc with the image in the burner
  that wrote it;
* that the picture and the sound are good: the judges read structures, not pictures;
* that a DVD (AVCHD) disc is right as an AVCHD disc: the judges read it as they read a Blu-ray disc, and look
  neither at the version of its navigation files, nor at their extension data, nor at its rates.

For that, the [qualification disc](../QUALIFICATION.md) exercises every feature of BDStyler on a set-top
player with a checklist, and [Compatibility and limits](10-compatibility-and-limits.md) says what was
tried, on what.

Next: [The burning engine](09-burning-engine.md).
