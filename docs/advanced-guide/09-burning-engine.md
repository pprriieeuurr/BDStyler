# 9. The burning engine

BDStyler burns an ISO image itself, with the SCSI commands of optical drives (MMC): on a BD-R, a BD-RE and,
since 2.6.0, a recordable DVD (experimental, [below](#a-dvd-kind-by-kind-experimental)). The same engine works
on Windows and on Linux, through the way each system carries those commands; on macOS, it hands the image to
the burning tool of the system and follows it.

> [!IMPORTANT]
> The engine was tried on **Windows only**, with **one** burner: an LG BU40N (HL-DT-ST) on USB, with 25 GB
> BD-R and BD-RE discs of media code `CMCMAG-BA5`. Linux and macOS were never tried on a burner, and no
> dual-layer disc (50 GB) was ever burned. **No DVD was ever burned with it**: the DVD was checked against a
> simulated drive only.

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

## A DVD, kind by kind (experimental)

Since 2.6.0 the engine also burns **DVD+R, DVD+R DL, DVD+RW, DVD-R and DVD-RW**, in any drive that writes
DVD, a Blu-ray burner or not. **No real DVD was ever burned with it**: the sequences are those of MMC-5,
compared with what growisofs and libburn send (their code is not used), and tried on the simulated drive only,
which follows the same rules. For a first try, take a rewritable disc (DVD+RW or DVD-RW). A DVD-R DL (use a
DVD+R DL instead), a DVD-RAM, a DVD+RW DL and a CD are not burned (on macOS, where `hdiutil` burns, BDStyler
cannot see the disc and so cannot refuse them).

As for a BD, the drive is taken, the disc examined, the speed asked (SET STREAMING) and the eject button
locked, and the disc is read back and compared at the end. The image is written 16 sectors per command at most,
one error-correction block of a DVD, its last block completed with zeros. Who made the disc is read with READ
DISC STRUCTURE (the ADIP information of a DVD+, the lead-in of a DVD-).

* **DVD+R**: written from its first sector, then closed: the buffer is flushed (SYNCHRONIZE CACHE), then CLOSE
  TRACK SESSION closes the track, then the disc (function 110b, or 101b if the drive refuses that one), and the
  drive is asked whether the disc is closed indeed, as for a BD-R.
* **DVD+R DL**: the same, closed with function 101b only.
* **DVD+RW**: written over. A new one is formatted while it is written (FORMAT UNIT, format 26h, in the
  background; a format that was stopped is restarted). After the last sector, the buffer is flushed, then CLOSE
  SESSION stops the format and writes the lead-out, so that other drives can read the disc. One that holds data
  is written over once you agree, as a BD-RE is.
* **DVD-R**: written in one go (*disc-at-once*). The write parameters mode page (05h) is read (MODE SENSE) and
  set (MODE SELECT): one data track, disc-at-once, no further session, with buffer underrun protection when
  the drive has it. Then come the speed, SEND OPC INFORMATION if the disc holds no laser calibration yet, and
  RESERVE TRACK for the whole image. The drive closes the disc when its buffer is flushed: no CLOSE TRACK
  SESSION is sent.
* **DVD-RW**: written like a DVD-R. One that is not blank, or was formatted to be written over (*restricted
  overwrite*), is blanked first (BLANK, the quick one); you are asked first if it holds something.

**Stop** while a DVD-RW is blanked or a DVD+RW is formatted takes effect once that step ends. A DVD+R or a
DVD-R whose writing has begun is lost (a DVD+R is closed as it is, never completed); a rewritable disc can be
burned again. On a DVD-R, a stop after the track was reserved, before the first sector, may leave the disc
unusable: the message says so.

**A Blu-ray image on a DVD** is not an AVCHD disc, and few players are likely to read it there. Before such a
burn, BDStyler reads the version of `/BDMV/index.bdmv` in the image (`burn/image_kind.py`: `0200` or `0300`
is a Blu-ray, `0100` AVCHD): the dialog asks **Burn it anyway?**, the command line warns and burns. On macOS,
which does not say what disc is in the drive, nothing is said.

## Speeds, and what the trials taught

**Automatic**, the default speed, is the fastest speed of the drive up to **2×** on a Blu-ray disc and **4×**
on a DVD (1× is 4.5 MB/s on a BD, 1.385 MB/s on a DVD). At 2×, a full BD-R takes about 45 minutes to write,
then the verification reads it all again; a BD-RE is written about twice as slowly. The 4× of a DVD is the
speed that players are usually said to read best; it was never tried.

The careful speed comes from the trials on the BU40N (December 2026):

* before its first sector, a drive adjusts its laser to the disc: the first write takes about half a
  minute, and nothing is wrong;
* at its top speed, the drive answered "done" to the closing of the session after two minutes, and had
  recorded nothing; then it did not answer at all when asked to go on. Hence the careful speed, the
  question after the closing, and a closing asked again at the slowest speed when the answer is no;
* asked for 4×, it refused the first sector of three BD-Rs ("write error", sense `3 0C 00`) while still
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
  Ctrl+C to hdiutil, and ends it if it does not obey. A DVD goes the same way (never tried); without a speed
  asked, hdiutil gets `-speed 2`, on a DVD too.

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

## Checking a disc without writing

**`bdstyler-cli burn --verify-only IMAGE`** ([The command line](07-command-line.md#--verify-only-check-a-disc-without-burning))
reads a disc that was burned before and compares it with its image. The read-back that ends a burn and this
check are **one and the same loop** (`burn/readback.py`): the same chunks (32 sectors at most), the same
comparison, the same messages. They differ in what surrounds it:

1. **The drive is taken** as for a burn, and the disc is examined: the burner waits up to 40 seconds for
   the disc to be ready, as for a burn.
2. **The capacity is asked** (READ CAPACITY). A disc that reports **no sector** is blank: *there is nothing
   to verify*. A disc **smaller than the image** is not the disc of this image, and is said so. A disc
   whose capacity cannot be asked is read all the same: the first read tells. A rewritable disc may be larger
   than the image (a BD-RE is as large as its whole formatted area): it is compared on the image's sectors
   only. When the disc holds more than the image and the padding of its last 32-sector block, the verdict says
   what was compared and what the disc holds (`VerifyReport.disc_size`, the same words for a burn's read-back
   and for this check), instead of "identical to the image": the rest of the disc was not read.
3. **The eject button is locked** for the time of the reading, and unlocked at the end.
4. **The disc is read from sector 0** to the last sector of the image, and compared: a disc that was burned
   from an image, BD or DVD, holds it from its first sector.
5. **The disc is ejected** unless asked not to, and a disc that differs stays in the drive.

**No remedy is tried.** After a burn that has just been written, the read-back may spin the disc up again,
or load it again, when the drive cannot read its first sectors: the disc was written a minute before, and
that failure is probably the drive's. For a disc that you bring, a failure at the first sector is probably
the disc's, and the check says so (*take it out, put it back, then check again*) instead of moving a disc
that BDStyler did not write. For the same reason a difference found is never "explained away": the answer
is the first sector that differs, as for a burn.

**Stopping** (Ctrl+C, or **Stop** in a dialog) ends the reading at the next chunk: nothing was written and
the disc is as it was. A check that is stopped says so (*nothing was written, the disc was not touched*), so that it is not
mistaken for a burn that was stopped.

**What it sends, and never more**: TEST UNIT READY, INQUIRY, GET CONFIGURATION, READ CAPACITY, READ DISC
STRUCTURE (the identification of the disc), PREVENT/ALLOW MEDIUM REMOVAL, READ(10) and, to eject, START
STOP UNIT. Never WRITE(10), FORMAT UNIT, SYNCHRONIZE CACHE, CLOSE TRACK SESSION nor SET STREAMING: a test
runs the check on a simulated drive and fails if one of those commands appears in what it received.

**macOS** has no such command: `hdiutil` verifies a disc only while it burns it. The check is refused with
a message that says so, and nothing is started.

**In the dialog**, the **Verify a disc** button runs the same check, `backend.verify(image, drive,
context, eject=…)`, in a worker thread of its own (`VerifyWorker`, `gui/burn_workers.py`, a sibling of
`BurnWorker`: the same signals for the progress, the end, the stop and the defect). The ejection is the
box of the dialog (**Eject the disc at the end**). What the dialog adds is the rule for offering it
(`BurnDialog.verify_obstacle`): an ISO image (a folder's image is gone), a drive that was found, and a
disc that has been looked at and holds something (`NOT_BLANK`, a closed BD-R or DVD, or `OVERWRITABLE`, a
rewritable disc that is not empty); a `BLANK`, `NO_DISC`, `NOT_READY` or unsupported disc, and the `UNKNOWN` of macOS, each
give their own text in the tooltip of the gray button. While a check runs the dialog is **busy** like for a
burn: `is_running()` is true, so the window does not quit under it, and no look at the drive starts. A stop, or closing the dialog, stops the check at once and without a question: unlike a
burn, nothing is lost. It saves none of the remembered choices (burner, speed, ejection) that a burn saves.

This was tried on the simulated drive only, not on a real burner.

## Between two copies

**`bdstyler-cli burn --copies N IMAGE`** ([The command line](07-command-line.md#--copies-several-discs-in-a-row))
burns the image on several discs. The risk is one disc taken for another: a BD-R or a DVD±R is written once,
so a loop that took the disc it has just burned for a blank one — or that wrote a rewritable disc it has just
written again, because that one can be — would cost a disc, or a copy, for nothing. The burner never says "this is
another disc"; what a *look* at it (`backend.disc`) shows is a **state**, and a disc that is put back shows
the state it had. So the loop asks for a proof, kept by `MediaChange` (`burn/job.py`):

* **The burner was seen without a disc** (`NO_DISC`: the tray is open, or it is empty), however briefly.
  The command ejects each disc and looks at the drive straight away, then every 2 seconds, so it sees the
  open tray; once seen, the proof stays, even if the same disc comes back.
* **Or the disc reads another media id** (READ DISC STRUCTURE: maker, type, revision), both ids being
  known.

**What the media id cannot do.** It is the same for every disc of one make, and empty on a BD-R once it
is closed (the drive then calls it a BD-ROM). So it never proves that two discs are the same, and a new
disc of the same make has the same id: it is a second proof, never a first one. `NOT_READY` (the burner is
looking at its disc) proves nothing and cancels nothing; `UNKNOWN` (macOS: `hdiutil` cannot be looked at)
never changes anything, which is why more than one copy is refused there.

**What follows.** A closed BD-R or DVD±R put back after the eject is `NOT_BLANK`: refused as already written,
never a candidate, whatever was seen. A blank disc that nothing proves was changed (the tray was never seen
open: an eject that failed, the disc swapped by hand without opening the tray) is **not** burned either, and
the command says to open the tray. A rewritable disc that holds data is erased only with `--overwrite`, as
for a single burn. The one case that this rule lets through is the **same rewritable disc**, taken out after
the eject and put back: it counts as another disc and is written again with the same data; nothing is lost but
the time.

The simulated drive can play that scene: `SimulatedDrive.new_disc()` puts a new blank disc in (what was
written is forgotten, the media id stays the same: the worst case), and `replaced_after=N` does it by itself
after N looks at an open tray, as `hand_closes_after=N` pushes the tray back with the same disc. Both
can be set: the first to come wins.

**In the dialog** (`gui/burn_dialog.py`, `gui/burn_series.py`), the **Copies** box, from 1 to 99 (`MAX_COPIES`
of `burn/job.py`, shared with the command), makes a `Series`: it counts the copies that are burned and
closed (`done`), says which one comes (`number`) and keeps one `MediaChange` while a disc is awaited. The
dialog drives it, and the burn itself is the one of a single disc: each copy is a `BurnWorker` that burns
one image.

1. **The first copy** starts as any burn does, after the agreement for a rewritable disc that holds data.
   Once it starts, the burner, the speed and the ejection are remembered, and for the first copy only. The
   ejection forced between two copies (`eject=True` unless the copy is the last) is not what is saved.
2. **After a copy that was closed**, the dialog is *waiting*: the series has a fresh `MediaChange` for the
   media id of the disc burned (`BurnReport.media_id`), the drive box is gray (the copies are burned on one
   burner), and the looks at the drive go on, every 2 seconds, **on that drive only**.
3. **Every look is told to the series** (`Series.seen`), whatever it shows: the proof is in a look at the open
   tray, which would be lost if only the looks that show a blank disc were counted. The disc is the next
   one when `next_disc_ok` says so (the proof above, and a disc that can be burned) and `obstacle()` is
   empty: the disc is large enough, and the series has seen the change. While the proof is missing,
   `obstacle()` says `why_not_next` (*The disc in the burner was not changed…*), which is also the tooltip
   of the gray **Burn copy 2 of 3** button, and the burn does not start, by a click either.
4. **A rewritable disc that holds data** goes through the same question as for a single burn
   (`confirm_overwrite`), and the dialog never answers it. If the user says no, nothing is written and the
   series calls `await_another`: a new `MediaChange`, so that the same disc is not asked about every two
   seconds but only once it has left the drive and come back.
5. **A copy that fails, is stopped, or that the drive did not close** ends the series, and the result says
   how many copies were burned (**Copies burned: 1 of 3**). **Stop the series**, while waiting, and closing
   the dialog end it too, with no question since nothing is written. The next disc is not burned by itself
   after any of these: the dialog offers a new series (**Burn another disc**).
6. **The image of a disc folder** is written by the first copy (`TemporaryImage.build`), burned again by
   the next ones with the whole progress bar (it is there already), and erased when the series ends,
   whatever the end.
7. **macOS**: the look is `UNKNOWN`, which `MediaChange` never takes for a change: **Copies** is gray and the
   series has one copy.

The tests play the hand that changes the disc by putting a new `SimulatedDrive` in the machine
(`tests/gui/test_burn_dialog_copies.py`).

This was tried on the simulated drive only, not on a real burner.

## A disc folder

The engine knows images only: it reads a file, sector by sector, for the burn and again for the check. A
disc folder (the one that holds `BDMV`) is therefore **imaged first**, by the `udfkit` that writes the
image of a compiled disc, and the image is handed to the engine like any other
([The command line](07-command-line.md#a-disc-folder-instead-of-an-image)). The engine never sees the
folder, and the code that writes the image (`core/folder_image.py`) never reaches the engine.

* The image is written in a directory of its own, beside the folder if its volume has the room, otherwise
  in the temporary folder of the system, and erased whatever the end of the burn, with a few tries for a
  file that a virus scanner holds. A place inside the folder (links followed) is never taken: the image
  of the folder would hold its own directory, and a second run would image the first image. The parent
  of the root of a volume is the root, and `..` names nothing, so `scratch_dir` works from the folder
  as `folder_path` gives it (`..` folded away), and a root goes to the temporary folder of the system —
  or is refused if that is on the same volume, inside it. `build_kept_image` (`--system-tool`) refuses a
  destination inside the folder.
* Every name under the folder must be text: `udfkit` writes whatever it finds, and the manifest beside
  the image (`write_manifest`) says the names in UTF-8, which fails — after the whole image is written —
  on a name that is bytes (`\udcff`). `core/folder_image._measure` therefore looks at the names first
  and refuses the folder before anything is written (hidden names stay out, as they do of the image).
* `udfkit` 0.2.1 writes to a path and gives no size in advance: the image cannot be streamed to the
  drive, and the whole file is written before the burn begins.
* It is written without the read-back that a compiled disc's image gets. The check at the end of the burn
  compares the disc with this image, which is what the engine can prove: the image is not proven to be the
  folder.
* Two images of one folder made at different times differ (the UDF timestamps are to the second, and
  BDStyler does not keep the time of the image that was burned), so no disc can be compared with a folder
  afterwards, and `--verify-only` takes an image only.
* In the dialog, **one image serves a whole series of copies**: it is written for the first disc, burned
  again as it is for the next ones, and erased when the series ends (or is given up, or the dialog is
  closed). The question about a rewritable disc that holds data is asked for every copy; from the second copy
  on the image is there already, so the question comes right before the burn, and the burner is not looked
  at again after it (that second look is made only while the image of the first copy is written).
* A rewritable disc that holds data is erased on the agreement of the user, who gave it before the image was
  written. The image takes minutes, so the burn looks at the disc again once it is ready, and refuses to
  erase if it is not the disc that was agreed to (its state, kind, capacity, media id, label or format
  differ). Two discs that look the same on all those points cannot be told apart.

This was tried on the simulated drive only, not on a real burner.

## The simulated drive

The tests burn on a drive that exists in memory only, `SimulatedDrive`: it answers, byte for byte, what
the BU40N answered during the trials, and keeps the rules of a real BD-R (a sector is written once, at the
next writable address; a closed session takes nothing more). It also plays a BD-RE and the recordable DVD,
those by the rules of MMC-5 alone, no DVD having been tried on a real drive. It can be asked to fail in every
way the
trials met: a full buffer, a sector that cannot be written or read, a sector that reads back differently,
a drive held by another program, a closing answered and not recorded, a write never answered, a disc that
reads only once it is loaded again. The screenshots of the burn dialog are taken on it too.

Next: [Compatibility and limits](10-compatibility-and-limits.md).
