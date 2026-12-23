# 2. Installing BDStyler

Installing takes two steps: **BDStyler itself**, then **ffmpeg**, the free video program that BDStyler
uses and that is not included with it.

## Downloading BDStyler

Open the [latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest) and, under
**Assets**, download the file for your computer:

| Your computer | Installer (recommended) | Portable (nothing to install) |
|---|---|---|
| Windows 10 (1809 or newer) or 11, most PCs (x64) | `BDStyler-<version>-windows-x64-setup.exe` | `BDStyler-<version>-windows-x64-portable.zip` |
| Windows 11 on Arm (Snapdragon PCs…) | `BDStyler-<version>-windows-arm64-setup.exe` | `BDStyler-<version>-windows-arm64-portable.zip` |
| Mac with Apple silicon (M1 and later), macOS 13 or newer | `BDStyler-<version>-macos-arm64.dmg` | |
| Mac with an Intel processor, macOS 13 or newer | `BDStyler-<version>-macos-x64.dmg` | |
| Linux x64: Ubuntu 22.04 or Debian 12, or newer | `bdstyler_<version>_amd64.deb` | `BDStyler-<version>-linux-x64.tar.gz` |
| Linux Arm64: Ubuntu 24.04 or Debian 13, or newer | `bdstyler_<version>_arm64.deb` | `BDStyler-<version>-linux-arm64.tar.gz` |
| Android 8 or newer (arm64) | `BDStyler-<version>-android-arm64.apk` | see [BDStyler on Android](12-android.md) |

`<version>` is the number of the release, such as `1.0.0` or `2.0.0b1` (which the name of the Debian package
writes `2.0.0.b1`). Not sure which Windows you have? Open **Settings › System › About**: "System type" says
"x64-based processor" or "ARM-based processor".

> [!NOTE]
> **Coming from version 1?** Version 2.0 installs over it, replaces it and keeps its preferences. A
> project that it saves is of a newer format than version 1 can read: keep a copy of the projects that
> you still want to open there.

> [!TIP]
> `SHA256SUMS.txt`, in the same list, gives a fingerprint of each file. Checking it is optional; it proves
> that the file you downloaded is the one that was published. On Windows, in PowerShell:
> `Get-FileHash .\BDStyler-1.0.0-windows-x64-setup.exe` prints the fingerprint to compare.

## Windows

**With the installer**: double-click the `…-setup.exe` file. It asks whether to install BDStyler for you
alone (no administrator rights needed) or for all the users of the computer, and whether `.bdstyler`
projects and `.bdtemplate` templates should open with BDStyler. BDStyler then appears in the Start menu.

**Portable version**: unzip the `…-portable.zip` file anywhere (a folder of your documents, a USB key),
then start `BDStyler.exe` in the unzipped folder.

**"Windows protected your PC"**: BDStyler is not signed with a publisher certificate, which costs money
every year. Windows SmartScreen therefore warns you the first time: click **More info**, then **Run
anyway**.

**Smart App Control**: on a computer where it is turned on (Windows 11, **Windows Security › App & browser
control**), Windows refuses unsigned programs and offers no exception. BDStyler can then only be
[installed from its source code](../../../README.md#installation-from-source), which needs Python.

## macOS

Open the `.dmg` file and drag **BDStyler** into **Applications**. The first time you open it, macOS
refuses ("Apple could not verify…"): open **System Settings › Privacy & Security**, scroll down to the
message about BDStyler, and click **Open Anyway**. You only do this once.

## Linux

**Debian, Ubuntu and their relatives**: in a terminal, in the folder of the downloaded file:

```bash
sudo apt install ./bdstyler_1.0.0_amd64.deb ffmpeg
```

This installs BDStyler, with its entry in the applications menu, the `bdstyler` and `bdstyler-cli` commands,
and ffmpeg. Your file manager then opens `.bdstyler` and `.bdtemplate` files with BDStyler.

**Other distributions**: unpack the `.tar.gz` archive and start `BDStyler/BDStyler`. It uses the graphics
libraries of your desktop (OpenGL, EGL, X11 or Wayland).

> [!WARNING]
> **On a recent Linux, one more step.** On most systems newer than Ubuntu 22.04 and Debian 12 (Ubuntu 24.04,
> Linux Mint 22, Debian 13, Fedora, Arch…), BDStyler cannot use the ffmpeg of the system, because it makes
> ffmpeg load the libraries of BDStyler, which are older. The videos show **? not analyzed**, and **Check**,
> in the preferences, answers for example **✗ ffmpeg: failed (code 1)**. Until a new version corrects this
> defect, copy this command, paste it into a terminal and press **Enter**:
>
> ```bash
> mkdir -p ~/bdstyler-ffmpeg; printf '#!/bin/sh\nunset LD_LIBRARY_PATH\nexec /usr/bin/${0##*/} "$@"\n' | tee ~/bdstyler-ffmpeg/ffmpeg > ~/bdstyler-ffmpeg/ffprobe; chmod +x ~/bdstyler-ffmpeg/*
> ```
>
> The command makes a folder named `bdstyler-ffmpeg` in your home folder, with two small files that start
> the ffmpeg of the system without the libraries of BDStyler. Choose this folder in the preferences, as
> [Telling BDStyler where ffmpeg is](#telling-bdstyler-where-ffmpeg-is) explains. If you have already added
> videos, select each title and click **Analyze again** on the **Title** tab. On an Arm computer, Ubuntu
> 24.04 to 26.04, Debian 13 and Fedora 45 do not need this step; where it is not needed, it changes nothing.

## Installing ffmpeg

BDStyler needs **ffmpeg** and **ffprobe** (they come together), built with the **libx264** encoder. The
usual builds have it.

### On Windows

The simplest way, if your Windows has **winget** (Windows 11 and recent Windows 10 do): open
**PowerShell** or **Terminal** and type:

```powershell
winget install Gyan.FFmpeg
```

Otherwise, download a ready-made build linked from the [ffmpeg download page](https://ffmpeg.org/download.html)
(under "Windows EXE Files"), for example a "release essentials" or "full" zip file, and unzip it in a
folder that will stay, such as `C:\ffmpeg`. On Windows on Arm, an x64 build works too: Windows runs it
through its emulation.

### On macOS

With [Homebrew](https://brew.sh): `brew install ffmpeg`. Programs started from the Dock do not see the
folders of the Terminal, so tell BDStyler where ffmpeg is (next section): `/opt/homebrew/bin` on a Mac
with Apple silicon, `/usr/local/bin` on an Intel Mac. In the folder dialog, **Cmd+Shift+G** lets you type
the path.

### On Linux

The command given above, in the section [Linux](#linux), installs ffmpeg along with BDStyler. Otherwise:
`sudo apt install ffmpeg`, or the package of your distribution. On a recent Linux, the extra step described
in that section is needed as well. On Fedora, take the [full ffmpeg of RPM
Fusion](https://rpmfusion.org/Howto/Multimedia): the package of Fedora, `ffmpeg-free`, does not have
libx264.

### Telling BDStyler where ffmpeg is

If ffmpeg is "on the PATH" (the list of folders where the system looks for programs, which winget and apt
take care of), BDStyler finds it by itself. Otherwise, or to be sure:

1. Start BDStyler and open **File › Preferences**.
2. Under **ffmpeg and ffprobe folder**, click **Browse…** and choose the folder that contains `ffmpeg`
   (`ffmpeg.exe` on Windows). The folder of an unzipped archive is enough: BDStyler looks into its `bin`
   folder by itself.
3. Click **Check**. You should read two lines starting with ✓, such as
   **✓ ffmpeg, with libx264 — C:\ffmpeg\bin\ffmpeg.exe**. A line starting with ✗ says what is wrong.
4. Click **OK**.

Leaving the field empty means: use the ffmpeg of the PATH.

> [!NOTE]
> The **diagnosis** of a disc ([Making the disc](09-making-the-disc.md#checking-the-disc)) can also open
> the disc with **libbluray**, the library that many players and VLC use, if the ffprobe you installed
> includes it (many complete builds do). Without it, the diagnosis says so and does everything else.

## The first start

At its first start BDStyler shows its [File view](04-the-window.md#the-file-view): a **Home** page with the
first templates and, later, your recent projects. [Your first disc](03-first-disc.md) starts from there.

The **Preferences** (**File › Preferences**) also hold:

* **Appearance**: **Follow the system** (the default), which takes the light or dark mode of the system
  and changes with it, **Dark** or **Light**. **View › Appearance**, at the bottom of the window,
  changes it too.
* **Main color**: the color of BDStyler's own window, never of your disc: eight are offered, and **Other…**
  takes any color. **View › Main color**, at the bottom of the window, changes it too.
* **Use the system title bar** (Windows only): keeps the title bar of Windows instead of the one that
  BDStyler draws. It is used from the next start of BDStyler.
* **Interface language**: **Automatic (system language)**, English, French, German, Spanish or Italian.
  The new language is used from the next start of BDStyler.

## Updating and uninstalling

**Updating**: **Latest version online**, on the **Help** page of the File view, opens the page of the newest
release; compare its number with the version written on that **Help** page. BDStyler never checks by
itself, because it never goes on the network. Install the new version over the old one: your preferences,
templates and projects stay.

**Uninstalling**: as for any program of your system (on Windows: **Settings › Apps**). BDStyler keeps its
preferences, journal and your templates in a folder of its own, which uninstalling leaves in place:

| System | Folder |
|---|---|
| Windows | `%APPDATA%\BDStyler` (type it in the address bar of the File Explorer) |
| macOS | `~/Library/Application Support/BDStyler` |
| Linux | `~/.config/bdstyler` |

Delete it too if you want no trace left. Your projects and discs are wherever you saved them.

Next: [Your first disc, step by step](03-first-disc.md).
