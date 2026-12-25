+++
title = "Burn without waste"
summary = "A rewritable disc first, then the final one, read back and compared."
goal = "A disc tried on your own player before it is burned for good, and copies that you can check one by one."
minutes = 20
needs = [
    "A project that is ready: see [Your first disc](tutorial:first-disc)",
    "A Blu-ray burner",
    "A BD-RE of 25 GB, which can be erased, and a BD-R for the final disc",
    "Your Blu-ray player",
]
cover = "test-disc"
cover_alt = "The menu of the sample disc: a trip around Iceland in four videos"
+++

A BD-R is burned once and for all. A BD-RE can be erased and burned again, hundreds of times. So do as the professionals do: test on a BD-RE, then deliver on a BD-R. This tutorial also shows the checks that catch a mistake before it costs a disc.

The sample disc is a trip around Iceland, in four short videos. Short is a good idea here: a test that takes five minutes is a test that you will really do.

## 1. Read the checks

Open your project and click **Compile**. Under **Checks**, each line has a sign:

- A red circle with an exclamation mark stops everything: a video that is missing, a menu without a button. The line says what to do.
- An orange triangle is a warning: the disc can be made, but something will differ from what you may expect.
- A green check mark is good news, such as a size that fits on the disc.
- A gray “i” only informs you, for example about the quality of the videos.

![Four warnings about the frame rate, and the button that corrects them all](test-disc-checks)

Here, the four warnings say the same thing: the videos are at 25 frames a second and the disc at 23.976. The blue line offers the remedy. Click **Use 25 fps**, and the four warnings go away. A single one takes their place: discs at 25 frames a second have been tried on one player only. That is a good reason to try yours on a BD-RE first.

## 2. Make the disc, with its image

1. Leave the ISO image box ticked. The image is one file that holds the whole disc: you will burn it, and compare the discs with it.
2. Leave **Draft mode** unticked. It is quick, but its result is only good for a look on the computer, never for a disc.
3. Click the blue **Compile** button.

## 3. Diagnose it

When you read **Done.**, click **Diagnose the disc**. The diagnosis starts by itself.

![The diagnosis: what the disc holds, and the result of all the checks](test-disc-diagnosis)

BDStyler opens the disc as if it had never seen it: it counts the videos, the menus and the languages, follows the buttons, and compares everything with your project. If your ffmpeg includes libbluray, the library that VLC uses, BDStyler lets it open the disc too.

Close this window when you have read the result.

## 4. Watch it on the computer

VLC opens the disc folder or the ISO image. It is a good way to check the videos, the sound and the subtitles. Do not judge the menus there: VLC does not show every kind of Blu-ray menu. For them, use the simulation, with **F5**.

## 5. Burn the BD-RE

> [!NOTE]
> So far, this has been done on Windows only, with one model of burner. On macOS and Linux, no burn has been tried yet: in the window that burns, you may prefer **System tool**. It hands the image to the burning program of your system.

1. Put the BD-RE in the burner. Click **Burn** at the top of the window, then **Burn an ISO image**.
2. Choose the image that you have just made. It is next to your project, and it is called `BDSTYLER.iso`.
3. Leave **Speed** on **Automatic**, and **Verify the disc after the burn** ticked.
4. Click the blue **Burn** button.

A new BD-RE is formatted first, which is quick. It is then written about twice as slowly as a BD-R. The check that follows reads back everything that was written.

## 6. Try it on the player

This is the only test that counts. Sit on the sofa, remote control in hand, and go through this list:

1. The menu appears by itself, and the right button is highlighted.
2. The arrows go where you expect, and every button can be reached.
3. Each button does what it says: the video, the chapter, the language.
4. At the end of each video, the disc goes where you want it to go.
5. The key that brings back the menu works during a video.
6. The texts can be read from where you sit, and nothing is cut off at the edges.

Write down what you want to change.

What if the player does not read the disc at all? Some players do not read BD-REs: try a BD-R before you look for a mistake.

## 7. Correct it, and burn again

Change your project, and make the disc again. BDStyler does not write over the previous image: the new one is called `BDSTYLER_2.iso`, the next one `BDSTYLER_3.iso`.

Put the same BD-RE back in the burner, and burn the new image. BDStyler sees that the disc is not empty, and asks you before erasing it. On macOS only, it cannot see what a disc holds.

![Before it erases a disc, BDStyler says what the disc holds and asks you to confirm](test-disc-erase)

Every disc made on a computer is called “BDSTYLER”: make sure that this one is your previous test, then answer **Yes**. Start again as many times as you need: this disc is made for it.

## 8. Burn the final disc

Is everything right on the television? Put a BD-R in the burner, and burn the image of your last test, the one with the highest number. At the end, one line matters:

![The result of the check: the disc is identical to the image](test-disc-verified)

**Disc burned and verified: it is identical to the image.** Not one byte differs. For several discs, set **Copies**: each one is checked in the same way. So far, this has been tried on a simulated burner only.

> [!TIP]
> Keep the ISO image. In a year, put a disc in the burner, click **Burn**, then **Burn an ISO image**, choose the image and click **Verify a disc**: BDStyler reads the disc again and tells you whether it is still good. This too has been tried on a simulated burner only, and it does not work on macOS.

## 9. Tell us about your player

Only two players have read discs made with BDStyler so far, and nearly all of those discs were made by version 1. Good or bad, your result is worth a lot to the next person who has the same player. [Tell us](guide:11-troubleshooting#getting-help) its make and its model, and what worked.

## What's next

- [Burning](guide:10-burning) in the user guide: which discs to buy, why 2×, and every setting.
- [The burn failed](guide:11-troubleshooting#the-burn-failed): what to try next.
- [What was tried, and on what](advanced:10-compatibility-and-limits#what-was-tried-on-what): the players, the burner, the systems.
