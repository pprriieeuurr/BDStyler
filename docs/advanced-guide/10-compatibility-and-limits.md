# 10. Compatibility and limits

## What was tried, on what

BDStyler is young, and it was tried on little hardware. What follows is all of it; the details are in
[QUALIFICATION.md](../QUALIFICATION.md) §5.

### On a set-top player

Two players: an **LG BD350** and a **Panasonic DP-UB150**. Of the discs made by BDStyler 2.0 and after, their
pre-releases included, only two test discs of the pop-up menu have been played, both on the Panasonic
(below), and no compatibility is promised.

On the **LG BD350**, the qualification discs of release candidate 1.0.0rc1 were played on 2026-12-08;
BDStyler 1.6.0 and 2.0 to 2.11 write them in the same way, but for the menus with music (last line;
since 2.8.0 their length can be chosen), those with a video behind them (since 2.8.0), the PGS tracks
that come from a video (see the Panasonic), since 2.5.0, what Kodi needs (the menu clips, large button
pictures, the first milliseconds of a sound), and, since 2.11.0, what titles played in a row, tracks chosen
by language, **Resume playback** and photo slideshows add to a disc that uses them, tried on no set-top player:

| What | Result |
|---|---|
| Startup, main menu, navigation with the arrows, the activated state of the buttons | works |
| Movie: picture, H.264 High 4.1, arrival time stamps, chapters, fast forward and rewind | works |
| Sound: an AC-3 track copied, an AAC 5.1 track converted to AC-3 5.1, the audio key | works |
| Subtitles: an SRT file, a text track of the video, a PGS track of the video (copied as it was, then); on time, in italics, at the top, on two lines, overlapping, with accents | works |
| Subtitles: an ASS, SSA or WebVTT file (since 1.5.0), drawn like an SRT one | not tried on a player yet |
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

No player has played a **disc with a look of its own for its subtitles** (since 1.5.0): a **box behind the
text** (**experimental**: the picture of each subtitle is bigger, and its black is a partial opacity of the
stream's palette, two things that no player was tried with), the thick outline, a margin of 60 or 120 pixels
instead of 72, a color and a size for one track. The pictures of the written streams were **read back by
software** (ffmpeg takes each track out of the clip, `bdmvkit.pgs.decode` reads it): the box, the outline,
the margin, the colors and the sizes are where the project put them, and the plan says that the box is
experimental; what a player or a television does with them is not known. A **low** margin (60 pixels, 5.6 %
of the height) may be cut off by a television that overscans (the title safe area, 54 pixels, is what the
numbers stay inside with the fonts that BDStyler draws with by default; a font of your own may need more
than the lowest margin); two qualification discs, `--subtitle-look low` and `--subtitle-look high`
([QUALIFICATION.md](../QUALIFICATION.md), checklist O), exist to try them. The **font** is a family of the
computer: the pixels of a font depend on the machine, a project moved to a machine that lacks the family
is drawn with the usual font and the compilation says so, and the phone draws everything with Liberation
Sans. The disc made with the qualification tool does not judge the font.

The **graphic effects of the menu elements** (an outline, a shadow, a gradient, a shape turned by any
angle, a translucent image) are part of the background picture of the menu. **One player has shown some of
them**, the **Panasonic DP-UB150**, on 2026-12-23: the main menu of the disc that it played (next paragraph)
holds a turned star, with a gradient and a shadow, and an outlined word. Nothing odd was reported, but
**nobody was asked to look at them closely** (line A4 of the checklist was not run), and no player has shown
a translucent image.

The **pop-up menu of a title** (since 2.4.0, first in the candidate 2.2.0rc1) was played on the **Panasonic
DP-UB150** on 2026-12-23: the key shows it over the movie, over a paused picture too; its buttons change the
sound, change and hide the subtitles, open the main menu and close the menu; the tracks chosen are kept. **The
buttons of the chapters did not work** at first: they closed the menu, and the movie stayed where it was. A
set-top player leaves the commands of a button when the menu closes, which VLC does not do; the buttons have
been corrected, and reach their chapter on that player (2026-12-25). The **LG BD350** has not been tried with a
pop-up menu. It took the first track that a PlayList lists, whatever number a command asked for before the movie
started; whether it obeys the same command during the movie, which is what a button of a pop-up menu runs, is
not known: its buttons for the sound and the subtitles may have no effect there. The qualification disc made
with `--popup` ([QUALIFICATION.md](../QUALIFICATION.md), checklist W) is there to try it.

**No AVCHD disc was tried on a player**: the DVD discs of 2.6.0 (DVD-5 and DVD-9,
[AVCHD discs on DVD](02-video-and-audio.md#avchd-discs-on-dvd-experimental)) are experimental, and no real DVD
holding one was burned. They were read back by software only.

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
([The window](../user-guide/en/04-the-window.md#the-size-gauge)). **No DVD was ever burned with BDStyler**: the
burning of DVD (since 2.6.0, experimental) was checked against a simulated drive only.

### Systems

BDStyler runs on Windows, macOS and Linux: its tests run on all three for every change, and the continuous
integration installs and starts each package there. On a real machine, BDStyler has been used from its
sources, on Windows, and it **was reported to work on macOS 13** (2026-12-22). The macOS applications are
built for macOS 13 and newer, with an older Qt than those
of Windows and Linux (6.11, the last one that accepts macOS 13); the machines of the continuous integration
run macOS 15, and no macOS 14 has started them yet: the build checks that nothing in the
application asks for a newer system. On Android, the quick disc was tried on one phone; the project editor has not been
used on a phone yet ([Android in depth](11-android.md)).

### Screens

The windows that report on a long operation (**Compile disc**, **Burn the disc**, **Diagnose a disc** and the
window of an unexpected error) are made to hold on a small screen: each opens no larger than the usable part
of its screen, with its messages and its buttons in view, and where the screen cannot hold the settings of the
compilation or of the burn together with its progress, the settings are hidden while the operation runs.
Before it starts, where the screen is too short for all of the settings, they scroll in a part of the window
of their own. Since 1.5.0 the settings of the compilation are on two columns (the output and the encoding, and
the subtitles with their preview), which costs the window no height but makes it at least 1000 points wide:
where the screen leaves less, the window takes the width of the screen and the settings also scroll sideways
(see the known problems below). The tests simulate a screen of 1024 × 576 points (a 1280 × 720 screen scaled to 125 %, less a
taskbar of 40 points), one of 1920 × 1080, and for the window of an error one of 911 × 512 (a 1366 × 768
screen scaled to 150 %); the compile and burn windows were tried in the five languages with the text at 9
points and in German at 11.25 points. The Windows platform of Qt was also tried on one real screen of 1280 ×
800 points (150 %), 752 of them usable, where the four windows stay inside the screen (to within a pixel).
**No real small screen was used**: everything else was seen on simulated screens. On the simulated screen of
911 × 512 points, the result of a burn or of a check of a disc that has ended can cover most of the log (see the
known problems below). The main window also opens no larger than its screen, its frame included, at its first
start and when the size that it kept was made on a screen of another size; it was checked only from a window of
1280 × 750 pixels up ([Known limits](#known-limits-of-210)). The other windows were not changed.

## What BDStyler does not do

**The disc**

* High definition in 1080 lines, and, **experimental and played in part on one player at 50 frames a second
  only** (the checklist has not been run; 720p at 23.976 and at 59.94 was never tried on a player), in 720
  lines: a 720p disc (1280 × 720, progressive at 23.976, 50 or 59.94 frames a second) is written by the command line with
  `--video-format 720`, from a project whose `video_format` is `"720"`, or with **Video format** in the
  **Compile disc** dialog on a computer (and the **Disc** tab of the Android editor), and
  such a disc has no native 1080i, and it copies a video without re-encoding only if the video is already
  1280 × 720 progressive at the rate of the disc
  ([720p discs](02-video-and-audio.md#720p-discs-experimental)). No Ultra HD (4K), no 3D.
* On a DVD, since 2.6.0, an **AVCHD disc** (**experimental, tried on no player**): high definition on a DVD-5
  (4.7 GB, about 35 minutes at the highest rate) or a DVD-9 (8.5 GB), video at most 16 Mbit/s, the whole stream
  at most 18, AC-3 or LPCM sound at 48 kHz. It needs a Blu-ray player that plays AVCHD discs; a DVD player
  cannot play it ([AVCHD discs on DVD](02-video-and-audio.md#avchd-discs-on-dvd-experimental)). No DVD-Video
  disc, the standard-definition disc that DVD players read.
* One frame rate for the whole disc: 23.976, 25 or 29.97 frames per second (23.976, 50 or 59.94 on a 720p
  disc, experimental); a video at another rate is
  converted by repeating or dropping pictures, with no interpolation between pictures
  ([how](02-video-and-audio.md#how-a-video-at-another-frame-rate-is-converted)): the checks and the
  analysis report give the numbers. A video that is not at the rate of the disc cannot be copied as it is,
  but for one exception, outside the standard and experimental: a forced copy of 1080p at 50 or 59.94
  ([how](02-video-and-audio.md#1080p-at-50-and-5994-beyond-the-standard-experimental)), declared at its own
  rate on its title only.
  **Not offered, on purpose:** videos encoded at different rates on one disc (23.976 films next to 25 or
  29.97 fps videos): the
  library that writes the disc could declare a rate for each title among those three, but nothing says that a
  player changes its HDMI mode between a menu and a title without a black screen, and the one player that
  was tried above 23.976 played its discs only in part, without the checklist; a **change of speed** (a 25 fps video slowed to 23.976, about 4 % longer, its sound with it),
  which would have to move every chapter, subtitle and duration of the title with it; and the interpolation
  of pictures (`minterpolate`), which took 12 times the length of the video to compute in a measurement and
  leaves visible artifacts. A disc at 25 and a disc at 29.97 frames per second (1080i with whole pictures) were
  **played in part on one player** (a Panasonic DP-UB150, 2026-12-11: each disc started and its movie played
  with its subtitles, with no delay; the checklist has not been run). The dropping of a picture in two and the
  real fields built from a video at twice the rate were **not tried on a player**: the qualification disc has a
  variant for each rate for that (`--cadence 25` and `--cadence 29.97`, checklist K of
  [QUALIFICATION.md](../QUALIFICATION.md)).
* One disc per project, BD-25, BD-50, DVD-5 or DVD-9: no splitting over several discs.
* HDMV navigation only: no BD-J, no random or shuffled playback.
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
  its rate, in the formats and at the rates of the disc only (two exceptions, forced: the next points). A video
  whose pictures are whole but flagged interlaced (PsF) is copied as an interlaced one, onto a 1080 disc at its
  rate. Not copied, and encoded instead: 1080p at 24 frames per second (the library that writes the disc cannot
  declare it), 1440 × 1080 interlaced, a video coded as separate fields (field pictures), and a video that does
  not follow every rule of its row ([the rules](02-video-and-audio.md#copy-without-re-encoding-experimental)).
  The rules come from x264's Blu-ray settings and from what BDStyler's own encodes write, not from the
  specification, and no format but the first has been tried on a player.
* **A progressive 1080p video at 25 or 29.97 is copied only when the copy is forced, outside the Blu-ray
  standard, and was tried on no player.** It goes onto a 1080 disc at its rate (a DVD too), and only the files
  of that title declare it 1080p; a player may refuse the title, or the disc
  ([the rules](02-video-and-audio.md#1080p-at-25-and-2997-outside-the-standard-experimental)).
* **A 1080p video at 50 or 59.94 is copied only when the copy is forced, outside the Blu-ray standard, and was
  tried on no player.** Only the files of that title declare the format, which Blu-ray does not have; a player
  may refuse the title, or the disc. Exactly 60 pictures a second is not possible, nor is it on a 720p disc
  ([the rules](02-video-and-audio.md#1080p-at-50-and-5994-beyond-the-standard-experimental)).

**The sound**

* By default every track on the disc is AC-3 (Dolby Digital), 5.1 at most, and a DTS, TrueHD or other
  lossless track is turned into AC-3, at the **AC-3 bit rate** of the disc (192 or 448 kbit/s unless you
  choose another, up to 640).
* 32 sound tracks per title at most, the most that a Blu-ray title holds: the checked tracks after the
  thirty-second are left out, with a warning before anything is encoded. A title with that many tracks was
  **not tried on a player**.
* **Keeping the original sound of a track is experimental and has been tried on one player only.** The choice
  **Original sound (experimental)** copies a DTS, DTS-HD or TrueHD track (a TrueHD with an AC-3 core that
  BDStyler adds to it) and writes another lossless one as LPCM. A DTS 5.1 and a 24-bit LPCM 5.1 track played on a
  Panasonic DP-UB150, **a TrueHD was tried on no player**, and **DTS-HD Master Audio could not be tried at all**
  where BDStyler is built. The size of a DTS-HD Master Audio (24.5 Mbit/s, or 1.5 times the rate of the file) and
  of a TrueHD (1.5 times the rate of the file, or what its samples take unpacked at 24 bits when the file gives
  no rate, 18 Mbit/s at most, plus 1.8 for the way it is packed, plus its AC-3 core, 0.64 at most) are estimates from above, so the size
  gauge may say "does not fit" for a disc that would. Kept tracks take room from the picture
  and can leave a movie less than 4 Mbit/s, in which case the disc is not written. A copied sound is not
  completed with silence.
* What BDStyler never copies, even when you keep the original sound: E-AC-3 (Dolby Digital Plus), DTS Express
  and DTS 96/24. It does not write LPCM that is mono, at 44.1 kHz, with
  floating point samples, or 7.1 at 24 bits. Those tracks are converted to AC-3 and the track says why.
  See [Sound](02-video-and-audio.md#what-becomes-of-each-track).
* **Normalizing the loudness** (since 1.3.0, off by default,
  [how it works](02-video-and-audio.md#loudness-normalization)) brings the sound that BDStyler **encodes** to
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
  * **A sound that is kept is not touched**: a DTS, DTS-HD or TrueHD track copied, a lossless track written as LPCM, an
    AC-3 track set to keep its sound that the disc takes as it is. They stay at their own level, and each is
    announced as not normalized. A track set to keep its sound that BDStyler cannot keep (an AAC track, for
    instance) is encoded, and brought to the level, like any other.
  * **The music of a menu** is brought to the level like a title, as the stereo it is encoded as; a music
    shorter than the clip of its menu (5 minutes at least, unless a length is chosen) is still played over
    again to fill it, the gain applied to each play.
  * **`dialnorm` stays at -31**, the default of ffmpeg's AC-3 encoder: the level is in the samples, and the
    field that the AC-3 stream declares to a decoder is not set to match. A player that applies it does so
    equally to every track.
  * **An ffmpeg without the `ebur128` filter** (a minimal build) cannot measure: a disc that has a sound to
    measure is refused, before anything is encoded, with a message that says the filter is missing. Turn the
    setting off or use another ffmpeg.

**The subtitles**

* **Forced subtitles** (**experimental**, since 1.5.0): a track marked as forced is written with the forced flag
  of the PGS format on every picture. **Not tried on a player.** What the flag does is **not known**: a player
  may show a forced track while the subtitles are off, or not, and which subtitle track it keeps selected then
  is not something BDStyler chooses (the navigation is unchanged: only the track **At start** is shown for
  sure). Measured: ffmpeg's PGS decoder honors the flag (`-forced_subs_only`). Found in a binary, not run:
  libbluray 1.3.4 prints *forced_on_flag not implemented*. Not run at all: VLC, ffmpeg's `bluray:` protocol and
  any player. A PGS track copied from a video keeps the flags it has
  ([Subtitles](03-subtitles.md#forced-subtitles), [BLURAY_MENUS.md](../BLURAY_MENUS.md)).
* **The colors and places of an ASS or SSA track** (**experimental**, since 1.5.0, a choice of the track): drawn in
  true colors, each screen is written with a palette of its own of up to 254 colors and the transparent one, as the
  pictures of a DVD are, and a line at the top shown with one at the bottom is **one picture** that covers both.
  **No player has been tried with it**: a palette of that size for each screen, and a picture that large, are new
  from BDStyler. The decoder model never refuses such a picture (the pre-roll of a whole frame is 194.4 ms, less
  than the 0.2 s between two screens), so nothing is dropped for its weight. The picture of the script is stretched
  over the whole picture of the disc (a script made for a letterboxed video lands differently from a player of
  ASS), and the text never goes nearer to an edge than the margins of the disc. Several cues of one alignment that
  the script puts at different places are drawn over each other. A track that does not ask is unchanged
  ([Subtitles](03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental)).
* The picture subtitles of a DVD (VobSub) or of a television recording (DVB) are **converted** to PGS
  (**experimental**, since 1.5.0). No player has played such a track (pictures scaled up from 480 or 576
  lines, with several colors each, are bigger than the ones of a text), and the conversion was tried on streams
  made by ffmpeg's own encoders, **not on real DVD rips or recordings**: forced subpictures (the flag of a
  whole stream is carried over, the one of a single subpicture is not), several DVB regions, display definition segments (HD DVB), subpictures with no
  end, a VOB without its palette and jumps in the timestamps of a source may differ
  ([Subtitles](03-subtitles.md#picture-subtitles-dvd-dvb)). It reads the video one more time, and a
  film of 1,500 subtitles takes about two minutes more on one core of a computer (more on a phone). The
  qualification disc `--bitmap-subtitles` ([QUALIFICATION.md](../QUALIFICATION.md), checklist P) has two
  converted tracks, one made as a DVD makes them and one as a DVB recording does, to try on a player.
* No XSUB (DivX), closed caption or teletext picture subtitles, no PGS made for another picture size, no
  subtitle file in another format than SRT, ASS, SSA or WebVTT (`.sub`, `.sup` and the other formats are
  ignored); 32 tracks per title at most. An ASS or SSA file or stream keeps its text, italic, bold,
  underline and top, middle or bottom place, and nothing of its fonts; its colors, margins and points only
  when the track asks to keep its styles (**experimental**, above); a WebVTT file keeps its text, italic, bold
  and underline and none of its cue settings or colors.
* **The time offset of a track** (since 1.5.0, not experimental): it moves the times of what the disc already has,
  of every kind of track, and it was **not tried on a player yet**. What it pushes before the start of the video
  or past its end is not burned (and counted in the log); a copied PGS screen that a negative offset would cut at
  the start is dropped whole where a text screen starts at 0 ([Subtitles](03-subtitles.md#shifting-a-track-in-time)).
* **The qualification disc** made with `--subtitle-formats` ([QUALIFICATION.md](../QUALIFICATION.md), checklist Q)
  has four tracks that try all this on a player: an ASS file that keeps its colors and places, a WebVTT file, a
  track delayed by 1500 ms and a forced track. Every row of it says **not tried on a player yet**.
* The look is one for the whole disc (three sizes, white or yellow, three outlines, three margins, a box that
  is experimental, a font of the computer), except for the color and the size of a track drawn from a text,
  which a track may have of its own. A PGS track copied from a video, and a picture track converted from a
  DVD or a TV recording, keep their own pictures. None of it has been tried on a player.

**The menus**

* 1920 × 1080 (1280 × 720 on a 720p disc, an experiment that was played in part on one player at 50 frames a
  second, the checklist not run: all the menus of a disc have the size of its video format); one page per menu (the
  pages of a generated chapter menu are menus of their own, see below).
* **What follows a menu after its duration** (since 2.13.0), **experimental and never tried on a player**
  ([Menus in depth](04-menus-in-depth.md#the-end-of-a-menu)): stop the playback, play a title or show another menu.
  Without it a menu has no time-out. A player may still end a still menu early, for instance on **Play**.
* **A video behind a menu** (since 2.8.0), **experimental and never tried on a player**
  ([Menus in depth](04-menus-in-depth.md#a-video-behind-a-menu)): on 1080 and 720p discs, AVCHD ones
  included, with its own sound left out. Software checks read such clips back; each such menu takes a few
  minutes to encode and a lot of room (at most about 445 MB for five minutes), and the qualification disc
  `--video-menu` ([QUALIFICATION.md](../QUALIFICATION.md), checklist X) waits for a player. A pop-up menu has
  none.
* **The length of a menu clip and the fades of its music** (since 2.8.0), **experimental and never tried on a
  player** ([Menus in depth](04-menus-in-depth.md#the-length-of-a-menu-clip-and-the-fades-of-its-music)).
* **The text of a video button apart from its picture** (since 2.8.0), **experimental and never tried on a
  player** ([Menus in depth](04-menus-in-depth.md#the-text-apart-from-the-picture)): the pictures of such a
  button are larger, and the pictures of the buttons of a menu are limited by the memory of a player, which
  only buttons laid over one another can reach.
* **A video thumbnail on a button** (since 2.2.0), **experimental and not tried on a player yet**: a button
  shows a picture taken from a video, burned in the **background** of the menu while the area of the button is
  made transparent in its three pictures ([Menus in depth](04-menus-in-depth.md#the-video-thumbnail-of-a-button)).
  A button of a pop-up menu shows none: there is no background to burn it in, so the play sign is burned in
  its place, and the checks say so. What is known of it, and what is not:
  * **No player was tried with it.** How a player shows a button whose area is fully transparent, in its normal,
    selected and activated states, is not known. The picture is part of the video of the menu and is
    **compressed** like the rest of the background, so it is less sharp than the frame it was taken from.
  * **The colors are not exact.** A source that carries no color tags is read by ffmpeg as BT.601 even in HD:
    measured on flat bars, (200, 50, 50) comes out as (187, 31, 51), up to 19 levels of difference, where the
    same pixels tagged BT.709 are within 2. Then the background is converted to video by the menu encoder
    (`bdmvkit`, which this program does not change) with the BT.601 matrix and tagged BT.709, so that a player
    that follows the tag shows (200, 50, 50) as (212, 62, 47) (grays are exact). The second shift applies to
    **every** menu background, not only to thumbnails, and the editor, which shows the picture as it is taken,
    does not show either.
  * **No tone mapping.** The picture of an HDR video is taken as its decoder gives it and looks washed out. A
    video with a rotation tag is turned upright by ffmpeg itself (checked on one file with a 90 degree tag);
    BDStyler does nothing for it.
  * **A border wider than 4 pixels moves the picture, the sign and the label.** The box of the picture is cut
    from the content of the button, inside the widest border of its three states, so a button with a border of
    5 pixels or more in one state has them a little further in, in all of its states (a button that shows no
    video is unchanged).
  * **In a new button, the label takes one line, in smaller letters.** It has what is left under the picture,
    27 pixels in a button 90 pixels high with the default borders: the 40-pixel letters of a new button are
    drawn at 22. Where the room is less than 1.6 times as high as the letters drawn (with 40-pixel letters and
    the default borders, in a button less than 187 pixels high), a label shows one line only, its first:
    shorten it, or widen the button. In a higher room it wraps as in any button, but two lines show whole only
    in a button about 255 pixels high with Arial and 300 with Segoe UI: lower, they are cut at the top and the
    bottom, losing accents and the tails of letters and, near 187 pixels with Segoe UI, much of the second
    line. A font with tall lines, such as Comic Sans MS, can lose a few pixels of a single line. The chapter
    menus that BDStyler makes shorten long names with “…”.
  * **The border is drawn over the picture.** The box is a rectangle of whole pixels, and the border of the state
    is drawn over it: with a large corner radius and a thick border (typically the selected or activated state),
    the rounded inner corners of the border cover the corners of the picture, as they do in the editor.
  * **A thumbnail is part of the background**, which a player cannot highlight: only the border, the fill
    around the box and the label change with the state of the button.
  * **A refused compilation has already paid for it.** The pictures are taken before the plan of the disc is
    checked and the menus are drawn, so a compilation that is then refused has already spent the extraction
    (about a tenth of a second for a picture of a short local file, more for a long file or a network drive);
    `validate` says what would keep a picture without extracting anything.
  * A picture that cannot be taken (ffmpeg missing or failing, a file that is gone, a file that does not answer
    in 30 seconds) leaves the **play sign** and is said in the warnings, with the count of the pictures taken
    and kept ([the checks](../reference/checks.md#menus-and-buttons)); it never stops the compilation.
  * The page of buttons itself stays small: about 0.15 MB of interactive data for a page of twelve buttons,
    borders and labels included, with thumbnails or with plain boxes (measured), against 2.3 to 2.5 MB when
    photographs are put inside the objects of the buttons.
* No sound on the buttons, no animated buttons.
* **The shape of a button** ([Menus in depth](04-menus-in-depth.md#the-shape-of-a-button)) is **not tried on a
  player yet**. A button that is not a rectangle still has the box of a rectangle, which is what the remote
  control moves between, so two boxes that overlap are still two buttons that overlap, and a long label in a
  narrow shape runs past its outline onto the menu.
* **A picture on a button** (since 2.2.0), **not tried on a player yet**: a button shows one picture for its
  three states or one for each, drawn the same way by the editor, by the disc on a computer and by the Android
  application. On the disc all the buttons of a page share **one palette of 254 colors** and there is **no
  dithering**: a flat logo is kept as it is as long as the pictures of the menu have 254 colors or fewer
  together, and a photograph is cut into bands where its colors are smooth, the more visibly the more
  pictures the menu holds ([Menus in depth](04-menus-in-depth.md#the-palette-of-the-buttons)). A photograph
  weighs, in the stream of the menu, about half a byte for each pixel of each state (twelve buttons of
  620 × 110 pixels, a different photograph for each state: 1.1 MB, against 0.14 MB for plain boxes), more with
  grain, and it is **read back by software only**: where the packets of such a stream sit in the clip of the
  menu was looked at on that disc (the last of them comes before the time the menu is shown, by the
  arrival times that BDStyler writes, and they are crowded into a short moment: about 113 Mbit/s over
  83 ms, where the stream of a disc is 48 Mbit/s), and **no player was tried with any of it**. A picture
  that is missing or cannot be read is announced before the disc is written and leaves the plain box
  ([the checks](../reference/checks.md#menus-and-buttons)).
* **The qualification disc** made with `--image-buttons` ([QUALIFICATION.md](../QUALIFICATION.md), checklist S)
  has six buttons that try the pictures on a player: a picture for each state, one picture whose border alone
  changes, a picture with transparent parts on a plate, a smooth picture of more colors than a palette holds,
  a picture that is not there and a button with none. The software checks read the pictures back from the clip of
  the menu. Every row of it says **not tried on a player yet**.
* **The qualification disc** made with `--thumbnails` ([QUALIFICATION.md](../QUALIFICATION.md), checklist T) has five
  buttons that try a frame of a video on a player: the four buttons of the chapter menu show the movie at their
  chapter (a band of the color of the chapter across the movie tells the four apart) and "Bonus" of the main menu shows
  the bonus. The frame is burned in the background of the menu and the area of the button over it is transparent. The
  software checks read the menus back from the clips and compare each box with the frame cut straight from the video.
  Every row of it says **not tried on a player yet**.
* **A chapter menu made by BDStyler** (since 2.2.0), **not tried on a player yet**: **Generate the chapter menu…**
  makes the pages of a title, a grid of chapter buttons on each, with **Previous**, **Back** and **Next**
  ([Menus in depth](04-menus-in-depth.md#chapter-menus-made-from-the-chapters-of-a-title); without **Back** when the
  pages are [the disc's menu](04-menus-in-depth.md#chapter-pages-as-the-discs-menu), which no player has shown
  either). What is known of it, and what is not:
  * **No player was tried with it.** A page is an ordinary menu, so what was seen of the other menus applies to
    it, and nothing more: the largest page a player was tried with has **12 buttons** (the home menu of disc B on the
    LG BD350), and the largest disc 17 menus and 98 buttons in all
    ([On a set-top player](#on-a-set-top-player)). A grid of 5 columns by 4 rows makes pages of up to 23 buttons;
    the dialog warns above 12 and makes them all the same, with no guarantee.
  * **BDStyler sets no limit on the number of pages.** A title has as many chapters as it is given (a detection
    gives 999 at the most) and each page is a menu of its own, so a title of hundreds of chapters in a grid of one
    button makes hundreds of menus: no such disc was made, and none was tried on a player. The library under it
    (`bdmvkit`) refuses a menu of more than 9999 buttons, which a page of 23 buttons at the most never comes near.
    A page is the clip of a menu without music: about 80 KB for a page of two chapter buttons on the
    qualification disc (with a video behind the menu that the pages copy, each page has a clip of its own as
    long as such a menu's).
  * **The music of a menu is not copied** to its pages, and **the first page is not linked** when the pages have a
    **Back** button: nothing leads to it until you place a button that goes to that menu (pages that are the disc's
    menu start the disc).
  * **A page does not follow the chapters by itself.** **Update the chapter menu** brings it up to date when you ask,
    and the check `menu.chapters_stale` says when it is needed
    ([the checks](../reference/checks.md#menus-and-buttons)). The grid cannot be changed by an update: delete the
    pages and generate them again.
  * **A page of a title that has lost its video**, or of a title that was deleted, cannot be updated: the command
    says why, and the pages stay as menus.
  * **The picture of the video on the buttons** is the experiment of the thumbnails, off to start from, with all their
    limits above; the phone does not make it.
  * **The phone** makes the pages with a grid of 3 × 2, **Back** to the main menu and the look of the main menu; it has
    no screen of options (a choice of the grid, or of pages that are the disc's menu, is for the computer), and the
    font that cuts the names is its own, Liberation Sans ([Android in depth](11-android.md)).
* **The qualification disc** made with `--chapter-menus` ([QUALIFICATION.md](../QUALIFICATION.md), checklist U) has
  the plain disc with its chapter menu replaced by two pages of two chapter buttons each, the four chapters of its
  movie named by their times: the buttons that play a chapter, the two arrows between the pages, the button that
  goes back, and the two places that led to the old menu (the main menu and the end of the bonus) leading to the
  first page. The software checks play the project as a player would, read the written disc back, and compare it
  with what the sheet says and not with what the project asks. Every row of it says **not tried on a player yet**.
* Music is experimental.
* **Pop-up menus are experimental** ([Menus in depth](04-menus-in-depth.md#pop-up-menus)): one player has
  shown one. A title has one at most, on one page, without a background, a music or a time-out. It does
  not show which track is playing, and one that was changed by hand (beyond its colors and the outline and
  shadow of its labels) no longer follows its title when the tracks or the chapters change.
  Its buttons may not overlap, and they share 254 colors with all that is drawn around them. They show no
  video thumbnail, and pictures and shapes on them have not been tried on a player.
* On a remote that has one key for both menus (**TOP MENU / POP-UP MENU**), that key opens the pop-up menu
  during a movie that has one: the main menu is then reached through a button of it. The standard pop-up menu
  has that button; one that you draw needs it.
* A movie that is **copied in another picture size** than the one of the disc (1440 × 1080) has not been
  tried with a pop-up menu, which has the size of the disc: the checks say that a player may not show it.
* The graphic effects — outline, shadow, gradient, rotation by any angle, opacity — are for texts, images
  and shape elements. Of a button, only the label has an outline and a shadow, cut to what the button covers
  and drawn in the 254 colors of the buttons of its menu; its box has no effect, whatever its shape. A gradient
  is linear, between two colors; a shadow is one color, blurred; an image does not turn, and neither does a text
  ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)).

**The interface**

* On a computer, the name of the disc has no field yet
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)); its frame
  rate is chosen in the **Compile disc** dialog. What the disc does when it is put in has a box in the
  **Playback** section of the **Title** tab (and a command in the right-click menu of the title), **Play
  when the disc starts**, which offers a title or the main menu; another menu or a chapter is set in the
  project file, and the **Disc** tab on Android offers a menu too
  ([Menus in depth](04-menus-in-depth.md#main-menu-first-play-and-top-menu)).
* On Android: no burning, no grouping of elements, no making or editing of a photo slideshow (a project
  that has one is opened and compiled) and no import of a DVDStyler project; a shape turned by another angle
  than a quarter turn keeps the frame of its box before it turns.

## Known problems of 1.6.0

BDStyler 2.0 to 2.11 make the same discs, but for the effects of the menus, the pictures, frames and shapes of
the buttons, since 2.4.0, the pop-up menus, since 2.5.0, what Kodi needs (the menu clips, large button
pictures, the first milliseconds of a sound), since 2.6.0, the discs on DVD, since 2.8.0, the videos
behind a menu and the chosen menu lengths, and, since 2.11.0, for the projects that use them, titles played in
a row, tracks chosen by language, resumed playback and photo slideshows; and their **Compile disc** and
**Burn the disc** windows, drawn anew, work as those of 1.6.0: these problems are theirs too. The widths and
heights in pixels and points below were measured on the windows of 1.6.0, not measured again on those of 2.0.

* **The subtitles of 1.5.0 were tried on no player**: the box behind the text, the converted DVD and DVB
  tracks, the forced flag and the kept ASS styles are **experimental**; whether a player shows a forced track while
  the subtitles are off is not known, and a converted DVD or DVB track was tried only on streams that ffmpeg's own
  encoders made, not on real DVDs or recordings ([Subtitles](03-subtitles.md)).
* **Menu music**: the fix of 1.0.0 for the moment of black and the lost selection was played without
  fault on the Panasonic DP-UB150, and waits to be played on the LG BD350, the player that showed it.
* **macOS 14**: the macOS applications are built for macOS 13 and newer since 1.2.0. BDStyler was
  reported to work on macOS 13; no Mac with macOS 14 has started it yet ([Systems](#systems)).
* **A video whose sound starts before its picture** (an MPEG-TS file, as a television capture can be): when it
  is re-encoded, the film starts with its first picture held while that sound plays, longer for a capture cut
  in the middle of a group of pictures, until the first picture that can be decoded (a copy starts on its
  first picture, without that sound).
* **A PGS track of a video is judged by the size of the video**, not by the size that the track was
  drawn for: the track of a film cropped to 1920 × 800 is refused although it was drawn for 1920 × 1080,
  and a track drawn for 1280 × 720 in a 1920 × 1080 video is written as it is
  ([Subtitles](03-subtitles.md)).
* **`bdstyler-cli inspect` of a disc folder whose path is longer than about 245 characters** (Windows)
  reports what libbluray could not open as a fault of the disc.
* **Android: the border of a button wider than a side of the button is cut at the box of the button**
  in the menu shown while it is edited (that of a rectangle or an ellipse has been whole since
  2.0.0b3). The compiled disc has the whole border, as the computer shows it.
* **The Compile disc window needs about 900 points of width for its two columns**: 853 to 920 points in the
  five languages with DejaVu Sans at 9 points, 1036 in German at 11.25 points (Segoe UI, the font of Windows,
  was not measured). On a screen that leaves it less (a 1366 × 768 screen at 150 % leaves 879 points) the
  window is as wide as the screen and the settings scroll sideways, so that the part of the **Subtitles** group
  that is out of view is reached by scrolling ([Screens](#screens)).
* **On the smallest screens, the result of a burn or of a check of a disc can hide most of the log**: the window
  fits the screen, with its buttons in view, but on a screen of 911 × 512 points (a 1366 × 768 screen scaled to
  150 %) with its taskbar, only about a line of the log, or less with large text, may stay in view under the
  message of the result, and with large text the figures of the progress can be cut too ([Screens](#screens)).
* **A forced copy that makes the first picture of a video an IDR picture was tried on no player.** The
  clip is read back by ffmpeg, by libbluray and by the judges of the diagnosis, and a set-top player is
  stricter than a decoder. Most videos coded in CAVLC, a video flagged as interlaced (coded as fields, in
  MBAFF, or whole frames that are only flagged, as BDStyler's own 1080i discs are), a gap in the numbering
  of the pictures and a leading picture that a picture which stays depends on are refused with their
  reason. The check by decoding looks at windows, not at every picture, and the rewrite needs the
  room of one more copy of the clip in the work folder, which the estimate of the compilation does not
  count ([Video and audio](02-video-and-audio.md)).
* **No disc that starts with a title has been tried on a player.** BDStyler locks no key of the remote
  during that title, so that a player may let the viewer skip it, and the simulation starts from the menu
  that is open instead of playing it ([Menus in depth](04-menus-in-depth.md)).

## Known limits of 2.11.0

* **None of the new features was tried on a set-top player**, neither the LG BD350 nor the Panasonic
  DP-UB150: [titles played in a row](04-menus-in-depth.md#titles-played-in-a-row), tracks chosen by
  [language](04-menus-in-depth.md#sound-and-subtitles-chosen-by-language),
  [**Resume playback**](04-menus-in-depth.md#resume-playback-experimental) and
  [photo slideshows](02-video-and-audio.md#photo-slideshows-experimental) (both experimental), and the discs of
  projects [imported from DVDStyler](06-files-and-settings.md#importing-a-dvdstyler-project-experimental).
  BDStyler's own judges read back the first three, and libbluray played **Resume playback** in automated tests;
  what a set-top player does with the suspended movie and with a list of titles is not known.
* **A list of titles**: a player that lets the remote jump straight to another title in the middle of it keeps
  the list, so that a later title of it could go on to the next one.
* **Resume playback** remembers one video only, and the button does nothing with none to resume; it was not
  specifically tried on an AVCHD disc.
* **Slideshows**: made and edited on a computer only; the time that a large one takes was not measured.
* **The DVDStyler import was never tried on a project made with DVDStyler**: it was written from its file
  format and tested with files written for the tests.
* **The new Android features** (selection of several elements, copy and paste, simulation, templates of your
  own, the new actions) were run on no phone or tablet.
* **A project saved by 2.11.0 no longer opens in any earlier version**: the project file is at schema 15.

## Known limits of 2.10.0

* **The places of the chapter names and the Style tab of several items were tried by automated tests only**, and
  rendered without a display: not by hand, on a player, on macOS or Linux, or with a screen reader.

## Known limits of 2.9.0

* **The new behavior of the interface was tried by hand for a few minutes only**, on one computer (Windows 11
  on Arm), with a sample project and a draft compilation. On macOS and Linux it was exercised by automated
  tests only, and no screen reader was tried.
* **The number of a button can still be under a resize handle**: one of the box around several selected
  elements; one of the button, when it is very narrow on screen (under about 16 pixels wide) between close
  buttons; or one of its selected label, laid over the picture, that stands on it. Zoom in, or select something
  else, to read it.

## Known limits of 2.8.0

* **Nothing of the video behind a menu, of the length and fades of the menu clips, or of the text apart from a
  video button was tried on a player** ([above](#on-a-set-top-player)). The video behind a menu has a checklist
  on the [qualification disc](../QUALIFICATION.md) (`--video-menu`, section X).
* **The resize of several elements, and the text apart from a button, were exercised by automated tests only**,
  not by hand on a screen; the Android screens of these features were not run on a phone or a tablet.
* **A project saved by 2.8.0 no longer opens in any earlier version**: the project file is at schema 14
  ([Files and settings](06-files-and-settings.md#the-project-file)), whether or not it uses any of these. Keep a
  copy of the projects that you still want to open in another version. The same goes for the
  [templates](05-templates.md#the-bdtemplate-file) that it saves.

## Known limits of 2.7.0

* **A project saved by 2.7.0 no longer opens in any earlier version**: the project file is at schema 13
  ([Files and settings](06-files-and-settings.md#the-project-file)), whether or not a text follows the name of
  a video. Keep a copy of the projects that you still want to open in another version. The same goes for the
  [templates](05-templates.md#the-bdtemplate-file) that it saves.
* **The names of the videos in texts were checked by automated tests**, on the computer and on Android's
  editor, not by hand.

## Known limits of 2.6.0

* **AVCHD discs on DVD were tried on no player** ([above](#on-a-set-top-player)), and BDStyler's own judges do
  not check what sets AVCHD apart (the version of the navigation files, their extension data, the rates).
* **No real DVD was burned** by BDStyler ([Burning](#burning)); for a first try, take a rewritable disc.
* **On macOS**, when no speed is chosen, `hdiutil` is asked for 2× on a DVD too, not 4×, and nothing warns
  that an image of a Blu-ray disc is about to be burned on a DVD.
* **A project saved by 2.6.0 no longer opens in 2.5 or any earlier version**: the project file is at schema 12
  ([Files and settings](06-files-and-settings.md#the-project-file)), whether its disc is a DVD or not. The same
  goes for the [templates](05-templates.md#the-bdtemplate-file) that it saves.

## Known limits of 2.4.0

* **Pop-up menus were tried on one player** ([above](#on-a-set-top-player)), and in one software player,
  VLC. In 2.2.0rc1, their buttons for the chapters only close the menu on that player (corrected since). The
  two discs of those trials were made before 2.4.0 was put together: no disc that it made has been played.
* **A button of a pop-up menu shows no video thumbnail**: the play sign is burned in its place, and the
  checks say so. **Pictures and shapes on its buttons** have not been tried on a player.
* **Their controls** in the window were checked by automated tests and by pictures taken without a screen; on
  **an Android phone or tablet they have never run** ([Android in depth](11-android.md)).
* **A project saved by 2.4.0 no longer opens in 2.3 or any earlier version**: the project file is at schema 11
  ([Files and settings](06-files-and-settings.md#the-project-file)), whether the project has a pop-up menu or
  not. Keep a copy of the projects that you still want to open in another version. The same goes for the
  [templates](05-templates.md#the-bdtemplate-file) that it saves.
* The texts of the pop-up menus in English, German, Spanish and Italian were not reviewed by a native
  speaker.

## Known limits of 2.1.0

The new window of 2.0.0 was checked by automated tests and by pictures of it taken without a screen, in
the five languages of the interface, from a window of 1280 × 750 pixels up to one of 1920 × 1000;
**nobody has reported using it for a whole project on a real screen yet**. What was not checked, or is not
as it should be:

* **Before 2.1.3** (on the earlier lines, before 2.0.5, 1.6.6, 1.5.7 and 1.4.11), BDStyler cannot use the
  ffmpeg of most recent Linux systems.
* **What 2.1.0 adds** — the links of templates, `bdstyler-cli templates` and `new`, `burn --saved-settings` —
  is checked by automated tests, and `new` by one run on Linux with ffmpeg; the boxes of **Save as template**
  have not been seen on a real screen, and no player has played a disc made from a project of `new`.
* **A window lower than 700 pixels** was not checked: a Full HD laptop screen at 150 % leaves about 670 pixels
  under its taskbar, and the window then opens no larger than that screen ([Screens](#screens)). The window
  asks for at least **473 pixels in height without a project and 574 with one open** (479 and 583 with a text
  at 11.25 points), and for a width that goes with the language and with the title bar: **775 pixels in
  English to 829 in German** where BDStyler draws its own (on Windows, unless the title bar of the system is
  chosen in the Preferences; 787 to 846 with a text at 11.25 points), 665 in English to 701 in Spanish where
  the system draws it (668 to 725 at 11.25 points). They were measured with the fonts of Windows 11 at 150 %:
  the fonts of Linux and of macOS were not. On a screen smaller than that, a part of the window stays out of
  the screen.
* **The title bar that BDStyler draws on Windows** was not used with the mouse (moving, resizing by the
  edges, the Snap Layouts of Windows 11).
* **The Windows and Linux applications** were only started by the continuous integration (the
  window was run from its sources on Windows); those of Linux were also tried in containers.
  BDStyler was reported to work on macOS 13 ([Systems](#systems)), without a word on the menu bar at the top
  of the screen, which was not looked at.
* **In a narrow pane**, the description of a track is cut in the tables of the **Title** tab (point at it
  to read it whole, or widen the pane), and the resolution of a menu, in the **Properties** tab, wraps
  onto two lines.
* **The light mode, and the system's mode**, which is the default since 2.0.0rc1 (the betas were dark until
  the user chose), are checked by tests (the contrast of every pair of text and ground, in both modes) and by
  pictures taken without a screen. That the window follows the system when its mode changes while BDStyler is
  open was tested by simulating the change, not by changing the mode of a system.
* **The window of 2.0 on an Android tablet** was seen running on one tablet only, with the third beta (a
  capture of the window opened on a new project, which showed the cut names that 2.0.0rc1 corrects): its
  screens are compiled and checked by lint, and its colors, its icons and what it asks of the engine are
  tested, but its gestures were never seen, nor a whole project edited on one, nor this version
  ([The tablet window](11-android.md#the-tablet-window-20)).
* **The graphic effects** (an outline, a shadow, a gradient, a turned shape, a translucent image) are
  tested, and their pictures were looked at, but **one player only has shown some of them**, not looked at
  closely ([above](#on-a-set-top-player)), and their controls on **an Android phone or tablet have never
  run** (they are compiled and checked by lint). The texts of the effects in English, German, Spanish and
  Italian were not reviewed by a native speaker.
* **The release candidate 2.2.0rc1 had a pop-up menu, which the releases of 2.2 and 2.3 do not have**: they
  refuse a project of the candidate that has one. 2.4.0 opens those projects and keeps their menus
  ([the reference](../reference/project-file.md#the-files-of-220rc1)). Do not stay on the candidate: it
  receives no fix ([SECURITY](../../SECURITY.md#supported-versions)).
* **A project saved with the outline and the shadow of button labels (schema 16) no longer opens in 2.12.0
  and the releases before it**, which would drop them when they saved it again: every project saved by a version
  that has them is at schema 16, whether or not a label has any. Keep a copy of the projects that you still want
  to open in another version.
* **A project saved with the shapes of the buttons (schema 10) no longer opens in the releases without
  them**, 2.2.1 included: they would drop the shapes when they saved it again.
* **A project saved by 2.2.0 no longer opens in the releases before it**: the project file is at schema 9,
  and 2.0 and 2.1 (2.0.0rc1 to 2.1.3), which write schema 7, and the release candidate 2.2.0rc1, which writes
  schema 8, refuse it ([the project file](../reference/project-file.md),
  [Files and settings](06-files-and-settings.md#the-project-file)). The same goes for a project of 2.0
  (2.0.0rc1 and later) in 1.x and in the betas of 2.0 (schema 7).
  **A project of 2.0.0b3 is to be opened by 2.0.0rc1 or later**: it says schema 6, which releases 1.5 and
  1.6 know, so they open it, but they know none of its effects and drop them when they save it again. Keep a
  copy of the projects that you still want to open in another version.

The [CHANGELOG](../../CHANGELOG.md) lists what each release changed, and the
[issues](https://github.com/pprriieeuurr/BDStyler/issues) of the project what is known since.

Next: [Android in depth](11-android.md).
