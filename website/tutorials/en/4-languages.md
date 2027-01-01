+++
title = "Several languages"
summary = "Two soundtracks, two sets of subtitles, and a menu to choose from."
goal = "A film in English and in French, with or without subtitles, and a menu where the viewer chooses once for the whole disc."
minutes = 20
needs = [
    "BDStyler, [installed](page:download) with ffmpeg",
    "A video file that holds two soundtracks",
    "Two subtitle files, `.srt` for example",
    "To know how to add a video: see [Your first disc](tutorial:first-disc)",
]
cover = "languages"
+++

On a Blu-ray disc, the viewer can change the sound and the subtitles with the remote control, but only by trial and error. A menu that says “English”, “French” and “French with subtitles” is much kinder. Here is how to make one.

> [!NOTE]
> BDStyler uses the soundtracks that are inside the video file. If your second language is in a file of its own, first put both in one video file, with a program such as MKVToolNix.

## 1. Create the project

1. Click **All templates** (if a project is open, click **File** first), choose **Movie** and its **Midnight blue** colors, then click **Create the project**.
2. Double-click **Movie** in the list on the left, and choose your film.
3. Save next to the film with **Ctrl+S**.

In the pictures of this tutorial, the menu already has its texts and a photo: [Your first disc](tutorial:first-disc#5-write-your-texts) shows how to add them.

## 2. Check the soundtracks

Click **Movie** in the list on the left, and scroll down the **Title** tab to **Audio tracks**: each line is a soundtrack of the file. Look at two columns:

- **Language** is a three-letter code: `eng` for English, `fre` for French. If a line says `und`, double-click it and correct it: players show this language.
- **Disc** is the number of the track on the disc. Write these numbers down: the buttons will need them, unless they choose by language (step 8).

The first track is the one that plays when nothing is chosen. The arrows under the table change the order.

## 3. Add the subtitles

Just below, under **Subtitles**, click **Add** and choose your two files. BDStyler reads the language in their names: `The crossing.en.srt` is in English, `The crossing.fr.srt` in French.

![Two soundtracks and two sets of subtitles, each with its language and its number on the disc](languages-tracks)

Leave **At start** as it is: the film starts without subtitles, unless a button asks for them.

## 4. Make a menu from another one

The chapters menu has the look that you want. Copy it.

1. Click the **Chapters** menu on the left, then an empty part of the menu itself: the keys that copy only work there. Press **Ctrl+A** to select everything, then **Ctrl+C**.
2. Click **New menu** in the toolbar, then press **Ctrl+V**. Everything is there, in the same place.
3. Only the background is missing. Click **Background**, the last row of the layers, and give it the picture of the other menus. If they only have a color, type its code: here, `#08101F`.
4. Double-click the heading. On the right, replace the text in **Content** with “LANGUAGES”.
5. Click a button of the second row, hold **Ctrl** and click the other two, then press **Delete**.
6. Type a new **Label** for the three that are left: “English”, “French”, “French with subtitles”.

Right-click the new menu on the left, choose **Rename**, and call it “Languages”. That name is for you only.

## 5. Say what each button does

These buttons still start a chapter. Click the first one. On the **Properties** tab, under **Actions on activation**, change its action and add two more with the **+** button:

1. **Choose audio track**, with the number 1.
2. **Choose subtitles**, set to **Off**.
3. **Go to a menu**, set to **(main menu)**.

The other two buttons have the same three actions, with different numbers:

| Button | Audio track | Subtitles |
|---|---|---|
| English | 1 | Off |
| French | 2 | Off |
| French with subtitles | 2 | 1 |

![The third button chooses the second soundtrack and the first subtitles, then goes back to the main menu](languages-button)

> [!TIP]
> A button makes one jump only. Put it last: first the choices, then the menu or the film.

> [!NOTE]
> From BDStyler 2.11.0, you can also choose a track by its language: set **Choose by** to **Language**, then pick the **Language**. Step 8 says when that helps.

## 6. Lead to this menu

1. Go back to the main menu. Click the **Chapters** button and press **Ctrl+D** to copy it.
2. Drag the copy under the other two, and type “Languages” in **Label**.
3. Its action is already **Go to a menu**: choose “Languages” in the list.
4. On the **Navigation** tab, click **Compute the menu navigation**. Do it in the new menu as well.

![The third button of the main menu leads to the languages](languages-main)

## 7. Try the choices

Open the “Languages” menu and press **F5**. Choose “French with subtitles” with the arrows, and press **Enter**: you are back in the main menu. Press **Enter** on **Play**.

![The simulation says which soundtrack and which subtitles the film plays with](languages-simulation)

The simulation shows the tracks that the film would play with: the second soundtrack and the first subtitles. Try the other two buttons in the same way.

## 8. Mind the order of the tracks

The disc remembers the choice for all the videos that follow. With a track number, it remembers a *number*, not a language. If French is the second track of the film and the first one of an extra, the extra will speak English.

So give the tracks the same order in every video of the disc, with the arrows under the tables. Or choose by language: on **Choose audio track** and **Choose subtitles**, set **Choose by** to **Language**. Each video then takes its first track in that language, whatever its order. A video without that language plays its first soundtrack and keeps its own subtitles, and the **Checks** warn you. To turn the subtitles off, keep **Track number** with **Off**. Choosing by language is new in BDStyler 2.11.0 and has not been tried on a set-top player yet.

## What's next

- [A look of your own](tutorial:look), to make this menu less plain.
- [Audio tracks](guide:05-videos-and-titles#audio-tracks) and [subtitles](guide:05-videos-and-titles#subtitles) in the user guide: the size and the color of the subtitles, their offset, the sound kept as it is.
