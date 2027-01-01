# 3. Subtitles

## What can go on the disc

A Blu-ray shows subtitles as pictures: the **PGS** format (Presentation Graphics). BDStyler makes them
from four kinds of sources:

| Source | In the project | On the disc |
|---|---|---|
| a **subtitle file**, added with **Add…**: SRT, ASS, SSA or WebVTT (`.srt`, `.ass`, `.ssa`, `.vtt`; ASS, SSA and WebVTT since 1.5.0) | `path` | read by BDStyler, drawn by it, written as PGS |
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

What cannot go on the disc stays listed in the **Title** tab, without a number in the **Disc** column
(**—**, or **ignored** for a ticked track, with a tip that says why): the XSUB picture subtitles of DivX files
and the other picture formats (closed captions, teletext), PGS tracks made for another picture size
(BDStyler does not scale them: a text version of them can be drawn for the picture of the disc), and files
that are not subtitle files: a name that does not end in `.srt`, `.ass`, `.ssa` or `.vtt` (any other format,
such as `.sub` or `.sup`, must be converted to one of these first).

A title holds **32 subtitle tracks** at most. Their number on the disc is their row in the **Disc**
column; their language is the three-letter code of the **Language** column.

## How they are chosen when a video is added

* the burnable tracks of the video are ticked, the others listed and unticked;
* a track that the file marks as **forced** (the lines in a foreign language that everybody must read) is
  shown **At start**; and, for a text or a picture (DVD, DVB) track, it is also written as a forced track (see
  [Forced subtitles](#forced-subtitles)); a PGS track keeps the flags it has;
* the language of a subtitle file is guessed from the end of its name: `film.fr.srt`, `film.fre.srt`,
  `film.French.srt` and `film_FRA.srt` are all French. What may follow the language is passed over
  (`film.en.forced.srt`, `film.en.sdh.srt`), and so is the region of a tag (`film.pt-BR.srt` is
  Portuguese); a word of the title is not a language (`La.Vie.en.Rose.srt` has none). The codes are
  brought to their bibliographic form, the one that discs use: `fra` becomes `fre`, `deu` becomes `ger`.
* a `forced` word in the end of the name of a subtitle file makes its track a **forced** one: the run of
  words at the end of the name that are languages (with their region or script: `pt-BR`, `es-419`,
  `zh-Hant`) or flags (`forced`, `sdh`, `hi`, `cc`, `default`, `full`) is read, as it is for the language, so
  `film.forced.fr.srt`, `film.fr.forced.srt` and `film.forced.pt-BR.srt` are forced, while
  `The.Forced.Hand.fr.srt` and `forced.fr.srt` are not (the first word is the title, and so is *Forced* in
  the middle of it).

**At start** shows a track as soon as the title starts. A button can choose another track, or none, and
the disc then remembers that choice for the following titles
([How a disc is built](01-how-a-disc-is-built.md#commands)). Since 2.11.0 it can choose it by its
**language** instead of its number, whatever the order of the tracks of each title
([Menus in depth](04-menus-in-depth.md#sound-and-subtitles-chosen-by-language)).

## How a subtitle file is read

The suffix of the file says which reader it gets (in capitals as well): `.srt`, `.ass` and `.ssa`, `.vtt`.
The text subtitles of a video are not read this way: ffmpeg converts them to SRT first, whatever their
format, and that SRT is read as below. BDStyler is the only one to read an ASS, SSA or WebVTT **file**;
the conversion of ffmpeg loses every cue of a WebVTT file that has a `STYLE` block before its first cue
(and says nothing), which is why the files are read here and not converted.

### An SRT file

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

### An ASS or SSA file

The sections `[V4+ Styles]` (and `[V4 Styles]`, for SSA) and `[Events]` are read, with the order of the
fields that their `Format:` lines give (without one, the usual order); `[Script Info]`, `[Fonts]`,
`[Graphics]` and the lines `Comment:` are not looked at. Only the lines `Dialogue:` of `[Events]` are
subtitles; the text is what is left of the line, commas included. Times are `H:MM:SS.cc`, with one to
three digits after the dot. A style is found without regard to case, with or without the star that some tools
write before its name; a line whose style does not exist takes the style `Default`, and a file with none has
plain text at the bottom.

* **Kept**: the text; **italic, bold and underline**, from the style of the line and from the tags
  `{\i1}`, `{\b1}` (and a weight of 600 or more, `{\b700}`) and `{\u1}`, which `{\r}` and `{\rStyle}` give
  back to those of a style; and the **alignment**: the `Alignment` of the style and the tags `{\anN}` and,
  for SSA, `{\aN}`, numbered like the keys of a numeric keypad (the alignments of a `[V4 Styles]` section
  are those of SSA, 5 to 7 at the top and 9 to 11 in the middle, and are converted). The first alignment
  tag of a line wins, as for the players that draw ASS.
* **Read and not drawn**: colors, fonts and sizes, outlines and shadows, margins, `{\pos}`, `{\move}`,
  `{\fad}`, `{\t}` animations (what is inside the parentheses of a tag is one argument and is not read
  as tags of the line), karaoke, rotation, scaling: the text is shown plainly, and the compilation says that the
  colors, fonts and positions of an ASS or SSA track are not kept. (A track that is set to keep its styles
  draws the colors and the places, [below](#keeping-the-styles-of-an-ass-or-ssa-track-experimental).)
* **Left out**: drawings (text between `{\p1}` and `{\p0}` is not text), so a line made of a drawing alone
  is not a subtitle. (ffmpeg's conversion of an ASS stream of a video leaves the commands of a drawing as
  visible text, and BDStyler still converts such a stream with ffmpeg: a drawing in a *stream* of a video
  shows up as the letters of its commands, a drawing in a *file* does not.)
* **Layers**: the `Layer` of a line is not drawn (BDStyler draws one text at a time and the most recent above
  at the bottom, whatever the layer). It is read for one case only: a script that gives a text a shadow or an
  outline of its own writes the line twice, a thick black copy on a low layer under the line itself, and drawn
  as two lines the text would show twice. A line whose text, times, alignment and place (when the places are
  kept) are those of a line of a *higher* layer is that copy and is left out, and the line on top is the one that
  is drawn, with its colors. Two lines of the **same** layer are both kept (two voices that say the same
  word), and nothing is counted as unreadable for a copy that is left out. The ASS stream of a video, converted
  by ffmpeg, has no such rule: it has the two lines.
* `\N` and `\n` are line breaks (libass shows `\n` as a space unless the script says `WrapStyle: 2`; the
  conversion of ffmpeg, which the text tracks of a video went through, breaks the line for both, and so does
  BDStyler), `\h` is a no-break space.
* **A file and the same script in a video are not read by the same code**, and three details differ (measured on
  ffmpeg 6.1.1): ffmpeg's conversion writes the alignment of the style and ignores an `{\an}` tag when the style
  is not at the bottom center, it loses the underline of a bold and underlined style at `{\b0}`, and it writes
  the copy of a line on a lower layer as a second line of text; the reader of BDStyler follows the players that
  draw ASS on the first two and leaves the copy out ([Layers](#an-ass-or-ssa-file), above). The text, the italic
  and the bold are the same.

What cannot be read is counted and left out: a line with fewer fields than its format, a time that is none or
an end that is not after the start, a text of which nothing can be seen. A file in which no subtitle can be
read is an error that names it.

### Keeping the styles of an ASS or SSA track (experimental)

A track from an ASS or SSA file, or from an ASS or SSA stream of a video, can keep **the colors and the places**
that its script says, in place of the look of the disc. It is a choice of the track: **Keep styles (experimental)**
under the table of the subtitle tracks in the **Title** tab, a switch on the phone, `keep_styles` in the project
file. The box is enabled for a track that is on the disc and is an ASS or SSA one; for any other track the
choice changes nothing, and the compilation says so (`title.subtitle_keep_styles_ignored`). A track that does
not ask for it is written exactly as before.

* **Colors**: the `PrimaryColour` of the style of each line and the tags `{\c}` and `{\1c}`, from one piece of the
  line to the next (`{\c}` with no color and `{\r}` give back the color of the style, `{\rStyle}` that of
  another style). A color is `&HBBGGRR&` in a tag, `&HAABBGGRR` in an ASS style and a decimal number in an SSA
  style; the short forms and the missing ampersands are read, and what is no color is ignored. The **opacity is
  not kept**: the letters are opaque whatever the alpha byte or `{\alpha}` say (a translucent letter over the
  black outline would not look translucent, and the two renderers would not agree on it). The outline stays
  black and the colors of the outline and of the shadow (`{\3c}`, `{\4c}`) are not read, so a text whose
  color is black or very dark (a script that writes black letters in a white outline) is lost in the black
  outline: the letters lose their edge, and over a dark scene they vanish. The color chosen for
  the disc or for the track in the interface is not used for such a track (the list is disabled, and says so);
  its size is.
* **Places**: the alignment (kept for every ASS track), the margins `MarginL`, `MarginR` and `MarginV` of the
  style, replaced by those of the line when they are not 0, and the point of `{\pos(x,y)}` (the first one of a
  line wins). Everything is a share of the picture of the script, `PlayResX` by `PlayResY`, brought to the
  picture of the disc, 1920×1080 or 1280×720, and never a pixel constant. A script that says only one of the
  two, or none, is read as libass reads it: with only `PlayResX`, the height is three quarters of it (1280 gives
  1024); with only `PlayResY`, the width is four thirds of it (1024 gives 1280); with none, 384×288. A value that
  is no number, zero or absurd counts as missing. The picture of the script is stretched over **the whole
  picture of the disc**, not over the rectangle that a video with black bars fills.
* **The margins of the disc are a minimum**: a cue is never nearer to an edge than the look of the disc says (the
  title safe area, and the padding of the box when there is one), so a text at the very edge in the script is
  brought in. A margin of the script that is larger than the disc's is kept, and the edge of the box (not of
  the text) is then at that margin. The middle alignments (4 to 6) have no vertical margin. A left or centered
  line is placed in the area between the margins. With `{\pos}`, the anchor of the alignment (left, center or
  right of each line; bottom, middle or top of the block) is put on the point, and the block is moved, if it
  goes out, into the area that the margins of the disc leave; if it does not fit, its left and its top stay in.
  A margin so large that the text would leave the picture on the other side is cut back the same way, and a
  `{\pos}` farther than a million pixels of the script is ignored. libass does not move a text that is near an
  edge.
* **One picture**: the cues that are shown together at several places (a line at the top and one at the bottom)
  are **one picture** that covers both, written as one object, since a screen of the disc has one object here.
  Several cues of one alignment whose places the margins of the disc bring to the same spot (two margins that
  are both smaller than the disc's) are stacked as the cues of one place are, the one that began last above at
  the bottom; those that the script puts really apart are drawn where it says, over each other if they meet:
  libass would move them apart, BDStyler does not.
* **Not kept**: transparency, outline and shadow colors, fonts and sizes, `{\move}`, `{\fad}`, karaoke,
  drawings, rotation and scaling. A WebVTT cue keeps nothing of its settings (`line`, `position`, `align`).
* **What is written**: the pictures have real colors, which no fixed palette holds, so each screen goes through
  the writer of the picture subtitles of a DVD or a DVB recording: a palette of its own for each screen, up to 254
  colors and the transparent one, always the same palette for the same screen. The flag of a forced track,
  the time offset and the look of the disc (size, outline, margin, box, font) apply as for any other track. For a
  stream of a video, ffmpeg writes the ASS stream back as it is (`-c:s copy -f ass`), whole, with its header and its
  styles, and BDStyler reads that file as it reads one that you add; a stream whose track keeps nothing is still
  converted to SRT by ffmpeg.

All of it is **experimental and was never tried on a player**: a player that has not met a palette of up to 254
colors for each screen from BDStyler, or a picture that covers two places at once, is not known to draw it. The
sheet Q of the [qualification checklist](../QUALIFICATION.md) asks for it, with a disc made by
`tools/make_qualification_disc.py --subtitle-formats`. The compilation says it once for each movie
(`title.subtitle_styles_experimental`) with the numbers of the tracks.

### A WebVTT file

* **Kept**: the text, `<b>`, `<i>` and `<u>`. The tags `<c>`, `<v>`, `<lang>`, `<ruby>`, `<rt>`, the
  time stamps and every other tag are removed and their text kept; `&amp;`, `&lt;`, `&gt;`, `&nbsp;`,
  `&lrm;` and `&rlm;` are the characters they name.
* **Skipped**: the header, the blocks `NOTE`, `STYLE` and `REGION`, and the identifier of a cue.
* **Not read: the settings of a cue** (`line`, `position`, `align`, `size`, `vertical`, `region`): every cue is
  at the bottom, in the center, as an SRT subtitle is. The CSS of a `STYLE` block is not read either.

Hours may be missing from a time (`00:01.500`), and a comma is taken for the dot. A cue stops at the first
empty line, as the standard says, and also at a timing line, so that a file with no empty line between two cues
is read cue by cue (a line of digits just before the timing line is the number of the cue, as in SRT, not text);
a block with no timing line, a time that is none and a cue with no text are counted and left out.

Neither format was tried on a player: what BDStyler writes is a PGS stream, as for an SRT file, with the same
drawing, so the compatibility of a track from an ASS or WebVTT file is that of any track drawn from a text.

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
  palette): the plan warns about it, and the [qualification sheet](../QUALIFICATION.md) asks for it (checklist
  O of the discs made with `--subtitle-look low` and `--subtitle-look high`, a box, the thick outline, a
  margin of 60 or 120 pixels and a yellow, larger second track; software reads the pictures of the written
  streams back, no player has been tried).
* The antialiasing is in gray on every system, never ClearType: the colors come from the palette of the
  stream ([below](#the-pgs-stream)).

### A look for one track

Since 1.5.0 a subtitle track can have a **color** and a **size** of its own, in the project file the
`color` and `size` of the [subtitle track](../reference/project-file.md#subtitle-track) (`null`, the
default, is the disc's; added with schema 6, optional). In the **Title** tab they are the **Color** and
**Size** lists under the table of the subtitle tracks, for the track selected, whose first entry is
**Like the disc**; on Android, **Letter color** and **Letter size** under each track.

* The plan carries them in each subtitle track (`SubtitlePlan.color` and `size`), and the compilation
  draws each track with its own style: a track with a size of its own has the outline, the box padding and
  the margins of **that** size, as a disc of that size would, and the stream it writes (the `.sup` of the
  track) has its own palette, so two tracks of one disc can be white and yellow.
* Only the tracks **drawn from a text** have a look of their own. A PGS track copied from a video keeps
  the pictures it has, and so does a picture track converted from a DVD or a TV recording
  ([below](#picture-subtitles-dvd-dvb)); the plan drops what such a track asked for and says so (*subtitle
  track n is a PGS track copied as it is: it keeps its own look…*, or *…is an image track (DVD or DVB)
  converted to PGS with its own colors…*, `title.subtitle_look_ignored`); the **Title** tab shows its
  lists disabled with the same sentence.
* The outline, the margin, the box and the font stay the disc's. The preview of the Compile dialog shows
  the disc's look, not that of a track.
* The look follows the track: it is kept when the track is moved, unchecked and checked again, or when the
  video is analyzed again, and an SRT file keeps it when the video is replaced; a track that comes from a
  new video starts with the disc's look. A template keeps no track, so no look of a track.
* Not tried on a player yet, like the rest of the look.

## Shifting a track in time

Since 1.5.0 a subtitle track can be shown later or earlier than its file or its video says, by a whole number
of milliseconds: the `offset_ms` of the [subtitle track](../reference/project-file.md#subtitle-track) (`0` by
default, at most an hour either way; added with schema 6, optional), the **Offset** box under the table of the
subtitle tracks of the **Title** tab, **Offset (ms)** under each track on Android. **A positive number delays
the track, a negative one advances it.** It is the cure for a subtitle file that was made for another cut of
the film. It moves what a disc already has and is not experimental, but it was **not tried on a player yet**,
like the rest of the subtitles of 1.5.0.

It applies to every kind of track, and an offset of `0` changes nothing: the same cues, the same bytes.

* **A track drawn from a text** (an SRT, ASS, SSA or WebVTT file, or a text stream of a video): the times of the
  cues are moved before the screens are made. A cue that ends at or before 0 after the shift, and one that starts
  at or after the end of the video, are left out and **counted**; a cue that straddles 0 is shown from 0.
* **A picture track converted from a DVD or a DVB recording**: the spans are moved before their times are made
  acceptable to the decoder model ([Time](#time)), and what ends at or before 0 is counted with the other
  pictures that are dropped (*n before the start of the video*).
* **A PGS track copied from a video**: every display set of the stream is moved (the stamps of the decoder model
  are worked out again from the new time, exactly), so the offset **does apply** to it. A set that the shift
  pushes before 0 is dropped whole, and so are the sets after it that cannot show without it (the screens of the
  same epoch that only change what it showed); one pushed to or past the end of the video is dropped too; the
  stream gets an opening at 0 if it needs one. A screen that the shift would make start before 0 is not cut: it is
  dropped whole where a text screen would start at 0, a difference that the log shows. A track that starts before
  the picture of the video is the exception: with an offset of 0 or later, what its shifted screens show at the
  first picture is shown from it.

What the shift took out of the video is said in the log of the compilation and in its warnings, only when
there is something to say: *n subtitles pushed out of the video by the +1500 ms offset: not burned*, *n
screens…* for a copied track, *n before the start of the video* for a converted one. A cue that is left with
less than 0.2 s inside the video is dropped like any screen that short, without being counted there. A screen
of a copied track is counted once, whatever packets of the track show it. A video copied without re-encoding
starts on its first picture, which can come after its sound: a line already on screen at that picture is shown
from it, and the other lines keep their times. The screens that a negative offset takes before that picture
are counted too, for every kind of track.

The end of the video is that of the clip of the disc. When the sound of a video starts before its picture,
the clip begins with the sound and holds the first picture until it comes, so it lasts that much longer than
the picture does: a line of the last moments is burned like any other.

## Forced subtitles

Since 1.5.0 (**experimental**, never tried on a player) a subtitle track can be marked as **forced**: a
subtitle meant to be shown even when the viewer has switched the subtitles off, such as the lines of a foreign
language in a film. In the project file it is the `forced` of the
[subtitle track](../reference/project-file.md#subtitle-track) (`false` by default; added with schema 6,
optional); in the **Title** tab, the box **Forced track (experimental)** under the offset of the track
selected; on Android, **Forced subtitles (experimental)** under each track.

* **Where it comes from.** When a video is added, a text or a picture (DVD, DVB) stream that the file marks as
  forced is a forced track; a PGS stream is not set (it is copied with the flags of its own pictures, see
  below), so a forced PGS stream of a Blu-ray rip raises no warning. A subtitle file is forced when its name
  says so ([How they are chosen](#how-they-are-chosen-when-a-video-is-added)). Either can be changed in the
  **Title** tab.
* **What is written.** The PGS stream is made of compositions, and each composition lists its objects: the one
  picture of a screen, with an 8-byte record that holds, as its fourth byte, the flags of the object (`0x80`
  cropped, `0x40` **forced**). A forced track has `0x40` there on the object of **every** screen; the
  clearings and the opening have no object. A track that is not forced has 0 there, byte for byte what every
  earlier disc has. Nothing else of the stream changes (`bdmv/pgs.py: write_pgs(..., forced=True)`, and
  `bdmv/pgs_bitmap.py: write_bitmap_pgs(..., forced=True)` for the pictures of a DVD or a DVB recording).
* **A copied PGS track** (a PGS stream of the video, taken as it is) keeps the flags of its own objects: its
  stream is rewritten with new times, not new flags. The **Title** tab disables the box for it, and the plan says so
  if a project marks it all the same (*subtitle track n is a PGS track copied as it is: it keeps its own
  flags…*, `title.subtitle_forced_ignored`).
* **The plan** says once for each title which of its tracks are written forced, and that it is experimental
  (`title.subtitle_forced_experimental`).
* **The offset and the look** are independent of it: a forced track can be shifted and can have its own color
  and size.

**What is not known.** The flag changes no command of the disc. A title with subtitle tracks starts with one
command that shows its **At start** track, or none (no number written, the display switched off), and the
button action *Subtitles off* writes that same command: nothing makes the player select a forced track or show
it while the subtitles are off ([the commands in detail](../BLURAY_MENUS.md#103-hdmv-navigation-command-12-bytes--insn-4-bytes--dst-4-bytes--src-4-bytes)).
So whether a player shows a forced track **with the subtitles off** depends on which subtitle track it keeps
selected and on whether it shows a flagged object at all in that case, and **neither was tried**: the
qualification disc is to say it, on a player. What was measured is the flag itself: ffmpeg's PGS decoder
(`-forced_subs_only`) shows a stream written with it and not the same stream without it. The libbluray 1.3.4
library contains the trace message *forced_on_flag not implemented* (read with `strings`, not run), and nothing
was run with VLC or with ffmpeg's `bluray:` protocol. A forced track that is shown **At start**, with the
subtitles on, is the one case that does not depend on any of this. Row Q5 of the sheet of the disc made with
`--subtitle-formats` ([QUALIFICATION.md](../QUALIFICATION.md)) is where a player is to say it.

## Picture subtitles (DVD, DVB)

Since 1.5.0 BDStyler **converts** the picture subtitles of a DVD (VobSub: `S_VOBSUB` in a Matroska file,
the subtitle stream of a `.vob`) and of a TV recording (DVB subtitles, in Matroska or in an MPEG
transport stream) to PGS when it compiles the disc. The track is ticked like the others and the
**Disc** column says *3 · converted*; there is nothing to choose, the track is converted because it is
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
   at most, read one at a time and removed as they are read; a canceled compilation removes them all);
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
gray; a picture with large smooth areas of many colors (a full-frame subpicture, rare) can look posterized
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
  TV recordings, and in them: **forced subpictures** (the *forced* flag of a whole stream is carried over,
  see [Forced subtitles](#forced-subtitles); the flag of a single subpicture inside a stream is not),
  **several DVB regions** or pages that overlap, **display definition segments** (the HD canvas of a DVB
  stream is not read: ffmpeg's own rule applies, and a canvas smaller than the one the stream was made for
  moves or clips the picture without a word), **subpictures with no
  end** that a real authoring tool made (only ones written by hand were read), a VOB **without its palette**
  (a `.vob` file has none: ffmpeg draws it in gray levels), a Matroska file whose video was **cropped** but
  whose subtitle kept the 720 × 480 canvas (it is stretched over the cropped picture, the DVD convention), and
  **jumps in the timestamps**.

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
* The qualification disc has a variant for each new kind of track: `--subtitle-look` (the look, sheet O),
  `--bitmap-subtitles` (the picture tracks, sheet P) and `--subtitle-formats` (an ASS file that keeps its styles,
  a WebVTT file, a track delayed by 1500 ms and a forced track, sheet Q), each judged by software on the written
  clip (the pictures, their colors, places and times, and the flag byte of the objects) and each **not tried on
  a player yet** ([QUALIFICATION.md](../QUALIFICATION.md)).

Next: [Menus in depth](04-menus-in-depth.md).
