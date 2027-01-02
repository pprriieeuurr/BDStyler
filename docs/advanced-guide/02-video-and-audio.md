# 2. Video and audio

## The picture of a movie

Every movie of a BDStyler disc is, on the disc:

* **H.264** (AVC), High profile, level 4.1;
* **1920 × 1080**, 16:9, square pixels, 4:2:0 in 8 bits, BT.709 colors;
* at the **frame rate of the disc** ([below](#the-frame-rate-of-the-disc)), with a key picture at least
  every second and one at the start of each chapter;
* at most **40 Mbit/s**, with a 30 Mbit buffer (16 Mbit/s and 14 Mbit on a DVD,
  [an AVCHD disc](#avchd-discs-on-dvd-experimental)).

The picture is fitted into the frame without being cut: a smaller video is enlarged, a larger one (4K)
reduced, and a picture of another shape gets black bars. This is the ffmpeg filter that `bdmvkit` gives,
here for a disc at 23.976 frames per second:

```text
scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24000/1001
```

That filter takes the pixels of the video as square. A video whose pixels are not square — the
*anamorphic* videos: a copy of a DVD at 720 × 576 or 720 × 480, HDV and some AVCHD camcorders at
1440 × 1080 — is first scaled by BDStyler, in one step, to the size that its shape on a screen takes in
the frame: a 16:9 DVD fills 1920 × 1080, a 4:3 one 1440 × 1080 between two black bars. This filter comes
before the other one, and does nothing to a video with square pixels:

```text
scale=w='if(eq(sar,1),iw,min(1920,max(2,2*round(1080*dar/2))))':h='if(eq(sar,1),ih,min(1080,max(2,2*round(1920/dar/2))))',setsar=1
```

> [!NOTE]
> Up to BDStyler 1.2.0, this filter was missing and such a video came out distorted: a 16:9 DVD at
> 720 × 576 filled 1350 × 1080 instead of 1920 × 1080. Compile again a disc made from such videos.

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
  buffer model (40 Mbit/s at most, 30 Mbit of buffer). On a DVD, `-maxrate 16000000 -bufsize 14000000` (less
  if the sound takes more of the 18 Mbit/s of the stream), for the menus too.
* `keyint` is the frame rate rounded (24, 25 or 30): a key picture at least every second, where a player
  can start. `force-cfr=1` keeps the frame rate constant.
* At 25 and 29.97 frames per second, x264 also gets `fake-interlaced=1:pic-struct=1`
  ([below](#the-frame-rate-of-the-disc)).
* `-forced-idr 1` with `-force_key_frames` starts each chapter on an IDR picture, where a player can jump.

BDStyler builds the same command as `bdmvkit` 0.8.0 (a test compares them) and runs it itself, for a real
progress bar and an immediate stop. The streams are chosen by their index in the file, which leaves out
the cover pictures that some files carry.

The time that a chapter gets in that command is not its own but that of the picture of the disc that shows
what the chapter editor shows at it, which ffmpeg is asked for first: a chapter is kept in whole
milliseconds, which can fall just after its picture, and a disc can run at another rate than its video. Where a
change of rate leaves that picture out, the chapter goes on the next one.

### Fitted to the disc

**Fitted to the disc** encodes each movie at an average rate (`-b:v`) instead of a constant quality, so
that the disc is full, no more. The rate is computed as `bdmvkit.plan.plan_disc` computes it:

```text
room    = the disc (25,025,000,000 or 50,050,000,000 bytes; 4,700,000,000 or
          8,540,000,000 for a DVD-5 or a DVD-9) less 3 %
          less 16 MB for the files of the disc,
          32 MB for each menu (and, for a menu with music, its picture at 8 Mbit/s and its sound
          at 192 kbit/s for as long as its clip lasts; with a video behind the menu, that video at
          10 Mbit/s, 8 on a DVD, in the place of the picture, and no sound without a music),
          about 6 MB for each movie (its files, and the slack of the video buffer)
beside  = for each movie: its sound tracks, and 256 kbit/s for each subtitle track
share   = (room × 8 ÷ 1.08 − Σ beside × length − Σ copied video × length)
          ÷ the total length of the movies to encode
rate    = for each movie to encode: the share, at most 40 Mbit/s,
          and at most 48 Mbit/s ÷ 1.08 less what goes beside it
          (on a DVD: 16 Mbit/s and 18 Mbit/s ÷ 1.08)
```

1.08 is the share of the transport stream (packet headers, tables); 48 Mbit/s is the most that a Blu-ray
transport stream carries, 18 Mbit/s the most for AVCHD. A sound track counts for its rate on the disc:
192 kbit/s for AC-3 stereo, 448 kbit/s for AC-3 5.1 (or the **AC-3 bit rate** of the disc), 640 kbit/s (the
maximum) for a copied AC-3 track, and, for a sound that was kept
([below](#keeping-the-original-sound-experimental)), the rate of its LPCM samples or the bound of its DTS or
TrueHD, which can take tens of Mbit/s. The 3 % kept aside covers what the encoder misses of its average: the encoding is made
in one pass, and the real sizes differ a little from the computed ones.

* When the **Compile disc** dialog opens, the rate is computed from the lengths that the analysis
  gave; it is computed again as the disc is written, from the lengths ffprobe measures then.
* Movies whose video is copied ([below](#copy-without-re-encoding-experimental)) are made first and take
  their real room; the others share what is left. Until then, a copy counts at the rate that the analysis
  gives or that the size of its file suggests; on a DVD, at no more than its title may carry, unless it is
  forced.
* Below **6 Mbit/s** on average, a high-definition picture visibly suffers: the checks warn, and suggest a
  disc of two layers (BD-50, DVD-9) or several discs.
* When the sound, the subtitles and the menus already fill the disc, there is nothing to share: the checks
  stop the compilation.

### Draft mode

**Draft mode: fast encoding, NOT compliant (for tests)** encodes with `-preset ultrafast -crf 24`. The
fastest settings of x264 leave out what a Blu-ray needs: the video comes out in the Baseline profile,
which no player is required to read. The menus are encoded quickly too, and a copied video is still
copied. A draft is for checking a project on a computer (in VLC, for instance): BDStyler never offers to
burn one, and its report says so.

### What the size gauge counts

The **size gauge** of the toolbar ([The window](../user-guide/en/04-the-window.md#the-size-gauge))
shows the most that the disc may take, as the **Size** line of the **Compile disc** dialog counts it
([Checks](../reference/checks.md#the-size-gauge)). It is the same arithmetic, `BdmvkitWriter.size_bound` and
`video_rates`, asked by `core.pipeline.disc_usage` from the plan alone: no ffmpeg, no video file and no
picture is looked at, so it can follow every edit.

* **At constant quality** (standard, high), the size of a movie is not known before it is encoded, so every
  movie counts at the peak rate of the stream, **40 Mbit/s** (16 on a DVD), with its sound tracks at the rate
  of their codec and 256 kbit/s for each subtitle track, then the 1.08 of the transport stream, the files of each
  movie, and the menus: a number that the encoding stays below, never one it reaches. The disc of a quiet
  film is far smaller. The gauge says "≤", hatches its bar, and, when the number exceeds the disc, adds to
  its tooltip the average rate that **Fitted to the disc** would give. One title of 76 minutes with a
  stereo AC-3 track and a menu already counts for 25.07 GB, more than a BD-25 holds (25.025 GB): any long
  film reads as "perhaps more than a BD-25", though it often fits.
* **Fitted to the disc**: the video of each movie is at the average rate computed for the lengths of the
  analysis ([above](#fitted-to-the-disc)), and the number is the disc so filled, about 97 % of its room (the
  3 % reserve is kept aside), less when the 40 Mbit/s peak (16 on a DVD) caps the rate (a short film). The bar
  is solid.
  While a length is not known, the gauge shows no size ("— / 25.0 GB" on a BD-25); when nothing is left
  for the picture after the sound, the subtitles and the menus, the bar is red and the tooltip says so.
* **The sound** counts at the rate it will have: the AC-3 bit rate of the disc for what is converted,
  the rate of its samples for LPCM, the bound of its kind for a copied DTS or TrueHD. A DTS-HD Master
  Audio or a TrueHD track is an upper bound: up to 24.5 Mbit/s for a DTS-HD Master Audio and about 20.5 for a
  TrueHD with its packing and its core; when the file gives its rate, 1.5 times that rate, to which a TrueHD
  adds its packing and its core. So a disc that holds such a track may read as "does not fit" and fit once
  written.
* **A copied video** counts at the peak rate at constant quality (its examination holds it below). With
  **Fitted to the disc** it counts at the rate measured when it was analyzed (the peak while that rate is
  not known), and the encoded movies share what it leaves.
* **Past 90 % of the room** of the disc chosen, the bar is amber and the tooltip says that no disc filled
  close to its capacity has been burned yet. The 90 % is where the display changes, not a safety margin:
  the number is an upper bound, and nothing in the gauge says that a disc is safe to burn.
* **Not a draft**: the gauge counts the disc as it is written at the quality chosen. With **Fitted to the
  disc**, ticking **Draft mode** makes the dialog count a draft instead (constant quality: the encoding
  chosen is ignored), so its size line then differs from the gauge's; the gauge is grayed out while that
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
technique): the pictures are not cut into fields. Such discs, at 25 and at 29.97, were played in part on
one player (a Panasonic DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles,
with no delay; the checklist has not been run), so the checks say it once for the disc, as an experimental
warning (“Disc at 29.97 fps: the format declares it as 1080i (the whole pictures that BDStyler encodes are
flagged as interlaced); experimental, tried in part on a single player.”), and not for a disc at 23.976, which is progressive. A title can ask for real fields instead, on these two
rates only (experimental: [Real 1080i](#real-1080i-native-fields-experimental)).

A video at another frame rate is converted by repeating or dropping pictures (the `fps` filter), without
any change of speed or pitch, and the checks say what is lost, with the numbers: on a disc at 23.976, a
25 fps video loses one picture in 24 (one a second) and a 30 fps video one in five, which shows as small
jerks in slow pans ([how it is done](#how-a-video-at-another-frame-rate-is-converted)). Choose the frame
rate of most of your videos.

This is the table of a 1080 disc. A [720p disc](#720p-discs-experimental) has its own: 23.976, 50 and
59.94.

A new project is at **23.976**. To change it:

* **on a computer**, the **Compile disc** dialog has a **Frame rate** list in its **Encoding** group, with
  the three rates above. The choice is saved with the project, it is one step for **Ctrl+Z** (the dialog is
  modal: close it to undo), and the checks of the dialog are made again at once, so that the warnings
  about the converted videos follow the rate. The **Info** page of the **File** view shows it too. Under
  the list, BDStyler says which rate suits the videos when it is not the one
  chosen, with a button to take it: for each analyzed video the frame rate of a disc closest to its own
  (a video above 40 frames per second counting as half its rate as many times as it takes: 50 or 60 fps
  as 25 or 30, 100 fps as 25), then the rate of most of the length of the videos wins (the first video's on
  a tie). It only suggests: BDStyler never changes the rate of the disc by itself, since it may be 25 on
  purpose (the one exception is a change of the video format, which takes the rate of the same cadence,
  see [720p discs](#720p-discs-experimental)), and a video without a known rate counts for nothing. A project that holds a rate that a disc
  cannot have, 24 for instance, shows it at the top of the list as **not supported** (it cannot be chosen
  again), the checks refuse it with the sentence of the writer, and the three rates can be chosen;
* **for one command**, `bdstyler-cli validate` and `compile` take `--frame-rate` (`--frame-rate 25`): the
  frame rate of the project is replaced for that command only, and the project file stays as it is
  ([The command line](07-command-line.md#another-frame-rate-for-one-command));
* **on Android**, the **Disc** tab of the editor offers the same three frame rates, and the quick disc
  chooses one from the videos with the same rule as above (23.976 when no video says its rate). A project
  saved with a rate that a disc cannot have shows it in the **Disc** tab and can be changed there;
* **in the project file**: close the project, open the `.bdstyler` file in a text editor, and change
  `frame_rate` in `disc` ([the project file](../reference/project-file.md)):

  ```json
  "frame_rate": {"numerator": 25, "denominator": 1}
  ```

  The values that compile are `24000/1001`, `25/1` and `30000/1001`; any other is refused when the disc
  is compiled.

### How a video at another frame rate is converted

The picture is brought to the frame rate of the disc by the `fps` filter, the last step of the filter that
fits the picture to the disc: for each picture of the disc it shows the picture of the source that is
closest in time. A faster source therefore **loses** pictures and a slower one **shows some twice**; the
duration, the sound, the chapters and the subtitles do not move (a change of speed would move all of
them, so it is not offered). Nothing is blended and no picture is invented.

The numbers below were measured on a clip whose pictures are numbered, written as a disc by BDStyler
(draft preset, ffmpeg 6.1) and read back picture by picture. The test
`tests/integration/test_rate_conversion.py` does it again, so that this table cannot drift from ffmpeg.
"Step" is the number of pictures of the source from one picture of the disc to the next.

| Video on a disc at | In ten seconds | Steps between the pictures kept |
|---|---|---|
| 24 on 23.976, 30 on 29.97 | nothing (one picture every 42 s, every 33 s) | always 1 |
| 25 on 23.976 | 10 dropped | 1 (229 times), 2 (10 times) |
| 29.97 on 23.976 | 60 dropped | 1 (179 times), 2 (60 times) |
| 29.97 on 25 | 50 dropped | 1 and 2 |
| 23.976 on 25 | 10 shown twice | 1 and 0 |
| 23.976 on 29.97 | 60 shown twice | 1 and 0 |
| 25 on 29.97 | 50 shown twice | 1 and 0 |
| 50 on 25, 59.94 or 60 on 29.97, 47.952 or 48 on 23.976 (twice the rate) | one picture in two | always 2 |
| 100 on 25, 119.88 on 29.97 (four times the rate) | three pictures in four | always 4 |
| 50 on 29.97 | about 200 dropped | 1 (99 times), 2 (200 times) |
| 50 on 23.976 | about 260 dropped | 2 (219 times), 3 (20 times) |
| 59.94 or 60 on 25 | about 350 dropped | 2 (150 times), 3 (99 times) |
| 59.94 on 23.976 | about 360 dropped | 2 (120 times), 3 (119 times) |

A single dropped or repeated picture, spread out, is a small jerk each time it happens. When the steps
alternate between two sizes (the last four rows) the motion moves by uneven steps, which shows as a
judder in a pan: for such a video, choose the frame rate of the disc that suits it (the **Compile disc**
dialog suggests it).

**An exact multiple of the rate of the disc** (twice: 50 on 25, 59.94 or 60 on 29.97, 47.952 or 48 on
23.976; four times: 119.88 on 29.97) is a case of its own. Each picture of the disc falls exactly between
two pictures of the source, and a container that stores the time of a picture rounded to the millisecond
(Matroska) leaves it to chance which of the two the `fps` filter takes. Measured on a 59.94 fps MKV on a
29.97 disc: steps of 1, 2 and 3 (109, 80 and 110 times in ten seconds), a visible judder; the same
material in an MP4 or a transport stream has steps of 2 only. A 50 fps MKV on a 25 disc happens to be
regular. Since 1.3.0 the plan therefore chooses the pictures itself, before the `fps` filter: one in two
(one in four) is kept, with its own time, which falls on a time of the disc, and the steps are all 2 (all 4)
whatever the container. This is done for a video that the analysis finds progressive; a video found
interlaced goes through the `fps` filter alone, since the rate that its analysis gives can be that of its
fields.

On a disc at 25 or 29.97 frames per second, that loss of half of the positions of the motion is not the only
way out for a progressive video at twice the rate: the **Native 1080i (experimental)** choice of the title
turns each of its pictures into one field and keeps all of the motion
([Real 1080i](#real-1080i-native-fields-experimental)). The warning of the conversion points to it. It is
never chosen by itself.

**A video whose frame rate varies** (a phone, a screen recording, a game capture: it writes a picture only
when something changes) is a case of its own. The rate that its file announces is then the grid of its times
(60, 120, 600 or 2000 a second), not the number of pictures it has: one picture in N of such a video would
leave a slideshow. The analysis therefore also keeps the **average** rate of the video (from `ffprobe`, and
for a progressive video at 40 fps or more from the times of 240 packets read at three places of the file,
its start, a third and two thirds of the way in, since Matroska announces a rate that its pictures do not
follow). The three places are what is sampled, not the whole file: a variable-rate video whose slow parts
all lie between them is judged on what they show, and the average that the warning gives is the one of
these places, a good indication and not an exact count. When the two differ by more than 2 %, the plan chooses no picture
in advance: the `fps` filter alone shows, for each picture of the disc, the picture of the source that is
closest in time, and the warning says it in its own words: “variable frame rate (37.800 fps on average)
converted to 29.97 fps for the disc: each picture of the disc shows the picture of the source that is
closest in time; pictures are repeated or dropped, without a pattern (uneven steps of motion).” The **Native
1080i (experimental)** choice is refused for such a video (“source frame rate irregular”), since its fields
would be made of pictures that do not come at the rate of the disc. A project analyzed before 1.3.0 does not
have the average: such a video is converted as it was in 1.1 (no picture chosen in advance) and the fields
ask to analyze the file again. For an exact multiple of the rate of the disc that is the case where the `fps`
filter can leave uneven steps (in an MKV of 59.94 fps on a 29.97 disc, steps of 1, 2 and 3 pictures, 109, 80 and
110 times in ten seconds, where the average gives 2 every time; an MP4 or a 50 fps MKV on a 25 disc are
regular all the same), so the warning does not promise regular intervals: “about one picture of the source in
2 is kept, but the choice is left to the rate filter (the average frame rate of the source is not known) and
can go by uneven steps, with a possible judder; analyze the file again for a choice at regular intervals.”
Analyzing the file again gives the average, the one-in-two choice and the sentences above. A video found
interlaced is not told to be analyzed again, since the average would change nothing for it.

The conversion is told in three places, in the same words (they come from one table,
`bdmv/rate_conversion.py`): the warning of the plan (the checks of the **Compile disc** dialog, `validate`),
the report of the analysis of the video (its tooltip in the **Titles & videos** list, and **Report…** in the
**Title** tab), which has a **Frame rate** line right under the line of the video, and the Android editor,
which shows that report too. A video at the rate of the disc has none, and neither has a video that is
copied as it is (a copy is possible only at the rate of the disc).

What is not done:

* **No interpolation.** No picture is computed between two others (motion-compensated interpolation, as a
  television does), nor blended: the pictures shown are pictures of the source.
* **A video found interlaced is told at the rate of its analysis.** For a stream coded in field pictures
  (a broadcast recording) `ffprobe` may announce the rate of the fields, 50, with an average of 25
  pictures a second; BDStyler then takes the average, when it is exactly half the other. This reading
  follows what `ffprobe` is known to say of such streams, and has **not been verified on a real file** of
  that kind.

## Interlaced videos

A video made of fields — a camcorder in 1080i, a television recording, a DVD — shows a "comb" on moving
edges when its two fields are shown as one picture. Since 1.3.0, BDStyler **deinterlaces** such a video
while it encodes it: the disc holds whole pictures, as everything else BDStyler makes.

The **Deinterlacing** choice of a title (`"deinterlace"` in the [project file](../reference/project-file.md))
sets what is done:

* **Automatic (from the analysis)**, the default: the video is deinterlaced if the field order that
  `ffprobe` reports for its stream says that it is interlaced, and left as it is otherwise.
* **Do not deinterlace** (`off`): the video is encoded as it is. An interlaced one keeps its comb, and
  the checks say so. This gives the picture that BDStyler made before 1.3.0.
* **Always deinterlace** (`on`): for a file that the analysis calls progressive but whose pictures show a
  comb, because the stream does not say that it is interlaced. A truly progressive video loses a little
  vertical sharpness.
* **Native 1080i (experimental)** (`fields`): the video is written as real 1080i, on a disc at 25 or 29.97
  frames per second: the fields of an interlaced source are kept, and a progressive source at twice the rate
  of the disc has its fields built from its pictures, under conditions that
  [follow](#real-1080i-native-fields-experimental). Never chosen by *Automatic*. The fields kept from an
  interlaced source were played in part on one player, at 25 fps; the fields built from a video at twice the
  rate were **not tried on a player yet**.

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
* **A telecined film** (24 pictures a second spread over 29.97 fields) is not recognized as such: it is
  deinterlaced, or not, like any other video, according to its field order: BDStyler does not give it back
  its 24 whole pictures. Do that first, with the `fieldmatch` and `decimate` filters of ffmpeg.
* **Progressive pictures stored as fields (PsF)** are not told apart: some cameras and broadcast files
  record 25 or 29.97 whole pictures a second as pairs of fields, and the flag of the file says
  interlaced. *Automatic* deinterlaces such a video (`deint=all`) though there is no comb in it, which
  costs a little vertical sharpness for nothing (measured on a test film: SSIM 0.989 against the source,
  0.998 left as it is). Choose **Do not deinterlace** for that title; the warning about a possible comb
  that the plan then gives is only a precaution, there is none in whole pictures.
* **An interlaced video is copied only if the copy accepts it.** In **Copy without re-encoding** the video goes
  through no filter: a 1920 × 1080 interlaced video at the rate of a 25 or 29.97 disc, coded the way the
  examination asks ([the copy](#copy-without-re-encoding-experimental), since 1.3.0), is copied with its
  fields as the file has them, and neither **Automatic** nor **Do not deinterlace** changes that. Any other
  interlaced video is encoded, and deinterlaced as the title says; so is one that is copied when the
  examination of its clip refuses the copy, and **Always deinterlace** makes BDStyler encode it from the
  start instead of copying it, and say why (a title whose copy is forced stops the compilation instead).
* **The fields are written only on request.** With the three choices above the picture is deinterlaced, and the
  disc is marked as interlaced at 25 and 29.97 frames per second only to satisfy the format
  ([above](#the-frame-rate-of-the-disc)). Real 1080i is the fourth choice, below.

The report of the analysis of a video (its tooltip in the **Titles & videos** list, **Report…** in the
**Title** tab) has a **Deinterlacing** line that says which case the title is in, and the
[checks](08-checks-and-diagnosis.md) list it among the warnings of the plan. The qualification disc has a
title for it (`--interlaced`, [QUALIFICATION.md](../QUALIFICATION.md)); an interlaced source, deinterlaced onto
a disc at 23.976, was played in part on one player (a Panasonic DP-UB150, 2026-12-11: the disc started and the
movie played with its subtitles, with no delay; the checklist has not been run).

### Real 1080i: native fields (experimental)

**Native 1080i (experimental)** (`"deinterlace": "fields"`) writes the video as real 1080i, made of fields of
different times, so the motion keeps its 50 or 59.94 steps a second. It is **experimental**. The fields kept from an
interlaced source were played in part on one player, at 25 fps (a Panasonic DP-UB150, 2026-12-11: the disc
started and the movie played with its subtitles, with no delay; the checklist has not been run); native 1080i
at 29.97 and the fields built from a video at twice the rate were **not tried on a player yet**. The
qualification disc has a checklist for it (`--fields`, section J of
[QUALIFICATION.md](../QUALIFICATION.md)), and one for the fields built from a video at twice the rate, next
to the picture dropped in two that the other choices make (`--cadence 25` and `--cadence 29.97`, section K).
*Automatic* never chooses it; you pick it for a title. It needs a disc
at **25 or 29.97** frames per second, the only 1080i that the format has. A project on a computer is at 23.976:
use the **Frame rate** setting of the compile window, `--frame-rate 25` on the command line or
`"frame_rate": {"numerator": 25, "denominator": 1}` in `disc` of the project file, or set it on Android
([above](#the-frame-rate-of-the-disc)). The fields come from one of two sources, and the plan says which one it
uses:

**An interlaced source: its fields are kept.** The fields of a 1080i file stay what they are, and nothing is
softened by a deinterlacer. They can be kept only when the picture goes to the disc **untouched**, because the
filters that fit a picture to a disc (scaling, black bars, a change of frame rate) work on whole pictures and
would mix the two fields. BDStyler checks it for each title, and every condition that is not met is named in the
warnings of the plan (`title.fields_unavailable`, [checks](../reference/checks.md)):

* the video is **1920 × 1080** and runs at **the rate of the disc**: a 1080i50 file on a 25 disc, a
  1080i59.94 file on a 29.97 disc (`ffprobe` calls them 25 and 29.97 frames per second);
* its colors are **4:2:0** (a 4:2:2 file, from a professional camera, is not kept as fields);
* the analysis calls the video interlaced **and** knows which field comes first (`tff` or `bff`, from the
  field order that `ffprobe` reports). A project analyzed before this choice existed has no field order:
  **Analyze again** in the **Title** tab, the plan says so.

When all of that holds, the title is encoded with its fields, the first one being the one the analysis found
(the plan says which): x264 gets `tff=1:pic-struct=1` or `bff=1:pic-struct=1` in place of the
`fake-interlaced=1:pic-struct=1` of `bdmvkit`, and the plan warns that the title is experimental
(`title.fields_native`). The stream then says, picture by picture, that it is made of fields (MBAFF), top or
bottom first.

**A progressive source at twice the rate of the disc: its fields are built.** A 50 pictures a second file on
a disc at 25, a 59.94 or 60 one on a disc at 29.97 (within 0.4 %, as for every other conversion of the rate)
is not thrown away picture by picture, as the other choices do ([above](#the-frame-rate-of-the-disc): one
picture in two is dropped and half of the positions of the motion are lost). Each of its pictures becomes
**one field**, in time order, and two of them make a picture of the clip: the video is fitted at **twice the
rate of the disc**, then goes through `format=yuv420p,interlace=scan=tff`, and x264 codes it with
`tff=1:pic-struct=1` as above. The result is a 1080i50 (or 1080i59.94) video whose 50 (or 59.94) positions of
motion a second are all there. The plan says
so, once, with the warning `title.frame_rate_interlaced` instead of the two others
(`title.frame_rate_resampled`, `title.fields_native`), and the report of the analysis says "1080i natif,
trames fabriquées à partir des images de la source (expérimental)" on its **Deinterlacing** line.

* **The top field comes first, always.** A progressive source has no order of its own; BDStyler writes the one
  that 1080i50 broadcasts use.
* **No condition on the size, the colors or the order of the fields.** The video is scaled, barred and
  converted to 4:2:0 as for any title *before* the fields are made, so a 1280 × 720 or a 4:2:2 file at 50 or
  59.94 pictures a second works too (measured below). The other conditions are the disc (25 or 29.97) and
  the rate of the source: **twice the rate of the disc**, 50 on 25, 59.94 or 60 on 29.97. A source at
  50 on a 29.97 disc, or at 25 on a disc at 25, has nothing to build the fields from, and falls back as below.
* **The interlacer low-passes the picture vertically.** The `interlace` filter of ffmpeg, which BDStyler
  leaves at its defaults, applies a linear vertical low-pass (`lowpass=linear`) to the fields; its purpose
  is to avoid the twitter of fine horizontal lines on an interlaced screen, and it softens the picture a
  little in the vertical direction. How much it softens a real film was **not measured**.
* **It costs more to encode.** Measured on a synthetic 8 seconds 1080p50 movie (`testsrc2`), on a disc at 25,
  written twice in each mode: in the normal preset and the *high quality* mode, 9.71 MB with the automatic
  mode and 9.52 MB with the fields built, and 3.3 to 3.5 s against 4.0 s to write the disc (+14 % and +21 %);
  in the draft preset, 13.2 MB against 14.5 MB (+10 %) and 1.3 to 1.4 s against 1.5 to 1.6 s. That says
  nothing of a real film: its size at equal quality was **not measured**.

The measures that stand behind the built fields (4 seconds of a white bar crossing the picture at a constant
speed, written by the real writer, read back by `ffprobe`, `idet` and the position of the bar in every field of
the clip: `tests/integration/test_built_fields.py`): a 50p source on a 25 disc gives a bar that moves by the
same 16 pixels from one field to the next, 100 fields in a row, `field_order` `tt`, the clip at `25/1`, `idet`
reading 100 pictures top field first and none progressive, the stream coded MBAFF; the same source in the
automatic mode gives a bar that stays and then jumps by 32 pixels (25 positions a second, whole pictures,
`progressive`). A 59.94 and a 60 source on a 29.97 disc give 120 fields top field first at `30000/1001`.

When one condition is not met, the title is **treated as in the Automatic mode**: deinterlaced if the
analysis says that it is interlaced, left as it is otherwise (a progressive file is not softened), and the
plan names the reasons. That is a deliberate choice: asking for the fields never forces a deinterlacing on a
file that does not need it. For a progressive source the reason is the one condition that is not met: *source
at 25 fps: a disc at 25 fps needs a progressive source at 50 fps or an interlaced one at 25 fps*.

What it does not do:

* **No other frame rate.** A video at 23.976, or a disc at 23.976 or 24, falls back as above: 1080i does not
  exist there. A progressive source at **three or four times** the rate of the disc (a 100 pictures a second
  file) is not folded into fields either.
* **A copy keeps fields, it does not make them.** With **Copy without re-encoding**
  ([below](#copy-without-re-encoding-experimental)), **Native 1080i** copies an interlaced video that the copy
  accepts, as it keeps the fields of the file; the plan does not say "native 1080i requested" for it. A progressive video at twice the rate of the disc, whose
  fields only an encoding can build, is not copied: the plan says "native 1080i requested", and the video is
  encoded with the fields built. A copy that the examination of the clip refuses is encoded with the fields
  that the title asks for.
* **One order for the whole video**: for an interlaced source, the one `ffprobe` reports for the stream. A file
  whose order changes halfway is not corrected, and neither is one whose label is wrong (a container can say
  `bb` over pictures that are top field first): the clip would then be written in the wrong order and the
  motion would shake. `idet` (`ffmpeg -i file -vf idet -f null -`) says which order the pictures really have.
* **No proof of playback.** The software checks of the qualification disc read the clip back with `ffprobe`
  (`field_order`), `idet` and the SPS of the stream, and judge that the fields are those of the source; whether
  a given player shows them in the right order, smoothly, is what the checklist asks, and it has not been run.
  One player played a disc with the fields of its source kept, at 25 fps, in part (it started and the movie
  played with its subtitles, with no delay); no player has shown fields built from a video at twice the rate,
  or native 1080i at 29.97.

## 720p discs (experimental)

A disc has **one video format** for its movies, its menus and its subtitles: **1080** (1920 × 1080,
everything above) or **720p** (1280 × 720), the `video_format` of its settings in
[the project file](../reference/project-file.md): the **Video format** list of the **Compile disc** dialog
on a computer (above **Frame rate**; the **Disc** tab of the Android editor has it too), or `--video-format 720` of the
[command line](07-command-line.md#another-video-format-for-one-command-experimental) for one command. The
720p format is **experimental**: a 720p disc at 50 fps was played in part on one player (a Panasonic
DP-UB150, 2026-12-11: the disc started and the movie played with its subtitles, with no delay; the checklist
has not been run); 720p at 23.976 and at 59.94 was not tried on a player. BDStyler **plans, writes and
judges** such a disc: the clips are 1280 × 720 at 23.976, 50 or 59.94
pictures a second, progressive at every rate, with no fields; the menus have a 1280 × 720 picture plane; the
video format 5 and the rate code of the disc are what `index.bdmv`, the clip information files and the
PlayLists declare. Written to the format and read back by BDStyler's own judges, and played in part at 50 fps on that one player only.
A 1080 disc is written exactly as before. What a 720p disc does, and what it does not do yet:

* **Frame rates.** A 720p disc is progressive, at **23.976**, **50** or **59.94** frames a second. It has no 25
  or 29.97 fps (those are 1080i rates) and no 24 (`bdmvkit` has none). A video at 25 or 29.97 fps goes onto
  the disc at 50 or 59.94: **each picture is shown twice**, nothing is invented and nothing is dropped, and
  the plan says so (“25 fps converted to 50 fps for the disc: each picture of the source is shown twice.”).
  Every other rate is converted by the rules of [the frame rate of the disc](#the-frame-rate-of-the-disc).
  Changing the format of a project moves the rate of its disc to the one of the new table that has the same
  cadence (25 becomes 50, 50 becomes 25, 23.976 stays). In the dialog, the list of rates follows the format
  that is chosen, and so does the rate that the dialog suggests for the videos; a project that holds a rate
  that its format does not have (25 on a 720p disc) shows it as **not supported** and is refused until
  another is chosen.
* **Menus.** They are 1280 × 720 on a 720p disc: changing the format converts the menus of the project, the
  elements moving and growing with the picture, in the same undo step as the format and the rate (the
  status bar says how many menus were converted); a menu of the other size is an error until it is
  converted, which the **Convert to the disc format** button of its properties does
  ([the conversion](04-menus-in-depth.md#a-menu-in-the-other-format), [the checks](../reference/checks.md#menus)).
* **No native 1080i.** A 720p disc has no fields, so a title set to **Native 1080i (experimental)** is
  treated as in the automatic mode, and the plan gives the one reason that matters: “native 1080i
  impossible (720p disc: native 1080i only exists at 25 or 29.97 fps on a 1080 disc)”, whatever the video
  is and whatever the rate of the disc.
* **A copy only of what is already 720p.** The copy ([below](#copy-without-re-encoding-experimental), since
  1.3.0) takes, on a 720p disc, a 1280 × 720 progressive video at the rate of the disc (23.976, 50 or 59.94),
  as it is; every other video is encoded, and the reason names what the disc takes (“copy limited for now to
  H.264 in 1280×720 progressive at 23.976, 50 or 59.94 fps”). A disc has one format: a 1080 video on a 720p
  disc, or a 720p video on a 1080 disc, is encoded, never mixed in. Experimental, like the disc: no 720p
  video was copied onto a disc that a player has played (the 720p disc that was played had its video encoded).
* **An interlaced source does not become 50p.** The deinterlacer works picture by picture (one picture out for
  each picture in, `bwdif` in `send_frame` mode): an interlaced video keeps the rate of its own pictures, 25
  or 29.97 a second, and each picture is shown twice at 50 or 59.94. The motion of each field, which a
  deinterlacer that gives two pictures for one would keep, is not kept. The warning that comes with every
  720p disc says it.
* **Subtitles.** A subtitle drawn from a text is drawn for 1280 × 720, with letters at two thirds of the
  size they have on 1080 (29, 36 and 43 pixels for **Small**, **Normal** and **Large**: the same share of the
  picture) and margins likewise. Picture subtitles (PGS) are copied only when they were made for the picture
  of the disc, 1280 × 720 here: the usual ones, made for 1920 × 1080, are not burned, and the plan names the
  two sizes (“PGS subtitles #3 made for a 1920×1080 picture, the disc is 1280×720: not burned”); use a text
  version of them. The picture subtitles of a DVD or a TV recording are converted for the picture of the
  disc, so they land on the 1280 × 720 picture (experimental, since 1.5.0:
  [Subtitles](03-subtitles.md#picture-subtitles-dvd-dvb)).
* **The checks of a finished disc** look for what a 720p disc declares: format 5 and the rate code of the
  disc (1 for 23.976, 6 for 50, 7 for 59.94) in `index.bdmv`, in every clip and every PlayList, and the
  rate code in every menu. A disc at 1080 is checked as it always has been.
* **Menus.** The pop-up menu of a title ([Menus in depth](04-menus-in-depth.md#pop-up-menus), experimental)
  is written at 1280 × 720 like the other menus, and was not tried on a player. The clip of a menu with a
  [video behind it](04-menus-in-depth.md#a-video-behind-a-menu) (since 2.8.0, experimental) is made at
  1280 × 720 too, and was never tried on a player, on a 720p disc or on another.
* **A disc to try it.** The qualification disc has a variant for it, `--video-format 720`
  ([QUALIFICATION.md](../QUALIFICATION.md), section L): the same disc, its menus, titles and subtitles, at
  1280 × 720 and 50 pictures a second, with a white bar that crosses the movie at a steady speed. Software
  checks read it back (the size and rate of each clip, the bar at a new place in each picture, the size of the
  pictures of the subtitles, what the index, the clip information files, the PlayLists and the menus
  declare). That disc was played in part on one player (2026-12-11, as above); the rows of the checklist
  are all **not run**, so they stay “not tried on a player yet”.
* **A library that does not know it.** The disc is written by `bdmvkit`'s lower layer, which holds the
  format 5, while its `Disc` helpers (`add_title`, `add_menu`, the encoding of a menu) stay 1080 only:
  BDStyler fills them at a placeholder rate and drives the lower layer itself. If the installed `bdmvkit`
  lacks a piece of it, the compilation stops with a message that names it and nothing is written.

## AVCHD discs on DVD (experimental)

Since 2.6.0, the **Disc** list of the **Compile disc** dialog also offers **DVD-5 AVCHD (4.7 GB, one layer)**
and **DVD-9 AVCHD (8.5 GB, two layers)** (`disc_type` `dvd5` or `dvd9`; the Android editor offers them too).
Such a disc is an **AVCHD disc** on a DVD: the pictures, menus, chapters, pop-up menus and subtitles of a
Blu-ray disc, held to the limits of AVCHD. It needs a **Blu-ray player that plays AVCHD discs**; a DVD player
cannot play it. **No player was tried**, and no real DVD was burned
([Compatibility and limits](10-compatibility-and-limits.md)).

| | Blu-ray disc | DVD (AVCHD) |
|---|---|---|
| Video at most | 40 Mbit/s, 30 Mbit buffer | 16 Mbit/s, 14 Mbit buffer |
| Transport stream at most | 48 Mbit/s | 18 Mbit/s |
| Sound | AC-3, DTS and DTS-HD, TrueHD with an AC-3 core, LPCM at 48, 96 or 192 kHz | AC-3, LPCM at 48 kHz |
| Capacity | 25 or 50 GB | 4.7 or 8.5 GB |

On a DVD, the rates are those of the encoder, over its buffer, not of each instant: the packets are
timed as on a Blu-ray disc, without a hold at 18 Mbit/s, and a video copied without re-encoding
keeps its own buffer (30 Mbit at most).

At the highest rate, a DVD-5 holds about 35 minutes of video: for more, choose **Fitted to the disc**, a DVD-9
or a Blu-ray disc. A DTS track asked to be kept is converted to AC-3, a TrueHD is written as LPCM when LPCM takes it
(a 7.1 at 24 bits is converted to AC-3), and an LPCM track from a 96 or 192 kHz source is written at
48 kHz; the checks say so. A video copied without re-encoding is refused above 16 Mbit/s,
on average or at its announced peak (unless the copy is forced). The disc is written as a Blu-ray disc, then
its navigation files are made those of AVCHD
([How a disc is built](01-how-a-disc-is-built.md#an-avchd-disc-on-a-dvd-experimental)).

## Copy without re-encoding (experimental)

Since 1.4.0, **Force the copy (at your own risk)**, under the **Video** setting of the **Title** tab (the box
can be ticked while the title is set to **Copy without re-encoding**), copies a video that fails the checks
described below (level, reference frames, announced bit rate, slices, key pictures and the others). Only what
the disc declares still counts: the video must be H.264 with the size, scan type and frame rate of a row of
the table, its frame rate is the disc's, whatever the stream announces of its own (for a 1280×720 video at 50
pictures a second, choose a 720p disc; the exceptions, outside the standard, are a progressive 1080 video at
[25 or 29.97](#1080p-at-25-and-2997-outside-the-standard-experimental) and at
[50 or 59.94](#1080p-at-50-and-5994-beyond-the-standard-experimental)), and the clip must start on an IDR picture, where the first mark of its
chapters is (a video that starts on an I picture that is not an IDR picture is made to start on one,
[below](#a-film-cut-in-an-open-gop)). A forced copy is made or the compilation stops, with the reason and what
to do about it: BDStyler does not encode a video that you asked to be copied. Two things can stop it. The
plan, before anything is written: a video that the disc cannot take (another codec, size, scan type or rate
than the disc's, a deinterlacing that is asked for, a title that is not analyzed or has no video track) is a
blocking error, `title.copy_forced_refused`, whose last reason names the disc that would take the video when
it is the format of another one (“the disc must be 720p at 50 fps, to be set in the compile window”), and the
title reads **✗ forced copy impossible** next to **Analysis** in the **Title** tab, and in the
**Titles & videos** list, where it has a red dot and the same words after its name (a title that is not
analyzed is **? not analyzed** and one that has no video track **✗ no video track**, the error being the
same). Then the examination of the clip: two chapters that would fall on the same key picture (x264 puts, by
default, a key picture every 250 pictures and one at a scene change, so two chapters closer than that may
share one: move or delete one of them; the message says how many key pictures the video has and how far apart
they are), a clip that ffmpeg cannot make, a clip that does not start on an IDR picture and whose first
picture cannot be made one, a stream that is not what the disc declares. When the copy is made, a warning
lists the checks that it went without, and the title reads **⚠ forced copy** in the same two places, with an
amber dot in the list. Without the box, a copy that the examination refuses is encoded as before; the warning
says what refused it and, when the box would have lifted every reason, to tick it (`title.copy_forceable` for
a refusal of the plan, a note of the writer for the examination). No forced copy was tried on a player, and a
player may refuse it.

**A video that its file says to turn** (a phone held upright, or upside down) is never copied, forced or not:
a copy takes the pictures as they are stored, and the disc has no note that tells a player to turn them. The
analysis does not read that note, so the plan still shows the copy; the writer reads it before anything is made
for the title. Without the box the video is encoded, which turns it, and the report of the compilation says
why; with the box the compilation stops.

### A video coded as field pictures

Some 1080i recordings code each field as a picture of its own (PAFF). A copy that is not forced is refused for
them; a **forced** one takes them. The copy that ffmpeg makes of such a video has, from most sources, one packet
for each field, while a disc has both fields of a frame in one packet: left so, such a video may play at twice
its speed, its sound at the right one. Since 2.5.2 and
2.6.2, BDStyler puts the two fields of each frame back in one packet; neither the pictures nor the sound change.
The compilation stops, and says around where, if the times of the pictures then do not go from one frame to the
next, as those of some Matroska files made from such a recording do, or as where a damaged recording lost the
first field of a frame: untick the box, and the video is encoded.

### A film cut in an open GOP

x264 with `open-gop` ends its groups of pictures on an I picture that is not an IDR picture, and a film cut
there by a tool that copies the video (a trim without encoding) starts on one: the pictures that lead it on
the screen refer to what the cut removed, and a disc starts a clip on an IDR picture, where the first mark of
its chapters is. A copy that is not forced is refused for it (“does not start with an IDR picture”) and the
video is encoded, as it always was. A **forced** copy (since 1.6.0) makes the first picture an IDR picture
instead, without encoding anything again (`bdmv/idr_start.py`, called by the writer once ffmpeg has copied the
clip and before the arrival times are corrected, then the clip is examined again, its chapters aligned, and
the rest goes on as for any copy):

* the slices of the first picture become IDR slices (NAL unit type 5, a new `idr_pic_id`, `frame_num` 0, the
  order of display 0, the marking of an IDR picture);
* the pictures that follow it in the stream and precede it on the screen (the *leading* pictures, up to 16)
  are dropped;
* the numbers of the pictures that follow (`frame_num`, `pic_order_cnt_lsb`, the operations that name
  pictures) are made again up to the next IDR picture, or to the end of the video when it has none;
* the slice data is never decoded or changed (a CABAC slice keeps its bytes; a CAVLC slice is shifted by the
  bits its header gained or lost, if they make whole bytes), so the pictures that stay are the very pictures
  of the source, and their time stamps, their PCR and the sound are kept. The PCR that the dropped pictures
  carried go with them, so that the time between two PCR is longer after the first picture by what those
  pictures lasted (measured: at most 0.63 s, with 13 pictures dropped; the clip that ffmpeg makes has up to
  0.125 s); this was not tried on a player.

What it costs: the clip is read and written once more, with no decoding and no encoding apart from a check of
the result. The work is done by the program, not by the disk, so a faster disk does not help. Measured on
720p50 clips of 70 to 150 MB, it takes about a second for every 40 to 70 MB when the numbers of the whole
video are made again, which is what happens when the video has no other IDR picture (x264 with `open-gop`
often leaves few or none): a minute for every 3 or 4 GB, several minutes for a feature film at Blu-ray rates.
It is several times quicker when an IDR picture comes soon after the start (only the pictures up to it are
rewritten, the rest is copied). The check decodes up to 15 seconds of the two clips (up to five windows of 3
seconds: the first at the start, the others spread over the part that was numbered again) and adds about ten
seconds, whatever the length of the film. While it runs, the step writes the new clip beside the old one
before it replaces it: the work folder needs room for one more copy of the clip (the check of the free room
before a compilation does not count it). The bar has its own part for it, a twentieth of the cost of an
encoding of the same length, planned as the second copy is: the right size for the worst case, generous for
the others. A note after the copy says how many pictures were dropped and up to where the numbers were made
again; the plan text of a forced copy and the tooltip of the box say that it is done. What is refused stops
the compilation, with the reason of the module and what to do about it: CAVLC data whose header would change
by a number of bits that is not a multiple of 8 (x264 without `cabac`), a video flagged as interlaced (coded as
fields, in MBAFF, or whole frames that are only flagged, as BDStyler itself writes at 25 and 29.97), a gap in
`frame_num`, a leading picture that a picture which stays depends on, more than one set of
parameters, a stream whose first picture has no parameter sets ahead of it, or a decoder that does not show
the same pictures. A film from a Matroska or MP4 file (x264 puts the sets into its header) has none ahead of
its first picture, unless ffmpeg puts them back (it does for the IDR pictures and, from its version 7.1, for a
picture that carries a buffering period message): the copy with the sets repeated, described below, is then
made first, and it is that clip that is rewritten. **No forced copy was tried on a player, and none of these rewritten clips either**: only
ffmpeg, libbluray (`ffprobe bluray:`) and the judges of the diagnosis have read them.

**Copy without re-encoding (experimental)**, in the **Video** setting of a title (`"encoding": "remux"` in
the file), puts the video on the disc as it is: no loss at all, and much faster. Only the sound and the
subtitles are made again. Since x264 no longer makes the stream follow the rules, BDStyler checks them
itself, twice. What it takes is **one table**, a row for each format (`bdmv/copy_rules.py`), that the
analysis, the examination of the clip, the plan, the report of the analysis and the qualification disc all
read. Since 1.3.0 it has seven rows:

| Disc | Video copied (H.264, High, level 4.1 at most) | Pixels | What the disc declares | Played by a player |
|---|---|---|---|---|
| 1080 | 1920 × 1080 progressive at 23.976 | square | 1080p at 23.976 | **yes**: a copied bonus passed G1 to G3 on the LG BD350, and played on the Panasonic DP-UB150 |
| 1080 | 1440 × 1080 progressive at 23.976 | 4:3 (shown at 16:9) | 1080p at 23.976 | not tried yet |
| 1080 at 25 | 1920 × 1080 interlaced at 25 | square | 1080i at 25 | not tried yet |
| 1080 at 29.97 | 1920 × 1080 interlaced at 29.97 | square | 1080i at 29.97 | not tried yet |
| 720p | 1280 × 720 progressive at 23.976 | square | 720p at 23.976 | not tried yet |
| 720p | 1280 × 720 progressive at 50 | square | 720p at 50 | not tried yet |
| 720p | 1280 × 720 progressive at 59.94 | square | 720p at 59.94 | not tried yet |

A disc has **one** format and **one** rate for every title (its index declares them once), so a video is
copied only onto the disc of its own format and rate: a 25 fps interlaced video on a 25 disc, a 50 fps 720p
video on a 720p disc at 50. A 720p video on a 1080 disc, a 1080 video on a 720p disc and a video at another
rate than the disc's are not mixed in: they are encoded, and the checks say why (except a forced copy of a
progressive 1080p video at [50 or 59.94](#1080p-at-50-and-5994-beyond-the-standard-experimental)). A forced copy
also takes a progressive 1080p video at [25 or 29.97](#1080p-at-25-and-2997-outside-the-standard-experimental),
onto a 1080 disc at its own rate only. The library that writes the disc declares the format and the rate from
the rate alone, so a 1080 disc at 25 or 29.97 is 1080i whatever its clips hold (only the files of a forced
progressive title declare 1080p), and the 1440 × 1080 clip is declared 1080 (its pixels, 4:3, make its picture
16:9: 1440 × 4/3 = 1920). These codes were read back, for each row, from a disc written for real.

**Before**, from the analysis: the video must already be compliant and be H.264, one of the rows above for the
disc it goes onto, 16:9 as it is shown, at the frame rate of the disc. If not, the checks say why, with the
formats that the disc takes, and the video is encoded. A video that ffprobe reads as interlaced is the one of
an interlaced row. One whose pictures are whole but coded as interlaced (PsF: what BDStyler itself writes on a
disc at 25 or 29.97, and some camcorders and television files) is read as progressive by ffprobe, so for a
1920 × 1080 H.264 video at these rates BDStyler reads its parameter sets too and takes it as the interlaced row:
it is copied onto a 1080 disc at its rate as any video of that row. A project analyzed by an earlier version
keeps what it was told until **Analyze again**. A video in progressive pictures at 25 or 29.97 is copied only if
[forced](#1080p-at-25-and-2997-outside-the-standard-experimental). On a DVD, the average rate that the
analysis gives must also be 16 Mbit/s at most, unless the copy is forced. When the file gives no video rate,
it is estimated from the size of the file less its sounds (one of unknown rate counted at 4 Mbit/s if it is
lossless, 0.5 Mbit/s if not), and an estimate above 17.6 Mbit/s refuses the copy: the margin covers the
container, which the estimate counts. The same estimate is what **Fitted to the disc** counts for a copy
on a DVD, until the writer has made the copy and measured it.

**After**, once its clip is made, BDStyler reads the video stream picture by picture. It must have:

* the Main or High profile, level 4.1 at most, 4:2:0 in 8 bits;
* the size and the pixels of its row (square, or 4:3 for 1440 × 1080), as shown after the cropping;
* for a progressive row, whole pictures (`frame_mbs_only_flag` 1); for an interlaced row, `frame_mbs_only_flag`
  0 and a `pic_struct` (picture timing SEI) in the stream, with the pictures coded as **frames**: MBAFF (what
  x264 writes for interlaced video), or whole pictures flagged interlaced. The order of the fields is not
  judged. **Field pictures** (PAFF: each field a picture of its own) are refused, with a reason that says “field
  pictures” and counts them: x264 writes none and none was at hand, so their slices, their packets and their
  key pictures could not be measured; an SPS that allows interlaced coding does not tell how each picture is
  coded, so the first slice of each picture is read;
* at most 4 reference pictures, at most 3 B pictures in a row;
* a NAL HRD that announces at most 40 Mbit/s (16 on a DVD) and a 30 Mbit buffer;
* at least 4 slices in each picture;
* an IDR picture first, then a key I picture at least every second (every 24, 25, 30, 50 or 60 pictures, the
  rate rounded: one millisecond of slack is allowed, because a Matroska file writes its times in whole
  milliseconds), an access unit delimiter before each picture, one SPS for the whole stream, and no other
  layer or view (SVC, MVC 3D).

None of these numbers comes from the specification: they are what x264 writes in its Blu-ray mode, **measured
on the encodes of BDStyler itself** (slices, level, key pictures, the picture timing of the interlaced rows), and
what the decoded picture buffer of level 4.1 holds (4 pictures at 1920 × 1080, which is the limit kept for
every row, because x264 does not clamp it: a stricter rule costs a re-encode and a looser one could cost a disc
that does not play). **Left out**: 1080p at **24** frames per second (the library that writes the disc has no
format for it: it would need a (24, 1) entry that declares video format 6 and rate code 2; a test keeps every row
of the table to a rate the library declares); 1440 × 1080 interlaced; field pictures; a video that is not the
format and the rate of the disc (apart from the forced copies of [1080p at 25 and 29.97](#1080p-at-25-and-2997-outside-the-standard-experimental)
and [at 50 and 59.94](#1080p-at-50-and-5994-beyond-the-standard-experimental)).

The chapters cannot become key pictures where the project places them, as an encoding makes them: each one
moves onto the nearest key picture that a player can start from (the first stays at the start of the clip,
and a chapter halfway between two key pictures goes on the earlier one, as `bdmvkit` puts its marks). Those
are the IDR pictures and, in a video coded with an open GOP (`open-gop` of x264, where the I picture that
opens a GOP is not an IDR picture), the I pictures that are random access points in the clip and carry a
recovery point SEI message and the parameter sets (SPS, PPS) ahead of them, which is what a decoder that
starts there needs. A P picture (an intra refresh makes such key pictures), an I picture without the message
and an I picture without the sets take no chapter.

x264 writes the parameter sets of a stream into a Matroska or MP4 file once, in its header, and ffmpeg puts
them back ahead of the IDR pictures only (and, from its version 7.1, ahead of the pictures that carry a
buffering period message, which x264 writes in its Blu-ray mode: with that ffmpeg a film coded for a disc
needs nothing more, and with an older one it is copied a second time as well). In a transport stream x264
writes them ahead of every key picture itself. When two chapters would share a key picture and some I pictures
lack the sets, and nothing else keeps the copy from the disc at the level of a forced copy (a size that the
table has for the rate of the disc: the rest, the level, the HRD, the slices and the key pictures, is what
**Force the copy** leaves to the user, and the start of the clip is not looked at here, its first picture
being dealt with once the second copy is made), the writer makes the copy a second time
with the sets written once ahead of every key picture (the filters
`h264_mp4toannexb,filter_units=remove_types=7|8|9,dump_extra=freq=keyframe`: the sets that a filter or the
stream had put in the pictures are taken out, and those of the header of the stream are written ahead of each
key picture), examines the new clip, and keeps it only if it holds the same pictures, each with its delimiter
in front, with the sets ahead of every I picture that lacked them, none written twice and none of the first
clip lost, and nothing else changed; otherwise the first clip stays, the chapters stay refused, and the
message says why. The second copy is made before anything is rewritten when the first picture lacks the sets
too, the usual case of a film cut before its first IDR picture; when the first picture has them, the clip is
rewritten first and its second copy is rewritten in its turn. A copy that is not forced and that the checks
that a forced copy skips refuse (the HRD, the slices…) is made a second time all the same: the second copy
cannot lift those reasons, but it says whether **Force the copy** would keep the copy, and the title is then
encoded after it. A copy that needs no second pass gives the clip that it always gave. The notes of the
compilation say when a chapter sits on an I picture that is not an IDR picture, and when the second copy was
made: no player was tried with either. An IDR picture is a place for a chapter as it always was, whatever
stands ahead of it.

Two chapters on the same picture would shift the numbers of the following ones, and the menus would jump to
the wrong scene: the copy is then refused (a forced copy stops the compilation instead, as above), and the
message says how many key pictures the video has where a chapter can go, how far apart they are at most, and
what leaves an I picture aside. The picture that the chapter editor shows at a chapter is the one of the
source video at that instant, so for a copy it can differ from the picture the chapter will start on; the
editor says so under the picture. Chapters found by
[the detection](#detecting-chapters-in-the-picture-and-the-sound) are ordinary chapters and move in the
same way.

A copy that fails the examination is deleted, and the video is encoded after all, **as the title would have been
encoded**: the deinterlacing it asks for (**Automatic** deinterlaces an interlaced video, **Native 1080i**
writes its fields) and the format of the disc. The progress of the compilation says so as soon as the clip is
refused, before the encoding that follows, and a warning gives the reasons (“copy of the video refused after its
check (…); it was re-encoded”), with the way to keep the copy anyway, **Force the copy**, when that would have
kept it. A file from a camera or from television may well meet it, since nothing makes such a file follow every
rule (a buffer model announced, four slices in each picture…): the reasons say which. Copied videos are made
first; with **Fitted to the disc**, the other movies share what they leave.

The bar of the progress was not planned for that encoding (a copy counts for a tenth of an encoding of the same
length). When a copy is refused, what is left of the bar is shared again, from where it is, between what is left
to do: the copies to come, this encoding (by the length of the title, like any other), and the writing of the disc
and the correction of the arrival times, which keep the weight they had. The bar goes on, more slowly, through the
encoding and never goes back; the writing of the disc and the correction have what the encoding leaves of the last
fifth of the bar, which is little when the encoding was most of the work. (In 1.4.2 and the versions before
it, and in 2.0.0b1, the bar stood at 80 % while the title was encoded when every movie of the disc was to be
copied.) The rewrite of the first picture of a forced copy (above) has its own part of the bar, planned in the
same way. The second copy of a clip (above) is planned in the same way: it counts as a copy more, and as the
encoding of its title too when the checks that a forced copy skips refuse the copy whatever the second copy
does.

**Always re-encode** (`"transcode"`) is the same as **Automatic** (`"auto"`): the video is always encoded.

**Played by a player**: only a copied video in 1080p at 23.976. The bonus of the qualification disc passed G1 to
G3 on the LG BD350 (December 2026), smooth to its end, its second chapter found at once, fast forward and
rewind resuming with the sound, and played well on a Panasonic DP-UB150 with a disc of 1.0.0. **No other
format has been tried on any player**: each is written to the rules above and read back by software (the
pictures of the clip are those of the source, the files declare the codes above), nothing more. The
qualification disc makes one for each row (`--copy FORMAT`,
[QUALIFICATION.md](../QUALIFICATION.md)); check such a disc on yours before you burn several.

### 1080p at 50 and 59.94: beyond the standard (experimental)

The cameras of the AVCHD 2.0 kind write 1920 × 1080 progressive H.264 at 50 or 59.94 pictures a second, level
4.2, often as `.MTS` files. Blu-ray has no 1080p at these rates, so such a video is encoded: at the rate of the
disc (which leaves out pictures), or as fields with **Native 1080i** on a disc at 25 or 29.97. With **Copy without
re-encoding** and **Force the copy (at your own risk)**, BDStyler copies it instead onto a **1080** Blu-ray disc, whatever
the rate of the disc (`bdmv/copy_rules.py`, `OFF_STANDARD_RULES`; `bdmv/off_standard.py`). A video that is not
forced is never copied this way, and neither a 720p disc nor a DVD takes it: an
[AVCHD disc](#avchd-discs-on-dvd-experimental) has no format for it, and a forced copy of one stops the
compilation of such a disc.

* What the files of the title declare is checked, although the copy is forced: H.264, 1920 × 1080, progressive
  (a video that the analysis reads as interlaced is not copied this way, nor one whose stream allows field
  coding), Main or High profile, level 4.2 at most, 4:2:0 in 8 bits, and a constant rate of 50 or 59.94 (the
  analysis compares the average rate with the announced one, the examination of the clip the times of its
  pictures, within 2 %). Exactly 60 is refused: the format has no rate code for it.
  The other checks of a copy (reference frames, the peak rate and buffer that the stream announces, slices, key
  pictures) are skipped, as for any forced copy, and the warning of the writer lists what the clip went without.
* The video takes on average no more than what the stream of a disc leaves it: 40 Mbit/s, less beside a heavy
  sound that is kept, or beside AC-3 sounds of more than 5.76 Mbit/s together (the clip information
  declares 48 Mbit/s for the whole stream). The analysis refuses a video whose bit rate it knows to be above
  40 Mbit/s; the clip that is copied is measured too, against the lower limit where there is one, for a
  `.MTS` file says no rate.
* A video that its file says to turn (a phone held upright, or upside down) is refused when the disc is
  written: a copy cannot turn its pictures, encoding does.
* The clip information file and the PlayList of the title declare 1080p (format 6) and rate 6 (50) or 7
  (59.94), and so does the video of its pop-up menu. `index.bdmv` keeps the codes of the disc, as the other
  titles and the menus do; the library that writes the disc would otherwise take those of the first title, so
  `bdmv/off_standard.py` writes the codes of the disc back into it, and into its copy in `BDMV/BACKUP`.
* The suggestion of a frame rate for the disc (the **Compile disc** dialog) leaves such a title out: its copy
  is at its own rate whatever the disc's.
* The plan warns of each such title (`title.video_off_standard`), and the analysis report says "outside the
  standard" after the format.

**Nothing of this was tried on a player**, and a player may refuse the title, or the disc: the Blu-ray standard
does not have these formats. The software checks of the disc read it back (the codes above, the pictures of the
source), nothing more.

### 1080p at 25 and 29.97: outside the standard (experimental)

Many cameras, phones and editing programs write 1920 × 1080 H.264 in progressive pictures at 25 or 29.97 a
second. Blu-ray has these rates in 1080i only, so such a video is encoded, into whole pictures flagged
interlaced. With **Copy without re-encoding** and **Force the copy (at your own risk)**, BDStyler copies it
instead onto a **1080** disc at the video's rate, a DVD (AVCHD) too (`copy_rules.forced_interlaced_rule`). The
files of that title declare it 1080p at the disc's rate (`bdmv/off_standard.py`), the stream is left as it is,
and `index.bdmv`, the menus and the other titles stay 1080i. That choice is a judgement, not a measure: nothing
says how a player takes it, and tools that write such discs disagree.

This is **outside the Blu-ray standard** and **tried on no player**: a player may refuse to play it, or show it
wrongly. The checks warn of each such title (`title.video_off_standard`). Unlike the copy at 50 or 59.94,
this one does not require a profile, a level, a sampling, a constant rate or a bit rate: the checks name what
it goes without, and the video goes onto the disc as it is, even in 10 bits, at a variable rate (as many
phones record) or above 40 Mbit/s (some cameras record at 50), which goes over what a Blu-ray disc carries
(16 Mbit/s on a DVD): let such a video be re-encoded. A video that its file says to turn cannot be copied (a
copy cannot turn the pictures): the compilation stops when the disc is written, and the checks before it do
not see the turn.
A video whose progressive pictures are coded as interlaced (PsF) needs none of this: it is copied as the
interlaced row, without forcing anything, if it passes the other checks of a copy (on a DVD, a peak rate of
16 Mbit/s at most).

## Detecting chapters in the picture and the sound

**Detect**, under **Create automatically** in the chapter editor of the **Title** tab, finds chapters in the video itself: where a black
picture or a silence ends, or where the scene changes. The user guide says how to use it
([Detecting chapters from the picture and the sound](../user-guide/en/05-videos-and-titles.md#detecting-chapters-from-the-picture-and-the-sound)).
This section says what it does.

The result is a list of ordinary chapters. The project file holds no more than with chapters typed in, and
the disc is made from them in the same way: for a video copied without re-encoding, each chapter moves onto
the nearest key picture ([above](#copy-without-re-encoding-experimental)). The field of the minimum gap
does not go below 30 seconds, and a copy that passes the examination has a key picture at least every
second, so two detected chapters share a key picture only if two key pictures where a chapter can go are 30
seconds or more apart. The examination counts every key picture, and a chapter does not go on every one:
an I picture that is not an IDR picture takes a chapter only with its recovery point message and its
parameter sets ([above](#copy-without-re-encoding-experimental)), so the examination does not make this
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
* **A chapter goes where the black picture or the silence ends**, since the sequence starts when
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
the sound from one layout to another, such as a film in 5.1 and its commercials in stereo, or from one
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

Each audio track of a title has a **sound** setting (**Sound of the selected track** in the **Title** tab,
`audio_mode` in the project file): **Converted to AC-3 if needed** (`auto`, the default) or **Original
sound (experimental)** (`keep`). With the default, which is what BDStyler has always done:

| Track of the video | On the disc |
|---|---|
| AC-3 (Dolby Digital) at 48 kHz, 5.1 channels at most, 640 kbit/s at most | **copied** as it is |
| any other track with 6 channels or more (5.1, 7.1) | **encoded** as AC-3 5.1, 448 kbit/s by default, 48 kHz |
| any other track (mono, stereo, unknown) | **encoded** as AC-3 stereo, 192 kbit/s by default, 48 kHz |

The rate of an encoded track is the **AC-3 bit rate** of the disc, `disc.ac3_bit_rate` (see
[the AC-3 bit rate](#the-ac-3-bit-rate)). A **lossless** track (TrueHD, MLP, FLAC, ALAC, PCM, DTS-HD
Master Audio) that is encoded is turned into AC-3 with a loss of quality, and the checks say so for each
one.

#### Keeping the original sound (experimental)

With **Original sound**, BDStyler keeps the sound of a track when the Blu-ray format can carry it as the
file has it. **Only one player has tried a disc made so** (a Panasonic DP-UB150, 2026-12-12: a DTS 5.1 and a
24-bit LPCM 5.1 track, its sound going to a television), and what DTS-HD Master Audio does could not be
tried at all where BDStyler is built (no sample of that format is available there, so the tests of that
case check the arithmetic and the plan, not a stream). Every kept track is announced by a warning in the
checks and in the import report, and the track says in the **Disc** column what it became.

| Source of the track | With **Original sound** |
|---|---|
| AC-3 that follows the rules | copied (as by default) |
| DTS, DTS-ES (48 kHz, 8 channels at most) | **copied**, declared as DTS |
| DTS-HD High Resolution (48, 96 or 192 kHz) | **copied**, declared as DTS-HD |
| DTS-HD Master Audio, with or without DTS:X (48, 96 or 192 kHz) | **copied**, declared as DTS-HD MA |
| TrueHD, with or without Atmos (48, 96 or 192 kHz, 2 to 8 channels, 6 at most at 192 kHz) | **copied**, with an **AC-3 core** that BDStyler adds to it (see below) |
| MLP, FLAC, ALAC, PCM with whole samples, and a TrueHD on a DVD | **written as LPCM** (see below) |
| anything else: mono, 44.1 kHz or another rate, E-AC-3, AAC, Opus, MP3, an AC-3 the disc does not take | **encoded** as AC-3, and the track says why |

* **DTS** is copied by `bdmvkit` as the stream it is. The kind (DTS, DTS-HD High Resolution, DTS-HD
  Master Audio) is read from the **profile** that ffprobe gives; a DTS track whose profile is missing
  (analyze the file again), **DTS Express** (reserved for secondary tracks), **DTS 96/24** (neither DTS
  nor DTS-HD on a disc) or an unknown profile is not copied and is encoded.
* **TrueHD** (Atmos included, which is inside the TrueHD) is copied bit for bit. A Blu-ray asks for an **AC-3
  core** in the same stream: BDStyler **encodes one from the TrueHD** (5.1 for six channels or more, stereo
  otherwise; 640 kbit/s in 5.1 and 192 kbit/s in stereo, or the **AC-3 bit rate** of the disc when one is chosen)
  and puts the two together, as on a commercial disc. A player or an amplifier that reads TrueHD plays it;
  another plays the core. The loudness normalization touches neither the TrueHD nor this core. The core is
  encoded with ffmpeg's AC-3 encoder and the disc is read back by the tests; **no player has been tried**. A
  TrueHD that the format cannot take (mono, more than 8 channels, 44.1 kHz or another rate, 7.1 at 192 kHz) is
  judged as a lossless sound below, which cannot take it either: it becomes AC-3. A `.m2ts` of a Blu-ray lists
  the core of its own TrueHD as a separate AC-3 track, treated as any other.
* **LPCM** is written by ffmpeg's `pcm_bluray` encoder with the channels, the rate and the depth of the
  source, with no remixing:
  * rates **48, 96 and 192 kHz**; other rates, such as 44.1 kHz, are refused;
  * depth **16 or 24 bits** (a sample of 17 to 24 bits is written at 24, one of up to 16 at 16); samples of
    floating point or of more than 24 bits are refused;
  * at **192 kHz**, no more than 6 channel slots (5.1 at most);
  * **7.1 at 24 bits is refused**: the `pcm_bluray` encoder of ffmpeg 6.1.1 writes wrong samples for it
    (7.1 at 16 bits is kept);
  * **mono is refused**: the disc would declare the track as stereo;
  * only the arrangements of channels that the encoder writes exactly are kept (stereo, 3.0, 4.0, quad,
    5.0(side), 5.1, 7.0, 7.1, …); 2.1, 3.1, 4.1, 6.0, 6.1 and the like lose or remix a channel, and are
    refused. A file that does not say its arrangement is kept only for 2, 6 and 8 channels.
* **A copied sound is not completed with silence**: one shorter than the film stops before the end. An
  *encoded* sound, LPCM included, is cut or completed to the length of the video.
* **On a DVD** ([AVCHD](#avchd-discs-on-dvd-experimental)), a DTS is encoded as AC-3 (AVCHD takes no DTS), a
  TrueHD is written as LPCM when LPCM takes it (a 7.1 at 24 bits is encoded as AC-3), and an LPCM track from a
  96 or 192 kHz source is written at 48 kHz; the track and the checks say so.
* **E-AC-3 is never copied**: it is allowed on a Blu-ray as a secondary track or as an addition to an AC-3
  core, not as the main track that BDStyler writes; it becomes AC-3. FLAC, ALAC, AAC, Opus, MP3 and the rest
  are not Blu-ray formats.
* A track that cannot be kept keeps the wish in the project (`audio_mode` stays `keep`): the **Title** tab
  and the import report say why it is encoded. Analyzing the file again keeps the wish of every track as
  long as all the tracks that were chosen are still in the file; if one is gone, the choices are made
  again from the default.
* **Which ffmpeg**: the arrangements of channels, rates and depths above were measured with the `pcm_bluray`
  encoder of **ffmpeg 6.1.1**, the one of the tests on Linux, and with no other. The ffmpeg of the Android
  application is 9.0.3, which was not measured, and a computer may have any other: the integration tests
  (`tests/integration/test_audio_keep.py`) read back every combination that BDStyler keeps and fail for an
  ffmpeg that writes one differently. BDStyler does not look for the version from which that encoder exists,
  and checks only that ffmpeg has `libx264`: an ffmpeg built without `pcm_bluray` stops the compilation of a
  disc that writes LPCM, with ffmpeg's own message; the copy of a DTS needs no encoder. The `dca` encoder that
  makes the DTS track of the qualification disc is an experimental one in ffmpeg 6.1.1 (`-strict -2`).
* **Not proven**: whether a player takes the way ffmpeg writes a DTS-HD stream copied from a Matroska file,
  and, beyond the one trial above, how other players take a DTS or a multichannel LPCM track. Only the discs
  of the qualification sheet M can say ([the qualification disc](../QUALIFICATION.md)).

#### What a kept sound takes of the disc

The rate of a track on the disc (`audio_chain.audio_bps`) is counted for the size gauge, for **Fitted to
the disc**, and for the limit of the transport stream:

| Track | Counted at |
|---|---|
| AC-3 encoded | its rate: 192 or 448 kbit/s by default, or the **AC-3 bit rate** of the disc |
| AC-3 copied | 640 kbit/s (the maximum; the real rate of the file is not read) |
| LPCM | its channel slots × its rate × its depth (a track of 3, 5 or 7 channels has an empty slot): 5.1 at 48 kHz and 24 bits is 6.9 Mbit/s, stereo at 16 bits is 1.5 Mbit/s |
| DTS | 1.536 Mbit/s |
| DTS-HD High Resolution | 6 Mbit/s |
| DTS-HD Master Audio | **at most 24.5 Mbit/s**: 1.5 times the average rate of the file when it gives one, 24.5 Mbit/s when it does not |
| TrueHD | 1.5 times the average rate of the file when it gives one, what its samples take unpacked at 24 bits when it does not (9.2 Mbit/s for 7.1 at 48 kHz, 6.9 for 5.1), **at most 18 Mbit/s**; plus **1.8 Mbit/s** for the way it is packed (each of its 1,200 access units a second may take a packet of its own) and **its AC-3 core** |

The DTS-HD Master Audio and TrueHD rates are **upper bounds**, because those sounds are of a variable rate: a disc whose
estimate does not fit may well fit once written, and the size gauge may say that it **does not fit**.
Nothing here measures the real stream.

While the AC-3 cores are put into a clip, the clip is written a second time beside itself: the check of the
free room before a compilation counts the largest clip that keeps a TrueHD once more, on top of the disc.

The movie keeps the rest of the transport stream: 48 Mbit/s divided by 1.08 (the share of the packet
headers and tables), less its sound and 256 kbit/s per subtitle track, at most 40 Mbit/s. A disc whose kept
sound leaves a movie **less than 4 Mbit/s** is not written: the compilation stops with the title and the
reason. A Blu-ray disc with only AC-3 tracks keeps the limit it always had, 40 Mbit/s, while they take no
more than 5.76 Mbit/s together (nine tracks of 640 kbit/s, or twelve converted at 448 kbit/s; a copied
AC-3 track counts for 640 kbit/s whatever its rate). Past that, a movie has what
their rates leave of the stream (48 Mbit/s ÷ 1.08 less the rates of the sounds, the subtitles apart: 38.0 Mbit/s
with ten tracks of 640 kbit/s, 36.8 with twelve, 24.0 with thirty-two). On a DVD, the rule is
18 Mbit/s divided by 1.08 less what goes beside the movie, at most 16 Mbit/s, whatever the sound.

When **Fitted to the disc** leaves a picture below 6 Mbit/s on average, the warning of the checks (see
[the checks](../reference/checks.md)) adds, if the movie that gets the least picture keeps a sound that is
not AC-3, how much room that sound takes and that its tracks can go back to AC-3 in the **Title** tab.
On a DVD, when every movie below 6 Mbit/s already gets all that the stream leaves beside its sound, the
warning does not advise a bigger disc or several discs: neither would give the picture more.

#### The AC-3 bit rate

The **AC-3 bit rate** of the disc (the **Compile disc** dialog; `disc.ac3_bit_rate` in the project file) is
the rate of every track that is **encoded** as AC-3:

* **Automatic** (the default) writes what `bdmvkit` always wrote: **192 kbit/s** in stereo and
  **448 kbit/s** from 6 channels. A disc made with it that keeps no TrueHD is byte for byte the disc of the
  earlier versions. The AC-3 core of a kept TrueHD is **640 kbit/s** in 5.1 (192 in stereo) on Automatic.
* **192, 224, 256, 320, 384, 448, 512, 576 or 640 kbit/s** apply to every encoded track, the core of a
  TrueHD included, whatever its channels. 640 kbit/s is the maximum of a Blu-ray AC-3 track. A rate above 448 kbit/s gains nothing on a
  stereo track.
* A track that is **copied** keeps the rate of its file; the music of a menu stays at 192 kbit/s.
* The size gauge, the checks and **Fitted to the disc** count the sound at the rate chosen.

### Loudness normalization

Since 1.3.0 a disc can bring every sound it **encodes** to the same level, so that you do not have to adjust the
volume when you go from one title to another, or from a menu to its movie. It is the `disc.normalize_loudness`
setting of the project file (`false` by default: a disc without it is written exactly as it always was, with
the same commands to ffmpeg and to `bdmvkit` and the same progress bar). The target is the one of EBU R128:
**-23 LUFS** (integrated loudness) with a true peak of **-2 dBTP** at most.

* **What is measured**: each audio track that the disc encodes as AC-3, and the music of each menu (as the
  stereo it is encoded as, and no more of it than its clip plays), before any clip is made. A track is
  measured **once**, however many titles carry it: the same stream of the same file, for the same seconds and
  written with the same channels. A 5.1 track is measured as 5.1 (the weights of ITU-R BS.1770 for each
  channel), and a source of 3, 4 or 5 channels that the disc writes as stereo is measured as stereo: it is
  the sound **as written** that is brought to the level, not the downmix that a player may make of it. A
  track is measured for the seconds that its clip keeps.
* **How it is done**: two passes, and a constant gain between them. The first reads the whole sound through
  ffmpeg's `ebur128` meter (the integrated loudness, the true peak and the loudness range, `LRA`). The gain is
  the smallest of three: what brings the loudness to -23 LUFS, what keeps the true peak at -2 dBTP, and
  **+30 dB**. The second pass is the encoding that the disc does anyway: the gain is a `volume=<gain>dB` filter
  placed in front of the padding of the track in the same ffmpeg command, so the sound is not read a third time
  and nothing is added to its length. A **constant** gain cannot clip, change the dynamics, or push a quiet
  scene up and a loud one down: the range of the film is **measured, never changed or enforced, and not shown** (`LRA`
  11 LU is the target of R128 for a program, not a limit that BDStyler applies). The ffmpeg `loudnorm`
  filter, the usual tool with two passes, was measured and left aside: with a film of a wide range it falls back
  to its dynamic mode, which lands about 2 LU off the target (-25.1 LUFS for a film measured at -22.2).
* **The music of a menu**: the clip of a menu is encoded from a sound file, by `bdmvkit` (by BDStyler for a
  menu with a video), with no gain of its own, so the gain is written into that file. With the setting, the
  music is **always** written as a FLAC of the working folder (`menuNN-music.flac`, played as many times as the
  clip takes, or cut at the length chosen for it) — also when it is long enough to be played once and would
  otherwise be used as it is. The file of the user is never touched.
* **What is left as it is**, each case announced in the warnings of the compilation, naming the title and the
  track (or the menu): a sound that **cannot be measured** (silent or under -70 LUFS, shorter than about
  400 ms, a stream that changes its layout in the middle, a file that ffmpeg cannot read) is encoded without a
  gain, at its own level, and the warning says why (it is still **encoded**: see the AC-3 track below); a sound whose **true peak** would pass -2 dBTP before it reached -23 LUFS
  (a quiet film with sharp peaks), or that is so quiet that **+30 dB** do not reach it, is given the gain that
  fits, and the warning says the level it reached (-25.1 LUFS and not -23, for example). A sound that lands
  within 0.5 LU of the target is not mentioned, and a gain that rounds to 0 dB adds no filter. What cannot be
  measured never makes the disc fail: only the cancel button stops the writing, and an ffmpeg without the
  `ebur128` filter, which is said before anything is encoded.
* **What is not touched**: a track that is not encoded: a **DTS**, **TrueHD** or **LPCM** track kept
  ([keeping the original sound](#keeping-the-original-sound-experimental)), an AC-3 track that is set to keep
  its sound, a silence made for a file without sound. They stay at their own level, and each is announced as
  not normalized. An AC-3 track that follows the rules is **copied** by a disc without the setting, and
  **encoded again** by a disc with it (a track is only brought to the level by being encoded): a small loss
  of quality, announced for each track. The plan decides this **before** any measure, and the writer does not
  go back to the copy: a track whose level then cannot be measured (silent, too short, unreadable) stays
  encoded again, with no gain, and its warning says "encoded with no gain", not that it was left alone.
* **The video does not matter**: a title whose video is copied, a draft, a 720 disc and a title with its fields
  kept or built are measured and gained like the others. A **draft** follows the setting too.
* **What it costs**: one reading of each sound, with nothing decoded for the picture: about 25 s for an hour of
  stereo and 2.5 min for two hours of 5.1 on the machine it was measured on (ffmpeg 6.1). The progress bar
  says what is measured ("Measuring the loudness of title 1/3: Film", then of each menu music) over a part
  of the bar that is estimated from the length of what is read against the length of what is encoded: the
  part is larger on a disc whose videos are copied, which has little else to do. The cancel button stops
  the pass at once, and nothing has then been written.
* **`dialnorm`** (the level that an AC-3 stream declares to a decoder) is left at ffmpeg's default of -31:
  the level is in the samples, whatever a player does with that field.

The result was checked by measuring again the clips that were written (`ebur128`, about 1 LU of precision, the
AC-3 encoding adding about 0.2 LU): a quiet stereo track measured at -45 LUFS came out at -23.1, a loud 5.1
track at -12.5 came out at -22.8, and a menu music too quiet to be raised to the target (-55 LUFS) was raised by
30 dB, which the warning said. **No disc made so has been tried on a player.**

### Choosing and ordering the tracks

* The ticked tracks go on the disc, in the order of the table; the first one is the track a player plays
  by default. With no track ticked, the first track of the file goes on the disc.
* A video without sound gets a silent track: every title of a Blu-ray has one.
* A video that was not analyzed has its sound encoded as AC-3 stereo, and the checks say so: analyze it
  again once ffprobe can read it.
* The language is a three-letter code, ISO 639-2 in its bibliographic form (`fre`, `ger`, `eng`): the one
  that discs and players use. A player shows it in its audio menu, and may choose a track by its
  language.
* A button that chooses a track asks for its **number**, the row of the **Disc** column, or, since 2.11.0,
  for its **language** ([Menus in depth](04-menus-in-depth.md#sound-and-subtitles-chosen-by-language)). With
  numbers, give the tracks the same order in every title, since the disc remembers the number
  ([How a disc is built](01-how-a-disc-is-built.md#commands)).

## Photo slideshows (experimental)

Since 2.11.0, a title can show photos instead of a video. It is a title like another — buttons, chapter
menus, a pop-up menu, button pictures (which show the photo), its **At the end** and added subtitle files
work with it — but its video is made by BDStyler while the disc is compiled. **Never tried on a set-top
player.**

### Making one

* **Add a slideshow…** (right-click on the list of titles, the command search, the **Titles** menu on
  macOS) asks for the photos and makes a title of them, sorted by name. An empty slot of a template has
  **Choose photos…**.
* The **Title** tab then holds the photos, the **Duration** of each one, the **Transition** and its **Fade
  duration**, the **Scaling** and the **Music**. Photos are added, removed and reordered with the buttons,
  the keys (**Delete**, **Ctrl+Up** and **Ctrl+Down**, ⌘ on a Mac) or by dragging; files dragged from the
  file manager onto the list are inserted where they are dropped.
* **Replace with a video…** turns it back into a video title, after a question: the photos, their times and
  the music go (**Undo** brings them back), the subtitle files stay.

### Photos

* JPEG, PNG, WebP, BMP, TIFF and GIF, told by their content, whatever their extension. Of an animated GIF or
  PNG, only the first picture is shown; animated WebP and HEIC are not supported.
* A photo is turned as the camera held it (EXIF), and shown over black where it is transparent; color
  profiles (ICC) are ignored.
* **Scaling**: **Fit inside** (the whole photo, with black bars; the default), **Fill (crop)** or
  **Stretch**.
* Up to 999 photos.

### Times, transition and music

* Each photo stays 5 s unless said otherwise, at least 1 s and at least twice the fade; the editor lengthens
  a shorter one and says so.
* **Transition**: **Cross-fade** (the default, 1 s, from 0.2 to 5 s) or **Hard cut**.
* The duration of a photo includes its fades: the slideshow lasts the sum of the durations, minus one fade
  per change of photo.
* One music file, repeated to the length of the slideshow and faded out over its last 2 s, then made into the
  disc's sound as that of any title is (AC-3, normalized when the disc asks for it). Without music, the title
  is silent.

### Chapters

Each photo has its chapter, from when it is alone on screen, named after it or **Photo N**. These chapters
cannot be added, removed, moved, detected or imported on their own — they follow the photos — but they can be
renamed, which names the photo. The remote's **Next** and **Previous** keys go from one photo to another, and
chapter menus and **Play from a chapter** use them as those of a video.

### At compile time

The video of the slideshow is made first, at the size and frame rate of the disc: each photo is composed once,
each photo held and each fade is encoded on its own (x264, CRF 16), and the parts are joined with the music
in a temporary file. That file is then encoded like any video, with the disc's quality setting: a second
encoding. The temporary files are in a hidden folder of the output folder and the free-space check counts
them; the time a large slideshow takes has not been measured. The checks warn that the feature is
experimental, and stop on an empty slideshow or a missing photo or music; a photo or music that cannot be
read stops the compilation when its turn comes ([Checks](../reference/checks.md#photo-slideshows)).

The command line checks and compiles a project with a slideshow but cannot make one, and neither can the
[Android app](11-android.md), which makes its disc. A template saved from a project turns a slideshow into an
empty video slot.

Next: [Subtitles](03-subtitles.md).
