# 1. What BDStyler does

## A disc with menus

Put a film bought in a shop into a Blu-ray player: a **menu** appears, a picture with **buttons** such as
"Play", "Chapters" or "Languages". The arrows of the remote control move a highlight from one button to
the next, and **OK** (or **Enter**) does what the highlighted button says: start the film, show another
menu, switch the language. During the film, the **Top Menu** key of the remote brings the main menu back.

BDStyler makes discs like that from your own videos. You:

1. **add your videos**: each one becomes a **title** of the disc (since 2.11.0, a title can also be a
   [slideshow of photos](05-videos-and-titles.md#photo-slideshows-experimental), experimental);
2. **design the menus** with the mouse: a background, texts, pictures, shapes and buttons, as on a
   slide of a presentation;
3. **say what each button does**: play a title, play it from a chapter, show another menu, choose a
   language or subtitles;
4. **try the disc on the screen**, with the keyboard standing in for the remote control;
5. let BDStyler **make the disc**: it converts the videos to the Blu-ray format, draws the menus, writes
   the files of the disc and checks them;
6. **burn** it on a blank Blu-ray disc (or, since 2.6.0, on a DVD, as an experiment), then play it on your
   player.

BDStyler does all of this on your computer. It never sends anything over the network: your videos and
your projects stay with you.

## What you need

| What | Why | Notes |
|---|---|---|
| A computer | to run BDStyler | Windows 10 or 11, macOS 13 or newer, or Linux (Ubuntu 22.04 or Debian 12, or newer). See [Installing](02-installing.md). |
| **ffmpeg** | the free program that BDStyler uses to read and convert videos | Not included with BDStyler: [installing it](02-installing.md#installing-ffmpeg) takes a few minutes. |
| Free disk space | the disc is written on your disk before it is burned | The disc folder and its ISO image each take the size of the disc (up to 25 GB for a BD-25), plus some room while BDStyler works. The **Compile disc** dialog compares what the disc may need with the free space. |
| Your videos | the content of the disc | Almost any video file: MP4, MKV, MOV, AVI, M2TS, TS, WMV… See [Videos and titles](05-videos-and-titles.md). |
| A **Blu-ray burner** | to write the disc | A drive that writes Blu-ray discs; a DVD burner cannot, but it can burn a [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental). An external USB burner is fine. |
| **Blank discs** | the discs you burn | **BD-R** (written once) or **BD-RE** (rewritable), or a blank DVD for a disc on DVD. See [which disc to buy](10-burning.md#which-disc-to-buy). |
| A Blu-ray player | to watch the result | A living-room player, or a game console that reads Blu-ray discs. A disc on DVD also needs one that reads AVCHD discs; a DVD player cannot play it. |

Without a burner you can still design the disc and make its **ISO image** (a single file that holds the
whole disc): burn it later, on another computer, or with another program.

## What BDStyler does not do

* **DVD-Video and CDs**: BDStyler does not make the DVDs that DVD players read, and does not burn CDs. On a
  DVD it can put only a disc in high definition, for a Blu-ray player (AVCHD, experimental, since 2.6.0: see
  [AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental)).
* **4K, HDR or 3D**: the discs are in full HD (1920 × 1080 pixels), the most common Blu-ray format, which
  every Blu-ray player reads. A 4K video is reduced to full HD. As an **experiment**, a disc can be 720p
  (1280 × 720 pixels) instead, a format that BDStyler writes but that was **played in part on one player only**, at 50 pictures a second:
  see [Making the disc](09-making-the-disc.md#encoding).
* **Copying commercial discs**: BDStyler never reads a disc to copy it.
* **Editing videos**: it does not cut, trim or retouch a video. Prepare your videos in a video editor
  first; BDStyler only sets where the **chapters** are.

## The words to know

You will meet these words in BDStyler and in this guide. The [glossary](13-glossary-and-faq.md#glossary)
has them all.

* **Project**: Your work in BDStyler: the list of videos, the menus, the settings. It is saved in a file whose name ends
  in **.bdstyler**. The project file does not contain the videos: it remembers where they are.

* **Title**: A video of the disc. A film is a title; each episode of a series is a title; each extra is a title.
  A slideshow of photos is a title too.

* **Chapter**: A point inside a title where the viewer can jump, with the **Next** and **Previous** keys of the remote
  or with a menu button ("Chapter 3").

* **Menu**: A screen of the disc, with buttons. A disc can have several menus: a **main menu** (shown when the disc
  starts, and by the **Top Menu** key), a chapters menu, a languages menu…

* **Button**: A part of a menu that the viewer can highlight with the arrows and activate with **OK**. A button has an
  **action**: what happens when it is activated.

* **Audio track** and **subtitle track**: A title can carry several soundtracks (French, English…) and several subtitles. The viewer chooses
  them with the remote or with menu buttons.

* **Template**: A ready-made project: menus already designed, with buttons already linked to titles that wait for your
  videos. BDStyler offers fifteen of them, each in three color schemes.

* **Compile**: Make the disc: convert the videos, draw the menus and write the files of the disc on your hard disk. It
  takes a while, as long as the videos last or more.

* **Disc folder** and **ISO image**: What compiling produces. The disc folder holds a **BDMV** folder: the files of the Blu-ray, exactly as
  they will be on the disc. The ISO image is the same thing packed into one file, ready to burn.

* **Burn**: Write the ISO image, or the disc folder, onto one blank disc or several with a burner, and check
  each one.

* **BD-R**, **BD-RE**, **BD-25**, **BD-50**: The kinds of blank Blu-ray discs: a BD-R is written once, a BD-RE can be erased and written again; a BD-25
  holds 25 GB (one layer), a BD-50 holds 50 GB (two layers).

Next: [Installing BDStyler](02-installing.md).
