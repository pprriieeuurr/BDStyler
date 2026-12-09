# 5. Videos and titles

Each video of the disc is a **title**. This chapter shows how to add them, and how to set what the
viewer will find in each one: chapters, soundtracks and subtitles.

## Adding videos

* **Home › Add videos** (also in the **Insert** and **Titles** tabs), then choose one or several files.
* Or drag the files from your file manager and drop them on the window.

BDStyler accepts the usual video files: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`, `.m4v`,
`.wmv`, and any other file that ffmpeg reads (choose **All files** in the file dialog).

If the project was made from a template, the videos first fill its **slots** (the titles that wait for a
video), in the natural order of their file names: `Episode 2` comes before `Episode 10`. Name your files
in the order you want, or fill the slots one by one. The videos left over become new titles, at the end
of the list.

### Filling or replacing one video

* Double-click a slot in the left pane, or select a title and click **Titles › Choose the video**.
* For a title that already has a video, the same command replaces it. The title keeps its name, what
  follows it and the buttons that lead to it.

### Removing what you do not need

* **Titles › Remove the empty slots** takes out every title still without a video, and the buttons that
  led to them. What came after them is joined up: in a series of six episodes where you filled four,
  episode 4 then goes back to the menu instead of going on to an empty episode 5.
* **Titles › Delete** removes the selected title. Buttons that led to it are left without a
  destination: their action reads **Play a title (not found)** in the **Properties** pane, and they would
  do nothing on the disc. Give them another action, or delete them too.

## The analysis of a video

When a video is added, BDStyler reads it with ffprobe: its length, picture, soundtracks, subtitles and
chapters. The title then shows one of these symbols, in the left pane:

* **○ video to choose**: a slot of a template, still without a video.
* **✓ compliant**: the picture and the sound already follow the Blu-ray rules.
* **↻ needs conversion**: the video will be converted when the disc is made. This is normal for almost
  every video: phones, cameras and the internet use other formats than Blu-ray.
* **✗ no video track**: the file holds no picture, a sound file for example.
* **? not analyzed**: ffprobe could not read the file, or ffmpeg was not found. The title is added all
  the same, and the status bar says what went wrong.

Hover over the title to read the detail, or use **Titles › Analysis report** for the full report of
each track. **Titles › Analyze again** reads the file once more, after you replaced it or fixed
ffmpeg.

## The Title pane

Select a title in the left pane: the right pane shows everything about it. Every change can be undone
with **Ctrl+Z**.

![The Title pane: the name, the file and its analysis, what happens at the end, the chapters, and the audio and subtitle tracks](../../images/title-panel.png)

### Name, file and analysis

* **Name**: the name of the title in BDStyler (in the left pane, in the actions of the buttons). The
  viewer never sees it: what appears on the screen is the text of the buttons.
* **File**: the video, with **Choose the video…** (or **Replace the video…**).
* **Analysis**: the result of the analysis, with **Analyze again** and **Report…**.

### Play

* **At the end**: what the player does when the title ends:
  * **Back to main menu** (the usual choice);
  * **Menu "…"**: another menu, such as the chapters menu or the extras menu;
  * **Play "…"**: another title, to chain episodes or the parts of a wedding;
  * **Stop playback**.
* **Video**: how the picture is handled.
  * **Automatic (convert if needed)**: the video is converted to the Blu-ray format. Keep this.
  * **Always re-encode**: today the same as **Automatic**: the picture is always converted.
  * **Copy without re-encoding (experimental)**: a video already in the Blu-ray format (H.264, 1920 ×
    1080, 23.976 frames per second) is copied as it is, without any loss and much faster. BDStyler checks
    it picture by picture; if it does not fit, it is converted after all, with a warning. So far, a copied
    video has been played by one set-top player only: try such a disc on yours.

### Chapters

The list of chapters, each with its start time and an optional name. Times are written
`hours:minutes:seconds.milliseconds`, such as `00:05:30.000` for five and a half minutes.

* Click a time or a name to change it.
* Type a time in the field below the list and click **Add**; with the field empty, **Add** places a
  chapter after the last one.
* **Delete** removes the selected chapter.
* **Create chapters** replaces all the chapters with one every N minutes (choose N in **Every**).
* **Use the file's chapters** puts back the chapters that the video file holds, if it has any.

Two chapters cannot start at the same time, nor after the end of the video: BDStyler refuses and says
why. Start the first chapter at `00:00:00.000`, the beginning of the video, as players expect.

#### Placing chapters on the picture

Above the list, the pane shows **the picture of the video** at an instant, so that you can put a chapter
where a scene starts instead of guessing its time.

* Drag the slider under the picture, or click it and use the keys: **←** and **→** move by one picture,
  **Shift + ←** and **Shift + →** by one second, **Page up** and **Page down** by ten seconds,
  **Ctrl + Page up** and **Ctrl + Page down** by one minute, **Home** and **End** to the first and to the
  last picture. The buttons **−10 s** and **+10 s** on either side of the slider do the same for ten
  seconds, and **−1 s**, **‹**, **›** and **+1 s** under it for one second and one picture.
* The time between the buttons is the instant of the picture shown, in the same form as the list. It is
  always the time of a picture: at 23.976 pictures a second, no picture starts at `00:00:20.000`, so
  moving there shows the picture of `00:00:20.020`. **Add**, with a time typed in the field, still adds
  exactly the time you typed.
* A mark on the slider shows each chapter; the selected chapter has a stronger one.
* **Add here** adds a chapter at the instant shown, and **Move here** moves the selected chapter there.
  Each is one step for **Ctrl+Z**. The usual refusals apply: a chapter cannot be added where another
  one starts.
* Selecting one chapter in the list shows its picture, and so does clicking the chapter that is selected
  already, to come back to it after looking elsewhere. Typing a time in the field below the list or
  changing a time in the list does too.

The picture is the one of **your video file**. When the disc is made, the encoder starts a chapter on a
key picture at the first picture at or after its time; a change of frame rate can move that picture by
one. For a video **copied without re-encoding**, each chapter moves onto the nearest key picture of the
video itself, which can be another picture than the one shown (two chapters that land on the same key
picture make BDStyler encode the video instead of copying it); a note under the picture says so.

Where no picture can be shown, a message takes its place and says why: the title is a template's slot
still waiting for its video, the video has not been analyzed yet, the file cannot be found, or ffmpeg
could not read a picture. The chapters can still be typed in as before.

> [!NOTE]
> A template whose menu has chapter buttons needs that many chapters. When you give it a video without
> chapters, BDStyler spreads that many chapters evenly over the video. It never replaces the real
> chapters of a video.

### Audio tracks

A video can carry several soundtracks: languages, a commentary, an audio description. The table lists
them all:

* **Burned**: untick a track to leave it off the disc. At least one track stays.
* **Track** and **Language**: the language is a three-letter code: `eng` (English), `fre` (French),
  `ger` (German), `spa` (Spanish), `ita` (Italian), `und` (undetermined)… Players show it in their audio
  menu. Correct it if the file says `und`.
* **On disc**: the number the track will have on the disc, and what becomes of it: **copied** as it is
  (a Dolby Digital track that follows the rules), or **encoded** as Dolby Digital (AC-3), in 5.1 or in
  stereo.
* The arrows move a track up or down: the first track is the one the player plays by default, and the
  numbers are those that the buttons "Choose audio track 2" use.

A video without sound gets a silent track: every Blu-ray title must have one.

### Subtitles

The table lists the subtitles that the video holds, and the subtitle files that you add.

* **Add SRT…** adds a subtitle file in the SRT format, the most common one. Its language is guessed from
  its name: `film.fr.srt` is French, `film.en.srt` English. Check it in the **Language** column.
* **Remove** takes out the selected SRT file (the video's own tracks are unticked instead).
* **Burned**, **Language**, **On disc** and the arrows work as for the audio tracks. A disc holds 32
  subtitle tracks per title at most.
* **At start**: a track to show as soon as the title starts, for example the French subtitles of a film
  in English. Without it, the title starts without subtitles, and the viewer turns them on with the
  remote control or a menu button.

The text of the subtitles is drawn by BDStyler into pictures, the form Blu-ray players need. Their size
(small, normal or large) and color (white or yellow) are chosen for the whole disc in the **Compile
disc** dialog. Italic and bold text are kept, and a line can be placed at the top of the picture.

Some subtitles cannot go on the disc yet: picture subtitles from DVDs or TV recordings, and Blu-ray
subtitles made for another picture size. The table marks them **Not burned**.

## Good to know

* **Picture size**: every title is in full HD, 1920 × 1080. A smaller video is enlarged, a larger one
  (4K) reduced, and a video that is not in the 16:9 shape gets black bars, without being distorted.
* **Frame rate**: a BDStyler disc plays at 23.976 frames per second, the rate of cinema. Videos filmed
  at 25, 30, 50 or 60 frames per second (most phones and cameras) are converted: frames are repeated or
  left out, which can make some movements slightly jerky. The checks of the **Compile disc** dialog say
  so for each title. The [advanced guide](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc)
  explains how to make a disc at 25 or 29.97 frames per second.
* **Interlaced videos** (old camcorders, TV recordings) are converted without removing the interlacing:
  thin horizontal stripes may show on movement. Deinterlace them first in a video editor.
* **Quality**: the conversion keeps the quality of the video as well as possible; it cannot add any.

Next: [Menus](06-menus.md).
