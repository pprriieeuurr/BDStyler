+++
title = "A disc made on a phone"
summary = "Eight videos, a template, an ISO image; a computer burns it."
goal = "The year's videos, taken off the phone and put on a disc with a menu. The phone makes the disc, a computer burns it."
minutes = 20
needs = [
    "A phone or a tablet with Android 8 or newer",
    "Up to eight videos on it",
    "Its charger",
    "For the burn only: a computer with [BDStyler](page:download), a blank disc and a Blu-ray burner",
]
cover = "android"
cover_alt = "The menu of the sample disc: eight videos from one year"
+++

The family's best videos often stay on a phone. The BDStyler app for Android makes a real Blu-ray disc out of them, menu included. The phone does everything but the burn: no phone has a Blu-ray burner.

> [!NOTE]
> This has been done on one model of phone, a Galaxy S26 Ultra, with an early version of the application. Tell us if yours behaves differently.

## 1. Install BDStyler on the phone

1. On the phone, open the [download page](page:download) of this site and download the file for Android.
2. Open the file. Android asks once whether your browser may install applications: allow it, then install.

ffmpeg, which converts the videos, is already inside.

## 2. Choose your videos

Open BDStyler. Under **Disc of videos**, touch **Choose videos**, choose up to eight of them, and confirm with **OK**.

> [!NOTE]
> Many recent phones film in HDR, which BDStyler does not convert: on the disc, the colors of these videos look pale or dull. When you film for a disc, turn HDR off.

## 3. Choose a template

Under **Template**, touch the one that you want. **Memories** is made for videos that have nothing to do with each other: one button for each video, up to eight. Then touch **Prepare the disc**.

The phone looks at the videos, and tells you how much room the disc will take at the most. The work needs twice that much, for the disc and then for its image. If the phone does not have it, it says so now, not after an hour.

## 4. Write the text of the menus

1. Fill in **Name of the disc**: “Our year”, for example.
2. Look at the list of the videos, just above. The phone has put them in the order of the names of their files, and shows which one is “Video 1”, “Video 2”…
3. Under **Texts of the menus**, write the title, then the name of each button, in that order: “Snow”, “Carnival”, “The garden”…

## 5. Make the disc

1. Plug the phone in: this work asks a lot of the battery.
2. Leave **Draft mode** off. It is quick, but its discs are only for testing, never for burning.
3. Touch **Compile the disc**.

The phone needs about as long as the videos last, and often longer. You can turn the screen off or use other applications: a notification shows the progress. At the end, the phone checks the disc by itself.

## 6. Copy the image to a computer

The result is one file, an ISO image, in the `Download/BDStyler` folder of the phone. Copy it to a computer with a USB cable, a memory card or your cloud storage. A full disc is a file of up to 25 GB: the cable is the quickest way.

## 7. Burn it

> [!NOTE]
> So far, BDStyler has burned discs on Windows only. On macOS and Linux, you may prefer **System tool**, in the window that burns: it hands the image to the burning program of your system.

1. On the computer, open BDStyler and click **Burn an ISO image**, in the list on the left. If a project is open, click **File** first.
2. Choose the image that comes from the phone.
3. Put a blank disc in the burner and click the blue **Burn** button.

![The image from the phone, ready to be burned on the computer](android-burn)

BDStyler reads the disc back at the end, and compares it with the image.

## Going further on the phone

The **Projects** part of the application opens whole projects, with their menus, their titles and the settings of the disc. On a large tablet held sideways, you even get a window like the one on a computer.

From BDStyler 2.11.0, you can also select several elements at once, copy and paste them, try the menus with a remote control on the screen and make your own templates.

> [!WARNING]
> This editor has not been used on a real phone yet, and it has only been seen running on a tablet. What 2.11.0 adds to it has not been tried on a phone or a tablet at all. Keep a copy of a project before you change it there.

## What's next

- [BDStyler on Android](guide:12-android) in the user guide.
- [Burn without waste](tutorial:test-disc), to try the disc before you burn it for good.
