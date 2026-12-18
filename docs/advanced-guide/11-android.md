# 11. Android in depth

The Android application makes the same discs as the computer, with the same core: the plan, the encoding,
the PGS writer, the ISO image and the judges are the code of the desktop application, run on the phone.
Only the interface and the drawing differ. The [user guide](../user-guide/en/12-android.md) tells how to
use it.

## How it is made

* **The interface** is written in Kotlin with Jetpack Compose. It calls the Python core through a bridge,
  each call answered in JSON (the pictures of the editor, in pixels).
* **The core** is BDStyler's Python package, embedded by [Chaquopy](https://chaquo.com/chaquopy/), with
  `bdmvkit` and `udfkit`. Qt is not there.
* **The drawing** of the menus and subtitles, which Qt does on a computer, is done in pure Python
  (`bdstyler.raster`), with a single family of fonts embedded in the application, Liberation Sans. The
  menus and subtitles of a disc made on a phone are therefore drawn with that font, whatever font the
  project names.
* **ffmpeg and ffprobe** are built for the application from pinned sources: ffmpeg 9.0.3 with x264, linked
  so that they need only what every Android has. Android runs programs only from the folder of the native
  libraries of an application: the APK carries them as `libffmpeg.so` and `libffprobe.so`, and the
  application links them as `ffmpeg` and `ffprobe` in a folder at the head of its `PATH`, again at each
  start (that folder changes with each update).
* **The compilation** runs in a foreground service, with a notification, so that it goes on with the screen
  off and while other applications are used. Its type is "special use": the types that would fit
  otherwise (data sync, media processing) are stopped by Android after six hours, less than some
  compilations take on a phone.

The application needs Android 8 or newer and a 64-bit Arm processor (`arm64-v8a`).

## The quick disc

**Disc of videos** fills a template with videos of the phone, as the computer does when videos are added to
a template and the empty slots removed:

1. the videos (up to eight) are analyzed with ffprobe, then fill the slots of the template in the order of
   their names;
2. the slots left empty are removed, with the buttons that led to them, and so are the buttons that ask a
   video for a chapter it does not have;
3. the frame rate of the disc is chosen from the videos: each one gets the closest frame rate of a disc
   (a video above 40 frames per second counts at half its rate, as many times as it takes), and the frame
   rate that covers most of the length wins; a video filmed at exactly 24 frames per second gets 23.976,
   the only one a disc has near it ([the frame rate of the disc](02-video-and-audio.md#the-frame-rate-of-the-disc));
   the quick disc is a 1080 disc, as a new project is;
4. the project is saved in a working folder, and the phone shows what the disc will hold, what prevents
   it and what degrades it, with the texts of its menus to change;
5. the disc and its ISO image are compiled, then checked by the judges against the plan; only the image
   is kept, in `Download/BDStyler`.

## The project editor

The editor opens and saves the same `.bdstyler` files as the computer. Its changes are made on the model
alone, one operation each, and undone by going back to a copy made before.

* **Paths**: each path read from the file is written back as it was, so that the file still works on the
  computer: a video found elsewhere on the phone keeps, in the file, its path for the computer. A new path
  is written as the computer writes it, relative inside the folder of the project.
* **Files the application cannot open where they are** (given by some applications, or from a cloud
  folder) are copied into `Download/BDStyler/Media`, under the same name (in a folder `2`, `3`… if
  another file already has it), so that the project keeps the name of the file.
* **Missing files**: a project copied from a computer lists the files not found on the phone; **Find them
  on this phone** looks for them by their names.
* **Recovery**: while a project has unsaved changes, a copy is kept in the storage of the application, from
  which they come back (**Resume**) if Android stops the application.
* **The Disc tab** shows a setting that the desktop interface does not show yet, the **Volume label**
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)), and **When the
  disc starts**: the main menu, any menu or any title. On a computer, the **Play when the disc starts** box
  of a title does the same for a title
  ([Menus in depth](04-menus-in-depth.md#main-menu-first-play-and-top-menu)). The frame rate, the video
  format and the **AC-3 bit rate** are in the **Compile disc** dialog of the computer too.
* **Video format (720p, experimental)**: the Python engine of the editor already does what the **Compile
  disc** dialog of the computer does ([720p discs](02-video-and-audio.md#720p-discs-experimental)):
  `set_disc` takes a `video_format` (`1080` or `720`), moves the frame rate to the rate of the same
  cadence in the new format (25 becomes 50, 29.97 becomes 59.94) and converts every menu, all in one
  undo step; `set_disc` refuses a frame rate that the format of the disc does not have; `set_menu`
  takes a `resolution` only to convert a menu to the size of the disc, and refuses any other size.
  `choices` lists the formats (`video_formats`) and the rates of each (`frame_rates_1080`,
  `frame_rates_720`; `frame_rates` stays the 1080 list). The **Disc** tab shows it as a **Video format**
  row, above the **Frame rate** one, whose list is the one of the format chosen (23.976, 25 and 29.97 on
  1080; 23.976, 50 and 59.94 on 720): choosing 720p moves the rate and converts the menus in one step, as
  on the computer, and the entry of the list says that the format is experimental. Nothing of 720p has been
  tried on a phone; a 720p disc at 50 fps, made on a computer, was played in part on one player (the checklist
  has not been run).
* **The Titles tab** has the same **Deinterlacing** choice as the computer (automatic, never, always, and the
  experimental **Native 1080i**), in the same words. The deinterlacer is the `bwdif` filter of the ffmpeg of
  the application, and the interlacer that builds the fields of a progressive video at twice the rate of the
  disc is its `interlace` filter; the ffmpeg is built with the GPL filters (`--enable-gpl`, no filter turned
  off): the CI checks that the build lists both, through qemu. No phone has run them yet, so the choice is as
  untried there as the rest of the editor.
* **The sound of each audio track and the AC-3 bit rate (#7, experimental)**: under the language of each audio
  track, the **Titles** tab has a **Sound on the disc** choice with the two values of the computer, in the
  same words (**Converted to AC-3 if needed**, **Original sound (experimental)**), what the track becomes on
  the disc (the text of the **On disc** column, in full: the desktop pane is narrow and abbreviates it), the reason when the original sound cannot be kept, and, when
  it is asked for, a note that nothing of it has been tried on a player. The choice is not offered for a track
  that is not ticked. `set_audio` takes an `audio_mode` (`auto` or `keep`; another value is refused and changes
  nothing) next to `enabled` and `language`, and `choices` lists the modes (`audio_modes`) and the rates
  (`ac3_bit_rates`); the **Disc** tab has an **AC-3 bit rate** row, `set_disc` taking an `ac3_bit_rate`. The
  plan and the writer are those of the computer, so a disc made on a phone keeps a DTS or an LPCM sound as a
  computer does ([Keeping the original sound](02-video-and-audio.md#keeping-the-original-sound-experimental)).
  The build script of the ffmpeg of the application turns no encoder, decoder or parser off
  (`android/ffmpeg/build.sh`), so the `pcm_bluray` encoder and the decoders of the sounds that are kept are
  in it, and the CI lists them through qemu next to the filters above; the refusal of 7.1 at 24 bits does not
  depend on the ffmpeg of the phone. No phone has compiled a disc that keeps its sound.
* **The loudness of the disc (#11, since 1.3.0)**: the **Disc** tab has a **Normalize the volume (-23 LUFS)**
  row after the **AC-3 bit rate** one, with the two choices of the computer (`choices` lists them as
  `normalize_loudness_options`, `off` and `on`, in the words of the interface), and a note under the
  settings that says what the setting does, since a phone has no tooltip. `set_disc` takes a
  `normalize_loudness` of `on` or `off`; any other value is refused (`EditError`) and changes nothing, and
  the state carries it as `disc.normalize_loudness`, with the same two values (the project file keeps a
  boolean, [Project file](../reference/project-file.md)). It is one undo step. The **Sound on the disc**
  text of an AC-3 track that would be copied says that it is **encoded again to set the volume** once the
  setting is on, as the plan does. The plan and the writer are those of the computer, so a phone that
  compiles a project with the setting measures each sound with `ebur128`, the filter of its own ffmpeg, then
  applies a constant gain, as a computer does ([Loudness normalisation](02-video-and-audio.md#loudness-normalisation)).
  **No phone has measured or compiled a sound this way**: the CI of the application lists neither the
  `ebur128` filter nor the `volume` one of the ffmpeg it builds, as it does the filters above.
* **The look of the subtitles (#10, since 1.5.0)**: the **Disc** tab has a **Subtitle outline** and a
  **Subtitle margin** row with the choices of the computer (`choices` lists them as `subtitle_outlines` and
  `subtitle_margins`), and a **Box behind the subtitles (experimental)** switch (`subtitle_box_options`,
  `off` and `on`) with a note that says it is experimental and why, since a phone has no tooltip. Each
  one is a `set_disc` field, one undo step, a wrong value refused (`EditError`) with nothing changed. The
  **Titles** tab gives each subtitle track drawn from a text a **Letter color** and a **Letter size**
  (`subtitle_track_colors` and `subtitle_track_sizes`, the first entry being the disc's: `op_set_subtitle`
  takes a `color` and a `size`, `""` clears one, one undo step); a PGS track that the disc copies shows them
  disabled with the sentence that says why. The pictures are drawn by the renderer without Qt
  ([The look of the subtitles](03-subtitles.md)), which gives the same box, outline and margin as the
  computer's. **The font is not editable here**: a project made on a computer that names a family keeps it
  when the phone saves it, the **Disc** tab says so (`disc.subtitle_font` is in the state and `set_disc`
  refuses it), and the phone draws every subtitle with **Liberation Sans**, the four files that the
  application bundles; its checks give the list `("Liberation Sans",)` as the families of the device, so a
  font chosen on a computer is reported as missing on the phone, as on a computer that lacks it. **There is
  no preview on the phone**: the renderer without Qt takes about 0.1 to 0.2 s for a screen of two lines on a
  PC and a phone several times that, and a preview would need a call off the interface thread, a PNG and an
  image to show it, which this release does not do. None of it has been tried on a phone, and the look
  itself has not been tried on a player.

What the editor does not do, compared with the computer: select several items at once, copy and paste
between menus, the simulation, templates of your own, burning.

**Groups and guides** made on the computer ([Grouping](../user-guide/en/06-menus.md#grouping),
[Rulers and guides](../user-guide/en/06-menus.md#rulers-and-guides)) are kept as they are when the editor
saves a project, though it shows neither, and it has no ruler to make a guide with. Two things follow on the phone:
**Duplicate** on one item of a group gives a copy that is in no group, and a duplicated menu gets groups
of its own and the same guides; **Bring to front** and the other stacking commands move the one item they are given, which
can take it out of the run of its group in the stack. The computer puts the group back together the next
time you use a stacking command on it.

> [!WARNING]
> The editor has not been used on a phone yet: keep a copy of a project before you save over it on the
> phone.

## The sample disc

**Compile a sample disc** makes a film of four seconds (a test pattern and a 440 Hz tone) with French
subtitles, accents and italics included, analyzes it, compiles a disc with a menu and its ISO image — the
real encoding, not a draft —, then checks it with the judges. The same runs on a computer:

```text
python -m bdstyler_android.sample_disc FOLDER
```

It prints its result as JSON, and fails if the disc is not right. The continuous integration runs it with
the ffmpeg of the application, through qemu.

## Building the application

The application is a Gradle project in `android/`. It needs JDK 17, the Android SDK (`ANDROID_HOME`) and
Python 3.15:

```powershell
cd android
.\gradlew :app:assembleDebug
```

The APK is in `android/app/build/outputs/apk/debug/`. Its ffmpeg and ffprobe are built by
`android/ffmpeg/build.sh`, on Linux or macOS with the Android NDK 29, from the commits that the script pins;
without them, the application builds all the same and says that ffmpeg is missing. The sources of ffmpeg
and x264 that a release carries are attached to it, since both are under the GPL.

Next: back to the [contents](README.md).
