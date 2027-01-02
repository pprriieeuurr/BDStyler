# BDStyler user guide

This guide is for everyone, and assumes nothing: you have videos (a film, a wedding, holidays, a
concert…) and you would like a **Blu-ray disc** that a living-room player reads, with a menu that you
designed (since 2.6.0, such a disc can also be made on a DVD, as an experiment:
[AVCHD discs on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental)). You do not need to know how a
Blu-ray works inside: the guide explains each word the first time it comes up, and the
[glossary](13-glossary-and-faq.md#glossary) gathers them all.

The guide follows **BDStyler 2.14**, whose window, new in 2.0, is the same on Windows, Linux and macOS
([the window](04-the-window.md) shows its parts). Version 2.1 makes the same discs as version 1.6, but
for the effects of the menus (outlines, shadows, gradients, turned shapes, translucent images)
([how to get it](02-installing.md#downloading-bdstyler)). The
[pop-up menu of a title](05-videos-and-titles.md#pop-up-menu) is new in 2.4.0 (experimental).

New in 2.14.0: with **Original sound**, a
[TrueHD is copied](05-videos-and-titles.md#the-sound-of-a-track-converted-or-the-original) as it is, Dolby
Atmos included, with an AC-3 core that BDStyler adds to it (experimental, tried on no set-top player).

New in 2.13.0: the label of a button can have an [outline and a shadow](07-buttons.md#the-outline-and-the-shadow-of-the-label),
a template can be [applied to the project that is open](06-menus.md#giving-your-project-the-menus-of-a-template),
chapters can be [read from a file](05-videos-and-titles.md#chapter-files) and a menu can
[do something after a set time](06-menus.md#what-happens-after-a-menu) (experimental); **Left** and **Right**
also go from one row of a grid of buttons to the next. Nothing new in 2.13.0 has been tried on a set-top player.

New in 2.12.0: [**Add an empty slot**](05-videos-and-titles.md#adding-an-empty-slot) gives a project
more video slots than it has videos, for a template of your own (tried by automated tests only).

New in 2.11.0: a button can [play titles in a row](07-buttons.md#playing-titles-in-a-row) and
[choose sound and subtitles by their language](07-buttons.md#choosing-by-language). The
[Resume button](07-buttons.md#the-resume-button-experimental),
[photo slideshows](05-videos-and-titles.md#photo-slideshows-experimental) and the
[import of a DVDStyler project](04-the-window.md#importing-a-dvdstyler-project-experimental) are new and
experimental. Nothing new in 2.11.0 has been tried on a set-top player. The [Android editor](12-android.md)
gains the selection of several elements, copy and paste, the simulation and your own templates, none of them
tried on a phone or a tablet yet.

> [!IMPORTANT]
> BDStyler is young. Its discs are checked by independent software, but **only two set-top players have
> played them so far** (an LG BD350 and a Panasonic DP-UB150). Before you burn a disc that matters, read
> [what has been tried](../../advanced-guide/10-compatibility-and-limits.md), and try a
> [rewritable disc](10-burning.md#which-disc-to-buy) first if you can.

## Contents

1. [What BDStyler does](01-what-bdstyler-does.md): a disc with menus, what you need, the words to know.
2. [Installing BDStyler](02-installing.md): Windows, macOS, Linux, and ffmpeg, which BDStyler needs.
3. [Your first disc, step by step](03-first-disc.md): from your videos to a burned disc in one sitting.
4. [The window](04-the-window.md): the toolbar, the panes, the File view, every button, and importing a
   DVDStyler project.
5. [Videos and titles](05-videos-and-titles.md): adding videos, the pop-up menu of a title, chapters,
   audio tracks, subtitles, photo slideshows.
6. [Menus](06-menus.md): backgrounds, texts, pictures, shapes, music, colors, arranging things.
7. [Buttons](07-buttons.md): what a button does, how it looks, and how the remote moves between them.
8. [Trying your disc on the screen](08-trying-the-disc.md): the simulation of the remote control.
9. [Making the disc](09-making-the-disc.md): compiling, and checking what was made.
10. [Burning](10-burning.md): the discs to buy, the burner, how to burn safely, several copies, and checking
    a disc afterwards.
11. [When something goes wrong](11-troubleshooting.md): the usual problems and their solutions.
12. [BDStyler on Android](12-android.md): a disc of your phone's videos, and the project editor.
13. [Glossary and questions](13-glossary-and-faq.md).

## Other documents

* The [advanced guide](../../advanced-guide/README.md) is for those who want to know exactly what goes
  on the disc, script BDStyler on the command line, or adjust things the interface does not show.
* The [reference](../../reference/README.md) lists every command, keyboard shortcut and check message.
* The [documentation home](../../README.md) lists everything else, the documents for developers included.

## Conventions

* **Bold** words are what you see on the screen: a button, a tab, a menu, a field.
* **File › Preferences** means: click **File**, at the top of the window, then **Preferences** in the list on
  the left of the [File view](04-the-window.md#the-file-view). **View › Grid** means: click **View**, at the
  bottom of the window, then **Grid**.
* Keyboard shortcuts are written for Windows and Linux (**Ctrl+S**). On a Mac, use **Cmd** where they
  say **Ctrl**.
