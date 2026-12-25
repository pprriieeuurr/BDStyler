"""The first page: the front of the case, its spine, its back, and what is inside."""

from __future__ import annotations

from typing import Any

from ..config import ADDRESS, REPOSITORY
from ..layout import after_download, download_block, structured
from ..site import Content, View
from .tutorials import Tutorial, spines

#: The cases of the shelf, from left to right; the wide one in the middle stands in front.
SHELF = ("series", "concert", "travel", "birthday", "wedding", "memories", "show", "sport", "movie")
#: The part of the window that each step talks about: a picture and its place in the styles.
STEPS = ("menus", "canvas", "button", "simulation", "compile", "burn")

#: The technical block of the back cover: the text, what is written large, the width (out of 36).
FACTS: tuple[tuple[str, tuple[str, ...] | str, int], ...] = (
    ("picture", "marks", 11),
    ("sound", "words", 10),
    ("subtitles", ("SRT", "ASS", "SSA", "WebVTT"), 15),
    ("menus", "words", 14),
    ("chapters", "words", 11),
    ("discs", ("BD-R", "BD-RE", "ISO"), 11),
    ("interface", ("EN", "FR", "DE", "ES", "IT"), 11),
    ("systems", "icons", 14),
    ("license", "words", 11),
)
SYSTEMS = (("windows", "Windows"), ("macos", "macOS"), ("linux", "Linux"), ("android", "Android"))


def facts(view: View) -> str:
    cells = []
    for name, marks, width in FACTS:
        texts = view.get(f"home.facts.{name}")
        title, *large, text = texts
        if marks == "words":
            shown = f'<p class="fact-words">{view.md(large[0])}</p>'
        elif marks == "icons":
            icons = "".join(view.icon(icon, 36) for icon, _ in SYSTEMS)
            shown = f'<p class="fact-marks">{icons}</p>'
        else:
            words = view.get(f"home.facts.{name}_marks") if marks == "marks" else marks
            shown = (
                f'<p class="fact-marks">{"".join(f"<b>{view.md(word)}</b> " for word in words)}</p>'
            )
        cells.append(
            f'<div class="fact w{width}"><h3>{view.md(title)}</h3>{shown}<p>{view.md(text)}</p></div>'
        )
    return f'<div class="facts">{"".join(cells)}</div>'


def sticker(view: View, name: str, room: int) -> str:
    """A round sticker; its letters are smaller when a line has more of them than ``room``, which
    is less in a sticker of three lines: the circle is narrower at its top and at its bottom."""
    text = view.get(f"home.{name}.sticker")
    lines = text.split("\n")
    if len(lines) > 2:
        room -= 1
    size = ' class="long"' if max(map(len, lines)) > room else ""
    return f'<p class="sticker {name}-sticker"><b{size}>{view.title(text)}</b></p>'


def cover(view: View) -> str:
    return f"""<section class="cover">
<div class="in">
<div class="cover-words">
<h1>{view.tt("home.cover.title")}</h1>
<p class="cover-text">{view.tt("home.cover.text")}</p>
{download_block(view, place="cover")}
</div>
<div class="cover-things">
{view.img("disc-summer", view.tw("home.cover.disc_alt"), cls="cover-disc", eager=True)}
{view.img("case-movie-large", view.tw("home.cover.case_alt"), cls="cover-case", eager=True)}
{sticker(view, "cover", 8)}
</div>
</div>
</section>
<div class="spine-band"><div class="in"><b>BDStyler</b><span>{view.release.version}</span>{
        "".join(
            f'<span class="system">{view.icon(icon, 22)}{name}</span>' for icon, name in SYSTEMS
        )
    }</div></div>"""


def back(view: View) -> str:
    return f"""<section class="back"><div class="sheet">
<h2>{view.t("home.back.title")}</h2>
<div class="synopsis"><p class="lead">{view.t("home.back.lead")}</p><p>{view.t("home.back.text")}</p></div>
<div class="photos">
<figure class="photo-window">{view.opened("window-dark", view.tw("home.back.window_alt"))}<figcaption>{view.t("home.back.window")}</figcaption></figure>
<figure>{view.opened("crop-templates", view.tw("home.back.templates_alt"))}<figcaption>{view.t("home.back.templates")}</figcaption></figure>
<figure>{view.opened("crop-simulation-wide", view.tw("home.back.simulation_alt"))}<figcaption>{view.t("home.back.simulation")}</figcaption></figure>
</div>
{facts(view)}
</div></section>"""


def steps(view: View) -> str:
    items = []
    for number, (name, step) in enumerate(zip(STEPS, view.each("home.steps.list"), strict=True), 1):
        items.append(
            f'<li class="fold"><div class="fold-text"><b class="num" aria-hidden="true">{number}</b>'
            f"<div><h3>{view.md(step['title'])}</h3><p>{view.md(step['text'])}</p></div></div>"
            f'<div class="fold-picture">{view.img(f"step-{name}", "")}</div></li>'
        )
    return f"""<section class="leaflet"><div class="in">
<div class="leaflet-head"><h2>{view.t("home.steps.title")}</h2><p>{view.t("home.steps.text")}</p></div>
<ol class="folds">{"".join(items)}</ol>
</div></section>"""


def shelf(view: View) -> str:
    names = view.get("templates.list")
    cases = []
    for place, key in enumerate(SHELF, 1):
        name = view.words(names[key]["name"])
        front = key == "wedding"
        picture = view.img(f"case-{key}" + ("-large" if front else ""), name)
        cases.append(f'<li class="case-{place}">{picture}</li>')
    templates = view.to(view.site.find("templates", view.language))
    return f"""<section class="shelf"><div class="in shelf-head"><h2>{view.t("home.shelf.title")}</h2>
<div><p>{view.t("home.shelf.text")}</p><a class="btn blue" href="{templates}">{view.t("home.shelf.button")}</a></div></div>
<ul class="row">{"".join(cases)}</ul>
</section>"""


def _arrow(cls: str, turn: int) -> str:
    return (
        f'<svg class="{cls}" width="36" height="36" viewBox="0 0 36 36"><path d="M18 8 35 28H1Z" '
        f'fill="currentColor" transform="rotate({turn} 18 18)"/></svg>'
    )


def _skip(turn: int) -> str:
    return (
        '<svg width="30" height="30" viewBox="0 0 30 30"><path d="M3 7 14 15 3 23ZM14 7 25 15 14 '
        f'23ZM25 7h3v16h-3Z" fill="currentColor" transform="rotate({turn} 15 15)"/></svg>'
    )


def remote(view: View) -> str:
    """A remote control as they are: the menu key, the arrows and OK, the colours, the playback."""
    colours = "".join(
        f'<svg width="50" height="20" viewBox="0 0 50 20"><rect width="50" height="20" rx="10" '
        f'fill="{colour}"/></svg>'
        for colour in ("#ff4b2e", "#2fae66", "#ffd60a", "#8fc0ff")
    )
    return (
        '<div class="remote" aria-hidden="true"><i class="remote-power"></i>'
        '<b class="remote-menu">Top Menu</b><div class="remote-cross">'
        f"{_arrow('up', 0)}{_arrow('down', 180)}{_arrow('left', 270)}{_arrow('right', 90)}<b>OK</b></div>"
        f'<div class="remote-colours">{colours}</div><div class="remote-play">'
        f"<i>{_skip(180)}</i><i>{view.icon('play_solid', 34)}</i><i>{_skip(0)}</i></div></div>"
    )


def viewer(view: View) -> str:
    states = "".join(
        f'<li><div class="screen">{view.img("screen", "")}<span class="menu-button is-{state}">'
        f"{view.t('home.viewer.play')}</span></div><b>{view.t(f'home.viewer.{state}')}</b></li>"
        for state in ("normal", "selected", "activated")
    )
    texts = "".join(
        f"<div><h3>{view.md(title)}</h3><p>{view.md(text)}</p></div>"
        for title, text in (view.get("home.viewer.states"), view.get("home.viewer.navigation"))
    )
    return f"""<section class="viewer"><div class="in">
<h2>{view.tt("home.viewer.title")}</h2>
<div class="viewer-texts">{texts}</div>
<ul class="states">{states}</ul>
{remote(view)}
</div></section>"""


def box_set(view: View, tutorials: list[Tutorial]) -> str:
    everything = view.to(view.site.find("tutorials", view.language))
    first = tutorials[0]
    address = view.to(view.site.find(f"tutorial:{first.slug}", view.language))
    return f"""<section class="making"><div class="in">
<div><h2>{view.tt("home.tutorials.title")}</h2><p>{view.t("home.tutorials.text")}</p></div>
{spines(view, tutorials)}
<div><a class="making-first" href="{address}"><b class="num" aria-hidden="true">1</b>
<span><strong>{view.md(first.title)}</strong><span>{view.md(first.summary)}</span></span></a>
<a class="btn ink" href="{everything}">{view.t("home.tutorials.button")}</a></div>
</div></section>"""


def private(view: View) -> str:
    texts = "".join(f"<p>{view.md(text)}</p>" for text in view.get("home.private.texts"))
    return f"""<section class="private"><div class="in">
{view.img("disc-data", view.tw("home.private.disc_alt"), cls="private-disc")}
<h2>{view.tt("home.private.title")}</h2>
<div class="private-texts">{texts}</div>
<a class="btn white" href="{REPOSITORY}" rel="noopener">{view.icon("github", 22)}<span>{view.t("home.private.button")}</span></a>
</div></section>"""


def new(view: View) -> str:
    points = "".join(
        f"<div><h3>{view.md(title)}</h3><p>{view.md(text)}</p></div>"
        for title, text in view.get("home.new.points")
    )
    return f"""<section class="new"><div class="in">
<div class="new-words"><h2>{view.t("home.new.title")} <b>{view.t("home.new.number")}</b></h2>
{sticker(view, "new", 5)}
<div class="points">{points}</div></div>
<div class="day-night">{view.img("window-light", view.tw("home.new.day_alt"), cls="day")}{view.img("window-dark", "", cls="night")}</div>
</div></section>"""


def before(view: View) -> str:
    does_not = "".join(
        f"<li>{view.icon('close', 26)}<span>{view.md(point)}</span></li>"
        for point in view.get("home.before.not")
    )
    players = "".join(f"<b>{view.md(player)}</b> " for player in view.get("home.before.players"))
    return f"""<section class="before"><div class="in">
<h2>{view.t("home.before.title")}</h2>
<div><h3>{view.t("home.before.not_title")}</h3><ul class="nots">{does_not}</ul></div>
<div><h3>{view.t("home.before.players_title")}</h3><p class="players">{players}</p><p>{view.t("home.before.players_text")}</p></div>
</div></section>"""


def end(view: View) -> str:
    return f"""<section class="end"><div class="in">
<h2>{view.tt("home.end.title")}</h2>
{download_block(view, place="end")}
<div class="end-things" aria-hidden="true">{view.img("case-memories-large", "", cls="end-1")}{view.img("case-concert-large", "", cls="end-2")}</div>
</div></section>"""


def data(view: View) -> str:
    """What a search engine shows of a program."""
    software: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "BDStyler",
        "description": view.get("home.description"),
        "url": ADDRESS + view.page.folder,
        "applicationCategory": "MultimediaApplication",
        "operatingSystem": "Windows 10, Windows 11, macOS 13, Linux, Android 8",
        "softwareVersion": view.release.version,
        "datePublished": view.release.day.isoformat(),
        "downloadUrl": ADDRESS + view.site.find("download", view.language).folder,
        "license": f"{REPOSITORY}/blob/main/LICENSE",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
    }
    return structured(software)


def render(view: View, tutorials: list[Tutorial]) -> Content:
    body = "\n".join(
        (
            cover(view),
            back(view),
            steps(view),
            shelf(view),
            viewer(view),
            box_set(view, tutorials),
            private(view),
            new(view),
            before(view),
            end(view),
            after_download(view),
        )
    )
    return Content(
        title=view.words(view.get("home.title")),
        description=view.words(view.get("home.description")),
        body=body,
        kind="home",
        head=data(view),
    )
