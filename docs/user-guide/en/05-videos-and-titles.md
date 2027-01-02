# 5. Videos and titles

Each video of the disc is a **title**. This chapter shows how to add them, and how to set what the
viewer will find in each one: chapters, soundtracks and subtitles. A title can also be a
[slideshow of photos](#photo-slideshows-experimental).

## Adding videos

* Click **Add videos** in the toolbar (or the button of the **Titles & videos** heading, on the left), then
  choose one or several files.
* Or drag the files from your file manager and drop them on the window.

BDStyler accepts the usual video files: `.mkv`, `.mp4`, `.mov`, `.avi`, `.m2ts`, `.mts`, `.ts`, `.m4v`,
`.wmv`, and any other file that ffmpeg reads (choose **All files** in the file dialog).

If the project was made from a template, the videos first fill its **slots** (the titles that wait for a
video), in the natural order of their file names: `Episode 2` comes before `Episode 10`. Name your files
in the order you want, or fill the slots one by one. The videos left over become new titles, at the end
of the list.

### Filling or replacing one video

* Double-click a slot in the left pane, or select it and click **Choose the video…** on the **Title** tab
  on the right (or right-click the slot).
* For a title that already has a video, the button reads **Replace the video…**. The title keeps its name,
  what follows it and the buttons that lead to it.

### Adding an empty slot

For a [template of your own](06-menus.md#saving-your-menus-as-a-template) with more titles than you have
videos, add **empty slots** yourself: click **Add an empty slot**, the button with the dashed square in the
**Titles & videos** heading (or right-click that heading and choose it). A title appears at the end of the
list, named after its place (**Video 3** for the third one) and marked **(to choose)**. Rename it on the
**Title** tab, then give it a button on your menu that plays it ([Buttons](07-buttons.md)): no button leads to
it before you do. The videos you add afterwards fill the free slots first.

### The names of the videos

A text, or a button, can **show the name of a video**: renaming the title rewrites it at once. The heading
"Movie title" and the video buttons of BDStyler's templates do. For another text or button, choose the video
at **Video name** in the **Properties** tab. Writing another text by hand detaches the video; **Ctrl+Z**
attaches it again.

The names can come from a **list**: a plain text file (not RTF), one name per line, in the order of the
videos; an empty line keeps the name of that video.

* **New project**: on the **New** page, check **Name the videos from a list** and choose the file. BDStyler
  remembers it: change what it holds before creating the next disc.
* **Open project**: click the list button at the top of **Titles & videos** (or right-click that heading and
  choose **Name the videos from a list…**). The buttons that bore the old name of a video follow it too,
  except those of a pop-up menu that you changed by hand. **Ctrl+Z** undoes it all.
* On the command line: [`bdstyler-cli new --names`](../../advanced-guide/07-command-line.md#new-a-project-from-a-template-and-videos).

### Removing what you do not need

* **Remove the empty slots**, a button of the **Titles & videos** heading that shows while some are empty,
  takes out every title still without a video, and the buttons that led to them, as well as a page of videos
  that has none left (unless a menu or a video could no longer be reached without it); a button that showed
  such a page and also chooses a sound or subtitle track stays, and shows the main menu. What came after them
  is joined up: a title that went on to an empty slot goes on to the next video that stays, or back to the
  menu, and a [row of titles](07-buttons.md#playing-titles-in-a-row) loses the empty slots. In a series of six
  episodes where you filled four, **Play all** then plays those four.
* **Delete**, in the menu of a right-click on a title (or the **Del** key), removes that title. Buttons that
  led to it are left without a destination: their action reads **Play a title (not found)** in the
  **Properties** tab, and they would do nothing on the disc. Give them another action, or delete them too.
  A row of titles simply loses it. If the title started the disc ([below](#playback)), the disc starts on the
  main menu again.

## Photo slideshows (experimental)

A title can also be a **slideshow**: your photos, one after the other, with music if you like. New in 2.11.0,
**experimental: never tried on a set-top player**.

### Making a slideshow

* Right-click the **Titles & videos** heading, on the left (or an empty space of its list), choose
  **Add a slideshow…**, then choose the photos. The command is also in the command search (**Alt+Q**, **⌥Q** on
  a Mac) and in the **Titles** menu of a Mac; the toolbar has no button for it.
* The title is added at the end of the list, under the name **Slideshow**. The photos are sorted by their file
  names, `IMG_2` before `IMG_10`.
* A slot of a template, a title still without a video, can hold a slideshow instead: **Choose photos…**, on its
  **Title** tab or in its right-click menu. It keeps its name, what happens at its end and the buttons that lead
  to it.

BDStyler accepts JPEG, PNG, WebP, BMP, TIFF and GIF pictures (of an animated GIF or PNG, the first picture
only; no animated WebP, no HEIC). A photo taken with the camera upright is turned the right way up. A slideshow
holds 999 photos at most.

### Its photos, times and music

Select the title: the **Title** tab lists its photos in **Photos**, with a thumbnail and the time of each one.

* **Add…** and **Remove** add and take away photos; the **Move up** and **Move down** arrows, or dragging a
  row, change their order. Picture files dragged from your file manager go where you drop them. The keys
  **Delete** (remove), **Ctrl+Up** and **Ctrl+Down** (move, **⌘** on a Mac) and **Ctrl+A** (select all) work in
  the list.
* **Duration**: how long each selected photo is shown, 5 seconds at first, its fades included. **Apply to all
  photos** gives that time to all of them.
* **Transition**: **Cross-fade** from one photo to the next (the default), over the **Fade duration** (1 second
  at first, from 0.2 to 5), or **Hard cut**. A photo stays at least 1 second and at least twice the fade:
  BDStyler lengthens shorter ones, and says so.
* **Scaling**: **Fit inside** (the default: the whole photo, with black bands around it if it has another
  shape), **Fill (crop)** or **Stretch**.
* **Music**: **Choose…** picks a sound file, which repeats until the end of the slideshow and then fades out;
  **Remove** takes it off. Without music, the slideshow is silent.

Each change is one step for **Ctrl+Z**. A photo that is missing or cannot be read says so in its row.

**Replace with a video…**, on the **Title** tab under **File**, turns the title back into a video: after a
question, it removes the photos, their times and the music (**Ctrl+Z** brings them back). A slideshow needs no
analysis, and has no video, deinterlacing or audio track settings. Subtitle files and the pop-up menu work as
with a video.

### On the disc

* **Each photo is a chapter** (**Photo 1**, **Photo 2**…), so that the **Next** and **Previous** keys of the
  remote go from photo to photo. You can rename these chapters, but not add, move or delete them.
* When you compile, BDStyler first makes the video of the slideshow, then encodes it like any video. This takes
  some extra room in the folder of the disc while it works ([Making the disc](09-making-the-disc.md#compiling)).
* The checks warn that the slideshow is experimental, and stop the compilation if a photo or the music is
  missing (open the project again to look for missing files in a folder). A photo or music that cannot be
  read stops the compilation when BDStyler reaches it, with a message that says which.
* The **Android** application shows a slideshow made on a computer and compiles it, but cannot make one or
  change its photos ([on Android](12-android.md)). A [template](06-menus.md#saving-your-menus-as-a-template)
  made from the project keeps an empty video slot in its place.

## The analysis of a video

When a video is added, BDStyler reads it with ffprobe: its length, picture, soundtracks, subtitles and
chapters. The result shows as a colored dot before the title, in the left pane, and in words next to
**Analysis** on the **Title** tab:

* **○ video to choose** (gray dot; amber for the slot to fill next): a slot of a template, still without a
  video.
* **✓ compliant** (green dot): the picture and the sound already follow the Blu-ray rules.
* **↻ needs conversion** (amber dot): the video will be converted when the disc is made. This is normal for
  almost every video: phones, cameras and the internet use other formats than Blu-ray.
* **⚠ forced copy** (amber dot): the video is copied without re-encoding although it fails the checks of a
  copy: you ticked **Force the copy** in the **Title** tab.
* **✗ no video track** (red dot): the file holds no picture, a sound file for example.
* **✗ forced copy impossible** (red dot): the disc cannot take that video as it is, so the compilation would
  stop.
* **? not analyzed** (gray dot): ffprobe could not read the file, or ffmpeg was not found. The title is
  added all the same, and the status bar says what went wrong. Without ffprobe (ffmpeg not installed, or
  its folder not set), a box says so and offers to open the **Preferences**.

The dot is round for ✓ and ○ and has a shape of its own for the others, so that the color is not the only
sign: a diamond for ↻, a square for ⚠, a triangle for ✗ and a short bar for ?. A title marked ↻, ⚠ or ✗
also says it in words after its name, when the pane is wide enough, and the tooltip of every title does.
Point at the title to read the detail, or click **Report…** on the **Title** tab (**Analysis report…** in the
right-click menu of the title) for the full report of each track. For a video that is not at the frame rate
of the disc, the report also says what is done to its frames (**Frame rate: …**, right under the line of the
video), and for a video made of half-pictures whether it will be deinterlaced (**Deinterlacing: …**).
**Analyze again** reads the file once more, after you replaced it or fixed ffmpeg.

## The Title tab

Select a title in the left pane: the **Title** tab of the Properties pane, on the right, shows everything
about it, in sections that you can fold. Every change can be undone with **Ctrl+Z**.

![The Title tab: the name, the file and its analysis, whether the title starts the disc and what happens at its end, the chapters, and the audio and subtitle tracks](../../images/title-panel.png)

### Name, file and analysis

* **Name**: the name of the title in BDStyler (in the left pane, in the actions of the buttons). The
  viewer only sees it in the texts that [show it](#the-names-of-the-videos).
* **File**: the video, with **Choose the video…** (or **Replace the video…**).
* **Analysis**: the result of the analysis, with **Analyze again** and **Report…**.

### Playback

* **Play when the disc starts**: the disc begins with this title, before any menu: an intro that the menu
  follows, or the film itself. When the title ends, the player goes where **At the end** says (the main
  menu, by default), and the **Top Menu** key still shows the main menu. One title at a time starts the
  disc: ticking this box on another title takes the start from this one, and unticking it makes the disc
  start on the main menu again. The command is also in the right-click menu of the title, and the left
  pane says **starts the disc** on the title that has it. BDStyler locks no key of the remote during that
  title, so, depending on the player, the viewer may be able to skip it. **A disc that starts with a title has not been tried on a player
  yet**; the simulation does not play it either, as it starts from the menu that is open.
* **At the end**: what the player does when the title ends:
  * **Back to main menu** (the usual choice);
  * **Menu "…"**: another menu, such as the chapters menu or the extras menu;
  * **Play "…"**: another title, to chain episodes or the parts of a wedding (a button can also play several
    [titles in a row](07-buttons.md#playing-titles-in-a-row), without changing what each title does at its end
    when it is played alone);
  * **Stop playback**.
* **Video**: how the picture is handled.
  * **Automatic (convert if needed)**: the video is converted to the Blu-ray format. Keep this.
  * **Always re-encode**: today the same as **Automatic**: the picture is always converted.
  * **Copy without re-encoding (experimental)**: a video that is already in the Blu-ray format of the disc
    is copied as it is, without any loss and much faster. BDStyler checks it picture by picture; if it
    does not fit, it is converted after all, with a warning that says why. Since BDStyler 1.3.0, the formats
    that can be copied are H.264 videos that are:
    * **1920 × 1080, progressive, at 23.976** frames per second;
    * **1440 × 1080, progressive, at 23.976**, with pixels flagged 4:3 (the picture is shown at 16:9: this
      is how some camcorders record);
    * **1920 × 1080, interlaced, at 25 or 29.97** frames per second, on a disc at the same rate (a
      real interlaced video: its half-pictures are kept as the file has them);
    * on a **720p disc** ([below](#good-to-know)), **1280 × 720, progressive**, at the rate of the disc
      (23.976, 50 or 59.94).

    A video of another size, of another rate than the disc's, or of another format than the disc's (a 720p
    video on a 1080 disc, or the reverse) is converted; so is a video at 24 frames per second, a rate that
    the library that writes the disc cannot declare. A video coded in separate half-pictures (field
    pictures, a coding that some cameras and television recordings use) is not recognized as copyable
    either. Whole pictures flagged interlaced (some cameras and television files, and what BDStyler itself
    writes at 25 and 29.97) are: at 1920 × 1080 and 25 or 29.97, BDStyler reads how they are coded and
    copies the video as an interlaced one (a title added with an earlier version needs **Analyze again**). A
    file from a camera or from television may not follow every rule of the copy: the checks of a title say
    which one it misses. **Every format is experimental**: a copied 1080p video at 23.976 has been played by
    two set-top players, and **no other copied format has been tried on any player yet**: try such a disc on
    yours. For a [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental), a video whose average
    rate, or the peak rate that it announces, is above 16 Mbit/s does not fit either.

    A video that fails the checks can be copied all the same: tick **Force the copy (at your own risk)**,
    under the **Video** setting (the box is available while the title is set to **Copy without
    re-encoding**). Only what the disc declares still counts: H.264, the size, the scan type and the frame
    rate of one of the formats above (with two exceptions, outside the standard, described below). The title
    then reads **⚠ forced copy** next to **Analysis**, and in the **Titles & videos** list it has an amber
    dot and the same words after its name. If the disc cannot take the video as it is (a 720p video on a
    1080 disc, for example) or if the title asks for it to be converted (**Always deinterlace**), the title
    reads **✗ forced copy impossible** in the same places, with a red dot, and the tooltip of the list says
    why; the compilation stops at the start, saying why and what to do (when the video is the format of
    another disc than yours, the message names the disc to choose in the compile window: a 1280 × 720 video
    at 50 pictures a second wants a 720p disc at 50): no video is encoded in place of the copy. The same
    goes when the examination of the copied clip finds that it cannot be used (chapters on the same key
    picture, a first picture that cannot be made an IDR one). Without the box, a video that this examination
    refuses is encoded; the report of the compilation says so, and says when ticking the box would have kept
    the copy. **No forced copy has been tried on a player.**

    **1080p at 25 or 29.97 pictures a second (experimental, outside the Blu-ray standard).** Many cameras,
    phones and editing programs write 1920 × 1080 H.264 in progressive pictures at 25 or 29.97. Blu-ray has
    these rates in 1080i only, so such a video is normally converted. With **Force the copy** it goes as it
    is onto a **1080** disc at the same frame rate instead (a Blu-ray disc or a DVD): choose that rate in
    the compile window. Only the files of that title declare the video 1080p; the menus and the other titles
    keep the disc's 1080i. A video that its file says to turn is refused. The checks of the compilation warn
    about it. **No player has been tried with such a disc, and yours may refuse to play it**: try one on a
    rewritable disc before you burn several.

    **1080p at 50 or 59.94 pictures a second (experimental, outside the Blu-ray standard).** Many cameras
    record 1920 × 1080 progressive H.264 at 50 or 59.94 pictures a second (often as `.MTS` files). Blu-ray has
    no 1080p at these rates, so such a video is normally converted. With **Force the copy** it goes as it is
    onto a **1080** Blu-ray disc (not a DVD) instead, whatever the frame rate of the disc. The video must be H.264 (Main or High
    profile, 8-bit 4:2:0, level 4.2 at most), 1920 × 1080, progressive, at a constant 50 or 59.94 pictures a
    second (exactly 60 is not possible). It must also take no more than 40 Mbit/s of video on average (the
    files of some cameras take 50 and more) and must not be a video that its file says to turn, as one filmed
    with a phone held upright is: a copy cannot turn the pictures. In both cases the compilation stops: leave
    the box unticked and such a video is converted. Only the files of that title declare it; the menus and the other
    titles keep the format and the frame rate of the disc. The checks of the compilation warn about it, and
    the report of the title says that it is outside the standard. **No player has been tried with such a disc, and yours may refuse to
    play it**: try one on a rewritable disc (BD-RE) before you burn several. A 720p disc does not take it.

    A video that starts on an I picture that is not an IDR picture (a film cut in the middle of a group of
    pictures, as a tool that cuts without encoding leaves it) cannot start a disc as it is. A forced copy
    makes that first picture an IDR picture, without encoding anything again: the numbers of the pictures
    are rewritten from the first one up to the next IDR picture, which for most of these films (cut from
    an x264 encoding with open GOPs) means the whole video; the few pictures that lead the first one on
    the screen, up to 16, are dropped; the pictures that stay are the very pictures of the source. Nothing
    is decoded or encoded, but the video is read and written once more: expect about a minute for every 3
    or 4 GB of video when the whole video is rewritten (several minutes for a feature film), much less
    when another IDR picture comes soon after the start, and about ten seconds more for the check
    (decoding up to 15 seconds of the result). While it runs, the step needs room in the work folder for
    one more copy of the video. A note says how many pictures were dropped and how far the numbers were
    rewritten. When it cannot be done (most CAVLC videos, which x264 writes with cabac=0, pictures coded
    in fields, or a first picture that lacks its parameter sets and cannot get them from a second copy of
    the video), the compilation stops and says why. Without the box, such a video is encoded, as before.
    **This has not been tried on a player either.**
* **Deinterlacing**: what is done with a video that is filmed in half-pictures (old camcorders, television
  recordings, DVDs) when it is converted.
  * **Automatic (from the analysis)**: the video is deinterlaced if the analysis says that it is
    interlaced, and left as it is otherwise. Keep this. A film that was telecined (24 pictures a second
    spread over 29.97) is not recognized. A video made of whole pictures that was recorded as if it were
    interlaced (some camcorders and television files do this, "PsF") is deinterlaced too, for nothing:
    choose **Do not deinterlace** for it.
  * **Do not deinterlace**: the video is converted as it is; an interlaced one keeps thin horizontal
    stripes on movement.
  * **Always deinterlace**: for a file that the analysis calls progressive but whose pictures show those
    stripes. On a truly progressive video, the picture loses a little vertical sharpness.
  * **Native 1080i (experimental)**: the video is written as real 1080i, made of half-pictures (fields).
    **Played in part on one player** (at 25 pictures a second, with the half-pictures of an interlaced video kept: the
    disc started and the movie played, nothing else was checked), and **not tried on a player yet** at 29.97 or for
    half-pictures made from a progressive video, so use it for a trial disc, not for a disc you depend on. It works only
    on a **1080** disc at **25 or 29.97 frames per second** (a new project is a 1080 disc at 23.976:
    change it with **Frame rate** in the **Compile disc** dialog, see
    [Making the disc](09-making-the-disc.md#encoding)), and in one of two cases. An **interlaced** video
    that is already 1920 × 1080, in the usual 4:2:0 colors, at the same rate as the disc (1080i at 25 on
    a 25 disc, at 29.97 on a 29.97 disc) has its half-pictures kept instead of being deinterlaced. A
    **progressive** video at twice the rate of the disc (50 pictures a second on a 25 disc, 59.94 or 60
    on a 29.97 disc) has each of its pictures turned into one half-picture, so that all of its motion is
    kept; without this choice, half of its pictures would be dropped. Otherwise BDStyler does as in
    **Automatic** and the checks tell you why (so does a 720p disc, which has no half-pictures at all).
    With **Copy without re-encoding**, an interlaced video that the copy accepts (above) is copied with its
    half-pictures, which is what this choice asks for; a progressive video that would have to be woven
    into half-pictures cannot be copied, and is converted.
    The [advanced guide](../../advanced-guide/02-video-and-audio.md#real-1080i-native-fields-experimental)
    has the details.

  The picture shown above the chapters is deinterlaced, or not, as an encoding of the title would do it.
  A video copied without re-encoding goes through no filter, so it is not deinterlaced and an interlaced
  one keeps its half-pictures, whatever the picture above the chapters shows. With **Always deinterlace**,
  BDStyler converts the video instead of copying it, and says so (a title whose copy is forced stops the
  compilation instead).

### Pop-up menu

A **pop-up menu** opens over the film while it plays: the viewer presses the **Pop-up** key of the remote,
changes the language, the subtitles or the chapter, and the film goes on behind the menu all the while. It
saves a trip back to the main menu. Each title has its own; during a title without one, the key does nothing.

> [!WARNING]
> **Pop-up menus are experimental: they have been tried on very few players.** Software reads the discs back
> and finds in them the menu that BDStyler means, which does not tell what a set-top player makes of it. Try
> such a disc on yours, on a [rewritable disc](10-burning.md#which-disc-to-buy) if you can, before you burn
> several.

* **Create the pop-up menu** makes a ready-made one and opens it in the editor. It is a dark bar at the bottom
  of the picture, which holds:
  * a row for the **sound**, if the title has more than one audio track on the disc: a button per track,
    named by its language;
  * a row for the **subtitles**, if the title has any on the disc: “None”, then a button per track;
  * a row for the **chapters**, if the title has more than one: a button per chapter, by its number (the first
    60 at most);
  * a row for the **videos**, if the disc has other ones: a button per video, by its name (a long one is cut);
  * **Main menu**, if the disc has a menu, **From the start**, which plays the title again from its
    beginning, and **Close**.

  When there is not room for them all, the last chapters or videos have no button.
* **Edit the pop-up menu**, which takes the place of the first button, opens the menu of the title in the
  editor. It is changed like the others: [Menus](06-menus.md#the-pop-up-menu-of-a-title) says what is
  different in it, and [Buttons](07-buttons.md#in-the-pop-up-menu-of-a-title) what its buttons do.
* **Make the pop-up menu again** puts a new ready-made one in its place. You seldom need it: as long as you
  have changed nothing in the menu but its colors, and the outline and shadow of its labels, it follows the
  title by itself (its tracks, its chapters, its video, and the other videos of the disc: added, removed or
  renamed). A menu that you changed otherwise stays as you left it: making it again brings it up to date,
  and what you changed in it is lost (**Ctrl+Z** brings it back).
* **Remove the pop-up menu** takes it away from the title, once you have confirmed.

The right-click menu of a title, in the left pane, also creates, edits and removes its pop-up menu, and the
line of a title that has one says **pop-up menu**.

Many remotes have a single key for both menus (**TOP MENU / POP-UP MENU**). During a title that has a pop-up
menu, that key opens it and does not go to the main menu: this is why the ready-made one has a **Main menu**
button. If you draw your own, keep such a button.

A pop-up menu has the size of the pictures of the disc. A video that is **copied** in another size
(1440 × 1080: see **Video**, above) keeps its own, and a player may then not show the menu; the checks say
so. Set **Video** back to **Automatic** for that title.

### Chapters

The list of chapters, each with its start time and an optional name. Times are written
`hours:minutes:seconds.milliseconds`, such as `00:05:30.000` for five and a half minutes.

* Click a time or a name to change it.
* Type a time in the field below the list and click **Add**; with the field empty, **Add** places a
  chapter after the last one.
* **Delete**, the button with the bin, removes the selected chapter.
* The arrow keys move from cell to cell, here as in the tables of tracks below, and **Tab** leaves the
  table (while you type in a cell, **Tab** goes to the next one).

To make the chapters in one go, unfold **Create automatically**, under that field:

* **Create chapters** replaces all the chapters with one every N minutes (choose N in **Every**).
* **Use the file's chapters** puts back the chapters that the video file holds, if it has any.
* **Import a chapter file…** replaces all the chapters with those of a file made elsewhere
  ([below](#chapter-files)).
* **Detect** looks in the video itself for black pictures, silences or scene changes and replaces all the
  chapters with the ones it finds
  ([below](#detecting-chapters-from-the-picture-and-the-sound)).

Two chapters cannot start at the same time, nor after the end of the video: BDStyler refuses and says
why. Start the first chapter at `00:00:00.000`, the beginning of the video, as players expect.

Under the list, **Generate the chapter menu…** (since 2.2.0) makes the pages of a menu with one button for each
chapter, with **Previous**, **Next** and **Back** buttons between the pages, so that you do not have to place the
buttons one by one when a title has many chapters. It asks how many columns and rows a page has (3 by 2 to start from,
at most 5 by 4), which menu **Back** leads to (or none: see just below), and, as an experiment, whether each button
shows a picture of the video (since 2.8.0, with the name of the chapter
[apart from the picture](07-buttons.md#text-apart-from-the-picture) if you wish); the pages are added after your last
menu, in one undo step, with the look of your main menu (a [video behind it](06-menus.md#a-video-behind-a-menu)
included). **With a Back button, nothing leads to them yet**: add a **Go to a menu** button toward the first page,
in the menu where you want it ([Buttons](07-buttons.md)). The button needs a video with at least two chapters;
pages with a **Back** button also need a project that has a menu. When you change the chapters afterwards, the
same button reads **Update the chapter menu**: it adds or takes away the buttons and the pages that the chapters
need, and leaves alone what you changed in the pages. The checks before the compilation warn when the pages are
out of date, and the same command is in the right-click menu of the title, in the command search and, on a Mac,
in the **Titles** menu of the menu bar. These pages have not been tried on a player yet
([Menus](06-menus.md#managing-the-menus) tells what they are, and what to do with them).

**Chapter pages as the disc's menu.** On a computer, the list **Back button leads to** also offers
**None: the pages are the disc's menu** (already chosen when your main menu is a page of a chapter menu). Choose it
when the disc needs no other menu: the pages then have no **Back**, the first one becomes the main menu, and there is
no button to place. Do the same for other titles and their pages join one series, in the order of the titles:
**Next** on the last page of a title goes to the first page of the next one, and **Previous** comes back. A title
with few chapters makes a single page; it has **Previous** or **Next** only when other titles are in the series.
An empty main menu, like that of a new project, is removed; one with something on it stays, but nothing leads
to it any more. A title that already has chapter pages offers **Update the chapter menu** instead, which keeps
their **Back**: delete those pages, generate them again as above, and only then delete your old main menu, whose
look the new pages copy. If a title's **At the end**, or a button of a menu you kept, led to one of the menus you
deleted, choose its target again: the checks of **Compile disc** name it.

#### Chapter files

A video that has no chapter of its own (most `.ts` files, for one) can take the chapters of a file that some
other program wrote, without being remuxed. BDStyler reads these forms, whatever the name of the file:

* the plain text of OGM, mkvmerge and mkvextract (`CHAPTER01=00:05:30.000`, then `CHAPTER01NAME=…`);
* the XML chapters of Matroska (MKVToolNix);
* the metadata text of ffmpeg (`;FFMETADATA1`, then `[CHAPTER]`);
* one time a line, `HH:MM:SS.mmm` or `M:SS`, with a name after it or not;
* one **frame number** a line, counted from 0, with a name after it or not: it is turned into a time at the
  frame rate of the video, so the video needs a constant one.

The chapters of the file replace those of the title, in one step for **Ctrl+Z**. A time after the end of the
video is left out, and so is a second chapter at the same instant; the message says how many. A file that
cannot be used changes nothing, and the message says why, with the line number when a line of a list, of an
OGM text or of ffmpeg's metadata is not understood, or a line of XML is malformed. On the command line,
`bdstyler-cli new` takes `--chapters VIDEO=FILE`.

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

#### Detecting chapters from the picture and the sound

**Detect** looks for the places where a sequence ends, in the video itself, instead of cutting it into
equal parts: the black picture of a fade, the silence between two programs, the cut from one scene to
another. It suits a television recording, where the advertising breaks are a few black pictures and a
moment of silence, and a film that is cut into sequences by fades. It is under **Create automatically**,
below **Use the file's chapters**, with three settings:

* **Method**
  * **Black frames**: a chapter where a black picture ends. The fades between sequences and, often, the
    breaks of a recording.
  * **Silences**: a chapter where a silence ends. It listens to the first soundtrack of the title that
    goes on the disc (ticked in **Audio tracks**), the one a player plays by default.
  * **Black and silence**: a chapter only where a black picture and a silence happen together, at the
    moment the first of them stops. It finds the fewest places, and those where a break is the most
    likely: a break in a recording is usually both black and silent. One that is only black, or only
    silent, is missed.
  * **Scene changes**: a chapter at each cut of the picture. A film has a great many of them, so this is
    the noisiest method: the chapters are arbitrary cuts, not sequences, and the minimum gap does the
    sorting.
* **Minimum gap**: from 0.5 to 240 minutes, 2 minutes at first. Of several places closer together than
  this, BDStyler keeps the first one. The last chapter is never shorter than the gap either: a 10-minute
  video with a 2-minute gap gets no chapter after minute 8. A detection never makes more than 999
  chapters: past that, BDStyler raises the gap.
* **Sensitivity**: **Low**, **Normal** or **High**. The higher it is, the shorter a black picture or a
  silence may be and still count, and the less dark or quiet it needs to be. **Normal** is the setting
  that BDStyler was checked with.

Click **Detect**. A window shows the progress while BDStyler reads the whole video, and **Cancel** stops
it: nothing changes. It takes time. For two hours of 1080p video, expect about 6 to 7 minutes, an
extrapolation from a measurement on two minutes of H.264 on four processor cores; a slower computer, a
4K video or HEVC take longer. A search for silences only reads the sound, which is much quicker.

When it finishes, the new list **replaces** the old one in one step. The first chapter is at
`00:00:00.000`, and the chapters are named "Chapter 1", "Chapter 2"… A chapter goes where the black
picture or the silence **ends**, since the sequence starts when it stops. The message under the table
gives the count, for instance "3 chapters detected." (the first one included). **Ctrl+Z** brings the
previous list back, with the names you had typed, which the new list does not keep. Then work on it as on
any list: **Move here** puts a chapter on the right picture, **Delete** removes one, and the names can be
changed.

* If a button of a menu leads to a chapter that the new list does not have, the message adds "buttons lead
  to chapter 12, the video only has 3". The checks then stop the compilation until the title has enough
  chapters or the button leads elsewhere.
* If nothing is found, the message says "No break found: the chapters are unchanged. Try another method, a
  higher sensitivity or a shorter gap."
* **Detect** needs a video that has been analyzed and is still where the project says. Otherwise the
  button is grayed out and its tooltip says why (a slot still waiting for its video, a video not analyzed,
  a file with no video); if the file has gone since, the message under the table says so when you click.
* **Silences** and **Black and silence** need an audio track in the file.
* A video that **changes in the middle**, in the size of its picture or in the layout of its sound (two
  recordings joined, a film in 5.1 and its commercials in stereo), is read to the end: what is found before
  and after the change is kept, and a black picture or a silence that goes across it counts once (so do
  two that are less than a second apart). Two things are missed: a cut of the picture at the very instant the size changes, and a black picture or a
  silence that the change cuts into two parts that are both shorter than the least duration of the
  sensitivity ([advanced guide](../../advanced-guide/02-video-and-audio.md#when-the-picture-or-the-sound-changes-in-the-middle)).
* It runs ffmpeg, so ffmpeg must be installed ([Installing ffmpeg](02-installing.md#installing-ffmpeg)).
  A build of ffmpeg that lacks the filter of a method says which one in the message ("This “ffmpeg”
  cannot do that detection: it lacks the filter “scdet”.").
* A failure is shown in red under the table. When it quotes a long path of a file, the message wraps
  inside the tab, and pointing at it shows the whole text.

The settings were checked on test videos made for the purpose, not on a collection of real recordings. A
black picture or a silence of a fraction of a second is missed at **Normal** and may need **High**; a
recording with black bars around the picture, or with noise, may need another level. **Low** and **High**
are starting points. The picture above the list shows each chapter, so look at them before going on. The
[advanced guide](../../advanced-guide/02-video-and-audio.md#detecting-chapters-in-the-picture-and-the-sound)
gives the values behind each level.

For a video **copied without re-encoding**, each chapter moves onto the nearest key picture, as for
chapters typed in. Detected chapters are at least 30 seconds apart (the smallest **Minimum gap**) and a
video that can be copied has a key picture at least every second, so in practice they do not land on the
same one. Chapters that you type, or add with **Add here**, can be closer than that: if two of them land
on the same key picture, BDStyler encodes the video instead of copying it.

### Audio tracks

A video can carry several soundtracks: languages, a commentary, an audio description. The table lists
them all:

* **The box** at the start of a row: untick it to leave the track off the disc. At least one track stays.
* **Track** and **Language**: the language is a three-letter code: `eng` (English), `fre` (French),
  `ger` (German), `spa` (Spanish), `ita` (Italian), `und` (undetermined)… Players show it in their audio
  menu. Correct it if the file says `und`.
* **Disc**: the number the track will have on the disc, and what becomes of it: **copied** as it is
  (a Dolby Digital track that follows the rules), or **encoded** as Dolby Digital (AC-3), in 5.1 or in
  stereo.
* The arrows move a track up or down: the first track is the one the player plays by default, and the
  numbers are those that the buttons "Choose audio track 2" use. A button can also choose a sound by its
  [language](07-buttons.md#choosing-by-language): each title then plays its first track in that language.
* **Sound of the selected track**, under the table: what the disc does with the sound of the track you
  selected (see below).

A video without sound gets a silent track: every Blu-ray title must have one. A disc holds 32 audio
tracks per title at most: the checked tracks after the thirty-second are left out.

#### The sound of a track: converted, or the original

By default BDStyler does what it has always done: a Dolby Digital (AC-3) track that follows the rules is
copied as it is, and every other sound (DTS, TrueHD, FLAC, AAC…) is **converted to AC-3**, in 5.1 from
six channels and in stereo below. The setting **AC-3 bit rate** of the
[Compile disc dialog](09-making-the-disc.md#encoding) sets how much room that conversion
takes. Nothing changes on a disc you already made.

The list **Sound of the selected track** has two entries:

* **Converted to AC-3 if needed** (the default): what is described above.
* **Original sound (experimental)**: BDStyler keeps the sound as the file has it, when the Blu-ray format
  allows it:
  * a **DTS** track (DTS, DTS-ES, DTS-HD High Resolution, DTS-HD Master Audio) is **copied** as it is;
  * a **TrueHD** track (Dolby Atmos included) is **copied** as it is, with an **AC-3 core** that BDStyler
    makes from it and adds to it: the players and amplifiers that do not read TrueHD play that core;
  * another **lossless** track (FLAC, ALAC, PCM) is written as **LPCM**, the uncompressed sound of
    Blu-ray, with the channels, the sampling rate and the depth (16 or 24 bits) of the file;
  * a Dolby Digital track stays copied, as it is by default.

  A sound that the Blu-ray format cannot carry as it is (mono, 44.1 kHz, E-AC-3, AAC, a 7.1 LPCM track at
  24 bits, a DTS Express or DTS 96/24 track…) is converted to AC-3 anyway. The reason is written in orange
  under the list, and in the tip of the track's **Disc** cell. On a
  [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental) (AVCHD, since 2.6.0), a DTS track is
  converted to AC-3 too, and a lossless track is written as LPCM at 48 kHz at most.

**This choice is experimental.** Only one Blu-ray player has played a disc made with it (a Panasonic
DP-UB150, with a DTS 5.1 and an LPCM 5.1 track, its sound going to a television), and DTS-HD Master Audio
could not even be tried where BDStyler is built; the copy of a TrueHD was tried on no player. Make a
**rewritable disc** or a folder first,
and play it on your own player before you burn a disc you want to keep. Three things to know:

* **These tracks take a lot of room.** A DTS track takes 1.5 Mbit/s, a 5.1 LPCM track at 24 bits and 48 kHz
  about 7 Mbit/s, a DTS-HD Master Audio track up to 24.5 Mbit/s, and a TrueHD track, with its core, up to about
  20.5 Mbit/s. What a sound takes, the picture does not have: the movie is encoded at a lower rate, and BDStyler
  warns you when the picture falls under the floor for a good result. The room of a DTS-HD Master Audio or TrueHD
  track is estimated from above, so the size gauge can say **does not fit** for a disc that would.
* **A copied sound is not completed with silence.** An encoded sound is cut or completed to the length of
  the movie; a copy is not touched. If the sound is shorter than the picture, it stops before the end.
* The **Disc** column says it in a few words, because the pane is narrow: *1 · DTS-HD MA* for a DTS
  copy, *3 · LPCM 5.1* for a lossless sound written as LPCM. What the cell leaves out (the arrangement of a
  DTS track, the depth and the rate of an LPCM track) is in its **tip**: point at the cell.

The choice is made track by track, and **Undo** takes it back like any other change. It is remembered in
the project, and **Analyze again** keeps it as long as the tracks of the title are still in the file.

#### The volume of the disc

Since 1.3.0, the [Compile disc dialog](09-making-the-disc.md#encoding) has a box, **Normalize the volume
(EBU R128, -23 LUFS)**, off by default. Ticked, every sound that BDStyler **encodes** (the converted
tracks of your movies and the music of the menus) is brought to the same level, -23 LUFS, the level that
EBU R128 recommends for a program. **LUFS** is a unit of loudness: how loud a sound seems, which a peak
meter does not say. What the box does to the table of tracks:

* A track that is **converted** to AC-3 is normalized like the music of the menus: nothing changes for it
  in the table.
* A Dolby Digital (AC-3) track that follows the rules would be **copied** as it is, and a copy cannot be
  adjusted: with the box ticked it is **encoded again**, and its **Disc** cell says the sound it becomes
  ("AC-3 5.1") where it said "copied". The tip of the cell says why, and the checks name the track, the rate
  it is encoded at and the small loss of quality.
* A sound that is **kept as it is** (the original sound of a track, experimental: a DTS or TrueHD track, or a lossless
  one written as LPCM; a Dolby Digital track you chose to keep) is **never touched**: it stays at the level
  of its file, so the disc is not uniform for it. The tip of its cell and the checks say so.

What BDStyler can only know once it has measured a sound (too quiet or with peaks too sharp to reach the
level, or silent and impossible to measure) is told **during the compilation**, among the warnings in its
log, not in the checks before it; a sound that cannot be measured gets no gain, and an AC-3 track that the box
encodes again stays encoded again.

The level was verified by software measurement, within about 1 LU, and has **not been tried on a player
yet**. [Details](../../advanced-guide/02-video-and-audio.md#loudness-normalization).

### Subtitles

The table lists the subtitles that the video holds, and the subtitle files that you add.

* **Add…** adds subtitle files: SRT, ASS, SSA (SubStation Alpha) and WebVTT files, known by the end of
  their name (`.srt`, `.ass`, `.ssa`, `.vtt`, in capitals as well). Their language is guessed from the name:
  `film.fr.srt` is French, `film.en.vtt` English. Check it in the **Language** column. From an ASS or SSA
  file BDStyler keeps the text, the italic, bold and underline, and whether a line is at the top, in the
  middle or at the bottom; the colors, fonts and positions of the file are not drawn, and the compilation
  says so, unless you tick **Keep styles (experimental)** for the track (see below). The layers of the file
  are not drawn, except for one case: a line that a line of a higher layer repeats (same text and times, the
  copy that gives a text its shadow) is shown once. A WebVTT file keeps its
  text, italic, bold and underline too, and every line is at the bottom: its `line`, `position` and `align`
  settings are not read.
* **Remove** takes out the selected subtitle file (the video's own tracks are unticked instead).
* The boxes, **Language**, **Disc** and the arrows work as for the audio tracks. A disc holds 32
  subtitle tracks per title at most.
* **At start**: a track to show as soon as the title starts, for example the French subtitles of a film
  in English. Without it, the title starts without subtitles, and the viewer turns them on with the
  remote control or a menu button.

The text of the subtitles is drawn by BDStyler into pictures, the form Blu-ray players need. Their size
(small, normal or large) and color (white or yellow) are chosen for the whole disc in the **Compile
disc** dialog, with their outline, their margin, a box behind them (experimental) and their font. Italic
and bold text are kept, and a line can be placed at the top of the picture.

A track can also have a **look of its own** (since 1.5.0): select it in the table, and under the table
**Settings of the selected track** has two lists, **Color** and **Size**, whose first entry, **Like the
disc**, is what every track has until it is given another one. Each choice is one step for **Ctrl+Z**, and
the **Disc** column says it under the track's number (*2 · rendered / yellow, large*). It is meant for a
film with, say, yellow subtitles for one language and white ones for another. Only a track that BDStyler
draws from a text (a subtitle file, a text track of the video) can have one: a PGS track copied from a Blu-ray
video, and a picture track converted from a DVD or a TV recording (see below), keep the pictures they
have, and the list says so. The outline, the margin, the box and the font stay
those of the disc. Like the rest of the look, this has not been tried on a player yet.

A track that is out of step with the picture can be moved in time (since 1.5.0): under the same heading,
**Offset** shifts the whole track, in milliseconds. A positive number delays the subtitles, a negative one
advances them; the arrows move it by 100 ms and any whole number, up to an hour either way, can be typed.
It is for every track that goes on the disc, a PGS track copied from the video as well (its screens are
moved, its pictures are not touched). What the offset pushes before the start of the video or after its end
is not burned, and the compilation says how many screens that is: a text subtitle that is only partly before
the start begins at the start, while a copied PGS screen that would begin before it is left out whole. A
screen that the offset leaves with less than 0.2 s inside the video is not shown, as for every subtitle.
The **Disc** column does not say it (its tip does). Each change is one step for **Ctrl+Z**, and
consecutive changes of the same track make one. The offset has not been tried on a player yet.

**Forced track (experimental, since 1.5.0).** Under the offset, the box **Forced track (experimental)** marks every
subtitle of the track as a *forced* subtitle, the kind that is meant to be shown even when the viewer has
switched the subtitles off, such as the lines of a foreign language in a film. BDStyler ticks it for you when a
text or a picture (DVD, TV recording) track of the video is marked as forced, and when a subtitle file is added
whose name has the word **forced** after its title (`film.forced.fr.srt`, `film.fr.forced.srt`,
`film.forced.pt-BR.srt`: `The.Forced.Hand.fr.srt` is not forced, *Forced* is part of its title). It is not offered
for a PGS track copied from a Blu-ray video, which keeps the flags it has; the panel says so, and so does the
compilation. Each change is one step for **Ctrl+Z**. **No player has been tried with it, and BDStyler does not
know whether one shows a forced track while the subtitles are off**: that depends on the subtitle track the
player keeps selected, which BDStyler does not choose, and only a track chosen **At start** is shown for sure
([Compatibility and limits](../../advanced-guide/10-compatibility-and-limits.md)).

**Keep the styles of an ASS or SSA track (experimental, since 1.5.0).** Under the forced box, **Keep styles
(experimental)** is for a track from an ASS or SSA file, or from an ASS or SSA track of the video: it is drawn
in **the colors and at the places that its script says** instead of the look of the disc. Kept: the color of each
style and of each color tag of the text (several colors in one line work), the alignment, the margins and the
`\pos` points, brought from the size of the script's picture to the picture of the disc (1920 × 1080 or
1280 × 720); a text is never nearer to an edge than the margins of the disc (the title safe area and, with a
box, its padding). The letters are opaque, the outline stays black (so black or very dark letters are lost in
it), and the **Color** list is disabled for the track, with a sentence that says why (its **Size** list still
counts). Not kept: transparency, the colors of the outline and of the shadow, fonts and sizes, moves, fades,
karaoke, drawings, rotation and scaling. A line at the
top and one at the bottom shown together are drawn as one picture; lines of one alignment that the script puts
really apart are drawn over each other if they meet (a player of ASS would move them apart). The compilation says
what is kept and what is not, once for each movie; a track that is not ASS or SSA has nothing to keep (the box
is disabled). Each change is one step for **Ctrl+Z**. **No player has been tried with it** (the pictures use a
palette of their own for each screen, up to 254 colors), and a track that does not ask is written as before
([Advanced guide, Subtitles](../../advanced-guide/03-subtitles.md#keeping-the-styles-of-an-ass-or-ssa-track-experimental)).

**Picture subtitles from DVDs and TV recordings (experimental, since 1.5.0).** A video that comes from a DVD
(its subtitles are pictures, the *VobSub* of Matroska files and of DVD files) or from a TV recording (the
*DVB* subtitles) has tracks that BDStyler **converts to the Blu-ray format** when it compiles the disc:
they are ticked like the others, and the **Disc** column says *3 · converted*. The pictures are scaled
onto the picture of the video, so they stay where they were, and keep the colors they have. This is
**experimental**: no player has played such a track (pictures scaled up from 480 or 576 lines, with
several colors each, are bigger than the pictures of a text), and BDStyler's conversion was tried on
streams made by ffmpeg's own encoders, **not on real DVDs or recordings**, which may differ (forced
subpictures, several regions, subpictures with no end). The compilation reads the video one more time
for them, which takes longer on a large file. [Details](../../advanced-guide/03-subtitles.md#picture-subtitles-dvd-dvb).

Some subtitles cannot go on the disc: the XSUB subtitles of DivX files, any other picture format, a
file that is not a subtitle file (SRT, ASS, SSA or WebVTT), and Blu-ray subtitles made for another picture size. The table marks them
**ignored**, and its tip says why.

## Good to know

* **Picture size**: every title is in full HD, 1920 × 1080, unless you choose a **720p** disc with
  **Video format** in the **Compile disc** dialog (1280 × 720, see below). A smaller video is enlarged,
  a larger one (4K) reduced, and a video that is not in the 16:9 shape gets black bars, without being
  distorted.
* **Frame rate**: a BDStyler disc has one frame rate for all its titles, 23.976 frames per second (the
  rate of cinema) unless you choose 25 or 29.97 with **Frame rate** in the **Compile disc** dialog
  ([Making the disc](09-making-the-disc.md#encoding)), which also suggests the rate that suits your
  videos. One exception: a 1080p video at 50 or 59.94 whose copy is forced onto a Blu-ray disc, outside the standard, keeps its
  own rate (see [Playback](#playback)). On a **720p** disc the rates are 23.976, 50 and 59.94 instead (see
  below). Videos filmed at
  another rate (most phones and cameras shoot at 25, 30, 50 or 60 frames per second) are converted:
  frames are repeated or left out, which can make some movements slightly jerky. The speed does not
  change, and the sound, the chapters and the subtitles stay in place. The checks of the dialog say so
  for each title, with what is lost (for instance "pictures dropped at a rate of 1 a second (one in 24)"
  for a 25 frames per second video on a 23.976 disc), and so does the report of the title (**Frame
  rate: …**, right under the line of the video). A video at exactly twice the rate of the disc (50 on a
  25 disc, 60 on a 29.97 disc) simply loses every other frame, evenly (if its analysis was made by a
  release before 1.3.0, the checks say instead that the choice is left to the converter and can be
  uneven, and ask you to use **Analyze again**). The
  [advanced guide](../../advanced-guide/02-video-and-audio.md#the-frame-rate-of-the-disc) has the details.
* **720p discs (experimental)**: **Video format** in the **Compile disc** dialog
  ([Making the disc](09-making-the-disc.md#encoding)) can make the disc 1280 × 720, progressive, at
  23.976, 50 or 59.94 pictures per second. **One player has played such a disc in part, at 50 pictures a second only** (the disc started and
  the movie played with its subtitles, nothing else was checked); 23.976 and 59.94 are **not tried on a player yet**: keep 1080 for
  a disc you depend on. Your videos are scaled to 1280 × 720, and a video at 25 or 29.97 goes at 50 or
  59.94 with each picture shown twice, so that nothing is dropped. There is no native 1080i on such a
  disc, and a video can be copied without re-encoding only if it is already 1280 × 720, progressive, at the
  rate of the disc ([Copy without re-encoding](#playback), experimental too). Choosing the format also converts
  the **menus** (see [Menus](06-menus.md)). The
  [advanced guide](../../advanced-guide/02-video-and-audio.md#720p-discs-experimental) has the details.
* **Interlaced videos** (old camcorders, TV recordings) are deinterlaced while they are converted, when
  the analysis recognizes them; the **Deinterlacing** choice of the title ([above](#playback)) can turn this
  off or force it. A project made before BDStyler 1.3.0 that holds such a video comes out
  differently now (without the combs): choose **Do not deinterlace** to get the old picture back. The
  [advanced guide](../../advanced-guide/02-video-and-audio.md#interlaced-videos) gives the details.
* **Quality**: the conversion keeps the quality of the video as well as possible; it cannot add any.

Next: [Menus](06-menus.md).
