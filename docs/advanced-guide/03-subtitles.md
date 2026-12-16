# 3. Subtitles

## What can go on the disc

A Blu-ray shows subtitles as pictures: the **PGS** format (Presentation Graphics). BDStyler makes them
from three kinds of sources:

| Source | In the project | On the disc |
|---|---|---|
| an **SRT file**, added with **Add SRT…** | `path` | drawn by BDStyler, written as PGS |
| a **text track** of the video: SubRip, ASS/SSA, WebVTT, `mov_text` (MP4), plain text | `stream_index` | extracted as SRT by ffmpeg, then drawn and written as PGS |
| a **PGS track** of the video (from a Blu-ray copy) | `stream_index` | its pictures kept as they are, if the video is 1920 × 1080; extracted by ffmpeg, then written again by BDStyler |

A PGS track of the video keeps its pictures, their colors, their places and their times: BDStyler draws
nothing. But it does not go onto the disc as the video holds it. A Matroska file keeps each subtitle — its
composition, its palette, its picture — in one packet, with a single time; copied as such (what BDStyler did
up to 1.1.0), the disc gets that whole packet at once, with no time at which to decode it, and a Panasonic
DP-UB150 showed nothing of such a track, where an LG BD350 showed it
([Compatibility and limits](10-compatibility-and-limits.md)). Since 1.1.1, BDStyler extracts the track
before the clip is made (one more read of the video, for all its PGS tracks at once) and writes it the way
it writes the tracks it draws: one segment per packet, each with the time at which a player must decode it
and the time at which its effect shows, and a picture too large for one packet split in several.

What cannot go on the disc yet stays listed in the **Title** tab, without a number in the **On disc**
column (**—**, or **ignored** for a ticked track): picture subtitles from DVDs (VobSub) and from
television (DVB), PGS tracks made for another picture size, and subtitle files in another format than SRT
(convert an `.ass` or `.vtt` file to SRT first, for instance with `ffmpeg -i film.ass film.srt`).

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
`subtitle_color` in the project file):

| Setting | Height of the letters (1080-line picture) |
|---|---|
| **Small** (`small`) | 43 pixels, 4 % of the picture |
| **Normal** (`normal`) | 54 pixels, 5 % |
| **Large** (`large`) | 65 pixels, 6 % |

* **Color**: **White** (`#FFFFFF`) or **Yellow** (`#FFE600`), always with a **black outline** one
  eighteenth of the height of the letters (3 pixels at the normal size).
* **Font**: the first one installed among Arial, Helvetica, Liberation Sans, DejaVu Sans and Segoe UI;
  plain text in its regular face, `<b>` in its bold face. On Android: Liberation Sans.
* **Place**: inside the title-safe area of the picture: 72 pixels from the bottom and from the top, 96
  from the sides. A line too long for that width is split between two words. Lines follow one another at
  1.08 times the height of the letters.
* **Scripts read from the right** (Arabic, Hebrew): the words of a line are placed in the order in which
  they are read, from the right, and the Latin words and the numbers among them from the left (the
  Unicode bidirectional algorithm, word by word); up to 1.2.0 they were in the reverse order. The Android
  application does not draw these scripts: it refuses such a subtitle and says so.
* The outline is the text drawn in black, shifted in sixteen directions, then the text on top: the usual
  technique for subtitles, and fast (a movie with 1,500 subtitles is drawn in a few seconds).
* The antialiasing is in gray on every system, never ClearType: the colors come from the palette of the
  stream ([below](#the-pgs-stream)).

## The PGS stream

BDStyler writes its PGS streams itself, independently of `bdmvkit`'s own writer (which the tests use as
a judge, with the decoder of ffmpeg):

* **one screen = one epoch**: a screen starts with a composition that defines its window, its palette and
  its picture, and ends with an empty composition that clears the window — unless the next screen starts
  less than 0.2 seconds later, which then replaces it at once, without a flicker;
* **palette**: 16 blends between the outline and the text color, times 15 opacities, plus transparent: 241
  entries out of 256, in BT.709 YCbCr, studio range;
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
