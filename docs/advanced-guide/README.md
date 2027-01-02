# BDStyler advanced guide

This guide is for readers who want to know exactly what BDStyler puts on a disc and why, and to drive it
beyond its windows: the encoding, the menus as a player sees them, the checks, the burning engine, the
files that BDStyler reads and writes, the command line, and the limits of what it does. It assumes the
[user guide](../user-guide/en/README.md), which walks through the interface step by step, and does not
repeat it.

Everything here describes **BDStyler 2.14**, whose discs are those of 1.6.0, but for the effects of the menus,
the pictures, frames and shapes of the buttons, since 2.4.0, the pop-up menus, since 2.5.0, what Kodi needs
(the menu clips, large button pictures, the first milliseconds of a sound), since 2.6.0, the discs on DVD and,
since 2.11.0, for the projects that use them, titles played in a row, sound and subtitles chosen by their
language, resuming playback (experimental) and photo slideshows (experimental), since 2.13.0, for the
projects that use them, the outline and shadow of button labels and what follows a menu after a set time
(experimental), and since 2.14.0, where the original sound is asked, the copy of a TrueHD with an AC-3 core
(experimental). When a behavior comes from
a trial on real hardware, the guide says so and names the hardware; when nothing was tried, it says that
too.

## Contents

1. [How a disc is built](01-how-a-disc-is-built.md): from the project to the `BDMV` folder and the ISO
   image; the files of the disc; menus, buttons and remembered tracks as HDMV commands.
2. [Video and audio](02-video-and-audio.md): the encoding, the three qualities, the frame rate of the
   disc, the copy without re-encoding, chapters found in the picture and the sound, what becomes of each
   sound track, and the video of a photo slideshow.
3. [Subtitles](03-subtitles.md): the sources, how text is drawn, the PGS stream, the tracks shown at
   start and those chosen in a menu.
4. [Menus in depth](04-menus-in-depth.md): what a menu becomes on the disc, the palette of the buttons,
   navigation, actions, music, a video behind a menu, and the pop-up menu of a title.
5. [Templates](05-templates.md): the built-in templates, slots, `.bdtemplate` files.
6. [Files and settings](06-files-and-settings.md): the project file, the import of a DVDStyler project
   (experimental), the preferences, the configuration folder, the recovery copies, the journal, and the
   settings that the interface does not show yet.
7. [The command line](07-command-line.md): `bdstyler-cli`, for scripts.
8. [Checks and diagnosis](08-checks-and-diagnosis.md): what is checked before, during and after a
   compilation, and what no check can prove.
9. [The burning engine](09-burning-engine.md): how BDStyler burns a BD-R, a BD-RE or a DVD
   (experimental) on Windows, Linux and macOS.
10. [Compatibility and limits](10-compatibility-and-limits.md): what was tried, on what, and what
    BDStyler does not do.
11. [Android in depth](11-android.md): the application, its files and its limits.

The [reference](../reference/README.md) lists every command, keyboard shortcut and message of the checks,
and the fields of the project file one by one.

## For developers

* [ARCHITECTURE.md](../ARCHITECTURE.md): the source tree, the role of each module, the design decisions
  and the tests.
* [BLURAY_MENUS.md](../BLURAY_MENUS.md): how interactive Blu-ray menus can be made, and why BDStyler makes
  them the way it does.
* [SPIKE_BDMVKIT.md](../SPIKE_BDMVKIT.md): the trial of `bdmvkit` and `udfkit`, the two libraries that
  write the disc and its image, with measurements.
* [QUALIFICATION.md](../QUALIFICATION.md): the qualification disc, the trials on real hardware and their
  results.
* [CONTRIBUTING.md](../../CONTRIBUTING.md): reporting a problem, testing on a player, translating,
  changing the code.

## Conventions

* Paths are written with `/`; on Windows, `\` works as well.
* `bdstyler-cli` is the command line; [chapter 7](07-command-line.md) says where it is on each system.
* Commands are given for PowerShell on Windows; in a Unix shell they are the same, but for the paths.
* The names of fields and values (`video_quality`, `"fit"`) are those of the project file
  ([reference](../reference/project-file.md)).
