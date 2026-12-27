# 10. Burning

Burning writes the ISO image onto a blank disc. BDStyler burns it itself, checks it by reading it all
back, and ejects it.

> [!IMPORTANT]
> BDStyler's burning has been tried on **Windows**, with **one** burner (an external USB LG BU40N) and
> 25 GB discs. On macOS and Linux it has never met a real burner: there, you may prefer the
> [burning tool of your system](#with-another-program). Burning several copies, burning a folder and
> checking a disc afterwards have been tried on the **simulated burner of the tests only**, never on a real
> burner nor on a player. So has the burning of **DVDs** (experimental, since 2.6.0): **no DVD has been
> burned on a real drive**.

## Which disc to buy

| Disc | Written | Good for |
|---|---|---|
| **BD-R** 25 GB | once, for good | the final disc: the cheapest, read by every Blu-ray player |
| **BD-RE** 25 GB | again and again (it is erased first) | trials: burn, watch, fix, burn again on the same disc |
| BD-R or BD-RE 50 GB ("DL", two layers) | | long videos; BDStyler has not burned one yet |
| **DVD+R**, **DVD-R** 4.7 GB | once, for good | a [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental) (AVCHD, experimental) |
| **DVD+RW**, **DVD-RW** 4.7 GB | again and again | trials of a disc on DVD |
| **DVD+R DL** 8.5 GB (two layers) | once, for good | a DVD-9 (a DVD-R DL is not burned) |

* **Start with a BD-RE** while you learn: a mistake costs nothing. For a disc on DVD, start with a
  **DVD+RW** or a **DVD-RW**.
* Prefer ordinary BD-R discs to "LTH" ones (sold as cheaper "Low To High" discs): some players do not
  read them.
* The discs that BDStyler was tried with carry the media code `CMCMAG-BA5` (25 GB BD-R) and its BD-RE
  counterpart, made by CMC Magnetics and sold under several brands.

## The burner

Any Blu-ray burner (a "BD-RE drive", internal or USB) should do; a DVD burner cannot burn Blu-ray discs.
For a [disc on DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental), any drive that writes DVDs will
do, a DVD burner or a Blu-ray burner.

* Plug a USB burner directly into the computer, not through a hub, and with its own power supply if it
  has one.
* On a laptop, plug in the charger, and make sure that the computer will not go to sleep during the
  burn.

## The Burn the disc dialog

Open it with **Burn the disc…** at the end of a compilation, or with **Burn** in the toolbar (**Burn an ISO
image…**) or **File › Burn an ISO image** to burn an image made earlier. To burn a disc folder instead of an
image, see [Burning a folder](#burning-a-folder).

![The Burn the disc dialog while it writes: the burner and its blank BD-R, the speed, the verification and the ejection, the progress and the log](../../images/burn-dialog.png)

* **Image**: the ISO image to burn, and its size.
* **Burner**: the burners of the computer. **Refresh** looks for them again, for example after you plug
  one in.
* **Disc**: what the chosen burner holds, examined every two seconds: put a disc in, and the dialog sees
  it by itself. It says whether the disc can be burned, and why not.
* **Speed**: **Automatic** is the fastest speed up to 2× on a Blu-ray disc and up to 4× on a DVD, the
  safest. The others are those the burner announces for this disc, counted in the 1× of its kind (that of a
  DVD is 1.385 MB/s, less than a third of that of a Blu-ray disc).
* **Copies**: how many discs to burn from the image, from 1 to 99 (see [Burning several
  copies](#burning-several-copies)). It is 1 each time you open the dialog.
* **Verify the disc after the burn**: the disc is read back in full and compared with the image, byte
  by byte. Keep it: it is the only proof that the disc is good.
* **Eject the disc at the end**. With several copies, the discs between two copies are always ejected;
  this box is the choice for the last one.

Under the options, **System tool…** hands the image to the burning program of your system (see [With
another program](#with-another-program)) and **Verify a disc** reads back a disc that was burned before (see
[Checking a disc](#checking-a-disc)); at the bottom, **Burn** starts the burn.

On a small screen, the dialog opens no larger than the screen, and if the screen cannot hold the settings
together with the progress, they are hidden while a disc is burned or checked, so that the progress, the log
and the buttons stay in view; they come back when it is over.

### Remembered choices

The dialog finds your **burner**, your **speed** and the **ejection** of the last burn again: you do not
choose them at each disc. They are saved when a burn starts, with your other
[preferences](../../advanced-guide/06-files-and-settings.md#preferences-settingsjson), on this computer
(never in the project).

* If that burner is not plugged in today, the dialog picks the first one but still remembers yours:
  your choice is replaced only when you burn with another burner.
* A speed that the disc does not offer shows as **Automatic**, and is asked again as soon as a disc offers
  it.
* **Verify the disc after the burn** is *not* remembered: it is ticked every time. A BD-R or a DVD±R is
  written once, and the read-back is the only proof that it is good, so it should not stay unticked by
  accident from one disc to the next. Unticking it lasts for the open dialog only.
* The [command line](../../advanced-guide/07-command-line.md#burn-burn-an-image) uses the remembered choices only with
  `--saved-settings`, so that a script does the same thing every time unless it asks for them.

Click **Burn**. BDStyler takes the burner (other programs cannot use it meanwhile), writes the image,
closes a BD-R or a DVD±R, reads the whole disc back, and ejects it.

* The first megabyte can take half a minute: the burner is adjusting its laser to the disc.
* At 2×, a full 25 GB BD-R takes about 45 minutes to write, then the verification reads it again. A
  BD-RE is written about twice as slowly.
* **Stop the burn** stops it. A disc written once (BD-R, DVD±R) whose writing had begun is lost; a
  rewritable one (BD-RE, DVD±RW) can be burned again. On a DVD-R, a stop after the burner has reserved the
  room of the disc, before anything is written, may leave it unusable, and the dialog says so.
* BDStyler refuses to quit while a disc burns, or while a disc is checked.

The dialog ends with **Done.**, **Failed.** (and why, in the log) or **Stopped.**. **Burn another disc**
burns the same image again on a new disc.

A burn takes a while, and you may be in another window by then: BDStyler asks for your attention when a
burn or a check ends, and when it waits for you, for a disc or for your consent before it erases one (on
Windows, its button in the taskbar flashes).

### A BD-RE

* A new BD-RE is **formatted** first, quickly, then burned.
* A BD-RE that holds something is erased only once you agree: BDStyler asks **Erase the disc?**, naming
  what the disc holds.

### A DVD (experimental)

Since 2.6.0, BDStyler also burns recordable DVDs, for a [disc on
DVD](09-making-the-disc.md#avchd-discs-on-dvd-experimental): a project whose **Disc** is **DVD-5 AVCHD** or
**DVD-9 AVCHD**.

> [!WARNING]
> No DVD has been burned with BDStyler on a real drive: the DVD part has met the simulated burner of the
> tests only. Make your first try with a **DVD+RW** or a **DVD-RW**.

* **The discs**: **DVD+R**, **DVD+R DL** and **DVD-R** are written once and closed; **DVD+RW** and
  **DVD-RW** can be burned again. A DVD-9 needs a **DVD+R DL**: BDStyler does not burn a DVD-R DL, nor a
  DVD-RAM, a DVD+RW DL or a CD (on macOS, where it cannot see the disc, it cannot refuse them).
* **Rewritable DVDs**: a new DVD+RW is formatted while it is written. A DVD+RW that holds data is written
  over, and a DVD-RW that holds data is erased first (a quick erase), both only once you agree (**Erase the
  disc?**). A blank DVD-RW is written like a DVD-R.
* The disc is read back and compared with the image, as a Blu-ray disc is.
* **The image of a Blu-ray disc burned on a DVD is not an AVCHD disc**, and most players will not read it.
  The dialog asks first (**A Blu-ray on a DVD?**, **Burn it anyway?**), and the command line prints the same
  warning and goes on. On macOS, where BDStyler cannot see the disc, it does not warn. To put a disc on a
  DVD, compile a project whose disc is a DVD-5 or a DVD-9.
* On macOS, `hdiutil` burns, as for Blu-ray; it has never been tried with a DVD, and
  **Automatic** asks it for 2× there, on a DVD too.

### Why 2×

Burners announce speeds of 4×, 6× or more. With the burner and the discs that BDStyler was tried with,
the top speed (6×) closed discs badly, and at 4×, three BD-Rs were refused at their very first sector and
lost. Since version 1.0, BDStyler therefore burns at 2× at most, unless you choose another
speed. Choose a higher one only if you know that your discs and your burner handle it. (On a DVD,
**Automatic** goes up to 4×, a speed that BDStyler has never tried.)

## Burning several copies

Set **Copies** to the number of discs you want, and click **Burn**. BDStyler burns the first one, checks it
(if the box is ticked) and **ejects** it, then says **Insert the next disc: copy 2 of 3** and waits. Take the
burned disc out, put a blank one in, close the tray: the burn starts **by itself**, with the same speed and
the same options, and so on up to the last copy. The title of the window says which copy is being burned,
and the log notes each of them. At the end the dialog says **3 copies burned.**

If the burner could not open its tray, the dialog says **Take out the burned disc, then insert the next
one** instead: take the disc out by hand.

While it waits, the **Burn copy 2 of 3** button is gray and the **Stop the series** button gives up the
copies that are left (the ones already burned are good). Closing the dialog does the same, without any
question, as nothing is being written.

### How BDStyler knows that you changed the disc

A burner never says "this is another disc". BDStyler looks at it every two seconds, and takes a disc for the
next copy only once it has **proof** that the disc was changed since the last one was burned:

* the burner was seen **empty** (tray open, or no disc) at some moment since then; or
* the disc is of **another make** than the one just burned (its media code is different).

So the disc that was just burned and that you put back at once is never burned again by mistake: a closed
disc (BD-R, DVD±R) is refused as already burned, and a rewritable one, such as a BD-RE (which could be
erased), is left alone, with the text **The disc in the burner was not changed**. Open the tray, take the
disc out, put the next one in.

Three limits follow from this:

* If you swap the disc in less than two seconds for another of the **same make**, BDStyler has not seen the
  tray open and does not know: it says **The disc in the burner was not changed** until it has seen the
  burner empty. Open the tray, wait a moment, close it on the new disc.
* **A rewritable disc (BD-RE, DVD±RW) that you take out and put back counts as another disc**: its tray
  was seen open, and nothing on the disc says that it holds the copy that was just burned. It is then
  written again with the same image, after the usual **Erase the disc?** question. Take care not to put the
  same one back.
* A rewritable disc that holds data is asked about, as for any burn: answer **No** and BDStyler leaves the
  disc alone and goes on waiting for another one; it does not ask again about the same disc, only about one
  that was out of the burner and came back.

The other rules of a series:

* A copy that **fails** (the check finds a difference, the burner stops answering, the disc cannot be
  closed) ends the series, and the dialog says **Copies burned: 1 of 3**. The next disc is not burned by
  itself: you choose what to do. A disc that the burner could not close does not count as a copy.
* **Stop the burn** during a copy ends the series too.
* The disc folder is written as an ISO image **once**, for the first copy, and kept for the next ones; it
  is erased when the series ends, whatever the end (see [Burning a folder](#burning-a-folder)).
* Your burner, speed and ejection are remembered from the **first** copy, as for a single burn: the
  ejection that a series forces between two copies is not what is saved. The number of copies is not
  remembered.
* **Verify a disc** is not offered while the series waits for its next disc.
* **macOS**: the system does not say what the disc is, so BDStyler cannot see that it was changed. **Copies**
  is gray there: burn the discs one by one, with **Burn another disc**.
* This has been tried on the simulated burner only, not on a real one.

From the command line, [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#--copies-several-discs-in-a-row)
does the same, and stops at the first copy that fails. [The burning
engine](../../advanced-guide/09-burning-engine.md#between-two-copies) tells why the media code alone is not enough.

## Checking a disc

**Verify a disc** reads the disc that is in the burner from its first sector and compares it with the image,
byte by byte, as the check that ends a burn does. **Nothing is written to the disc.** Use it to look again at
a disc, days later, in another burner, or when you burned without ticking **Verify the disc after the
burn**.

The button is available when the dialog holds an **ISO image** and the burner holds a disc that has
something on it: a BD-R or a DVD±R that was burned, or a rewritable disc (BD-RE, DVD±RW) that is not empty.
Otherwise it is gray, and its tooltip says why:

| What the burner holds | Why the button is gray |
|---|---|
| a blank disc | there is nothing to check |
| no disc, or a disc that is not ready yet | put the disc in, or wait: the burner is looking at it |
| a disc of another kind (a CD, a DVD-RAM, a DVD-R DL…) | BDStyler burns and checks only BD-R, BD-RE, DVD±R (DVD+R DL too) and DVD±RW |
| a disc folder instead of an image | the image that was burned is erased when the burn ends, and an image written again later is not identical to the first (each carries the time it was made, to the second): compare a disc with the ISO image, or tick **Verify the disc after the burn** |
| macOS | macOS does not read a disc without burning it |
| a series that waits for its next disc | the button is hidden: the next disc is the one to burn |

While it checks, the progress shows what is read, **Stop the verification** stops it **at once**, with no
question as nothing is at stake, and closing the dialog does the same. BDStyler refuses to quit while a disc
is checked, and no other look at the burner happens meanwhile. At the end:

* **Disc verified: it is identical to the image.** The disc is ejected if **Eject the disc at the end** is
  ticked; it is then no longer in the burner.
* A **difference** is named with its sector (**The burned disc differs from the image at sector 10**): the
  disc is not ejected, it stays there for you to look at. A disc that cannot be read says where.
* A **rewritable disc** (BD-RE, DVD±RW) is compared on the length of the image only, whatever else it
  holds, and the verdict says so:
  **Disc verified: the image (1.80 GB) is found identical on the disc, which holds 23.65 GB; the rest was
  not compared.** The same words are used for any disc that holds more than its image (apart from the
  padding of the last block): only the image was proved, not what follows it.

A check changes none of your remembered choices. It is the same check as [`bdstyler-cli burn
--verify-only`](../../advanced-guide/07-command-line.md#--verify-only-check-a-disc-without-burning), and, like
it, has been tried on the simulated burner only.

## Burning a folder

A disc folder, the one that holds `BDMV` (the folder of a compilation, or any disc folder made another way),
can be burned without its ISO image: **Burn** in the toolbar (**Burn a disc folder…**) or **File › Burn a
disc folder** asks for the folder, and **Burn the disc…** at the end of a compilation that made no ISO image
burns the disc folder it has just written. A folder that holds no `BDMV` is refused, and the dialog says so.

The dialog is the same, with **Folder:** in place of **Image:** and the size of the folder. Behind it,
BDStyler does one thing more:

1. It writes the **ISO image** of the folder, in a temporary directory (`bdstyler-image-…`) beside the
   folder if that disk has the room, or else in the temporary folder of the system. The burner is not
   touched yet, and **Stop the burn** stops this part too.
2. It burns that image, and reads the disc back, as for any image.
3. It **erases the image**, whatever the end: done, failed or stopped. If a file cannot be erased (a virus
   scanner may hold it for a moment on Windows), the dialog names it for you to erase.

What to know:

* **Disk space and time.** The image is as big as what the disc holds, up to 25 GB (or 50; 4.7 or 8.5 GB
  for a DVD): the disk needs that room for the time of the burn, and for a full disc, writing the image takes
  minutes before the burner starts. The dialog says how much room is missing, if there is not enough.
* **What the check proves.** The read-back compares the disc with *that image*: it proves the burn, as for
  an image. Images that BDStyler writes from the same folder at different times are not identical (each
  carries the time it was made, to the second), so the folder cannot be compared again with a disc
  afterwards, and **a disc burned from a folder cannot be checked later**: **Verify a disc** is gray for
  a folder, and
  `bdstyler-cli burn --verify-only` takes an image. To keep the means of checking a disc later, compile
  with its ISO image and keep the image.
* **A rewritable disc that holds something.** BDStyler asks before it erases it, *before* writing the
  image. When the image is ready, it looks at the disc again: if another disc has been put in meanwhile, it
  writes nothing and says so; start again.
* **Burn another disc** writes the image again for the next disc: two discs burned that way carry the
  same files, but are not necessarily identical byte for byte (the image carries the time it was made). For several copies of one image, set **Copies**, or use
  [`bdstyler-cli burn --copies`](../../advanced-guide/07-command-line.md#a-disc-folder-instead-of-an-image):
  the image is written once, for the first copy, and erased when the series ends.
* **System tool…** is off for a folder, as the tools of the system take an image. Compile with the ISO
  image, or run `bdstyler-cli burn --system-tool FOLDER`, which writes the image beside the folder and
  keeps it for the tool: you erase it afterwards.
* BDStyler refuses to quit while the image is written, as while the disc burns or is checked.
* This has been tried on the simulated drive only: **no disc has been burned from a folder on a real
  burner yet**, and none has been tried on a player.

## With another program

* **System tool…**, in the dialog, opens the burning tool of your system on the image: **Windows Disc
  Image Burner** on Windows, **Brasero**, **K3b** or **Xfburn** on Linux, and on macOS a Terminal window
  that burns as soon as a disc is in the drive (BDStyler asks first). You then follow the burn in that
  tool.
* Any burning program that burns ISO images on Blu-ray discs (or on DVDs, for a disc on DVD) works too:
  the ISO image is a standard one.

## After burning

* **Label the disc** with a felt-tip pen made for discs. Do not stick a paper label on it: it can unbalance
  the disc in the player.
* **Try it on your player** before you burn copies: menus, every button, chapters, languages, subtitles,
  the **Top Menu** key.
* **Tell the BDStyler project how it went**, good or bad, with the make and model of the player: see
  [Getting help](11-troubleshooting.md#getting-help). Every report on a new player helps.

Next: [When something goes wrong](11-troubleshooting.md).
