# Security

## Supported versions

Only the [latest release](https://github.com/pprriieeuurr/BDStyler/releases/latest) receives fixes.
BDStyler is pre-alpha: there are no maintained older branches.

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
  statistics and no error reports. The links of its **Help** menu are handed to your browser, when you
  ask for them. (Installing from source uses `pip`, which downloads; the application does not.)
* **Its own files** stay in its configuration folder (see the [README](README.md#download)): the
  preferences, the journal, and the copies of unsaved changes. The journal and those copies name the
  files and folders you worked on; they are never sent, and nothing but BDStyler reads them.
* **Your files.** A compilation writes into the output folder you chose, which must be empty or absent,
  and next to the ISO image you named; a failed or cancelled compilation removes only what it created.
  Project files are JSON: they are read as data, never executed, and what they hold is bounded when
  they are opened.
* **Other programs.** BDStyler runs `ffmpeg` and `ffprobe` — those of the folder set in the Preferences,
  otherwise of the `PATH` — with a list of arguments, never through a shell. **Burn the disc…** starts
  the burning tool of the system on the image, after asking where the tool burns without a question
  (macOS). Nothing else is started.
* **Dependencies.** The libraries that write the disc (`bdmvkit`, `udfkit`) and the build tool
  (PyInstaller) are pinned to exact versions and installed with their SHA-256 hashes; Qt for Python is
  pinned by `constraints.txt`.
* **Packages.** The packages of a release are built by the continuous integration from the tagged commit;
  `SHA256SUMS.txt` gives the sum of each. The desktop applications are **not signed** with a publisher
  certificate, so Windows and macOS warn at the first start (see the README); the Android package is
  signed with the key of the project.
