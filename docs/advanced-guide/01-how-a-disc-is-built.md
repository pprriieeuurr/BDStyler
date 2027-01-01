# 1. How a disc is built

## From the project to the disc

The **Compile disc** dialog and `bdstyler-cli compile` go through the same steps:

1. **Checks.** The project is validated, then translated into a *plan*: the disc described in numbers —
   titles, chapters, tracks, menus, buttons and their destinations —, without Qt and without any disc
   library. What cannot go on the disc stops here, with a message
   ([Checks and diagnosis](08-checks-and-diagnosis.md)).
2. **Menu pictures.** Each menu is drawn at 1920 × 1080 (1280 × 720 on a 720p disc, an experiment) by the
   painters of the editor itself, so what
   the editor shows is what is burned: one background picture (the background, and every visible element
   that is not a button, flattened in stacking order) and three pictures for each button (normal,
   selected, activated). The pictures of the buttons of a menu share one palette of 254 colors
   ([Menus in depth](04-menus-in-depth.md)). The pop-up menu of a title is drawn the same way, on a
   transparent picture instead of a background.
3. **Subtitles.** Each subtitle track made of text — a subtitle file (SRT, ASS, SSA or WebVTT), or a text
   track of the video — is drawn screen by screen and written as a PGS stream (`.sup`); a PGS track of the
   video keeps its pictures, and is extracted and given the same timestamps when the disc is written; a
   picture track of a DVD or a TV recording is decoded, scaled onto the picture and written as a PGS stream
   too (experimental, since 1.5.0) ([Subtitles](03-subtitles.md)).
4. **Clips.** Each movie is encoded by ffmpeg and x264 into a Blu-ray transport stream (`.m2ts`), with
   its sound and its subtitles, or its video is copied as it is ([Video and audio](02-video-and-audio.md)).
   This is the long part, with real progress for each movie.
5. **Disc folder.** `bdmvkit` writes the navigation (the index, the movie objects and their commands,
   the PlayLists, the clip information files) and the clips of the menus, whose Interactive Graphics (IG)
   streams carry the buttons. BDStyler completes some of its commands while it writes
   ([below](#commands)), and adds the clips of the pop-up menus itself once the rest is there
   ([below](#pop-up-menus-experimental)).
6. **Arrival time stamps.** Each 192-byte packet of a clip starts with a 30-bit *arrival time stamp*
   (ATS) on the 27 MHz clock, which a set-top player uses to pace its buffers (a software player ignores
   it). ffmpeg writes values that follow the position of the packet in the file, not time: BDStyler sets
   each one from the clock references (PCR) of the clip, interpolated between two of them.
7. **ISO image**, if asked. `udfkit` writes the image in UDF 2.50 with a metadata partition, the file
   system that a BD-ROM requires; BDStyler then reads the whole image back and computes its SHA-256.

Steps 1 and 2 run in the thread of the interface and are quick. The rest runs in a worker thread, from a
copy of the project, while the **Compile disc** dialog shows the progress; closing the dialog offers to
stop the compilation. **Cancel compilation** stops at once, except during step 5, a single call of
`bdmvkit`, which stops at its end. With music in a menu, step 5 also encodes the clip of that menu,
without progress: about a quarter of the length of the clip. A menu with a video behind it (since 2.8.0,
experimental) is encoded in that step by BDStyler's own run of ffmpeg, which shows its progress and can be
stopped ([Menus in depth](04-menus-in-depth.md#a-video-behind-a-menu)).

A compilation that fails or is canceled removes everything it wrote, read-only folders included; what
cannot be removed all the same (a file still open) is named in its message. It never deletes a file that
it did not write. An ISO image that fails after a complete disc folder leaves the folder in place: hours
of encoding are never lost for an image, and an image that would not find room enough is not even
started.

## What the disc holds

```text
DISC/
├── BDMV/
│   ├── index.bdmv            the titles, First Play and Top Menu
│   ├── MovieObject.bdmv      the commands of every title and menu
│   ├── PLAYLIST/00001.mpls…  one for each movie (and its copies, below) and each menu
│   ├── CLIPINF/00001.clpi…   one for each clip: its streams and its entry points
│   ├── STREAM/00001.m2ts…    the clips: movies, menus and pop-up menus
│   ├── AUXDATA/  BDJO/  JAR/  META/      empty
│   └── BACKUP/               copies of index.bdmv, MovieObject.bdmv, PLAYLIST/ and CLIPINF/
└── CERTIFICATE/
    └── BACKUP/               empty
```

Every disc that BDStyler makes is an **HDMV** disc: its menus are IG streams and its navigation is made
of HDMV commands. There is no Java (BD-J) on it: every Blu-ray player runs HDMV, and nothing needs to be
signed.

### Titles

* The **movies** are titles 1 to *n*, in the order of the project. Each one is a clip and a PlayList,
  whose *marks* are its chapters. A chapter at 0:00 always exists on the disc: if the project does not
  start with one, it is added, and the chapter numbers that the buttons ask for are shifted to match.
* The **menus** are titles too, numbered after the movies, the main menu first. A menu is a PlayList of
  a clip that holds its background picture on screen, or plays the video behind it, with an IG stream for
  its buttons. A menu with neither music nor video is a clip of one second whose last picture stays on
  screen; a menu with music is a clip as long as its music, repeated to last at least five minutes
  ([Menus in depth](04-menus-in-depth.md#music)). Since 2.8.0, a menu with a video behind it has a clip of
  its video ([A video behind a menu](04-menus-in-depth.md#a-video-behind-a-menu)), and a length can be chosen
  for a menu that has music or a video.
* **First Play**, what the disc does when it is put in, shows the main menu — or plays a title: the one
  that has **Play when the disc starts** ticked, such as the movie of a project made from the **Direct
  play** template ([Menus in depth](04-menus-in-depth.md#main-menu-first-play-and-top-menu)). When that
  title ends, the disc goes where its **At the end** says. **Top Menu**, the key of the remote, shows the
  main menu; on a disc without a menu, it plays the first movie.

These menus are *always-on* menus, each in a title of its own. A movie can have a *pop-up* menu too
(experimental, since 2.4.0): the **Pop-up Menu** key of the remote shows it over the movie. It is not a
title of the disc, but a small clip that the PlayList of the movie names
([below](#pop-up-menus-experimental)). During a movie that has none, that key has nothing to show.

### Streams

Each clip carries its streams under fixed identifiers (PID): the video at `0x1011`, the sound tracks from
`0x1100` (track 1) on, the subtitle tracks from `0x1200` on, the buttons of a menu at `0x1400`. Track *n*
of a title is the *n*-th row of the **Disc** column of its **Title** tab.

### The video format

A disc has one video format, and the files of the disc say it where a player reads it: `index.bdmv`, every
clip information file and every PlayList declare it in one byte of a video attribute, the **video format** in
its high half and the **frame rate code** in its low half. A 1080 disc says 6 (1080p) at 23.976 (code 1), or 4
(1080i) at 25 and 29.97 (codes 3 and 4): `0x61`, `0x43`, `0x44`. A **720p** disc (experimental, played in part on
one player at 50 fps only, the checklist not run: [720p discs](02-video-and-audio.md#720p-discs-experimental)) says 5, with the code 1 at 23.976,
6 at 50 or 7 at 59.94: `0x51`, `0x56`, `0x57`. The IG stream of each menu declares the size of its plane,
1280 × 720 on such a disc, and the clip of a menu has the size and the rate of the movies. On a 720p disc,
BDStyler's own checks read these places back with a reader that shares no code with the writer, and name
each place that says another format ([the checks](../reference/checks.md)); a 1080 disc has
never had its format judged, only the plane of its menus.

### An AVCHD disc on a DVD (experimental)

When the disc of the project is a DVD-5 or a DVD-9 (since 2.6.0), the folder is written as above, with its
movies and menus held to the limits of AVCHD ([Video and audio](02-video-and-audio.md#avchd-discs-on-dvd-experimental)),
then, once every file is there, `bdmv/avchd.py` makes it an AVCHD disc:

* `index.bdmv`, `MovieObject.bdmv`, the PlayLists and the clip information files, and their copies in
  `BACKUP/`, say version `0100` (a Blu-ray says `0200`);
* `index.bdmv` gets the **extension data** of AVCHD, 408 bytes that name a maker, a fixed recording date and
  one PlayList, that of the first movie, after the template that tsMuxeR writes;
* the folders that only a Blu-ray has, `BDJO`, `JAR` and `META`, which are empty, are removed; `AUXDATA` and
  `CERTIFICATE/BACKUP` stay.

The names stay those of a Blu-ray (`index.bdmv`, `00001.m2ts`; the short names of camcorders belong to memory
cards), and the ISO image is UDF 2.50 as for a Blu-ray. libbluray opens such a disc. **No player was tried**,
and BDStyler's own judges do not look at what sets AVCHD apart. A file that is not what `bdmvkit` writes stops
the compilation ([the checks](../reference/checks.md#what-the-disc-cannot-hold)).

### Commands

What the buttons and the titles do is written in `MovieObject.bdmv` as HDMV commands:

* a button sets the sound and subtitle tracks that it chooses, then makes **one jump** — it plays a
  title, from its start or from a chapter, plays a list of titles, shows a menu or resumes playback — or
  stays in its menu. Only the first jump of its list is kept, and the checks say so when there are more;
* at the end of a movie, its object goes where **At the end** says: a menu, another title, or nowhere
  (the playback stops).

`bdmvkit` writes these commands. BDStyler completes them while the disc is written, for things that
`bdmvkit` 0.8.0 does not do: the tracks chosen in a menu and the button chosen in it are remembered and,
since 2.11.0, titles are played in a row, tracks are chosen by their language and playback is resumed. A disc
that uses none of these three is written as it was before them.

**The tracks chosen in a menu are remembered.** `bdmvkit` alone starts every movie with its own **At
start** subtitles, or none: a track chosen in a menu would be lost as soon as a movie starts, unless the
button that starts it chose it. BDStyler adds:

* a button that chooses subtitles also writes its choice into a general-purpose register of the player,
  GPRM 100;
* every movie, as it starts (from a button, an end action or a chapter), shows what that register holds
  instead of its own **At start** subtitles: none after **Choose subtitles › Off**, the track of that
  number if the movie has it, otherwise its own setting;
* the sound track is kept the same way, in GPRM 102, on a disc where a button chooses a track after the
  first one of a movie: every movie that has that track plays it.

The registers hold 0 when the disc is put in: until a button chooses, a movie starts with its own **At
start** subtitles and the sound track that the player picks by itself (usually the first).

Since 2.11.0 a button can choose a [language](04-menus-in-depth.md#sound-and-subtitles-chosen-by-language)
instead of a number: a command cannot ask a player for a language, so the register then holds a value of the
language (from `0x2000` up, which no track number takes), and each movie, as it starts, looks for its own
first track of that language.

Two details come from the trials on a set-top player, an LG BD350:

* that player turned the subtitles on or off as asked, but always showed the **first** track that the
  PlayList lists, whatever number the commands asked for, and it played the first sound track listed the
  same way. So, for a track after the first one — chosen in a menu or shown at start —, the movie plays a
  **copy of its PlayList that lists that track first**, and the commands ask for track 1: the number and
  the place agree. A copy is the same PlayList (same clip, same chapters) with its tracks in another
  order; the audio and subtitle keys of the remote still go through all of them, the chosen ones first;
* libbluray hides the subtitles when a command asks for a sound track alone: a movie therefore asks for
  its sound track before it sets its subtitles.

**The button chosen in a menu with music stays chosen.** When its music ends, a menu plays its PlayList
again, and a player that starts an IG stream again selects a button anew: the default button of the page,
if the page names one. The LG BD350 went back to it each time the music started again, whatever button
had been chosen. The page of such a menu therefore names no default button (`0xFFFF`), and the object of
the menu selects the default button once, as the menu opens; afterwards, the player keeps the button
chosen last (PSR 10). This correction, made in 1.0.0, has not been played on that player yet. A menu with a
video behind it (since 2.8.0, experimental) starts its clip again in the same way, and keeps the button too.

**Titles played in a row** (since 2.11.0, [Menus in depth](04-menus-in-depth.md#titles-played-in-a-row)). A
button that plays a list writes the number of its list into GPRM 103 (a button that plays one title writes 0).
Each movie of a list, once it has played, looks at the register and, while it holds its list, goes on to the
next movie; the last one clears it and does what its own **At the end** says. The First Play clears it (a
player may keep its registers when it starts again).

**Resume playback** (since 2.11.0, experimental,
[Menus in depth](04-menus-in-depth.md#resume-playback-experimental)). A player can keep one movie object
suspended, with its position, and give it back with the command `RESUME`; `bdmvkit` never uses it. On a disc
with such a button:

* only the objects that play a movie say that they may be suspended (`resume_intention_flag`), so that the
  **Top Menu** key suspends a movie and not a menu;
* menus are reached without leaving the title (`JUMP_OBJECT`), which keeps the suspended movie, and a button
  of a pop-up menu that opens one suspends the movie (`CALL_TITLE 0` for the Top Menu, `CALL_OBJECT` for
  another menu);
* the numbers of the sound and subtitle tracks, which the player does not keep and a menu may change, are
  saved in GPRM 105 and 106 as the movie is left, and set again by the button;
* GPRM 104 says whether there is a movie to resume: the button compares it, then jumps to an object added
  after all the others, which restores the tracks and resumes.

A player has to suspend a movie for the **Top Menu** key, keep it while the menus are shown, and take a call
from a pop-up menu. libbluray does, in BDStyler's tests; **no set-top player has been tried**.

### Pop-up menus (experimental)

The **pop-up menu** of a title (since 2.4.0) is an IG stream alone in **a clip of its own**, and the PlayList
of the movie names that clip in a *sub-path* (type 3, the one of pop-up menus). The player reads the whole
clip **before the movie starts** and keeps the menu in its memory — the format calls such a menu *preloaded*,
or *out of mux* —; the key of the remote then shows it over the movie, from the first second to the last.

* **The movie is not touched.** Its clip is the one that it has without the menu: nothing is mixed into it,
  and a video that is copied stays the copy that it is. (The ordinary menus are mixed, or *multiplexed*, with
  their pictures. A pop-up menu would then only be there where the clip of the movie carries it, and the
  format wants it preloaded.)
* **The clip** has neither picture nor sound. Its clip information file says that it holds a menu read apart
  from the movie (application type 5), and gives no entry point, since nothing starts in the middle of it. It
  takes a number after all the other clips of the disc. It is small: about 90 kB for the standard menu of a
  movie with two sound tracks, three subtitle tracks and four chapters.
* **Every PlayList that plays the movie names such a clip**: its own, and the copies of it that list a chosen
  track first ([above](#commands)). A button asks for a track by its **place in the PlayList that plays**,
  which is not the same in all of them. So the PlayLists whose buttons need other numbers have a clip of
  their own: the menus of a movie look the same, and differ by the commands of their buttons.
* **What a button runs**: first the tracks that it chooses, in the movie that is playing, which it also
  writes into the registers above, so that the next movies keep the choice; then, if it stays in the movie,
  the end of the menu (`Popup Off`). A button that leads elsewhere — another title, a menu — makes the jump
  of an ordinary menu, which ends the movie and its menu.
* **A chapter of the same movie** is a jump to its mark (`Link to Mark`), which does not start the movie
  again: its tracks stay as they are. A set-top player runs nothing of a button after that jump, nor after the
  end of the menu: a second button, hidden behind the first with the same pictures, closes the menu once the
  jump is made. VLC goes on after the jump, and the button closes the menu there by itself.
* **A sound track alone.** On a movie that has subtitles, a button that only chooses a sound track first
  looks at what the player shows (PSR 2), and asks for the same: a command for a sound track that says
  nothing of the subtitles hides them, as libbluray understands it (the second detail above).

The streams and the files are described byte by byte in [BLURAY_MENUS.md](../BLURAY_MENUS.md) (§10.4). Such a
disc was read back by BDStyler's own judges, played in VLC and **tried on one player**
([Compatibility and limits](10-compatibility-and-limits.md)).

## The ISO image

* **UDF 2.50 with a metadata partition**, written by `udfkit`. Files larger than 4 GiB are supported (a
  long movie at high quality makes one).
* The **volume name** is the volume label of the project, made safe for UDF: letters A–Z, digits and
  `_`, 32 characters at most. Accents are dropped (`É` becomes `E`), every run of other characters becomes
  one `_`, and an empty result becomes `BDSTYLER`. The desktop interface has no field for it yet: see
  [Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet).
* **Capacity**: a BD-25 holds 12,219,392 sectors of 2,048 bytes (25.025 GB, or 23.3 GiB), a BD-50
  24,438,784 sectors (50.05 GB), a DVD-5 2,295,104 sectors (4.7 GB) and a DVD-9 4,171,712 sectors (8.5 GB),
  the smaller of the two sizes that the recordable DVD of each kind have.
* When the **Compile disc** dialog opens, BDStyler bounds the size of the disc: every movie at the peak
  rate of the video. It says whether the disc chosen holds that for sure, and warns when the output
  folders may lack room (a disc folder and its image add up on the same drive). Once the folder is
  written, its real size is compared with the disc chosen, and with the disc of two layers of its kind
  (BD-50 or DVD-9). The size gauge of the
  toolbar shows the same bound as you edit
  ([What the size gauge counts](02-video-and-audio.md#what-the-size-gauge-counts)).
* Once written, the image is read back block by block and its SHA-256 computed. A burn then compares the
  disc with the image itself ([The burning engine](09-burning-engine.md)).

## Going further

* [BLURAY_MENUS.md](../BLURAY_MENUS.md) explains the choices: HDMV rather than BD-J, `bdmvkit` and
  `udfkit`, what was verified and how.
* [SPIKE_BDMVKIT.md](../SPIKE_BDMVKIT.md) is the trial of these libraries, with the discs made and read
  back.
* [Checks and diagnosis](08-checks-and-diagnosis.md) tells how a finished disc is read back by judges
  written apart from its writer.

Next: [Video and audio](02-video-and-audio.md).
