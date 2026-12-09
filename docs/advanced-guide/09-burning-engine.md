# 9. The burning engine

BDStyler burns an ISO image itself, with the SCSI commands of optical drives (MMC). The same engine works on
Windows and on Linux, through the way each system carries those commands; on macOS, it hands the image to
the burning tool of the system and follows it.

> [!IMPORTANT]
> The engine was tried on **Windows only**, with **one** burner: an LG BU40N (HL-DT-ST) on USB, with 25 GB
> BD-R and BD-RE discs of media code `CMCMAG-BA5`. Linux and macOS were never tried on a burner, and no
> dual-layer disc (50 GB) was ever burned.

## A BD-R, step by step

A blank BD-R is written from its first sector to the last one of the image, in one go, then closed for
good: the *sequential recording* of recordable Blu-ray discs, the only one that every player reads.

1. **The drive is taken** from the other programs for the time of the burn.
2. **The disc is examined**: a BD-R, blank, large enough for the image.
3. **The speed is asked** (SET STREAMING), and the eject button of the drive is locked.
4. **The image is written**, 32 sectors per command — one error-correction block of a Blu-ray disc —, from
   the address that the drive gives (the *next writable address*). A drive whose buffer is full answers
   "long write in progress" (sense `2 04 08`): the same sectors are sent again.
5. **The disc is closed**: the buffer of the drive is flushed (SYNCHRONIZE CACHE), the track is closed,
   then the disc is finalized (CLOSE TRACK SESSION): nothing can be added, and any reader takes it. The
   drive is then asked whether the disc is closed indeed.
6. **The disc is read back** in full and compared with the image, byte by byte (unless the verification is
   turned off).
7. **The button is unlocked**, the tray opens (unless asked not to), and the drive goes back to the other
   programs.

No formatting, no spare area, no mode page: a BD-R needs none, and libburn and growisofs do the same.
There is no "simulated burn" either: a BD-R drive has no such mode.

## A BD-RE

A BD-RE is written over, as often as wanted, from its first sector:

* **a new BD-RE** is formatted first (FORMAT UNIT), with the spare areas that replace defective blocks, of
  the size that the drive proposes, and a quick certification, as `dvd+rw-format` asks by default. A drive
  that offers only a full certification — as the drive of the trials does — is asked for none (a full one
  checks the whole disc for about an hour), then for the full one if it refuses; the drive's own full format
  comes last;
* **a BD-RE that holds something** is burned only once you agree (**Erase the disc?** in the dialog,
  `--overwrite` on the command line). What it holds is named from its volume descriptors: a UDF disc from
  the anchor at sector 256, an ISO 9660 disc from sector 16. A disc whose sectors 0, 16 to 19 and 256 hold
  only zeros is empty; a disc that cannot be read there is taken to hold something, so that it is never
  erased unasked;
* the sectors are written in whole error-correction blocks, the last one completed with zeros, and the disc
  is **not closed**: the buffer is flushed, and the disc is read back.

A burn of a BD-RE that fails or stops leaves a disc that can be burned again.

## Speeds, and what the trials taught

**Automatic**, the default speed, is the fastest speed of the drive up to **2×**. At 2×, a full BD-R takes
about 45 minutes to write, then the verification reads it all again; a BD-RE is written about twice as
slowly.

The careful speed comes from the trials on the BU40N (December 2026):

* before its first sector, a drive adjusts its laser to the disc: the first write takes about half a
  minute, and nothing is wrong;
* at its top speed, the drive answered "done" to the closing of the session after two minutes, and had
  recorded nothing; then it did not answer at all when asked to go on. Hence the careful speed, the
  question after the closing, and a closing asked again at the slowest speed when the answer is no;
* asked for 4×, it refused the first sector of three BD-R ("write error", sense `3 0C 00`) while still
  calling them blank. Written again at once at 2×, one took 40 minutes to close and differed from the image
  at sector 16, another could not be read at sector 0, and the closing of the third was stopped after 23
  minutes, the drive no longer answering. So a BD-R whose first write fails is **not written again**: you
  are told to take a new disc. A BD-RE, which can be written over, is tried again at the slowest speed;
* at the careful speed, discs of 313 MB took less than two minutes: half a minute before the first
  sector, a quarter of a minute to finalize; the drive read each closed disc at once, and the system
  mounted it as soon as the drive was released.

**Stopping** a burn (**Stop the burn**, Ctrl+C) while it writes loses a BD-R: its session is closed
properly, so that the drive does not find a half-open disc next time, but the disc cannot be completed.
Stopped before the first sector, the disc is as it was.

## On each system

| | Windows | Linux | macOS |
|---|---|---|---|
| Commands | `IOCTL_SCSI_PASS_THROUGH_DIRECT` | `ioctl(SG_IO)` on `/dev/sr0`, `/dev/sr1`… | `hdiutil burn` |
| Rights | any user of the session, no administrator | write access to the device (desktops give it to who sits at the machine; elsewhere the group `cdrom` or `optical`) | those of `hdiutil` |
| The drive is taken by | locking and dismounting its volume, then `IOCTL_CDROM_EXCLUSIVE_ACCESS` | opening it with `O_EXCL`, after unmounting its disc with `udisksctl` | the burning engine of macOS |
| Sleep | prevented during the burn | prevented with `systemd-inhibit`, when it is there | — |
| Tried on a drive | yes | no | no |

* **Windows**: the drive is opened by its device interface path, not by its letter (a letter opens a file
  system, and the driver then refuses to lock the drive). Windows drops the locks by itself when BDStyler
  closes, even after a crash: no drive stays locked. The data of each command lie in memory aligned on a page,
  which the pass-through requires.
* **Linux**: the device is opened without waiting for a disc (`O_NONBLOCK`), which a blank disc needs.
  Unmounting fails while files of the disc are open.
* **macOS**: BDStyler starts `hdiutil burn` with `-puppetstrings` and shows its progress in its own window.
  The disc is not examined beforehand (hdiutil does it itself), so the dialog cannot say what the drive
  holds; a rewritable disc that holds data is erased (`-erase`) only when you asked for it. Stopping sends
  Ctrl+C to hdiutil, and ends it if it does not obey.

## The system's burning tool

**System tool…** in the dialog, or `bdstyler-cli burn --system-tool IMAGE`, hands the image to the burning
program of the system instead:

* **Windows**: Windows Disc Image Burner (`isoburn.exe`), opened on the image: choose the burner there and
  click **Burn**;
* **Linux**: Brasero, K3b or Xfburn — the one of the desktop first —, opened on the image;
* **macOS**: `hdiutil burn` in a Terminal window, which **burns at once** if a disc is in the drive:
  BDStyler asks you first.

BDStyler starts the program and does not follow it: the burn goes on if BDStyler closes, and Ctrl+C in the
terminal of `bdstyler-cli` does not reach it. The program is started with the environment of the system,
not that of the packaged BDStyler (whose own libraries would not suit it). This way was never tried on a
burner either.

## The simulated drive

The tests burn on a drive that exists in memory only, `SimulatedDrive`: it answers, byte for byte, what
the BU40N answered during the trials, and keeps the rules of a real BD-R (a sector is written once, at the
next writable address; a closed session takes nothing more). It can be asked to fail in every way the
trials met: a full buffer, a sector that cannot be written or read, a sector that reads back differently,
a drive held by another program, a closing answered and not recorded, a write never answered, a disc that
reads only once it is loaded again. The screenshots of the burn dialog are taken on it too.

Next: [Compatibility and limits](10-compatibility-and-limits.md).
