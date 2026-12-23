# The web site of BDStyler

<https://pprriieeuurr.github.io/BDStyler/>: a first page that offers the right download, the downloads,
the templates, the tutorials, the documentation with a search, and the questions, in the five languages of
the interface. English is at the root of the site, the others are in `/fr/`, `/de/`, `/es/` and `/it/`.

It is a static site, made by a program of this folder with the standard library of Python (3.11 or newer),
and published by [`pages.yml`](../.github/workflows/pages.yml) at each change on `main`, after each release and
every night (the settings of the repository say **Pages › Source: GitHub Actions**).

```powershell
python website/build.py --serve            # builds out/site, then shows it on http://localhost:8765
python website/build.py --languages fr     # one language and English, while writing
```

The build checks what it writes — links, anchors, pictures, headings, words left to fill in, labels of the
application — and fails when something is wrong. The real site takes the latest release from GitHub and its
fonts from npm (`--release fetch --fonts fetch`); a preview uses the release kept in `data/release.json` and
the fonts of Google Fonts.

## Where things are

| Folder | What it holds |
|---|---|
| `texts/<language>.toml` | Every text of the pages, but the tutorials and the documentation. English is the reference: the other languages have the same keys. |
| `tutorials/<language>/` | The tutorials, one Markdown file each, in the order of their numbers. |
| `static/css`, `static/js` | The styles, put together in one file, and the scripts. The pages can be read, and everything downloaded, without a script. |
| `static/img/<language>/` | The pictures whose words matter; `static/img/all/` has the others. |
| `data/` | The icons, the packages of the fonts, and a release for the previews (what `release.slim(release.fetch())` gives, in `bdsite/release.py`). |
| `bdsite/` | The program: `site.py` (pages, addresses, texts), `markdown.py` (the converter), `layout.py` (what the pages share), `pages/` (each kind of page), `defects.py` (the defects that the site warns about), `check.py` (the checks). |
| `tools/` | The two programs that make the pictures, run by hand. |

The documentation is not here: the site shows [`docs/`](../docs/README.md) as it is.

The application opens it, in the language of the interface (**File › Help › Online documentation**, F1): at
`docs/`, `fr/docs/`, `de/docs/`, `es/docs/` or `it/docs/`. These addresses must not move: a version of the
application keeps them once it is published. A language added to the site is added to
`src/bdstyler/gui/links.py` too.

## Changing a text

Edit `texts/en.toml`, then the four other languages: a key that is missing, a link that differs or a list of
another length stops the build. `{version}`, `{date}` and `{size}` are filled in at the build: a text never
names the current version. **Nothing on the site may promise more than
[what was tried](../docs/advanced-guide/10-compatibility-and-limits.md).**

The register is the one of the guides: French « vous », German “Sie”, Spanish “tú”, Italian “tu”.

## Warning about a defect

A text that is there because of a defect of BDStyler has `until = "<name of the defect>"`: a step of the
installation, a question, or a table that its page can do without and reads with `.get`, as
`[download.defect_linux]`. `bdsite/defects.py` gives, for each defect, the first version that does not have
it, empty as long as there is none. The site leaves these texts out by itself once it offers that version or
a later one; `tests/website` builds the pages with them and without them.

The commit that corrects a defect writes this version there, and replaces what the documentation says about
the defect (the guide, the known limits, the README of the repository) by one sentence for those who still
have an older version: "Before X.Y.Z, BDStyler cannot use the ffmpeg of most recent Linux systems". The
documentation goes online with that commit, before the release is out: name the version, not "the latest one".
`tests/website` checks that one does not go without the other, and fails when the application no longer has a
defect that the site still warns about.

## Writing a tutorial

A file begins with its facts, between two lines of `+++`, then Markdown:

```text
+++
title = "A wedding disc"
summary = "Four videos that follow each other, a photo in the background, copies for the family."
goal = "What the reader will have at the end."
minutes = 20
needs = ["BDStyler, [installed](page:download)"]
cover = "wedding"
+++

## 1. Choose the template

Click **New**, then…

![What the picture shows](wedding-titles)
```

* The steps are numbered from 1; a last part without a number (`## What next`) may follow.
* **Bold is for what one reads on the screen, and for keys.** The build looks for each word in bold in the
  catalogs of the interface, in the language of the page.
* Links: `page:download`, `tutorial:look`, `guide:07-buttons`, `advanced:05-templates`, `reference:commands`,
  `repo:issues`, `latest:`, `youtube:` (the channel of the video tutorials, `CHANNEL` in
  `bdsite/config.py`); an anchor is always the one of the **English** chapter or step.
* Every language has the same steps and the same number of minutes.
* `video = "https://…"` adds a button that leads to the tutorial as a video.

## Making the pictures

They are photographs of the application itself, made in the five languages without a window on the screen:

```powershell
python website/tools/make_screens.py --work C:/BDStyler                              # everything
python website/tools/make_screens.py --work C:/BDStyler --languages en --only wedding  # one part
python website/tools/make_covers.py                                                  # the cases and the discs
```

`make_screens.py` follows the steps of the tutorials on small films that it makes with ffmpeg, and burns on
a drive that exists in memory only. Run it when a window that the site shows has changed; when a step no
longer exists, it stops, and the text has to follow. `make_covers.py` draws the cases of the templates and
the printed discs, and needs Chrome. The pictures of the guide are those of `docs/images/`, which
`tools/make_screenshots.py` makes.

## Testing

`python -m pytest tests/website` builds the whole site and tests the converter, the release and the labels;
`node --test tests/website/*.test.mjs` tests the detection of the system, the language offered and the search.

The search looks for the words of a question in the titles and the texts of the documentation, the tutorials
and the questions. It leaves out the small ones ("how do I"), which `static/js/search.js` lists for the five
languages, knows the British spelling of a few words, and lets a long question miss some of its words: see
`find` in the same file.
