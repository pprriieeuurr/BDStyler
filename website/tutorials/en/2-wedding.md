+++
title = "A wedding disc"
summary = "Four videos to watch one by one or all in a row, your photo behind the menu, your names on it."
goal = "The whole day in four parts, to watch one by one or all in a row, a menu with your names and your photo, and copies for the family."
minutes = 20
needs = [
    "BDStyler, [installed](page:download) with ffmpeg",
    "The videos of the day",
    "A photo of the day",
    "Blank discs and a Blu-ray burner, for the last two steps only",
]
cover = "wedding"
+++

Emma and Oliver were married on 13 June 2026. Their four videos last 2 hours and 40 minutes: enough to need a little care with the size, and this tutorial shows how. If you have never made a disc, start with [Your first disc](tutorial:first-disc).

## 1. Name the videos in the order of the day

Copy the videos and the photo into a folder on your computer, not on a USB stick. Then put a number in front of the name of each video: `1 - Ceremony`, `2 - Reception`, `3 - Dinner`, `4 - Party`. BDStyler adds videos in the order of their names, so that each one goes to its slot by itself.

## 2. Choose the Wedding template

Click **All templates** (if a project is open, click **File** first), choose **Wedding**, then one of its three color schemes. This tutorial uses **Blush**. Click **Create the project**.

## 3. Add the four videos at once

Click **Add videos** in the toolbar, select the four files, and open them.

![The four videos have filled the four slots of the template](wedding-titles)

Each one has filled its slot, and the buttons of the menu already lead to them. Fewer than four videos? Click **Remove the empty slots**, the small button with a minus sign above the list. More than four? The others are added at the end, and will need a button: [A whole season](tutorial:series) shows how.

Save the project with **Ctrl+S**, next to the videos.

## 4. Write the names and the date

Double-click the names on the menu and, on the right, replace the text in **Content** with yours. Do the same with the date. The buttons can be renamed in the same way: their text is their **Label**.

## 5. Lay the photo behind the texts

The photo could be the background of the menu, but it would hide the colors of the template. Lay it over the whole menu instead, almost transparent: the colors show through, and the names stay easy to read.

1. Click **Image** in the toolbar and choose the photo.
2. On the **Properties** tab, type its position and its size: **X** 0, **Y** 0, width 1920, height 1080.
3. In **Scaling**, choose **Fill (crop)**: the photo covers the whole menu, without being distorted.
4. On the **Style** tab, bring **Opacity** down to about 30%.
5. Click **Back** in the toolbar: the photo goes behind everything else. If the toolbar shows icons without names, rest the pointer on one to read what it does.
6. Tick **Locked**, on the **Properties** tab. You can now click the texts without moving the photo.

![The photo behind the names, at 30% opacity](wedding-photo)

## 6. See how “Play all” plays the day

Click **Play all** on the menu. On the **Properties** tab, under **Actions on activation**, its action is **Play titles in a row**, and the list **Titles played in a row** holds the four parts, numbered in the order they play: the ceremony, the reception, the dinner and the party. The template did this for you. Untick a part to leave it out, or change the order with the arrows.

A part chosen with its own button plays alone, and then the menu comes back: that is what **At the end** says, on the **Title** tab of each video.

![“Play all” and the titles that it plays, in their order](wedding-play-all)

Try it: press **F5**, then **Enter** on **Play all**. Press **End** to jump to the end of each part, and watch what comes next. **F5** stops the simulation. No set-top player has been tried with this action yet: check it on yours in step 8.

## 7. Make it fit on one disc

Look at the gauge at the top of the window. For 2 hours and 40 minutes, it is red: it counts the most room that the videos could take.

Click it, and choose **Fitted to the disc**. BDStyler then computes the quality that fills the disc without going beyond it. On a 25 GB disc, the picture is still very good for 2 hours and 40 minutes of video.

> [!NOTE]
> The gauge then turns amber: the disc will be almost full. No disc filled that much has been burned with BDStyler yet, which is one more reason to burn a single one first.

## 8. Make the disc, and burn one

1. Click **Compile**, read the **Checks**, then click the blue **Compile** button. Allow about as long as the videos last, and often longer.
2. When it is done, click **Diagnose the disc**. Read the result, then close that window.
3. Click **Burn** at the top of the window, then **Burn an ISO image**, and choose the image that BDStyler has just made, next to your project.
4. Burn one disc only, and try it on your living room player: every button, and **Play all** from one part to the next.

> [!TIP]
> Make that first disc on a BD-RE, which can be erased. [Burn without waste](tutorial:test-disc) shows how.

## 9. Burn the copies

Is everything as you want it? Click **Burn**, then **Burn an ISO image**, and choose the same image again. Set **Copies** to the number of discs, and click the blue **Burn** button.

![Five copies asked for, in the window that burns the disc](wedding-copies)

After each disc, BDStyler checks it, ejects it and asks for the next one. Put a blank disc in and close the tray: the next burn starts by itself.

> [!NOTE]
> Series of copies have been tried on a simulated burner only: stay close for the first two discs. On macOS and Linux, no burn has been tried yet; on macOS, burn the copies one by one.

Write on the discs with a felt-tip pen made for them, and never stick a paper label on one: it can unbalance the disc in the player.

## What's next

- [A look of your own](tutorial:look): outlines, shadows, shapes and music.
- [Share a template](tutorial:share-a-template), to use the same menu for another wedding.
