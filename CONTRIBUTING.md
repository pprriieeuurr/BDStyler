# Contributing to BDStyler

What BDStyler lacks most is not code: it is **discs played by real players**, and
people who use it on systems its author does not have. Every kind of help below is welcome.

## Reporting a problem

**Help → Report a problem…** opens the page of the project where a problem is described
(<https://github.com/pprriieeuurr/BDStyler/issues/new/choose>). A report that can be acted on says:

* what you did, step by step, what you expected, and what happened;
* the version of BDStyler (**Help → About BDStyler**), your system, and how BDStyler was installed;
* for an unexpected error, the details that its dialog shows (**Copy details**);
* if it helps, the end of the journal: **Help → Open the log folder**, file `bdstyler.log`
  (`crash.log` if BDStyler disappeared without a word).

BDStyler sends nothing by itself. The details of an error and the journal name the files and folders you
worked on: remove what you do not want to publish. A project file (`.bdstyler`) names your videos and
their folders; it does not contain them.

A security problem is not reported in a public issue: see [SECURITY.md](SECURITY.md).

## Trying a disc on a player

This is the help that counts most. [docs/QUALIFICATION.md](docs/QUALIFICATION.md) explains how to build
the qualification disc — a disc that describes itself on screen —, how to burn it, and gives the checklist
to run in front of the player. The form “A disc on a player” of the page above takes the result: the make
and model of the player, what works, what does not. A disc that plays perfectly is worth reporting too: it
is a player that BDStyler can then name.

**Burning a disc with BDStyler** is worth a report too: **Burn the disc…** has burned BD-R and BD-RE discs
with one burner, on Windows, and never on Linux nor on macOS. Saying how it went with your burner and your
system — the make and model of the burner, the disc, what the dialog and its log said — is useful, above
all when it fails.

## Translating

The interface is written in French in the code and translated by gettext catalogs,
`src/bdstyler/locale/<language>.po`, which [Poedit](https://poedit.net/) edits. The German, Spanish and
Italian catalogs were drafted with an AI assistant, and the English one has only been reviewed by its
author: a review by a native speaker is welcome, even a partial one. The [README](README.md#development) says how to
update and check the catalogs, and how to add a language. Two rules that the tests enforce: every `{…}`
field of a text is kept as it is, and the access keys (the letter after `&`) differ within each menu and
each dialog.

## Changing the code

```powershell
git clone https://github.com/pprriieeuurr/BDStyler.git
cd BDStyler
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]" -c constraints.txt
.\.venv\Scripts\python -m pip install --require-hashes --no-deps -r requirements-disc.txt
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
.\.venv\Scripts\python -m mypy
```

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) describes the source tree, the role of each module and the
reasons of the design. What a change is held to:

* **Layers.** `models/`, `core/`, `encoders/`, `bdmv/`, `diagnostics/` and `raster/` never import Qt:
  `gui/` is the only package that does. The disc is written behind the `BdmvWriter` and `IsoBackend`
  interfaces; the judges of `diagnostics/` share no code with the writer.
* **Every change of a project goes through an undo command** (`gui/commands.py`, `gui/operations.py`):
  the document is the only one to change the model.
* **Tests.** A change comes with its tests; a fix, with the test that failed before it. The suite runs
  without a display. No test opens a modal dialog (the suite would wait for ever), a browser, the real
  clipboard or a burning tool, and none talks to an optical drive of the machine: fixtures of
  `tests/conftest.py` and `tests/gui/conftest.py` stand in for them, and the burn is tested on a drive
  that exists in memory only (`bdstyler.burn.simulator`).
* **Languages.** Identifiers, comments, docstrings, tool messages and commit messages are in English. The
  texts of the interface are in French in the code, through `tr()` / `trn()` from `bdstyler.i18n`; after
  adding or changing one, `python tools/i18n.py update`, translate it in each catalog, then
  `python tools/i18n.py check`.
* **Project files.** A change of what a `.bdstyler` file holds comes with a migration
  (`core/project_io.py`): projects saved by an older version must still open.
* **Dependencies.** `bdmvkit`, `udfkit`, PyInstaller and Qt for Python are pinned on purpose; a change of
  version is a change of its own, with its reasons.
* **Honesty about the disc.** What has not been played by a player is said so, in the interface and in the
  documentation; an option that no player has tried is labeled experimental.

The continuous integration runs the tests on Windows, Linux and macOS, the strict typing, and builds and
installs the six desktop packages and the Android application: a pull request is merged once it is green.
Commit messages say what changed and why, in the imperative or as a statement of the new behavior, with
the area first (`Menu editor: the view shows the background of the menu and the grid`).

## Fixes for the earlier lines

Each minor version since 1.0 is a **line** with a branch of its own, `1.0.x`, `1.1.x`, `1.2.x`…, made
from the tag of its latest release when the first fix is due (`git switch -c 1.2.x v1.2.0`), or from
`main` just after that tag when only fixes and documents came after it (`1.2.x` was made from 9feac95,
four commits after `v1.2.2`); the warning of its `README.md` and its `SECURITY.md` then say that it is a
line that only receives fixes, and until when. The
[policy](https://github.com/pprriieeuurr/BDStyler/blob/main/SECURITY.md#supported-versions) of the
project promises that a line receives the fixes of the later versions for one week after the publication
of the version that follows it (it was one month until 2026-12-18), and lists the lines with their dates.
What keeps that promise:

* **A fix lands on `main` first**, with the test that failed before it, in a commit of its own: a fix
  buried in a feature commit has to be written again for each line.
* **Then each line still maintained is looked at**, the newest first: does the defect exist there, and
  does the fix apply without what the line lacks? If so, `git cherry-pick -x <commit>` on its branch (the
  message then names the commit of `main`); if the code differs too much, the fix is written again there,
  with its test, and the message names the commit it follows. If not, the changelog entry of the fix says
  which lines it does not concern.
* **A patch release of the line follows**, made like any release (version, changelog, the documents that
  name the version: `tests/test_repository.py` checks that they agree), tagged on the branch of the line:
  the continuous integration runs on the pushes to the `N.M.x` branches and builds the packages of every
  `v*` tag. Its changelog entry says in which later version each fix was made, and the entry is copied
  into the `CHANGELOG.md` of `main`, at its place by version.
* **Nothing but fixes** goes to an earlier line: no feature, no change of the project file, of the systems
  supported or of the pinned versions.
* **When a new version is published**, minor or major, the table of the policy, in the `SECURITY.md` of
  `main`, gets its line, and the line it follows gets its date: seven days after that publication (the
  `tests/test_repository.py` of `main` checks that the table names the line of the version; on the
  `1.2.x` branch and the later ones, it checks what its `SECURITY.md` and its `README.md` say of the
  line). After that date the branch of a line is left as it is.

When such a release is published on GitHub, **Set as the latest release** stays unchecked: the latest
release is the one of the newest line.

## License

BDStyler is free software under the [GNU General Public License](LICENSE), version 3 or (at your option)
any later version. By contributing, you agree that your contribution is distributed under the same
license.
