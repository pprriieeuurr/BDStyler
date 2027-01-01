# 13. Glossary and questions

## Glossary

* **16:9**: the shape of a widescreen picture, 16 units wide for 9 high. Blu-ray menus and videos are
  16:9 (1920 × 1080 pixels).
* **720p**: a picture of 1280 × 720 pixels, shown whole (not in half-pictures). BDStyler can make a disc
  in that format, as an experiment: a 720p disc was **played in part on one player**, at 50 pictures a second only. See
  [Making the disc](09-making-the-disc.md#encoding).
* **AC-3** (Dolby Digital): the sound format that BDStyler gives the soundtracks that it converts, read by
  every Blu-ray player, in stereo or 5.1.
* **AC-3 bit rate**: how much room a converted soundtrack takes on the disc, in kilobits per second
  (kb/s). **Automatic** is 192 kb/s in stereo and 448 kb/s in 5.1; you can choose 192 to 640 kb/s in the
  **Compile disc** dialog. See [Making the disc](09-making-the-disc.md#encoding).
* **Action**: what a button does when the viewer activates it: play a title, show a menu, choose a
  soundtrack…
* **Activated**: the look of a button at the moment **OK** is pressed.
* **Analysis**: what BDStyler learns about a video when it is added: length, picture, sound, subtitles,
  chapters. Shown by a colored dot in the left pane, and by ✓, ↻, ⚠, ✗, ? or ○ on the **Title** tab.
* **Audio track**: one soundtrack of a title (a language, a commentary).
* **AVCHD**: a format of high-definition discs that fits on a DVD, with the pictures and the menus of a
  Blu-ray disc. BDStyler makes it when the disc is a DVD-5 or a DVD-9 (since 2.6.0, experimental). It takes a
  Blu-ray player that reads AVCHD discs; a DVD player cannot play it. See
  [AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental).
* **BD-25**, **BD-50**: blank Blu-ray discs of 25 GB (one layer) and 50 GB (two layers).
* **BD-R**: a Blu-ray disc written once. **BD-RE**: one that can be erased and written again.
* **BDMV**: the folder that holds a Blu-ray disc (or an AVCHD disc): its videos, menus and playlists.
* **Burn**: write an ISO image onto a blank disc. **Burner**: the drive that does it.
* **Button**: an item of a menu that the viewer can highlight and activate.
* **Chapter**: a point of a title where the viewer can jump.
* **Color scheme**: one of the three sets of colors of a template.
* **Compile**: make the disc on the hard disk: convert the videos, draw the menus and subtitles, write
  the disc folder and the ISO image.
* **Copies**: the number of discs burned in a row from one image, in the **Burn the disc** dialog (see
  [Burning several copies](10-burning.md#burning-several-copies)).
* **CRF**: the setting of the video quality: 19 for **Standard quality**, 17 for **High quality**. Lower
  is finer and larger.
* **Default button**: the button highlighted when a menu appears.
* **Diagnosis**: the check of a finished disc, by checks that do not depend on how it was written.
* **Disc folder**: the folder where the compilation writes the disc (`BDMV` and `CERTIFICATE`).
* **Draft mode**: a fast compilation that does not follow the Blu-ray rules, for trials only.
* **DTS**: a sound format of cinemas and Blu-ray discs, often found in 5.1 in video files. BDStyler
  converts it to AC-3 unless you ask it to copy it ([Videos and titles](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original),
  experimental). **DTS-HD High Resolution** and **DTS-HD Master Audio** are richer forms of it, the second
  one lossless.
* **DVD-5**, **DVD-9**: the two sizes of DVD that BDStyler makes AVCHD discs for, 4.7 GB (one layer) and
  8.5 GB (two layers). Recordable DVDs are written once (**DVD+R**, **DVD-R**, **DVD+R DL**) or can be erased
  and written again (**DVD+RW**, **DVD-RW**).
* **DVDStyler**: another free program, which makes DVDs. BDStyler can start a disc from one of its projects, a
  `.dvds` file (experimental): see [Importing a DVDStyler
  project](04-the-window.md#importing-a-dvdstyler-project-experimental).
* **ffmpeg**, **ffprobe**: the free programs that BDStyler uses to read and convert videos.
* **Forced subtitle**: a subtitle meant to be shown even when the viewer has switched the subtitles off (the
  lines of a foreign language in a film, for example). BDStyler can mark a track as forced (experimental): every
  picture of it carries the Blu-ray flag for it. Whether a player shows it with the subtitles off is not known.
* **Frame rate**: the number of pictures per second of a video. A BDStyler disc has one frame rate, 23.976
  unless you choose 25 or 29.97 in the **Compile disc** dialog; a video at another rate is converted, except a
  forced copy of 1080p at 50 or 59.94 onto a Blu-ray disc, outside the standard ([Videos and titles](05-videos-and-titles.md#playback)).
  See [Making the disc](09-making-the-disc.md#encoding).
* **Full HD**: a picture of 1920 × 1080 pixels.
* **Guide**: a line across a menu that you drag out of a ruler, to line items up: they snap to it. It is
  only a help of the editor and is not burned. See [Rulers and guides](06-menus.md#rulers-and-guides).
* **H.264**: the video format of the discs that BDStyler makes, converted by x264.
* **Interlaced**: an old way of filming, by half-pictures, used by old camcorders and television. Moving
  edges show thin stripes (a "comb") when the half-pictures are shown as whole ones. BDStyler
  **deinterlaces** such a video when it converts it: see [Videos and titles](05-videos-and-titles.md#playback).
  An experimental choice writes real 1080i instead, made of half-pictures (kept from the video, or built
  from a progressive video at twice the rate of the disc; played in part on one player for the kept ones, not tried on a player yet for the built ones).
* **ISO image**: a single file that holds a whole disc, ready to burn.
* **Keep styles**: for an ASS or SSA subtitle track (experimental), draw it in the colors and at the places that
  its script says instead of the look of the disc. The outline stays black, the letters are opaque, and the text
  never goes nearer to an edge than the margins of the disc. See [Videos and
  titles](05-videos-and-titles.md#subtitles).
* **libbluray**: a free library that reads Blu-ray discs, used by VLC and by BDStyler's diagnosis.
* **Lossless**: a sound that keeps every detail of the recording, as opposed to a **lossy** one such as
  AC-3 or AAC, which drops what the ear hardly notices to take less room. TrueHD, FLAC and DTS-HD Master
  Audio are lossless. A lossless sound takes much more room.
* **LPCM**: the uncompressed sound of Blu-ray. BDStyler can write a lossless sound as LPCM when you keep
  the original sound of a track (experimental). A 5.1 LPCM track at 48 kHz and 24 bits takes about 7 Mbit/s.
* **LUFS**: the unit of loudness: how loud a sound seems, as the ear hears it, which the height of its peaks
  does not tell. The **Normalize the volume** box of the **Compile disc** dialog brings every sound that
  BDStyler encodes to -23 LUFS (the level that EBU R128 recommends for a program). See
  [Making the disc](09-making-the-disc.md#encoding).
* **Main menu**: the menu shown when the disc starts (unless a title starts it) and when the viewer
  presses **Top Menu**.
* **Menu**: a screen of the disc with buttons.
* **Menu length**: how long the clip of a menu with music or a video lasts before the player starts it again
  (since 2.8.0). See [The length of a menu](06-menus.md#the-length-of-a-menu).
* **Navigation**: which button each arrow of the remote leads to.
* **Normalize the volume**: bring every sound that BDStyler encodes to the same level (-23 LUFS), so that
  the volume does not jump from one title or menu to the next. Off by default, since 1.3.0. See
  [the volume of the disc](05-videos-and-titles.md#the-volume-of-the-disc).
* **Offset (of a subtitle track)**: a time shift of the whole track, in milliseconds, since 1.5.0: a positive
  number shows the subtitles later, a negative one earlier. It applies to every kind of subtitle track. What
  it pushes out of the video is not burned, and the log says how many. Not tried on a player yet. See [Videos
  and titles](05-videos-and-titles.md#subtitles).
* **PGS**: the picture format of Blu-ray subtitles. BDStyler draws text subtitles into PGS, and converts the
  picture subtitles of DVDs and TV recordings to it (experimental).
* **Pop-up menu**: a menu that the **Pop-up** key of the remote opens over a title while it plays, to change
  the language, the subtitles, the chapter or the video (experimental). See
  [Videos and titles](05-videos-and-titles.md#pop-up-menu).
* **Project**: your work in BDStyler, saved in a `.bdstyler` file.
* **Resume playback**: a button action that takes up the video that the viewer left to go to the menus
  (experimental). See [Buttons](07-buttons.md#the-resume-button-experimental).
* **Row of titles**: several titles that a button plays one after the other. See
  [Buttons](07-buttons.md#playing-titles-in-a-row).
* **Safe areas**: the parts of the picture that every television shows; their edges may be cut off.
* **Selected**: the look of the button that the arrows have highlighted.
* **Simulation**: the mode of the editor that behaves like a player, the keyboard being the remote.
* **Size gauge**: the text and bar, in the toolbar, that tell how full the disc may get. See
  [The size gauge](04-the-window.md#the-size-gauge).
* **Slideshow**: a title that shows photos one after the other, with music if you like (experimental). See
  [Videos and titles](05-videos-and-titles.md#photo-slideshows-experimental).
* **Slot**: a title of a template that waits for its video.
* **SRT**: the most common subtitle file format, a text file with times.
* **ASS, SSA** (SubStation Alpha): a subtitle file format with styles, colors and positions; BDStyler keeps the
  text, italic, bold, underline and the top, middle or bottom place of a line.
* **WebVTT**: the subtitle file format of web video, a text file with times; BDStyler keeps the text, italic,
  bold and underline.
* **Subtitle track**: one set of subtitles of a title.
* **Template**: a ready-made project: menus already designed, buttons already linked to slots.
* **Title**: one video of the disc.
* **Top Menu**: the key of the remote control that brings the main menu back.
* **UDF**: the file system of Blu-ray and AVCHD discs (version 2.50), the one inside the ISO image.
* **Verify a disc**: read a disc that was burned before and compare it with its image, writing nothing
  (see [Checking a disc](10-burning.md#checking-a-disc)).
* **Video format**: the size of the pictures of the disc, its movies and its menus: 1080 (full HD, the
  default) or 720p (experimental). It is chosen in the **Compile disc** dialog, and kept in the project.
* **Volume name**: the name of the disc, shown by a computer when the disc is inserted.

## Questions

### Can BDStyler make a DVD?

Not a DVD that a DVD player reads: BDStyler does not make the DVD-Video format. Since 2.6.0 it can put a
disc in high definition on a DVD, in the **AVCHD** format (experimental): choose **DVD-5 AVCHD** or **DVD-9
AVCHD** in **Disc**, then burn the image on a DVD. Such a disc takes a Blu-ray player that reads AVCHD
discs, and none has been tried yet. See
[AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental).

### Can I bring my DVDStyler project?

Yes, since 2.11.0, as an experiment: **File › Open › Import a DVDStyler project…** makes a BDStyler project
from a `.dvds` file, and lists what it could not convert as it was. It has never been tried with a project made
by DVDStyler itself, so check everything before you burn. See [Importing a DVDStyler
project](04-the-window.md#importing-a-dvdstyler-project-experimental).

### Is BDStyler free?

Yes. It is free software, under the GNU General Public License (version 3 or later): you can use it,
share it and change it. It never shows advertising and never sends anything over the network.

### Will my disc play on every Blu-ray player?

That is the goal, but it cannot be promised yet: only two players (an LG BD350 and a Panasonic DP-UB150)
have played BDStyler's discs so far. The discs follow the Blu-ray rules and are checked by independent software. Try a disc on
your player before burning many, and report what you see. An AVCHD disc on a DVD has been tried on no
player at all.

### How much video fits on a disc?

It depends on the videos. With **Standard quality**, BDStyler estimates the size before compiling and
measures it at the end; the **size gauge** shows the estimate as you work. With **Fitted to the disc**,
the quality adapts so that everything fits, and the checks warn you when the picture would suffer. A DVD
holds far less: at the highest rate of an AVCHD disc, about 35 minutes of video fit on a DVD-5. A menu with a
[video behind it](06-menus.md#a-video-behind-a-menu) takes room too.

### Why is the size gauge hatched, amber, or without a size?

* **Hatched** (and "≤"): the size is the most the disc may take, since BDStyler cannot know before the
  conversion how much room a video at constant quality takes. It counts every movie at the highest rate
  that Blu-ray allows (16 Mbit/s on a DVD), so the real disc is usually much smaller. With **Fitted to the
  disc**, the bar is solid: the videos are converted at the rate computed to fill the disc.
* **Amber**: the size is above 90 % of the disc chosen, or more than the disc chosen holds but less than a
  disc of two layers of its kind (BD-50, DVD-9) would. No disc filled close to its capacity has been burned
  yet, so keep some margin. A video fitted to a disc that it fills takes about 97 % of it, so it reads
  amber: that is expected.
* **Red**: even a disc of two layers may not hold it.
* **— in place of the size**: a video has not been analyzed, a menu's music has no known length, or the
  project cannot be compiled yet. Point at the gauge: its tooltip says which.

[The size gauge](04-the-window.md#the-size-gauge) says more.

### Can I burn several copies of the same disc?

Yes: set **Copies** in the **Burn the disc** dialog. BDStyler burns a disc, ejects it, waits for you to
put in the next blank one, and burns it by itself, up to the number asked. It does not burn the disc that
it has just burned a second time by mistake (a rewritable disc, such as a BD-RE, that you take out and
put back counts as another disc: do not put the same one back). See
[Burning several copies](10-burning.md#burning-several-copies).

### How do I check a disc that I burned a while ago?

Open the **Burn the disc** dialog with the same ISO image (**File › Burn an ISO image**), put the disc in
the burner and click **Verify a disc**: the disc is read and compared with the image, and nothing is
written. A disc burned from a disc folder, without an ISO image, cannot be checked later. See [Checking a
disc](10-burning.md#checking-a-disc).

### Can I put several films on one disc?

Yes: each film is a title. Make a menu with a button for each one, or start from the **Movie and extras**
template.

### Can one button play all the episodes in a row?

Yes, since 2.11.0: give it the action [**Play titles in a row**](07-buttons.md#playing-titles-in-a-row). The
templates **Series**, **Wedding**, **Travel** and **Baby** have such a button. It has not been tried on a
set-top player yet.

### Can I make a disc of photos?

Yes, since 2.11.0: a [slideshow](05-videos-and-titles.md#photo-slideshows-experimental) is a title that shows
your photos one after the other, with music if you like. It is experimental: never tried on a set-top player.

### Can I make a disc that starts the film at once, without a menu?

Yes: start from the **Direct play** template, or tick **Play when the disc starts** on the film of any
project ([Videos and titles](05-videos-and-titles.md#playback)). The film starts as soon as the disc is
inserted, and the **Top Menu** key shows the main menu.

### Can I make a disc that plays an intro first, then shows the menu?

Yes: add the intro as a title, select it and tick **Play when the disc starts** in its **Title** tab.
The disc plays the intro when it is inserted, then shows the main menu, which is what **At the end** of
the intro says by default. Only one title starts the disc; unticking the box gives the start back to the
main menu. The remote is not locked during the intro, so a viewer may be able to skip it, depending on
the player. No disc that starts with a title has been tried on a player yet.

### Can I choose the name of the disc?

On a computer, the disc is named `BDSTYLER` (**File › Info** shows it) and the window has no setting for it
yet. The Android editor has one (**Volume label**), and the
[advanced guide](../../advanced-guide/06-files-and-settings.md#settings-the-interface-does-not-show-yet)
explains how to change it in the project file.

### Can a menu show a video in the background?

Yes, since 2.8.0: choose **Looping video** as the background of the menu. It is **experimental and has never
been tried on a player**. The sound of the video is not used: the menu plays only its music. Such a menu takes
room on the disc, and a few minutes to make. See [A video behind a menu](06-menus.md#a-video-behind-a-menu).

### The Pop-up key does nothing on my player

* The key works only **while a title plays**, and only in a title that has a
  [pop-up menu](05-videos-and-titles.md#pop-up-menu): the left pane writes **pop-up menu** on its line. The
  menu needs a visible button, and the disc must have been compiled after you made the menu.
* Try the other keys. Many remotes have a **Pop-up Menu** key; others have a single key for both menus,
  **TOP MENU / POP-UP MENU**, which opens the pop-up menu while the title plays.
* Read the checks of the **Compile disc** dialog again: they say when the menu has no visible button, and
  when a video is copied in another size than the menu (a player may then not show the menu).
* **Pop-up menus are experimental**: software reads them back on BDStyler's discs, and they have been
  **tried on very few players**. If yours shows nothing, or shows the menu badly, please report it with the
  make and model of the player (**Report a problem…**, in **File › Help**). If it works, say so too.

### Can I watch the disc on a computer?

VLC plays the videos of a disc folder, an ISO image or a burned disc, with their soundtracks and
subtitles; it does not handle every kind of Blu-ray menu. Commercial Blu-ray player programs show the
menus.

### Can I move my project to another computer?

Yes. Copy the folder of the project with its videos (keep the videos in the project's folder, or in
folders inside it). On the other computer, open the project: if a file is not found, BDStyler offers to
search a folder for it.

### Should I choose 1080 or 720p for the video format?

1080, unless you have a reason. It is the format of almost all the discs that have been tried, and every Blu-ray
player reads it. **720p is experimental**: BDStyler writes such a disc and the checks read it back, but
**a 720p disc was played on one player, in part, at 50 pictures a second only** (it started and the movie played; nothing else was checked), so nobody can say that yours will play. Choose it to
experiment, or if a source or a player asks for it, and try the disc on your player before burning
many. Changing the format in the **Compile disc** dialog converts the menus and moves the frame rate to the
rate of the same kind (25 becomes 50, 29.97 becomes 59.94) in one step that **Ctrl+Z** takes back. See
[Making the disc](09-making-the-disc.md#encoding).

### Why is my DTS (or TrueHD, or FLAC) sound converted to Dolby Digital?

Because that is what BDStyler has always done, and every Blu-ray player reads Dolby Digital (AC-3). A DTS
or lossless track is converted to AC-3, 5.1 from six channels, stereo below, at the **AC-3 bit rate** of
the disc (192 kb/s in stereo and 448 kb/s in 5.1 unless you choose another). Some of the quality of a
lossless sound is lost in the conversion.

To keep the sound, select the track in the **Audio tracks** table of the title and choose **Original
sound (experimental)** in **Sound of the selected track**. A DTS or TrueHD track is then copied (a TrueHD
with an AC-3 core that BDStyler adds to it), and another lossless one is written as LPCM. It is
**experimental: only one player has played such a disc** (a Panasonic
DP-UB150, with a DTS 5.1 and an LPCM 5.1 track, its sound going to a television), and DTS-HD Master
Audio could not even be tried where BDStyler is built; the copy of a TrueHD was tried on no player. Those
sounds take a lot of room, which the picture
then lacks, and the size gauge may say **does not fit** because the room of a DTS-HD Master Audio or TrueHD track is
estimated from above. If the Blu-ray format cannot carry a sound as it is (mono, 44.1 kHz, E-AC-3…), it is
converted anyway and the track says why. On a disc on DVD (AVCHD), a DTS track is always converted to AC-3,
and a lossless one is written as LPCM at 48 kHz at most (a TrueHD 7.1 at 24 bits, which LPCM cannot
take, becomes AC-3). See
[Videos and titles](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original).

### Why is my Dolby Digital sound encoded again when I normalize the volume?

Because a sound that is **copied** cannot be adjusted: its samples are written to the disc exactly as the
file has them. With **Normalize the volume** ticked in the **Compile disc** dialog (since 1.3.0), a Dolby
Digital (AC-3) track that follows the rules, and that BDStyler would copy, is decoded, brought to -23 LUFS
and encoded again as AC-3, with a **small loss of quality**. The checks name each of these tracks, and the
rate each is encoded at. Untick the box and the track is copied again, as it always was.

A sound that you **keep as it is** (the original sound of a track: DTS, TrueHD, LPCM, or a Dolby Digital track you
chose to keep) is never touched, and the checks say that the disc is not uniform for it. The level was
verified by software measurement, within about 1 LU; it has not been tried on a player yet. See
[the volume of the disc](05-videos-and-titles.md#the-volume-of-the-disc).

### Does BDStyler need an internet connection?

No. The **Help** commands open pages in your browser, and that is all.

### My videos are in 4K or at 60 frames per second: can I use them?

Yes: they are converted to full HD at the frame rate of the disc, 23.976 frames per second unless you
choose another. The picture stays sharp; fast movements may look a little less smooth than in the
original. For videos at 30 or 60 frames per second (or 25 or 50), choose **Frame rate** 29.97 (or 25) in
the **Compile disc** dialog, which suggests the rate that suits your videos: a video at 60 then keeps one
picture in two on a 29.97 disc, evenly, where it keeps only two in five, unevenly, on a 23.976 disc. A disc at 25 or 29.97 is written as 1080i, which was played in part on one player
(it started and the movie played; nothing else was checked); the experimental **Native 1080i** choice of a title can keep all the motion of a
video at 50 or 60 pictures a second there (see [Videos and titles](05-videos-and-titles.md#playback)).

Back to the [contents](README.md).
