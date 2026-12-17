# 10. Compatibility and limits

## What was tried, on what

BDStyler is young, and it was tried on little hardware. What follows is all of it; the details are in
[QUALIFICATION.md](../QUALIFICATION.md) §5.

### On a set-top player

Two players: an **LG BD350** and a **Panasonic DP-UB150**. No disc made by 2.0.0b1, 2.0.0b2 or 2.0.0b3 has
been played on a player yet, and no compatibility is promised.

On the **LG BD350**, the qualification discs of release candidate 1.0.0rc1 were played on 2026-12-08;
BDStyler 1.4.3 and 2.0 write them in the same way, but for the menus with music (last line) and the PGS
tracks that come from a video (see the Panasonic):

| What | Result |
|---|---|
| Startup, main menu, navigation with the arrows, the activated state of the buttons | works |
| Movie: picture, H.264 High 4.1, arrival time stamps, chapters, fast forward and rewind | works |
| Sound: an AC-3 track copied, an AAC 5.1 track converted to AC-3 5.1, the audio key | works |
| Subtitles: an SRT file, a text track of the video, a PGS track of the video (copied as it was, then); on time, in italics, at the top, on two lines, overlapping, with accents | works |
| Sound and subtitles chosen in a menu, and remembered for the next titles | works (since 0.16.1 for the subtitles, 0.17.1 for the sound) |
| End of a title back to a menu; Top Menu; chapters from a menu, after an ejection too | works |
| A video copied without re-encoding (experimental; 1080p at 23.976 only: no other format has been tried) | works: smooth to its end, chapter and fast forward |
| Music in a menu (experimental) | heard in its menu only, buttons drawn, tracks kept; **but** a moment of black and a lost selection each time the music starts again |

The last line is answered by 1.0.0 (a clip of five minutes at least, and the selection kept), which this
player has not played since.

On the **Panasonic DP-UB150**, a qualification disc of 1.0.0 with the copied bonus and the music was played
on 2026-12-10 ([issue 28](https://github.com/pprriieeuurr/BDStyler/issues/28)): every line of the checklist
passes, the menu with music included, **except one**: the German subtitles, the PGS track taken from the
video, were not shown. Up to 1.1.0 such a track went onto the disc as the video kept it: from a Matroska
file, a whole display set in each packet and no decoding time. Since 1.1.1 it is written like the tracks
that BDStyler draws ([Subtitles](03-subtitles.md)); its line of the checklist, C11, **passed on this player**
with a disc of 1.3.0 on 2026-12-12 (last trial below).

On the same **Panasonic DP-UB150**, five discs made with the qualification tool from the work in progress of
release 1.3.0 (before its audio, loudness and copy work) were **played in part** on 2026-12-11: each disc
started and its movie played with its subtitles (the French ones, and the German ones to try the fix of
1.1.1), with no delay, and nothing odd was noticed. **The checklists were not run**: menus, chapters, audio
switching and every row of the sheets stay unchecked. All these features remain experimental.

| Disc | What was played |
|---|---|
| `--video-format 720` | a 720p disc at **50** frames a second: menus 1280 × 720, titles at 720p50 (720p at 23.976 and at 59.94: not tried) |
| `--cadence 25` and `--cadence 29.97` | discs at 25 and at 29.97 frames a second, written as 1080i with whole pictures |
| `--interlaced` | an interlaced source, deinterlaced, on a disc at 23.976 |
| `--fields` | native 1080i on a disc at 25 frames a second: the fields of the source kept (native 1080i at 29.97, and fields built from a source at twice the rate of the disc: not tried) |

On 2026-12-12, the same **Panasonic DP-UB150** played a disc of 1.3.0 that keeps a **DTS** 5.1 track (copied)
and a lossless 5.1 one written as **LPCM** (24 bits, 48 kHz), its sound going to a television: every line of
the checklist passed, and the player listed both tracks for what they are. Which speaker plays what was not
checked, no other player has played such a disc, DTS-HD has not been tried, and the choice stays
experimental.

No player has played a **disc with its loudness normalized** (since 1.3.0): the level of its sound was **verified by
software measurement** (ffmpeg's `ebur128` meter, which reads the clips that were written, about 1 LU of
precision), **not tried on a player**. What a player does with that sound (its own volume, a night mode, the
`dialnorm` that the AC-3 stream declares) is not known.

The **graphic effects of the menu elements** (an outline, a shadow, a gradient, a shape turned by any
angle, a translucent image) came after these trials: **no player has shown a menu that has one**. They are
part of the background picture of the menu, which both players showed, but no disc played there held such
an element. The qualification disc now carries two, with a line of its checklist for them (A4).

Other players were not tried: if you try yours, tell the project how it went
([CONTRIBUTING.md](../../CONTRIBUTING.md)).

### In software

libbluray (and so VLC) opened every disc of the trials, and the trials compared its behavior with the
player's. **Diagnose a disc…** runs it on any disc, when your ffprobe was built with it
([Checks and diagnosis](08-checks-and-diagnosis.md)).

### Burning

One burner, an **LG BU40N** on USB, on **Windows**, with 25 GB BD-R and BD-RE discs of media code
`CMCMAG-BA5`. Linux and macOS burning, the system's burning tools, and the 50 GB discs were never tried
([The burning engine](09-burning-engine.md)), and no disc filled close to its capacity has been burned
yet: the size gauge turns amber above 90 % of the disc for that reason
([The window](../user-guide/en/04-the-window.md#the-size-gauge)).

### Systems

BDStyler runs on Windows, macOS and Linux: its tests run on all three for every change, and the continuous
integration installs and starts each package there. On a real machine, BDStyler has been used from its
sources, on Windows. The macOS applications are built for macOS 13 and newer, with an older Qt than those
of Windows and Linux (6.11, the last one that accepts macOS 13); the machines of the continuous integration
run macOS 15, and **no macOS 13 or 14 has started them yet**: the build only checks that nothing in the
application asks for a newer system. On Android, the quick disc was tried on one phone; the project editor has not been
used on a phone yet ([Android in depth](11-android.md)).

## What BDStyler does not do

**The disc**

* High definition in 1080 lines, and, **experimental and played in part on one player at 50 frames a second
  only** (the checklist has not been run; 720p at 23.976 and at 59.94 was never tried on a player), in 720
  lines: a 720p disc (1280 × 720, progressive at 23.976, 50 or 59.94 frames a second) is written by the command line with
  `--video-format 720`, from a project whose `video_format` is `"720"`, or with **Video format** in the
  **Compile disc** dialog on a computer (and the **Disc** tab of the Android editor), and
  such a disc has no pop-up menu, no video background and no native 1080i, and it copies a video without
  re-encoding only if the video is already 1280 × 720 progressive at the rate of the disc
  ([720p discs](02-video-and-audio.md#720p-discs-experimental)). No DVD-quality disc, no Ultra HD (4K), no 3D.
* One frame rate for the whole disc: 23.976, 25 or 29.97 frames per second (23.976, 50 or 59.94 on a 720p
  disc, experimental); a video at another rate is
  converted by repeating or dropping pictures, with no interpolation between pictures
  ([how](02-video-and-audio.md#how-a-video-at-another-frame-rate-is-converted)): the checks and the
  analysis report give the numbers. A video that is not at the rate of the disc cannot be copied as it is.
  **Not offered, on purpose:** a disc that mixes rates (23.976 films next to 25 or 29.97 fps videos): the
  library that writes the disc could declare a rate for each title among those three, but nothing says that a
  player changes its HDMI mode between a menu and a title without a black screen, and the one player that
  was tried above 23.976 played its discs only in part, without the checklist; a **change of speed** (a 25 fps video slowed to 23.976, about 4 % longer, its sound with it),
  which would have to move every chapter, subtitle and duration of the title with it; and the interpolation
  of pictures (`minterpolate`), which took 12 times the length of the video to compute in a measurement and
  leaves visible artefacts. A disc at 25 and a disc at 29.97 frames per second (1080i with whole pictures) were
  **played in part on one player** (a Panasonic DP-UB150, 2026-12-11: each disc started and its movie played
  with its subtitles, with no delay; the checklist has not been run). The dropping of a picture in two and the
  real fields built from a video at twice the rate were **not tried on a player**: the qualification disc has a
  variant for each rate for that (`--cadence 25` and `--cadence 29.97`, checklist K of
  [QUALIFICATION.md](../QUALIFICATION.md)).
* One disc per project, BD-25 or BD-50: no splitting over several discs.
* HDMV navigation only: no BD-J, no pop-up menu over a movie, no random or shuffled playback.
* No region code and no copy protection, which a disc you burn does not need.

**The picture**

* **HDR is not converted.** A video in HDR (HDR10, HLG, Dolby Vision: what recent phones film by default)
  is encoded as a standard (SDR) video without converting its colors: they come out pale or dull. Film in
  SDR, or convert the video first, for instance with an ffmpeg built with zimg (the "full" builds of
  gyan.dev are):

  ```text
  ffmpeg -i hdr.mov -vf "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p" -c:v libx264 -crf 16 -c:a copy sdr.mkv
  ```

* Interlaced videos are **deinterlaced** (`bwdif`) unless the title asks otherwise: the disc holds whole
  pictures, marked as interlaced at 25 and 29.97 frames per second. A telecined film (24 pictures a second
  inside a 29.97 i/s video) is not recognized, whole pictures recorded as fields (PsF) are deinterlaced
  for nothing (choose *Do not deinterlace*), and a file whose field order is wrong or missing can come out
  with the wrong order
  ([Video and audio](02-video-and-audio.md#interlaced-videos)).
* **Real 1080i is experimental and was played only in part.** The fields kept from an interlaced source, on a
  disc at 25 frames per second, were played in part on one player (a Panasonic DP-UB150, 2026-12-11: the disc
  started and the movie played with its subtitles, with no delay; the checklist has not been run). Native 1080i
  at 29.97 and the fields built from a video at twice the rate were not tried on a player. The choice
  **Native 1080i (experimental)** of a title writes real fields, but only on a disc at 25 or 29.97 frames per second (the **Frame rate**
  setting of the compile window). Their source is either an interlaced 1920 × 1080 video in 4:2:0 that runs at the
  rate of the disc, whose fields are kept, or a progressive video at twice the rate of the disc (50 on 25,
  59.94 or 60 on 29.97), whose pictures become the fields, the top one first; any other video is treated as
  in the Automatic mode, and the plan says why. A copied video is not written that way: it keeps the fields
  of its file, if it has any ([Real 1080i](02-video-and-audio.md#real-1080i-native-fields-experimental)).
* **The copy without re-encoding is experimental, and only 1080p at 23.976 has been played by a player.** Since
  1.3.0 it takes H.264 at 1920 × 1080 progressive at 23.976, at 1440 × 1080 progressive (pixels 4:3) at 23.976,
  at 1920 × 1080 interlaced at 25 or 29.97 on a disc at that rate, and at 1280 × 720 progressive on a 720p disc at
  its rate, in the formats and at the rates of the disc only. Not copied, and encoded instead: 1080p at 24 frames
  per second (the library that writes the disc cannot declare it), 1440 × 1080 interlaced, a video coded as
  separate fields (field pictures), a video whose pictures are whole but flagged interlaced, and a video that does
  not follow every rule of its row ([the rules](02-video-and-audio.md#copy-without-re-encoding-experimental)).
  The rules come from x264's Blu-ray settings and from what BDStyler's own encodes write, not from the
  specification, and no format but the first has been tried on a player.

**The sound**

* By default every track on the disc is AC-3 (Dolby Digital), 5.1 at most, and a DTS, TrueHD or other
  lossless track is turned into AC-3, at the **AC-3 bit rate** of the disc (192 or 448 kbit/s unless you
  choose another, up to 640).
* **Keeping the original sound of a track is experimental and has been tried on one player only.** The choice
  **Original sound (experimental)** copies a DTS or DTS-HD track and writes a lossless one as LPCM. A DTS 5.1
  and a 24-bit LPCM 5.1 track played on a Panasonic DP-UB150, and **DTS-HD Master Audio could not be tried at
  all** where
  BDStyler is built: its size is an estimate from above (24.5 Mbit/s, or 1.5 times the rate of the file),
  so the size gauge may say "does not fit" for a disc that would. Kept tracks take room from the picture
  and can leave a movie less than 4 Mbit/s, in which case the disc is not written. A copied sound is not
  completed with silence.
* What BDStyler never copies, even when you keep the original sound: E-AC-3 (Dolby Digital Plus) and Dolby
  TrueHD as they are, DTS Express and DTS 96/24. It does not write LPCM that is mono, at 44.1 kHz, with
  floating point samples, or 7.1 at 24 bits. Those tracks are converted to AC-3 and the track says why.
  See [Sound](02-video-and-audio.md#what-becomes-of-each-track).
* **Normalizing the loudness** (since 1.3.0, off by default,
  [how it works](02-video-and-audio.md#loudness-normalisation)) brings the sound that BDStyler **encodes** to
  -23 LUFS within about 1 LU, and no more than that. It was **verified by software measurement** (`ebur128`,
  about 1 LU of precision, on the clips of discs written for the tests) and **not tried on a player**. Its limits:
  * **One gain for the whole track.** The gain is constant: the loud and the quiet scenes of a film keep their
    distance, the loudness range is left as it is, and a film with a wide range can be
    comfortable on average and still need the volume key in a scene. It is not a compressor, and not a night
    mode.
  * **The peak limits the gain.** A track whose true peak would pass -2 dBTP before the loudness reached
    -23 LUFS stops where the peak allows, and a track so quiet that +30 dB do not reach the level is raised by
    +30 dB: both are written as loud as that and announced with the level they reached. The compilation does
    not fail for it.
  * **A sound that cannot be measured is encoded with no gain**, at its own level: a silent track, one under
    -70 LUFS or shorter than about 400 ms, a track that changes its layout in the middle, one that ffmpeg
    cannot read. The warning names the title and the track, and says why.
  * **A 5.1 sound is weighted as the standard says** (ITU-R BS.1770: the rear channels count a little more
    than the front ones, the low-frequency channel not at all). The level is the one of the sound **as
    written**, not the one that a player would have after its own downmix to two channels, which depends on
    the content and which BDStyler does not measure. A source of 3, 4 or 5 channels that the disc writes as
    stereo is measured as stereo.
  * **A track that was copied is encoded again.** A disc without the setting copies an AC-3 track that
    follows the rules of the disc as it is; with the setting the track has to be encoded to be brought to
    the level, at the AC-3 bit rate of the disc, with a small loss of quality, and a warning says it for
    each track. This is decided before any measure: a track whose level then cannot be measured stays encoded
    again, with no gain. A track set to **keep its sound** is the exception, and stays as it is.
  * **A sound that is kept is not touched**: a DTS or DTS-HD track copied, a lossless track written as LPCM, an
    AC-3 track set to keep its sound that the disc takes as it is. They stay at their own level, and each is
    announced as not normalized. A track set to keep its sound that BDStyler cannot keep (an AAC track, for
    instance) is encoded, and brought to the level, like any other.
  * **The music of a menu** is brought to the level like a title, as the stereo it is encoded as; a music
    that lasts less than 5 minutes is still played over again to last that long, the gain applied to each
    play.
  * **`dialnorm` stays at -31**, the default of ffmpeg's AC-3 encoder: the level is in the samples, and the
    field that the AC-3 stream declares to a decoder is not set to match. A player that applies it does so
    equally to every track.
  * **An ffmpeg without the `ebur128` filter** (a minimal build) cannot measure: a disc that has a sound to
    measure is refused, before anything is encoded, with a message that says the filter is missing. Turn the
    setting off or use another ffmpeg.

**The subtitles**

* No DVD (VobSub) or television (DVB) picture subtitles, no PGS made for another picture size, no file in
  another format than SRT; 32 tracks per title at most.
* The look is one for the whole disc: three sizes, white or yellow, a black outline.

**The menus**

* 1920 × 1080 (1280 × 720 on a 720p disc, an experiment that was played in part on one player at 50 frames a
  second, the checklist not run: all the menus of a disc have the size of its video format); one page per menu; no time-out.
* No video background yet: the background color is used.
* No real thumbnail on a button yet: a play sign holds its place.
* No sound on the buttons, no animated buttons.
* Music is experimental.
* The graphic effects — outline, shadow, gradient, rotation by any angle, opacity — are for texts, images
  and shapes: a button has none. A gradient is linear, between two colors; a shadow is one color, blurred;
  an image does not turn, and neither does a text
  ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)).

**The interface**

* On a computer, the name of the disc and what it does when it is put in have no field yet
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)); its frame
  rate is chosen in the **Compile disc** dialog.
* On Android: no simulation, no burning, no templates of your own, no selection of several items, no
  copy and paste between menus; a shape turned by another angle than a quarter turn keeps the frame of
  its box before it turns.

## Known problems of 1.4.3

BDStyler 2.0 makes the same discs, so these are its problems too.

* **Menu music**: the fix of 1.0.0 for the moment of black and the lost selection was played without
  fault on the Panasonic DP-UB150, and waits to be played on the LG BD350, the player that showed it.
* **macOS 13 and 14**: the macOS applications are built for them since 1.2.0, and no Mac that old has
  started them yet ([Systems](#systems)).
* **A video whose sound starts before its picture** (seen with an MPEG-TS file, as a television capture
  can be): the build counts the chapters and the end of the video from the start of the sound. With a
  sound 0.7 s ahead, each chapter started 0.7 s before the picture that the chapter editor showed, and
  the last 0.7 s of the picture was not on the disc. An MP4 file with such a sound loses the end of its
  picture in the same way; its chapters are right. A Matroska file is not concerned.
* **A PGS track of a video is judged by the size of the video**, not by the size that the track was
  drawn for: the track of a film cropped to 1920 × 800 is refused although it was drawn for 1920 × 1080,
  and a track drawn for 1280 × 720 in a 1920 × 1080 video is written as it is
  ([Subtitles](03-subtitles.md)).
* **`bdstyler-cli inspect` of a disc folder whose path is longer than about 245 characters** (Windows)
  reports what libbluray could not open as a fault of the disc.
* **Android: the border of a button wider than a side of the button is cut at the box of the button**
  in the menu shown while it is edited (that of a rectangle or an ellipse has been whole since
  2.0.0b3). The compiled disc has the whole border, as the computer shows it.

## Known limits of 2.0.0b3

The new window was checked by automated tests and by pictures of it taken without a screen, in the five
languages of the interface, from a window of 1280 × 750 pixels up to one of 1920 × 1000; **nobody has used
it for a whole project on a real screen yet**. What was not checked, or is not as it should be:

* **A window lower than 700 pixels**: a Full HD laptop screen at 150 % leaves about 670 pixels under its
  taskbar.
* **The title bar that BDStyler draws on Windows** was not used with the mouse (moving, resizing by the
  edges, the Snap Layouts of Windows 11).
* **The Windows, Linux and macOS applications** were only started by the continuous integration (the
  window was run from its sources on Windows), no macOS older than 15 ran it ([Systems](#systems)), and
  the menu bar at the top of the screen on macOS was not looked at.
* **In a narrow pane**, the description of a track is cut in the tables of the **Title** tab (point at it
  to read it whole, or widen the pane), and the resolution of a menu, in the **Properties** tab, wraps
  onto two lines.
* **The light mode** is checked by tests (the contrast of every pair of text and ground, in both modes)
  and by pictures taken without a screen. That the window follows the system when its mode changes while
  BDStyler is open was tested by simulating the change, not by changing the mode of a system.
* **The window of 2.0 on an Android tablet** has run on no tablet: its screens are compiled and checked
  by lint, and its colors, its icons and what it asks of the engine are tested, but its layout, its
  gestures and its looks were never seen on a screen ([The tablet window](11-android.md#the-tablet-window-20)).
* **The graphic effects** (an outline, a shadow, a gradient, a turned shape, a translucent image) are
  tested, and their pictures were looked at, but **no player has shown a menu that has one**, and their
  controls on **an Android phone or tablet have never run** (they are compiled and checked by lint). The
  texts of the effects in English, German, Spanish and Italian were not reviewed by a native speaker.
* **A project saved by 2.0.0b3 no longer opens in 1.x, nor in 2.0.0b1 or 2.0.0b2**: the project file is at
  schema 6 ([the project file](../reference/project-file.md)). Keep a copy of the projects that you
  still want to open there.

The [CHANGELOG](../../CHANGELOG.md) lists what each release changed, and the
[issues](https://github.com/pprriieeuurr/BDStyler/issues) of the project what is known since.

Next: [Android in depth](11-android.md).
