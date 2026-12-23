"""Builds the web site of BDStyler.

    python website/build.py                    a preview, in out/site
    python website/build.py --serve            the same, then shows it on http://localhost:8765
    python website/build.py --release fetch --fonts fetch      the real site, as the CI makes it

Python alone is needed (3.11 or newer): no library, no Node. ``website/README.md`` says how the
site is written and how to add to it.
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bdsite import check, defects, fonts, labels, release, search
from bdsite.config import ADDRESS, DEFAULT, DOCS, LANGUAGES, PAGES, ROOT, STATIC, WEBSITE
from bdsite.layout import DETECT, LANGUAGE, SCRIPT, STYLES, document
from bdsite.pages import docs, download, faq, home, notfound, templates, tutorials
from bdsite.site import Content, Page, Render, Site, SiteError, View, digest, load_texts
from bdsite.texts import differences

#: Tells GitHub Pages to publish the files as they are; also says that a folder is the site.
MARK = ".nojekyll"


def build(
    out: Path, *, release_source: str, font_source: str, languages: list[str] | None = None
) -> tuple[Site, list[str]]:
    """Writes the site in ``out``, emptied first. Returns it with its faults."""
    texts = load_texts()
    if languages:
        # English is always made: the others are compared with it, and link to it.
        texts = {language: texts[language] for language in dict.fromkeys([DEFAULT, *languages])}
    faults = [
        f"{language}.toml: {difference}"
        for language in texts
        if language != DEFAULT
        for difference in differences(texts[DEFAULT], texts[language])
    ]
    if faults:
        return Site(release.load(str(WEBSITE / "data" / "release.json")), texts), faults
    kind = "web" if font_source == "web" else "files" if font_source != "none" else "none"
    offered = release.load(release_source)
    site = Site(release=offered, texts=defects.current(texts, offered.version), fonts=kind)
    library = docs.read(list(texts))
    lessons = {language: tutorials.load(language) for language in texts}
    for language in texts:
        if [x.slug for x in lessons[language]] != [x.slug for x in lessons[DEFAULT]]:
            faults.append(f"the tutorials are not the same in {language} and in {DEFAULT}")
        if [x.minutes for x in lessons[language]] != [x.minutes for x in lessons[DEFAULT]]:
            faults.append(f"the tutorials do not take the same time in {language} and in {DEFAULT}")
        faults += [
            f"{tutorial.source}:{line}: “{label}” is not a label of the application, nor a key"
            for tutorial in lessons[language]
            for line, label in labels.unknown(tutorial.text, language)
        ]
    if faults:
        return site, faults
    _pages(site, library, lessons)

    if out.exists():
        _empty(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARK).write_text("", encoding="utf-8")
    versions = _styles_and_scripts(out, lessons[DEFAULT], fonts=site.fonts)
    if site.fonts == "files":
        fonts.write(out, font_source)
    contents: dict[tuple[str, str], Content] = {}
    for key, page in site.pages.items():
        view = View(site, page)
        content = page.render(view)
        contents[key] = content
        path = out / page.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document(view, content, versions), encoding="utf-8", newline="\n")
    for language in texts:
        path = out / "assets" / "search" / f"{language}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(search.index(site, language, contents), encoding="utf-8", newline="\n")
    _pictures(out, site)
    _map(out, site)
    downloads = {asset.url for asset in site.release.files.values()}
    faults += check.check(out, downloads, preview=site.fonts == "web")
    return site, faults


def _pages(site: Site, library: docs.Library, lessons: dict[str, list[tutorials.Tutorial]]) -> None:
    """Declares every page, before any is written: they link to each other."""
    for language in site.texts:
        prefix = "" if language == DEFAULT else f"{language}/"
        its = lessons[language]
        renders: dict[str, Render] = {
            "home": functools.partial(home.render, tutorials=its),
            "download": download.render,
            "templates": templates.render,
            "tutorials": functools.partial(tutorials.render_all, tutorials=its),
            "docs": functools.partial(docs.render_home, library=library),
            "faq": faq.render,
        }
        for key, path in PAGES.items():
            site.add(Page(key, language, f"{prefix}{path}".rstrip("/"), renders[key]))
        for tutorial, original in zip(its, lessons[DEFAULT], strict=True):
            render = functools.partial(tutorials.render_one, tutorial=tutorial, tutorials=its)
            path = f"{prefix}tutorials/{tutorial.slug}"
            anchors = tutorials.anchors(tutorial)
            if len(anchors) != len(tutorials.anchors(original)):
                raise SiteError(f"{tutorial.source}: not the same headings as {original.source}")
            site.add(Page(f"tutorial:{tutorial.slug}", language, path, render, anchors=anchors))
    for (_, language), chapters in library.chapters.items():
        prefix = "" if language == DEFAULT else f"{language}/"
        for chapter in chapters:
            anchors = [heading.anchor for heading in chapter.document.headings]
            english = library.book(chapter.book.key, DEFAULT)
            model = next(other for other in english if other.name == chapter.name)
            levels = [heading.level for heading in chapter.document.headings]
            if levels != [heading.level for heading in model.document.headings]:
                raise SiteError(f"{chapter.source}: not the same headings as {model.source}")
            if bool(chapter.summary) != bool(model.summary):
                raise SiteError(f"{chapter.source}: a line says what it holds in one language only")
            render = functools.partial(docs.render_chapter, library=library, chapter=chapter)
            site.add(
                Page(chapter.key, language, f"{prefix}{chapter.folder}", render, anchors=anchors)
            )
    site.add(Page("notfound", DEFAULT, "", notfound.render, file="404.html"))


def _empty(out: Path) -> None:
    """Empties the folder of the site, after making sure that it is one."""
    if any(out.iterdir()) and not (out / MARK).is_file():
        raise SystemExit(f"{out} holds something else than the site: choose another folder")
    shutil.rmtree(out)


def _styles_and_scripts(
    out: Path, lessons: list[tutorials.Tutorial], *, fonts: str
) -> dict[str, str]:
    """Writes the styles in one file and copies the scripts; returns the version of each."""
    sheets = sorted((STATIC / "css").glob("*.css"))
    if fonts == "files":
        sheets.insert(0, STATIC / "fonts.css")
    styles = "\n".join(path.read_text(encoding="utf-8") for path in sheets)
    # The thickness of the spines of the box set: a page has no style written in it.
    minutes = sorted({tutorial.minutes for tutorial in lessons})
    styles += "\n" + "\n".join(f".box .t{value}{{--t:{value}}}" for value in minutes) + "\n"
    path = out / STYLES
    path.parent.mkdir(parents=True)
    path.write_text(styles, encoding="utf-8", newline="\n")
    versions = {STYLES: digest(path)}
    folder = out / "assets" / "js"
    folder.mkdir(parents=True)
    # A module that imports another is written after it, with the version of the other.
    for name in ("search.js", "detect.js", "language.js", "site.js"):
        text = (STATIC / "js" / name).read_text(encoding="utf-8")
        for other, version in versions.items():
            if other.endswith(".js"):
                file = other.rpartition("/")[2]
                text = text.replace(f'"./{file}"', f'"./{file}?v={version}"')
        path = folder / name
        path.write_text(text, encoding="utf-8", newline="\n")
        versions[f"assets/js/{name}"] = digest(path)
    assert {STYLES, SCRIPT, DETECT, LANGUAGE} <= set(versions)
    return versions


def _pictures(out: Path, site: Site) -> None:
    """Copies the pictures that the pages show, and those only."""
    for address in sorted(site.pictures):
        folder, _, name = address.removeprefix("assets/img/").partition("/")
        source = DOCS / "images" / name if folder == "docs" else STATIC / "img" / folder / name
        path = out / address
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)


def _map(out: Path, site: Site) -> None:
    """The map of the site for the search engines, with the translations of each page. (They read
    a ``robots.txt`` at the root of a host only: this site is in a folder, and has none.)"""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for page in site.pages.values():
        if page.file:
            continue
        lines.append(f"<url><loc>{html.escape(ADDRESS + page.folder)}</loc>")
        others = site.translations(page)
        if len(others) > 1:
            for language, other in others.items():
                lines.append(
                    f'<xhtml:link rel="alternate" hreflang="{language}" '
                    f'href="{html.escape(ADDRESS + other.folder)}"/>'
                )
        lines.append("</url>")
    lines.append("</urlset>\n")
    (out / "sitemap.xml").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def serve(out: Path, port: int) -> None:
    """Shows the site under the path that it has on GitHub Pages."""
    base = re.sub(r"^https?://[^/]+", "", ADDRESS)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path: str) -> str:
            if not path.startswith(base):
                return str(out / "404.html")
            return super().translate_path("/" + path[len(base) :])

        def send_error(
            self, code: int, message: str | None = None, explain: str | None = None
        ) -> None:
            if code != 404:
                super().send_error(code, message, explain)
                return
            body = (out / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    handler = functools.partial(Handler, directory=str(out))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"http://localhost:{port}{base}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


def main() -> int:
    parser = argparse.ArgumentParser(description="Builds the web site of BDStyler.")
    parser.add_argument("--out", type=Path, default=ROOT / "out" / "site", help="where to write it")
    parser.add_argument(
        "--release",
        default=str(WEBSITE / "data" / "release.json"),
        help='a file with the answer of GitHub, or "fetch" to ask for the latest release',
    )
    parser.add_argument(
        "--fonts",
        default="web",
        help='a folder with the files of the fonts, "fetch" to download them, "web" for a preview '
        'that takes them from Google Fonts, "none" for the fonts of the computer',
    )
    parser.add_argument(
        "--languages", nargs="+", choices=list(LANGUAGES), help="some only, and English"
    )
    parser.add_argument("--serve", type=int, nargs="?", const=8765, help="then show it (port)")
    arguments = parser.parse_args()
    out = arguments.out.resolve()
    site, faults = build(
        out,
        release_source=arguments.release,
        font_source=arguments.fonts,
        languages=arguments.languages,
    )
    for warning in site.warnings:
        print(f"warning: {warning}")
    for fault in faults:
        print(f"error: {fault}")
    if faults:
        return 1
    languages = ", ".join(site.texts)
    print(f"BDStyler {site.release.version}, {len(site.pages)} pages in {languages}: {out}")
    if arguments.serve:
        serve(out, arguments.serve)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
