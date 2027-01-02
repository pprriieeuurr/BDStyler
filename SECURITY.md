# Security

## Supported versions

BDStyler is maintained by **lines**: a line is a minor version and its patch releases (1.2.0, 1.2.1… are
the 1.2 line). Since 1.0.0:

* the **latest line** (that of the latest stable version) receives the fixes and everything new;
* a **beta** or a **release candidate** (2.0.0rc1) is not a line: the next one, or the first release of
  its version (2.0.0), replaces it, and it receives no patch release. 2.2.0rc1, whose pop-up menu the releases
  of 2.2 and 2.3 did not have, is replaced by 2.4.0, which opens its projects and keeps their menus; 2.4.0
  replaces 2.4.0rc1 too, although the Polish of that candidate is not in it (it comes in a later release);
* **each earlier line keeps receiving fixes for one week after the publication of the version that
  follows it**, a minor one included (the 1.4 line: one week after 1.5.0 is published). A fix made for a
  newer version, a security fix first, is applied to every line still maintained, in a patch release of
  that line (1.1.2, 1.0.1), **where it applies**: the defect exists in that line, and its fix does not
  need what the line lacks (a feature, a newer project file, another Qt);
* a patch release of an earlier line brings fixes and nothing else: no feature, no change of the project
  file, of the systems supported, or of what is written on a disc beyond what a fix asks.

| Line | Latest release | Fixes until |
|---|---|---|
| 2.14 | 2.14.0 | one week after the publication of the version that follows it (a beta or a release candidate does not count) |
| 2.13 | 2.13.0 | 2027-01-09 (2.14.0 was published on 2027-01-02) |
| 2.12 | 2.12.0 | 2027-01-09 (2.13.0 was published on 2027-01-02) |
| 2.11 | 2.11.0 | 2027-01-09 (2.12.0 was published on 2027-01-02) |
| 2.10 | 2.10.7 | 2027-01-08 (2.11.0 was published on 2027-01-01) |
| 2.9 | 2.9.10 | 2027-01-06 (2.10.0 was published on 2026-12-30) |
| 2.8 | 2.8.13 | 2027-01-05 (2.9.0 was published on 2026-12-29) |
| 2.7 | 2.7.11 | 2027-01-04 (2.8.0 was published on 2026-12-28) |
| 2.6 | 2.6.13 | 2027-01-04 (2.7.0 was published on 2026-12-28) |
| 2.5 | 2.5.13 | 2027-01-03 (2.6.0 was published on 2026-12-27) |
| 2.4 | 2.4.15 | 2027-01-03 (2.5.0 was published on 2026-12-27) |
| 2.3 | 2.3.15 | 2027-01-02 (2.4.0 was published on 2026-12-26) |
| 2.2 | 2.2.16 | 2026-12-31 (2.3.0 was published on 2026-12-24) |
| 2.1 | 2.1.18 | 2026-12-31 (2.2.0 was published on 2026-12-24) |
| 2.0 | 2.0.15 | 2026-12-30 (2.1.0 was published on 2026-12-23) |
| 1.6 | 1.6.15 | 2026-12-29 (2.0.0 was published on 2026-12-22) |
| 1.5 | 1.5.9 | 2026-12-25 (1.6.0 was published on 2026-12-18) |
| 1.4 | 1.4.13 | 2026-12-25 (1.5.0 was published on 2026-12-18) |
| 1.3 | 1.3.4 | 2026-12-18 (1.4.0 was published on 2026-12-13) |
| 1.2 | 1.2.6 | 2026-12-18 (1.3.0 was published on 2026-12-12) |
| 1.1 | 1.1.8 | 2026-12-18 (1.2.0 was published on 2026-12-11) |
| 1.0 | 1.0.7 | 2026-12-17 (1.1.0 was published on 2026-12-10) |
| 0.x | | not maintained |

One week is seven days. After its date a line receives nothing more: move to
the [latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest), which opens the projects
of every earlier one. A fix reaches the earlier lines after the latest one, not on the same day.
[CONTRIBUTING](CONTRIBUTING.md#fixes-for-the-earlier-lines) says how it is done.

**Until 2026-12-18 the promise was one month.** The maintainer made it one week that day, and **the lines
1.0, 1.1, 1.2 and 1.3 stopped then: they receive nothing more** (the date of each is the end of its week,
or 2026-12-18 when that week was not over). Their tags, their releases and their branches stay as they are.

## Reporting a security problem

Please do not describe a security problem in a public issue.

* If the **Security** tab of the repository shows a **Report a vulnerability** button
  (<https://github.com/pprriieeuurr/BDStyler/security/advisories/new>), use it: the report stays private
  between you and the maintainer.
* Otherwise, open an issue that only says a security problem needs a private channel, without any detail,
  and wait for an answer there.

Say which version is concerned, what an attacker must get the user to do (open a project file, add a
subtitle file, analyze a video…), and what follows. BDStyler is maintained by one person in their spare
time: expect an answer within a few days, not hours.

What counts: a project file, a subtitle file, a media file or a disc to diagnose that makes BDStyler run
code, write or delete files outside the folders it was given, or reveal files; a package of a release that
is not what the continuous integration built.

## What BDStyler does with your files and with the network

* **No network.** The application never connects anywhere: it does not check for updates, sends no
  statistics and no error reports. The links of its **Help** (a page of the File view, a menu on macOS)
  are handed to your browser, when you ask for them. (Installing from source uses `pip`, which downloads; the application does not.)
* **Its own files** stay in its configuration folder (see the [README](README.md#download)): the
  preferences, the journal, the copies of unsaved changes, your templates, the pictures and musics of the
  projects made from them, and the links of your templates to files of the computer. The journal, the
  recovery copies and the links name files and folders of yours; they are never sent, and nothing but
  BDStyler reads them. A linked file is only read.
* **Your files.** A compilation writes into the output folder you chose, which must be empty or absent,
  and next to the ISO image you named; a failed or cancelled compilation removes only what it created.
  Project files are JSON: they are read as data, never executed, and what they hold is bounded when
  they are opened. A video copied without encoding by force may have its first pictures rewritten:
  BDStyler reads the clip with its own H.264 and MPEG transport stream readers, which refuse what they do
  not recognize. They refuse a picture of more than 32 MiB (working on one takes up to about 400 MiB of
  memory) and more than 32 MiB of packets of the other streams between two pictures (two such runs can
  be held at once, and one is copied to be written: about 125 MiB, measured on a clip made for it; a real
  film has far less between two pictures). The result is
  written next to the clip, so that the work folder briefly holds a second copy of it, and replaces the
  clip only when it is complete; on an error or a cancellation the temporary file is removed and the clip
  is left as it was.
* **Other programs.** BDStyler runs `ffmpeg` and `ffprobe` — those of the folder set in the Preferences,
  otherwise of the `PATH` — with a list of arguments, never through a shell. To burn a disc, it starts
  `hdiutil` on macOS and, on Linux, `systemd-inhibit` with `cat` if it is there (so that the computer
  does not go to sleep while the disc burns: a request that ends with the burn, or with BDStyler);
  **System tool…**, in the burn dialog, starts the burning tool of the system on the image, after asking
  where the tool burns without a question (macOS). Nothing else is started.
* **The burner.** **Burn the disc…** and `bdstyler-cli burn` write on the disc of the burner you chose:
  a blank BD-R, BD-RE or (since 2.6.0) recordable DVD, or, once you agree (`--overwrite` on the command line),
  a BD-RE, a DVD+RW or a DVD-RW that holds data. On Windows and Linux, BDStyler sends the commands to the drive
  itself, with the rights of your session (no administrator rights, no driver, no service). While it burns, the drive
  is locked for BDStyler and the computer is asked not to go to sleep; both end with the burn, or with
  BDStyler. Looking at a drive — the dialog does so every two seconds — only reads what the drive says
  of itself and of its disc.
* **Dependencies.** The libraries that write the disc (`bdmvkit`, `udfkit`) and the build tool
  (PyInstaller) are pinned to exact versions and installed with their SHA-256 hashes; Qt for Python is
  pinned by `constraints.txt` (by `constraints-macos.txt` for the macOS applications).
* **Packages.** The packages of a release are built by the continuous integration from the tagged commit;
  `SHA256SUMS.txt` gives the sum of each. The desktop applications are **not signed** with a publisher
  certificate, so Windows and macOS warn at the first start (see the README); the Android package is
  signed with the key of the project.
