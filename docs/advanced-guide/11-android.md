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
   (a video above 40 frames per second counts at half its rate), and the frame rate that covers most of
   the length wins;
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
* **The Disc tab** shows three settings that the desktop interface does not show yet: the **Volume label**,
  the frame rate, and **When the disc starts**
  ([Files and settings](06-files-and-settings.md#settings-the-interface-does-not-show-yet)).

What the editor does not do, compared with the computer: select several items at once, copy and paste
between menus, the simulation, templates of your own, burning.

**Groups and guides** made on the computer ([Grouping](../user-guide/en/06-menus.md#grouping),
[Rulers and guides](../user-guide/en/06-menus.md#rulers-and-guides)) are kept as they are when the editor
saves a project, though it shows neither, and it has no ruler to make a guide with. Two things follow on the phone:
**Duplicate** on one item of a group gives a copy that is in no group, and a duplicated menu gets groups
of its own and the same guides; **Bring to front** and the other stacking commands move the one item they are given, which
can take it out of the run of its group in the stack. The computer puts the group back together the next
time you use a stacking command on it.

**The effects of the elements** ([Menus in depth](04-menus-in-depth.md#the-effects-of-the-elements)) are
set on the phone with the same fields and the same limits as on the computer: the outline and the shadow
of a text, the opacity of an image, the rotation, the gradient and the shadow of a shape. They are worked
out by the same code as on the computer (`bdstyler.core.effects`, which needs no Qt), so the editor of the
phone and the menus of a disc made on it show them as the computer does, the font aside. In the editor:

* the picture of an element is as large as what it draws and no larger — the box that it fills, which is
  not its own once a shape is turned, and what goes beyond it: a shadow, an outline, a border too wide —,
  and is laid where it belongs; the opacity of an image is applied when its picture is shown;
* the box that you drag and resize is the one by which the element is placed: for a shape turned by a
  quarter turn, the box that it fills, as on the computer;
* a drag of that box moves the element and never resizes it, as on the computer: a band turned by a
  quarter turn that is longer than the menu is high keeps its length. A width or a height typed alone
  changes that side alone: the other keeps its length, even longer than the menu. The side changed,
  typed or stepped, is made no longer than the menu: one step of **−** brings a band that stands 1920
  pixels high in a menu of 1080 to 1080;
* while a box is resized, a picture that reaches every side of its box (a shadow or an outline around
  it, a square turned by 45 degrees) has only the box stretched, and one that falls short of a side (as
  a long, thin shape at an angle that is not a quarter turn does) keeps its size about the middle of its
  box, until the element is drawn again at its new size. A step of **Rotation** away from a quarter turn
  shows the old picture in the new box for that moment;
* the **−** and **+** buttons of **Rotation** and of **Gradient angle** move by 15 degrees and go round,
  as the arrows of the computer do past 359 (345 + 15 is 0, 0 − 15 is 345); a number typed must be from 0
  to 359;
* the two offsets of a shadow, which may be negative, are typed on the keyboard of texts, asked without
  corrections nor capitals: the keyboard of numbers, as Compose asks Android for it, promises no minus
  sign. Every other number keeps the keyboard of numbers;
* **a shape turned by another angle** is drawn turned, but its frame and its handle are those of its box
  before it turns. On the computer they turn with the shape.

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
