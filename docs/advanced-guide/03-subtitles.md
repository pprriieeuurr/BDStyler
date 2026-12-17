# 3. Subtitles

## What can go on the disc

A Blu-ray shows subtitles as pictures: the **PGS** format (Presentation Graphics). BDStyler makes them
from four kinds of sources:

| Source | In the project | On the disc |
|---|---|---|
| an **SRT file**, added with **Add SRT…** | `path` | drawn by BDStyler, written as PGS |
| a **text track** of the video: SubRip, ASS/SSA, WebVTT, `mov_text` (MP4), plain text | `stream_index` | extracted as SRT by ffmpeg, then drawn and written as PGS |
| a **PGS track** of the video (from a Blu-ray copy) | `stream_index` | its pictures kept as they are, if the video is 1920 × 1080; extracted by ffmpeg, then written again by BDStyler |
| a **picture track** of the video from a DVD (VobSub, `dvd_subtitle`) or a TV recording (`dvb_subtitle`) | `stream_index` | decoded by ffmpeg, scaled onto the picture of the video, then written as PGS with palettes of its own (**experimental**, since 1.5.0: [below](#picture-subtitles-dvd-dvb)) |

A PGS track of the video keeps its pictures, their colors, their places and their times: BDStyler draws
nothing. But it does not go onto the disc as the video holds it. A Matroska file keeps each subtitle — its
composition, its palette, its picture — in one packet, with a single time; copied as such (what BDStyler did
up to 1.1.0), the disc gets that whole packet at once, with no time at which to decode it, and a Panasonic
DP-UB150 showed nothing of such a track, where an LG BD350 showed it
([Compatibility and limits](10-compatibility-and-limits.md)). Since 1.1.1, BDStyler extracts the track
before the clip is made (one more read of the video, for all its PGS tracks at once) and writes it the way
it writes the tracks it draws: one segment per packet, each with the time at which a player must decode it
and the time at which its effect shows, and a picture too large for one packet split in several.

What cannot go on the disc is listed in the **Title** pane as **ignored**, with a tip that says why: the
XSUB picture subtitles of DivX files and the other picture formats (closed captions, teletext), PGS tracks
made for another picture size (BDStyler does not scale them: a text version of them can be drawn for the
picture of the disc), and subtitle files in another format than SRT (convert an `.ass` or `.vtt` file to
SRT first, for instance with `ffmpeg -i film.ass film.srt`).

A title holds **32 subtitle tracks** at most. Their number on the disc is their row in the **On disc**
column; their language is the three-letter code of the **Language** column.

## How they are chosen when a video is added

* the burnable tracks of the video are ticked, the others listed and unticked;
* a track that the file marks as **forced** (the lines in a foreign language that everybody must read) is
  shown **At start**;
* the language of an SRT file is guessed from the end of its name: `film.fr.srt`, `film.fre.srt`,
  `film.French.srt` and `film_FRA.srt` are all French. What may follow the language is passed over
  (`film.en.forced.srt`, `film.en.sdh.srt`), and so is the region of a tag (`film.pt-BR.srt` is
  Portuguese); a word of the title is not a language (`La.Vie.en.Rose.srt` has none). The codes are
  brought to their bibliographic form, the one that discs use: `fra` becomes `fre`, `deu` becomes `ger`.

**At start** shows a track as soon as the title starts. A button can choose another track, or none, and
the disc then remembers that choice for the following titles
([How a disc is built](01-how-a-disc-is-built.md#commands)).

## How an SRT file is read

The reading is tolerant: blocks without an empty line between them, missing numbers, one-digit hours, a
dot instead of a comma, microseconds. The text may be in UTF-8, UTF-16 or Windows-1252. What cannot be
used is counted and left out, without stopping the compilation: a timing that cannot be read or that ends
before it starts, an empty text, or a text made only of characters that draw nothing.

* **Kept**: italic, bold and underline, written `<i>`, `<b>`, `<u>` or `{\i1}`, `{\b1}`, `{\u1}`; and the
  position `{\anN}`, numbered like the keys of a numeric keypad: 1 to 3 at the bottom, 4 to 6 in the middle,
  7 to 9 at the top, from left to right (2, bottom center, is the usual place).
* **Removed, their text kept**: colors (`<font color=…>`) and every other tag.
* **Overlaps**: a Blu-ray shows one subtitle picture at a time. When two subtitles overlap, BDStyler
  makes successive *screens* that show both texts together during the overlap, the most recent one above,
  as libass does.
* **Very short screens**: a screen of less than 0.2 seconds is dropped, too short to be read and for a
  player to decode it; the previous one stays until the next one.
* What goes beyond the end of the video is cut.

## How the text is drawn

The look is chosen for the whole disc, in the **Compile disc** dialog (`subtitle_size` and
`subtitle_color` in the project file), and a track can have a color and a size of its own
([below](#a-look-for-one-track)):

| Setting | Height of the letters (1080-line picture) |
|---|---|
| **Small** (`small`) | 43 pixels, 4 % of the picture |
| **Normal** (`normal`) | 54 pixels, 5 % |
| **Large** (`large`) | 65 pixels, 6 % |

* **Color**: **White** (`#FFFFFF`) or **Yellow** (`#FFE600`), always with a **black outline** one
  eighteenth of the height of the letters (3 pixels at the normal size).
* **Font**: by default the first one installed among Arial, Helvetica, Liberation Sans, DejaVu Sans and
  Segoe UI; plain text in its regular face, `<b>` in its bold face. The **Font** list of the **Subtitles**
  group (`subtitle_font` in the project file, the name of a family) offers the families of the computer
  that runs BDStyler: the one chosen is tried first, and those above after it. A family that the
  computer lacks (a project made on another one) is **kept** in the project, shown in the list as
  missing, and **announced as a warning** by the Compile dialog, by `validate` and by `compile` (the
  command line has no option for it: the project file carries the font); the subtitles are then drawn
  with the usual font, exactly as a disc with no font chosen. On Android: Liberation Sans, whatever the
  project says; the phone keeps the family, saves it, and reports it as missing in its own checks, but
  does not let you change it. A font is a pixel change inside the pictures that the disc already has
  and has never been tried on a player; it makes a project depend on the computer it was made on.
* **Place**: inside the title-safe area of the picture: 72 pixels from the bottom and from the top, 96
  from the sides (the **Margin** of the **Subtitles** group of the Compile dialog makes it 60 or 120
  pixels from the bottom and from the top; on a 720 disc, 40, 48 or 80). The three margins keep the
  worst case, accents on the first line and descenders on the last, inside the safe area **with the
  fonts that BDStyler draws with by default** (Liberation Sans, DejaVu Sans); a font of your own with
  taller accents or longer descenders may leave it at the lowest margin (measured with FreeSans:
  47 to 52 pixels from the top edge of a subtitle placed at the top, against 54), so the normal or the
  high margin is the one to take with it. A line too long for that width is
  split between two words. Lines follow one another at 1.08 times the height of the letters.
* **Scripts read from the right** (Arabic, Hebrew): the words of a line are placed in the order in which
  they are read, from the right, and the Latin words and the numbers among them from the left (the
  Unicode bidirectional algorithm, word by word); up to 1.2.0 they were in the reverse order. The Android
  application does not draw these scripts: it refuses such a subtitle and says so.
* The outline is the text drawn in black, shifted in sixteen directions (thirty-two when the outline is
  wider than 4 pixels, as the thick outline of every size of a 1080 disc is), then the text on top: the
  usual technique for subtitles, and fast (a movie with 1,500 subtitles is drawn in a few seconds). Its
  width is the **Outline** of the same group: 1/36, 1/18 (the outline of every earlier disc) or 1/10 of the
  height of the letters. Neither the outline nor the margin has been tried on a player.
* **The box behind the text (EXPERIMENTAL)**: the **Box behind the text** check box of the same group draws
  a black box behind each line, first, under the outline and the text. It is 60 % opaque (153 of 255, which
  is exactly the opacity of the ninth of the fifteen levels of the palette: the box has a palette entry of
  its own and is not rounded to another one) and each line is larger than its text by 30 % of the height
  of the letters on every side (13, 16 and 20 pixels on a 1080 disc, 9, 11 and 13 on a 720 one). Two
  lines that touch are drawn as the **union** of their rectangles, a staircase for a centered text: a
  translucent box laid twice would be darker where they meet. The box grows outward from the text, so the
  **Margin** is the distance to the box, and the text moves up by the padding (the box edge is at 60, 72 or
  120 pixels from the bottom, and the whole box stays inside the title safe area); the text area is
  narrower by twice the padding (1696 pixels instead of 1728 at the usual size of a 1080 disc), so a
  line that was just two rows may need a third. The picture of each
  subtitle is bigger (a two-line sample goes from about 64,000 to 98,000 pixels) and the stream a little
  larger (about 6 %: the box is long runs of one entry). The model of the decoder is not changed: for any
  picture inside the frame, the time to decode and transfer it is at most 194.4 ms, less than the 0.2
  seconds kept between two screens, so a box cannot make a screen start before the one that precedes it is
  cleared. **A box has never been played on a player** (a bigger object, and a partial opacity of the
  palette): the plan warns about it, and the [qualification sheet](../QUALIFICATION.md) asks for it (checklist O of the discs made with `--subtitle-look low` and `--subtitle-look high`, a box, the thick outline, a margin of 60 or 120 pixels and a yellow, larger second track; software reads the pictures of the written streams back, no player has been tried).
* The antialiasing is in gray on every system, never ClearType: the colors come from the palette of the
  stream ([below](#the-pgs-stream)).

### A look for one track

Since 1.5.0 a subtitle track can have a **color** and a **size** of its own, in the project file the
`color` and `size` of the [subtitle track](../reference/project-file.md#subtitle-track) (`null`, the
default, is the disc's; schema 6, optional). In the title panel they are the **Color** and **Size** lists
under the table of the subtitle tracks, for the track selected, whose first entry is **Like the disc**; on
Android, **Letter color** and **Letter size** under each track.

* The plan carries them in each subtitle track (`SubtitlePlan.color` and `size`), and the compilation
  draws each track with its own style: a track with a size of its own has the outline, the box padding and
  the margins of **that** size, as a disc of that size would, and the stream it writes (the `.sup` of the
  track) has its own palette, so two tracks of one disc can be white and yellow.
* Only the tracks **drawn from a text** have a look of their own. A PGS track copied from a video keeps
  the pictures it has, and so does a picture track converted from a DVD or a TV recording
  ([below](#picture-subtitles-dvd-dvb)); the plan drops what such a track asked for and says so (*subtitle
  track n is a PGS track copied as it is: it keeps its own look…*, or *…is an image track (DVD or DVB)
  converted to PGS with its own colors…*, `title.subtitle_look_ignored`); the title panel shows its
  lists disabled with the same sentence.
* The outline, the margin, the box and the font stay the disc's. The preview of the Compile dialog shows
  the disc's look, not that of a track.
* The look follows the track: it is kept when the track is moved, unchecked and checked again, or when the
  video is analyzed again, and an SRT file keeps it when the video is replaced; a track that comes from a
  new video starts with the disc's look. A template keeps no track, so no look of a track.
* Not tried on a player yet, like the rest of the look.

## Picture subtitles (DVD, DVB)

Since 1.5.0 BDStyler **converts** the picture subtitles of a DVD (VobSub: `S_VOBSUB` in a Matroska file,
the subtitle stream of a `.vob`) and of a TV recording (DVB subtitles, in Matroska or in an MPEG
transport stream) to PGS when it compiles the disc. The track is ticked like the others and the **On
disc** column says *3 · converted*; there is nothing to choose, the track is converted because it is
ticked. XSUB (DivX), closed captions and teletext are not converted: the table says **ignored**.

**EXPERIMENTAL.** No player has played what this writes: pictures scaled up from 480 or 576 lines, with
up to 254 colors each, and big objects are new on a disc of BDStyler. And the conversion was tried on
streams that **ffmpeg's own `dvdsub` and `dvbsub` encoders made** from cues of this repository, **not on
real DVD rips or broadcasts**, which may differ (the list is [below](#what-was-tried-and-what-may-differ)).
The plan says so for each title that has such a track (`title.subtitle_converted_experimental`), the
check of the track says *converted to PGS when compiling (experimental, never tried on a player)*, and the
qualification disc `--bitmap-subtitles` ([QUALIFICATION.md](../QUALIFICATION.md), sheet P) exists to try
it. No compatibility is claimed.

### How it is read

For each **title** that has picture tracks (the reading is per title, not per file: two titles of one file
may take different sounds and be copied or encoded):

1. **one `ffprobe` call** reads what the source says of how its picture and its subtitles fit together:
   the size of the picture and the shape of its pixels, the size of the subtitle canvas, and where the
   clock of the file starts for the picture and for the sounds that the clip takes;
2. **one run of ffmpeg** decodes *all* the picture tracks of the title together (one more read of the
   source: with a large film this is the part that takes minutes, the disk being the limit) and writes
   one PNG file for each change of what a track shows, in a folder of the compilation per track (the file
   name is its time, in sixteenths of a millisecond: the pictures that the decoder makes at one moment,
   which it does for a subtitle with no stop command, keep a name each and their order; about 25 kB a file
   at most, read one at a time and removed as they are read; a cancelled compilation removes them all);
3. BDStyler reads them in order of time, finds the **displays** and their times, cuts out the part of
   each picture that is visible, gives it a palette, and writes the track's `.sup` stream with the
   segments and the time stamps of the decoder model, like the tracks it draws itself
   ([below](#the-pgs-stream)).

Only ffmpeg's decoders and filters, and a PNG reader of the standard library, are involved: no new
dependency. The phone does the same with its own ffmpeg, which needs the `dvdsub` and `dvbsub` decoders,
the filters `format`, `premultiply`, `unpremultiply`, `scale`, `pad`, `settb` and `setpts`, the `png` encoder
and the `image2` muxer (the build of the application has them), and an ffmpeg of version 5.1 or newer on a
computer (a readable message says so otherwise).

### Where the picture lands

A subtitle of a DVD is drawn on a canvas (720 × 480 or 720 × 576, or the size the stream declares) and the
player **stretches that canvas over the picture of the video**, whatever the shape of its pixels. The disc
gets a PGS stream on a frame of 1920 × 1080 (1280 × 720 on a 720 disc), so BDStyler stretches the canvas
over the **rectangle that the video picture takes on that frame** and leaves the rest of the frame
transparent. That rectangle is computed as the video goes through the same steps to the disc: a picture
whose pixels are not square (a 16:9 DVD of 720 × 480) becomes the shape it is shown in, then it is fitted
inside the frame without changing its shape and centered. So:

* a 16:9 DVD, a 1920 × 1080 file: the whole frame;
* a **4:3** DVD (720 × 480 pixels 8:9 wide, or 720 × 576 pixels 16:15 wide): the 1440 × 1080 picture in
  the middle of the frame (`x` from 240 to 1680), the subtitle stretched over *it*, with a black bar of
  240 pixels at each side where the subtitle never goes;
* a letterboxed film (a 1920 × 800 file): the 800 lines in the middle, the subtitle over them (the canvas
  of the DVD convention is the picture, not the black bars);
* a video that the disc **copies** without re-encoding: the whole frame, as the player stretches the
  stream over it.

The frame is the disc's, never a fixed size. A mark of a subtitle lands where the same mark of the video
lands: to the pixel for the sizes that the tests compare through the real video chain (ten usual shapes
of picture, from the DVD to the scope film, and four more, on 1080 and 720 discs). The rule is computed,
not measured, so for an odd size or an extreme ratio ffmpeg's scaler may round a pixel or two otherwise,
which makes no difference for a subtitle. The canvas is scaled by ffmpeg's `scale` filter (bicubic), in
premultiplied colors and brought back, so that the edge of a colored letter is not darkened.

### Colors and objects

A VobSub has four colors and four opacities. Scaled up, its pictures have about 800 to 900 distinct
values (the edges are smooth). BDStyler **keeps the opacity levels of the edges** and gives each display
**a palette of its own**: the picture is cropped to the pixels that are visible (opacity of 8 or more of
255, at least 8 × 8 pixels), and when it has more than **254** distinct values they are reduced by a
deterministic **median cut** (the same picture always gives the same bytes), in premultiplied space so that
the color noise of a nearly transparent pixel weighs nothing; the entries are converted to BT.709 YCbCr,
studio range, like the rest of the disc. Entry 0 is transparent and entry 255 is never written (some
decoders keep it). A VobSub of white letters on black gives something like 50 dB against the source over
grey; a picture with large smooth areas of many colors (a full-frame subpicture, rare) can look posterized
with 254 entries. Only **one object** per display is written: the several regions of a DVB page are put
together by ffmpeg, and BDStyler writes the one picture they make.

### Time

The start of each display is when the stream shows it, and its end is when the stream clears it. What is
done with what the stream says, in order:

* the times are put on the **clock of the clip**: the earliest start of the picture and of the sounds that
  the clip takes is 0, less the delay of the encoder of a sound (an AAC or AC-3 track of a file starts 21 or
  5 ms before 0 and the decoder drops that delay, so it is not a lead of the sound) (a VOB whose picture
  starts at 0.533 s and whose first subtitle comes a second after it has its first subtitle at 1.0 s, not
  1.533 or 0). Not corrected: a source whose times jump,
  as the cells of a VOB put end to end do;
* a picture like the one that is up is a repeat (ffmpeg repeats the canvas before a change); a picture of
  nothing visible ends the display; of several pictures at one moment, the last is what is shown from
  then on;
* **a subpicture that no stop command ends** (a VobSub with no stop command at all, or one that stops
  after no time, as some authoring tools write them) is shown by the decoder for no time: its picture and
  the empty one that takes it away come at the same moment. That empty picture is no end: the display has
  none, and lasts until the next one, or **10 seconds** at most;
* **an end more than 20 seconds after the start is not believed**: the decoder of a VobSub whose stop
  command says 0xFFFF (what ffmpeg's own encoder writes for a cue it is not told the length of) ends it
  745.6 seconds later, a DVB one at its 30-second page time-out, so such a display lasts until the next
  one, or **10 seconds** at most; and a display never goes past the end of the video. A subtitle that a
  stream really keeps for more than 20 seconds (a held caption, lyrics) is shortened that way too, and
  the log says how many were (*2 over 20 s shortened*);
* a screen shorter than **0.2 seconds** is dropped (a decoder needs about five frames between two
  compositions, and the clearing of the one before is one), as it is for text; two touching screens that
  show the same picture are **merged**; a screen that starts after the end of the video is cut.

None of this is a plan warning (the plan is made before the stream is read): the **log** of the
compilation says what was done for each track, *Subtitles of title 1, track 2 (fre): 1482 screens, 3
merged, 1 dropped*, and the **report** carries a warning only when screens were lost (*1 screen could not
be burned (1 under 0.2 s)*). A track with no picture still gets a valid, empty stream.

### Size and time of the conversion

Measured with ffmpeg 6.1.1 on one core of the development machine, on a stream of **1500 subtitles over
89 minutes** (a source made of subtitles only, 720 × 480 scaled to 1920 × 1080): 128 seconds (ffmpeg 51,
BDStyler 78, about 85 ms a subtitle), 210 MB of memory at the most, and a stream of **46.35 MB**, which is
**31 kB a subtitle or 69 kbit/s**. The size bound of the disc keeps **256 kbit/s** for each subtitle
track, so a converted track uses a quarter of it, and a film with about 5,500 such subtitles in 90 minutes
would reach it (a text track of the same film takes about 24 kB a subtitle). A real film adds the
**sequential read of its whole source**, which depends on the disk and the size of the file (minutes for a
large rip); a phone is slower than a computer.

### What was tried, and what may differ

* **Tried**: streams made by ffmpeg's own `dvdsub` and `dvbsub` encoders from cues drawn by BDStyler, in
  Matroska, in a VOB and in an MPEG transport stream, decoded by ffmpeg 6.1.1 (the CI's); the same
  frames, names and pixels from an ffmpeg 9.0.3 (the one of the Android build) built with only the
  components named above; the written streams read back by `bdmvkit.pgs.decode` and by ffmpeg's own PGS
  decoder (position, colors, times, the palette of each display); a VobSub written byte by byte, with
  subpictures that have **no stop command** or a stop after no time (the encoder of ffmpeg always writes
  one); a disc compiled in draft whose picture tracks show at their times and nowhere else.
* **Not tried**: any player, real DVD rips (`VIDEO_TS` of a disc, with its own timestamps and cells), real
  TV recordings, and in them: **forced subpictures** (they are converted like the others; the *forced*
  flag is not carried over), **several DVB regions** or pages that overlap, **display definition
  segments** (the HD canvas of a DVB stream is not read: ffmpeg's own rule applies, and a canvas smaller
  than the one the stream was made for moves or clips the picture without a word), **subpictures with
  no end** that a real authoring tool made (only ones written by hand were read), a VOB **without its
  palette** (a `.vob` file has none: ffmpeg draws it in grey levels), a Matroska file whose video was
  **cropped** but whose subtitle kept the 720 × 480 canvas (it is stretched over the cropped picture, the
  DVD convention), and **jumps in the timestamps**.

## The PGS stream

BDStyler writes its PGS streams itself, independently of `bdmvkit`'s own writer (which the tests use as
a judge, with the decoder of ffmpeg):

* **one screen = one epoch**: a screen starts with a composition that defines its window, its palette and
  its picture, and ends with an empty composition that clears the window — unless the next screen starts
  less than 0.2 seconds later, which then replaces it at once, without a flicker;
* **palette**: 16 blends between the outline and the text color, times 15 opacities, plus transparent: 241
  entries out of 256, in BT.709 YCbCr, studio range (the black of the box, when there is one, is entry 9:
  the outline color at the ninth opacity, 153 of 255);
* **picture**: cut down to its visible pixels, at least 8 × 8 pixels (the minimum of some decoders), and
  split into segments short enough for each one to fit in a bounded PES packet;
* **time stamps** that follow the decoder model of a Blu-ray player, like tsMuxeR and BDSup2Sub do: each
  segment carries the moment it must be decoded (DTS) and the moment its effect must be ready (PTS). A
  screen is decoded early enough to clear the plane (64.8 ms for 1920 × 1080 at 256 Mbit/s) and to
  decode its picture (at 128 Mbit/s);
* an empty composition at 0:00 opens every stream, so that ffmpeg does not move the first subtitle back
  to the start; the "frame rate" field of the compositions is `0x10`, the value that the usual tools write.

These details come from the trials on a set-top player ([QUALIFICATION.md](../QUALIFICATION.md), C9).
The LG BD350 refused a subtitle packet that did not give its length — ffmpeg writes such packets for a
segment of more than 64 KiB — and the subtitles that followed it. On an early disc without decoding
times, it showed the French subtitles only as a flash from the fourth one on, presumably for that reason.
BDStyler's segments are short enough for every packet to give its length, and a judge checks both points
on the qualification discs and in the tests.

## Checking subtitles

* The [simulation](../user-guide/en/08-trying-the-disc.md) shows which track a movie starts with, after
  each button; the diagnosis checks the same on the finished disc, by the number asked for and by the
  first track listed ([Checks and diagnosis](08-checks-and-diagnosis.md)).
* VLC and other software players show PGS subtitles: a quick way to check their timing and their look on a
  disc folder or an ISO image.

Next: [Menus in depth](04-menus-in-depth.md).
