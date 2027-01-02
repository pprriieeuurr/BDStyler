# The project file

A `.bdstyler` file is JSON in UTF-8. This page describes each of its fields, as BDStyler writes them
(schema 16). How the file is saved, read, brought up to date and moved is in
[Files and settings](../advanced-guide/06-files-and-settings.md).

Conventions:

* **Reading is tolerant**: a field left out takes the default value given here; a field that BDStyler does
  not know is ignored. A field of the wrong type stops the opening, with its path in the message.
* **Identifiers** (`id`, and the fields that end in `_id`) are 32 hexadecimal characters, unique in the
  project. **Colors** are `#RRGGBBAA` strings: red, green, blue and opacity (`FF` opaque, `00`
  transparent). **Times** are in milliseconds. **Positions and sizes** are in pixels of the menu
  (1920 × 1080, or 1280 × 720 on a 720 disc). **Languages** are ISO 639-2 codes (`fre`, `eng`, `ger`…;
  `und` when unknown).
* **Paths** are written with `/`, relative to the folder of the project when the file is in it or below
  it, full otherwise.

Changing the file by hand is for what the interface does not show yet; keep a copy first.

## The envelope

| Field | Type | Meaning |
|---|---|---|
| `format` | text | always `"bdstyler-project"` |
| `schema_version` | integer | `16`. An older file is brought up to date when it opens; a newer one is refused (BDStyler 2.12.0 and the releases before it refuse a schema 16 file, as they would drop the outline and the shadow of the button labels when they saved it again: see [the schemas](#the-schemas)) |
| `app_version` | text | the version of BDStyler that saved it |
| `saved_in` | text | the folder the project was saved in, to find its files again after a move |
| `project` | object | the project, below |

## The schemas

`schema_version` numbers the format. A release opens a file of its own schema or of an earlier one, bringing it
up to date as it opens it, and refuses a later one, saying that the file comes from a newer version: saving it
again would drop what the release does not know. The releases of 2.2 and 2.3 have one exception: they refuse
a file of the release candidate 2.2.0rc1 that has a pop-up menu, which they would lose; 2.4.0 opens it and
keeps the menu ([below](#the-files-of-220rc1)).

| Schema | Written by | What it brought |
|---|---|---|
| 1 | no release | the first draft: full paths only. It is still read |
| 2 | 0.1 to 0.5 | paths relative to the folder of the project, and `saved_in` |
| 3 | 0.6 to 1.0 | the type of the disc and the quality of the video: `disc_type`, `video_quality` |
| 4 | 1.1 and 1.2 | the guides of the menus and the groups of their elements |
| 5 | 1.3 and 1.4; 2.0.0b1 and 2.0.0b2 | the deinterlacing of a title and the field order of its video, and with them the video format of the disc, the AC-3 bit rate, the normalization of the loudness, the original sound of a track and the average frame rate of a video |
| 6 | 1.5 and 1.6 | the look of the subtitles: `subtitle_outline`, `subtitle_margin`, `subtitle_box` and `subtitle_font` for the disc, `color`, `size`, `offset_ms`, `forced` and `keep_styles` for each subtitle track |
| 6 | 2.0.0b3 only | **another content under the same number**: the effects of the elements and the shapes turned by any angle, without the look of the subtitles ([below](#the-files-of-200b3)) |
| 7 | 2.0, from 2.0.0rc1, and 2.1 | the effects of the elements (the outline and the shadow of a text, the opacity of an image, the gradient and the shadow of a shape), the shapes turned by any angle about the center of their box, and the look of the subtitles of schema 6 |
| 8 | 2.2.0rc1 only | the pop-up menu of a title (`popup`, a menu or `null`), which the releases of 2.2 and 2.3 do not have and 2.4.0 reads ([below](#the-files-of-220rc1)) |
| 9 | 2.2.0 and its fixes | the pictures of the buttons: `image_path` and `image_fit` for a button, `image_path` for each of its three states ([button style](#button-style)); and the mark of the pages of a chapter menu: `chapter_pages` of a menu ([menu](#menu)) |
| 10 | 2.3.0, and the release candidate 2.4.0rc1 | the shape of a button, `shape` in its [style](#button-style) |
| 11 | 2.4.0 to 2.5.0 | the pop-up menu of a title: `popup` (experimental) |
| 12 | 2.6.0 and its fixes | the DVD discs: `"dvd5"` and `"dvd9"` for `disc_type` (AVCHD, experimental) |
| 13 | 2.7.0 and its fixes | the texts that show the name of a title: `name_title_id` for a [text](#text) and a [button](#button) |
| 14 | 2.8.0 to 2.10.6 | the length of the clip of a menu that moves (`clip_duration_ms`) and the fades of its music (`fade_in_ms`, `fade_out_ms`) ([menu](#menu)), the length of its background video (`video_duration_ms`, [background](#background)), and the text of a video button apart from its picture (`label_rect` of a [button](#button)) |
| 15 | 2.11.0 and 2.12.0 | the actions that play several titles one after the other (`"play_titles"` and `title_ids`) and that resume playback (`"resume"`, experimental), the sound and subtitles chosen by their language (`language` of an [action](#action)), and the photo slideshow of a title (`slideshow`, experimental: [title](#title), [slideshow](#slideshow)) |
| 16 | 2.13.0 | the outline and the shadow of the label of a button: `text_outline_color`, `text_outline_width`, `text_shadow` and its fields, in its [style](#button-style); and what follows a menu once it has been shown for its length (`end_action` of a [menu](#menu), experimental) |

Each schema added fields that have a default, so that a file of an earlier schema opens as it was made. Two
migrations also change what the file holds: from schema 2 to 3, which sets the disc to a BD-25 at the
standard quality, and from schema 6 to 7, which rewrites the shapes of the menus (see
[a turned shape](#a-turned-shape)). The others change nothing: what an earlier file lacks is read with
its default, such as no pop-up menu, no picture on a button, rectangles for the buttons, no text that
follows the name of a video, an automatic length and no fade for the menu clips, the text of each button
in it, and no slideshow.

A release refuses a schema above the one it writes. The releases before 1.5 and the first two betas of 2.0
refuse a schema 6 file (whichever of the two kinds it is), every release before 2.0.0rc1, the 1.x
releases and the betas of 2.0 alike, refuses a schema 7 file: it would lose the effects of the elements when
it saved it again. And 2.1.3 and the releases before it, and the release candidate 2.2.0rc1, refuse a
schema 9 file, for the same reason: they would lose the pictures of the buttons when they saved it again,
and the buttons would be drawn as plain boxes. A project saved by 2.2.0 says schema 9 whether or not a button
holds a picture, because the number is the one of the release and not of what the project uses. A template
(`.bdtemplate`, see [Templates](../advanced-guide/05-templates.md)) holds a project and follows the same
rules: 2.2.0 writes them at schema 9. An earlier version that is given such a template to import refuses it
(“created by a newer version”); in the list of its templates, it shows none of those that 2.2.0 wrote, and
says nothing.

Schema 9 is the only change of the format in release 2.2.0 (schema 8 is that of the release candidate, below):
whatever else that release adds to the file has a default, reads back as it was in a file of schema 7, and is
written at schema 9 too.

A release that reads no further than schema 9, release 2.2.1 included, refuses a schema 10 file: it would lose
the shapes of the buttons when it saved it again, and the buttons would be drawn as rectangles. A project saved
by 2.3.0 says schema 10 whether or not a button has one, and so does a template.

And every release before 2.4.0, 2.3.0, 2.4.0rc1 and 2.2.0rc1 included, refuses a schema 11 file: it would
lose the pop-up menus when it saved it again. 2.4.0 writes every project and every template at schema 11,
with a pop-up menu or without. 2.5.0 and the releases before it refuse a schema 12 file, which may ask for a
DVD that they cannot make; 2.6.0 writes every project and every template at schema 12, for a Blu-ray disc or
a DVD.

A release that reads no further than schema 12, the 2.6 line included, refuses a schema 13 file: it would lose the
links of the texts to the names of the videos when it saved it again, and renaming a video would no longer
rename them. A release that writes schema 13 does so for every project and every template, whether or not a
text follows a name.

And a release that reads no further than schema 13, 2.7.0 included, refuses a schema 14 file: saving it again,
it would lose the lengths and fades of the menu clips, and the texts apart from their pictures would go back
into their buttons. 2.8.0 writes every project and every template at schema 14, whether or not a menu has any
of them.

A release that reads no further than schema 14, 2.10.6 included, refuses a schema 15 file: saving it again,
it would lose the lists of titles, the languages and the slideshows, and it does not know the actions
`"play_titles"` and `"resume"`. 2.11.0 writes every project and every template at schema 15, whether or not it
uses any of them.

A release that reads no further than schema 15, 2.12.0 included, refuses a schema 16 file: saving it again, it
would lose the outline and the shadow of the button labels. The versions that have them write every project and
every template at schema 16, whether or not a label has any.

### The files of 2.2.0rc1

That release candidate gave a title a pop-up menu and wrote schema 8: each title of its files has a `popup`
key, which is `null` for a title without one, or a menu. The releases of 2.2 and 2.3 do not have the pop-up
menu: they read such a file when no title has one, and refuse it when one does, as they would drop the menu
as soon as they saved it again. The number 8 stays the candidate's (the pictures of the buttons are
schema 9), so that a file of one is not taken for a file of the other. **2.4.0 opens every file of the
candidate and keeps its pop-up menus**, and writes it at schema 11 when it is saved, as later releases do at
their own schema.

The candidate refuses the files that a newer version saved (“created by a newer version”), and 2.1.3 and
the releases before it refuse every file of the candidate, with a pop-up menu or without one.

### The files of 2.0.0b3

That release gave the number 6 to the effects of the elements before release 1.5 took it for the look of the
subtitles. A file that it saved says schema 6, holds the effects, and has none of the look of the subtitles.

* **2.0.0rc1 and the releases after it** open it as a schema 6 file and save it as schema 7 (schema 9 from
  2.2.0, 10 from 2.3.0, 11 from 2.4.0, 12 from 2.6.0, 13 from 2.7.0, 14 from 2.8.0, 15 from 2.11.0). The
  migration leaves as they are the shapes that carry `gradient` or `shadow` (2.0.0b3 wrote those fields in
  every shape, and turned its shapes about their center as schema 7 does); the look of the subtitles is read
  with its defaults.
* **1.5 and 1.6** open it too, since it says schema 6, but they know none of the effects: what they save has
  none of them. Nor do they read the rotation as 2.0.0b3 does: a shape turned by `90` or `270` fills its
  `rect` there, as in schema 6 (so it is not the same picture unless its `rect` is a square), and a shape
  turned by another angle than `0`, `90`, `180` or `270` stops the opening, whose message gives the place of
  the shape in the file (`menus[0].elements[0]`). Open such
  a file in 2.0.0rc1 or later, and save it there, before it goes through 1.5 or 1.6.
* **2.0.0b3** opens a file of 1.5 or 1.6 for the same reason, drops the look of the subtitles when it
  saves it again, and has no migration for the shapes: a shape turned a quarter turn, a rectangle or an
  ellipse that carries a rotation is drawn there as 1.5 and 1.6 never drew it. Open such a file in
  2.0.0rc1 or later.

## project

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | text | `"Nouveau projet"` | the name of the project, shown in the window |
| `disc` | [disc](#disc) | | the settings of the disc |
| `titles` | list of [titles](#title) | `[]` | the titles, in their order on the disc: title 1 first |
| `menus` | list of [menus](#menu) | `[]` | the menus |
| `top_menu_id` | id or `null` | `null` | the **main menu**: the one shown at the start, at the end of a title, and by the **Top Menu** key; `null`: the first menu |
| `first_play` | [action](#action) | `{"kind": "jump_menu"}` | what the disc does when it is put in: the main menu by default, or a title (the **Play when the disc starts** box of the **Title** tab writes it), another menu, or a chapter of a title |
| `coloring` | [coloring](#coloring) or `null` | `null` | the colors of the template the project was made from |

## disc

| Field | Type | Default | Meaning |
|---|---|---|---|
| `volume_label` | text | `"BDSTYLER"` | the name a computer shows for the disc; A–Z, 0–9 and `_`, 32 characters at most (other characters are replaced when compiling) |
| `frame_rate` | `{"numerator", "denominator"}` | `24000/1001` | the frame rate of the disc, chosen in the Compile disc dialog: `24000/1001` (23.976), `25/1` or `30000/1001` (29.97); on a 720 disc: `24000/1001`, `50/1` or `60000/1001` (59.94) |
| `video_format` | `"1080"`, `"720"` | `"1080"` | the size of the pictures of the disc: its videos, its menus and its subtitles (schema 5, optional: a file without it is a 1080 disc). `"1080"` is 1920 × 1080; `"720"` is 1280 × 720, progressive, at 23.976, 50 or 59.94 a second (experimental: 720p at 50 played in part on one player, the checklist not run; 23.976 and 59.94 not tried on a player). The menus of the disc must have its size (see `resolution` of a [menu](#menu)). A file written by 1.1 holds `menu_resolution` here instead: that key is no longer read, nor written back |
| `disc_type` | `"bd25"`, `"bd50"`, `"dvd5"`, `"dvd9"` | `"bd25"` | the disc the project is burned on. `"dvd5"` and `"dvd9"` (schema 12) are a DVD of one or two layers, which holds an AVCHD disc: video of 16 Mbit/s at most, AC-3 or LPCM sound at 48 kHz (experimental, not tried on a player) |
| `video_quality` | `"standard"`, `"high"`, `"fit"` | `"standard"` | constant quality CRF 19, constant quality CRF 17, or the average rate that fills the disc |
| `ac3_bit_rate` | `"auto"`, `"192"`, `"224"`, `"256"`, `"320"`, `"384"`, `"448"`, `"512"`, `"576"`, `"640"` | `"auto"` | the bit rate, in kb/s, of every audio track that is encoded to AC-3 (schema 5, optional: a file without it is `"auto"`). `"auto"` keeps what the disc has always had: 192 kb/s for a stereo track and 448 kb/s for a 5.1 track. Another value gives that rate to both. An AC-3 track copied as it is keeps its own rate, and the music of a menu stays at 192 kb/s. 640 kb/s is the most an AC-3 stream can hold on a Blu-ray; a value outside the list stops the opening |
| `normalize_loudness` | `true`, `false` | `false` | whether every sound that BDStyler encodes (the AC-3 of the movies, the music of the menus) is brought to the same loudness, -23 LUFS (EBU R128), since 1.3.0 (schema 5, optional: a file without it is `false`, the disc that was always made). Each sound is measured by a first pass and written with a constant gain, so that its integrated loudness is -23 LUFS and its true peak stays under -2 dBTP; a sound that is too quiet to get there under that peak is raised as far as the peak allows, and the warnings of the compilation say where it landed. An AC-3 track that a disc without the setting copies is encoded again (a small loss, announced for each track). A sound kept as it is (a DTS, an LPCM track, an AC-3 track set to keep the original sound) is never touched, and announced as not normalized; a track set to keep that the format cannot keep is converted as it always was, and then normalized like any sound that is encoded. Checked by measuring the files that are written (`ebur128`, about 1 LU), not tried on a player. A value that is not `true` or `false` stops the opening |
| `subtitle_size` | `"small"`, `"normal"`, `"large"` | `"normal"` | the height of the letters of subtitles drawn from a text: 4, 5 or 6 % of the picture |
| `subtitle_color` | `"white"`, `"yellow"` | `"white"` | their color; the outline stays black |
| `subtitle_outline` | `"thin"`, `"normal"`, `"thick"` | `"normal"` | the width of their black outline, in proportion to the height of the letters: 1/36, 1/18 or 1/10 (schema 6, optional: a file without it has the normal outline that every disc had). A thick outline is drawn with 32 shifted copies of the text instead of 16 once it is wider than 4 pixels, so that it stays smooth. Not tried on a player |
| `subtitle_margin` | `"low"`, `"normal"`, `"high"` | `"normal"` | the distance from the bottom edge of the picture to the subtitles placed there, and from the top edge to those placed at the top: 60, 72 or 120 pixels of a 1080-line picture, 40, 48 or 80 of a 720-line one (schema 6, optional: a file without it has the normal margin, 72 pixels, that every disc had). The three stay inside the title safe area, the 5 % of the height that a television may cut off, with the fonts that the subtitles are drawn with by default (a font of the user's own, with taller accents or longer descenders, may leave it at the lowest margin). A subtitle in the middle of the picture, and the side margin, do not follow it. With the box on, the margin is the distance to the box. Not tried on a player |
| `subtitle_box` | `true`, `false` | `false` | a black box behind the text, **EXPERIMENTAL**: 60 % opaque (the opacity of one of the fifteen levels that the palette of the stream already has), larger than each line by 30 % of the height of the letters on every side (13, 16 and 20 pixels on a 1080-line picture, 9, 11 and 13 on a 720-line one), drawn once where two lines meet (a staircase for a centered text) and under the outline. The text moves up by that padding, so that the box stays at the margin chosen, and the lines are narrower by twice that padding (a long line may wrap to one more row). The picture of each subtitle is bigger, and a box has never been played on a player (schema 6, optional: a file without it has none, the subtitles that every disc had; a value that is not `true` or `false` is refused with its path). The plan warns about it (`disc.subtitle_box_experimental`) when a track is drawn from a text |
| `subtitle_font` | text | `""` | the family of the font of subtitles drawn from a text, as a computer lists it (`"Arial"`, `"Noto Sans"`…); empty is the usual sans-serif of the machine, the first one installed among Arial, Helvetica, Liberation Sans, DejaVu Sans and Segoe UI (schema 6, optional: a file without it is empty, which is the disc that was always made; a value that is not a text is refused with its path). BDStyler on a computer tries the family first and falls back to the usual font, so a family that the machine lacks (a project made on another computer) is kept in the file and **announced as a warning** by the **Compile disc** dialog, `validate` and `compile`; BDStyler on Android keeps and saves it and draws with Liberation Sans whatever it says. Not tried on a player |

## title

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `"Titre"` | its name in BDStyler; the disc does not show it |
| `source_path` | path or `null` | `null` | the video; `null` for an empty slot of a template, and for a [slideshow](#slideshow) |
| `media` | [media](#media) or `null` | `null` | what the analysis of the video found; `null` until the video is analyzed, and for a slideshow |
| `chapters` | list of [chapters](#chapter) | `[]` | the chapters; the disc always has one at 0. Those of a slideshow [follow its photos](#slideshow) |
| `audio_tracks` | list of [audio tracks](#audio-track) | `[]` | the audio tracks of the video, in their order on the disc |
| `subtitle_tracks` | list of [subtitle tracks](#subtitle-track) | `[]` | the subtitle tracks, in their order on the disc |
| `encoding` | `"auto"`, `"remux"`, `"transcode"` | `"auto"` | `auto`: the video encoded, a compliant AC-3 sound copied, the rest encoded; `remux`: the video copied as is when it can go onto the disc (experimental; since 1.3.0 a row of one table: 1080p at 23.976, in 1920×1080 or in 1440×1080 with 4:3 pixels, 1080i at 25 or 29.97 on a disc at that rate, 1280×720 at 23.976, 50 or 59.94 on a 720p disc at that rate; `title.copy_refused` says why a video is not copied and [the copy](../advanced-guide/02-video-and-audio.md#copy-without-re-encoding-experimental) lists the rules); `transcode`: the video always encoded, even when compliant |
| `copy_unchecked` | `true`, `false` | `false` | with `"encoding": "remux"`: the video is copied even if it fails the checks of a copy (since 1.4.0); it must still be H.264 with the size, scan type and frame rate of a row of the table, the disc's frame rate being the video's whatever its stream announces (two exceptions, outside the Blu-ray standard: a 1920×1080 progressive video at 25 or 29.97 is copied onto a 1080 disc of that rate, declared 1080p ([the rules](../advanced-guide/02-video-and-audio.md#1080p-at-25-and-2997-outside-the-standard-experimental)), and one at 50 or 59.94 onto a 1080 disc, with a level up to 4.2 ([the rules](../advanced-guide/02-video-and-audio.md#1080p-at-50-and-5994-beyond-the-standard-experimental))), and the compilation stops, with the reason, if the copy cannot be made (since 1.4.1, at once and before anything is written when the disc cannot take the video; otherwise when the clip is examined, which must also start on an IDR picture, or on an I picture that the compilation can make one: since 1.6.0 it makes the first picture of a film cut in an open GOP an IDR picture without re-encoding it). A player may refuse it. It has no effect on a title that is not set to `remux`. An earlier version ignores the field, and drops it when it saves the project |
| `deinterlace` | `"auto"`, `"off"`, `"on"`, `"fields"` | `"auto"` | what an encoded title does against interlaced video (schema 5): `auto`: the video is deinterlaced when the analysis says it is interlaced; `off`: never, the two fields of each picture are encoded as they come, and a comb shows on the motion; `on`: always, even when the video is flagged progressive, for a file whose flag is wrong; `fields` (experimental, shown as **Native 1080i**: the fields kept from a source, at 25 frames per second, were played in part on one player, the checklist not run; native 1080i at 29.97 and the fields built from the pictures were not tried on a player): the video is written as 1080i, only on a disc at 25 or 29.97 frames per second, either with the fields kept, for a 1920×1080 4:2:0 video of the disc's rate whose analysis says it is interlaced with a known `field_order`, or with the fields built from the pictures, top field first, for a progressive video at twice the rate of the disc (50 on 25, 59.94 or 60 on 29.97); otherwise the title is treated as `auto` and the plan says why. A title asked to be copied as is (`remux`) goes through no filter: with `on` it is encoded instead (or the compilation stops, when the copy is forced); with `auto` or `off` an interlaced video that the copy accepts (1920×1080 at 25 or 29.97 on a disc at that rate) is copied with its fields as they are; with `fields` it is copied too when its video is interlaced (a copy keeps the fields, which is what `fields` asks for) and encoded when it is progressive and not coded as interlaced (a PsF video is copied). A copy that the examination of the clip refuses is encoded as the choice says |
| `end_action` | [action](#action) | `{"kind": "jump_menu"}` | what happens at the end of the title: back to the main menu by default |
| `popup` | [menu](#menu) or `null` | `null` | the **pop-up menu** of the title (experimental, since 2.4.0; schema 11, and schema 8 in the release candidate 2.2.0rc1; optional: a file without it has none): what the **Pop-up** key of the remote shows over the title while it plays. It is a menu like those of `menus`, with an `id` of its own, but it is not in that list, and no action can lead to it. What a menu does [in this place](#a-pop-up-menu) is not quite the same. Tried on one player |
| `slideshow` | [slideshow](#slideshow) or `null` | `null` | the **photo slideshow** that the title plays instead of a video (experimental, since 2.11.0, schema 15): `source_path` and `media` are then `null`. A title with both a video and a slideshow blocks the compilation (`title.source_and_slideshow`). Never tried on a player |

### chapter

| Field | Type | Default | Meaning |
|---|---|---|---|
| `time_ms` | integer | `0` | where it starts |
| `name` | text | `""` | its name in BDStyler and in the menus of chapters; the disc does not show it |

### audio track

| Field | Type | Default | Meaning |
|---|---|---|---|
| `stream_index` | integer | required | the number of the stream in the video, as ffprobe counts them (the video is usually 0) |
| `enabled` | true / false | `true` | `false`: left out of the disc |
| `language` | text | `"und"` | its language, ISO 639-2 |
| `label` | text | `""` | its description in BDStyler |
| `default` | true / false | `false` | the track played at the start |
| `audio_mode` | `"auto"`, `"keep"` | `"auto"` | what the disc does with the sound of this track (schema 5, optional: a file without it is `"auto"`). `"auto"`: a compliant AC-3 track is copied and any other sound is encoded to AC-3, as it has always been. `"keep"` (experimental, tried on one player only): a DTS track is copied as it is and declared as DTS, DTS-HD High Resolution or DTS-HD Master Audio according to its profile; a TrueHD is copied as it is with an AC-3 core that BDStyler makes from it (no player has tried that; on a DVD it is written as LPCM, or converted to AC-3 when LPCM cannot take it); a lossless sound (FLAC, ALAC, PCM…) is written as Blu-ray LPCM at its own rate (48, 96 or 192 kHz) and depth (16 or 24 bits), with the channels it has. A sound that cannot be kept (mono, 7.1 LPCM at 24 bits, 44.1 kHz, DTS Express, an arrangement of the channels the format does not carry…) is converted to AC-3 as in `"auto"`, and the plan says why. Any other value stops the opening. See [the checks of the sound](checks.md#the-sound-of-a-title) |

### subtitle track

Either a stream of the video (`stream_index`) or a subtitle file (`path`), never both.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `stream_index` | integer or `null` | `null` | the number of the stream in the video, as ffprobe counts them |
| `path` | path or `null` | `null` | a subtitle file: SRT, ASS, SSA or WebVTT (`.srt`, `.ass`, `.ssa`, `.vtt`, in any case; another suffix is ignored with a warning) |
| `enabled` | true / false | `true` | `false`: left out of the disc |
| `language` | text | `"und"` | its language, ISO 639-2 |
| `label` | text | `""` | its description in BDStyler |
| `default` | true / false | `false` | shown as soon as the title starts ("at start"); one per title at most; with none, the title starts without subtitles |
| `color` | `"white"`, `"yellow"`, `null` | `null` | the color of the letters of this track when it is drawn from a text, in place of `subtitle_color` of the disc; `null` is the disc's (since 1.5.0, schema 6, optional: a file without it is `null`; a value that is not one of these is refused with its path, `titles[0].subtitle_tracks[1].color`). A track that has its own pictures, a PGS track of the video that the disc copies or a DVD or DVB picture track that it converts to PGS (since 1.5.0, experimental), keeps them: the plan drops the value and says so (`title.subtitle_look_ignored`). Not tried on a player |
| `size` | `"small"`, `"normal"`, `"large"`, `null` | `null` | the height of the letters of this track, in place of `subtitle_size` of the disc; `null` is the disc's. The outline, the box padding and the margins are those of the size chosen. Same rules and same version as `color`. Not tried on a player |
| `offset_ms` | integer | `0` | a time shift of the whole track, in milliseconds: a positive number delays it, a negative one advances it, at most `3600000` either way. It applies to every kind of track on the disc: a subtitle file, a text stream of the video, a DVD or DVB picture track that the disc converts, and a PGS track that it copies. What the shift pushes before the start of the video or after its end is not burned, and the compilation says how many screens that is. `0` shows the track as the file or the video says. Since 1.5.0, schema 6, optional: a file without it is `0`; a value that is not a whole number is refused with its path (`titles[0].subtitle_tracks[1].offset_ms`), and so is a number above an hour either way (the path is then that of the track, `titles[0].subtitle_tracks[1]`, and the message names `offset_ms`). Not tried on a player |
| `forced` | true / false | `false` | marks every subtitle of the track as a *forced* subtitle: the object of every picture that BDStyler writes for the track carries the forced flag of the Blu-ray subtitle format. It is set when a video is imported from a text or a picture (DVD, DVB) stream that the file says is forced, and when a subtitle file is added whose name has a `forced` word after its title (`film.forced.fr.srt`, `film.fr.forced.srt`, `film.forced.pt-BR.srt`; `The.Forced.Hand.fr.srt` is not). A PGS track that is copied from the video keeps the flags of its own pictures, so the field changes nothing for it and the plan says so (`title.subtitle_forced_ignored`). **Experimental**: whether a player shows a forced track while the subtitles are off depends on the subtitle stream it keeps selected, which BDStyler does not control. Since 1.5.0, schema 6, optional: a file without it is `false`; a value that is not true or false is refused with its path (`titles[0].subtitle_tracks[1].forced`). Never tried on a player |
| `keep_styles` | true / false | `false` | an ASS or SSA track (a `.ass` or `.ssa` file, or a stream of the video whose codec is `ass` or `ssa`) is drawn with the **colors and the places that its file says** instead of the look of the disc: the color of its styles and of its color tags, its alignments, its margins and its `\pos` points, all scaled from the picture of the script (`PlayResX` × `PlayResY`) to the picture of the disc, 1920×1080 or 1280×720, and never nearer to an edge than the margins of the disc. The letters are opaque, the outline stays black, and the color chosen for the disc or for the track is not used. Not kept: transparency, outline and shadow colors, fonts and sizes, moves, fades, karaoke, drawings, rotation and scaling. A track of another kind (an SRT or WebVTT file, a text stream that is not ASS, a PGS or a DVD or DVB picture track) has no styles to keep: the choice changes nothing and the plan says so (`title.subtitle_keep_styles_ignored`). **Experimental**: the track is written with a palette of up to 254 colors for each screen, which no player was tried with. Since 1.5.0, schema 6, optional: a file without it is `false`; a value that is not true or false is refused with its path (`titles[0].subtitle_tracks[1].keep_styles`). Never tried on a player |

### media

The analysis of the video by ffprobe, kept so that the project opens without analyzing its videos again.
**Analyze again** writes it anew; there is no reason to change it by hand.

| Field | Meaning |
|---|---|
| `path` | the file analyzed |
| `container`, `duration_ms`, `size_bytes` | its format, its length, its size in bytes |
| `video` | `index`, `codec`, `profile`, `level`, `width`, `height`, `frame_rate`, `average_frame_rate` (a `{"numerator", "denominator"}` pair or `null`: how many pictures a second the video really has on average, which is not `frame_rate` for a variable-rate one such as a phone or screen recording; measured, above 40 fps, from the times of the pictures at three places of the file; `null` when the file does not say, or analyzed before 1.3.0; schema 5), `scan_type` (`"progressive"` or `"interlaced"`), `interlaced_coding` (`true`, `false` or `null`: whether the stream is coded as interlaced, whole pictures (PsF) included; read only for a 1920×1080 H.264 video that reads as progressive at 25 or 29.97, `null` when not read or analyzed before), `field_order` (`"tff"`, `"bff"` or `null`: which field comes first, for an interlaced video whose file says it; `null` when progressive, not told, or analyzed before 1.3.0), `bit_rate`, `pixel_format`, `display_aspect_ratio`, `duration_ms`, `end_ms` (where the picture ends on the clock of the chapter editor when that is later than `duration_ms`, as in an MP4 whose picture starts after its sound; `null` otherwise, or analyzed before 2.10.1; no schema of its own, an older version ignores it) |
| `audio` | for each audio stream: `index`, `codec`, `channels`, `sample_rate`, `bit_rate`, `language`, `title`, `profile`, `bit_depth` (the bits of a sample of the original sound, 16 or 24 for most; `null` when the file does not say, as for a compressed sound, or when analyzed before 1.3.0), `channel_layout` (ffprobe's name for the arrangement of the channels, such as `"stereo"`, `"5.1(side)"` or `"7.1"`; `null` when the file says none or analyzed before 1.3.0). The last two are optional (schema 5): a track whose sound cannot be kept for want of them says so, and **Analyze again** gives them |
| `subtitles` | for each subtitle stream: `index`, `codec`, `language`, `title`, `forced` |
| `chapters` | the chapters of the file: `time_ms`, `title` |

### slideshow

The photos that a [title](#title) shows one after the other, instead of a video (**experimental**, since
2.11.0, schema 15; never tried on a player). The video is made from them when the disc is compiled
([Photo slideshows](../advanced-guide/02-video-and-audio.md#photo-slideshows-experimental)).

| Field | Type | Default | Meaning |
|---|---|---|---|
| `slides` | list of slides (below) | `[]` | the photos, in the order shown; 999 at most |
| `transition` | `"fade"`, `"cut"` | `"fade"` | how one photo gives way to the next: a cross-fade, or a hard cut |
| `transition_ms` | integer | `1000` | how long a cross-fade lasts, from 200 to 5000; not used with `"cut"` |
| `fit` | `"contain"`, `"cover"`, `"stretch"` | `"contain"` | how a photo fills the picture: whole, with black bands; filling it, cropped; or stretched to it |
| `music` | path or `null` | `null` | a sound file, played again until the slideshow ends and faded out there; `null`: silence |

Each slide:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `path` | path | required | the photo: JPEG, PNG, WebP, BMP, TIFF or GIF |
| `duration_ms` | integer | `5000` | how long it is on screen, the fades into it and out of it included: 1000 at least, and at least twice the fade |
| `name` | text | `""` | the name of its chapter; empty: “Photo N” |

A cross-fade of `T` overlaps two photos. Photo `k`, counted from 0, is alone on screen from the sum of the
durations of the photos before it, less `(k − 1) × T` (photo 0 from 0), and the slideshow lasts the sum of all
the durations less `(n − 1) × T`; with cuts, or with a single photo, `T` is 0. The title has one chapter for each
photo, at the moment from which it is alone on screen. BDStyler writes these chapters with every change of the
slideshow and again when a file that disagrees is opened, and only their names can be changed.

## menu

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `"Menu"` | its name in BDStyler; the disc does not show it |
| `resolution` | `"1920x1080"`, `"1280x720"` | `"1920x1080"` | the size of the menu, in pixels: it must be that of the disc (`disc.video_format`: `"1920x1080"` for `"1080"`, `"1280x720"` for `"720"`), or the project is refused with the check `menu.resolution_mismatch` until the menu is converted (its elements are then moved and resized with it, and the lengths of their effects scaled: the width of an outline, the offsets and the blur of a shadow) |
| `background` | [background](#background) | a dark color | |
| `music` | `{"path", "duration_ms", "fade_in_ms", "fade_out_ms"}` or `null` | `null` | a sound file played again and again while the menu is shown (experimental); `duration_ms`: its length, from its analysis; `fade_in_ms`, `fade_out_ms`: the fades of the sound at the start and at the end of the clip of the menu, once for the clip and not at each repetition, from 0 (none, the default) to 60000 (since 2.8.0, schema 14) |
| `clip_duration_ms` | integer or `null` | `null` | the length of the clip of a menu that moves (music or video background), from 1000 to 3600000: the player starts the menu again when the clip ends. `null`: automatic, at least 5 minutes, and at least as long as the video (up to 10), the music played whole (since 2.8.0, schema 14, [the length of a menu clip](../advanced-guide/04-menus-in-depth.md#the-length-of-a-menu-clip-and-the-fades-of-its-music)). With an `end_action`, also how long the menu is shown before it, a still menu included (`null`: 60000 for a still menu) |
| `end_action` | [action](#action) or `null` | `null` | what follows the menu once it has been shown for `clip_duration_ms` (experimental, schema 16): `"none"` stops the playback, `"jump_title"`, `"play_chapter"` or `"jump_menu"`; `null`, or a jump to the menu itself: a still menu stays, one that moves starts over ([the end of a menu](../advanced-guide/04-menus-in-depth.md#the-end-of-a-menu)) |
| `elements` | list of [elements](#elements) | `[]` | what the menu holds, from the back to the front: the last one is drawn over the others |
| `default_button_id` | id or `null` | `null` | the button selected when the menu shows up; `null`: the first visible button |
| `guides` | list of [guides](#guides) | `[]` | the guides of the editor, in the order they were drawn (schema 4) |
| `chapter_pages` | [chapter pages](#chapter-pages) or `null` | `null` | what makes this menu a page of the chapter menu of a title that BDStyler generated (since 2.2.0, schema 9) |

### chapter pages

The mark that BDStyler puts on each page of a chapter menu that it generates (**Generate the chapter menu…**, see
[Commands](commands.md)): it is how the application finds the pages of a title again to bring them up to date,
and how the check “the chapters of *title* have changed since the chapter menu was made”
([the checks](checks.md#menus-and-buttons)) knows which menu to look at. A page is otherwise a menu like any
other, with its elements and its buttons; the buttons carry no mark, they are told by what they do (play a
chapter of the title, play the title, go to a menu: a jump to a page of another title counts as the link to the page
before or after by its place on the page). Since 2.2.0, in schema 9; a file of schema 7 has no mark and
reads back as it was. [Chapter pages that are the disc's menu](../advanced-guide/04-menus-in-depth.md#chapter-pages-as-the-discs-menu)
have no field of their own: their series is read from their buttons.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `title_id` | id | | the title whose chapters the page lists; it need not exist (see below) |
| `columns` | integer, 1 to 5 | `3` | the columns of chapter buttons of the grid the page was laid out in |
| `rows` | integer, 1 to 4 | `2` | the rows of that grid |

The grid is kept because a page of two chapters looks the same in a grid of 2 × 1 and in one of 3 × 2: the
update lays the pages out in the grid they were made in. A grid outside these ranges is refused when the file is
read, and the project is not opened. The mark of a page whose title was deleted is kept (the page is then an
ordinary menu that the update refuses to touch), and a page that has no title yet because it comes from a
template is not judged until a video is put in the slot.

```json
"chapter_pages": { "title_id": "191a5292a5f94009b7af22173d5260e5", "columns": 3, "rows": 2 }
```

### a pop-up menu

The `popup` of a [title](#title) has the fields of a menu, and these differences
([Pop-up menus](../advanced-guide/04-menus-in-depth.md#pop-up-menus) says why):

* `name`, `background`, `music`, `clip_duration_ms` and `end_action` are kept but not used: the interface names the menu
  after its title, and the movie is what is behind it. The checks warn of a `background` that is not a color,
  and of a `music`;
* `resolution` must be the one of the disc, as for the other menus;
* `elements`: no two visible buttons may overlap, or the project is refused (`popup.buttons_overlap`).
  Without a visible button, the menu is not on the disc (a warning);
* the `actions` of its buttons act on the title that is playing, and each button closes the menu
  ([action](#action));
* the pictures and the shapes of its buttons apply as in the other menus, but a video thumbnail
  (`thumbnail_title_id`) is not shown: there is no background to show it in, so the play sign is burned in
  its place, and the checks warn (`popup.button_thumbnail`).

### guides

The lines that the editor shows over a menu when its rulers are on, and that the elements snap to when they
are moved. They help to place things and nothing more: a guide is not burned on the disc and changes nothing
in the pictures of the menu.

| Field | Type | Meaning |
|---|---|---|
| `orientation` | `"vertical"`, `"horizontal"` | a vertical guide is a vertical line, a horizontal one a horizontal line |
| `position` | integer | the `x` of a vertical guide, the `y` of a horizontal one, in pixels from the top left corner of the menu; from -1,000,000 to 1,000,000 |

A guide outside the menu (a guide at 5000 in a menu of 1920 × 1080, for instance) is kept as it is: the editor
neither shows it nor snaps to it.

### background

| Field | Type | Default | Meaning |
|---|---|---|---|
| `kind` | `"color"`, `"image"`, `"video"` | `"color"` | what is behind the elements. `"video"`: the video of `video_path` plays again and again behind them, [a video behind a menu](../advanced-guide/04-menus-in-depth.md#a-video-behind-a-menu) (experimental, never tried on a player; burned since 2.8.0, its `color` taking its place before) |
| `color` | color | `"#0B1220FF"` | also what is around a video that is `"contain"`, and what a transparent video lets through |
| `image_path` | path or `null` | `null` | |
| `video_path` | path or `null` | `null` | |
| `video_duration_ms` | integer or `null` | `null` | the length of the video of `video_path`, from its analysis, for the estimate of the size of the disc; `null`: not analyzed (since 2.8.0, schema 14) |
| `fit` | `"stretch"`, `"cover"`, `"contain"` | `"cover"` | how the picture or the video fills the menu: distorted to fill it, filling it and cropped, or whole with margins |

## elements

Every element has a `kind` — `"text"`, `"image"`, `"shape"` or `"button"` — and these fields:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `id` | id | | |
| `name` | text | `""` | its name in the editor |
| `rect` | `{"x", "y", "width", "height"}` | | its place and size; `x` and `y` are its top left corner, from the top left corner of the menu |
| `visible` | true / false | `true` | `false`: neither shown in the editor nor burned |
| `locked` | true / false | `false` | `true`: it cannot be moved or resized |
| `group_id` | text or `null` | `null` | the elements of a menu that have the same value are **grouped**: the editor selects and moves them together (schema 4). A value that only one element has means nothing: that element is not grouped. A group is not burned on the disc |

### text

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text` | text | `"Texte"` | `\n` starts a new line |
| `font` | [font](#font) | Arial, 48 | |
| `color` | color | `"#FFFFFFFF"` | |
| `align` | `"left"`, `"center"`, `"right"` | `"left"` | |
| `outline_color` | color | `"#000000FF"` | the color of the outline around its letters (schema 7) |
| `outline_width` | integer | `0` | how wide that outline is around each letter, in pixels, from 0 to 100; `0`: no outline (schema 7) |
| `shadow` | true / false | `false` | `true`: a [shadow](#shadow) is drawn under the text (schema 7) |
| `shadow_color`, `shadow_dx`, `shadow_dy`, `shadow_blur` | | | the [shadow](#shadow) (schema 7) |
| `name_title_id` | id or `null` | `null` | a title whose name the text shows: renaming that title, in the editor or from a [list of names](../advanced-guide/05-templates.md#names-of-the-videos), writes its new name in `text` (schema 13). Writing another `text` in the editor clears it. An id that no title has does nothing |

The outline is drawn under the letters, which are drawn over it as without it: a text whose `color` is not
opaque shows its outline through.

### image

| Field | Type | Default | Meaning |
|---|---|---|---|
| `path` | path or `null` | `null` | the picture |
| `fit` | `"stretch"`, `"cover"`, `"contain"` | `"contain"` | as for the background |
| `opacity` | integer | `100` | how opaque the picture is, in percent, from 0 to 100: `100` as the file is, `0` not drawn at all (schema 7). The marker drawn in place of a picture that cannot be found is always opaque |

### shape

| Field | Type | Default | Meaning |
|---|---|---|---|
| `shape` | `"rectangle"`, `"ellipse"`, `"triangle"`, `"diamond"`, `"pentagon"`, `"hexagon"`, `"octagon"`, `"star"`, `"heart"`, `"arrow"`, `"chevron"`, `"parallelogram"`, `"cross"`, `"banner"`, `"speech_bubble"` | `"rectangle"` | |
| `fill` | color | `"#3B82F6CC"` | |
| `stroke_color` | color | `"#00000000"` | the color of its outline |
| `stroke_width` | integer | `0` | the thickness of its outline; `0`: none |
| `corner_radius` | integer | `0` | rounded corners, for `"rectangle"` and `"speech_bubble"` |
| `rotation` | integer | `0` | how far the shape is turned about the center of its `rect`, in degrees, clockwise, from 0 to 359 (schema 7; before: `0`, `90`, `180` or `270`). See [below](#a-turned-shape) |
| `gradient` | true / false | `false` | `true`: the inside of the shape goes from `fill` to `gradient_color` (schema 7) |
| `gradient_color` | color | `"#1E3A8ACC"` | the color at the end of the gradient (schema 7) |
| `gradient_angle` | integer | `90` | the direction of the gradient, in degrees, clockwise, from 0 to 359: `0` from left to right, `90` from top to bottom (schema 7). It is counted from the shape: the gradient turns with it |
| `shadow` | true / false | `false` | `true`: a [shadow](#shadow) is drawn under the shape (schema 7) |
| `shadow_color`, `shadow_dx`, `shadow_dy`, `shadow_blur` | | | the [shadow](#shadow) (schema 7) |

The gradient fills the inside of the shape only: its outline keeps `stroke_color`. It runs across the whole
box of the shape, from the corner where it starts to the opposite one, and the two colors are mixed with
their opacity: a gradient to a transparent color fades out.

#### a turned shape

A shape is made in its `rect`, as if it were not turned, then turned as a whole about the center of that
`rect`. The `rect` itself does not turn: a turned shape may go beyond it, and what goes beyond the menu is
not drawn.

A shape turned by `90` or `270` covers the box that its `rect` becomes when it is turned with it: `width`
and `height` exchanged, its corner at `x + (width - height) // 2` and `y + (height - width) // 2` (`//`
rounds down: the box stays on whole pixels, and its center moves by half a pixel when the two sides differ
by an odd number). **That box is the one by which the shape is placed**: the editor keeps it inside the
menu, snaps it, aligns it and shows its frame. At any other angle, and for every other element, the box
that places an element is its `rect`. A shadow, the outline of a text and the points of a shape turned by
another angle never count: they are cut at the edge of the menu.

The [check of the frame](checks.md#menus) asks that the `rect` of a text, of an image and of a button, and the
`label_rect` of a button whose text is apart, be inside the menu. A shape may go beyond the menu: what is beyond is cut on the disc (the desktop editor
shows it around the menu). A shape is refused only when it is wholly outside: when neither its `rect`
nor the box above (the one that its `rect` becomes at a quarter turn) has a pixel in the menu, and two
boxes that only share an edge have none in common. The check does not read the `rotation` of a shape:
turning it never changes the answer. A shape that passes may therefore show nothing on the disc: it is
drawn where its `rotation` puts it, which may be wholly beyond the menu while one of the two boxes still
has a pixel in it.

Up to schema 6, a shape turned by `90` or `270` was made in the turned box and laid in its `rect`, and a
rectangle or an ellipse ignored its `rotation`. When such a file opens (the migration from schema 6 to 7),
each shape turned by a quarter gets the `rect` that draws the same picture (the box above, worked out the
other way), and a rectangle or an ellipse a `rotation` of `0`. A shape that carries `gradient` or `shadow`
is left as it is: only 2.0.0b3 wrote those fields in a schema 6 file, and it turned its shapes about
their center already ([the schemas](#the-schemas)).

#### shadow

The same fields for a text and for a shape, all of schema 7. The label of a button has them too, named with
`text_` in front, since schema 16 ([button style](#button-style)):

| Field | Type | Default | Meaning |
|---|---|---|---|
| `shadow` | true / false | `false` | `true`: the shadow is drawn |
| `shadow_color` | color | `"#00000099"` | its color; its opacity makes it lighter |
| `shadow_dx` | integer | `4` | how far it is moved to the right, in pixels, from -500 to 500; negative: to the left |
| `shadow_dy` | integer | `4` | how far it is moved down, from -500 to 500; negative: up |
| `shadow_blur` | integer | `6` | over how many pixels its edge is blurred, from 0 to 100; `0`: a sharp edge |

The shadow has the outline of what casts it: the letters of a text, with their outline when it has one; a
shape, its stroke included, as it is turned. It is drawn under the element, and shows through an element
that is not opaque.

The fields of an effect that is switched off (`shadow` or `gradient` at `false`, an `outline_width` of `0`)
are kept as they are and draw nothing. The interface offers narrower ranges than the file accepts: an
outline of 50 pixels, offsets of 200, a blur of 50.

### button

| Field | Type | Default | Meaning |
|---|---|---|---|
| `label` | text | `"Bouton"` | its text |
| `font` | [font](#font) | Arial, 40, bold | |
| `style` | [button style](#button-style) | | how it looks in its three states |
| `navigation` | `{"up", "down", "left", "right"}` | all `null` | the id of the button that each arrow of the remote goes to, in the same menu; `null`: the arrow does nothing |
| `actions` | list of [actions](#action) | `[]` | what it does when activated: track choices, then one destination (only the first destination is kept) |
| `thumbnail_title_id` | id or `null` | `null` | a title whose picture the button shows (since 2.2.0, experimental: the editor shows it, and the disc has it in the background of the menu). Without a picture that can be taken (a slot, a video that is not analyzed or not found), a button too small, BDStyler draws a play sign in its place. A button of a [pop-up menu](#a-pop-up-menu) shows none |
| `thumbnail_time_ms` | integer | `0` | the moment of that title to show, in milliseconds, from 0; taken as the picture of the video that shows then (after the end of the video, its last picture) |
| `label_rect` | `{"x", "y", "width", "height"}` or `null` | `null` | the box of the text apart from the picture, `x` and `y` counted from the top left corner of the button's `rect`, which is then the box of the picture; the two are one button. Only a button with a `thumbnail_title_id` uses it. `null`: the text is in the button (since 2.8.0, schema 14, experimental, [the text apart from the picture](../advanced-guide/04-menus-in-depth.md#the-text-apart-from-the-picture)) |
| `name_title_id` | id or `null` | `null` | a title whose name the `label` shows: renaming that title writes its new name in `label` (schema 13), as for a [text](#text) |

#### button style

| Field | Type | Meaning |
|---|---|---|
| `normal`, `selected`, `activated` | state style | the button at rest, when the remote is on it, and for a moment when it is pressed. Each: `fill` (color), `border_color` (color), `border_width` (integer), `text_color` (color) |
| `corner_radius` | integer | rounded corners, `12` by default; only a rectangle and a speech bubble have them |
| `shape` | text | the shape of the button, the same in its three states, since schema 10: `"rectangle"` (the default), or another of the fifteen values of the `shape` of a [shape element](#shape) |
| `image_path` | path or `null` | a picture for the three states, since 2.2.0 (schema 9). `null` by default: the button is drawn as a box. A state with a picture of its own (below) shows that one instead. Like every path of the file, it is written with `/` and is relative to the folder of the project when the picture is in it or below it |
| `image_fit` | text | how the picture fills the button, since 2.2.0 (schema 9): `"cover"` (the default: it fills the button and what overflows is cut), `"contain"` (all of it is seen, and the fill of the state shows in the rest of the button) or `"stretch"` (it takes the shape of the button) |

Each of the three states (`normal`, `selected`, `activated`) holds one more field since 2.2.0 (schema 9):

| Field | Type | Meaning |
|---|---|---|
| `image_path` | path or `null` | the picture of that state, `null` by default: the state shows the `image_path` of the button, or no picture if it has none |

A file of schema 7 or before has none of the three fields: it opens with a button drawn as a box, as it was.

The label of a button has an outline and a shadow since schema 16, the same in its three states, in seven more
fields of the style:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text_outline_color` | color | `"#000000FF"` | the color of the outline of the letters |
| `text_outline_width` | integer | `0` | how wide that outline is around each letter, in pixels, from 0 to 100; `0`: no outline |
| `text_shadow` | true / false | `false` | `true`: the shadow of the label is drawn |
| `text_shadow_color`, `text_shadow_dx`, `text_shadow_dy`, `text_shadow_blur` | | | the same as the fields of [a shadow](#shadow) without `text_`, with the same defaults and limits |

They are drawn in the pictures of the button, cut to what it covers
([the outline and the shadow of a button label](../advanced-guide/04-menus-in-depth.md#the-outline-and-the-shadow-of-a-button-label)).

#### font

| Field | Type | Default | Meaning |
|---|---|---|---|
| `family` | text | `"Arial"` | a font of the computer; another is used if it is missing (on Android, Liberation Sans always) |
| `size` | integer | `48` (a text), `40` (a button) | in pixels of the menu |
| `bold`, `italic` | true / false | `false` (bold `true` for a button) | |

## action

| `kind` | Does | Fields used |
|---|---|---|
| `"none"` | nothing; on a button of a pop-up menu, as without any action: closes it | |
| `"jump_title"` | plays a title from its start | `title_id` |
| `"play_chapter"` | plays a title from a chapter | `title_id`, `chapter_number` (1 = the first) |
| `"jump_menu"` | shows a menu | `menu_id`; `null`: the main menu |
| `"set_audio"` | chooses the audio track, by its number on the disc or by its language | `stream_number` (1 = the first), or `language` |
| `"set_subtitle"` | chooses the subtitles, by their number on the disc or by their language | `stream_number` (1 = the first), or `language`; both `null`: subtitles off |
| `"play_titles"` | plays several titles one after the other (since 2.11.0); a button only | `title_ids`, in the order played |
| `"resume"` | goes back to the video that was left for the menus (**experimental**, since 2.11.0, never tried on a player); a button of a menu of the disc only | none |

Every action has the seven fields; those its kind does not use keep their defaults: `title_id` and `menu_id`
`null`, `chapter_number` `1`, `stream_number` `null`, `title_ids` `[]`, `language` `null`. A track choice alone
makes sense only on a button: at the end of a title or at the start of the disc, an action must go somewhere.

`language` is an ISO 639-2 code, such as `"fre"` or `"eng"` (`"fra"` and `"fr"` are read as `"fre"`; `"und"` and
what is not a code are refused), with `stream_number` `null`: every movie started afterwards takes its first
track of that language, whatever the order of its tracks. A movie without a sound track in it plays its first
one; one without subtitles in it keeps its own “at start” setting. The disc keeps the choice until another one
of the same kind, by number or by language, replaces it.

`"play_titles"` names each title once, at least one; with a single title, it is the same as `"jump_title"`.
Each title goes on to the next one, and the last one then does what its own `end_action` says; a title started
any other way does what its own `end_action` says. `"resume"` leads back to where the video was left with the
Top Menu key or a button of its pop-up menu that goes to a menu, with the sound and the subtitles that it had;
with no video to resume, the button does nothing
([Resume playback](../advanced-guide/04-menus-in-depth.md#resume-playback-experimental)).

On a button of the [pop-up menu](#a-pop-up-menu) of a title, `"set_audio"` and `"set_subtitle"` change the
track of the movie that is playing, at once (by a language too: the movie's first track of it);
`"play_chapter"` with the `title_id` of that same title goes to the chapter without starting the movie again,
and `"jump_title"` with it, to its start. The other destinations leave the movie, as from any menu; a
`"play_titles"` that begins with the title playing starts it again from its beginning. `"resume"` is refused
there.

## coloring

Written for a project made from a template: how its colors change from one color scheme of the template to
another. An element whose color was changed by hand keeps its color.

| Field | Type | Meaning |
|---|---|---|
| `template` | text | the template, `"movie"` for instance |
| `variants` | list of texts | its color schemes |
| `slots` | list | one per color of the template: `colors` (its color in each scheme, in the order of `variants`), `current` (its color now) and `uses` (what it paints: `"id:field"`, such as `"…:background.color"` or `"…:style.selected.fill"`) |

## An example

A title with its pop-up menu, and a menu of the "Movie" template. Of each of the two menus, one button is
shown; the other elements are left out:

```json
{
  "format": "bdstyler-project",
  "schema_version": 16,
  "app_version": "2.14.0",
  "saved_in": "C:/Movies/Summer Holiday",
  "project": {
    "name": "Summer Holiday",
    "disc": {
      "volume_label": "SUMMER_HOLIDAY",
      "frame_rate": { "numerator": 24000, "denominator": 1001 },
      "video_format": "1080",
      "disc_type": "bd25",
      "video_quality": "standard",
      "ac3_bit_rate": "auto",
      "normalize_loudness": false,
      "subtitle_size": "normal",
      "subtitle_color": "white",
      "subtitle_outline": "normal",
      "subtitle_margin": "normal",
      "subtitle_box": false,
      "subtitle_font": ""
    },
    "titles": [
      {
        "id": "191a5292a5f94009b7af22173d5260e5",
        "name": "Movie",
        "source_path": "videos/beach.mp4",
        "chapters": [
          { "time_ms": 0, "name": "Chapter 1" },
          { "time_ms": 5000, "name": "Chapter 2" }
        ],
        "audio_tracks": [
          { "stream_index": 1, "enabled": true, "language": "eng", "label": "AAC stereo", "default": true, "audio_mode": "auto" }
        ],
        "subtitle_tracks": [],
        "encoding": "auto",
        "copy_unchecked": false,
        "deinterlace": "auto",
        "end_action": { "kind": "jump_menu", "title_id": null, "menu_id": null, "chapter_number": 1, "stream_number": null, "title_ids": [], "language": null },
        "popup": {
          "id": "b1db1b0afaf946e99db11f6f271e4200",
          "name": "Pop-up menu",
          "resolution": "1920x1080",
          "background": { "kind": "color", "color": "#0B1220FF", "image_path": null, "video_path": null, "fit": "cover" },
          "music": null,
          "elements": [
            {
              "kind": "button",
              "id": "0a53bada688c4945b97cdb1f72a15cbe",
              "name": "Close",
              "rect": { "x": 607, "y": 938, "width": 145, "height": 60 },
              "visible": true,
              "locked": false,
              "group_id": null,
              "label": "Close",
              "font": { "family": "Arial", "size": 30, "bold": false, "italic": false },
              "style": {
                "normal": { "fill": "#FFFFFF1F", "border_color": "#FFFFFF00", "border_width": 0, "text_color": "#FFFFFFFF", "image_path": null },
                "selected": { "fill": "#C0262DFF", "border_color": "#FFFFFFFF", "border_width": 3, "text_color": "#FFFFFFFF", "image_path": null },
                "activated": { "fill": "#FFFFFFFF", "border_color": "#C0262DFF", "border_width": 3, "text_color": "#0B1220FF", "image_path": null },
                "corner_radius": 10,
                "image_path": null,
                "image_fit": "cover",
                "shape": "rectangle",
                "text_outline_color": "#000000FF",
                "text_outline_width": 0,
                "text_shadow": false,
                "text_shadow_color": "#00000099",
                "text_shadow_dx": 4,
                "text_shadow_dy": 4,
                "text_shadow_blur": 6
              },
              "navigation": { "up": null, "down": null, "left": null, "right": null },
              "actions": [],
              "thumbnail_title_id": null,
              "thumbnail_time_ms": 0
            }
          ],
          "default_button_id": "0a53bada688c4945b97cdb1f72a15cbe",
          "guides": []
        },
        "slideshow": null
      }
    ],
    "menus": [
      {
        "id": "d0d357d87baa4b01b08f35175ff08c84",
        "name": "Main menu",
        "resolution": "1920x1080",
        "background": { "kind": "color", "color": "#0B0B10FF", "image_path": null, "video_path": null, "fit": "cover" },
        "music": null,
        "elements": [
          {
            "kind": "button",
            "id": "2516edbd87374a739a4a473aff561718",
            "name": "",
            "rect": { "x": 760, "y": 650, "width": 400, "height": 96 },
            "visible": true,
            "locked": false,
            "group_id": null,
            "label": "Play",
            "font": { "family": "Arial", "size": 44, "bold": true, "italic": false },
            "style": {
              "normal": { "fill": "#FFFFFF0F", "border_color": "#FFFFFF40", "border_width": 2, "text_color": "#E5E5E5FF", "image_path": null },
              "selected": { "fill": "#C0262DFF", "border_color": "#C0262DFF", "border_width": 2, "text_color": "#FFFFFFFF", "image_path": null },
              "activated": { "fill": "#F2F2F2FF", "border_color": "#F2F2F2FF", "border_width": 2, "text_color": "#0B0B10FF", "image_path": null },
              "corner_radius": 8,
              "image_path": null,
              "image_fit": "cover",
              "shape": "rectangle",
              "text_outline_color": "#000000FF",
              "text_outline_width": 0,
              "text_shadow": false,
              "text_shadow_color": "#00000099",
              "text_shadow_dx": 4,
              "text_shadow_dy": 4,
              "text_shadow_blur": 6
            },
            "navigation": { "up": null, "down": null, "left": null, "right": null },
            "actions": [
              { "kind": "jump_title", "title_id": "191a5292a5f94009b7af22173d5260e5", "menu_id": null, "chapter_number": 1, "stream_number": null, "title_ids": [], "language": null }
            ],
            "thumbnail_title_id": null,
            "thumbnail_time_ms": 0
          }
        ],
        "default_button_id": "2516edbd87374a739a4a473aff561718",
        "guides": [
          { "orientation": "vertical", "position": 960 },
          { "orientation": "horizontal", "position": 540 }
        ]
      }
    ],
    "top_menu_id": "d0d357d87baa4b01b08f35175ff08c84",
    "first_play": { "kind": "jump_menu", "title_id": null, "menu_id": null, "chapter_number": 1, "stream_number": null, "title_ids": [], "language": null },
    "coloring": null
  }
}
```

The `media` of the title is left out: it is written at the first analysis.
