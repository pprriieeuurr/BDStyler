# 7. The command line

`bdstyler-cli` does without a window what the **Compile disc**, **Diagnose a disc** and **Burn the disc**
dialogs do: to compile several projects in a row, check a disc from a script, or burn on a machine without
a screen.

## Where it is

| Installation | `bdstyler-cli` |
|---|---|
| Windows | `bdstyler-cli.exe`, next to `BDStyler.exe`: in `%LOCALAPPDATA%\Programs\BDStyler` for an installation for you alone (the default), in `C:\Program Files\BDStyler` for all users. The installer does not add that folder to the `PATH` |
| macOS | `BDStyler.app/Contents/MacOS/bdstyler-cli` |
| Linux | next to `BDStyler` in the archive |
| From source | `bdstyler-cli`, or `python -m bdstyler.cli` |

```powershell
& "$env:LOCALAPPDATA\Programs\BDStyler\bdstyler-cli.exe" --version
```

In the examples below, `bdstyler-cli` stands for that full path.

## What every command shares

* **Messages** are in the language of the **Preferences** (`language` in `settings.json`), the language of
  the system if none is chosen. To get them in another language without changing your own preferences,
  point `BDSTYLER_CONFIG_DIR` to a folder whose `settings.json` says so
  ([Files and settings](06-files-and-settings.md#the-configuration-folder)).
* **Results** go to the standard output; **progress** goes to the error output, so that a result can be
  redirected to a file while the progress stays on screen.
* **Ctrl+C** stops a compilation, a reading or a burn cleanly.
* The menus and subtitles are drawn by Qt without a window: on Windows with the system's own platform, which
  opens nothing; elsewhere with the `offscreen` platform, which needs no display (a server without a screen
  will do). The environment variable `QT_QPA_PLATFORM` chooses another one.
* The settings of the disc — its type, the video quality, the look of the subtitles — are those of the
  project: change them in BDStyler (or in the project file) before compiling.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | success: the project can be compiled, the disc is compiled, the disc has no problem, the disc is burned |
| 1 | the project cannot be compiled, its compilation failed, the disc has problems, the burn failed or cannot be done, or no burning tool could be opened |
| 2 | wrong command line, project that cannot be read, image or burner not found, disc of which nothing can be read |
| 130 | interrupted (Ctrl+C) |

## `validate`: can the project be compiled?

```text
bdstyler-cli validate [--iso] [--json] PROJECT
```

Runs the checks of the **Compile disc** dialog: what blocks, what will be degraded, how the movies will be
encoded, and whether the disc chosen in the project holds them. With `--iso`, the ISO image is wanted too:
what it lacks blocks as well.

```text
> bdstyler-cli validate "Summer Holiday.bdstyler"
Warning: “Movie”: 25 fps converted to 23.976 fps for the disc (frames duplicated or dropped: motion may judder).
Video: standard quality, constant (CRF 19); the size depends on the pictures.
Size: 249 MB at most, enough to fit on a BD-25.
The project can be compiled.
```

With `--json`:

```json
{
  "project": "Summer Holiday.bdstyler",
  "ready": true,
  "errors": [],
  "iso_errors": [],
  "warnings": [
    "“Movie”: 25 fps converted to 23.976 fps for the disc (frames duplicated or dropped: motion may judder)."
  ],
  "size_bound": 248827600,
  "size": "Size: 249 MB at most, enough to fit on a BD-25.",
  "video": "Video: standard quality, constant (CRF 19); the size depends on the pictures.",
  "video_rates": null
}
```

| Key | Meaning |
|---|---|
| `project` | the project, as given |
| `ready` | `true` if the project can be compiled |
| `errors` | what blocks the compilation |
| `iso_errors` | what blocks the ISO image only (blocking with `--iso`) |
| `warnings` | what will be degraded or deserves a look |
| `size_bound` | the most bytes the disc can take (every movie at the peak rate); `null` when it cannot be computed |
| `size` | that bound in words, compared with the disc chosen |
| `video` | how the movies will be encoded, in words |
| `video_rates` | with **Fitted to the disc**, the average video rate of each movie in bit/s; `null` otherwise, or while a length is unknown |

The messages are those of the checks ([reference](../reference/checks.md)).

## `compile`: make the disc

```text
bdstyler-cli compile --out FOLDER [--iso IMAGE] [--draft] PROJECT
```

Writes the disc folder `FOLDER` (empty or missing), and its ISO image with `--iso`. `--draft` encodes fast
and not to the Blu-ray rules: for a test, never for burning
([Video and audio](02-video-and-audio.md#draft-mode)).

```text
> bdstyler-cli compile --out disc --iso "Summer Holiday.iso" "Summer Holiday.bdstyler"
Warning: “Movie”: 25 fps converted to 23.976 fps for the disc (frames duplicated or dropped: motion may judder).
Video: standard quality, constant (CRF 19); the size depends on the pictures.
Size: 249 MB at most, enough to fit on a BD-25.
   0%  Analyzing sources
   0%  Encoding title 1/1: Movie
  …
  72%  Writing the disc: playlists, menus, index…
  82%  Analyzing PCRs: 00001.m2ts
  84%  Rewriting ATS: 00001.m2ts
  …
  90%  BDMV folder complete
  90%  Writing the ISO image
  96%  Computing SHA-256 checksums
  98%  Reading back and verifying the image
 100%  ISO image complete
Disc compiled in 0:12: …\Summer Holiday\disc — ISO image: …\Summer Holiday\Summer Holiday.iso (33 MB, read back and verified)
```

Beside the image, BDStyler writes two small files:

* `IMAGE.sha256`: the SHA-256 of the image, in the format of `sha256sum`, to check a copy of it
  (`sha256sum -c "Summer Holiday.iso.sha256"`, or `Get-FileHash` in PowerShell);
* `IMAGE.manifest.json`: the list of the files of the disc, with the sector where each one starts and its
  size, written by `udfkit`.

A compilation that fails or is stopped removes what it wrote ([How a disc is built](01-how-a-disc-is-built.md)).

## `inspect`: check a finished disc

```text
bdstyler-cli inspect [--project PROJECT] DISC
```

Makes the diagnosis of **Diagnose a disc** and writes it as JSON. `DISC` is a disc folder (the one that
holds `BDMV`, or `BDMV` itself) or an ISO image.

* A **disc folder** is read back by the judges of BDStyler, written apart from its writer: its files are
  checked against one another, or, with `--project`, against what the project asks.
* An **ISO image** gets its UDF structures checked.
* For both, libbluray, the reference library for reading Blu-ray discs, opens the disc through
  `ffprobe bluray:`, if your ffprobe embeds it. It lists only the titles of at least three minutes, and
  reads the longest.

```text
> bdstyler-cli inspect --project "Summer Holiday.bdstyler" disc > report.json
```

| Key | Present | Meaning |
|---|---|---|
| `path`, `kind` | always | the disc given, and `folder` or `image` |
| `disc` | folder | the files read back: `root`, `index`, `mobj` (the movie objects and their commands), `playlists`, `clips`, `streams`, `backup_identical` |
| `compared` | folder | `true` when compared with a project |
| `checks` | folder | every check made, `{"ok": true, "text": "…"}`: what was verified, not only what failed |
| `udf` | image | `revision`, `metadata_partition`, `integrity`, `partitions`, and `lines` in words |
| `libbluray` | always | `skipped` (why, if it was not run), `opened`, `playlists`, `streams` (kind, codec, size, language), `problem` |
| `problems` | always | everything found wrong; empty for a good disc |

A few lines of `checks`, for the project above:

```text
index: 3 titles = 1 movies + 2 menus
title 1 (Movie): 'movie' playback
title 2 (menu Main menu): 'interactive' playback
First Playback: -> title 2 (expected 2)
Top Menu: -> title 2 (expected 2)
BACKUP/index.bdmv identical to index.bdmv
```

The exit code is 1 as soon as `problems` is not empty: a script can stop there.
[Checks and diagnosis](08-checks-and-diagnosis.md) says what the judges check, and what they cannot prove.

## `burn`: burn an image

```text
bdstyler-cli burn [--drive BURNER] [--speed SPEED] [--no-verify] [--no-eject] [--overwrite]
                  [--list-drives] [--system-tool] [IMAGE]
```

Burns an ISO image on a blank BD-R or a BD-RE, as **Burn the disc** does: the image is written (a new
BD-RE is formatted first), a BD-R is closed, the disc is read back in full and compared with the image,
then ejected.

| Option | Effect |
|---|---|
| `--list-drives` | names the burners of the machine and the disc each one holds, then stops |
| `--drive BURNER` | the burner to use, as `--list-drives` names it (`D:`, `/dev/sr0`); without it, the burner that holds a disc to burn (one that erases nothing, if there is one) |
| `--speed SPEED` | a multiple (`2`, `4`, `6`…) or `max`; without it, the careful speed: 2× at most |
| `--overwrite` | erases a BD-RE that holds data, and burns it; without it, such a disc is refused |
| `--no-verify` | does not read the disc back after the burn |
| `--no-eject` | leaves the disc in the drive |
| `--system-tool` | opens the burning tool of the system on the image instead, and returns at once |

```powershell
bdstyler-cli burn --list-drives
bdstyler-cli burn "Summer Holiday.iso"
bdstyler-cli burn --drive D: --speed 2 "Summer Holiday.iso"
```

**Ctrl+C** stops the burn: a BD-R whose writing has begun is lost (its session is closed properly), a
BD-RE can be burned again. Keep the careful speed unless you know your drive and discs:
[The burning engine](09-burning-engine.md) tells why.

## Scripts

Compile every project of a folder, each one next to its project, and stop at the first failure
(PowerShell):

```powershell
$cli = "$env:LOCALAPPDATA\Programs\BDStyler\bdstyler-cli.exe"
foreach ($project in Get-ChildItem -Recurse -Filter *.bdstyler) {
    $base = Join-Path $project.DirectoryName $project.BaseName
    & $cli compile --out "$base-disc" --iso "$base.iso" $project.FullName
    if ($LASTEXITCODE -ne 0) { Write-Error "$($project.Name): exit code $LASTEXITCODE"; break }
}
```

The same in a Unix shell, then the check of each disc against its project:

```bash
for project in */*.bdstyler; do
  base="${project%.bdstyler}"
  bdstyler-cli compile --out "$base-disc" --iso "$base.iso" "$project" || exit 1
  bdstyler-cli inspect --project "$project" "$base-disc" > "$base-report.json" || echo "problems: $project"
done
```

Next: [Checks and diagnosis](08-checks-and-diagnosis.md).
