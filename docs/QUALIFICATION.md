# Qualification on a set-top player

Two set-top players have played test discs so far: an LG BD350, then, on 2026-12-10, a Panasonic DP-UB150,
which passed the whole checklist but C11 — it did not show the PGS subtitle track taken from the video, as
BDStyler copied it up to 1.1.0; fixed in 1.1.1 and passed there on 2026-12-12 (§5). On 2026-12-11 that Panasonic
also played, **in part**, five discs that the project owner made from the work in progress of release 1.3.0
(before its audio, loudness and copy work): a 720p disc at 50 pictures a second (`--video-format 720`), two discs
at 25 and at 29.97 pictures a second written as 1080i of whole pictures (`--cadence 25` and `--cadence 29.97`), a
deinterlaced interlaced source on a disc at 23.976 (`--interlaced`) and native 1080i at 25 with the fields of the
source kept (`--fields`). Each disc started and its movie played with its subtitles, with no delay and nothing odd
noticed; **the checklists I, J, K and L were not run** (menus, chapters, audio switching and every row of those
sheets stay unchecked), and all these features stay experimental. On 2026-12-12 it passed the whole checklist of a
disc of 1.3.0 that keeps a **DTS and an LPCM** sound track (`--keep-audio`, its sound going to a television; §5).
On 2026-12-23 it played a disc whose movie has a **pop-up menu** (`--popup`): checklist W passed but for the buttons of the
chapters, which closed the menu and left the movie where it was. Corrected, they passed there on 2026-12-25 (§5).
What follows is the story
of the LG BD350, reported at first as "a fairly old Panasonic" (corrected on 2026-12-06). Discs 1 and 2 (trials reported on 2026-12-03): most tests pass,
three fail — results, causes and fixes in §5. A third disc never reached that player (new BD-R discs were
needed), though VLC and VideoByte play it without fault, like the previous ones; a fourth, made with
version 0.10.0, took its place, with two more for the experimental options (§5). These three were burned
on 2026-12-06 by BDStyler itself (§2) and tried the same day: the player reads them — the picture of the
menu, the movie, the music of a menu — but **draws none of their buttons**, which answer the remote all
the same. The cause was found in the palette of the menus, as releases 0.4.0 to 0.10.0 chose it, and
fixed in 0.11.0: the player draws the buttons of the discs made since. On 2026-12-08, the two discs of
release candidate 1.0.0rc1 passed the whole checklist there but H2 — the music of a menu, starting again,
blacked the screen and lost the selection —, fixed in 1.0.0 and not played since (§5).
The discs are read back by software — libbluray, ffmpeg, Windows, parsers written for the occasion — but the
remaining risks are **hardware** ones ([SPIKE_BDMVKIT.md](SPIKE_BDMVKIT.md) §7): packet timestamps (ATS),
menu (IG) and subtitle (PG) packets without DTS, execution of the navigation commands (HDMV), recognition of
the file system (UDF 2.50). The **qualification disc** puts them all to the test, and this document says what
to do and what to look for, test by test.

The disc describes itself: the picture shows the title, the current chapter with its expected start and the
elapsed time; each audio track has its own tone; each subtitle announces the time at which it should appear.
A remote control and a pair of eyes are all it takes.

The disc's own text is in French (titles, buttons, subtitles): the checklist quotes it verbatim, with an
English gloss where useful.

## 1. Building the disc

```powershell
.\.venv\Scripts\python tools\make_qualification_disc.py
```

You need the development environment with the disc extras (`pip install -e ".[dev,disc]"`) and `ffmpeg` /
`ffprobe` (with `libx264`) on the `PATH`. Allow a few minutes: 7 min 05 s of 1080p video are really encoded
(H.264 High 4.1, standard quality: CRF 19; the high quality and the video fitted to the disc have not been
tried on a player). In `out\qualification\` (a folder ignored by git):

| File | Contents |
| --- | --- |
| `BDSTYLER_ESSAI.iso` | the image to burn (UDF 2.50, read back and verified) |
| `BDSTYLER_ESSAI\` | the same disc as a folder (`BDMV\`, `CERTIFICATE\`) |
| `fiche-de-test.md` | the test sheet: identity of the disc (SHA-256), software checks, **checklist to fill in** |
| `essai.bdstyler` | the project, to open in BDStyler to see how the disc is made |
| `medias\` | the test videos and subtitles |

The tool refuses an output folder that is not empty (`--out` to choose another one, for example
`--out out\qualification-3` for a third disc) and ends with **software checks**: streams of each clip, ATS,
bounded non-video PES packets, timestamps (DTS) of the subtitles rendered by BDStyler, subtitles shown by
ffmpeg's decoder at their moment, languages declared by the playlists, the independent judges of
`bdstyler.diagnostics` (the disc does what the plan asks, the palette of the buttons of each menu leaves
entry 255 alone, UDF structures of the image), libbluray on the folder and on the image. Only burn if the
last line says "RESULT: all passed". The build date is written at the bottom right of the main menu: it
tells two test discs apart in front of the player.

For this disc as for every BDStyler disc (the spike's reference disc included), libbluray writes
`00001.m2ts: no timestamp for SPN 0`. Read in its sources (1.5.0): it is a **debug** message from the
function that updates the elapsed time, when the entry point map gives no time for the packet being read; it
then returns 0 and playback continues. That this packet is the very first one of the clip, placed before the
first entry point, is an unverified deduction. To keep in mind for C1 and C2 (start of playback, time shown
by the player).
`--draft` (fast encoding, **not compliant**) and `--quick` (short titles) only serve to check the tool:
**never burn those versions**.

`--copy [FORMAT]` makes a disc whose **bonus video is copied without re-encoding** (experimental): the tool
encodes the bonus the way a Blu-ray wants it (bdmvkit's settings, a key picture on its second chapter) and asks
for its copy ("Copier sans ré-encoder (expérimental)"); the writing examines the copied clip picture by picture
(`bdmv/video_copy.py`) and moves its chapters onto its key pictures. `--copy` alone is the disc that it has
always made, a bonus in **1080p at 23.976** (`1080p23.976`): a player has played such a copy (§5). **Since
1.3.0**, `--copy FORMAT` makes the same disc in another format that the copy accepts, one for each row of the
table of `bdmv/copy_rules.py`: `1440x1080p23.976` (anamorphic: 1440×1080 pixels flagged 4:3, a 16:9 picture on a
disc declared 1080p), `1080i25` and `1080i29.97` (a real interlaced video, its fields coded as MBAFF with their
picture timing, top field first, on a disc at that rate, declared 1080i; a white bar crosses the picture of the
bonus at every field, so that the order of the fields can be seen), `720p23.976`, `720p50` and `720p59.94` (the
disc, its menus and its movie are 1280×720 as `--video-format 720` makes them, at that rate). **None of those
six formats has been tried on a player yet**: the sheet of each says so. Eight more software checks make sure
the video was copied rather than re-encoded and judge its clip, by readers that share no code with the writing:
the plan asks for the copy and names the format, the writing copied (it re-encodes a copy that its examination
refuses, and says so), the examination of the clip finds nothing, ffprobe and the SPS read the size, the shape of
the pixels, the rate and the scan of the format, **the decoded pictures of the clip are those of the source**
(`framemd5`: a video that was encoded again does not have them), and `index.bdmv`, the clip information files,
the PlayLists and the menus declare the video format and the rate of the format. The sheet adds checklist G (§3),
which holds G1 to G3 and, for a format other than the default, the row of that format. A format other than the
default is tried **alone**: `--copy FORMAT` does not go with `--music`, `--interlaced`, `--fields`, `--cadence`,
`--keep-audio`, `--loudness` nor `--video-format 720` (the disc is that format from end to end), and the tool refuses
them, naming the first, with status 2; an unknown format is refused too. Make it a disc of its own, one for each
format (`--out out\qualification-copie`, `--out out\qualification-copie-1080i25`…).

`--music` makes a disc whose **main menu plays a music** again and again (experimental): three rising notes
of 5 s each (262, 330 and 392 Hz), then 5 s of silence — 20 s in all, so that the moment the music starts
again is heard; the clip of the menu holds it 15 times in a row (5 minutes), as BDStyler repeats any music
shorter than that. The two other menus stay silent, and "Langues (essais)" gets one more button, "Audio 2, puis
menu" (audio 2, then the menu). Five more software checks listen to the clip of the main menu (one stereo
AC-3 track, the music 15 times in a row, its notes in order, its silence, its first note again at 20 s) and
make sure that the other menus have no sound, and the sheet adds checklist H (§3). The compilation warns, as it does for any project with a music,
that the function is experimental. The disc sets the audio track chosen again when each movie starts (since
0.17.1): H6 and H7 check that playing the music of a menu does not lose it. Make it a disc of its own too
(`--out out\qualification-musique`): one player has played the music of a menu, checklist H included,
on a disc whose clip held the music once (§5).

`--video-menu` makes a disc whose **main menu plays a video** behind its texts and buttons, again and again
(since 2.8.0, experimental, **not tried on a player yet**): 10 s of a white bar crossing the screen, color
patches and the time of the video (2 s with `--quick`), in a clip of 5 minutes that holds it 30 times in a row.
Five software checks read the clip of the main menu back: how long it lasts, that the picture moves, that it
goes on without a stop where the video loops, that it shows the same picture a loop later, and that what the menu
draws over the video is there. The sheet adds checklist X (§3). The compilation warns that the function is
experimental. It goes with `--music` (the menu then has its sound too) and with no other option. Make it a disc
of its own (`--out out\qualification-video-menu`).

`--interlaced` makes a disc with **a third title, an interlaced source** that BDStyler deinterlaces
(experimental: **played in part on one player** — a Panasonic DP-UB150, 2026-12-11: the disc started and the movie
played with its subtitles, with no delay; the checklist I has not been run). The tool makes a 1080 movie coded with fields, at the rate
of the disc — 23.976 pictures a second, each of two fields 1/47.95 s apart, the top one first, the way a
camcorder or a TV capture codes its own at 25 or 29.97 pictures — in which a white bar crosses the picture at
a steady speed (720 px a second, 15 px between two fields), with a 550 Hz tone (AC-3 2.0); 3 min 05 s more
video are encoded (20 s with `--quick`). The title keeps the default choice of its "Désentrelacement"
setting, "Automatique (selon l'analyse)": the analysis says the video is interlaced, so the encoding
deinterlaces it (bwdif, before any scaling), and the compilation warns of it. Its button, "Source
entrelacée", is the last one of "Langues (essais)" (a sixth with `--music`), and the title ends back in that
menu. Six more software checks judge its clip: its streams as for the others, then `idet` (ffmpeg's
detector of interlaced pictures) finds that the source made by the tool does comb — or the next check would
prove nothing — and that its clip on the disc no longer does; libbluray lists the third title. The sheet adds
checklist I (§3). Make it a disc of its own too (`--out out\qualification-entrelace`).

`--fields` makes a disc with **a third title in real 1080i** (experimental: **played in part on one player** — a
Panasonic DP-UB150, 2026-12-11, native 1080i at 25 with the fields of the source kept: the disc started and the movie
played with its subtitles, with no delay; the checklist J has not been run; native 1080i at 29.97 is not tried on a
player):
the same interlaced source, but its fields are **kept** instead of being deinterlaced, and the title is
written as 1080i with the top field first (the "Désentrelacement" setting of the title is "1080i natif
(expérimental)"). 1080i exists on a Blu-ray at 25 or 29.97 pictures a second only, so this disc is **at 25
frames per second**: the three videos of the tool are made at 25 pictures a second (the interlaced one: 50
fields a second, the bar moving 14.4 px at each field), and the compilation converts none of them. The
"Source entrelacée" title and its button are the same as with `--interlaced`. Four more software checks judge
its clip, by three readers that share no code with the writing: `idet` finds that the source made by the tool
does comb and that its clip still does — fields of different times, the top one first —, ffprobe reads
`field_order` `tt` in the clip, and its SPS says that the fields are coded as MBAFF; libbluray lists the
third title. The sheet adds checklist J (§3) instead of checklist I. `--fields` does not go with `--copy`
(the copied bonus is at 23.976, or in a format of its own, tried alone), with `--music` nor with
`--interlaced` (the third title is one or the other): the tool refuses them. Make it a disc of its own
(`--out out\qualification-1080i`). To make *your own* disc at 25 frames per second, see
[Interlaced videos](advanced-guide/02-video-and-audio.md#interlaced-videos).

`--cadence 25` or `--cadence 29.97` makes a disc **at 25 or at 29.97 frames per second, with two more titles
made from a source at twice that rate** (experimental: the discs at 25 and at 29.97, written as 1080i of whole pictures,
were **played in part on one player** — a Panasonic DP-UB150, 2026-12-11: each disc started and the movie played with
its subtitles, with no delay; the checklist K has not been run; the fields built from a source at twice the rate are **not
tried on a player yet**; before that day the discs that a player had played were all at 23.976). The movie and the bonus are made at the rate of the disc, so nothing of them is
converted: they are written as every BDStyler disc at those rates is, as whole pictures that the index, the
playlists and the clips declare 1080i. The source of the two new titles is a progressive 1080 movie at **50**
(59.94 with `--cadence 29.97`) pictures a second, "TITRE 3 · CADENCE DOUBLE", in which a white bar crosses a
black lane at a steady speed (720 px a second: 14.4 px between two pictures at 50, 12 at 59.94), with a 770 Hz
tone (AC-3 2.0); 3 min 05 s more video are encoded **twice** (20 s with `--quick`). The two titles play that
same source and differ by one setting, "Désentrelacement": "Cadence double : images supprimées" (the automatic
choice: one picture in two is dropped, as every 50 or 59.94 fps video is on such a disc, so the bar has 25
positions a second, 30 at 29.97) and "Cadence double : trames (1080i)" ("1080i natif (expérimental)": real
fields are built from the pictures, top field first, so the bar has 50 positions a second, 60 at 29.97). Their
buttons are the last two of "Langues (essais)", which then holds its six, and each title ends back in that
menu. The software checks read the rate of the source and of the four clips (ffprobe), the format and rate
that `index.bdmv` and the CLPI of the four clips declare (`bdstyler.diagnostics`), and judge both new clips
the way the `--fields` one is judged — ffprobe, `idet`, the SPS — and by the position of the bar in **each
field**: a new place at every second field in the first clip (two fields of one picture), at every field in
the second, never going back. The sheet adds checklist K (§3). `--cadence` does not go with `--copy` (the
copied bonus is at 23.976, or in a format of its own, tried alone), `--music`, `--interlaced` nor `--fields` (the
last menu holds six buttons, and the disc is one experiment at a time): the tool refuses them. Make it a disc of
its own, one per rate (`--out out\qualification-25`, `--out out\qualification-2997`). Run it without `--draft`: the draft encoding
is not High 4.1, and each of the four clips then fails the check that says so, as on any `--draft` disc.

`--video-format 720` makes **the same disc as a 720p disc at 50 pictures a second** (experimental: **played in part on one
player** — a Panasonic DP-UB150, 2026-12-11, at 50 pictures a second only: the disc started and the movie played with
its subtitles, with no delay; the checklist L has not been run; 720p at 23.976 and at 59.94 are not tried on a player;
before that day the discs that a player had played were all 1080p at 23.976). The project is the usual one — the
movie, the bonus, three menus, the same buttons, tracks, chapters and subtitles — with its menus converted to
1280×720 the way the editor converts them (the disc format of the project is 720p and its rate is 50), and the
tool makes its media at that size and rate: the movie and the bonus are 1280×720 progressive videos at 50 pictures
a second, the subtitles that BDStyler draws are drawn for a 1280×720 picture, and the German track (a PGS track of
the video, kept as it is) is one of 1280×720. The movie also carries, in the lower part of its picture, a black
lane that a white bar crosses at a steady speed (480 px a second: 9.6 px between two pictures), the test that
each of the 50 pictures a second is a new one. The software checks read every clip back with ffprobe and the SPS
(1280×720, 50 pictures a second, whole pictures, High 4.1), find the bar at a new place at every picture and never
going back, read the size of the picture of the French subtitles, and read what `index.bdmv`, the CLPI, the
PlayLists and the IG stream of each menu declare with the parsers of `bdstyler.diagnostics` (video format 5, rate
code 6, an IG plane of 1280×720); the others are those of every disc, the judges of `bdstyler.diagnostics`
included. The sheet adds checklist L (§3). `--video-format 720` does not go with `--copy` (a copied 720p video is
`--copy 720p50`, a disc of its own), `--music`, `--interlaced`, `--fields` nor `--cadence` (a 720p disc has no
1080i and no 25 or 29.97 frames per second): the tool refuses them. It goes with `--popup` (below). Make it a disc of
its own (`--out out\qualification-720`), and run it without `--draft`. The checks cannot say that a player plays it: one
player played it in part, as said above, and no row of checklist L has been checked on one.

`--keep-audio` makes **the same disc, whose movie has two more sound tracks that BDStyler keeps as they are instead
of converting them to AC-3** (experimental: **tried on one player**, a Panasonic DP-UB150, 2026-12-12; §5). Both are 5.1 and carry the same six tones, one in each channel, one after the other, 2 s each, then
again every 12 s (front left 400 Hz, front right 500 Hz, center 600 Hz, LFE 60 Hz, rear left 700 Hz, rear right
800 Hz): track 3, "Français DTS 5.1 · six tons", is a **DTS** that the disc copies, and track 4, "English lossless
5.1 · six tones", a lossless track at 24 bits and 48 kHz that the disc writes as **LPCM** (about 6.9 Mbit/s); the
setting "Son d'origine (expérimental)" of those two tracks in the project asks for it. The tool needs an ffmpeg
that has a DTS encoder (`dca`): many builds have none, and it then stops with a sentence that says so. The software
checks read the four sound tracks of the movie's clip back with ffprobe (codec, channels, PID, rate and depth),
decode the DTS and the LPCM track and **listen to each of the six slots** (the tone in its own channel, at its own
frequency, the five other channels silent), check that libbluray lists both tracks, and read the coding type and the
attributes of each track in the PlayList, in the clip information and in the PMT with the judge of
`bdstyler.diagnostics`. The sheet adds checklist M (§3). `--keep-audio` does not go with `--copy`, `--music`,
`--interlaced`, `--fields`, `--cadence` nor `--video-format 720` (one experiment at a time): the tool refuses them.
Make it a disc of its own (`--out out\qualification-audio`), and run it without `--draft`. The checks cannot say that
a player plays it: only a player can.

`--loudness` makes **the same disc, whose sounds sit at very different levels and which BDStyler brings to one level**
(since 1.3.0, **not tried on a player yet**). The tool makes each sound at a
level of its own, which it measures and sets (the same tone, a different gain): the French track of the movie about
-35 LUFS, its English 5.1 track about -30, the bonus about -20, and the main menu plays a music of three notes (as with
`--music`, but at about -12 LUFS, the loudest sound of the disc). LUFS is the unit that says how loud a sound seems: a
quiet film is around -30 and a loud one around -12; -23 is the level that European broadcasters aim for, and the one that
BDStyler brings every sound it encodes to with the setting "Normaliser le volume (EBU R128, -23 LUFS)", which the
project has on. That setting also encodes **again** the two AC-3 tracks that BDStyler copies on every other disc (the
French track of the movie and the bonus's), and says so in a warning of the compilation. The software checks read the
written disc back with a meter that shares no code with the writing, ffmpeg's `ebur128` filter called by the tool
itself against a target that it writes out itself: the sources really are at least 10 LU apart (or the next checks would
prove nothing), **every sound of every clip** — the movie's two, the bonus's and the music of the main menu — is within
1 LU of -23 LUFS with its true peak under -1 dBFS, the plan announces the AC-3 tracks that are encoded again (one for
the movie, one for the bonus), and no sound ends before the picture of its clip. The sheet adds checklist N (§3). It
needs an ffmpeg that has the `ebur128` filter, as BDStyler does. `--loudness` does not go with `--copy`, `--music` (the
disc makes its own), `--interlaced`, `--fields`, `--cadence`, `--keep-audio` nor `--video-format 720` (one experiment at
a time): the tool refuses them. Make it a disc of its own (`--out out\qualification-volume`), and run it without
`--draft`. The checks measure the files that BDStyler writes, **not what a player plays**: the level that a listener
hears also depends on the player's downmix, its dynamic range control and the volume of the amplifier, and nothing has
been tried on one.

`--subtitle-look low` and `--subtitle-look high` make **the same disc, whose subtitles have the look that release 1.5.0
lets the project choose** (**not tried on a player yet**; the box is **experimental**). The subtitles that BDStyler draws
from a text (the French SRT file and the English text track of the movie, the two tracks of the bonus) get a **black box**
behind the text (black at 60 % opacity, with a padding of 30 % of the size around each line), **the thick outline** (a tenth
of the size instead of an 18th) and **a margin**: the box sits 60 px (`low`) or 120 px (`high`) from the bottom edge of the
1080-line picture, and from the top edge for a subtitle placed at the top (FR no. 3). The margin is one setting for the
whole disc, so the two ends of it are two discs; `low` is the one that may be cut off by a television that overscans (the
title safe area is 54 px). The English track of the movie, the text track of the video, is **yellow and larger** (a look
of its own for that track); the German one is a PGS track of the video, which the disc copies as it is: the project asks it
to be yellow and large too, and it must keep the pictures it has (white, no box, the usual outline), which the plan says
in a warning. The software checks take each of the three subtitle tracks of the movie out of the clip it was written to
(ffmpeg, as a `.sup` file), read its objects and its palette with `bdmvkit.pgs.decode` (which shares no code with the
writing), and measure what the look changes there: **a box** (at least 20 % of every picture is the black of the box, 0.3
to 0.6 % with none), **the thick outline** (at least 1.5 opaque outline pixels for each pixel of letter, 1.05 to 1.1 with the
usual outline), **the margin** (the bottom of every picture, and the top of the one at the top, is 60 or 120 px, within 3 px,
from the edge of the frame, and never inside the 54 px of the title safe area), **the colour** (the letters of track 1 are
white, those of track 2 yellow), **the size** (a line of track 2 at least 1.1 times as tall as one of track 1) and the German
track as it was made. The plan must also announce the box and the track that keeps its look. They fail on a disc made with
the default look, as a test shows. The sheet adds checklist O (§3). `--subtitle-look` does not go with `--copy`, `--music`,
`--interlaced`, `--fields`, `--cadence`, `--keep-audio`, `--loudness` nor `--video-format 720` (one experiment at a time):
the tool refuses them. Make one disc of each (`--out out\qualification-look-low`, `--out out\qualification-look-high`), and
run them without `--draft`. The font is not judged: the pixels of a font depend on the machine, and the disc's sources are
drawn with the one the tool finds. The checks measure the pictures that BDStyler writes, **not what a player shows**: no
player was tried with a box, with the palette entry it uses, or with a picture of that size.

`--bitmap-subtitles` makes **the same disc, whose movie has two subtitle tracks more that are pictures**, as a DVD and a
TV recording have them, and which BDStyler **converts to PGS** (since 1.5.0, **not tried on a player yet**; the
conversion is **experimental**). The tool draws six cues for each track with the renderer that needs no Qt (yellow, cyan,
red, white, yellow, cyan; one of them at the top of the picture, the last with a small square near each of the four
corners of the canvas, which makes its picture as big as the canvas) and lets ffmpeg's own `dvdsub` and `dvbsub` encoders
make a track of each: a **DVD** track (`dvd_subtitle`, the VobSub of a DVD, a canvas of 720 × 480, track 4 of the movie)
and a **DVB** track (`dvb_subtitle`, 720 × 576, track 5). Both are scaled up to the 1920 × 1080 picture (2.67 × 2.25 and
2.67 × 1.88) and each picture gets a palette of its own of up to 254 colours. The tool needs an ffmpeg that has both
encoders (most builds do). The software checks take each of the two tracks out of the clip it was written to (ffmpeg, as a
`.sup` file, with its times counted from the start of the picture), read its pictures and its palettes with `bdmvkit.pgs.decode` (which shares no code with the writing) and
judge them against the cues and against the pictures the tool made: **six pictures** for each track, **each where its
source is** (the source's picture stretched over the whole frame by plain arithmetic: within 24 px, 2 px measured), the
**colour** of its letters that of its cue (Cb and Cr within 30 levels, 0 to 10 measured), **several colours** (more than 3
opaque ones in the palettes: 511 and 796 measured, a VobSub has four), **the times** (each picture shown at its cue's start
and cleared at its end, within 0.1 s, 0.007 s measured), and **palettes of at most 255 entries with the entry 255 left
alone**. The plan must also announce the conversion (`title.subtitle_converted_experimental`, once, for tracks 4 and 5 of
the movie), and the usual checks apply to the five PGS tracks of the movie (timestamps of the decoder model, subtitles
shown by ffmpeg's decoder at their moment, the languages of the playlist, libbluray's count). They fail on a disc made
without the two tracks, as a test shows. The sheet adds checklist P (§3). `--bitmap-subtitles` does not go with `--copy`,
`--music`, `--interlaced`, `--fields`, `--cadence`, `--keep-audio`, `--loudness`, `--subtitle-look` nor
`--video-format 720` (one experiment at a time): the tool refuses them. Make it a disc of its own
(`--out out\qualification-bitmap`), and run it without `--draft`. The checks measure the pictures that BDStyler writes,
**not what a player shows**: no player was tried with a palette of several colours, with a picture scaled up from 480 or
576 lines, or with an object as big as the picture. And the decoding was tried on tracks that **ffmpeg's own encoders**
made, **not on a real DVD or a real recording**: those may hold forced subpictures, several regions, display definitions,
subpictures with no end, or breaks in their timestamps (`docs/advanced-guide/03-subtitles.md`).

`--subtitle-formats` makes **the same disc, whose movie has four subtitle files more**, after its three tracks (since
1.5.0, **not tried on a player yet**; the colours, the places and the forced flag are **experimental**). The tool writes
the four files, each with six cues 6 s apart and 4 s long (0:05, 0:11, … 0:35), every one saying its track, its number and
the time it is due at ("ASS n° 3 — prévu à 0:17"): **track 4**, an **ASS** file of a 640 × 360 script that keeps its
styles (`keep_styles`: red then green in one line, yellow at the top left, cyan at the top right, blue at a point, yellow at
the bottom with cyan at the top at the same time, white), **track 5**, a **WebVTT** file (a `STYLE` block before its first
cue, which ffmpeg reads no cue of, identifiers, a note, cue settings and a colour class that BDStyler ignores, so that its
letters stay white at the bottom centre), **track 6**, an **SRT** file written 1.5 s early that the project delays by
1500 ms (`offset_ms`: each cue is shown at the time it says, not at the time its file gives) and **track 7**, a **forced**
SRT file (the flag of a forced subtitle, `0x40`, on every object of its pictures). The player lists the four after the German
track, announced as Italian, Spanish, Portuguese and French (the language of the movie's sound, the first track of the sound,
so that a player that picks the subtitle stream by language has a reason to pick the forced one). The software checks take each
of the seven subtitle tracks of the movie out of the clip it was written to (ffmpeg, as a `.sup` file, with its times counted
from the start of the picture), read its pictures and its palettes with `bdmvkit.pgs.decode` (which shares no code with the
writing) and the flag byte of every object from the bytes themselves (`bdmvkit` does not keep it), and judge: **six pictures**
for each of the four tracks, one object each; for the ASS track **the colours** (each colour of a cue in its picture, at least
300 pixels, Cb and Cr within 30 levels: 0 measured, 1,800 pixels at least), **the places** (the left edge of no. 2 and the right edge of no. 3
at the margins of their style, 360 and 1560 px from the left edge of the frame, within 24 px, 5 px measured; the centre of no.
4 at its point, 1320 and 360 px; the top and the bottom cues of no. 5 in **one** picture, one object, covering both zones; the
others at the bottom), **palettes** of several colours (more than 3 opaque hues: one for a text track, which is white and black) and of at most 255 entries with the entry 255
left alone; for the WebVTT track **white letters at the bottom centre**; for all of them **the times** (each picture shown at
its cue's start and cleared at its end, within 0.1 s, 0.001 s measured); for the delayed track **each picture at the time its
cue says**, 1.5 s after its file; and **the flag**, on every object of track 7 and on none of the six other tracks. The plan
must also announce the styles that track 4 keeps and the forced track 7, once each
(`title.subtitle_styles_experimental`, `title.subtitle_forced_experimental`), and the usual checks apply to the seven PGS
tracks of the movie (timestamps of the decoder model, subtitles shown by ffmpeg's decoder at their moment, the languages of
the playlist, libbluray's count). They fail on a disc made without the options (no style kept, no offset, nothing forced),
as a test shows. The sheet adds checklist Q (§3). `--subtitle-formats` does not go with `--copy`, `--music`, `--interlaced`,
`--fields`, `--cadence`, `--keep-audio`, `--loudness`, `--subtitle-look`, `--bitmap-subtitles` nor `--video-format 720` (one
experiment at a time): the tool refuses them. Make it a disc of its own (`--out out\qualification-formats`), and run it
without `--draft`. The checks measure the pictures that BDStyler writes, **not what a player shows**: no player was tried with
a palette of several colours, with a picture that covers two places, with a delayed track or with the forced flag, and **what a
player shows of a forced track while the subtitles are off is not known** (Q5): BDStyler writes no command that selects a forced
track or shows it with the subtitles off (`docs/BLURAY_MENUS.md`, 10.3).

`--image-buttons` makes **the same disc, whose main menu shows pictures on its buttons** (since 2.2.0, **not tried on a
player yet**; the pictures of the buttons are a feature of release 2.2.0 and no player has shown one). The six buttons keep
their texts and their actions and get a look each, from pictures that the tool draws with formulas and writes as PNG files
of 620 × 110 pixels (`images\` beside the media: no picture file is shipped): **button 1** ("Lire le film") has **a picture
for each state** (a checkerboard of 20 px squares, blue and slate at rest, green and lime when selected, orange and red when
pressed), **button 2** ("Film en VO sous-titrée") **one picture for its three states**, diagonal stripes whose **border alone
changes** (light grey 3 px, yellow 8 px, rose 8 px), **button 3** ("Chapitres") **a picture with transparent parts on a plate**
(pale yellow and pale blue bars 40 px wide and 40 px apart, in front of a slate, a teal and a brown plate), **button 4**
("Bonus") **a smooth picture of about 64,000 colours** that no palette of 254 entries holds (bands are expected), **button 5**
("Bonus sans sous-titres") **a picture that is not there** (its file is named and never written: the button is burned as a
plain box and the compilation says so once) and **button 6** ("Langues (essais)") **no picture**, the plain box of every other
disc, to tell it from the fifth. The software checks read the pictures of the six buttons in their three states back from the
clip of the main menu (the objects of its stream and its palettes, with the reader of `bdstyler.diagnostics`, which shares no
code with the writing) and judge them against the formulas, laid over black and over white, in two bands of each button that
its text does not reach (rows 8 to 23 and 86 to 101, columns 24 to 595): the flat pictures **within 4 levels** of what each
state must show (1 measured), the smooth picture **within 12 levels on average and 64 at most** (7 and 36 measured) with
**more than 32 colours** kept (110 measured), the plain boxes within 4 levels (1), the **border** of each state **within 8
levels** of its colour (5 measured) and of its width, the four corners of every picture clear (the picture is cut to the
rounded outline), and palettes of at most 255 entries with the entry 255 left alone; the compilation must also announce the
missing picture once, and no other. They fail on a disc made without the pictures, as a test shows. The sheet adds checklist S
(§3). `--image-buttons` does not go with `--copy`, `--music`, `--interlaced`, `--fields`, `--cadence`, `--keep-audio`,
`--loudness`, `--subtitle-look`, `--bitmap-subtitles`, `--subtitle-formats` nor `--video-format 720` (one experiment at a
time): the tool refuses them. Make it a disc of its own (`--out out\qualification-buttons`), and run it without `--draft`.
The checks measure the pictures that BDStyler writes, **not what a player shows**: no player was tried with pictures on its
buttons, with a page of that many colours, with a picture cut to a rounded outline or with a border drawn over a picture.

`--thumbnails` makes **the same disc, whose buttons show a picture of a video** (since 2.2.0, **not tried on a player yet**; a
frame of a video burned in a menu and the large transparent area of its button are features of release 2.2.0 and no player has
shown one). Five buttons keep their texts and their actions and show a frame instead of the play sign: the four buttons of the
"Chapitres" menu show **the movie one second after the start of their chapter**, and "Bonus" of the main menu shows **the
bonus five seconds in** (the colour bars). The frame is cut from the video when the disc is compiled, burned in the
**background** of the menu, and the same area of the three pictures of the button is **transparent** (a hole), so that the
frame shows through; the border of each state stays round it. "Retour au menu" and the five other buttons of the main menu show
none: they are plain boxes, to tell them from the others. Their text is smaller (28 px) so that it stands under the frame. A
button strip shows 604 × 63 pixels of a picture of 1920 × 1080, its middle, so **the movie of this disc has a band across its
middle whose colour is that of its chapter** (red, green, blue, yellow): the plain test pattern of two instants of the movie
looks alike in such a strip (1.4 to 3.9 levels measured between them). The tool cuts the frames **before** the project is
compiled, as the application does for any project (`core/thumbnails.py: extract_thumbnails`, progress on stderr), and passes the
renderer of the menus that carries them to the compilation. The software checks decode the first picture of the clips of the two
menus with ffmpeg (which follows the colours the stream announces), read the pictures of the buttons of their pages back with
the reader of `bdstyler.diagnostics` (which shares no code with the writing), and cut the frame that each box must show **straight
from the video with ffmpeg**, not with the code of the application. They judge, on a grid of 16 × 3 cells of each box: the box of
each button **within 25 levels** of its own frame (8.3 measured, 4.8 on average: the menu is encoded as video and converted with
a matrix that its stream does not announce, which moves a saturated colour), **at least 20 levels nearer** to its own frame than
to that of any other button (32.5 measured at least) and the five frames **at least 30 levels apart** (43.1 measured at least, 106.6
at most); the three pictures of each of the five buttons **transparent over the whole box** (the four 8 px corners excepted,
where the rounded border comes in) and **opaque all round it** (0 pixels measured of each); the **border** of each state within
8 levels of its colour and of its width (1 measured); the buttons that show no video opaque over the place of the box; and
palettes of at most 255 entries with the entry 255 left alone. The compilation must also have got the five frames (none kept
with the play sign) and announced **once** that the thumbnails are experimental. They fail on a disc made without the option,
as a test shows. The sheet adds checklist T (§3). **A button that shows a video and has no frame keeps the play sign: this disc has none**:
a button whose video cannot be read stops the compilation (no disc is written), a frame that ffmpeg cannot cut cannot be
provoked on purpose on a disc made of files that it reads, and a button too small to hold a frame (under 18 × 9 pixels in the
default look) leaves no room for a sign that a person could judge. Such a button has, as before 2.2.0, opaque
pictures, the play sign and no hole (its label may be drawn smaller), and a disc whose frames all failed is byte for byte the
disc compiled without pictures
(`tests/integration/test_thumbnail_disc.py`), so that case is the unit tests' and no row of T asks for it. `--thumbnails` does not go with `--copy`, `--music`, `--interlaced`, `--fields`, `--cadence`, `--keep-audio`,
`--loudness`, `--subtitle-look`, `--bitmap-subtitles`, `--subtitle-formats`, `--image-buttons` nor `--video-format 720` (one
experiment at a time): the tool refuses them. Make it a disc of its own (`--out out\qualification-thumbnails`), and run it
without `--draft`. The checks measure the frames and the holes that BDStyler writes, **not what a player shows**: no player was
tried with a frame in the background of a menu, with a transparent area that large in a button, or with the border of a state
drawn round it.

`--chapter-menus` makes **the same disc, whose "Chapitres" menu is made by the generator of chapter menus** (since 2.2.0, **not
tried on a player yet**; a menu of several pages generated from the chapters of a title is a feature of release 2.2.0 and no
player has shown one). The four chapters of the movie are named "Chapitre k · m:ss" (the label of the buttons of the menu
made by hand), and the menu is **two pages of two chapter buttons side by side** ("Chapitre 1 · 0:00" and "Chapitre 2 · 1:00",
then "Chapitre 3 · 2:00" and "Chapitre 4 · 3:00" on the full disc; 0:10, 0:20 and 0:30 with `--quick`): "Retour" leads to
the main menu on both pages, "Suivant" is on the first page only and "Précédent" on the second only. A page is a menu like any
other, a clip of its own with no music; the "Chapitres" button of the main menu and the end of the bonus lead to the **first
page**, and nothing leads to the second but "Suivant". The labels are cut with an estimate of the width of a text and not with
a font, so that the pages are the same on every machine (none of this disc is long enough to be cut). The software checks play
the plan of the disc with the player of the application, as a viewer with a remote would (the main menu leads to the first
page, "Suivant" to the second, each chapter button starts the movie at its time, "Précédent" and "Retour" go back, the Top
Menu key goes to the main menu, the end of the bonus leads to the first page, the arrows reach every button, the pages have
no music), then read the disc that was written back with the reader of `bdstyler.diagnostics` (which shares no code with the
writing) and hold it to what the sheet says, with the jump of each button written out in `core/qualification_chapter_menus.py`
and not derived from the plan: the index lists the two movies and four menus, and each page has its buttons, their places,
their neighbors and the page that opens. They fail on a disc made without the option, as a test shows. The sheet adds
checklist U (§3). `--chapter-menus` does not go with `--copy`, `--music`, `--interlaced`, `--fields`, `--cadence`,
`--keep-audio`, `--loudness`, `--subtitle-look`, `--bitmap-subtitles`, `--subtitle-formats`, `--image-buttons`, `--thumbnails`
nor `--video-format 720` (one experiment at a time): the tool refuses them. Make it a disc of its own (`--out
out\qualification-chapters`), and run it without `--draft`. The checks measure what BDStyler writes, **not what a player
shows**: no player was tried with a menu of several pages made this way, with a button that leads to the page before or the
page after, or with a chapter button on a page that is not the first.

`--popup` makes **the same disc, whose movie has a pop-up menu** (since 2.4.0, **experimental**, **tried on one player**,
§5): while the movie plays, the Pop-up key of the remote shows a bar of buttons over the picture, and the movie goes on.
It is the menu that BDStyler makes of any title, not one drawn for the test: two sounds, three subtitle tracks and
"Aucun" (none), four chapters, "Bonus" (the other video of the disc), "Menu principal" (main menu), "Depuis le début"
(from the start) and "Fermer" (close), fourteen buttons in all. **The bonus has
none**: a movie without a pop-up menu, on a disc that has one, is a case of its own. The menu is not mixed with the movie:
it is alone in a small clip, which the player reads whole before the movie starts and which each PlayList of the movie
names. This disc has six of them: that of the movie, and the five copies that list first the tracks that a button can
choose; each has a clip of its own (`00006` to `00011`, after those of the other menus), because a button asks for a track
by its place in the PlayList that plays. Two more software checks: the plan announces the menu, once, and leaves nothing
out of it (`popup.experimental`); and one line gathers what the independent judge of `bdstyler.diagnostics` reads of it on
the written disc: in each PlayList of the movie, the entry and the clip that carry the menu, a stream that is read before
the movie and waits for the key, its pictures, the button that each arrow leads to and what each button runs (the track, the
chapter, the jump, the end of the menu), and none of it on the bonus. That line fails on a disc made without the option, as
a test shows. The sheet adds checklist W (§3). `--popup` goes with `--video-format 720` (the menu is then 1280×720, like the
picture; the sheet has both checklists, L and W), and with no other option: `--copy`, `--music`, `--interlaced`, `--fields`,
`--cadence`, `--keep-audio`, `--loudness`, `--subtitle-look`, `--bitmap-subtitles`, `--subtitle-formats`,
`--image-buttons`, `--thumbnails` and `--chapter-menus` are refused (one experiment at a time). Make it a disc of its own
(`--out out\qualification-popup`), and run it without `--draft`. The checks read what BDStyler writes, **not what a player
shows**: they passed on the disc whose chapter buttons did nothing on the one player tried, and so did VLC, which goes on
with commands that this player leaves (§5).

## 2. Burning

* From BDStyler, on a blank **BD-R** or on a **BD-RE** (rewritable: it can be reused for the next trials):
  **Burn → Burn an ISO image…** in the toolbar (or `bdstyler-cli burn out\qualification\BDSTYLER_ESSAI.iso`,
  with `--overwrite` for a BD-RE that already holds something). BDStyler burns the disc itself: keep the
  automatic speed (2× at most) and the verification, which reads the whole disc again and compares it with
  the image. Tried on Windows with one burner (below); on Linux and on macOS, no disc has been burned yet.
* With another tool, if the burn of BDStyler fails on your drive: on Windows, right-click
  `BDSTYLER_ESSAI.iso` → "Burn disc image", ticking "Verify disc after burning" — the tool that "System
  tool…" opens from the burn dialog of BDStyler (Brasero, K3b or Xfburn on Linux, `hdiutil` in a Terminal
  on macOS). ImgBurn works too ("Write image file to disc", with verification). Slow speed (2×):
  fewer burning errors, which would skew the diagnosis.
* Note on the sheet how the disc was burned.
* Optional, before burning: VLC plays the `BDSTYLER_ESSAI\` folder with its menus. This is **not** a
  qualification (VLC uses libbluray, already used by the checks), only a last look.

**The discs that BDStyler burned** (2026-12-06; Windows 11, an HL-DT-ST BU40N burner on USB, firmware 1.04;
CMC Magnetics BD-R of 25 GB, media ID `CMCMAG-BA5-000`; automatic speed). They are disc 4 and the discs of
the two experimental options of §5, burned with version 0.11.0 before its release and tried on the player
the same day, then disc 5, burned that evening with release 0.11.0:

| Disc | Image | Burned through | Time | Checked after the burn |
| --- | --- | --- | --- | --- |
| Disc 4 | `09a3c986…d8ad` | `bdstyler-cli burn --no-eject` | 1 min 46 s | read back in full and identical to the image (the burn itself); then, through Windows, its 29 files identical to the manifest of the image; opened by libbluray (`ffprobe bluray:`) |
| Bonus copied without re-encoding | `8d1bcfff…be80` | the "Burn the disc" dialog, ejection unticked | 1 min 49 s | the same three |
| Music in the main menu | `1eba2068…907d` | `bdstyler-cli burn`, nothing but the image | 1 min 49 s | read back in full and identical to the image (the burn itself), then ejected by it |
| Disc 5 | `7d9f0bf1…adac` | `bdstyler-cli burn --no-eject` | 1 min 48 s | the same three; then `bdstyler-cli inspect` on the disc itself: no problem, each palette of the buttons from 0 to 254 |

Each image is 313 MB: the drive, asked for 4×, wrote it at about 2× — such an image only fills the start
of a disc, where drives usually write slowest. It took 26 to 29 s before the first sector, while it
adjusted its laser, and about a quarter of a minute to close and finalize the disc; it then read the closed
disc at once, and Windows mounted it as soon as BDStyler released the drive. A burned disc proves the
burn, not the playback. The player then read the first three — the picture of their menu, a movie, the
music of a menu (§5): what keeps their buttons from being drawn is in the image, not in the burn.

One more BD-R was given up to the trials of the engine before these discs (sessions closed one after the
other, the speeds, the stops): it holds nothing to play. What these trials taught is kept in the engine
(`burn/engine.py`), above all that this drive closes a disc badly at its top speed (6×): hence the 4×
of releases 0.11.0 to 1.0.0rc2, and the 2× since 1.0.0 (below).

**BD-RE** (2026-12-07; the same burner; CMC Magnetics BD-RE of 25 GB, media ID `CMCMAG-CN2-000`, written at
2× only). Disc A (§5) was burned with **ImgBurn**, before BDStyler burned BD-RE: ImgBurn formatted it without
spare areas and wrote zeros over all of it (56 min), then wrote the image and verified it. BDStyler then read
it back in full, identical to the image; through Windows, its 29 files are identical to the manifest of the
image, and libbluray and `bdstyler-cli inspect` find nothing wrong. What the drive answers about this disc is
recorded in the tests (`tests/burn/data/bu40n-bd-re.json`): among others, that it certifies a BD-RE in full
or not at all. On 2026-12-08, BDStyler wrote another image over this disc (`--overwrite`, the trial disc
ESSAI_ST of §5): written and read back identical to the image, in 30 s.

A second BD-RE, new, was burned by **BDStyler** itself that day, with what became release 0.15.0
(`bdstyler-cli burn`, automatic speed):

| Burn | Time | What happened |
| --- | --- | --- |
| Image A, on the new disc | 2 min 28 s | formatted first with spare areas (24.2 GB left) and **no certification**, in 39 s; written, read back in full and identical to the image |
| Image B (5.5 GB), over it, with `--overwrite` | 28 min 28 s | written from the first sector (22 min), read back in full and identical to the image |

Between the two, `bdstyler-cli burn` without `--overwrite` refused to erase the disc, naming it
("BDSTYLER_ESSAI"). A BD-RE with spare areas is written at about half the speed asked: 0.9× for 2×, the drive
checking each block as it writes it. The sectors of a freshly formatted BD-RE that were never written read as
zeros. The burn dialog, tried off screen on the burned disc B, shows it in amber as holding
"BDSTYLER_VITRINE" and asks before erasing it; answered no, it writes nothing. Through Windows, the 279 files
of disc B, among them the movie of 4.9 GB, are identical to the manifest of the image; libbluray opens the
disc and `bdstyler-cli inspect` finds nothing wrong.

**Three BD-R lost** (2026-12-08; the same burner; CMC Magnetics BD-R of 25 GB, `CMCMAG-BA5-000`, the make
of the four discs of 2026-12-06; the burn dialog, automatic speed: 4× then). Each time, the drive refused
the first sector ("WRITE(10): [3 0C 00] Write error") while saying the disc still blank, and the engine,
as it was designed then, wrote it again at once at 2×. Two images of their owner, of 19.9 and 11.3 GB:

| Image | Written | Closing | Then |
| --- | --- | --- | --- |
| 19.9 GB | in 37 min | stopped after 23 min | the drive no longer answered, then left the system for a while: the disc is lost |
| 11.3 GB | in 21 min | 39 min | read back: different from the image at sector 16 |
| 11.3 GB, again | in 21 min | 1 min | read back: sector 0 unreadable ("L-EC uncorrectable error"), then no answer at all; loaded again, still nothing after 10 min ("Timeout on logical unit"), and the message called the disc burned but not checked |

The same images, burned at 2× on the BD-RE of the trials, were written and read back identical to them (in
99 and 57 min). What a refused first write leaves on a BD-R is not known — the drive says it blank —,
but none of the three served. Since 1.0.0 (`burn/engine.py`, `burn/job.py`): by itself the speed goes up
to 2×; a BD-R whose first write is refused is not written again, and the message tells to take a new one;
at the verification, a sector that the drive reads and cannot correct (a medium error) is no longer taken
for a disc that the drive has not seen yet: no loading of 10 min, and the message names the error.

**Not tried on a real burner** (they are covered by tests on the simulated drive only, and none of them
changes the image that is burned):

* Burning from a disc folder (**Burn → Burn a disc folder…**, `bdstyler-cli burn DISC`): BDStyler turns the
  folder into a temporary ISO image, burns it, reads the disc back against *that image*, then erases it.
  No disc has been burned from a folder on a real burner, and the result is not tried on a player yet. The
  images of one folder made at different times differ (they carry the time they were made, to the
  second): a disc burned this way can be compared with no other image than the one that was burned, which
  is gone afterwards.
* Several copies in a row (`bdstyler-cli burn --copies N`) and the read-back of a disc burned before
  (`bdstyler-cli burn IMAGE --verify-only`).

For a trial disc, burn the ISO image of the compilation, as above: it is the one that was read back and
verified at the end of the compilation.

## 3. Running the checklist

Open `out\qualification\fiche-de-test.md` (it contains the checklist below and the identity of the burned
disc), fill in "Player, disc and burning", then each test: **OK**, **KO** or
**?** with a note. A photo of the screen is better than a long description. A failed test does not stop you
from carrying on: move on to the next one.

Then send the sheet back: through the "What it tests" column, each **KO** points to a specific part of the
pipeline (and therefore to a fix). The sheet of a disc made with one of the options holds one more checklist
after the grid, G to Q and S to U, and W (a 720p disc with a pop-up menu holds two, L and W), and since 2.8.0 X too
(a disc with a music and a video behind the menu holds two, H and X): **L** is the one of a 720p
disc (`--video-format 720`, played in part on one player, the checklist not run), **M** the one of a disc whose movie keeps a
DTS and an LPCM sound track (`--keep-audio`, tried on one player, §5), **N** the one of a
disc whose sounds were brought to one level (`--loudness`, not tried on a player yet), **O** the one of a disc whose
subtitles have a box, the thick outline and a margin (`--subtitle-look`, not tried on a player yet), **P** the one of a disc
whose movie has two converted picture subtitle tracks (`--bitmap-subtitles`, not tried on a player yet), **Q** the one of a
disc whose movie has four subtitle files, an ASS, a WebVTT, a delayed and a forced one (`--subtitle-formats`, not tried on a
player yet), **S** the one of a disc whose main menu shows pictures on its buttons (`--image-buttons`, not tried on a player
yet), **T** the one of a disc whose buttons show a frame of a video (`--thumbnails`, not tried on a player yet), **U** the one
of a disc whose chapter menu is made by the generator, two pages (`--chapter-menus`, not tried on a player yet), **W** the
one of a disc whose movie has a pop-up menu (`--popup`, tried on one player, §5), and **X** the one of a disc whose main menu
plays a video (`--video-menu`, not tried on a player yet). **R**, the one of a disc whose start is a
title, **V**, the one of shaped buttons, and **Y**, the one of what 2.11.0 adds (titles played in a row, tracks chosen
by language, Resume and a photo slideshow), are in no sheet: no option of the tool builds those discs, which come out of
BDStyler from a project, and **no player has tried them yet**.

<!-- grille -->
## Test checklist

### Landmarks: what the disc contains

**Title 1 "Film d'essai"** (test movie) — 4 min, chapters at 0:00, 1:00, 2:00, 3:00. Picture: animated test
pattern, "TITRE 1 · FILM D'ESSAI" at the top left, "Temps hh:mm:ss" (time) at the top right, "CHAPITRE n / 4
— Début attendu m:ss" (chapter n / 4, expected start) in the center.

| Track | Language | What you hear or see | Path through BDStyler |
| --- | --- | --- | --- |
| Audio 1 | fre | continuous 440 Hz, stereo | AC-3 2.0 from the source, **copied** |
| Audio 2 | eng | 880 Hz with beeps, in the **center** speaker (in stereo: both) | AAC 5.1 **converted** to AC-3 5.1 |
| Subtitles 1 | fre | "FR n° k — prévu à m:ss" (due at m:ss) every 10 s from 0:05, 4 s each | SRT file, **rendered** to PGS images |
| Subtitles 2 | eng | "EN #k — due at m:ss" | text track of the video, **extracted and rendered** |
| Subtitles 3 | ger | "DE Nr. k — erwartet um m:ss" | PGS track of the video, **extracted and written again** (copied as it was up to 1.1.0) |

Special cases among the French subtitles: no. 2 (0:15) in italics; no. 3 (0:25) **at the top** of the
picture; no. 4 (0:35) a line too long, split into two centered lines; no. 5 (0:45), then "FR n° 5 bis —
chevauchement" (overlap), in bold, **above it**, from 0:46.5 to 0:48.5; no. 6 (0:55) accents and French
quotation marks (« Été, à côté, œuvre »). The movie starts **without** subtitles; at the end, back to the
main menu.

**Title 2 "Bonus"** — 3 min 05 s, chapters at 0:00 and 2:50. Color bars, "TITRE 2 · BONUS". Audio "fre"
AC-3 2.0 at 660 Hz. Two subtitle tracks, 1 "fre" and 2 "eng"; the **English** one (track 2) is **shown from
the start** ("Bonus — English subtitles (track 2) shown from the start" from 0:01 to 0:06, then "Bonus EN #k
— due at m:ss" every 20 s). At the end, the "Chapitres" menu.

**Menus** — main menu: "Lire le film" (play the movie), "Film en VO sous-titrée" (movie in the original
language, with subtitles), "Chapitres" (chapters) in the left column; "Bonus", "Bonus sans sous-titres"
(bonus without subtitles), "Langues (essais)" (languages, trials) in the right column. Chapters menu: one
button per chapter and "Retour au menu" (back to the menu). Languages menu: "Sous-titres FR, puis menu"
(French subtitles, then the menu), "Sous-titres coupés, puis menu" (subtitles off, then the menu), "Film,
audio 2 seul" (movie, audio 2 only), "Retour au menu". Selected button: blue background, yellow frame;
activated: orange. On a disc made with `--interlaced` or `--fields`, "Langues (essais)" also has
"Source entrelacée" (interlaced source), the title of section I or J; on a disc made with `--cadence`, it also
has "Cadence double : images supprimées" and "Cadence double : trames (1080i)", the titles of section K. On a
disc made with `--video-format 720`, everything above stands, the whole disc is 1280×720 at 50 pictures a
second, and the movie also shows a white bar crossing a black lane in the lower part of the picture (section L). On a
disc made with `--keep-audio`, everything above stands and the movie has two more sound tracks, 3 and 4, a DTS 5.1 and
an LPCM 5.1 that carry six tones, one in each channel (section M). On a disc made with `--loudness`, everything above
stands (the tones, the titles, the subtitles) but the sounds are at very different levels in the sources and the main
menu plays a music, three rising notes (262, 330 and 392 Hz, 5 s each) then 5 s of silence, again and again; BDStyler
brought all these sounds to the same level (section N). On a disc made with `--subtitle-look`, everything above stands but
the subtitles that BDStyler draws (tracks 1 and 2 of the movie, both tracks of the bonus) have a box behind the text, the
thick outline and a low or a high margin, and track 2 is yellow and larger (section O). On a disc made with
`--bitmap-subtitles`, everything above stands but the movie has two more subtitle tracks, 4 (a DVD one) and 5 (a DVB one),
which are converted pictures of four colours: a subtitle player lists them after the German one (section P). On a disc made
with `--subtitle-formats`, everything above stands but the movie has four more subtitle tracks, 4 to 7, which are files: an
ASS file with colours and places, a WebVTT file, a delayed SRT file and a forced SRT file (section Q). On a disc made with
`--image-buttons`, everything above stands but the buttons of the main menu show pictures instead of the plain box: four of
them in a way of their own, the fifth with a picture that is not there and the sixth with none (section S). On a disc made
with `--thumbnails`, everything above stands but the movie has a band across the middle of its picture whose colour is that of
its chapter (red, green, blue, yellow), and five buttons show a frame of a video instead of the plain box: the four of the
"Chapitres" menu and "Bonus" of the main menu (section T). On a disc made with `--chapter-menus`, everything above stands but
the "Chapitres" menu is two pages of two chapter buttons side by side, "Retour" on both, "Suivant" on the first and "Précédent" on
the second, and the "Chapitres" button of the main menu leads to the first page (section U). On a disc made
with `--popup`, everything above stands and the movie also has a pop-up menu, which the Pop-up key of the remote shows over
the picture (section W). On a disc made with `--video-menu`, everything above stands but a video plays behind the main
menu, again and again (section X). **If the remote has one key for both menus** (TOP MENU / POP-UP MENU), that key shows the pop-up
menu during the movie: where sections C to E say "Top Menu" during the movie, press it, then ↑ and OK ("Menu
principal").

Under the buttons of the main menu, in its middle, two items show the graphic effects of the menu elements
(discs made with BDStyler 2.0.0b3 or later; the discs of §5 do not have them, but for those with
a pop-up menu): a star tilted to the right (turned by 15 degrees), filled with a gradient that goes from gold
at its top to orange at its bottom, over a pale blue shadow with soft edges, shifted down and to the right;
and under it the word "EFFETS" (effects), in white letters with an orange outline. They belong to the
picture of the menu: no arrow reaches them, and they are the same whatever button is selected. An image
made less opaque is not on the disc, which holds no picture file: it would be flattened into the same
background picture, which a player shows as it shows the star. On a disc made with `--video-format 720`
they are two thirds as large, their outline and their shadow with them.

### A. Recognition and startup

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| A1 | Insert the disc | Recognized as a Blu-ray video disc, without an error message | UDF 2.50 file system, `index.bdmv` | | |
| A2 | Wait | The main menu shows up by itself: title, help, 6 buttons; "Lire le film" selected | startup (First Play), navigation objects, IG stream of the menus | | |
| A3 | Watch the menu for 10 s | Stable picture: no flicker, no missing or distorted button, correct colors | IG stream (timestamps, palette) | | |
| A4 | Look closely at the star and at the word "EFFETS" under the buttons (discs made with 2.0.0b3 or later only) | The star is tilted, its edges straight and clean, without steps; its gradient goes from gold to orange smoothly, without bands or blocks; its pale blue shadow fades out softly, without a visible edge or square; the outline of "EFFETS" is orange, of the same width all round each letter, and the letters stay white. Note what differs, with a photo if you can | the graphic effects of the menu elements (rotation, gradient, shadow, outline of a text), drawn into the picture of the menu; the encoding of that picture as the video of the menu clip (H.264) | | |

### B. Navigating the main menu

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| B1 | ↓ then ↓ | "Film en VO sous-titrée", then "Chapitres" | up / down neighbors | | |
| B2 | → | "Langues (essais)" (right column, same height) | left / right neighbors | | |
| B3 | ↑ ↑ then ← | "Bonus sans sous-titres", "Bonus", then "Lire le film" | neighbors | | |
| B4 | OK on "Lire le film" | The button turns orange for a moment, then the movie starts: "TITRE 1", "CHAPITRE 1 / 4", time starting from 00:00:00 | "activated" state, jump to a title | | |

### C. Playing the movie

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| C1 | Watch for 30 s | Smooth picture, without stutter, freeze or blocks; continuous 440 Hz, without dropouts | **ATS** (rhythm at which packets arrive), H.264 High 4.1, copied AC-3 | | |
| C2 | Show the player's information | Title 1, chapter 1, duration ≈ 4:00 | playlist (MPLS), clip information (CLPI) | | |
| C3 | ⏭ (next chapter) | "CHAPITRE 2 / 4", time ≈ 00:01:00 (to within a second) | chapter marks, entry point map | | |
| C4 | ⏭ ⏭ then ⏮ | Chapter 4 (≈ 3:00), then the start of chapter 4 or chapter 3 depending on the player | same | | |
| C5 | Fast forward and rewind | They work; the picture resumes correctly | entry point map | | |
| C6 | Audio key | Track 2 "English": 880 Hz with beeps (center speaker in 5.1) | stream table, converted AC-3 5.1 | | |
| C7 | Audio key | Back to track 1, continuous 440 Hz. On a disc made with `--keep-audio`, the Audio key goes through two more tracks, 3 (DTS) and 4 (LPCM), before track 1: section M | same | | |
| C8 | Subtitle key → track 1 "French"; ⏮ to the start of the chapter | Each "FR n° k — prévu à m:ss" appears when the burned-in time shows m:ss (± ½ s) and disappears 4 s later | **PG streams** rendered by BDStyler, timestamps | | |
| C9 | Let it run from 0:15 to 1:20 | No. 2 in italics; no. 3 at the top; no. 4 on two centered lines; no. 5, then "5 bis" in bold above it; no. 6 "Été, à côté, œuvre" without a wrong character; nos. 7 and 8 plain. Each one stays 4 s. If anything differs, note for each number the burned-in time at which it appears and disappears | rendering, palette, positions, timestamps (DTS) | | |
| C10 | Subtitles → track 2 "English" | "EN #k — due at m:ss" on time | text track extracted then rendered | | |
| C11 | Subtitles → track 3 "German" | "DE Nr. k — erwartet um m:ss" on time | PGS track of the video, its pictures kept, written again with the timestamps of the decoder model | | |
| C12 | Subtitles → off | Nothing is shown any more | | | |
| C13 | Top Menu (or Menu) key | Back to the main menu | the disc's "Menu" key | | |
| C14 | "Lire le film", ⏭ up to chapter 4, let it finish | At 4:00, back to the main menu | end of title → main menu | | |

### D. Settings before playback, chapters, bonus

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| D1 | "Film en VO sous-titrée" | Movie from the start, audio 880 Hz with beeps, English subtitles from 0:05. If anything differs, note the sound heard (440 or 880 Hz) **and** the language of the subtitles | audio + subtitle settings just before a jump | | |
| D2 | Eject and reinsert the disc; in the main menu, "Chapitres" → "Chapitre 3 · 2:00" | The movie starts at ≈ 2:00 (burned-in time) | playback from a mark, with no other trial before | | |
| D2b | Top Menu, "Chapitres" → "Chapitre 4 · 3:00"; likewise "Chapitre 2 · 1:00", then "Chapitre 1 · 0:00"; finally "Chapitres" → "Retour au menu" | ≈ 3:00, then 1:00, then 0:00; "Retour au menu" brings back the main menu | the same after a Top Menu during a playback started from that menu | | |
| D2c | Top Menu, "Chapitres" → "Chapitre 2 · 1:00", Top Menu, then "Chapitres" → "Chapitre 2 · 1:00" again | ≈ 1:00 both times | the same button twice in a row | | |
| D3 | "Bonus" | "TITRE 2 · BONUS", 660 Hz, **English** subtitles ("English subtitles (track 2)") **from 0:01**, without touching anything. If anything differs, note the language shown | "at start" track that is not the first one, chosen by the title's object just before playback (candidate fix for D1) | | |
| D4 | During the bonus: ⏭ (chapter 2, 2:50), let it finish | At 3:05, the "Chapitres" menu shows up | end of title → another menu | | |
| D5 | Main menu → "Bonus sans sous-titres" | Bonus **without** subtitles: the button's choice wins over the "at start" track | setting just before a jump | | |

In case of a black screen (D2 to D2c): note what the player shows (title, chapter, time), whether the
picture eventually comes, and whether Top Menu brings the menu back.

### E. Subtitles kept by the disc

The disc keeps the subtitles chosen by a button, and every title started afterwards shows them if it has
that track (BLURAY_MENUS §10.3; discs made from release 0.16.0 on — the earlier ones, those of §5 included,
start each title with its own subtitles). Release 0.16.0 kept the track by its number alone, which the
player of §5 did not follow; since 0.16.1, a track other than the first one is also listed first — D1 and D3
choose such a track. libbluray does as the table says; note what *your* player does.

| No. | Do | With libbluray | What the player does |
| --- | --- | --- | --- |
| E1 | "Langues (essais)" → "Sous-titres FR, puis menu", then "Lire le film" | **French** subtitles from 0:05: the choice made in the menu holds | |
| E2 | "Langues (essais)" → "Sous-titres coupés, puis menu", then "Bonus" | **No** subtitles, despite the bonus's "at start" track | |
| E3 | "Film en VO sous-titrée" (English subtitles), Top Menu, "Langues (essais)" → "Film, audio 2 seul" | Audio 2, and **English** subtitles still: kept, although an audio-only choice hides the subtitles | |

### F. To finish

| No. | Do | Expected result | OK / KO | Notes |
| --- | --- | --- | --- | --- |
| F1 | Eject then reinsert the disc | The main menu comes back | | |
| F2 | (Optional) Try another player: console, another set-top player, PC player | Same results; note the differences | | |
<!-- /grille -->

<!-- copie -->
### G. Copied bonus (discs made with `--copy` only)

On these discs the bonus's video is the file's, copied without re-encoding (experimental): the trials C1,
C3 and C5 again, on the copy. G1 to G3 are the same for every format. Each other row belongs to one format
(`--copy FORMAT`, since 1.3.0), and the sheet of a disc keeps the row of its own format only.

**What has been played.** A copied video in **1080p at 23.976** — G1 to G3 — passed on the LG BD350 (a disc of
1.0.0rc1, 2026-12-08) and played on the Panasonic DP-UB150 (a disc of 1.0.0, 2026-12-10): §5. **No other format has
been tried on any player**: the row of each other format says so, and the copy stays experimental.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| G1 | "Bonus", watch it to the end (3:05) | Smooth picture all along, as in the movie: no stutter, freeze or blocks; the burned-in time runs without jumps | the copied stream decoded by the player (H.264 High 4.1, HRD and slices as its SPS/VUI announce them) | | |
| G2 | "Bonus", then ⏭ | At once "CHAPITRE 2 / 2", time ≈ 00:02:50 (to within a second) | a chapter mark on a key picture of the copy (the bonus of the tool has IDR pictures only) | | |
| G3 | During the bonus: fast forward and rewind | They work; the picture resumes correctly, with its sound | entry point map of the copied clip | | |
| G4 | (disc made with `--copy 1440x1080p23.976`) "Bonus", watch it for 30 s | The picture fills the 16:9 screen as the movie does: the bars go from edge to edge, and the letters of the title and of the time are neither stretched nor squeezed. Smooth, without blocks | an **anamorphic** copy: a picture of 1440×1080 pixels, pixels flagged 4:3 in the SPS (SAR), that the player must widen to 16:9 on a disc declared 1080p. Not tried on a player yet | | |
| G5 | (disc made with `--copy 1080i25`) "Bonus", watch the white bar cross the picture for 30 s | The bonus **plays**: no error message, no black screen, no freeze. If the player or the TV shows the video format, it says 1080i (50 Hz). The bar moves **smoothly**, at a steady speed, 50 steps a second; it never goes back and forth or shakes | a copied 1080i video at 25 (real fields, MBAFF, picture timing SEI, top field first) on a disc whose three kinds of file declare 1080i at 25. A shaking bar means the fields come in the wrong order. Not tried on a player yet | | |
| G6 | (disc made with `--copy 1080i29.97`) "Bonus", watch the white bar cross the picture for 30 s | The bonus **plays**: no error message, no black screen, no freeze. If the player or the TV shows the video format, it says 1080i (60 Hz). The bar moves **smoothly**, at a steady speed, 59.94 steps a second; it never goes back and forth or shakes | a copied 1080i video at 29.97 (real fields, MBAFF, picture timing SEI, top field first) on a disc whose three kinds of file declare 1080i at 29.97. A shaking bar means the fields come in the wrong order. Not tried on a player yet | | |
| G7 | (disc made with `--copy 720p23.976`) "Bonus", watch it for 30 s | Smooth picture, without stutter, freeze or blocks; the burned-in time runs without jumps. If the player or the TV shows the video format, it says 720p (24 Hz) | a copied 720p video (1280×720, H.264 High 4.1) on a disc whose three kinds of file declare 720p at 23.976. Not tried on a player yet | | |
| G8 | (disc made with `--copy 720p50`) "Bonus", watch it for 30 s | Smooth picture, without stutter, freeze or blocks; the burned-in time runs without jumps. If the player or the TV shows the video format, it says 720p (50 Hz) | a copied 720p video at 50 pictures a second (1280×720, H.264 High 4.1) on a disc whose three kinds of file declare 720p at 50. Not tried on a player yet | | |
| G9 | (disc made with `--copy 720p59.94`) "Bonus", watch it for 30 s | Smooth picture, without stutter, freeze or blocks; the burned-in time runs without jumps. If the player or the TV shows the video format, it says 720p (60 Hz) | a copied 720p video at 59.94 pictures a second (1280×720, H.264 High 4.1) on a disc whose three kinds of file declare 720p at 59.94. Not tried on a player yet | | |
<!-- /copie -->

<!-- musique -->
### H. Music of the main menu (discs made with `--music` only)

On these discs the main menu plays a music again and again (experimental): three rising notes of 5 s each,
then 5 s of silence, 15 times in a row in a clip of 5 minutes, which then starts again. The "Chapitres" and
"Langues (essais)" menus are silent; the latter has a fifth button, "Audio 2, puis menu" (audio 2, then the
menu). On a disc of 1.0.0rc1, whose clip held the music once, the LG BD350 passed this checklist but H2 (§5);
on a disc of 1.0.0, a Panasonic DP-UB150 passed it whole:
note what you hear and see, even where it is not what the table expects.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| H1 | Insert the disc and wait in the main menu for a minute, without touching anything | The music is heard as soon as the menu shows: three rising notes, a silence, and again. The buttons stay on screen all along | a menu clip with a sound track (AC-3 2.0), played again by the menu's object | | |
| H2 | ↓ to "Chapitres", then wait in the menu for 6 minutes without touching anything | The first note comes back every 20 s, after the 5 s of silence, with nothing to see. At about 5:00 the clip starts again: a black of a few seconds may show (the disc of 1.0.0rc1 showed one every 20 s), but **"Chapitres" stays selected**. Note what you see at 5:00, and where the selection is | the music repeated within the clip; the clip played again from its start, the button chosen kept by the player (the page names no default button) | | |
| H3 | While a note plays: ↑, ↓, → | The selection moves at once; the note goes on without a break | buttons (IG) over a clip that plays sound | | |
| H4 | "Chapitres", wait 10 s, then "Retour au menu" | The "Chapitres" menu is **silent**; back in the main menu, the music starts from its first note | a silent menu after a menu with music, and back | | |
| H5 | "Lire le film", then Top Menu after 10 s | The movie with its continuous 440 Hz and nothing of the music; back in the menu, the music from its first note | the music stays in its menu | | |
| H6 | "Film en VO sous-titrée" | As D1 on a disc without music: 880 Hz with beeps, English subtitles from 0:05. **440 Hz** would mean that the track chosen by the button was lost: note the sound heard | an audio track chosen by a button of a menu that has a sound track of its own | | |
| H7 | Top Menu, "Langues (essais)" → "Audio 2, puis menu"; let the music play 10 s, then "Lire le film" | 880 Hz with beeps: the disc sets the track chosen in the silent menu again when the movie starts, after the music. **440 Hz** would mean that it was lost: note the sound heard | an audio track chosen in a silent menu, then a menu with music before the movie | | |
<!-- /musique -->

<!-- entrelace -->
### I. Interlaced source (discs made with `--interlaced` only)

On these discs a third title, "Source entrelacée" (interlaced source), is a movie coded with fields:
23.976 pictures a second, each made of two fields 1/47.95 s apart, the top one first. A white bar crosses
the picture from left to right at a steady speed (about 720 px a second: 15 px between two fields), under
"TITRE 3 · SOURCE ENTRELACÉE" at the top left and "Temps hh:mm:ss" at the top right. Audio "fre" AC-3 2.0
at 550 Hz; 3 min 05 s, no chapter, no subtitles. BDStyler deinterlaces it when it encodes it (bwdif, the
"Automatique" choice of the "Désentrelacement" setting): a title that was left interlaced would show a comb
of teeth 15 px wide on the edges of the bar. It is the last button of "Langues (essais)"; at its end, the
player is back in that menu. The line to judge is **interlaced source: no combing on motion**. This title is
**not tried on a player yet** (experimental): note what you see, even where it is not what the table
expects.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| I1 | "Langues (essais)" → "Source entrelacée", watch the bar cross the picture for 30 s | Smooth motion; the edges of the bar stay **straight**, never toothed, whatever its position; no flicker of the fine horizontal lines of the test pattern | an interlaced source deinterlaced by the encoding (bwdif before the fit filter), written as whole pictures | | |
| I2 | Pause while the bar is in the middle of the picture (then, if the player can, step picture by picture) | The still picture is whole: no horizontal teeth on the bar, none on the burned-in text | one picture of the clip without two fields of different times | | |
| I3 | Let the title end (3:05) | The "Langues (essais)" menu shows up, "Source entrelacée" is still there | end of title → another menu, a third title next to the others | | |
<!-- /entrelace -->

<!-- champs -->
### J. 1080i title (discs made with `--fields` only)

On these discs, at **25 frames per second**, the third title, "Source entrelacée" (interlaced source), keeps
the fields of its source and is written as real 1080i, top field first (experimental): 25 pictures a second,
each made of two fields 1/50 s apart. The same white bar crosses the picture from left to right at a steady
speed (about 720 px a second: 14.4 px between two fields), under "TITRE 3 · SOURCE ENTRELACÉE" at the top left
and "Temps hh:mm:ss" at the top right. Audio "fre" AC-3 2.0 at 550 Hz; 3 min 05 s, no chapter, no subtitles.
The other two titles of the disc are progressive 25 pictures a second videos, written as every BDStyler title
is. It is the last button of "Langues (essais)"; at its end, the player is back in that menu. The line to judge
is **1080i title plays, smooth motion, correct field order**. This title is **not tried on a player yet**
(experimental): note what you see, even where it is not what the table expects.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| J1 | "Langues (essais)" → "Source entrelacée", watch the bar cross the picture for 30 s | The title **plays**: no error message, no black screen, no freeze, the 550 Hz tone from the start. If the player or the TV shows the video format, it says 1080i (50 Hz) | a 1080i clip on a disc whose playlists say 1080i at 25: a stream of fields (MBAFF) where the player expects it | | |
| J2 | Same viewing, then play "Film d'essai" for 20 s and come back | The bar moves **smoothly**, at 50 steps a second, **smoother** than the progressive movie's motion; it never goes back and forth or shakes | fields shown one after the other, at the right time | | |
| J3 | Pause while the bar is in the middle of the picture | Either a still picture with teeth on the edges of the bar (the two fields of the picture, as the player draws them) or a whole picture (the player deinterlaces for the pause): note which. Then, if the player can, step: the bar must move **forward** at each step, never back and forth | the **field order**: the top field first. A shaking bar means the fields come in the wrong order | | |
| J4 | Let the title end (3:05) | The "Langues (essais)" menu shows up, "Source entrelacée" is still there. Then "Lire le film": the movie starts and plays as on any other disc | end of title → another menu; a 1080i title next to progressive titles declared the same way | | |
<!-- /champs -->

<!-- cadence -->
### K. Source at twice the rate (discs made with `--cadence` only)

On these discs, **at 25 frames per second** (`--cadence 25`) **or at 29.97** (`--cadence 29.97`), the movie and
the bonus are progressive videos at the rate of the disc, and the two last buttons of "Langues (essais)" play
the same source at twice that rate (50 or 59.94 pictures a second), "TITRE 3 · CADENCE DOUBLE" at the top left
and "Temps hh:mm:ss" at the top right: a white bar crosses a black lane in the middle of the picture, from left
to right, at a steady speed (about 720 px a second), with a 770 Hz tone (AC-3 2.0); 3 min 05 s, no chapter, no
subtitles. "Cadence double : images supprimées" drops one picture in two (the bar has 25 positions a second, 30
at 29.97); "Cadence double : trames (1080i)" builds real fields from the pictures, the top one first (50
positions a second, 60 at 29.97). The line to judge is **smooth horizontal pan, no combing, no field-order
judder**. These two titles are **not tried on a player yet** (experimental): note what you see, even where it
is not what the table expects.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| K1 | Insert the disc, wait for the main menu, "Lire le film" for 20 s | The disc plays as any other: menu, movie, no error message, no black screen. If the player or the TV shows the video format, it says 1080i50 (25) or 1080i59.94 (29.97) | a disc whose index, playlists and clips declare 1080i at 25 or 29.97, the movie as whole pictures flagged interlaced. Not tried on a player yet | | |
| K2 | "Langues (essais)" → "Cadence double : images supprimées", watch the bar cross the picture for 30 s | The **title plays** (the 770 Hz tone from the start) and the pan is **smooth** at 25 (30) positions a second: a slight judder is expected, half of the positions of the source being gone — say how strong. The edges of the bar stay **straight**, never toothed | one picture in two of a source at twice the rate dropped before the rate filter (`bdmv/rate_conversion.py`, `select` of `bdmv/video_chain.py`), written as whole pictures. Not tried on a player yet | | |
| K3 | "Langues (essais)" → "Cadence double : trames (1080i)", the same viewing | The title plays and the bar moves at **50 (60) steps a second**: **smoother than K2**, never going back and forth or shaking | real fields built from the pictures (`interlace` after the fit at twice the rate, x264 `tff=1:pic-struct=1`; `bdmv/field_coding.py`), written as 1080i. Not tried on a player yet | | |
| K4 | Pause on each of the two titles while the bar is in the middle of the picture | First title: a whole picture, **no teeth** on the bar. Second title: either teeth on the edges of the bar (the two fields of the picture, as the player draws them) or a whole picture (the player deinterlaces for the pause): note which | whole pictures on one side, two fields of different times on the other. Not tried on a player yet | | |
| K5 | On the second title, if the player can, step picture by picture | The bar moves **forward** at each step, never back and forth: no field-order judder | the field order, top field first. A shaking bar means the fields come in the wrong order. Not tried on a player yet | | |
| K6 | For each of the two titles, count the seconds between OK on its button and the first picture | Note the seconds and any black screen. The disc has one rate, so no change of the HDMI mode is expected between the menu and a title: a long black would be the player's, say which player it is | the transition from a menu to a title at 25 or 29.97. Not tried on a player yet | | |
| K7 | Let each title end (3:05) | The "Langues (essais)" menu shows up, after about the same delay as K6; both buttons are still there. Then "Lire le film": the movie starts and plays as on any other disc at that rate | end of title → another menu; titles at twice the source rate next to titles at the rate of the disc. Not tried on a player yet | | |
<!-- /cadence -->

<!-- 720p -->
### L. 720p disc (discs made with `--video-format 720` only)

On these discs the whole disc is **1280×720 at 50 pictures a second** (experimental: **not tried on a player yet**;
the discs that a player has played are all 1080p at 23.976): the menus, the movie, the bonus and the subtitles that
BDStyler draws are 1280×720, and the index, the PlayLists and the clips declare 720p at 50 (video format 5, rate
code 6). The titles, tracks, chapters and subtitles are those of the landmarks above, so sections A to F apply as
they are; this section adds what is specific to 720p. In the lower part of the movie's picture a white bar crosses a
black lane from left to right at a steady speed (about 480 px a second: 9.6 px, a new position, at each of the 50
pictures a second). The line to judge is **a menu that shows and navigates as the 1080 disc's does, a bar that
crosses smoothly, subtitles in the right place**. Note what you see even where it is not what the table expects:
nothing of this has been tried on a player.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| L1 | Insert the disc, wait for the main menu, "Lire le film" for 20 s | The disc starts like any other: menu, movie, no error message, no black screen. If the player or the TV shows the video format, it says 720p50 | the index, the PlayLists and the clips declare video format 5 (1280×720 progressive) at rate code 6 (50 pictures a second). Not tried on a player yet | | |
| L2 | Look at the main menu for 10 s | The menu fills the screen, with no border and no zoom: buttons sharp and where they are drawn, "Lire le film" selected, the text readable, nothing cut at the edges | an IG plane of 1280×720 holding the buttons of the converted menu; whether the player draws a 720p menu. Not tried on a player yet | | |
| L3 | "Lire le film", watch the bar cross the picture for 30 s | The bar crosses the lane **smoothly**, at 50 pictures a second: straight edges, no judder, no doubling, no teeth, no freeze; the 440 Hz tone is continuous | a progressive 1280×720 clip at 50 (H.264 High 4.1, bluray-compat, the recipe of the 1080 discs); each picture is a new one, as the software check measures. Not tried on a player yet | | |
| L4 | Compare with the 1080 qualification disc on the same player and TV | The movie fills the screen as much as the 1080 one does (no zoom, no black border); say how the TV or the player scales the 720p picture, and whether the picture is as sharp | whether the player or the TV scales a 720p picture itself, and the output setting of the player (auto, 720p, 1080p). Not tried on a player yet | | |
| L5 | Subtitle key → track 1 "French", then C8 and C9 on the first minute of the movie | Each "FR n° k — prévu à m:ss" appears at the time burned in and in the lower part of the picture, at the same relative height and size as on the 1080 disc, the outline visible; the special cases (italics, top of the picture, two lines, overlap, accents) are as in C9 | PGS compositions of 1280×720 drawn by BDStyler for that frame (letters 29, 36 or 43 px, 2/3 of the 1080 ones), on a 720p clip. Not tried on a player yet | | |
| L6 | Subtitles → track 3 "German" | "DE Nr. k — erwartet um m:ss" on time, in the same place as the French ones | a PGS track of the video of 1280×720, the size of the disc, kept as it is and written again with the timestamps of the decoder model (`bdmv/pgs.py`). Not tried on a player yet | | |
| L7 | B1 to B4, "Chapitres" → "Chapitre 3 · 2:00", then let the movie run to its end (C14) | The buttons move as in section B, the movie starts at about 2:00, and at 4:00 the main menu is back | navigation commands, chapter marks and end action of a 720p disc. Not tried on a player yet | | |
| L8 | Say which player, which TV and which output setting (auto, 720p, 1080p) you used and what the screen reported; note any change of the screen mode between a menu and a title, and how many seconds the screen stays black | free text | the whole disc is one format, so no change of mode is expected between the menu and a title: a long black would be the player's, say which player it is; a TV that cannot show 50 Hz is another answer. Not tried on a player yet | | |
<!-- /720p -->

<!-- keep-audio -->
### M. Original sound kept (discs made with `--keep-audio` only)

On these discs the movie has **two more sound tracks**, 5.1 both, that BDStyler keeps as they are instead of converting
them to AC-3 (experimental: **tried on one player**, a Panasonic DP-UB150, its sound going to a television; §5). Track 3,
"Français DTS 5.1 · six tons", is a **DTS** that the disc copies; track 4, "English lossless 5.1 · six tones", is a
lossless track at 24 bits and 48 kHz that the disc writes as **LPCM**, about 6.9 Mbit/s. Tracks 1 and 2 are those of the
landmarks above (440 Hz; 880 Hz with beeps in the center). Tracks 3 and 4 carry the same six tones, one in each channel,
one after the other, 2 s each, then again every 12 s: **400 Hz front left, 500 Hz front right, 600 Hz center, 60 Hz LFE
(a deep rumble, from the subwoofer), 700 Hz rear left, 800 Hz rear right**. The line to judge is **each tone in its own
speaker, in that order, on both tracks, without a click**. A player or an amplifier that cannot decode DTS or LPCM may
play nothing, a stereo mix or noise: note which, and what the amplifier shows (it often shows the format it receives).
Sections A to F apply as they are.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| M1 | Insert the disc, wait for the main menu, "Lire le film", then press the Audio key several times, slowly, and note what the player says each time | The movie starts as on any other disc. The player lists **four** sound tracks, in this order: AC-3 2.0 (the continuous 440 Hz), AC-3 5.1 (880 Hz with beeps), **DTS** 5.1 and **LPCM** 5.1 at 48 kHz (24 bits if it says so); the names depend on the player: write down what it says for each | the stream table of the PlayList and the PMT of the clip: coding types AC-3, AC-3, DTS (0x82) and LPCM (0x80), with their channels and rates. Tried on one player (§5) | | |
| M2 | Audio key → track 3 (DTS), listen for 24 s | The six tones one after the other, 2 s each, then again: 400 Hz front left, 500 Hz front right, 600 Hz center, 60 Hz LFE, 700 Hz rear left, 800 Hz rear right. Note any tone in the wrong speaker, any one that is missing or in two speakers, any crackle at the start or the end of a tone | a DTS track copied as it is (`bdmv/audio_chain.py`), declared DTS by the three files of the disc, and the channels in the order that the stream announces. Tried on one player through a television, the speaker of each tone not checked (§5) | | |
| M3 | Audio key → track 4 (LPCM), listen for 24 s | The same six tones, in the same order and the same speakers, **clean**: no crackle, no hiss, no click between two tones, no channel delayed or doubled | the LPCM that BDStyler writes (`pcm_bluray`, 24 bits, 48 kHz): the header of its packets, the order of its channels (the LFE comes last in a packet of a 5.1 sound). Tried on one player through a television, the speaker of each tone not checked (§5) | | |
| M4 | Go through the tracks 1 → 3 → 4 → 2 → 1 with the Audio key, 10 s on each | Each change gives the right sound at once or within a second or two: 440 Hz, the six tones (DTS), the six tones (LPCM), 880 Hz with beeps, 440 Hz. No silence that stays, no noise, no freeze of the picture | the change of a sound track between AC-3, DTS and LPCM (the player sets its decoder and its output again). Tried on one player (§5) | | |
| M5 | On track 4 (LPCM), watch the movie for 30 s | Smooth picture, without stutter, freeze or blocks, and no dropout in the sound: the LPCM track alone carries about 6.9 Mbit/s, the heaviest stream of the disc next to the picture | the rhythm at which the packets arrive (ATS) with an LPCM track beside the video. Tried on one player (§5) | | |
| M6 | On track 3, then on track 4: pause then resume; fast forward then rewind (C5); ⏭ and ⏮ (C3, C4) | As C3 to C5: chapters at about 1:00, 2:00 and 3:00; after each jump the sound is back **on the same track**, with the tone slot that the burned-in time says (the tones start again every 12 s from 0:00), and in step with the picture | the entry point map and the sound packets after a jump, the track chosen kept. Tried on one player (§5) | | |
| M7 | Say which player, which amplifier or TV, and which sound output setting (bitstream, PCM, HDMI, optical) you used, and what the amplifier shows for each of the four tracks | free text | whether the DTS goes out as it is (bitstream) or is decoded by the player, and what the player does with an LPCM 5.1: an optical output cannot carry it (it carries stereo PCM), so a player may send stereo there — say which. Tried on one player (§5) | | |
<!-- /keep-audio -->

<!-- loudness -->
### N. Normalised volume (discs made with `--loudness` only)

On these discs the sources were made at very different levels (film French track about -35 LUFS, film English 5.1 about
-30, menu music about -12, bonus about -20) and the disc was built with the setting "Normaliser le volume" on: BDStyler
measured every sound it encodes and wrote it at -23 LUFS with a peak below -2 dBTP, the two AC-3 tracks that a normal
disc copies (film French, bonus) were re-encoded and announced as such. Verified by software measurement (ebur128, about
1 LU) on the written clips; **not tried on a player yet**. Sections A to F apply as they are.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| N1 | Insert the disc, wait for the main menu and listen to its music for 20 s without touching the volume, then press "Lire le film" and listen to the first 20 s | No jump in loudness between the music of the menu and the sound of the film (neither a blast nor a near silence) | the menu music and the first film track written at the same level. Not tried on a player yet | | |
| N2 | Play the film for 20 s on track 1 (French, stereo), then Audio key to track 2 (English, 5.1), 20 s each | The two tracks are about equally loud, and the tone of each is clean (no pumping, no distortion, no clipping) | the stereo and the 5.1 track brought to the same level by a constant gain. Not tried on a player yet | | |
| N3 | Go back to the menu, play the bonus for 20 s | No audible jump between the film and the bonus at the same volume setting | the bonus and the film written at the same level. Not tried on a player yet | | |
| N4 | Before burning, in the BDStyler compile window or in the report of the build, read the warnings | There is one warning per AC-3 track that was copied before and is re-encoded now (film French track, bonus), naming the title, the track and the rate; none for the other tracks | a copied AC-3 is announced as re-encoded (title.audio_reencoded_loudness). Not tried on a player yet | | |
| N5 | Say which player, amplifier or TV, and whether it applies dialnorm, night mode or its own downmix; note whether the three levels (music, film, bonus) still sound equal with those settings | free text | whether a player-side dynamic setting changes the result: BDStyler leaves dialnorm at -31 dB and fixes the level in the samples. Not tried on a player yet | | |
<!-- /loudness -->

<!-- subtitle-look -->
### O. Look of the subtitles (discs made with `--subtitle-look` only)

On these discs the subtitles that BDStyler draws from a text have the look that release 1.5.0 lets the project choose
(**not tried on a player yet**; the box is **experimental**): a **black box** behind the text, **the thick outline** (a tenth
of the size) and a **margin** that is **low** (`--subtitle-look low`: the box is 60 px from the bottom edge of the picture,
and from the top edge for the subtitle at the top) or **high** (`--subtitle-look high`: 120 px). The box is black at 60 %
opacity, a partial opacity of the stream's palette, and its picture is bigger than the one of the same subtitle without a
box: no player was tried with either. Track 1 of the movie (French, an SRT file) is white; **track 2 (English, a text track
of the video) is yellow and larger**; track 3 (German, a PGS track of the video that the disc copies) was asked to be yellow
too, and BDStyler cannot change the pictures of a track that it copies: it stays as it was made, white, with no box and the
usual outline, and the plan says so (`title.subtitle_look_ignored`). The bonus has the box, the outline and the margin too, in
white. The picture, the sound and the navigation are those of the other discs: sections A to F apply as they are. Verified by
software on the written clips (the pictures of each track read back, §1); **not tried on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| O1 | "Lire le film", Subtitles → track 1 "French", ⏮ to the start of the chapter, and watch from 0:05 to 0:45: no. 1 (0:05), no. 2 in italics (0:15) and above all no. 4 (0:35, one very long sentence) | Each "FR n° k — prévu à m:ss" appears on its black box when the burned-in time shows m:ss (± ½ s) and goes with it 4 s later. The box is whole, with no missing corner or ragged edge, appears and disappears with the text, and nothing flashes before or after it. No. 4 is the heaviest: **three rows** almost as wide as the picture (its own text says "deux lignes centrées", but at the usual size the last word, "centrées", goes to a third row, with the box or without it: that is expected) | boxed subtitles on time, the box fully drawn, no flash: the picture of each subtitle is bigger (1.3 to 1.8 times the area of the same French subtitle without a box; no. 4, in three rows, is 1664 × 228 px, about 73 KB, in two segments) and its black is the palette entry 9, a partial opacity (153 of 255). Not tried on a player yet | | |
| O2 | Same subtitles, look at the edge of the letters on the bright part of the test pattern and on the dark one | A thick black outline all around the letters, smooth (no steps or scallops on the diagonals), thicker than on the other discs, and the letters stay readable on both | the thick outline: 32 shifted copies of the text, a tenth of the size (5.4 px on a 54 px letter). Not tried on a player yet | | |
| O3 | Watch no. 3 (0:25, at the top of the picture) and the subtitles at the bottom | `low`: the box is about 60 px (5.6 % of the picture) from the bottom edge and from the top edge (no. 3 then overlaps the title and the time burned into the top of the picture: expected), and **nothing is cut off** on this television; note its picture size / overscan setting. `high`: the subtitles are well above the lower edge (about 120 px), clear of anything the player draws there | the margin of the box and its distance to the title safe area (54 px): a television that overscans may cut a low box, a player's own displays may cover a low subtitle. Not tried on a player yet | | |
| O4 | Subtitles → track 2 "English", then track 1, then track 3 "German" | Track 1: white letters, normal size; **track 2: yellow letters, larger**, both on a black box; **track 3: white letters with no box and a thinner outline**, as on the other discs. Each "EN #k — due at m:ss" and "DE Nr. k — erwartet um m:ss" is on time | a look of its own for a track (colour and size) beside the look of the disc, and a PGS track of the video that keeps the pictures it has. Not tried on a player yet | | |
| O5 | During a subtitle, change the subtitle track with the remote (1 → 2 → 3 → 1), then turn the subtitles off | The previous track's box and letters go **at once** and the next track's come at its own times: nothing of the box stays on the screen after a change, nor after "off" | the display sets of the three tracks and their clearing (a partial-opacity object that is not erased would remain). Not tried on a player yet | | |
| O6 | Say which player, which television and which picture size / overscan setting you used, and note any subtitle that is cut off at an edge | free text | whether a player or a television changes what the margin shows; whether a player draws the box at 60 % or opaque or not at all. Not tried on a player yet | | |
<!-- /subtitle-look -->

<!-- bitmap-subtitles -->
### P. Picture subtitles of a DVD and of a DVB recording (discs made with `--bitmap-subtitles` only)

On these discs the movie has two subtitle tracks more that are **pictures** converted to PGS (since 1.5.0, **not tried on a
player yet**; the conversion is **experimental**): **track 4**, made as a DVD makes its subtitles (a canvas of 720 × 480),
and **track 5**, made as a DVB recording does (720 × 576), each with the same six cues, 6 s apart and 4 s long: no. 1
**yellow** (0:05), no. 2 **cyan** on two lines (0:11), no. 3 **red** at the **top** of the picture (0:17), no. 4 **white**
(0:23), no. 5 yellow (0:29) and no. 6 cyan (0:35), which has a small **square near each of the four corners** of the
picture, so that its picture is as big as the picture (the biggest object the disc can hold). Each says "DVD n° k — prévu
à m:ss" or "DVB n° k — …". The pictures are drawn at the size of a DVD or a DVB canvas and **scaled up** to the picture
(2.67 × 2.25 and 2.67 × 1.88), each with a palette of its own of up to 254 colours (the edge of the letters is smooth);
none of that was tried on a player. The player lists the tracks by language, after the German one: track 4 is announced
as French and track 5 as English. The picture, the sound and the navigation are those of the other discs: sections A to F
apply as they are (the movie has five subtitle tracks, not three). Verified by software on the written clip (the pictures
of both tracks read back and judged, §1); **not tried on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| P1 | "Lire le film", Subtitles → track 4 (the DVD one), and watch from 0:05 to 0:40: no. 1 (0:05), no. 2 on two lines (0:11), no. 6 (0:35, the picture with the corner squares) | Each "DVD n° k — prévu à m:ss" appears when the burned-in time shows m:ss (± ½ s) and goes with it 4 s later. It is **whole** (no part missing, no block, no stripe), appears and disappears at once, and nothing flashes before or after it. No. 6, as big as the picture, appears and goes as cleanly as the others | converted subtitles on time, whole, with no flash: the pictures are scaled up from 480 lines and the last is as big as the whole picture, so there is the most to decode before it (the decoder model of `bdmv/pgs.py` gives a whole picture 194.4 ms at most, below the 0.2 s that two screens keep apart) and a longer packet. Not tried on a player yet | | |
| P2 | Same track, look at each colour and at the edge of the letters on the bright part of the test pattern and on the dark one | no. 1 and no. 5 **yellow**, no. 2 and no. 6 **cyan**, no. 3 **red**, no. 4 **white**, every one with a black outline all around, **smooth** (no steps or stripes on the diagonals, no halo of another colour, no colour that changes during the 4 s) | the palette of each picture (up to 254 colours with their opacities: the edge of a scaled letter is a blend) and the scaling made in premultiplied colours (a letter scaled without it has a dark or a coloured edge). Not tried on a player yet | | |
| P3 | Same track: where is each picture? Look at no. 1, no. 3 (0:17) and no. 6 (0:35) | No. 1, 2, 4 and 5 at the **bottom centre** of the picture, like the other tracks; no. 3 at the **top**, centred, over the title and the time burned into the top of the picture (expected); no. 6: **a square in each of the four corners** of the picture, each as far from its corner as the others (about 4 % in: the two at the top cover the burned-in title and time, and a television that overscans may hide any of them, say so in P6) | the position: the canvas of the source stretched over the whole picture, with the geometry of the writer (`bdmv/subtitle_geometry.py`: a DVD of 16:9 fills the frame). Not tried on a player yet | | |
| P4 | Subtitles → track 5 (the DVB one), and the same three questions (P1 to P3) over the same minute | The same cues in the same colours at the same places and times, with "DVB n° k"; the squares of no. 6 in the corners, as far from them as on track 4 | a second canvas (720 × 576, scaled 2.67 × 1.88) and the same writing for a track that came from a recording. Not tried on a player yet | | |
| P5 | During a subtitle, change the subtitle track with the remote (1 → 4 → 5 → 2 → 3 → 1), then turn the subtitles off | The previous track's picture goes **at once** and the next track's comes at its own times: nothing of a picture stays on the screen after a change, nor after "off" | the display sets of the five tracks and their clearing (a picture that is not erased would stay). Not tried on a player yet | | |
| P6 | Say which player, which television and which picture size / overscan setting you used, and note any subtitle that is cut off at an edge, late, wrongly coloured or missing | free text | whether a player or a television changes what a converted picture shows; whether a palette of several colours and a picture of that size are drawn at all. Not tried on a player yet | | |
<!-- /bitmap-subtitles -->

<!-- subtitle-formats -->
### Q. Subtitle files: ASS, WebVTT, a delayed track and a forced track (discs made with `--subtitle-formats` only)

On these discs the movie has **four subtitle files more** after its three tracks (since 1.5.0, **not tried on a player yet**;
the colours, the places and the forced flag are **experimental**), each with the same six cues, 6 s apart and 4 s long, every
one saying its track, its number and the time it is due at (0:05, 0:11, 0:17, 0:23, 0:29, 0:35). The player lists them by
language, after the German one: **track 4** (Italian) is an **ASS file that keeps its styles**: no. 1 (0:05) **red** then
**green** in one line at the bottom, no. 2 (0:11) **yellow** at the **top left**, no. 3 (0:17) **cyan** at the **top right**,
no. 4 (0:23) **blue** on two lines **at a point** (two thirds of the way across, a third of the way down), no. 5 (0:29)
**yellow at the bottom and cyan at the top at the same time** (one picture, almost the height of the frame, with nothing in the
middle) and no. 6 (0:35) **white**; **track 5** (Spanish) is a **WebVTT file** whose letters are all **white**, at the **bottom
centre**, whatever its cue settings and its colour class say (no. 2 in italics, no. 4 in bold, no. 6 on two lines);
**track 6** (Portuguese) is an **SRT file written 1.5 s early** that the project **delays by 1500 ms**: each cue is shown at
the time it says; and **track 7** (French) is a **forced** SRT file: every object of its pictures carries the flag of a
forced subtitle. The pictures have palettes of up to 254 colours (track 4) or the usual two-colour palette (the others). The
picture, the sound and the navigation are those of the other discs: sections A to F apply as they are (the movie has seven
subtitle tracks, not three). Verified by software on the written clip (the pictures and the flag of the seven tracks read
back and judged, §1); **not tried on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| Q1 | "Lire le film", Subtitles → track 4 (the ASS one), and watch from 0:05 to 0:40: no. 1 (0:05), no. 2 and no. 3 (0:11 and 0:17), no. 4 (0:23) and above all no. 5 (0:29) | Each "ASS n° k — prévu à m:ss" appears when the burned-in time shows m:ss (± ½ s) and goes with it 4 s later, **whole** and with no flash. No. 1 is **red then green**, no. 2 **yellow at the top left** (about a fifth of the frame in from the left edge), no. 3 **cyan at the top right**, no. 4 **blue**, on two lines, right of the centre and near the top, no. 5 **yellow at the bottom and cyan at the top at the same time**, no. 6 white at the bottom. Every one has a black outline, smooth | the colours and the places that an ASS file keeps (`keep_styles`, experimental): a palette of its own for each picture (up to 254 colours, where a text track has 241), a picture that covers the top and the bottom (no. 5: one object about 930 px tall and 1070 wide, with nothing in the middle) and the places of a 640 × 360 script stretched over the frame, never nearer an edge than the margins of the disc. Not tried on a player yet | | |
| Q2 | Subtitles → track 5 (the WebVTT one), and watch the same minute | Six **white** cues at the **bottom centre**, "VTT n° k — prévu à m:ss", on time: no. 2 in italics, no. 4 in bold, no. 6 on two lines. No. 3 is **not** yellow, and no cue is at the top or at the left whatever its settings said | a WebVTT file read by BDStyler's own reader (a `STYLE` block before the first cue, which ffmpeg reads none of; the cue settings and the colour class are ignored, the italic and the bold are kept). Not tried on a player yet | | |
| Q3 | Subtitles → track 6 (the delayed one), and watch from 0:05 | Each "OFFSET n° k — prévu à m:ss" appears when the burned-in time shows m:ss (± ½ s): **not** 1.5 s before | the offset of a track (`offset_ms` +1500): the file gives each cue 1.5 s early and the disc shows it later, by shifting the times of the pictures. Not tried on a player yet | | |
| Q4 | Subtitles → track 7 (the forced one), and watch from 0:05 | Each "FORCED n° k — prévu à m:ss" appears on time, **whole**, with no flash, like the cues of the other tracks | the forced flag (experimental): `0x40` in the flags byte of the object of every composition changes nothing of what is drawn when the track is selected, and a player does not reject the stream. Not tried on a player yet | | |
| Q5 | **The open point.** Turn the subtitles off ("Langues (essais)" → "Sous-titres coupés, puis menu", then "Lire le film", or the remote's own key) and watch from 0:05 to 0:40. Then do it again after choosing track 7, then track 1, and off | Nothing is expected: **note** whether "FORCED n° k" appears by itself with the subtitles off, which cues of which track appear (if any), and what the player lists as the selected subtitle track. BDStyler writes no command that selects the forced track or shows it while the display is off (`docs/BLURAY_MENUS.md`, 10.3: the number is left alone), so the answer is the player's | whether a player shows the objects flagged as forced while the subtitles are off, and which PG stream it keeps selected: **not known**; libbluray 1.3.4 only contains the trace "forced_on_flag not implemented" (read with `strings`, nothing run), and nothing was run with VLC or with ffmpeg's `bluray:` protocol. Not tried on a player yet | | |
| Q6 | During a subtitle, change the subtitle track with the remote (1 → 4 → 5 → 6 → 7 → 2 → 3 → 1), then turn the subtitles off | The previous track's picture goes **at once** and the next track's comes at its own times: nothing of a picture stays on the screen after a change, nor after "off" (the picture of no. 5, which covers both the top and the bottom, included) | the display sets of the seven tracks and their clearing (a picture that is not erased would stay). Not tried on a player yet | | |
| Q7 | Say which player, which television and which picture size / overscan setting you used, and note anything odd: a colour that is wrong, a picture that is cut at an edge, late or missing, a flash on no. 5 or on the forced track | free text | whether a player or a television changes what several colours in one palette, a picture that spans two places, a delayed track and a forced track show. Not tried on a player yet | | |
<!-- /subtitle-formats -->

### R. A title that starts the disc (made in BDStyler; NOT YET TRIED on any player)

**Not yet tried: no disc of this kind has been burned or played.** When a title starts the disc (the box **Play
when the disc starts** of the title, `first_play` in the project), the "First Playback" entry of the index jumps to
that title instead of the main menu, and the end of the title goes where its **At the end** says. The independent
judges read this on a written disc (`tests/integration/test_first_play.py`: First Playback leads to the title, the end
of each movie and the Top Menu key lead to the main menu); nothing of it has been seen on a player. The disc comes out of
BDStyler like the others: open `essai.bdstyler` (§1), set the title named in the case, compile and burn as usual. This
section is in no sheet, since the tool does not build such a disc. Once the main menu is on the screen, sections B to E
apply as they are; A and F start differently, since the main menu comes up after the title that starts the disc, not by
itself (A2, F1).

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| R1 | **Case "film, then menu"**: tick **Play when the disc starts** on title 1 "Film d'essai". Insert the disc, wait | The movie starts by itself, with no menu before it: "TITRE 1 · FILM D'ESSAI", "CHAPITRE 1 / 4", time from 00:00:00, the continuous 440 Hz | First Playback jumps to a movie (`JUMP_TITLE`), the first one here. NOT YET TRIED | | |
| R2 | Let the movie finish (⏭ up to chapter 4, as in C14) | At 4:00 the main menu shows up, "Lire le film" selected, as in A2 | the end of the title that started the disc leads to the main menu, as the end of any movie does (C14). NOT YET TRIED | | |
| R3 | During the movie, Top Menu key, then OK on "Lire le film" | The main menu shows (C13), then the movie starts again from 00:00:00 | the Top Menu key still works on a disc whose First Playback is a movie. NOT YET TRIED | | |
| R4 | Eject and reinsert the disc | The movie starts by itself again | the start does not depend on a menu having been shown first. NOT YET TRIED | | |
| R5 | **Case "intro, then menu, then film"**: on the project of the disc, tick the box on title 2 "Bonus" (3 min 05 s), the intro, and set its **At the end** to **Back to main menu** (on the disc of §1 it leads to the "Chapitres" menu). Insert the disc, wait | "TITRE 2 · BONUS" plays by itself, 660 Hz, with the **English** subtitles from 0:01, as in D3 | First Playback jumps to a movie that is not the first one, which sets its own "at start" subtitle track. NOT YET TRIED | | |
| R6 | Let the bonus finish (⏭ to its chapter 2, 2:50, as in D4) | At 3:05 the main menu shows up, "Lire le film" selected | the end of the intro leads to the main menu: intro, then menu. NOT YET TRIED | | |
| R7 | OK on "Lire le film" | The movie starts as in B4 | the film is offered by the menu after the intro. NOT YET TRIED | | |
| R8 | During the intro (R5), press ⏭ (next chapter), then the Menu key. Note what the player does | free text: BDStyler locks no key of the remote, so the player may go to the next chapter, show the menu, or refuse the key; say which | whether a player lets the viewer skip a title that starts the disc. NOT YET TRIED | | |
| R9 | Say which player and which firmware | free text | | | |

<!-- image-buttons -->
### S. Pictures on the buttons of the main menu (discs made with `--image-buttons` only)

On these discs the six buttons of the main menu keep their texts and their actions and show **pictures** (since 2.2.0, **not
tried on a player yet**), each in a way of its own; the tool draws the pictures and the checks of §1 read them back from the
clip. In the left column, from the top: **"Lire le film"** has **a picture for each state**, a checkerboard of 20 px squares,
**blue and slate** at rest, **green and lime** when the button is selected, **orange and red** while it is pressed;
**"Film en VO sous-titrée"** has **one picture for its three states**, diagonal stripes (purple, pink, blue and green), and
only its **border** changes, **light grey and thin** at rest, **yellow and thick** when selected, **rose and thick** while
pressed; **"Chapitres"** has **a picture with holes in it**, vertical bars (pale yellow, pale blue) with the **plate** behind
them showing between them, **slate** at rest, **teal** when selected, **brown** while pressed. In the right column, from the
top: **"Bonus"** has **a smooth picture of very many colours**, the same in its three states (the page has 254 colours for
all its pictures, so **bands** are expected), **"Bonus sans sous-titres"** has **a picture that is not there**, so it is the
**plain box**, and **"Langues (essais)"** has **no picture**: it is the plain box of every other disc, and the two look
alike. The picture, the sound and the navigation are those of the other discs: sections A to F apply as they are. Verified by
software on the written clip (the pictures of the six buttons in their three states read back and judged, §1); **not tried
on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| S1 | Insert the disc, wait for the main menu, and look at the six buttons for 10 s without touching anything ("Lire le film" is selected) | All six buttons are drawn, **none blank and none missing**: "Lire le film" in its **selected** look (green and lime squares), the five others at rest (stripes with a light grey border, bars on a slate plate, the smooth picture, two plain dark boxes). The label of each stands in front of its picture, readable, and the **corners are rounded as on the other discs**: no picture sticks out of them. The picture is stable, no flicker | the page of the menu with its pictures through one palette of 254 colours (`bdmv/menu_palette.py`: one player drew none of the buttons of three earlier discs because of their palette, §5), each picture cut to the rounded outline of its button (`raster/menus.py`). Not tried on a player yet | | |
| S2 | ↓ then ↑ (the selection leaves "Lire le film" and comes back), then OK on it and watch the button until the movie starts (that look may be too short to see: say so) | At rest the squares are **blue and slate**, selected **green and lime**, pressed **orange and red**: **each state has its own picture**, squares of 20 px with sharp edges, the label in front. Then the movie starts as in B4 | a picture for each of the three states of a button (`StateStyle.image_path`): the three objects of its states are three pictures, not one picture and two colours. Not tried on a player yet | | |
| S3 | ↓ onto "Film en VO sous-titrée", look at it, then ↓ again (it is at rest) and ↑ (selected again) | The **stripes are the same** in the three looks and do not move: only the **border** changes, **thin and light grey** at rest, **thick and yellow** when selected (drawn over the stripes, which are cut by it, not pushed in), **thick and rose** while pressed (OK: it may be too short to see) | one picture shared by the three states and the border of each state drawn over it (`ButtonStyle.image_path`; draw order of the renderer: fill, picture, border, label). Not tried on a player yet | | |
| S4 | ↓ ↓ from "Lire le film" onto "Chapitres" (selected), look at it, then ↑ (at rest) and look again | The **bars do not move**; the **plate shows between the bars and around them** and changes with the state: **slate** at rest, **teal** when selected, **brown** while pressed. Nothing of the page behind the button (the background picture) shows through the gaps | a picture with transparent parts over an opaque fill of each state, which a player must lay over its page as it lays any object. Not tried on a player yet | | |
| S5 | → from "Lire le film" to "Bonus" and look closely at it at rest, then ↓ and ↑ | A **smooth** picture of many colours, **the same** in the three looks, with a **border** that changes (thin and grey, thick and yellow). **Steps of colour** (bands) are expected, because a palette holds 254 colours for the whole page: **say how visible they are**. No block of a wrong colour, no flicker | a picture of far more colours than the page's palette holds, reduced with bounded error (`bdmv/menu_palette.py`: above 16,384 distinct colours the choice is made among buckets of colours); how the player draws it and how the eye takes the bands. Not tried on a player yet | | |
| S6 | Compare "Bonus sans sous-titres" and "Langues (essais)": → from "Film en VO sous-titrée" onto the first, then ↓ onto the second, and look at both selected and at rest | The **two look alike**: the dark box and its grey border at rest, the blue box and its thick yellow border when selected, each with its label. "Bonus sans sous-titres" shows no picture and no sign of one that is missing | a button whose picture is not found is burned as the plain box (`core/button_pictures.py`: the compilation announced it, once); the control of the sixth button. Not tried on a player yet | | |
| S7 | Go round the six buttons with the arrows, slowly then fast (↓ ↓ → ↑ ↑ ← and again), then from a movie the Top Menu key, then OK on each of the six buttons in turn | The selection follows each key **at once**: no wait before the new look, nothing blank for an instant, no picture left on a button that was left. The page comes up with all its pictures. Each button does what its label says, as in B to E | the pictures make the objects of the page heavier than boxes of colour: whether a player loads and shows them without a delay (not measured), and the commands of the buttons, which the pictures do not change. Not tried on a player yet | | |
| S8 | Say which player, which television and which picture size / overscan setting you used, and note anything odd: a colour that is wrong, a picture cut or shifted at an edge, a border under the picture, a label that cannot be read on its picture | free text | whether a player or a television changes the colours of a page of many pictures, the edge of a picture or the border drawn over it. Not tried on a player yet | | |
<!-- /image-buttons -->

<!-- thumbnails -->
### T. A frame of a video in the buttons (discs made with `--thumbnails` only)

On these discs five buttons show **a frame of a video** instead of the play sign (since 2.2.0, **not tried on a player yet**):
the four of the **"Chapitres"** menu show **the movie one second after the start of their chapter** and **"Bonus"** of the main
menu shows **the bonus, the colour bars**. The frame fills the **top part of the button** (about three fifths of its height),
the label stands **under it**, smaller, and the border of the button runs round both. The movie of this disc has **a band
across the middle of its picture whose colour is that of its chapter**: **red** for chapter 1 (0:00), **green** for chapter 2
(0:10), **blue** for chapter 3 (0:20) and **yellow** for chapter 4 (0:30); the band carries the burned line "Début attendu :
m:ss". "Retour au menu" and the other five buttons of the main menu show **no frame**: they are the plain boxes of every other
disc. The picture of the frame is part of the **picture of the menu** (its background), seen through a transparent area of the
button, so the colours of a frame may differ a little from those of the movie (a saturated colour up to about 25 levels:
the menu is converted with another matrix than the movie): **say so if the difference is large**. The sound and the navigation
are those of the other discs: sections A to F apply as they are. Verified by software on the written clips (the frames, the
holes and the borders read back and judged, §1); **not tried on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| T1 | Insert the disc, wait for the main menu, and look at "Bonus" (top right) and at the five other buttons for 10 s without touching anything ("Lire le film" is selected) | "Bonus" shows **a frame of colour bars** (grey, yellow, cyan, green, magenta, red, blue, grey, with a burned line of text over them) in the top part of the button, its label **under** the frame and readable. The five others are the **plain boxes** (blue, label in the middle). **Nothing black or blank** where the frame is, and nothing of the page behind the button shows round it. The picture is stable, no flicker | a picture burned in the background of the menu, seen through a transparent area of the button (`raster/menus.py`, `raster/thumbnails.py`); whether a player draws a transparent area that large as transparent and not as black. Not tried on a player yet | | |
| T2 | → from "Lire le film" onto "Bonus", then ↓ ↑ (selected, then at rest), and OK on it only if you want the bonus to start (the frame is the same before) | The **frame is the same** in the three looks: only the **border** changes (thin and grey at rest, thick and yellow when selected, thick and white while pressed), and its colours do not change with the state. The label stays under it | the same area of the three pictures of the button is clear: a frame visible, with the right colours, in the three states. Not tried on a player yet | | |
| T3 | Go to "Chapitres" (↓ ↓ from "Lire le film") and OK. Look at the four buttons for 10 s | **Four frames of the movie**, each with a **band of its own colour** (red, green, blue, yellow) and the burned line "Début attendu : 0:00", "0:10", "0:20", "0:30"; under each, its label "Chapitre k · m:ss" (the same time); "Retour au menu" is a plain box. The colours are those of the bands, a little duller or brighter perhaps | one frame per button, the right one for its chapter, in the right colours (the strip of a frame is the middle of the picture, covered). Not tried on a player yet | | |
| T4 | In the "Chapitres" menu, go round the five buttons with the arrows, slowly then fast (↓ ↓ → ↑ ↑ ← and again), and watch each frame as the selection leaves it and reaches it | The selection follows each key **at once**. **No flicker**: a frame does not blink, change colour, go black or move when the selection reaches it or leaves it; only the border changes. Nothing blank for an instant | the large transparent areas of the three pictures of five buttons make the page heavy and change at each key: whether a player loads and shows them without a delay (not measured). Not tried on a player yet | | |
| T5 | Look closely at the **border** of each frame button, at rest and selected: where the frame meets the border, and at the four corners | The border is **continuous and the same width all round** the button (thin and grey at rest, thick and yellow when selected), **round at the corners as on the other discs**. **No gap and no strip of another colour** between the frame and the border, no dark line round the frame, nothing of the frame that sticks out of a rounded corner | the border drawn round a hole (the frame is pasted in the background, the border is the button's own picture, whose inner outline cuts the corners of the box: `raster/thumbnails.py`). Not tried on a player yet | | |
| T6 | From "Chapitres", OK on each of the four chapter buttons in turn (come back with the Top Menu key), and compare the frame of the button with the movie that starts | The movie starts **at the chapter** of the button, **with the band of the colour of its frame** (red for chapter 1, green for 2, blue for 3, yellow for 4) and the burned time of that chapter. The frame was **the picture of that chapter** | the frame is that of the button's own chapter and the buttons still do what they did (PLAY_CHAPTER), section D. Not tried on a player yet | | |
| T7 | Say which player, which television and which picture size / overscan setting you used, and note anything odd: a frame that is black, cut or shifted at an edge, a border under the frame, a colour that is clearly wrong, a label that cannot be read | free text | whether a player or a television changes the colours or the edge of a frame burned in a menu, or draws the transparent area as black. Not tried on a player yet | | |
<!-- /thumbnails -->

<!-- chapter-menus -->
### U. Chapter menus of two pages (discs made with `--chapter-menus` only)

On these discs the **"Chapitres" menu is made by the generator of chapter menus** and has **two pages** (since 2.2.0, **not
tried on a player yet**). The four chapters of the movie are named "Chapitre 1 · 0:00", "Chapitre 2 · 1:00", "Chapitre 3 ·
2:00" and "Chapitre 4 · 3:00" (0:10, 0:20 and 0:30 on a disc made with `--quick`). **Page 1** shows the first two side by side
and, under them, **"Retour"** (to the main menu) and **"Suivant"**; there is **no "Précédent"** on it. **Page 2** shows the other
two, and under them **"Précédent"** and **"Retour"**; there is **no "Suivant"** on it. The "Chapitres" button of the main menu
(the third of the left column) leads to **page 1**, and so does the end of the bonus. The look of the pages is that of the other
menus of the disc (blue box, yellow frame when selected, orange when activated), the pages have **no music** and no frame of a
video. The sound and the navigation of the rest of the disc are those of the other discs: sections A to F apply as they are.
Verified by software on the plan and on the written disc (§1); **not tried on a player yet**.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| U1 | Insert the disc, wait for the main menu, go to "Chapitres" (↓ ↓ from "Lire le film") and OK. Look at the page for 10 s without touching anything | **Page 1** of the chapter menu: two chapter buttons **side by side**, "Chapitre 1 · 0:00" and "Chapitre 2 · 1:00", and under them "Retour" and "Suivant". **No "Précédent"**. "Chapitre 1 · 0:00" is selected (blue box, yellow frame), the labels fit in their buttons and can be read, nothing is missing or blank, the picture is stable | the "Chapitres" button of the main menu leads to the **first generated page** and not to a page that is gone; the page is a menu of the disc like the others (a clip of its own, an IG stream). Not tried on a player yet | | |
| U2 | On page 1, go round the four buttons with the arrows, slowly then fast (→ ↓ ← ↑ and again) | The selection reaches **all four buttons** ("Chapitre 1 · 0:00", "Chapitre 2 · 1:00", "Retour", "Suivant") and follows each key **at once**: no wait before the new look, nothing blank for an instant, no button that cannot be reached | the neighbors written for a page of a grid of two columns and one row, and the buttons under it. Not tried on a player yet | | |
| U3 | OK on "Suivant" | **Page 2** comes up: "Chapitre 3 · 2:00" and "Chapitre 4 · 3:00" side by side, and under them "Précédent" and "Retour". **No "Suivant"**. "Chapitre 3 · 2:00" is selected. The change of page is clean: no black picture left for long, no button of page 1 left on the screen | a jump from one menu to another menu of the same title: the page after, with the first chapter of the page selected. Not tried on a player yet | | |
| U4 | On page 2, OK on "Chapitre 4 · 3:00" | The movie starts at about **3:00**: "TITRE 1", "CHAPITRE 4 / 4", the time at about 00:03:00 | a chapter button of the **second** page: it starts the movie at the chapter that its label says (`PLAY_CHAPTER` of chapter 4), not at the first one. Not tried on a player yet | | |
| U5 | While the movie plays press the Top Menu key, then OK on "Chapitres" (page 1), OK on "Suivant" (page 2), OK on "Précédent", and OK on "Suivant" again, then on "Retour" | The Top Menu key shows the **main menu**. "Chapitres" always shows **page 1**, never the page that was left. "Précédent" shows **page 1** and "Retour" shows the **main menu**, each at once | the Top Menu key of a disc with pages, and the buttons that go back: the page before (`JUMP_MENU` to page 1) and the main menu (`JUMP_MENU` to the first menu of the disc). Not tried on a player yet | | |
| U6 | From the main menu go to "Chapitres" and, on page 1, OK on "Chapitre 2 · 1:00" | The movie starts at about **1:00**: "TITRE 1", "CHAPITRE 2 / 4", the time at about 00:01:00 | a chapter button of the **first** page, which is not the first chapter of the title. Not tried on a player yet | | |
| U7 | Say which player, which television and which picture size / overscan setting you used, and note anything odd: a page that does not come up, a button that leads somewhere else than its label says, a label that is cut or cannot be read, a delay between two pages | free text | whether a player follows a menu of several pages made this way, and how long it takes to change page. Not tried on a player yet | | |
<!-- /chapter-menus -->

### V. Shaped buttons (made in BDStyler; NOT YET TRIED on any player)

**Not yet tried: no disc with a button that is not a rectangle has been burned or played.** A button takes one of the
shapes of the decorations (**Shape**, in the **Style** tab; `style.shape` in the project, schema 10), the same in its
three states. On the disc each state of a button is still a picture as large as its rectangle, transparent outside the
shape, and the arrows move between the rectangles as before. The unit tests draw a button of each shape with both
renderers (`tests/raster/test_button_shapes.py`); nothing reads the outlines back from a written disc. The disc comes
out of BDStyler like the others: make the project of section T (`--thumbnails`, §1), open its `essai.bdstyler`,
change the buttons as the cases say, compile and burn as usual. This section is in no sheet, since the tool does not
build such a disc; but for the buttons changed here, that disc is the one of section T.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| V1 | In the main menu, give each of the six buttons its shape (**Style** tab, **Shape**): "Lire le film" an ellipse, "Film en VO sous-titrée" a speech bubble, "Chapitres" a heart, "Bonus" a diamond, "Bonus sans sous-titres" an arrow, "Langues (essais)" a star. Insert the disc, wait, look at the menu for 10 s | Six outlines, "Lire le film" in its selected look: **no rectangle** round any of them (the background of the menu shows up to each outline), edges smooth, without a dark or light fringe; the labels readable (one that is longer than the room in its shape crosses the outline, as in the editor); "Bonus" shows its frame inside the diamond; nothing blank, stable picture | the pixels outside a shape are transparent and its edge is smoothed, through the palette of the page (`raster/menus.py`, `bdmv/menu_palette.py`). NOT YET TRIED | | |
| V2 | Go round the six buttons with the arrows, slowly then fast (↓ ↓ → ↑ ↑ ← and again), then OK on each in turn (come back with the Top Menu key) | The selection follows each key at once; in the selected and pressed looks the outline is the same, its border all round it without a gap: only colors and border change. Each button does what its label says | the three pictures of a button have one outline, and the shape changes neither the navigation nor the actions (sections B to E). NOT YET TRIED | | |
| V3 | In the "Chapitres" menu give the four chapter buttons an ellipse; look at them for 10 s, move onto each, then OK on each | Each frame stays inside its ellipse, with the band of its chapter's color and the label under it, in the three looks; **nothing black or blank**, no flicker; OK starts that chapter | a frame seen through a transparent area inside a shape (`raster/thumbnails.py`). NOT YET TRIED | | |
| V4 | Give "Film en VO sous-titrée", the speech bubble, a photo of your own (**Image for the three states**) | The photo is cut to the bubble, its tail included, with nothing outside the outline, the same in the three looks | a picture cut to an outline that is not a rectangle. NOT YET TRIED | | |
| V5 | Say which player, which television and which firmware you used, and note anything odd: a color of another button that changed, a fringe round a shape, a delay | free text | whether a player or a television changes the edges or the colors of a page of shaped buttons. NOT YET TRIED | | |

<!-- popup -->
### W. Pop-up menu over the movie (discs made with `--popup` only)

On these discs the movie "Film d'essai" has a **pop-up menu** (since 2.4.0, **experimental**, **tried on one player**, a
Panasonic DP-UB150; §5): during the movie, the Pop-up key of the remote shows a dark, translucent bar at the bottom of the
picture, and **the movie goes on behind it**. The bar has five lines: "Son" (sound), "Sous-titres" (subtitles), "Chapitres"
(chapters), "Vidéos" (the other videos of the disc: here the bonus) and a last one without a name. **OK on any button closes
the bar.** It opens with "Français" of the line "Son" selected (blue, with a white frame);
the keys below start from there. If the selection is somewhere else when the bar opens, note it, and go to the button by eye.

| Button | Keys, from the bar just opened | What OK does, the movie going on |
| --- | --- | --- |
| "Français" (sound) | none | 440 Hz, continuous |
| "English" (sound) | → | 880 Hz with beeps |
| "Aucun" (no subtitles) | ↓ | the subtitles go |
| "Français" (subtitles) | ↓ → | "FR n° k — prévu à m:ss" |
| "English" (subtitles) | ↓ → → | "EN #k — due at m:ss" |
| "Deutsch" (subtitles) | ↓ → → → | "DE Nr. k — erwartet um m:ss" |
| "1" (chapter) | ↓ ↓ | time ≈ 0:00 |
| "2" (chapter) | ↓ ↓ → | time ≈ 1:00 |
| "3" (chapter) | ↓ ↓ → → | time ≈ 2:00 |
| "4" (chapter) | ↓ ↓ → → → | time ≈ 3:00 |
| "Bonus" (video) | ↑ ↑ | the bonus, from its start |
| "Menu principal" (main menu) | ↑ | the main menu |
| "Depuis le début" (from the start) | ↑ → | the movie again from 0:00 |
| "Fermer" (close) | ↑ → → | nothing but closing the bar |

A subtitle shows every 10 s (0:05, 0:15, 0:25…) and stays 4 s, at the bottom of the picture, **behind the bar**: after a choice
of subtitles, let the bar close and wait for the next one, 10 s at most, before judging. The movie starts without subtitles.

**Three answers to tell apart.** A button can give **the right track**, **the wrong one** (always the first of the list, whatever
the button says) or **nothing** (no change at all). The LG BD350 does not follow the track number that a button of the main menu
gives (§5), and what it does with one given during a movie is not known: W5 to W8 are made to tell the three answers apart, so
note which one you get, not only "KO".

**The movie lasts 4 minutes: do W1 to W8 in one play of it.** Pause while you read the next row or write, press Play before the
next key, and go back a chapter (⏮) when the time passes 3:00: the tracks stay as they are. When the movie ends, the main menu
comes back, and "Lire le film" then starts with the tracks that the buttons asked for, whatever the player did: W5 to W8 would no
longer tell the answers apart. If that happens before the end of W8, eject and reinsert the disc, play the movie again and start
again at W5.

Do the rows in this order, after A to F; on a player that has already played another disc of this tool, this section can be done
alone. If time is short, W1 to W11 say the most. Verified by software on the written disc (§1); **tried on one player** (§5),
with discs made before release 2.4.0: its chapter buttons pass there since they were corrected. Those discs had neither the
line "Vidéos" nor "Depuis le début": **W19 and W20 have not been tried on any player**, nor what W1 and W2 say of
that line and that button.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| W1 | Eject and reinsert the disc (the tracks chosen before are then forgotten), then "Lire le film". When the time burned in the picture passes 0:10, press the Pop-up key and leave the bar on the screen for 30 s. That key is called POP-UP MENU, TOP MENU / POP-UP MENU or TITLE / POP-UP, depending on the remote; if none of them shows the bar, try every menu key | The bar shows at once, whole, its five lines and its fourteen buttons readable, "Français" of "Son" selected. **The movie goes on**: the picture moves behind the bar, the time keeps counting, the 440 Hz tone does not stop. Nothing flickers, and the bar stays: it has no time-out | the menu read before the movie (a stream alone in its clip, which the PlayList names in a sub-path) and shown by the key. The bar tried had four lines: the line "Vidéos" and "Depuis le début" have not been on a player. Tried on one player (§5) | | |
| W2 | In the bar: → ←, then ↓ → → →, then ↓ ← ← ←, then ↓, then ↓ → →, then ↓, then ↑. Do not press OK | The selection goes to "English", "Français" (sound); "Aucun", "Français", "English", "Deutsch" (subtitles); "4", "3", "2", "1" (chapters); "Bonus" (videos); "Menu principal", "Depuis le début", "Fermer"; then from the last line to the first, "English" (sound), and back to "Menu principal". Moving changes neither the sound nor the subtitles | the neighbors of the buttons on every line, from the last line to the first and back. The moves through "Vidéos" and "Depuis le début" have not been on a player. Tried on one player (§5) | | |
| W3 | The Pop-up key again; then once more | The bar goes at once and nothing of it stays on the picture; then it shows again, "Français" of "Son" selected. The movie never stops | the key closes the menu that it opened; the button selected first. Tried on one player (§5) | | |
| W4 | "Fermer" (↑ → → OK), then the Pop-up key | The bar goes ("Fermer" may turn white for a moment). **Nothing else changes**: the 440 Hz, no subtitles, the time going on. The key shows the bar again | a button that only closes the menu (`POPUP_OFF`). Tried on one player (§5) | | |
| W5 | **Sound**: "English" (→ OK) | 880 Hz with beeps, **the movie going on from where it is** (the time does not start again from 0:00), still without subtitles. If you still hear 440 Hz, the answer is "nothing" or "the wrong track": W6 says which | a sound track chosen during the movie (`SET_STREAM` with a number, sent by a button of the pop-up menu). Tried on one player (§5) | | |
| W6 | If W5 left the 440 Hz, first change to the 880 Hz with the **Audio** key of the remote. Then sound "Français" (OK) | 440 Hz again, the movie going on. **If W5 failed**: 440 Hz here means that the player obeys the button but takes the first track of the list; still 880 Hz, that it does not obey at all | the same, back to the first track; what W5 alone cannot say. Tried on one player (§5) | | |
| W7 | **Subtitles**: "English" (↓ → → OK), wait for a subtitle; then "Deutsch" (↓ → → → OK), wait for one | "EN #k — due at m:ss", then "DE Nr. k — erwartet um m:ss", each at the time that it says; the sound does not change. **"FR n° k" both times**: the player shows the first track of the list, whatever the button. **No subtitle at all**: it does not obey | a subtitle track chosen during the movie. Tried on one player (§5) | | |
| W8 | With the subtitles of W7 on (if W7 showed none, turn them on with the **Subtitle** key of the remote), sound "English" (→ OK) and wait for a subtitle; then "Aucun" (↓ OK) and wait 10 s | 880 Hz, **and the subtitles still there, in the same language**; then no subtitles any more, the 880 Hz going on | a choice of sound leaves the subtitles as they are (the button asks the player whether they are shown, then says the same); the subtitles turned off during the movie. Tried on one player (§5) | | |
| W9 | **Chapters**: choose the subtitles "Deutsch" (↓ → → → OK), then the chapter "3" (↓ ↓ → → OK); then the chapter "1" (↓ ↓ OK), and the chapter "3" (↓ ↓ → → OK) once more | "CHAPITRE 3 / 4", time ≈ 0:02:00 (to within a second), then "CHAPITRE 1 / 4", ≈ 0:00:00, then the chapter 3 again, without any menu in between. **The bar closes each time**, and it opens again whole, its four chapters there. **The tracks stay**: 880 Hz and "DE Nr. k" (those that you had, if W5 to W8 failed). If it fails, note which: the chapter that does not change, or the bar that stays | a chapter reached within the movie, which is not started again ("link to mark"); then the end of the menu, left to a second button, hidden behind the first. Tried on one player (§5) | | |
| W10 | "Menu principal" (↑ OK) | The main menu, whole, its buttons answering the arrows, and nothing of the bar on it | a jump out of the movie from its pop-up menu. Tried on one player (§5) | | |
| W11 | **What was chosen is kept**: in the main menu, "Lire le film" | The movie from 0:00 with the tracks that W8 and W9 chose: 880 Hz with beeps, and "DE Nr. k" from 0:05, **even if W5 to W9 gave other ones**: the disc keeps what the buttons asked for | the registers in which a button of the pop-up menu keeps its choice, as those of the other menus do, and the copy of the PlayList that lists these two tracks first. Tried on one player (§5) | | |
| W12 | **The same after a choice in the main menu**: "Menu principal" (↑ OK), then "Film en VO sous-titrée" (880 Hz, "EN #k"). Then in the bar: sound "Français" (OK), sound "English" (→ OK); subtitles "Deutsch" (↓ → → → OK), "Français" (↓ → OK), "English" (↓ → → OK), waiting for a subtitle each time; chapter "3" (↓ ↓ → → OK) | Each button still gives what it says: 440 Hz, then 880 Hz; "DE Nr. k", "FR n° k", then "EN #k"; then ≈ 0:02:00, the tracks kept. **880 Hz and "EN #k" whatever the button** would be the first tracks of the list (on this copy they are the English ones), or a player that does not obey: W5 to W8 say which | the disc then plays a copy of the PlayList that lists the English tracks first: its pop-up menu must name each track by its place in that copy. Tried on one player (§5) | | |
| W13 | **The first seconds**: "Menu principal" (↑ OK), then "Lire le film", and press the Pop-up key as soon as the picture of the movie shows. Close the bar with the key again, then ⏭, and the key at once | The bar shows at the first press, both times. The movie starts as fast as "Bonus" does, without a longer black screen: note the seconds if not | the menu is there before the first picture (it is read before the movie, not in it), and after a jump. Tried on one player (§5) | | |
| W14 | **Paused**: close the bar that W13 left, then Pause, then the Pop-up key; try the arrows, "Fermer", then Play | **Note** what the player does: the bar over the still picture, or nothing until Play. Both can be; what matters is that Play goes on with the movie, and that the key works again afterwards | whether a player shows a pop-up menu over a still picture: the sources that were read disagree. Tried on one player (§5) | | |
| W15 | **The end with the bar open**: chapter "4" (↓ ↓ → → → OK), fast forward to about 3:45, then the Pop-up key, and touch nothing until the end | At 4:00 the main menu shows by itself, as in C14, whole, its buttons answering the arrows, and nothing of the bar stays | the end of a movie whose pop-up menu is open. Tried on one player (§5) | | |
| W16 | **The bonus has no pop-up menu**: "Bonus", then the Pop-up key during the bonus | **No bar.** The bonus goes on with its 660 Hz (the player may say that the key does nothing here); a key that is also the Top Menu key brings the main menu instead, as on any disc | a movie without a pop-up menu on a disc that has one: nothing of the menu of the movie played before. Tried on one player (§5) | | |
| W17 | **The keys**: write the name of the key that shows the bar during the movie. If the remote has another menu key (Disc Menu, Title, Top Menu…), press it during the movie, the bar closed, then the bar open | Free text. The other key should bring the main menu (C13), whether the bar is open or not | what each remote calls the Pop-up key: some have a key of its own, others one key for both menus. Tried on one player (§5) | | |
| W18 | Say which player, which firmware and which television you used, and anything odd: a bar that comes late, in two steps or without its colours, a black screen, a sound that cuts, a key that does nothing | free text | what a player does with a pop-up menu that BDStyler makes. Tried on one player (§5) | | |
| W19 | **From the start**: "Lire le film", let the time pass 0:30, then "Depuis le début" (↑ → OK) | The movie starts again at 0:00 ("CHAPITRE 1 / 4"), the tracks kept, and the bar closes | a link to the first mark of the movie, then the end of the menu, by the same relay as a chapter. Not tried on any player yet | | |
| W20 | **Another video from the bar**: during the movie, "Bonus" (↑ ↑ OK), then the Pop-up key during the bonus, then let it end | The bonus plays from its start (660 Hz), with no bar there (W16); at its end the "Chapitres" menu shows (D4) | a jump to another video from the pop-up menu. Not tried on any player yet | | |
<!-- /popup -->

<!-- video-menu -->
### X. Video behind the main menu (discs made with `--video-menu` only)

On these discs a video plays behind the main menu, again and again (since 2.8.0, experimental, **not tried on
a player yet**): a video of 10 s, a white bar crossing the screen once, six color patches with their names and
"Boucle : 00:00:00.000", the time of the video, which returns to zero at each loop. The clip of the menu lasts
about 5 minutes and holds the video 30 times in a row, then the player starts it again. The texts, the banner and
the buttons of the menu stay over the picture. Without `--music` the menu has no sound at all (the video brings
none); with it, the menu has the music of checklist H as well, and the two other menus stay silent. **Note what
you see**, even where it is not what the table expects.

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| X1 | Insert the disc and wait in the main menu for a minute, without touching anything | The picture moves as soon as the menu shows: the white bar crosses smoothly from left to right, the time runs. The title, the buttons and the drawings stay sharp over it, all along. Without `--music`, no sound | a menu clip made of a video, with the menu drawn over every picture; the buttons (IG) over it | | |
| X2 | Watch the bar and the time for three loops (30 s) | At 10 s the time returns to 0:00 and the bar to the left **without a stop, a black or a jerk**: the video plays on | the video looped within the clip | | |
| X3 | ↓ to "Chapitres", then wait in the menu for 6 minutes without touching anything | At about 5:00 the clip starts again: a black of a few seconds may show (note how long), the video starts from 0:00, **"Chapitres" stays selected** and the buttons stay drawn | a moving menu clip played again from its start, the button chosen kept by the player | | |
| X4 | While the picture moves: ↑, ↓, → | The selection moves at once; the picture keeps moving without a break | buttons (IG) over a moving picture | | |
| X5 | Look at the patches (compare with the menu on the computer) | "Rouge", "Vert", "Bleu" are pure colors, "Blanc" is white, "Gris" a neutral grey, "Noir" black; no color cast, and the same after the menu starts again | the colors of the video and of what is drawn over it (BT.709, limited range) | | |
| X6 | "Chapitres", wait 10 s, then "Retour au menu" | The "Chapitres" menu is a still picture; back in the main menu, the video plays from its start | a still menu after a moving one, and back | | |
| X7 | "Lire le film", then Top Menu after 10 s | The movie, nothing of the menu's video; back in the menu, the video from its start | the video stays in its menu | | |
| X8 | Say which player, which firmware and which television you used, and anything odd: a stutter, a freeze, blocks, a black that lasts, buttons that blink or vanish | free text | what a player does with a video behind a menu | | |
<!-- /video-menu -->

### Y. Titles in a row, tracks by language, Resume and a slideshow (made in BDStyler; NOT YET TRIED on any player)

**Not yet tried: no disc with any of these features has been burned or played**, on the LG BD350, on the Panasonic
DP-UB150 or on any other player. The independent judges of `diagnostics/` run the commands of written discs, registers
included, and libbluray has run the Resume button; that says nothing of a set-top player. The disc comes out of
BDStyler like the others: make the project with `--popup` (§1, so that the movie has a pop-up menu), open its
`essai.bdstyler`, change it as below, compile and burn as usual. This section is in no sheet, since the tool does not
build such a disc.

* "Lire le film": **Play titles in a row**, "Film d'essai" then "Bonus".
* "Bonus sans sous-titres": **Resume playback**, as its only action (label "Reprendre").
* "Film en VO sous-titrée": add a slideshow of three photos with a music (**Add a slideshow…**), and let this button
  play it, with no other action (label "Diaporama").
* "Sous-titres FR, puis menu": **Choose subtitles** by the language French; "Film, audio 2 seul": **Choose audio
  track** by the language English. In the **Title** tab of "Film d'essai", move the English subtitle track above the
  French one (English is then no. 1 and French no. 2 on this movie; on the bonus French stays no. 1).

| No. | Do | Expected result | What it tests | OK / KO | Notes |
| --- | --- | --- | --- | --- | --- |
| Y1 | OK on "Lire le film"; ⏭ up to chapter 4 of the movie and let it finish; then let the bonus finish (⏭ to its chapter 2, 2:50) | At 4:00 "TITRE 2 · BONUS" starts by itself; at 3:05 the "Chapitres" menu shows up, as at the end of the bonus on its own (D4) | the list kept in a register: the next title, then the end of the last one (`bdmv/title_sequences.py`). NOT YET TRIED | | |
| Y2 | OK on "Lire le film"; during the movie, Top Menu, "Chapitres" → "Chapitre 4 · 3:00", let it finish | At 4:00 the main menu shows up: the bonus does **not** follow | a button that plays one title ends the list. NOT YET TRIED | | |
| Y3 | "Langues (essais)" → "Sous-titres FR, puis menu", then "Bonus"; Top Menu, then "Lire le film" | The bonus shows its **French** subtitles, not its "at start" English ones; the movie shows its **French** ones, which are no. 2 on it | each movie takes its own track of the language (`bdmv/language_choices.py`). NOT YET TRIED | | |
| Y4 | "Langues (essais)" → "Film, audio 2 seul"; Top Menu, then "Bonus" | The movie in English (880 Hz with beeps); the bonus, which has no English sound, plays its own, 660 Hz | a movie without the language plays its first sound track. NOT YET TRIED | | |
| Y5 | OK on "Lire le film"; at about 1:30, change the sound (Audio key) and the subtitles with the remote and note both; press Top Menu, then OK on "Reprendre" | The movie goes on from about 1:30, with the sound and the subtitles that you noted | the movie suspended by Top Menu, its tracks kept and given back (`bdmv/resume.py`). NOT YET TRIED | | |
| Y6 | As Y5, but before "Reprendre": "Chapitres" → "Retour au menu", then "Langues (essais)" → "Sous-titres coupés, puis menu" | The movie goes on from where it was, with its own sound and subtitles | the menus are reached without leaving the title, which keeps the suspended movie; what is chosen meanwhile is for the movies started later. NOT YET TRIED | | |
| Y7 | Eject and reinsert the disc, OK on "Reprendre"; then "Chapitres" → "Chapitre 4 · 3:00", let it finish, and OK on "Reprendre" on the main menu | Nothing happens either time: the button lights and the menu stays | the register that keeps the button from resuming when nothing is suspended. NOT YET TRIED | | |
| Y8 | OK on "Lire le film"; at about 1:30, Pop-up key, "Menu principal", then OK on "Reprendre" | The movie goes on from about 1:30 | a button of the pop-up menu that opens a menu suspends the movie. NOT YET TRIED | | |
| Y9 | OK on "Diaporama"; watch it, press ⏭ and ⏮, then let it finish | The three photos in order, each for its time, cross-fading, with the music, which fades out at the end; ⏭ and ⏮ go to the next and the previous photo; then what the slideshow's **At the end** says | the video made of the photos, one chapter a photo (`bdmv/slideshow_clip.py`). NOT YET TRIED | | |
| Y10 | C13 and D2 to D2c of the grid, on this disc | As in the grid | on a disc with Resume, the menus are reached in another way (JUMP_OBJECT). NOT YET TRIED | | |
| Y11 | Say which player and which firmware | free text | | | |

## 4. After the trials

* **Everything OK**: first BDStyler disc played by a set-top player — to be recorded here (model, firmware,
  disc) before any promise of compatibility, which will only hold for the players tried.
* **A2 failing with the picture of the menu shown, no button drawn, and OK starting the movie all the
  same**: the palette of the menu — it defined entry 255 on the discs made by releases 0.4.0 to 0.10.0
  (§5); "Diagnose a disc…" and `bdstyler-cli inspect` say so of a disc folder.
* **A2, A3 failing** (menu missing or unstable): first suspect, the timestamps of the IG stream's packets (no
  DTS) — fix considered: write these packets ourselves instead of letting ffmpeg do it (SPIKE §7); **C8 to
  C11** (subtitles): the timestamps of the PG streams (DTS of the decoder model since disc 3) and the length
  of their PES packets (cause of C9 on disc 1, §5).
* **A4** (bands or blocks in the gradient or in the shadow, stepped edges, an uneven outline): open
  `essai.bdstyler` in BDStyler and compare the player with the editor, which draws the menu with the code
  that drew the disc. The same fault in the editor: the drawing of the effects (`core/effects.py`,
  `gui/painting.py`). A clean editor and a faulty player: the encoding of the picture as the video of the
  menu clip, which `bdmvkit` does (a clip of one second whose last picture is held), or the player's own
  scaling of the picture. One player has shown them, the Panasonic DP-UB150 (the discs with a pop-up menu of
  §5): nothing odd was reported, but A4 was not run there.
* **C1** (stutters, freezes): ATS fix (`bdmv/ats.py`).
* **B1 to B4, C13, C14, D1 to D5**: navigation commands (HDMV objects written by `bdmvkit`).
* **E1 to E3**: the registers that keep the tracks chosen, and the commands that each title adds to apply
  them (`bdmv/stream_memory.py`, completing those of `bdmvkit`).
* **A1**: file system (`udfkit`) or burning — burn again with verification before concluding.
* **G1 to G3** (`--copy` disc, in every format): the copied stream, as `bdmv/h264.py` reads it and
  `bdmv/video_copy.py` judges it, or its chapters moved onto key pictures. They passed for 1080p at 23.976 on the
  LG BD350 (§5); the copy stays experimental. A chapter on an I picture that is not an IDR picture (a video
  coded with an open GOP, whose parameter sets may have been repeated by a second copy) has **not been tried on
  any player**: the bonus that the tool makes has IDR pictures only, so no row of this grid covers it yet.
* **G4 to G9** (`--copy FORMAT` disc, one row for each other format, **none tried on a player yet**): a disc that does
  not start, or a bonus that shows no picture, points at what the disc declares (`index.bdmv`, the CLPI and the
  PlayLists say the video format and the rate of the row: 6 and 1 for 1440×1080 at 23.976, 4 and 3 or 4 for 1080i at
  25 or 29.97, 5 and 1, 6 or 7 for 720p at 23.976, 50 or 59.94 — the software check reads them back) before the
  stream, which is the one that the row of `bdmv/copy_rules.py` accepts. **G4**: a picture that is not 16:9 (a movie
  4:3 instead of 16:9) points at the shape of the pixels, 4:3 in the SPS of a 1440×1080 picture, that the player
  does not widen: say which player it is. **G5, G6**: a bar that shakes back and forth is the order of the fields
  (the bonus of this disc is top field first, its SPS and its picture timing say so); a smooth bar on a player that
  deinterlaces everything proves little: say which player it is. **G7 to G9**: as for L1 and L3 (what a 720p disc
  declares, the 720p stream), on a copied clip. Until a row passes on a player, its format stays experimental.
* **H1 to H5** (`--music` disc): the menu clip that `bdmvkit` encodes with its sound, and the object that
  plays it again. **H2**: a black when the clip starts again is the player's own (the clip lasts 5 minutes
  so that it comes rarely); a selection that moves points at the page of the menu, which must name no
  default button, and at its object (`bdmv/kept_selection.py`) — until H2 passes, the music stays
  experimental. **H6, H7**: since release 0.17.1 the audio
  track chosen is kept by the disc and set again when the movie starts, as the subtitles are; a 440 Hz there
  would point at the copies of PlayLists that list it first (`bdmv/stream_memory.py`).
* **J1 to J4** (`--fields` disc): a title that does not start, freezes or shows blocks points at the
  stream (`bdmv/video_chain.py` `coding_args`: x264 `tff=1:pic-struct=1` in place of bdmvkit's
  `fake-interlaced`; the SPS and the picture timing SEI, `bdmv/video_copy.py` reads them back) before the
  playlists, which declare 1080i at 25 for every title of a disc at 25 frames per second. A bar that shakes
  back and forth (**J2**, **J3**) is the field order: the source of this disc is top field first, and the
  title says so (`Title`'s analysis, `media.field_order`). A smooth bar on a player that deinterlaces
  everything proves little: say which player it is. Until J1 to J4 pass on a player, the choice stays
  experimental.
* **K1 to K7** (`--cadence` disc): a disc that does not start, or a title that freezes or shows blocks, points at
  the declaration (`index.bdmv` and the CLPI say 1080i at 25 or 29.97 for every clip of such a disc; the software
  check reads them back) before the streams. The streams are `bdmv/video_chain.py` (the order: `select` for the
  title that drops a picture in two, then the fit at the rate of the source, `format`, `interlace`, and
  `coding_args`'s x264 `tff=1:pic-struct=1` for the fields), what a source at another rate gets is
  `bdmv/rate_conversion.py`, and when fields are built `bdmv/field_coding.py`. **K2**: a pan that judders as much
  as K3's means the player does what it likes with 1080i (it deinterlaces and shows 25 or 30 pictures a
  second whatever the stream says): say which player it is; a bar that shakes back and forth (**K3**, **K5**)
  is the field order. **K6**: the disc has one rate, so a long black between menu and title is not a change of
  the HDMI mode of BDStyler's making — a disc that mixes rates (23.976 films with 25 or 29.97 videos) is not
  offered: nothing says a player changes mode between a menu and a title without a black screen. Until
  K1 to K7 pass on a player, 25 and 29.97 frames per second, the dropping of a picture in two and the fields
  built stay experimental.
* **L1 to L8** (`--video-format 720` disc): a disc that does not start, shows no picture or no menu points at what
  it declares (`index.bdmv`, the CLPI and the PlayLists say 720p at 50, video format 5 and rate code 6 — the
  software check reads them back) before the streams. The streams are `bdmv/disc_720.py` (the x264 arguments, the
  fit to 1280×720 and the clips of the menus, written as the 1080 ones are but at that size), the plane of the
  menus is the IG stream's size (`igs.ig_stream(size=...)`), and when a rate is converted `bdmv/rate_conversion.py`.
  **L2**: a menu that is cut or shifted points at the size of the IG plane and at the conversion of the menu
  (`core/menu_scaling.py`) before the player. **L3**: a bar that judders as at 25 pictures a second means the player
  or the TV shows 25 or 30 pictures a second whatever the stream says: say which one. **L5**, **L6**: the
  subtitles are drawn for 1280×720 (`core/pipeline.py`, `subtitle_style`). **L8** is the one that says what a
  player does with a 720p disc. Until L1 to L8 pass on a player, 720p discs stay experimental.
* **M1 to M7** (`--keep-audio` disc): a track that is not listed, or listed under another name, points at what the
  disc declares (the stream table of the PlayList, the clip information and the PMT say AC-3, AC-3, DTS 0x82 and LPCM
  0x80; the software check reads them back with `bdstyler.diagnostics`, which shares no code with the writing) before
  the streams. **M2** with a tone in the wrong speaker or none at all: the order of the
  channels of the DTS, which BDStyler does not touch — say which speaker plays which tone. **M3**: the same, then the
  header and the order of the channels of the LPCM packets (`bdmv/audio_chain.py`, the software check decodes them
  and finds each tone in its channel); a crackle points at the 24-bit samples. **M4**: a change that leaves the
  player silent for long is the player's decoder. **M5**: the ATS fix of **C1** (`bdmv/ats.py`) with the rate of an
  LPCM track in mind. **M7** is the one that says what a player and an amplifier do with a DTS and with an LPCM 5.1.
  Until M1 to M7 pass on a player, a kept sound stays experimental.
* **N1 to N5** (`--loudness` disc): a jump in loudness between two sounds of the disc points first at the player
  (its downmix of the 5.1 track, its night mode, a volume that its menu and its movie do not share): say which player it
  is and what it is set to (**N5**) before the writing. The software check has read each written sound with `ebur128`
  (`bdmv/loudness.py` holds the level, -23 LUFS, and the rule of the gain, `bdmv/writer_loudness.py` the measure and
  `bdmv/bdmvkit_writer.py: _clip_command` the `volume` filter that applies it, `_looped_music` the file of the menu's
  music): a sound within 1 LU of -23 there and far from it on the player is the player's. A sound that is distorted or
  pumps (**N2**) points at the gain (a boost of more than a few dB on a sound with sharp peaks; a constant gain cannot
  pump, so suspect the player's dynamic range control first). **N4** is the plan: the warning of an AC-3 that is
  encoded again. Until N1 to N5 pass on a player, the setting stays "not tried on a player yet" in every text that
  describes it.
* **O1 to O6** (`--subtitle-look` disc): the pictures of every subtitle track were read back from the clip before burning
  (a box, the thick outline, the margin, the colour and the size: `core/qualification_subtitles.py`), so a failure is the
  player's or the television's before it is the drawing's. **O1** (a subtitle that flashes, shows in part, loses a corner
  of its box, or whose box stays after the text) points first at the **size of the object**: with the box, a subtitle is a
  picture of up to about 1664 × 228 px instead of 1700 × 180, so there is more to decode between two screens (the decoder
  model of `bdmv/pgs.py` gives a whole picture at most 194.4 ms, below the 0.2 s that two screens keep apart) and a longer
  packet; then at the **palette**: the box is entry 9, black at 60 % opacity (`bdmv/pgs.py`, `palette` and `quantize`, both
  unchanged by the box), and a player that does not draw partial opacities would show it opaque (a black band hiding the
  picture) or not at all (say which). The same subtitles without the look passed C8 to C11 on the discs of §5, so a failure
  of O1 alone is the box. **O2** with steps on the diagonals points at the outline (`subtitles.outline_directions`: 16 copies
  up to 4 px, 32 above), which is made of the opaque black that every subtitle already has. **O3**: a subtitle cut off at an
  edge is the television's overscan on a low box (the title safe area, 54 px, is what the numbers keep inside with the fonts
  that BDStyler draws with by default; the box sits at the margin by construction, and this disc does not judge the font:
  a font of your own may need more than the low margin), not the writing; say its setting (**O6**). **O4**: a track of the wrong colour or size points at the plan (`bdmv/plan.py`,
  `SubtitlePlan.color` and `size`) and the loop that writes the tracks (`core/pipeline.py`); track 3 with a box would mean the
  copy was drawn again. **O5**: a box left on the screen is the clearing display set of the track that was playing. Until O1
  to O6 pass on a player, the box stays experimental and every other look setting stays "not tried on a player yet" in every
  text that describes it.
* **P1 to P6** (`--bitmap-subtitles` disc): the pictures of both tracks were read back from the clip before burning
  (their count, their place, their colours, their times and their palettes: `core/qualification_bitmap.py`), so a failure is
  the player's before it is the drawing's. **P1** (a picture that flashes, shows in part, has blocks or stays after its end)
  points first at the **size and the palette of the object**: a converted picture is up to the size of the whole frame (no. 6:
  1.8 million pixels where a line of text is about 0.05 million) and has up to 254 colours instead of the 241 of the text tracks
  of the disc (`bdmv/pgs_bitmap.py`; the decoder model of `bdmv/pgs.py` gives it 194.4 ms at most, which a player may not
  need or may need more of), so compare with C8 to C11 (the text tracks) and with track 3 (a PGS track made by BDStyler's
  text path); a pre-roll that is too short for the player's decoder shows as a flash on no. 6 only. **P2** (a wrong or a
  dull colour, a dark or a coloured edge) points at the palette of the picture (`quantize_bitmap`: the colour of an entry is
  the straight colour, the mean of its pixels weighted by their opacity, converted to BT.709) and at the scaling that ffmpeg
  does in premultiplied colours (`encoders/sub2video.py`), not at the DVD: the cues were made as the dvdsub and dvbsub
  encoders make them. **P3** (a picture that is not where its canvas says, squares that are not at the corners) points at
  the geometry (`bdmv/subtitle_geometry.py`, the canvas stretched over the rectangle where the video lands, here the whole
  picture) and at the canvas that ffmpeg gave the track (720 × 480 for the DVD one, 720 × 576 for the DVB one:
  `encoders/sub2video.py`, `canvas_override`), and a television that overscans may hide the squares. **P4** with **P1** to
  **P3** fine means that only the DVB canvas or its decoding is at fault (a real recording may have a display definition
  that sets another canvas: `docs/advanced-guide/03-subtitles.md`). **P5**: a picture left on the screen is the clearing
  display set of the track that was playing. Until P1 to P6 pass on a player, the conversion stays experimental and "not tried
  on a player yet" in every text that describes it; and it has been tried on tracks that ffmpeg's own encoders made, not on a
  real DVD or a real recording.
* **Q1 to Q7** (`--subtitle-formats` disc): the pictures and the flag of the seven tracks were read back from the clip before
  burning (the count, the colours, the places, the times, the palettes and the flag byte of every object:
  `core/qualification_formats.py`), so a failure is the player's before it is the drawing's. **Q1** (a colour that is wrong or
  missing, a picture that flashes, shows in part, or is not where its place says) points first at the **palette**: a track
  that keeps its styles has up to 254 colours and a palette of its own for each picture (`bdmv/pgs_bitmap.py`, the general
  palette of the picture tracks) where every other text track of the disc has the two-colour one of `bdmv/pgs.py`, and at the
  **picture that covers two places** (no. 5: one object, about 930 px tall, which a player has to decode and clear whole);
  then at the places (`subtitle_layout.py`: the script's picture stretched over the frame of the disc, the margins of the disc
  as a minimum; the file is `film.styled.ass`). **Q2** points at the reading of the WebVTT file (`subtitle_vtt.py`: an unread
  `STYLE` block would give no cue at all, which the software check would have caught). **Q3**: a plain shift of the times of
  the pictures (`subtitle_shift.py`); a cue at its file time means the player ignores the stamps of the stream, which no
  other track of the disc suggests. **Q4** and **Q5**: the flag is `0x40` in the flags byte of the composition object
  (`bdmv/pgs.py: write_pgs(..., forced=True)`), and the same writer without it passed C8 to C11 on the discs of §5, so
  a failure of Q4 alone is the flag; **Q5** is not a failure either way: it says what the player does, and what
  BDStyler's navigation would have to write if a forced track is to be shown by itself (`docs/BLURAY_MENUS.md`, 10.3: today
  the PG number is left at 0, the display flag cleared). **Q6**: a picture left on the screen is the clearing display set of
  the track that was playing. Until Q1 to Q7 pass on a player, the colours, the places and the forced flag stay experimental
  and every other part (the formats, the offset) stays "not tried on a player yet" in every text that describes them.
* **S1 to S8** (`--image-buttons` disc): the pictures of the six buttons in their three states were read back from the clip
  before burning (the count, the flat pictures, the smooth one, the plain boxes, the borders, the corners and the palettes:
  `core/qualification_buttons.py`), so a failure is the player's before it is the drawing's. **S1** (a button blank or
  missing, a wrong colour on the whole page, a flicker) points first at the **palette** shared by the pictures of the page
  (`bdmv/menu_palette.py`: 254 colours, flat areas exact, and above 16,384 distinct colours a choice among buckets of colours),
  as the discs of §5 that showed no button did; a picture that sticks out of a rounded corner points at the cut of the picture
  to the outline (`raster/menus.py`, `raster/canvas.py: clipped`). **S2** (the same picture in the three looks, or the wrong
  one) points at the object that each state of the button names; with **S3** fine, one picture shared by three states is not
  the fault. **S3** (a border under the picture, a border of the wrong width or colour) points at the draw order of the
  renderer (fill, picture, border, label: `raster/menus.py`, `gui/painting.py`). **S4** (the page showing through the gaps)
  points at the fill of the state, which the checks measured opaque. **S5** is not a failure either way: it says how visible
  the bands of a reduced palette are on that player, and whether a picture of that many colours has to be reduced more (the
  bound is in `core/qualification_buttons.py`). **S6** (the sixth button differs from the fifth) means the missing picture was
  not left out. **S7** (a delay, a blank) is the weight of the pictures against the player's graphics memory and speed: nothing
  in the software checks measures it. Until S1 to S8 pass on a player, the pictures of the buttons stay "not tried on a player
  yet" in every text that describes them.
* **T1 to T7** (`--thumbnails` disc): the five frames and the holes of the five buttons were read back from the clips of
  the two menus before burning (the frame of each box against the frame cut from the video, the three pictures of each
  button clear over the box, the borders, the plain boxes and the palettes: `core/qualification_thumbnails.py`), so a failure is
  the player's before it is the drawing's. **T1** (a black or blank box where the frame should be, the page behind the button
  showing round it) points first at the **transparent area**: a player that draws a pixel of alpha 0 as black over a large
  area, or that does not accept so large an object, shows nothing of the frame (the fallback is the plain box: leave
  `Button.thumbnail_title_id` of the button empty). **T2** (a frame whose colours change
  with the state, a frame seen in one state only) points at the hole of the three pictures, which the checks measured
  clear in each; a colour that is only off by a little is the conversion of the menu (a saturated colour moves by up to 25
  levels, 8 measured) and not a fault. **T3** with a frame of the wrong chapter points at the instant (`core/thumbnails.py:
  wanted_thumbnails`, `Button.thumbnail_time_ms`) and not at the player. **T4** (a flicker, a delay) is the weight of the
  pages against the player's graphics memory and speed: nothing in the software checks measures it. **T5** (a gap, a strip of
  another colour between frame and border, a corner that sticks out) points at the box and the hole (`core/thumbnail_area.py:
  frame_box`, `raster/thumbnails.py`: the hole is exactly the box and the border is the button's own). **T6** is the
  buttons' own action, section D. Until T1 to T7 pass on a player, the frames in the buttons stay "not tried on a player yet"
  and **experimental** in every text that describes them.
* **U1 to U7** (`--chapter-menus` disc): the plan of the disc was played with the player of the application and the disc that
  was written was read back and held to what the sheet says (the index, the buttons of each page, their places and
  neighbors, the jump of each button: `core/qualification_chapter_menus.py`), so a failure is the player's before it is the
  generator's. **U1** (a page that does not come up, or a menu that is not the first page) points first at the jump of the
  "Chapitres" button of the main menu, which the tool aims at the first page; **U2** (a button that cannot be reached, a
  selection that does not follow a key) at the neighbors of the buttons of the page, which the checks read back. **U3** and
  **U5** (a jump to the wrong page, a page left on the screen) point at the jump of "Suivant", "Précédent" and "Retour",
  which the checks measured; a page that stays black for a while is the player loading the stream of a menu, not the jump.
  **U4** and **U6** (a chapter button that starts the movie at the wrong chapter) point at the chapter of the button, as
  section D does. Until U1 to U7 pass on a player, the chapter menus of several pages stay "not tried on a player yet" in
  every text that describes them.
* **W1 to W20** (`--popup` disc): the menu was read back in every PlayList of the movie before burning (what carries it, its
  stream, its pictures, what each button runs: `diagnostics/popup.py`, `diagnostics/semantics.py`), so a failure says first
  what the player does with it. **W1, no bar at all**: try every menu key of the remote first (W17). Then the size: of the
  failures reported for the discs of other tools, a menu that does not have the size of the movie's picture is the best known
  cause. Here both are 1920×1080, and 1280×720 with `--video-format 720`: a bar on one of these discs and none on the other
  points there. Then the way in: the sub-path of type 3 and the entry of the stream table that name the clip of the menu, and
  its clip information (`bdmv/popup_clip.py`); then the stream (`bdmv/popup_stream.py`: read before the movie, waiting for the
  key, the times of the decoder model). `bdstyler-cli inspect` on the disc says if one of its files is damaged. **W1, a bar
  without its buttons or buttons without the bar**: only a button can be drawn, so the bar and the names of its lines are cut
  into pieces that are buttons without any key (`parts_around`); wrong colours are the palette, as for A2. **W2**: the arrows
  are those of the menu (`core/standard_popup.py`), and only the player can lose them. **W3**: the player's own work, no command
  of the disc. **W4**: `POPUP_OFF`, which every button that stays in the movie runs. **W5 to W8**, by the answer: *the right
  track*: the player follows the number of a track during a movie, even if it does not when a movie starts (the LG BD350, §5),
  and nothing is to be changed. *The wrong track* (the first of the list: 440 Hz and "FR n° k" after "Lire le film", 880 Hz
  and "EN #k" after "Film en VO sous-titrée"): it obeys the command and ignores the number, as the LG BD350 does in the main
  menu; the way out is the one found there, a copy of the PlayList that lists the chosen track first
  (`bdmv/stream_memory.py`), but it starts the movie again, from a chapter at best.
  *Nothing*: it refuses the command from a pop-up menu; the sound and the subtitles are then left to the keys of the remote on
  this player, or need that same copy. The sound and the subtitles may give different answers. In both cases **W11** should be
  right all the same: a button also keeps its choice in the registers, and the main menu then plays the copy that lists these
  tracks first. **W8 alone**, subtitles that go with the choice of a sound: the button compares the register of the subtitles
  (PSR 2) and runs one `SET_STREAM` out of two (`bdmv/popup.py`, `_streams`), which the player does not do as libbluray does.
  **W9**: a movie that starts again or loses its tracks points at the "link to mark" (`_LINK_MARK`, same file). A set-top player
  leaves the commands of a button at that link, as at the end of the menu (§5): a second button of its group, its *relay*, then
  closes the bar (`Program`, `bdmv/popup_stream.py`); the button has the same commands after the link, for VLC, which runs them.
  *The bar closes and the chapter does not change*, as on the disc of §5: the link is not run. *The chapter changes and the bar
  stays*: neither the relay nor the end of the button is run; the Pop-up key
  closes the bar all the same. *A chapter button that is gone, or does nothing, the second time*: the relay did not put it back.
  **W11** wrong with W5 to W8 right: the registers and the copies of the PlayList (`bdmv/stream_memory.py`). **W12** wrong with W5 to W8
  right: the place of a track in a copy (`_place`). **W13**: a long black screen before the movie is the player reading the
  clip of the menu (about 120 KB); a bar that only comes after some seconds, a player that reads it late. **W14** is not a failure
  either way. **W15, W16**: a bar that stays on the main menu or shows on the bonus is one that the player keeps from the
  PlayList before. **W19, W20**: a link to the first mark and a jump to another movie, by the ways that W9 and W10 try: a failure
  there that W9 and W10 do not have is in what `core/standard_popup.py` asks of these two buttons.
  Until W1 to W20 pass on a player, the chapters included, the pop-up menu stays experimental in every text that
  describes it.
* **I1, I2** (`--interlaced` disc): teeth on the edges of the bar mean that the picture holds two fields
  of different times. The software check on the clip (`idet`) says before burning that it does not, so
  suspect what the player does with the picture (compare with the other titles of the disc, which are
  progressive too) before the encoding (`Title.deinterlace`, `bdmv/video_chain.py`: bwdif runs before the fit
  filter). The source of this disc announces its field order; for a file that does not,
  see [Interlaced videos](advanced-guide/02-video-and-audio.md#interlaced-videos). **I3**: the end action of
  the title.
* **X1 to X8** (`--video-menu` disc): the clip of the main menu was read back before burning (how long it lasts,
  that it moves without a stop where the video loops, that the menu is drawn over it), so a failure says first
  what the player does with it. **X1** (a black or a still picture, or nothing drawn over it): the clip of the
  menu (`bdmv/video_menu.py`); `bdstyler-cli inspect` says if a file of the disc is damaged. **X2** (a stop
  where the video loops): the clip is one stream, not one for each loop, and the software check looked at the
  first join, so note whether every loop or only one stops. **X3** (the selection lost when the clip starts
  again): the same means as for a menu with a music (`bdmv/kept_selection.py`, H2). **X4** (a selection that
  does not move at once, or a picture that stops when a key is pressed): the buttons (IG) over a moving
  picture. **X5** (wrong colors): the BT.709 conversion of the video and of the menu drawn over it
  (`bdmv/video_menu.py`). Until X1 to X8 pass on a player, the video behind a menu stays experimental in every
  text that describes it.
* **Y1 to Y10** (a disc made from a project, as R and V): the judges run the commands of the buttons and of the
  movies, registers included, so a failure says first what the player does with them. **Y1, Y2** (the next title
  does not follow, or follows when it should not): the list kept in register 103 (`bdmv/title_sequences.py`).
  **Y3, Y4** (a wrong track): the registers of the tracks and the copies of PlayLists (`bdmv/language_choices.py`,
  `bdmv/stream_memory.py`). **Y5 to Y8, Y10** (nothing resumes, the movie starts from the beginning, other tracks
  come back, the button acts with nothing to resume, or a menu misbehaves): the movie objects that ask to be
  suspended, the menus reached by JUMP_OBJECT and RESUME (`bdmv/resume.py`). **Y9** (a slideshow that stops or
  stutters): the video that BDStyler makes of the photos (`bdmv/slideshow_clip.py`), then a clip like that of any
  video. Until they pass on a player, these features stay untried, and Resume and slideshows experimental, in
  every text that describes them.

## 5. Results

### Disc 1 — built on 2026-12-02, image `60032098…4a32`

Trials reported on 2026-12-03. Player: an LG BD350 (reported then as "a fairly old Panasonic", corrected
on 2026-12-06; firmware not noted). Disc and burning: not noted.

| Tests | Result |
| --- | --- |
| A1 to A3, B1 to B4 | OK |
| C1 to C8, C10 to C14 | OK |
| **C9** | **KO** — French subtitles up to no. 3 only |
| **D1** | **KO** — **French** subtitles instead of English |
| **D2** | **KO** — "Chapitre 3" and "Chapitre 4": black screen, no playback; "Chapitre 2" plays |
| D3 to F2 | not done yet |

What these OKs establish, **for this player only**: UDF 2.50 file system and startup; IG menus shown and
navigable (neighbors, "activated" state) despite PES without DTS; jumps to a title; smooth playback (fixed
ATS); H.264 High 4.1; copied AC-3 and converted AC-3 5.1; PGS tracks rendered, extracted and copied, shown
on time (C8, C10, C11); chapter marks and entry point map (⏭, ⏮, fast forward); Top Menu key; end of title
to a menu.

#### C9 — cause found, fixed on disc 2

French no. 4 (0:35) is the line too long, split in two: an object of 1,691 × 188 pixels, 72 KiB once
encoded, hence split into two segments. The first one carried 65,535 bytes, the maximum of the *segment's*
length field; but the PES packet that carries it must count 65,546 after its own length field, which is
only 16 bits wide. ffmpeg wrote **0** there — "unbounded length", a value that the MPEG-2 standard reserves
for video. It is the only packet of this kind on the disc (checked on its five clips). A software player can
delimit a packet by the start of the next one: ffmpeg shows this subtitle and the following ones on disc 1
(checked afterwards); the player lost this one and, according to the report, the following ones.

* **Fix**: `bdmv/pgs.py` limits each segment to 0xFFEF bytes of payload — BDSup2Sub's limit, by the same
  calculation (65,535 − 3 bytes of header − 10 of PTS and DTS − 3 of segment header): every PES stays
  bounded.
* **Judge**: `bdmv/pes_check.py`, the tool's check of bounded non-video PES packets;
  `tests/integration/test_pgs_mux.py` pins ffmpeg's behavior (a segment that is too long → length 0).
* **Known limit**: a PGS track **copied** from a video goes through as is. ffmpeg puts each packet of the
  source into a PES, and in Matroska a packet is a whole display set (the case of the German track, which
  plays without trouble in C11): a display set of more than 64 KiB would give the same unbounded packet.
  Fixed in 1.1.1, with the timestamps of such a track (below, "A disc of 1.0.0 on a second player").

#### D1 — hypothesis, to be confirmed

The button (commands written by `bdmvkit`) executes *Set Stream* — audio 2, subtitles 2 shown — **in the
menu**, then starts the movie. libbluray writes these values as they are into its registers: hence the OK of
the software checks. The standard, however, has a request to change tracks validated against the stream
table of the **current** play item; in the menu, that is the menu's, which has neither audio 2 nor
subtitles. The number would be refused and the "displayed" flag applied: the previous track (French) shows
up. This is consistent with what was seen, not proven. To settle it: the sound heard in D1 (440 Hz: refused
for the audio too; 880 Hz: for the subtitles only) and the result of E3.

No fix is possible in BDStyler alone: these commands are those of `bdmvkit` 0.8.0, the pinned version.
Options, to be chosen once the hypothesis is confirmed: set the tracks in the title's object, just before
playback, from a register set by the button (a change in `bdmvkit`); or offer these choices during the
movie, in a pop-up menu. (Since 2.4.0 BDStyler makes such a menu itself, tried on another player and not on this one yet:
`--popup`, section W.)

#### D2 — no cause found in the disc

Checked: the buttons of chapters 2 to 4 execute the same commands except for the mark number ("play list 1
from mark 1, 2 or 3"); the marks fall at 1:00, 2:00 and 3:00 into the movie, on keyframes; the entry point
map is consistent (240 entries read back one by one, each one on the right packet). And the player can read
these marks: ⏭ leads to chapters 3 and 4 (C3, C4, C14).

What remains is the order of the trials. These buttons go through a *Jump Object*, which does not change the
title number: during playback, the player still believes it is in the "Chapitres" menu title. And each
object asks for *resume* if Top Menu is pressed. If chapter 2 was tried first, chapters 3 and 4 were tried
after a Top Menu during such a playback. Trials D2, D2b and D2c of the checklist tell these cases apart:
chapter 3 right after inserting the disc, then after a Top Menu, then the same button twice in a row.

### Disc 2 — built on 2026-12-03 at 10:35, image `5e1702f1…f019`

In `out\qualification-2\`; stamp "fabriqué le 03/12/2026 à 10:35" at the bottom right of the main menu.
Only one substantive change: the splitting of the subtitle segments (C9) — French no. 4 now fits in two
segments of 65,522 and 5,526 bytes, and the new check finds no unbounded packet in the five clips.
Navigation unchanged, byte for byte (`index.bdmv`, `MovieObject.bdmv`, playlists): D1 and D2 should behave
as on disc 1; D2 to D2c can be done on either disc.

To redo on this disc: C8 to C12, then D1 noting the sound heard; D2 to D2c; finally D3 to F2.

#### C9, continued — subtitles as a flash: the timestamps

The fix of disc 2 got no. 4 and the following ones through; their duration remains. Found in the clip: each
display set arrives about 0.67 s before its time — no late delivery — but its segments **all carry the same
PTS** (the display time) and **no DTS**. For a set-top player, everything must then be decoded at the very
moment it has to be displayed. The reference tools (tsMuxeR, BDSup2Sub) follow the Blu-ray decoder model:
decoding starts before display, long enough to clear the graphics plane (64.8 ms at 1920 × 1080 at
256 Mb/s) and to transfer the window; the palette is decoded at that moment, the object is ready after its
decoding (128 Mb/s), the composition is shown at the planned time.

* **Fix (disc 3)**: `bdmv/pgs.py` writes these PTS/DTS, segment by segment, with strictly increasing DTS.
  ffmpeg carries them over as they are into the PES (`tests/integration/test_pgs_mux.py`); the tool checks
  the finished disc ("timestamped according to the decoder model", judge `bdmv/pes_check.py`).
* **This is a hypothesis**: the missing DTS does not explain, on its own, why the defect starts at no. 4 —
  the first large object (1,691 × 188 pixels, 72 KiB, two segments) — nor why it then affects the small
  ones. If disc 3 still shows flashes, the next suspects are the size of the object, its splitting and the
  arrival of its 72 KiB in one go. Hence the question asked in C9: at what times each number appears and
  disappears, and whether nos. 7 and 8 (one line) are affected too.
* **Known limit**: the German track (**copied** PGS) keeps its original timestamps, without DTS; it only
  has small objects and passes C11 on this player. Another player did not show it: fixed in 1.1.1 (below,
  "A disc of 1.0.0 on a second player").

#### D1, continued — a trial to choose the fix

No change expected on disc 2, and no new clue: the sound heard will settle it (440 Hz, audio refused too;
880 Hz, subtitles only). The fix considered — setting the tracks in the title's object, just before
playback — assumes that the player accepts, at that moment, a track that is not the first one. Disc 3 puts
it to the test without changing anything in `bdmvkit`: the **bonus** now has two subtitle tracks and starts
on track **2** (English), which the title's object chooses before playback (trial D3). English in D3: the
approach is right for D1. French: the player refuses at that point too, and another approach will be needed
(a pop-up menu during the movie, for example: BDStyler makes one since 2.4.0, for a use of its own, and whether
this player follows a track number there is the question of W5 to W8).

**Answered on 2026-12-08**: no — the player did not follow a number set by the title's object either (see
"A disc made with 0.16.0" below), and 0.16.1 lists the chosen track first instead
(the audio track too since 0.17.1: trial disc ESSAI_VOIX).

**Since release 0.16.0** (2026-12-07), for the subtitles: a button also writes its choice into a register,
and the title's object sets it again just before playback (now `bdmv/stream_memory.py`, which completes
`bdmvkit` 0.8.0 without changing it) — the first option above, whether or not the player refused the request
made in the menu. D3 still tells whether this player accepts a track set at that point. The discs listed
here were made before.

### Disc 3 — built on 2026-12-03 at 13:51, image `bc2050c9…689e`

In `out\qualification-3\`; stamp "fabriqué le 03/12/2026 à 13:51" at the bottom right of the main menu.
All the software checks pass (24). Two changes:

* **Timestamps of the rendered subtitles** (FR and EN tracks of the movie, tracks of the bonus): each
  composition carries a DTS, decoded 1.7 to 74.7 ms before it is displayed (74.7 ms for FR no. 4); the data
  still arrive about 0.7 s ahead of time. The German track, copied, has not changed.
* **Bonus with two subtitle tracks** (1 French, 2 English), started on track **2**: its object executes
  "Set Stream: subtitles 2, shown" then plays the list — trials D3 and E2 adapted. The menus and the rest
  of the navigation have not changed.

To do on this disc: C8 to C12 (C9 up to 1:20, noting the times at which each number appears and
disappears); D1 noting the sound heard (440 or 880 Hz) **and** the language of the subtitles; D3 (language
shown); D2 to D2c; D4, D5; E1 to E3; F1. And, if possible, the model and firmware of the player.

**Known on discs 1 to 3** (found on 2026-12-04): in C9, "5 bis" does not look bold, nor different from the
other numbers. The rendering asked for semi-bold for plain text; Arial has no semi-bold face, so Windows drew
all the rendered subtitles in Arial Bold. This is not a defect of the player. Fixed since then
(`gui/subtitle_raster.py`): plain text uses the regular face, so on the next disc it will look thinner than on
discs 1 to 3, and only the bold text will be bold.

**First trials, in software** (reported on 2026-12-03): VLC and VideoByte Blu-ray Player play everything
correctly. They already played discs 1 and 2 without fault: they do not reproduce the player's defects and
therefore settle neither C9 nor D1. The trial on the player awaited new BD-R discs; disc 3 was never
burned, and disc 4 took its place.

### Disc 4 — built on 2026-12-06 at 11:23, image `09a3c986…d8ad`

In `out\qualification-4\`; stamp "fabriqué le 06/12/2026 à 11:23" at the bottom right of the main menu. Made
with BDStyler 0.10.0; all the software checks pass (26). It is disc 3 as BDStyler makes it today. Navigation
unchanged, byte for byte (`index.bdmv`, `MovieObject.bdmv`, playlists), same tracks, same timestamps of the
subtitles; what is drawn has changed three times since:

* **plain subtitles use the regular face** of the font (2026-12-04): only "5 bis" is bold in C9, and the
  other numbers look thinner than on discs 1 to 3;
* **the 255 colors of each menu are chosen by BDStyler** (2026-12-04), its flat areas exact: A3 looks at them;
* **no colored edges** (2026-12-05, release 0.6.1): under Windows, ClearType gave the texts of the menus blue
  and orange edges, and the subtitles another mix of outline and letter. Discs 1 to 3 have them.

French no. 4 is still one object in two segments (65,519 and 10,633 bytes): the conditions of C9 hold.

To do on this disc, in place of disc 3: the whole checklist, A1 to F1 — it is the disc a first stable version
would be qualified with —, noting what disc 3 asked for: in C9, the times at which each number appears and
disappears; in D1, the sound heard (440 or 880 Hz) **and** the language of the subtitles; in D3, the language
shown. And the model and firmware of the player.

Two more discs were made for the same player, one for each experimental option; each has the whole
checklist, and its own at the end:

| Disc | Folder | Built | Image | Its own checklist |
| --- | --- | --- | --- | --- |
| Bonus copied without re-encoding (`--copy`) | `out\qualification-copie\` | 2026-12-06 at 11:18, BDStyler 0.10.0, 29 checks passed | `8d1bcfff…be80` | G |
| Music in the main menu (`--music`) | `out\qualification-musique\` | 2026-12-05 at 22:15, BDStyler 0.8.1, 30 checks passed | `1eba2068…907d` | H |

Nothing that writes a disc has changed between 0.8.1 and 0.10.0: the disc with music is the one that 0.10.0
would make.

**A fault of the judge, not of the disc** (2026-12-06): a first image of disc 4 failed one software check,
"damaged anchor at sector 152546". The image was sound: `udfkit` records its anchors at sector 256 and in the
last sector, and the judge of the UDF structures took file data near the end of the image for a third anchor,
because it started with the same two bytes. Fixed in 0.10.0 (`diagnostics/udfcheck.py`); the disc was then
made again, and that second image is the one described here.

#### Trials of 2026-12-06 — the discs are read, no button is drawn

Reported on 2026-12-06 for the three discs that BDStyler burned (§2), on the LG BD350, with a photo of the
main menu — alike on the three discs, but for its stamp:

| Disc | Seen and heard |
| --- | --- |
| Disc 4 | The disc starts and the main menu shows its picture — title, help line, stamp — but **none of its 6 buttons** (A2 KO). OK on the remote starts the movie all the same: "Lire le film", selected at startup, answers without being drawn. |
| Bonus copied without re-encoding | The same menu, without its buttons. |
| Music in the main menu | The same menu, without its buttons; **its music is heard**. |

Nothing else was tried: without its buttons, a menu cannot be run through the checklist as it is written.

What this establishes, **for this player only**: a disc burned by BDStyler is recognized and read (file
system, startup, the clip of a menu, a movie); the composition of a menu is decoded and executed — a button
is selected, and its commands run —; a menu with music plays its music (the first step of H1). And what it
shows: buttons that are there, and not drawn.

#### A2 — cause found: the palette of the menus defined entry 255

The same player drew the buttons of discs 1 and 2 (A2, A3, B1 to B4: OK). Read segment by segment, the IG
stream of each menu of disc 4 has **the composition of disc 2, byte for byte** (page, buttons, neighbors,
commands), the same timestamps, and objects of the same numbers and sizes; the playlists of the menus are
the same files. Two things differ, and only two: the palette, and the pixels of the objects, coded with it.

| | Discs 1 to 3 | Disc 4, "copy", "music" |
| --- | --- | --- |
| The colors are chosen by | `bdmvkit`: bits dropped from every channel until they fit | BDStyler, since release 0.4.0: 255 colors, flat areas exact |
| Palette of the main menu | 228 entries, 0 to 227 | **256 entries, 0 to 255** |
| Entry 255 | not defined | defined, a visible color, used by pixels |
| Fully opaque entries (alpha 255) | none: 251 at most, bits were dropped from the alpha too | 10 |

A palette has 256 entries, and the last one is not for a color: entry 255 is transparent by definition of
the format, and a palette does not define it. libbluray says so of the palettes it hands over ("Entry 0xff
is always transparent", `overlay.h`), its maintainer of the format (entry 255 kept for the transparent
background: libbluray-devel, June 2015), and BDSup2Sub in the comments of its reader. `bdmvkit` keeps
entry 0 for what is transparent and numbers the colors from 1: the 255th takes entry 255. libbluray stores
a palette as it is written, whatever its entries — hence the software checks, which decode these buttons
as they were drawn. What this player does with such a palette is not known: that it drew **no** button,
and not buttons short of one color, suggests that it refuses the whole palette — objects with no color at
all are not seen —, and this is a deduction.

The palettes differ in one more way, the opaque entries of the table, and this is not what the player
refuses: the palettes of the subtitles of discs 1 and 2 hold 16 opaque entries each, and it drew those
subtitles (C8, C10, C11) — with another decoder, but palettes of the same kind. Nothing else sets the
palettes of the menus apart: on every disc, each of their values is in range (Y 16 to 235, Cr and Cb 16 to
240), and their entries are written once each, in order.

* **Fix (release 0.11.0)**: BDStyler chooses 254 colors (`bdmv/menu_palette.py`), which `bdmvkit` writes in
  entries 1 to 254.
* **Judge**: the check of the files of a disc (`diagnostics/semantics.py`) refuses a palette that defines
  entry 255: "Diagnose a disc…" and `bdstyler-cli inspect` report it for any disc folder — three problems
  for disc 4, none for disc 2 —, the qualification tool gives it a line of its sheet, and a test pins what
  `bdmvkit` does with 255 colors.
* **Discs concerned**: every disc made by releases 0.4.0 to 0.10.0 with a menu whose buttons hold 255
  colors or more — antialiased text is enough. They play in software; for a set-top player, they are to
  be compiled again.
* **This is a hypothesis until a player says so**: of what sets the palettes that this player drew apart
  from those it did not, entry 255 is the part that it has not shown it accepts elsewhere, and a rule of
  the format that only the latter broke; but the fixed disc had not been played yet.
* **Borne out on 2026-12-08**: the player draws the buttons of the discs made with the fix that it was given
  that day, the owner's disc made with 0.16.0, whose menu they used, and the trial disc ESSAI_ST (both
  below).
* **The subtitles** are not concerned: the palette of `bdmv/pgs.py` has 241 entries, 0 to 240. A PGS track
  **copied** from a video goes through as it is.

### Disc 5 — built on 2026-12-06 at 20:49, image `7d9f0bf1…adac`

In `out\qualification-5\`; stamp "fabriqué le 06/12/2026 à 20:49" at the bottom right of the main menu. Made
with BDStyler 0.11.0; all the software checks pass (27: the palette of the buttons of each menu has its
line). It is disc 4 with the fix of the palettes, and nothing else:

* navigation unchanged, byte for byte (`index.bdmv`, `MovieObject.bdmv`, the five playlists, the clip
  information of the three menus), and the composition of each menu is still that of disc 2;
* each palette has **255 entries, 0 to 254**, and no pixel uses entry 255; its 10 opaque entries are those
  of disc 4: the trial is about entry 255 alone;
* decoded as a player decodes them, the buttons are those of disc 4 but for 25 to 162 pixels per menu
  (0.02 % at most), off by 3 levels out of 255 at most: the 255th color took the nearest one.

Burned on 2026-12-06, on the last of the five BD-R of these trials (§2); it awaits the player. **A control,
before or after it**: disc 1 or disc 2, if it is still at hand, back in the player (the stamp of disc 2
reads "fabriqué le 03/12/2026 à 10:35"). Its buttons must be drawn, as they were on 2026-12-03. If they are
not, the player has changed, not the discs.

To do on this disc: **A2 and A3 first** — are the 6 buttons drawn, "Lire le film" selected (blue
background, yellow frame)? —, then B1 to B4. If they are, the whole checklist, as it was asked of disc 4:
in C9, the times at which each number appears and disappears; in D1, the sound heard (440 or 880 Hz)
**and** the language of the subtitles; in D3, the language shown; and the firmware of the player. If they
are not, the palette was not the cause, or not the only one: note what the menu shows, and whether moving
the selection (↓, →) makes anything appear.

### Discs A and B — built on 2026-12-07, for BD-RE

Two more discs for the same player, made with BDStyler 0.13.0, each one burned on a BD-RE (§2). No result of
their checklists has been reported yet. On 2026-12-08 the BD-RE of disc A was erased for the trial disc
ESSAI_ST (below); the image of disc A is kept, to be burned again.

| Disc | Folder | Built | Image | What it holds | To check |
| --- | --- | --- | --- | --- | --- |
| A | `out\disque-A-copie-musique\` | 2026-12-07 at 16:27, 34 checks passed | `2e8d5b64…3a3f` | the qualification disc with both experimental options, `--copy` and `--music` | the checklist, with G and H |
| B | `out\disque-B-vitrine\` | 2026-12-07 at 16:32 | `7e271431…1893` | a showcase: an introduction of 8 s, then a home menu of 12 buttons that leads to the menus of the 11 templates, each one in its own coloring, and to a movie of 15 min 30 s at 42.5 Mb/s on average, in one file of 4.9 GB (38 titles, 17 menus, 98 buttons) | below |

Disc B is made by a script of its own, kept with it in its folder (not in the repository). Its image passed
`bdstyler-cli inspect` with no problem, the judges of `bdstyler.diagnostics` (palettes of the buttons up to
entry 254, UDF structures, increasing ATS, bounded PES packets) and libbluray. On the player:

* **V1**: the introduction plays, then the home menu shows its 12 buttons;
* **V2 to V5**: the long movie plays without a stutter or a freeze; the white flash and the beep, every 10 s,
  stay together to the end; each subtitle appears at the time that it announces; the second audio track is
  the 880 Hz one;
* **V6**: chapter 6 of the long movie starts at 12:55 and plays to the end, at 15:30, more than 4 GB into the
  file;
* **V7**: the menu of each template is drawn, its selection well seen (above all "Lecture directe", on white);
* **V8 to V12**: the episodes of the series play one after the other; a bonus comes back to its menu; the
  chapters chosen in the menus of "Concert" and "Sport" start there; the steps of "Voyage" play in a row.

### A disc made with 0.16.0 — the choice of the subtitles is not followed

Reported on 2026-12-08 on the LG BD350, with a disc of ten episodes made with BDStyler 0.16.0 by its owner:
two PG tracks per episode (1 English, 2 French) and a menu "None", "English", "French". **"None" turns the
subtitles off; "English" and "French" both show English.** The same on the test discs. VLC, with
libbluray, shows the track chosen.

The disc holds what was meant, read back: each button runs `SET_STREAM` (track 1 or 2 shown, or off) and
keeps the choice in `GPR[100]`; each title's object sets it again just before `PLAY_PL`; the PlayLists list
PG PIDs `0x1200` (`eng`) and `0x1201` (`fre`), whose streams, decoded, hold English and French.

* **Deduction**: this player applies the "shown" flag of `SET_STREAM` but not its track number, whether set
  in the menu (D1) or by the title's object just before playback (what 0.16.0 added, the question of D3),
  and shows the **first track that the PlayList lists**. Not a language preference of the player: on the
  discs of 2026-12-02 and 03 the first track was French, and French showed; here it is English.
* **Fix (release 0.16.1)**: the title plays a copy of its PlayList that lists the chosen track first, and
  asks for track 1 ([BLURAY_MENUS §10.3](BLURAY_MENUS.md#103-hdmv-navigation-command-12-bytes--insn-4-bytes--dst-4-bytes--src-4-bytes)).
* **Judge**: `diagnostics/semantics.py` now judges the track by its number **and** by the first track
  listed; a disc made by 0.16.0 that chooses a second track fails the latter.
* **Seen to hold on the player** the same day, with the trial disc below.

#### Trial disc ESSAI_ST — built on 2026-12-08

Made by a script of its own (not in the repository): three movies of 45 s, each with two subtitle tracks
that announce themselves, 1 "ENGLISH subtitles (track 1)", 2 "Sous-titres FRANÇAIS (piste 2)", and a menu:

| Button | The title's object | libbluray | This player: expected, and seen |
| --- | --- | --- | --- |
| "Essai A (français)" | as 0.16.0 writes it: the number alone | French | **English**: the control |
| "Essai B (français)" | the fix: a copy listing French first, track 1 | French | French |
| "Essai C (français)" | a copy listing French **only**, track 1 (fallback) | French | French |
| "Essai B en anglais" | B, English chosen | English | English |
| "B sans sous-titres" | B, subtitles off | none | none |

Burned on 2026-12-08 on the BD-RE of disc A (`bdstyler-cli burn --overwrite`, with the owner's agreement;
image `2344b351…94d0`, 10.7 MB): written and read back identical to the image, in 30 s.

**Result, the same day, on the LG BD350: all as in the last column** — the control A shows English, B and C
show French, "B en anglais" English, "B sans sous-titres" nothing, and the buttons of the menu are drawn.
**The fix holds.** Release 0.16.1 keeps variant B, which leaves every language to the subtitle key.

Not reported yet, and worth asking, as the copies keep every track: during B, switch to English with the
player's subtitle key, go back to the menu and choose "Essai B (français)" again — which language then?
Answered with the qualification disc of 1.0.0rc1 (below): the choice of the menu wins.

#### Trial disc ESSAI_AU — built on 2026-12-08: the audio track chosen is not followed either

Made by a script of its own (not in the repository): six movies of 45 s, each with two spoken audio tracks,
French and English, and a menu of six buttons that all choose audio track **2**, then play their movie.

| Button | The title's object | libbluray | This player: seen |
| --- | --- | --- | --- |
| 1 "Français" | as 0.17.0 writes it: the number alone | French | **English**: track 1 |
| 2 "Anglais" | as 0.17.0 writes it | English | **French**: track 1 |
| 3 "Anglais" | track 2 set again just before `PLAY_PL` | English | **French**: track 1 |
| 4 "Français" | a copy listing track 2 first, audio track 1 | French | French |
| 5 "Anglais" | the same | English | English |
| 6 "Anglais" | a copy listing track 2 **only**, audio track 1 | English | English |

Burned on 2026-12-08 on the BD-RE of disc A (`bdstyler-cli burn --overwrite`, with the owner's agreement;
26 MB): written and read back identical to the image, in 32 s.

**Result, the same day, on the LG BD350**, reported as "the left column is reversed": buttons 1 to 3 play
the other language than their name, 4 to 6 the right one.

* **Deduction**: this player ignores the audio track number of `SET_STREAM` too, set in the menu or just
  before playback, and plays the first audio stream that the PlayList lists — the same behavior as for the
  subtitles.
* **Fix (release 0.17.1)**: as for the subtitles (variant 4), the title plays a copy of its PlayList that
  lists the chosen audio track first ([BLURAY_MENUS §10.3](BLURAY_MENUS.md#103-hdmv-navigation-command-12-bytes--insn-4-bytes--dst-4-bytes--src-4-bytes)).
* **Judge**: `diagnostics/semantics.py` judges the audio track by its number **and** by the first track
  listed.
* **Seen to hold on the player** the same day, with the trial disc below.

#### Trial disc ESSAI_VOIX — built on 2026-12-08: the audio fix confirmed

Made by a script of its own (not in the repository) and compiled by the code of release 0.17.1: two movies of
45 s, each with two spoken audio tracks (1 English, 2 French) and two subtitle tracks that announce
themselves (1 English, 2 French); movie 1 goes on to movie 2, which goes back to the menu. The menu has three
columns: voice (French, English, and "Film 2 en français", which chooses French and plays movie 2), subtitles
(French, English, none) and playback (movie 1, movie 2, movie 1 from chapter 2).

| Step | Chosen in the menu | This player: expected, and seen |
| --- | --- | --- |
| 1 | French voice, movie 1 | French voice, no subtitles |
| 2 | nothing: movie 1 ends | movie 2 in French, no subtitles |
| 3 | English voice, French subtitles, movie 1 | English voice, French subtitles |
| 4 | French voice, English subtitles, movie 1 from chapter 2 | from 0:20, French voice, English subtitles |
| 5 | no subtitles, movie 2 | French voice, no subtitles |
| 6 | English voice, then "Film 2 en français" | French voice, no subtitles |

Burned on 2026-12-08 on the BD-RE of disc A (`bdstyler-cli burn --overwrite`, with the owner's agreement;
image `6e83042f…a0d0`, 9.9 MB): written and read back identical to the image, in 32 s.

**Result, the same day, on the LG BD350: all six steps as in the last column.** **The fix holds**: the audio
track chosen is heard, from one title to the next and at a chapter, together with the subtitles chosen.

### Discs of release candidate 1.0.0rc1 — built on 2026-12-08

Two discs of `tools/make_qualification_disc.py`, made with 1.0.0rc1, which writes them as 1.0.0rc2 does: one
with `--music` (stamp "14:23" on the main menu), one with `--copy` ("14:26"). Each passed its software
checks. BDStyler burned them on 2026-12-08 over the two BD-RE of the trials, once disc B had been played
(above): written and read back identical to their images, in about two minutes each.

**Results, the same day, on the LG BD350**:

* **Disc with music**: A1 to A3, B1 to B3, C1 to C14, D1 to D5, E1 to E3 and F1 pass. The three defects of
  discs 1 and 2 no longer show: each subtitle appears at its time and stays 4 s, in italics, at the top,
  on two lines, overlapping, with its accents (C8, C9); "Film en VO sous-titrée" plays audio 2 with the
  English subtitles (D1); each button of "Chapitres" starts its chapter, after an ejection too (D2). Asked
  since ESSAI_ST: the audio and the subtitles changed with the remote during "Film en VO sous-titrée", then
  that button chosen again in the menu — **the choice of the menu wins**. Of checklist H, H1 and H3 to H7
  pass: the music is heard in its menu only, its buttons are drawn, and the tracks chosen hold.
* **H2 fails**: "at the end of each cycle of the music, the main menu turns black for a few seconds and the
  selection is lost".
* **Disc with the copied bonus**: G1 to G3 pass — smooth to its end (3:05), chapter 2 at once at 2:50, fast
  forward and rewind resuming with the sound.

* **Deduction**: the clip of the menu held the music once, 20 s. At its end the object of the menu plays the
  PlayList again: a new playback, for which this player blanks the screen and reads the composition of the
  menu again, whose page named a default button, "Lire le film". A page that names one starts on it
  (libbluray does the same, `_find_selected_button_id`); a page that names none (`0xFFFF`) starts on the
  button of PSR 10, the one chosen last.
* **Fix (release 1.0.0)**: the page of a menu with music names no default button, and the object of the menu
  selects that button once, before it first plays the clip (`bdmv/kept_selection.py`); a music shorter than
  5 minutes is repeated end to end in the clip, which then starts again — with its black — once every 5
  minutes at most. The judges check both (`diagnostics/semantics.py`), and H2 is rewritten for them.
* **Played since by another player**, a Panasonic DP-UB150, where H2 passes (below); **not played again by
  the LG BD350**, the player that showed the defect.

### A disc of 1.0.0 on a second player, a Panasonic DP-UB150 — 2026-12-10

Reported on 2026-12-10 ([issue 28](https://github.com/pprriieeuurr/BDStyler/issues/28)). Player: a
Panasonic DP-UB150EF-K, firmware not noted. Disc: the qualification disc made with BDStyler 1.0.0, `--copy`
and `--music`, burned by BDStyler on a BD-RE and read back identical to its image; `bdstyler-cli inspect`
reports no problem on the image.

**Results: every line of the checklist passes but C11.** The disc starts by itself; the menus, their
navigation and their music work, H2 included (the fix of 1.0.0); the movies play smoothly, with their
chapters, fast forward and rewind, and both audio tracks; the French and English subtitles are shown and the
choices made in the menus applied; the video copied without re-encoding plays well; resume, frame by frame
and the 24p output work too.

**C11 fails: the German subtitles are not shown.** It is the only track that BDStyler did not write itself.
Measured in `BDMV/STREAM/00001.m2ts` of the disc that was burned:

| Track | PID | Origin | PES packets | PGS segments per PES | DTS | On this player |
| --- | --- | --- | --- | --- | --- | --- |
| 1, French | 0x1200 | SRT file, rendered | 206 | 1 | yes, decoder model | works |
| 2, English | 0x1201 | text track of the video, rendered | 195 | 1 | yes, decoder model | works |
| 3, German | 0x1202 | PGS track of the video, **copied** | 49 | 3 or 5 (a whole display set) | **none** | **fails** |

No packet of this clip is unbounded and ffmpeg's decoder shows the three tracks on time: the software checks
saw nothing.

* **Cause, as far as the disc tells**: Matroska keeps a whole display set in one packet, with a single
  time. BDStyler copied the track straight from the video (`-c:s copy`), and ffmpeg puts each packet of its
  source into one PES packet: several segments per PES, and no DTS. It is the known limit of discs 1 and 2
  (above), which the LG BD350 forgives. This trial cannot tell which of the two differences the Panasonic
  refuses.
* **Fix (release 1.1.1)**: a PGS track of a video is no longer copied from it. The writing of the disc
  extracts it into a `.sup` file — one read of the video for all its PGS tracks —, and
  `bdmv/pgs.py` (`rewrite_pgs`) writes it again the way it writes the tracks BDStyler draws: every
  composition, palette and object kept as they are and shown at the same instant, one segment per PES
  packet, the PTS and DTS of the decoder model, an object too long for a bounded packet split below
  0xFFEF bytes (the other known limit), and an empty composition at 0 s if the track starts later (ffmpeg
  would otherwise bring its first subtitle back to 0). A track that BDStyler wrote comes back from this
  byte for byte, and so does the same track once Matroska has held it
  (`tests/bdmv/test_pgs.py`, `tests/integration/test_pgs_mux.py`, which also pins what the straight copy
  gave).
* **Judge**: the tool's check "timestamped per the decoder model" now reads the German track too, and asks
  each of the three tracks for a PES packet per segment.
* **Limit**: compositions that the source places closer to one another than the decoder model allows keep
  their order and their display times; their decoding times then follow one another, one tick apart.
* **Played**: C11 passes on the Panasonic DP-UB150 with a disc of 1.3.0 (2026-12-12, below). The LG BD350,
  which showed the track as it was, has not played the rewritten one.

### A disc of 1.3.0 with its sound kept, on the Panasonic DP-UB150 — 2026-12-12

Reported on 2026-12-12. Player: a Panasonic DP-UB150EF-K, firmware not noted, **its sound going to a
television** (no surround system). Disc: the qualification disc made with BDStyler 1.3.0, `--keep-audio`,
burned by BDStyler on a BD-RE and read back identical to its image (mark "fabriqué le 12/12/2026 à 20:35",
image `65af6545…4a`), every software check passed.

**Results: the checklist passes, as the owner reports it** (sections A to F and M, given to them in French
in a shortened form): "everything works". C11 is among its lines: the German subtitles, a PGS track of the
video written again since 1.1.1, are shown. For M1, the player lists four sound tracks:

| Track | What the player shows | On the disc |
| --- | --- | --- |
| 1 | FRA Dolby Digital 2/0ch | AC-3 2.0 |
| 2 | ENG Dolby Digital 3/2. 1ch | AC-3 5.1 |
| 3 | FRA DTS 3/2. 1ch | DTS 5.1, copied |
| 4 | ENG LPCM 3/2. 1ch 48K | LPCM 5.1, 24 bits, 48 kHz |

What this trial does not say: which speaker plays each of the six tones of tracks 3 and 4 (a television
alone), what an amplifier receives, and anything of DTS-HD (High Resolution, Master Audio), of other LPCM
arrangements, rates or depths, or of another player. Keeping the original sound stays **experimental**.

### Discs with a pop-up menu (`--popup`) — on the Panasonic DP-UB150, 2026-12-23

The movie of these discs has the pop-up menu that BDStyler makes of a title
([issue 13](https://github.com/pprriieeuurr/BDStyler/issues/13)), checklist W. The two players of this document are to try it
(the sheets of the discs below, printed before release 2.4.0, call it checklist S and its rows S1 to S18):

| Player | Date, firmware | Key that shows the bar | The bar (W1 to W4, W13 to W16) | Sound (W5, W6, W8, W12) | Subtitles (W7, W8, W12) | Main menu, choices kept (W10, W11) | Chapters (W9, W12, W15) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Panasonic DP-UB150 | 2026-12-23, not noted | TOP MENU / POP-UP MENU, its only menu key | OK, over a paused picture too (W14) | the right track | the right track | OK | **KO** on 2026-12-23: the bar closes, the chapter does not change. **OK** on 2026-12-25, corrected buttons |
| LG BD350 | not tried yet | | | | | | |

For the sound and for the subtitles, one of the three answers of checklist W: the right track, the wrong one (the first of the
list), or nothing.

**The disc**: made on 2026-12-22 with the pop-up menus of release candidate 2.2.0rc1 (its sheet says 2.1.0rc1, the number of that
version on that day), 1080p at 23.976, burned by BDStyler on a BD-RE and read back identical to its image (mark "fabriqué le
22/12/2026 à 18:57", image `bdb13e79…5701`), every software check passed. Its main menu holds the star and the outlined word
of A4, which nobody was asked to look at.

**A second disc** was made on 2026-12-23 with the corrected chapter buttons (below; mark "fabriqué le 23/12/2026 à
20:13", image `f3c7b6b4…aa50`, 481 checks without a fault), burned and read back the same way. On 2026-12-25 the Panasonic
passed W9, W12 (its chapter), W15 and W18 with it, without a remark.
Both discs were made before the pop-up menu was put together with release 2.3.0: no disc made from the code of release
2.4.0 has been played yet.

What these OKs establish, **for this player only**: a menu preloaded from a clip of its own, without a video or an EP map, that a
sub-path of type 3 names, is shown at once by the key, over the movie, which goes on, from its first seconds and after a jump
(W1, W13); it stays there without a time-out and closes with the key (W1, W3); the pictures around the buttons, and the arrows (W1,
W2); a `SET_STREAM` is followed **during the movie**, by the place of the track in the PlayList that plays, a copy included (W5 to
W8, W12); the commands after it are run, the end of the menu last; the choice is kept for the next time that the movie starts (W11);
a jump out of the movie closes the menu, and so does the end of the movie (W10, W15); the key shows the main menu during a movie
that has no pop-up menu (W16).

What is expected of the LG BD350 is **not known**: it follows no track number in the menus of the disc, nor just before a
movie (trial discs ESSAI_ST and ESSAI_AU, above), and no trial has sent it one during a movie.

#### W9 — cause found and corrected

On that disc, the button of a chapter ran `POPUP_OFF`, then `LINK_MK`. The player ran the first and left the button there: the bar
closed, and the movie stayed in its chapter. That order was BDStyler's own guess, and nothing had contradicted it: libbluray, hence
VLC, runs both commands, and the judge of `diagnostics/`, which followed libbluray, found the disc right.

What a player does is written in the guide of the authoring program of the studios (Scenarist BD User Guide, 2009, appendix C):
**a link to a mark or to a PlayItem, a change of page and the end of the pop-up menu each end the commands of a button**; what
follows is not run. The other order would not do either: the chapter would change, and the bar stay on the screen.

* **Fix**: the way of that guide (appendix E), which a patent application of Sony also describes (US 2008/0134097, figures 28 to
  31). The group of the button holds a second one, its *relay*, in the same place, with the same pictures, out of reach of the keys,
  which runs by itself when it is selected. The button enables its relay — this selects it, and does not end the commands —, then
  links to the mark. The relay enables the button again, for the next time that the menu opens, then closes the menu
  (`bdmv/popup.py`, `Program` in `bdmv/popup_stream.py`; [BLURAY_MENUS.md](BLURAY_MENUS.md) §10.4).
* **In VLC**, the relay alone left the bar on the screen in one case, which the first order did not: a key or the mouse that
  selects another button right after OK, before the movie has jumped (easy while it is paused). The button therefore has the two
  commands of its relay after its own link too, which VLC runs. That a set-top player does not come to them is what the guide
  says, and what this one did after the end of the menu; nobody has seen it after a link.
* **Judge**: `diagnostics/semantics.py` leaves the commands of a button where a set-top player does, and runs its relay; then it
  goes on as VLC does, without the relay, and wants the same end. `diagnostics/popup.py` checks that the relay is hidden behind its
  button and does its part. They now refuse the disc above, for the buttons of its four chapters in each of its six PlayLists, and
  for nothing else.
* **Played since**, on 2026-12-25, by the same player (the second disc, above): each button of a chapter goes there and the bar
  closes by itself. Which of the two buttons closed it cannot be seen. VLC, which did the same before the fix, cannot tell.
