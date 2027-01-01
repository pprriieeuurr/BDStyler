+++
title = "A whole season"
summary = "Six episodes and a button that plays them all."
goal = "A menu with six episodes, “Play all”, and one more button for the making-of: more than two and a half hours on one disc."
minutes = 20
needs = [
    "BDStyler, [installed](page:download) with ffmpeg",
    "Your episodes, and one more video",
    "To have followed [Your first disc](tutorial:first-disc), or to know your way around the window",
]
cover = "series"
+++

A series, a training course, the matches of a season: when videos of the same kind play one after another, the **Series** template has done most of the work. This tutorial adds what it does not have: a button for a seventh video.

## 1. Name the episodes

`Episode 1`, `Episode 2`, and so on. There is no need for a zero in front: BDStyler knows that `Episode 2` comes before `Episode 10`. The extra video is called `Making of`, so that it comes last.

## 2. Create the project and add everything

1. Click **All templates** (if a project is open, click **File** first), choose **Series**, then its **Purple** colors, and click **Create the project**.
2. Click **Add videos**, select the seven files, and open them.
3. Save with **Ctrl+S**.

![The six episodes in their slots, and the making-of added at the end](series-titles)

The first six videos have filled the six slots. The seventh has become a new *title* at the end of the list: that is BDStyler's word for a video of the disc. No button leads to it yet.

## 3. Write the texts

Double-click the title of the series and, on the right, replace the text in **Content** with yours. Then double-click each episode button, and type its name in **Label**: “1. The letter”, “2. The key”…

## 4. Give the seventh video its button

The quickest way is to copy a button that looks right.

1. Click **Play all**, then press **Ctrl+D**: a copy appears, slightly to the side.
2. On the **Properties** tab, type its position: **X** 640, and the same **Y** as the first one, 290. The two buttons are now in line.
3. In **Label**, type “Making of”.
4. Under **Actions on activation**, the copy still plays the episodes in a row, like “Play all”. Just below, set **Action** to **Play a title**, then, in **Title**, choose “Making of”.

![The new button, with its position, its label and the title that it plays](series-button)

## 5. Tell the arrows where to go

On a remote control, each arrow has to lead from one button to another. The new button is not part of that plan yet.

1. Open the **Navigation** tab and click **Compute the menu navigation**. BDStyler works out every arrow from the positions of the buttons.
2. To see the result, click **View** at the bottom of the window, then **Navigation links**.

![The arrows of the remote control, drawn between the buttons](series-arrows)

The numbers on the buttons, like these arrows, are only there to help you: they are never on the disc.

## 6. Keep an eye on the size

Six episodes of 25 minutes and a making-of add up to 2 hours and 45 minutes of video. The gauge at the top of the window is red: in the worst case, that would not fit.

![The gauge is red, and its list offers another disc or another quality](series-size)

Click the gauge and choose **Fitted to the disc**: BDStyler will compute the quality that fills the disc, no more. If you have discs of 50 GB, choose **BD-50 (50 GB, two layers)** as well: the videos then have twice the room.

> [!NOTE]
> On a disc of 25 GB, the gauge then turns amber: the disc will be almost full. No disc filled that much, and no disc of 50 GB, has been burned with BDStyler yet.

## 7. Try the season

Press **F5**, go to **Play all** and press **Enter**. The first episode starts. Press **End** to jump to its end: the second one follows, then the third, up to the sixth, which goes back to the menu.

Then try an episode in the middle. It starts at once, and when it ends, the menu comes back: only “Play all” plays the episodes in a row. Click **Play all** to see which ones, in **Titles played in a row**: tick “Making of” there if you want it to follow the sixth episode. No set-top player has been tried with this action yet: check it on yours once the disc is burned.

Finally, reach the “Making of” button with the arrows, and press **Enter**.

## 8. Make the disc

Click **Compile**, read the **Checks**, and go on as for [your first disc](tutorial:first-disc#9-make-the-disc).

## What's next

- [Several languages](tutorial:languages), if your episodes have two soundtracks.
- [Burn without waste](tutorial:test-disc), before you burn the season for good.
