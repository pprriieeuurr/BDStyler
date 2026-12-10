# 2. Video and audio

## The picture of a movie

Every movie of a BDStyler disc is, on the disc:

* **H.264** (AVC), High profile, level 4.1;
* **1920 × 1080**, 16:9, square pixels, 4:2:0 in 8 bits, BT.709 colors;
* at the **frame rate of the disc** ([below](#the-frame-rate-of-the-disc)), with a key picture at least
  every second and one at the start of each chapter;
* at most **40 Mbit/s**, with a 30 Mbit buffer.

The picture is fitted into the frame without being cut: a smaller video is enlarged, a larger one (4K)
reduced, and a picture of another shape gets black bars. This is the ffmpeg filter that `bdmvkit` gives,
here for a disc at 23.976 frames per second:

```text
scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24000/1001
```

> [!WARNING]
> This filter takes the pixels of the video as square. A video whose pixels are not square — the
> *anamorphic* videos: a copy of a DVD at 720 × 576 or 720 × 480, HDV and some AVCHD camcorders at
> 1440 × 1080 — comes out of BDStyler 1.1.0 distorted: a 16:9 DVD at 720 × 576 fills 1350 × 1080 instead of
> 1920 × 1080. Until this is corrected, give BDStyler a copy with square pixels:
>
> ```text
> ffmpeg -i dvd.mkv -vf "scale=trunc(iw*sar/2)*2:ih,setsar=1" -c:v libx264 -crf 16 -c:a copy square.mkv
> ```

## The encodings

The **Video** setting of the **Compile disc** dialog (`video_quality` in the project file) chooses how
the movies are encoded. It applies to the whole disc.

| Setting | Value in the file | Encoding |
|---|---|---|
| **Standard quality (CRF 19)** | `standard` | constant quality, CRF 19: the encoding of `bdmvkit` |
| **High quality (CRF 17)** | `high` | constant quality, CRF 17; nothing else changes |
| **Fitted to the disc** | `fit` | the average rate that fills the disc chosen ([below](#fitted-to-the-disc)) |

At constant quality, the size of a movie depends on its pictures: a quiet interview takes far less room
than a football match of the same length. The lower the CRF, the more faithful the picture and the larger
the file; 19 is already very good.

Each movie is encoded by ffmpeg with x264, with these options (here for a disc at 23.976 and the standard
quality):

```text
-c:v libx264 -preset medium -crf 19 -profile:v high -level 4.1
-maxrate 40000000 -bufsize 30000000
-x264-params bluray-compat=1:slices=4:aud=1:nal-hrd=vbr:keyint=24:min-keyint=1:force-cfr=1
-r 24000/1001 -pix_fmt yuv420p -aspect 16:9
-color_primaries bt709 -color_trc bt709 -colorspace bt709
-forced-idr 1 -force_key_frames <the start of each chapter>
```

* `bluray-compat=1` is the Blu-ray mode of x264, which keeps the structure of the pictures within what
  the format allows; `slices=4` cuts each picture into four slices, as level 4.1 needs at 1920 × 1080;
  `aud=1` puts an access unit delimiter before each picture; `nal-hrd=vbr` makes the stream announce its
  buffer model (40 Mbit/s at most, 30 Mbit of buffer).
* `keyint` is the frame rate rounded (24, 25 or 30): a key picture at least every second, where a player
  can start. `force-cfr=1` keeps the frame rate constant.
* At 25 and 29.97 frames per second, x264 also gets `fake-interlaced=1:pic-struct=1`
  ([below](#the-frame-rate-of-the-disc)).
* `-forced-idr 1` with `-force_key_frames` starts each chapter on an IDR picture, where a player can jump.

BDStyler builds the same command as `bdmvkit` 0.8.0 (a test compares them) and runs it itself, for a real
progress bar and an immediate stop. The streams are chosen by their index in the file, which leaves out
the cover pictures that some files carry.

### Fitted to the disc

**Fitted to the disc** encodes each movie at an average rate (`-b:v`) instead of a constant quality, so
that the disc is full, no more. The rate is computed as `bdmvkit.plan.plan_disc` computes it:

```text
room    = the disc (25,025,000,000 or 50,050,000,000 bytes) less 3 %
          less 16 MB for the files of the disc,
          32 MB for each menu (and, for a menu with music, its picture at 8 Mbit/s and its sound
          at 192 kbit/s for as long as its clip lasts),
          about 6 MB for each movie (its files, and the slack of the video buffer)
beside  = for each movie: its sound tracks, and 256 kbit/s for each subtitle track
share   = (room × 8 ÷ 1.08 − Σ beside × length − Σ copied video × length)
          ÷ the total length of the movies to encode
rate    = for each movie to encode: the share, at most 40 Mbit/s,
          and at most 48 Mbit/s ÷ 1.08 less what goes beside it
```

1.08 is the share of the transport stream (packet headers, tables); 48 Mbit/s is the most that a Blu-ray
transport stream carries. A sound track counts for its rate on the disc: 192 kbit/s for AC-3 stereo,
448 kbit/s for AC-3 5.1, 640 kbit/s (the maximum) for a copied AC-3 track. The 3 % kept aside covers what
the encoder misses of its average: the encoding is made in one pass, and the real sizes differ a little
from the computed ones.

* When the **Compile disc** dialog opens, the rate is computed from the lengths that the analysis
  gave; it is computed again as the disc is written, from the lengths ffprobe measures then.
* Movies whose video is copied ([below](#copy-without-re-encoding-experimental)) are made first and take
  their real room; the others share what is left.
* Below **6 Mbit/s** on average, a high-definition picture visibly suffers: the checks warn, and suggest a
  BD-50 or several discs.
* When the sound, the subtitles and the menus already fill the disc, there is nothing to share: the checks
  stop the compilation.

### Draft mode

**Draft mode: fast encoding, NOT compliant (for tests)** encodes with `-preset ultrafast -crf 24`. The
fastest settings of x264 leave out what a Blu-ray needs: the video comes out in the Baseline profile,
which no player is required to read. The menus are encoded quickly too, and a copied video is still
copied. A draft is for checking a project on a computer (in VLC, for instance): BDStyler never offers to
burn one, and its report says so.

### What the size gauge counts

The **size gauge** of the main window ([The window](../user-guide/en/04-the-window.md#the-size-gauge))
shows the most that the disc may take, as the **Size** line of the **Compile disc** dialog counts it
([Checks](../reference/checks.md#the-size-gauge)). It is the same arithmetic, `BdmvkitWriter.size_bound` and
`video_rates`, asked by `core.pipeline.disc_usage` from the plan alone: no ffmpeg, no video file and no
picture is looked at, so it can follow every edit.

* **At constant quality** (standard, high), the size of a movie is not known before it is encoded, so every
  movie counts at the peak rate of the stream, **40 Mbit/s**, with its sound tracks at the rate of their
  codec and 256 kbit/s for each subtitle track, then the 1.08 of the transport stream, the files of each
  movie, and the menus: a number that the encoding stays below, never one it reaches. The disc of a quiet
  film is far smaller. The gauge says "≤", hatches its bar, and, when the number exceeds the disc, adds to
  its tooltip the average rate that **Fitted to the disc** would give. One title of 76 minutes with a
  stereo AC-3 track and a menu already counts for 25.07 GB, more than a BD-25 holds (25.025 GB): any long
  film reads as "perhaps more than a BD-25", though it often fits.
* **Fitted to the disc**: the video of each movie is at the average rate computed for the lengths of the
  analysis ([above](#fitted-to-the-disc)), and the number is the disc so filled, about 97 % of its room (the
  3 % reserve is kept aside), less when the 40 Mbit/s peak caps the rate (a short film). The bar is solid.
  While a length is not known, the gauge reads "Size unknown"; when nothing is left for the picture after
  the sound, the subtitles and the menus, the bar is red and the tooltip says so.
* **A copied video** counts at the peak rate at constant quality (its examination holds it below). With
  **Fitted to the disc** it counts at the rate measured when it was analysed (the peak while that rate is
  not known), and the encoded movies share what it leaves.
* **Past 90 % of the room** of the disc chosen, the bar is amber and the tooltip says that no disc filled
  close to its capacity has been burned yet. The 90 % is where the display changes, not a safety margin:
  the number is an upper bound, and nothing in the gauge says that a disc is safe to burn.
* **Not a draft**: the gauge counts the disc as it is written at the quality chosen. With **Fitted to the
  disc**, ticking **Draft mode** makes the dialog count a draft instead (constant quality: the encoding
  chosen is ignored), so its size line then differs from the gauge's; the gauge is greyed out while that
  dialog is open.

## The frame rate of the disc

A disc has **one** frame rate, for all its movies and menus. `bdmvkit` 0.8.0 writes three:

| Frame rate | Format on the disc | For |
|---|---|---|
| **23.976** (24000/1001) | 1080p | films, and cameras set to "24p" |
| **25** | 1080i | Europe: television, camcorders, phones set to 25 or 50 frames per second |
| **29.97** (30000/1001) | 1080i | phones at 30 or 60 frames per second, cameras of America and Japan |

A Blu-ray allows 25 and 29.97 frames per second at 1080 lines only in an interlaced format. BDStyler
encodes whole pictures all the same and marks them for that format (x264 `fake-interlaced`, a usual
technique): the pictures are not cut into fields. A title can ask for real fields instead, on these two
rates only (experimental: [Real 1080i](#real-1080i-keeping-the-fields-experimental)).

A video at another frame rate is converted by repeating or dropping pictures (the `fps` filter), without
any change of speed or pitch, and the checks warn: on a disc at 23.976, a 25 fps video loses about one
picture in 25, and a 30 fps video one in five, which shows as small jerks in slow pans. Choose the frame rate of
most of your videos.

A new project on a computer is at **23.976**, and the desktop interface of BDStyler 1.0 has no setting for
it yet. To change it:

* **on Android**, the **Disc** tab of the editor has one, and the quick disc chooses it from the videos
  (the frame rate closest to each video, a 50 or 60 fps video counting as 25 or 30, the one of the
  greater length). That tab also lists **24**, which BDStyler 1.1.0 cannot compile: choose 23.976
  instead;
* **in the project file**: close the project, open the `.bdstyler` file in a text editor, and change
  `frame_rate` in `disc` ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)):

  ```json
  "frame_rate": {"numerator": 25, "denominator": 1}
  ```

  The values that compile are `24000/1001`, `25/1` and `30000/1001`; any other is refused when the disc
  is compiled.

## Interlaced videos

A video made of fields — a camcorder in 1080i, a television recording, a DVD — shows a "comb" on moving
edges when its two fields are shown as one picture. Since 1.2.0, BDStyler **deinterlaces** such a video
while it encodes it: the disc holds whole pictures, as everything else BDStyler makes.

The **Deinterlacing** choice of a title (`"deinterlace"` in the [project file](../reference/project-file.md))
sets what is done:

* **Automatic (from the analysis)**, the default: the video is deinterlaced if the field order that
  `ffprobe` reports for its stream says that it is interlaced, and left as it is otherwise.
* **Do not deinterlace** (`off`): the video is encoded as it is. An interlaced one keeps its comb, and
  the checks say so. This gives the picture that BDStyler made before 1.2.0.
* **Always deinterlace** (`on`): for a file that the analysis calls progressive but whose pictures show a
  comb, because the stream does not say that it is interlaced. A truly progressive video loses a little
  vertical sharpness.
* **Keep the fields (experimental)** (`fields`): the fields are kept and written as real 1080i, on a disc
  at 25 or 29.97 frames per second and under conditions that [follow](#real-1080i-keeping-the-fields-experimental).
  Never chosen by *Automatic*, and **not tried on a player yet**.

The filter is `bwdif=mode=send_frame:parity=auto:deint=all` (the `bwdif` of ffmpeg). `send_frame` makes
one picture of each pair of fields, at the frame rate of the video: a 25i video becomes 25 pictures per
second, a 29.97i video 29.97. The filter comes **before** the one that fits the picture to the disc
(size, frame rate, black bars): on a disc at 23.976, a 59.94i video is first deinterlaced to 29.97 pictures
per second, then one picture in five is dropped. The picture shown above the chapters, in the chapter
editor, follows the same choice.

What it does not do:

* **The order of the fields is not a setting.** `parity=auto` follows the flag of each picture and, when
  there is none, takes the top field first. A video that is flagged wrongly, or not at all, with the
  bottom field first, may come out with a jerky motion: nothing in BDStyler corrects it.
* **A telecined film** (24 pictures a second spread over 29.97 fields) is not recognised as such: it is
  deinterlaced, or not, like any other video, according to its field order: BDStyler does not give it back
  its 24 whole pictures. Do that first, with the `fieldmatch` and `decimate` filters of ffmpeg.
* **Progressive pictures stored as fields (PsF)** are not told apart: some cameras and broadcast files
  record 25 or 29.97 whole pictures a second as pairs of fields, and the flag of the file says
  interlaced. *Automatic* deinterlaces such a video (`deint=all`) though there is no comb in it, which
  costs a little vertical sharpness for nothing (measured on a test film: SSIM 0.989 against the source,
  0.998 left as it is). Choose **Do not deinterlace** for that title; the warning about a possible comb
  that the plan then gives is only a precaution, there is none in whole pictures.
* **An interlaced video is never copied.** In **Copy without re-encoding** the video would go through no
  filter, so BDStyler encodes it instead and says why; the same happens with **Always deinterlace**.
* **The fields are kept only on request.** With the three choices above the picture is deinterlaced, and the
  disc is marked as interlaced at 25 and 29.97 frames per second only to satisfy the format
  ([above](#the-frame-rate-of-the-disc)). Real 1080i is the fourth choice, below.

The report of the analysis of a video (its tooltip in the project tree, **Titles › Analysis report**) has
a **Deinterlacing** line that says which case the title is in, and the
[checks](08-checks-and-diagnosis.md) list it among the warnings of the plan. The qualification disc has a title for it (`--interlaced`, [QUALIFICATION.md](../QUALIFICATION.md)); it has not
been tried on a player yet.

### Real 1080i: keeping the fields (experimental)

**Keep the fields (experimental)** (`"deinterlace": "fields"`) writes the video as real 1080i: the two
fields of each picture stay what they are, so the motion keeps its 50 or 59.94 steps a second and nothing
is softened by a deinterlacer. It is **experimental and has not been tried on a player yet**: the
qualification disc has a checklist for it (`--fields`, section J of [QUALIFICATION.md](../QUALIFICATION.md)).
*Automatic* never chooses it; you pick it for a title.

The fields can be kept only when the picture goes to the disc **untouched**, because the filters that fit
a picture to a disc (scaling, black bars, a change of frame rate) work on whole pictures and would mix the
two fields. BDStyler checks it for each title, and every condition that is not met is named in the warnings
of the plan (`title.fields_unavailable`, [checks](../reference/checks.md)):

* the disc is at **25 or 29.97** frames per second, the only 1080i that the format has. A project on a
  computer is at 23.976, and the desktop interface has no setting for the rate yet: use the recipe
  [above](#the-frame-rate-of-the-disc), `"frame_rate": {"numerator": 25, "denominator": 1}` in `disc` of the
  project file, or set it on Android;
* the video is **1920 × 1080** and runs at **the rate of the disc**: a 1080i50 file on a 25 disc, a
  1080i59.94 file on a 29.97 disc (`ffprobe` calls them 25 and 29.97 frames per second);
* its colours are **4:2:0** (a 4:2:2 file, from a professional camera, is not kept as fields);
* the analysis calls the video interlaced **and** knows which field comes first (`tff` or `bff`, from the
  field order that `ffprobe` reports). A project analysed before this choice existed has no field order:
  **Titles › Analyze again**, the plan says so.

When all of that holds, the title is encoded with its fields, the first one being the one the analysis found
(the plan says which): x264 gets `tff=1:pic-struct=1` or `bff=1:pic-struct=1` in place of the
`fake-interlaced=1:pic-struct=1` of `bdmvkit`, and the plan warns that the title is experimental
(`title.fields_native`). The stream then says, picture by picture, that it is made of fields (MBAFF), top or
bottom first. The playlists of the disc say 1080i at 25 or 29.97 as for every other title of that disc, so a
disc may mix titles with fields and titles deinterlaced into whole pictures.

When one condition is not met, the title is **treated as in the Automatic mode**: deinterlaced if the
analysis says that it is interlaced, left as it is otherwise (a progressive file is not softened), and the
plan names the reasons. That is a deliberate choice: asking for the fields never forces a deinterlacing on a
file that does not need it.

What it does not do:

* **No other frame rate and no other size.** A 1080i video at 23.976, a 1440 × 1080 one or a 720 × 576 DVD
  falls back as above; there is no setting that converts it to fields.
* **No copy.** **Copy without re-encoding** is refused for a title that asks for its fields (the plan says
  "1080i natif demandé"); the video is encoded with its fields instead.
* **One order for the whole video**: the one `ffprobe` reports for the stream. A file whose order changes
  halfway is not corrected, and neither is one whose label is wrong (a container can say `bb` over pictures
  that are top field first): the clip would then be written in the wrong order and the motion would shake.
  `idet` (`ffmpeg -i file -vf idet -f null -`) says which order the pictures really have.
* **No proof of playback.** The software checks of the qualification disc read the clip back with
  `ffprobe` (`field_order`), `idet` and the SPS of the stream, and judge that the fields are those of the
  source; whether a given player shows them in the right order, smoothly, is what the checklist asks.

## Copy without re-encoding (experimental)

**Copy without re-encoding (experimental)**, in the **Video** setting of a title (`"encoding": "remux"` in
the file), puts the video on the disc as it is: no loss at all, and much faster. Only the sound and the
subtitles are made again. Since x264 no longer makes the stream follow the rules, BDStyler checks them
itself, twice.

**Before**, from the analysis: the video must already be compliant and be H.264 at 1920 × 1080,
progressive, at 23.976 frames per second (the only copy allowed in 1.0), 16:9, at the frame rate of the
disc. If not, the checks say why, and the video is encoded.

**After**, once its clip is made, BDStyler reads the video stream picture by picture. It must have:

* the Main or High profile, level 4.1 at most, 4:2:0 in 8 bits;
* square pixels and whole pictures (no fields);
* at most 4 reference pictures, at most 3 B pictures in a row;
* a NAL HRD that announces at most 40 Mbit/s and a 30 Mbit buffer;
* at least 4 slices in each picture;
* an IDR picture first, then a key I picture at least every second, an access unit delimiter before each
  picture, one SPS for the whole stream, and no other layer or view (SVC, MVC 3D).

The chapters cannot become key pictures where the project places them, as an encoding makes them: each one
moves onto the nearest IDR picture that a player can start from. Two chapters on the same picture would
shift the numbers of the following ones, and the menus would jump to the wrong scene: the copy is then
refused. The picture that the chapter editor shows at a chapter is the one of the source video at that
instant, so for a copy it can differ from the picture the chapter will start on; the editor says so under
the picture. Chapters found by [the detection](#detecting-chapters-in-the-picture-and-the-sound) are
ordinary chapters and move in the same way.

A copy that fails the examination is deleted, and the video is encoded after all, with a warning. Copied
videos are made first; with **Fitted to the disc**, the other movies share what they leave.

One set-top player has played a copied video so far: the bonus of the qualification disc, on the LG
BD350 (December 2026), smooth to its end, its second chapter found at once, fast forward and rewind
resuming with the sound. Check such a disc on yours before you burn several. **Always re-encode** (`"transcode"`) is the same as **Automatic** (`"auto"`) in 1.0: the video is
always encoded.

## Detecting chapters in the picture and the sound

**Detect**, in the chapter editor of the **Title** pane, finds chapters in the video itself: where a black
picture or a silence ends, or where the scene changes. The user guide says how to use it
([Detecting chapters from the picture and the sound](../user-guide/en/05-videos-and-titles.md#detecting-chapters-from-the-picture-and-the-sound)).
This section says what it does.

The result is a list of ordinary chapters. The project file holds no more than with chapters typed in, and
the disc is made from them in the same way: for a video copied without re-encoding, each chapter moves onto
the nearest IDR picture ([above](#copy-without-re-encoding-experimental)). The field of the minimum gap
does not go below 30 seconds, and a copy that passes the examination has a key picture at least every
second, so two detected chapters share an IDR picture only if two IDR pictures in a row are 30 seconds
or more apart. A key picture need not be an IDR picture, so the examination does not make this
impossible, only unlikely. Chapters typed in closer than that can still land on the same picture, and
the copy is then refused.

### How the video is read

* **One pass of ffmpeg**, `-f null`, with one filter chain for each stream that the method reads: the
  video for **Black frames** and **Scene changes**, the sound for **Silences**, both for **Black and
  silence**. Only these streams are decoded, so a search for silences does not touch the picture. The
  progress comes from `-progress`, like an encode, and **Cancel** stops ffmpeg.
* **The filters** are `blackdetect`, `silencedetect` and `scdet`. Each one writes what it finds to the
  log of ffmpeg, at the `info` level (`-v repeat+info`: `repeat` so that two equal lines are never folded
  into "Last message repeated"), and BDStyler reads those lines as they come. It does not ask ffmpeg
  for a report file: a file does not survive a change of picture size or of sound layout in the middle of
  the video (see **When the picture or the sound changes in the middle** below). The lines of the
  detectors are kept apart from the rest of what ffmpeg writes, which still explains a failure. What
  ffmpeg puts in front of a line to name its author depends on its version: the name of the filter
  (`[blackdetect @ 0x…]`) up to ffmpeg 8.0, and from 8.1 the name that the filter chain gave it
  (`[Parsed_blackdetect_1 @ 0x…]`). BDStyler reads both, and the words after the bracket are the same.
  This was checked on ffmpeg 6.1 with real files, and for 8.1 and later against the source code of
  ffmpeg 8.0, 8.1 and 9.0 and with ffmpeg 6.1 made to write the new form, not with an ffmpeg of 8.1 or
  later.
* **The standard output** keeps the progress (`-progress pipe:1`), nothing else.
* **A temporary folder**, `bdstyler-detect-…`, is made only for a search that listens (see **A second,
  very short run**): it holds the two small files of that run, under bare names, and is the folder that
  ffmpeg runs in, so that no path goes into the command but that of the source file, which is named by
  its full path. It is removed when the search ends, whatever its outcome. A search for black pictures or
  for scene changes makes none.
* **The picture** is reduced to 320 pixels wide (`scale=320:-2:flags=area`) before `blackdetect` and
  `scdet`, so that the thresholds mean the same for a video of any size. It is not for speed: on a 1080p
  and on a 4K file it was no faster than without (up to a third slower), since the decoding takes most of
  the time.
* **The sound** that `silencedetect` listens to is the first track of the title that is ticked (the one a
  disc plays first); if none is ticked, the first audio stream of the file.
* **A second, very short run** follows a search that listens (**Silences**, **Black and silence**). The
  pass writes, through a second output, the first packet of the video (copied, not decoded), and a run of
  ffmpeg that reads the video alone writes the same packet. The difference of the two times is the time
  that the picture starts at on the clock of the pass, and it is taken off every time that the pass found
  (see **The times** below). The second run decodes nothing and lasts a fraction of a second; a search
  for black pictures or for scene changes reads the picture alone and needs neither it nor the folder.

### What each level asks for

| Sensitivity | Black frames: level of black, shortest | Silences: level, shortest | Scene changes: score |
|---|---|---|---|
| Low | 0.06, 0.8 s | −45 dB, 2.0 s | 25 |
| Normal | 0.10, 0.5 s | −35 dB, 1.5 s | 10 |
| High | 0.15, 0.3 s | −30 dB, 1.0 s | 5 |

The level of black is `pix_th` of `blackdetect`, the level of silence the `noise` of `silencedetect`, the
score the `threshold` of `scdet`. **Normal** is the set that BDStyler was developed with; **Low** and
**High** are starting points. All three were checked only on test videos made for the purpose (black
windows, a tone with silent stretches), not on a collection of real recordings: a very short black
picture or silence is missed at **Normal** and may need **High**, and a noisy or letterboxed recording
may call for other values. The detection finds what the filters report; it cannot tell an advertising
break from a fade.

### From the log to the chapters

* **The log is read for what the detectors say**: the start and the end of a black picture
  (`black_start`, `black_end`), of a silence (`silence_start`, `silence_end`) and the instant of a cut
  (`lavfi.scd.time`). The detectors apply their minimum duration before they write, so everything in the log
  counts. A black picture or a silence that lasts to the end of the file is closed there by the detector
  (at the last picture, at the end of the sound), so it ends where the file does and gives no chapter: a
  chapter at the very end would be shorter than the minimum gap.
* **A chapter goes where the black picture or the silence ends**, since the programme starts again when
  it stops; at the cut for a scene change; at the end of each stretch that is both black and silent for
  **Black and silence**.
* **The times** are counted on the clock of the video alone, which is that of the picture that the chapter
  editor shows: a transport stream whose time stamps start at 10 seconds gives the same chapters as one
  that starts at 0. ffmpeg starts the clock of a transport stream at the first time stamp of the streams
  that a command reads, and the sound and the picture of a television capture rarely start together (they
  are a fraction of a second apart): a pass that read the sound would count from the sound, and the same
  silence would be at another time than the same black picture. BDStyler therefore puts every time of a
  pass that listens on the clock of the video (see **A second, very short run** above); what falls before
  the first picture is cut off, a time that would be negative is 0. The times are then rounded down to the
  millisecond, so that a chapter is never after its picture. ffmpeg prints six significant digits, so
  beyond 1000 seconds a time is a multiple of 10 ms and beyond 10000 seconds of 100 ms, which is of no
  consequence next to a gap of 30 seconds or more. A Matroska or MP4 file is counted, by every method and
  by the picture of the editor, from the start of the file: if its picture starts after its sound, the
  chapters are that much later than the first picture.
* **The merge** takes the places in time order. One is kept if it is at least the minimum gap after the
  last one kept (the first chapter, at 0, counts) and at least the gap before the end of the video, so
  that the last chapter is never shorter than the gap; of a group of places closer together than the
  gap, the first one is kept. The length that counts is that of the picture, which the sound can outlast.
* **At most 999 chapters.** If more would be kept, the gap is raised, by the least that makes them fit,
  rather than the end of the film being left without chapters. 999 is the number that authoring tools
  commonly allow and above which `bdmvkit` warns; the limits of the BD-ROM format are not public. It also
  keeps the encoder's command line within what Windows allows (32,767 characters): each chapter is a time
  in it, and 999 of them take about 13,000.
* **Nothing else changes** in the project: the list replaces that of the title, in one step for **Undo**.

### When the picture or the sound changes in the middle

Some files change in the middle: the picture goes from one size to another (two recordings joined), or
the sound from one layout to another, such as a film in 5.1 and its adverts in stereo, or from one
sample rate to another. ffmpeg then rebuilds its whole chain of filters at that point. A detector that
had found something before the change is thrown away with the old chain, and the new one starts from
nothing. The log of ffmpeg keeps what the old detector had found, which is why BDStyler reads the log and
not a report file: with a file for each detector, the new chain would empty it and everything before the
change would be lost, silently, with a plausible list.

* **What is joined.** A black picture or a silence that spans the change is written in two parts, one
  closed by the old detector at the change and one opened by the new one just after (for a black
  picture, about a picture later, and 0.16 s was measured when it was the sound that changed; the two
  parts of a silence touch). BDStyler puts two such parts together when one ends and the other begins
  within one second, and counts one interval, so the chapter is at the end of the second part. The log
  does not say which detector wrote a line, and the address that it prints cannot be trusted to (ffmpeg
  may give the new detector the address of the old one), so the times alone decide. Two black pictures,
  or two silences, less than a second apart in the file are therefore one as well, which ends where the
  second does: a break that a flash of picture or a click of sound cuts is a single break.
* **What is not seen.** A cut of the picture at the very picture where the size changes: the new chain has
  no earlier picture to compare with. A black picture or a silence that the change cuts into two parts
  that are each shorter than the minimum duration of the sensitivity: neither detector reports its part.
  A black picture or a silence that is long enough in one of its two parts is found.
* **One detection of a kind in a pass.** Up to ffmpeg 8.0 the lines of the log say which detector wrote
  them, not which instance of it, and a later ffmpeg numbers its filters by their place in the chain,
  which a rebuilt chain starts over. So two black detections (two thresholds) in one pass could not be
  told apart. Each method makes one detection of each kind, and the command builder refuses two.
* **Checked** on two generated clips, one with a video stream that goes from 64x36 to 96x54 and one
  with an AC-3 stream that goes from 5.1 to stereo, each with black windows, silent stretches and cuts
  before and after the change, and a black window and a silence across it: every method finds what was
  put in the clip, those across the change included. Not checked on a collection of real recordings.

### What it costs

The whole file is decoded. On a 1080p, 25 pictures a second H.264 file at 13.5 Mbit/s, two minutes took
about 7 seconds on four processor cores, so two hours should take 6 to 7 minutes: that is an extrapolation,
not a measurement, and 4K or HEVC take much longer. Reading the sound alone is far quicker: two hours of
sound took about 6 seconds, on a generated file.

### When ffmpeg cannot do it

A missing ffmpeg, an ffmpeg built without one of the filters (the message names it), a stream that the
file does not have, or (for a search that listens) a temporary folder that cannot be used are shown
under the chapter table as a message, and change nothing, like **Cancel**. The editor of the Android
application does not offer the detection yet.

## Sound

### What becomes of each track

| Track of the video | On the disc |
|---|---|
| AC-3 (Dolby Digital) at 48 kHz, 5.1 channels at most, 640 kbit/s at most | **copied** as it is |
| any other track with 6 channels or more (5.1, 7.1) | **encoded** as AC-3 5.1, 448 kbit/s, 48 kHz |
| any other track (mono, stereo, unknown) | **encoded** as AC-3 stereo, 192 kbit/s, 48 kHz |

Only AC-3 is copied. The others are encoded for these reasons:

* DTS is allowed on a Blu-ray, but BDStyler 1.0 copies AC-3 only;
* E-AC-3 and DTS Express are allowed only as secondary tracks, which BDStyler does not make;
* TrueHD without its AC-3 core, as most files carry it, cannot go on a disc as it is;
* PCM would have to be repacked as Blu-ray LPCM;
* FLAC, ALAC, AAC, Opus, MP3 and the rest are not Blu-ray formats.

A **lossless** track (TrueHD, MLP, FLAC, ALAC, PCM, DTS-HD Master Audio) is turned into AC-3, with a loss
of quality, and the checks say so for each one.

An encoded sound track shorter than the video is completed with silence: the video alone decides where
the movie ends.

### Choosing and ordering the tracks

* The ticked tracks go on the disc, in the order of the table; the first one is the track a player plays
  by default. With no track ticked, the first track of the file goes on the disc.
* A video without sound gets a silent track: every title of a Blu-ray has one.
* A video that was not analyzed has its sound encoded as AC-3 stereo, and the checks say so: analyze it
  again once ffprobe can read it.
* The language is a three-letter code, ISO 639-2 in its bibliographic form (`fre`, `ger`, `eng`): the one
  that discs and players use. A player shows it in its audio menu, and may choose a track by its
  language.
* A button that chooses a track asks for its **number**, the row of the **On disc** column. Give the
  tracks the same order in every title, since the disc remembers the number
  ([How a disc is built](01-how-a-disc-is-built.md#commands)).

Next: [Subtitles](03-subtitles.md).
