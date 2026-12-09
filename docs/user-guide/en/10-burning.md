# 10. Burning

Burning writes the ISO image onto a blank disc. BDStyler burns it itself, checks it by reading it all
back, and ejects it.

> [!IMPORTANT]
> BDStyler's burning has been tried on **Windows**, with **one** burner (an external USB LG BU40N) and
> 25 GB discs. On macOS and Linux it has never met a real burner: there, you may prefer the
> [burning tool of your system](#with-another-program).

## Which disc to buy

| Disc | Written | Good for |
|---|---|---|
| **BD-R** 25 GB | once, for good | the final disc: the cheapest, read by every Blu-ray player |
| **BD-RE** 25 GB | again and again (it is erased first) | trials: burn, watch, fix, burn again on the same disc |
| BD-R or BD-RE 50 GB ("DL", two layers) | | long videos; BDStyler has not burned one yet |

* **Start with a BD-RE** while you learn: a mistake costs nothing.
* Prefer ordinary BD-R discs to "LTH" ones (sold as cheaper "Low To High" discs): some players do not
  read them.
* The discs that BDStyler was tried with carry the media code `CMCMAG-BA5` (25 GB BD-R) and its BD-RE
  counterpart, made by CMC Magnetics and sold under several brands.

## The burner

Any Blu-ray burner (a "BD-RE drive", internal or USB) should do; a DVD burner cannot burn Blu-ray discs.

* Plug a USB burner directly into the computer, not through a hub, and with its own power supply if it
  has one.
* On a laptop, plug in the charger, and make sure that the computer will not go to sleep during the
  burn.

## The Burn the disc dialog

Open it with **Burn the disc…** at the end of a compilation, with **Disc › Burn**, or with **File › Burn
an ISO image…** to burn an image made earlier.

![The Burn the disc dialog while it writes: the burner and its blank BD-R, the speed, the verification and the ejection, the progress and the log](../../images/burn-dialog.png)

* **Image**: the ISO image to burn, and its size.
* **Burner**: the burners of the computer. **Refresh** looks for them again, for example after you plug
  one in.
* **Disc**: what the chosen burner holds, examined every two seconds: put a disc in, and the dialog sees
  it by itself. It says whether the disc can be burned, and why not.
* **Speed**: **Automatic** is the fastest speed up to 2×, the safest. The others are those the burner
  announces for this disc.
* **Verify the disc after the burn**: the disc is read back in full and compared with the image, byte
  by byte. Keep it: it is the only proof that the disc is good.
* **Eject the disc at the end**.

Click **Burn**. BDStyler takes the burner (other programs cannot use it meanwhile), writes the image,
closes a BD-R, reads the whole disc back, and ejects it.

* The first megabyte can take half a minute: the burner is adjusting its laser to the disc.
* At 2×, a full 25 GB BD-R takes about 45 minutes to write, then the verification reads it again. A
  BD-RE is written about twice as slowly.
* **Stop the burn** stops it. A BD-R whose writing had begun is lost; a BD-RE can be burned again.
* BDStyler refuses to quit while a disc burns.

The dialog ends with **Done.**, **Failed.** (and why, in the log) or **Stopped.**. **Burn another disc**
burns the same image again on a new disc.

### A BD-RE

* A new BD-RE is **formatted** first, quickly, then burned.
* A BD-RE that holds something is erased only once you agree: BDStyler asks **Erase the disc?**, naming
  what the disc holds.

### Why 2×

Burners announce speeds of 4×, 6× or more. With the burner and the discs that BDStyler was tried with,
the top speed (6×) closed discs badly, and three BD-R asked to burn at 4× were refused at their very first
sector and lost. Since version 1.0, BDStyler therefore burns at 2× at most, unless you choose another
speed. Choose a higher one only if you know that your discs and your burner handle it.

## With another program

* **System tool…**, in the dialog, opens the burning tool of your system on the image: **Windows Disc
  Image Burner** on Windows, **Brasero**, **K3b** or **Xfburn** on Linux, and on macOS a Terminal window
  that burns as soon as a disc is in the drive (BDStyler asks first). You then follow the burn in that
  tool.
* Any burning program that burns ISO images on Blu-ray discs works too: the ISO image is a standard
  one.

## After burning

* **Label the disc** with a felt-tip pen made for discs. Do not stick a paper label on it: it can unbalance
  the disc in the player.
* **Try it on your player** before you burn copies: menus, every button, chapters, languages, subtitles,
  the **Top Menu** key.
* **Tell the BDStyler project how it went**, good or bad, with the make and model of the player: see
  [Getting help](11-troubleshooting.md#getting-help). Every report on a new player helps.

Next: [When something goes wrong](11-troubleshooting.md).
