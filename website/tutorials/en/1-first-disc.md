+++
title = "Your first disc"
summary = "From your videos to a disc that you can burn, step by step."
goal = "A summer holiday film, two extras and four chapters, behind a menu with your own photo: a whole disc, ready to burn."
minutes = 25
needs = [
    "BDStyler, [installed](page:download) with ffmpeg",
    "One film and two short videos",
    "A photo for the menu",
    "A blank disc and a Blu-ray burner, for the last two steps only",
]
cover = "first-disc"
+++

In this tutorial, you make the disc of a summer holiday: “Summer in Brittany”. Use your own videos: the steps are the same. The 25 minutes are your share of the work. The computer then converts the videos, which takes about as long as they last, and often longer.

## 1. Put your files in one folder

On your computer, make a folder for the disc, and put everything in it: the film, the extras and the photo. If they are on a USB stick, copy them: many sticks cannot hold a file as large as a disc. The project will be saved in this folder too, so that everything can be moved or copied in one piece.

Name the extras so that they sort in the order that you want. BDStyler follows the order of the names.

## 2. Start from a template

1. Open BDStyler and click **All templates**.
2. Choose **Movie and extras**, then its **Navy** colors.
3. Click **Create the project**.

![The New page: the templates, with the colors of the one that is chosen](first-disc-template)

The main menu opens in the middle of the window. On the left are the menus and, below them, the slots that wait for a video: **Movie**, then three extras.

## 3. Give each video its place

1. Double-click **Movie** in the list on the left, and choose your film.
2. Click **Add videos** in the toolbar, and choose the two extras together. They fill the next two empty slots.
3. The third extra has no video. Click **Remove the empty slots**, the small button with a minus sign above the list: the slot goes away, and its button in the menu goes with it.

![The list of the videos: the film and two extras in their slots, the third extra still to be chosen](first-disc-titles)

BDStyler examines each video right away. Most of the time, an amber diamond appears before it: it **needs conversion**. That is good news: BDStyler will do it by itself.

> [!TIP]
> Do not add all the files at once here. They would fill the slots in the order of their names, and “Extras…” comes before “Holiday film”.

## 4. Save

Press **Ctrl+S** and save the project next to your videos. Then press it again from time to time: the top of the window says **Saved** or **Unsaved changes**. On a Mac, press **Cmd** wherever these tutorials say **Ctrl**.

## 5. Write your texts

1. Double-click the big title of the menu. On the right, replace the text in **Content** with the name of your film.
2. Do the same with the line under it.
3. Click the **Extras** menu on the left, double-click a button, and type its **Label**: “Bloopers”, for example.

![The title of the menu is selected, and its text can be typed on the right](first-disc-text)

A mistake? **Ctrl+Z** undoes it, as far back as you like.

## 6. Put your photo behind the menu

1. Go back to the main menu, and click **Background**, the last row of the layers on the left.
2. In **Type**, choose **Still image**, then choose your photo with the **…** button.
3. If a text is hard to read on the photo, click it, open the **Style** tab and change its **Color**.

![The photo fills the menu, and the texts stay readable](first-disc-photo)

## 7. Place the chapters

This template has a menu of four chapters. When a film has none of its own, BDStyler spreads them evenly. It is up to you to put them where the scenes begin.

1. Click **Movie** in the list on the left. The **Title** tab opens on the right.
2. Scroll down to **Chapters** on that tab, and click the second line of the table: you see the picture of that moment.
3. Drag the slider to the beginning of the scene, then click **Move here**.
4. Do the same for the next ones. Leave the first chapter at the very beginning.
5. Open the **Chapters** menu, and name its buttons after the scenes.

![The third chapter on its picture, with the buttons that move by a second or by one picture](first-disc-chapters)

## 8. Try it on the screen

Go back to the main menu, and press **F5**, or click **Simulation** at the top of the window. Your screen is now the television, and your keyboard is the remote control: the arrows move from button to button, **Enter** confirms, **Home** goes back to the main menu.

![The simulation: the menu as on a television, with the “Play” button highlighted](first-disc-simulation)

Go through every button of every menu. The videos are not shown: the window tells you which one would play, and from which chapter. Press **Page Down** for the next chapter and **End** for the end of the video. **F5** brings you back to your menus.

## 9. Make the disc

1. Click **Compile** at the top of the window.
2. Read the **Checks**. A red line stops everything and says why. An orange line is a warning.
3. If BDStyler suggests a **Frame rate** for your videos, accept it. Films from cameras and phones are often at 25 or 30 frames a second, and they stay smooth this way. A new warning then says that such discs have been tried on one player only.
4. Leave the ISO image box ticked: this image is what you will burn. Click the blue **Compile** button.

![The disc being made: the video that is being converted, the time left, and what has been done so far](step-compile)

When you read **Done.**, click **Diagnose the disc**. BDStyler reads the disc back with a second set of checks, which know nothing of the way it was written. Close that window when you have read the result.

## 10. Burn it

> [!NOTE]
> So far, this has been done on Windows only, with one model of burner. On macOS and Linux, no burn has been tried yet: in the window that burns, you may prefer **System tool**. It hands the image to the burning program of your system.

1. Put a blank disc in the burner. For a first try, a BD-RE is best: it can be erased and used again.
2. Click **Burn** at the top of the window, then **Burn an ISO image**, and choose the image that you have just made: `BDSTYLER.iso`, next to your project.
3. BDStyler finds the burner and the disc. Leave the settings as they are, and click the blue **Burn** button.

![The burn, with its progress and what has been done so far](step-burn)

BDStyler writes the disc, reads it all back to compare it with the image, then ejects it. Until then, do not unplug the burner, and do not let the computer go to sleep.

## 11. Put it in the player

The main menu appears by itself. Try every button, the chapters, and the key of the remote control that brings back the menu during a film.

> [!IMPORTANT]
> Only two players have read discs made with BDStyler so far, and nearly all of those discs were made by version 1. If yours behaves differently from the simulation, [tell us](guide:11-troubleshooting#getting-help): that is how the next version gets better.

## What's next

- [Burn without waste](tutorial:test-disc), before you burn copies for the family.
- [A look of your own](tutorial:look), to go further than a photo.
- [The user guide](guide:04-the-window), for a tour of the whole window.
