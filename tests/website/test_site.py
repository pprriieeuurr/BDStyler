"""The web site (``website/``), built whole from the texts, the tutorials and the documentation of
the repository: the build checks its links, its pictures and its words, so that a chapter that is
renamed or a label that changes in the application is seen here, and not by a reader.

Nothing is downloaded: the release is the one kept in ``website/data/release.json``, and the site
goes without its fonts. ``.github/workflows/pages.yml`` builds the real one.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path
from types import ModuleType
from typing import Any
from xml.etree import ElementTree

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "website"))

from bdsite import check, defects, fonts, labels, release, texts
from bdsite.config import (
    ADDRESS,
    BOOKS,
    CHANNEL,
    DEFAULT,
    LANGUAGES,
    PAGES,
    REPOSITORY,
    ROOT,
    WEBSITE,
)
from bdsite.pages import docs
from bdsite.site import Page, Site, View, load_texts

from bdstyler import cli
from bdstyler.core.settings import SettingsStore
from bdstyler.encoders.ffprobe import run_probe
from bdstyler.tasks import BackendUnavailableError


def load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


website_build = load(WEBSITE / "build.py", "website_build")
ANSWER = json.loads((WEBSITE / "data" / "release.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Any, list[str]]:
    out = tmp_path_factory.mktemp("website") / "site"
    source = str(WEBSITE / "data" / "release.json")
    site, faults = website_build.build(out, release_source=source, font_source="none")
    return out, site, faults


def test_the_site_is_built_without_a_fault(built: tuple[Path, Any, list[str]]) -> None:
    _, site, faults = built
    assert not faults, "\n".join(faults)
    assert not site.warnings, "\n".join(site.warnings)


def test_every_page_exists_in_every_language(built: tuple[Path, Any, list[str]]) -> None:
    out, site, _ = built
    assert list(site.texts) == list(LANGUAGES)
    english_only = {book.key for book in BOOKS if book.languages == (DEFAULT,)}
    keys = {key for key, language in site.pages if language == DEFAULT and key != "notfound"}
    assert set(PAGES) <= keys
    for key in keys:
        languages = {language for name, language in site.pages if name == key}
        alone = key.partition(":")[0] in english_only
        assert languages == ({DEFAULT} if alone else set(LANGUAGES)), key
    assert (out / "index.html").is_file() and (out / "fr" / "index.html").is_file()
    assert '<html lang="en"' in (out / "index.html").read_text(encoding="utf-8")


def test_the_application_opens_pages_that_the_site_has(built: tuple[Path, Any, list[str]]) -> None:
    """**Online documentation** (F1) opens the documentation in the language of the interface, or
    in English if the site does not have it. A version of the application keeps these addresses
    once it is published: the pages must not move."""
    from bdstyler.gui import links
    from bdstyler.i18n import available_languages

    _, site, _ = built
    for language in sorted({*LANGUAGES, *available_languages(), "pt"}):
        page = site.find("docs", language)
        assert links.documentation_url(language) == ADDRESS + page.folder, language


def test_the_map_of_the_site_names_every_page(built: tuple[Path, Any, list[str]]) -> None:
    out, site, _ = built
    names = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ElementTree.parse(out / "sitemap.xml").getroot()
    found = [element.text for element in root.findall("s:url/s:loc", names)]
    assert found == [ADDRESS + page.folder for page in site.pages.values() if not page.file]


def test_the_search_leads_to_sections_that_exist(built: tuple[Path, Any, list[str]]) -> None:
    out = built[0]
    for language in LANGUAGES:
        path = out / "assets" / "search" / f"{language}.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        assert len(index["sections"]) > 300, language
        read: dict[str, set[str]] = {}
        for folder, title, kind, foreign in index["pages"]:
            assert title and kind and foreign in (0, 1)
            read[folder] = set(check.read(out / folder / "index.html").ids)
        for number, anchor, _, _ in index["sections"]:
            folder = index["pages"][number][0]
            assert not anchor or anchor in read[folder], (folder, anchor)


def page_of(out: Path, language: str, name: str) -> str:
    folder = out / name if language == DEFAULT else out / language / name
    return (folder / "index.html").read_text(encoding="utf-8")


def test_the_channel_of_the_videos_is_linked(built: tuple[Path, Any, list[str]]) -> None:
    link = f'href="{CHANNEL}" rel="noopener"'
    for language in LANGUAGES:
        # At the bottom of every page, and at the top of the tutorials as well.
        assert page_of(built[0], language, "faq").count(link) == 1, language
        assert page_of(built[0], language, "tutorials").count(link) == 2, language


def test_a_system_without_bdstyler_is_told_so(built: tuple[Path, Any, list[str]]) -> None:
    """An iPhone, a Chromebook or an old Windows: the page says it before what it offers."""
    for language in LANGUAGES:
        before, found, _ = page_of(built[0], language, "download").partition('<div class="cases')
        assert found, language
        for system in ("ios", "chromeos", "old"):
            assert before.count(f'<p class="v v-{system} without">') == 1, (language, system)


def test_a_link_to_a_book_in_english_says_so(built: tuple[Path, Any, list[str]]) -> None:
    for language in LANGUAGES:
        links = re.findall(r'<a class="book [^>]*>', page_of(built[0], language, "docs"))
        assert len(links) == len(BOOKS), language
        in_english = [' hreflang="en"' in link for link in links]
        assert in_english == [language not in book.languages for book in BOOKS], language


def test_the_page_of_a_wrong_address_works_at_any_depth(
    built: tuple[Path, Any, list[str]],
) -> None:
    page = check.read(built[0] / "404.html")
    for address in [*page.files, *(address for address, _ in page.links)]:
        assert address.startswith(("https://", "/BDStyler/", "#")), address


#: Something wrong at the end of a page, and what the checks must say of it.
FAULTS = {
    '<p><a href="nowhere/">x</a></p>': "a link to a page that does not exist: nowhere/",
    '<p><a href="#nowhere">x</a></p>': "a link to an anchor that does not exist: #nowhere",
    '<p><a href="/BDStyler/faq">x</a></p>': "a link that GitHub Pages would redirect",
    '<p><a href="javascript:x()">x</a></p>': "an address that was not expected",
    '<p><a href="https://example.org/">x</a></p>': "a link to the outside without rel=noopener",
    f'<p><a rel="noopener" href="{REPOSITORY}/releases/download/v0/a.exe">x</a></p>': (
        "a file that the release does not have"
    ),
    '<img src="nothing.webp" alt="" width="1" height="1">': "a file that does not exist",
    '<img src="https://example.org/a.png" alt="" width="1" height="1">': "a file from elsewhere",
    '<img src="/BDStyler/assets/img/all/icon.png" alt="">': "a picture without its alt or its size",
    "<p><b>x</p>": "</p> closes <b>",
    '<p id="twice">x</p><p id="twice">y</p>': "the id twice is there 2 times",
    "<p>Version {version}</p>": "something was not filled in",
    "<p>A **word**</p>": "something was not filled in",
    "<h1>x</h1>": "it does not have exactly one <h1>",
    "<h2>x</h2><h4>y</h4>": "the heading “y” (h4) comes under an h2",
    '<p><a href="#main"></a></p>': "a <a> without a name",
    '<p style="color:red">x</p>': "<p> has an attribute style",
    '<p onclick="x()">x</p>': "<p> has an attribute onclick",
    "<script>x()</script>": "a script written in the page",
    "<style>p{}</style>": "a style written in the page",
}
#: The same in the head of a page: what is replaced there, and by what.
HEADS = {
    ('<meta name="description" content="', '<meta name="description" content="&amp;#x27;'): (
        "escaped twice"
    ),
    ('<meta property="og:title" content="', '<meta property="og:title" content="&amp;quot;'): (
        "escaped twice"
    ),
    ('<link rel="canonical" href="', '<link rel="canonical" href="https://example.org/'): (
        "it says that its address is"
    ),
    ("</title>", "</title><title>x</title>"): "a title of 1 characters",
}


def test_the_checks_find_what_is_wrong(built: tuple[Path, Any, list[str]]) -> None:
    """Each fault is put in a page of its own; the checks read the whole site once."""
    out, site, _ = built
    downloads = {asset.url for asset in site.release.files.values()}
    pages = iter(sorted((out / "docs").rglob("index.html")))
    before, expected = {}, {}
    for (old, new), message in [
        *((("</main>", f"{fault}</main>"), message) for fault, message in FAULTS.items()),
        *HEADS.items(),
    ]:
        path = next(pages)
        text = before[path] = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, old
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
        expected[path.relative_to(out).as_posix()] = message
    try:
        found = list(check.check(out, downloads, preview=False))
    finally:
        for path, text in before.items():
            path.write_text(text, encoding="utf-8", newline="\n")
    for name, message in expected.items():
        assert any(fault.startswith(f"{name}: ") and message in fault for fault in found), message
    assert {fault.partition(": ")[0] for fault in found} == set(expected)
    assert not list(check.check(out, downloads, preview=False))


def test_one_language_is_built_with_english(tmp_path: Path) -> None:
    source = str(WEBSITE / "data" / "release.json")
    out = tmp_path / "site"
    site, faults = website_build.build(
        out, release_source=source, font_source="none", languages=["it"]
    )
    assert not faults
    assert list(site.texts) == ["en", "it"]


def test_the_folder_of_something_else_is_not_emptied(tmp_path: Path) -> None:
    (tmp_path / "photo.jpg").write_bytes(b"mine")
    source = str(WEBSITE / "data" / "release.json")
    with pytest.raises(SystemExit, match="something else"):
        website_build.build(tmp_path, release_source=source, font_source="none")
    assert (tmp_path / "photo.jpg").read_bytes() == b"mine"


# ------------------------------------------------------------------ the release


def test_the_files_of_a_release_have_the_names_that_the_packages_get() -> None:
    package_app = load(ROOT / "tools" / "package_app.py", "website_package_app")
    made = set()
    for system, architectures in (
        ("win32", ("x64", "arm64")),
        ("darwin", ("x64", "arm64")),
        ("linux", ("x64", "arm64")),
    ):
        for architecture in architectures:
            made |= set(package_app.package_names("9.8.7", system, architecture).values())
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "packages/BDStyler-$version-android-arm64.apk" in workflow
    assert "> SHA256SUMS.txt" in workflow
    made |= {"BDStyler-9.8.7-android-arm64.apk", "SHA256SUMS.txt"}
    assert {name.format(version="9.8.7") for name in release.FILES.values()} == made


def changed(**changes: object) -> dict[str, Any]:
    return {**copy.deepcopy(ANSWER), **changes}


def test_a_release_gives_its_version_its_date_and_its_files() -> None:
    found = release.read(ANSWER)
    assert re.fullmatch(r"\d+\.\d+\.\d+", found.version)
    assert ANSWER["tag_name"] == f"v{found.version}"
    assert found.day.isoformat() == ANSWER["published_at"][:10]
    assert set(found.files) == set(release.FILES)
    assert all(re.fullmatch(r"[0-9a-f]{64}", asset.sha256) for asset in found.files.values())


def test_the_books_say_when_they_are_ahead_of_the_release(
    built: tuple[Path, Any, list[str]],
) -> None:
    from bdstyler import __version__

    _, site, _ = built
    view = View(site, site.find("docs", DEFAULT))
    major, minor = (int(part) for part in site.release.minor.split("."))
    assert docs.ahead(view, site.release.minor) == docs.ahead(view, f"{major - 1}.99") == ""
    line = docs.ahead(view, f"{major}.{minor + 10}")
    assert f"{major}.{minor + 10}" in line and site.release.version in line
    assert __version__.startswith(f"{docs.described()}.")


@pytest.mark.parametrize(
    ("answer", "what"),
    [
        (changed(prerelease=True), "not a stable release"),
        (changed(draft=True), "not a stable release"),
        (changed(tag_name="v9.0.0rc1"), "not the tag of a stable release"),
        (changed(tag_name="v9.0.0"), "has no file"),
        (changed(assets=[]), "has no file"),
    ],
)
def test_a_release_that_cannot_be_offered_stops_the_build(
    answer: dict[str, Any], what: str
) -> None:
    with pytest.raises(release.ReleaseError, match=what):
        release.read(answer)


@pytest.mark.parametrize(
    ("language", "first", "second"),
    [
        ("en", "January 1, 2027", "January 2, 2027"),
        ("fr", "1er janvier 2027", "2 janvier 2027"),
        ("de", "1. Januar 2027", "2. Januar 2027"),
        ("es", "1 de enero de 2027", "2 de enero de 2027"),
        ("it", "1º gennaio 2027", "2 gennaio 2027"),
    ],
)
def test_the_date_is_the_one_that_the_language_writes(
    language: str, first: str, second: str
) -> None:
    page = Page("home", language, "", lambda view: pytest.fail("not rendered"))
    for day, expected in ((1, first), (2, second)):
        found = release.read(changed(published_at=f"2027-01-0{day}T10:00:00Z"))
        assert View(Site(found, website_build.load_texts()), page).day() == expected


def test_the_latest_release_is_asked_to_github(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []

    def answer(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        asked.append((request.full_url, request.get_header("Authorization")))
        return io.BytesIO(json.dumps(ANSWER).encode())

    monkeypatch.setattr(urllib.request, "urlopen", answer)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert release.read(release.slim(release.fetch())) == release.read(ANSWER)
    monkeypatch.setenv("GITHUB_TOKEN", "a-token")
    release.fetch()
    address = "https://api.github.com/repos/pprriieeuurr/BDStyler/releases/latest"
    assert asked == [(address, None), (address, "Bearer a-token")]


def test_the_fonts_are_the_ones_expected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in (("package/files/a.woff2", b"wOF2 a"), ("package/LICENSE", b"free")):
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    archive = buffer.getvalue()
    digest = base64.b64encode(hashlib.sha512(archive).digest()).decode()
    package = {
        "url": "https://registry.example/a.tgz",
        "integrity": f"sha512-{digest}",
        "files": {"package/files/a.woff2": "a.woff2", "package/LICENSE": "a.txt"},
    }
    monkeypatch.setattr(fonts, "_packages", lambda: [package])
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_, **__: io.BytesIO(archive))
    fonts.write(tmp_path / "good", "fetch")
    written = {path.name: path.read_bytes() for path in (tmp_path / "good").rglob("*.*")}
    assert written == {"a.woff2": b"wOF2 a", "a.txt": b"free"}

    other = archive[:-1] + bytes([archive[-1] ^ 1])
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_, **__: io.BytesIO(other))
    with pytest.raises(fonts.FontError, match="is not the package that was expected"):
        fonts.write(tmp_path / "bad", "fetch")
    assert not (tmp_path / "bad").exists()


def test_a_file_from_elsewhere_is_not_offered() -> None:
    answer = changed()
    for asset in answer["assets"]:
        asset["browser_download_url"] = asset["browser_download_url"].replace(
            "github.com/pprriieeuurr", "github.com/someone"
        )
    with pytest.raises(release.ReleaseError, match="an address that was not expected"):
        release.read(answer)


# ------------------------------------------------------------------ the defects of the release


@pytest.mark.parametrize(
    ("fixed", "warned"),
    [("", True), ("2.1.10", True), ("2.2.0", True), ("2.1.9", False), ("2.1.8", False)],
)
def test_a_warning_lasts_as_long_as_the_defect(
    monkeypatch: pytest.MonkeyPatch, fixed: str, warned: bool
) -> None:
    monkeypatch.setitem(defects.FIXED_IN, "linux-ffmpeg", fixed)
    about = {"text": "Careful", "until": "linux-ffmpeg"}
    written = {"steps": [{"title": "Install"}, about], "page": {"note": about, "title": "Get it"}}
    without = {"steps": [{"title": "Install"}], "page": {"title": "Get it"}}
    assert defects.current(written, "2.1.9") == (written if warned else without)


def test_a_warning_about_an_unknown_defect_stops_the_build() -> None:
    with pytest.raises(KeyError, match="linux-fmpeg"):
        defects.current({"note": {"text": "Careful", "until": "linux-fmpeg"}}, "2.1.9")


@pytest.mark.parametrize("warned", [True, False])
def test_the_pages_warn_about_ffmpeg_on_linux_until_it_is_corrected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, warned: bool
) -> None:
    offered = release.read(ANSWER).version
    monkeypatch.setitem(defects.FIXED_IN, "linux-ffmpeg", "" if warned else offered)
    source = str(WEBSITE / "data" / "release.json")
    out = tmp_path / "site"
    _, faults = website_build.build(
        out, release_source=source, font_source="none", languages=["fr"]
    )
    assert not faults, "\n".join(faults)
    for language in ("en", "fr"):
        page, questions = (page_of(out, language, name) for name in ("download", "faq"))
        # the steps are read twice: on the page, and in the window that follows a download
        assert page.count("mkdir -p ~/bdstyler-ffmpeg") == (2 if warned else 0), language
        # one for each processor: the page shows that of the reader
        assert page.count("of-warning") == (2 if warned else 0), language
        assert questions.count('id="linux-videos"') == (1 if warned else 0), language


#: How the guide begins what it says of the systems that this defect concerns.
RECENT_LINUX = {
    "en": "On a recent Linux",
    "fr": "Sur un Linux récent",
    "de": "Auf einem neueren Linux",
    "es": "En un Linux reciente",
    "it": "Su un Linux recente",
}


def test_the_documentation_warns_about_ffmpeg_on_linux_until_it_is_corrected() -> None:
    """It is read on GitHub too, where nothing leaves by itself."""
    waiting = not defects.FIXED_IN["linux-ffmpeg"]
    commands = {
        step["command"]
        for text in load_texts().values()
        for step in text["install"]["linux"]["steps"]
        if step.get("until") == "linux-ffmpeg"
    }
    (command,) = commands
    for language in LANGUAGES:
        guide = ROOT / "docs" / "user-guide" / language
        installing = (guide / "02-installing.md").read_text(encoding="utf-8")
        trouble = (guide / "11-troubleshooting.md").read_text(encoding="utf-8")
        assert (f"\n> {command}\n" in installing) is waiting, language
        assert ("(02-installing.md#linux)" in trouble) is waiting, language
        for chapter, places in ((installing, 2), (trouble, 1)):
            found = " ".join(chapter.split()).count(RECENT_LINUX[language])
            assert found == (places if waiting else 0), language
    for name in ("README.md", "docs/advanced-guide/10-compatibility-and-limits.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert ("user-guide/en/02-installing.md#linux)" in text) is waiting, name


@pytest.mark.usefixtures("language")
def test_the_site_is_told_when_ffmpeg_is_corrected_on_linux(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whoever corrects the defect may not know that the site warns about it.

    BDStyler starts here as its package for Linux does: PyInstaller has put the folder of its
    libraries in ``LD_LIBRARY_PATH``. Has it left when a video is read?
    """
    own = os.path.join(os.sep, "opt", "bdstyler", "_internal")
    given: list[str | None] = []

    def start(*_: Any, env: Any = None, **__: Any) -> None:
        given.append((os.environ if env is None else env).get("LD_LIBRARY_PATH"))
        raise OSError("not started")

    monkeypatch.setattr(sys, "_MEIPASS", own, raising=False)
    monkeypatch.setattr(os, "environ", {**os.environ, "LD_LIBRARY_PATH": own})
    monkeypatch.setattr(subprocess, "Popen", start)
    assert cli.main(["--version"], settings=SettingsStore(None, environ={})) == 0
    with pytest.raises(BackendUnavailableError):
        run_probe(Path(__file__), ffprobe="ffprobe")
    waiting = not defects.FIXED_IN["linux-ffmpeg"]
    assert (given[-1] == own) is waiting, (
        "website/bdsite/defects.py does not say what the application does: see 'Warning about a "
        "defect' in website/README.md"
    )


# ------------------------------------------------------------------ the texts and the labels


def test_a_translation_is_compared_with_the_english_texts() -> None:
    english = {
        "a": "Go to [x](page:faq), {count} `y`",
        "b": ["one", "two"],
        "c": {"d": "**z**"},
        "e": {"command": "make x"},
    }
    good = {
        "a": "{count} `y` : [x](page:faq)",
        "b": ["un", "deux"],
        "c": {"d": "**w**"},
        "e": {"command": "make x"},
    }
    assert not list(texts.differences(english, good))
    bad = {
        "a": "[x](page:docs) `z`",
        "b": ["un"],
        "c": {"d": "w", "e": ""},
        "e": {"command": "faire x"},
    }
    found = "\n".join(texts.differences(english, bad))
    for expected in (
        "a: not the same values",
        "a: not the same links",
        "a: not the same code",
        "b: 1 items, 2 in English",
        "c.d: not as many words in bold",
        "c.e: not in English",
        "e.command: not the same as in English",
    ):
        assert expected in found


@pytest.mark.parametrize(
    ("language", "text"),
    [
        ("en", "Click **File › Save as template**, then **Ctrl+Z**, **F5** or **Page Down**."),
        ("fr", "Cliquez sur **Fichier › Enregistrer comme modèle**, ou **Ctrl+Z**, **Pg Suiv**."),
        ("de", "**Datei**, **Strg+Z**, **Bild ab**"),
        ("es", "**Archivo**, **Ctrl+Z**, **AvPág**"),
        ("it", "**File**, **Ctrl+Z**, **Pag giù**"),
    ],
)
def test_the_labels_of_the_application_are_known(language: str, text: str) -> None:
    assert not list(labels.unknown(text, language))


def test_a_label_that_the_application_does_not_have_is_found_with_its_line() -> None:
    text = "**File**\n\n```\n**not read**\n```\nClick **Save the disc** or **File › Nowhere**."
    assert list(labels.unknown(text, "en")) == [(6, "Save the disc"), (6, "File › Nowhere")]
