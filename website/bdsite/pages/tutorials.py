"""The tutorials: the box set, whose spines are as thick as the tutorials are long, and one page
for each. They are written in Markdown, in ``website/tutorials/<language>/<number>-<slug>.md``.
"""

from __future__ import annotations

import html
import re
import tomllib
from dataclasses import dataclass

from ..config import ADDRESS, CHANNEL, TUTORIALS
from ..layout import structured
from ..markdown import Converter, Document, MarkdownError, plain
from ..site import Content, SiteError, View
from ..typography import polish

_STEP = re.compile(r'<h2 id="([^"]+)">(\d+)\. (.*?)</h2>')
#: The colours of the spines, in turn.
SHADES = ("yellow", "white", "sky", "ink", "edge", "white", "sky", "ink", "edge", "white")
#: A title of more letters than that is written smaller on its spine, or it would be cut off.
LONG, LONGER = 25, 32


@dataclass(frozen=True)
class Tutorial:
    number: int
    slug: str
    language: str
    title: str
    summary: str
    goal: str
    minutes: int
    needs: tuple[str, ...]
    cover: str  # the name of its picture
    cover_alt: str  # what it shows, unless it is the menu that one has at the end
    video: str  # the address of the same tutorial as a video, if there is one
    text: str  # Markdown
    source: str


def load(language: str) -> list[Tutorial]:
    """The tutorials of that language, in their order."""
    tutorials = []
    for path in sorted((TUTORIALS / language).glob("*.md")):
        number, _, slug = path.stem.partition("-")
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\+\+\+\n(.*?)\n\+\+\+\n", text, re.S)
        name = f"website/tutorials/{language}/{path.name}"
        if not match:
            raise SiteError(f"{name}: no facts between two +++ lines")
        facts = tomllib.loads(match[1])
        tutorials.append(
            Tutorial(
                number=int(number),
                slug=slug,
                language=language,
                title=facts.pop("title"),
                summary=facts.pop("summary"),
                goal=facts.pop("goal"),
                minutes=facts.pop("minutes"),
                needs=tuple(facts.pop("needs")),
                cover=facts.pop("cover"),
                cover_alt=facts.pop("cover_alt", ""),
                video=facts.pop("video", ""),
                # The lines of the facts are kept as blank ones: an error names the right line.
                text="\n" * match[0].count("\n") + text[match.end() :],
                source=name,
            )
        )
        if facts:
            raise SiteError(f"{name}: facts that are not known: {', '.join(facts)}")
    if [tutorial.number for tutorial in tutorials] != list(range(1, len(tutorials) + 1)):
        raise SiteError(f"website/tutorials/{language}: the numbers do not follow each other")
    return tutorials


def anchors(tutorial: Tutorial) -> list[str]:
    """The anchors of its headings, for the links that lead to one of its steps."""
    converter = Converter(
        tutorial.source, link=lambda target: (target, ""), picture=lambda alt, target: ""
    )
    return [heading.anchor for heading in converter.convert(tutorial.text).headings]


def convert(view: View, tutorial: Tutorial) -> Document:
    def picture(alt: str, target: str) -> str:
        return f"<figure>{view.opened(target, html.escape(alt))}</figure>"

    converter = Converter(
        tutorial.source,
        link=view.link,
        picture=picture,
        typography=polish(view.language),
        alerts={
            kind: view.get(f"common.{kind}")
            for kind in ("note", "tip", "important", "warning", "caution")
        },
        table_label=view.get("common.table"),
    )
    return converter.convert(view.fill(tutorial.text))


def duration(view: View, minutes: int) -> str:
    """« 25 min », « 2 h 45 », « 3 hours »."""
    if minutes < 60:
        return polish(view.language)(view.fill(view.get("tutorials.minutes"), minutes=str(minutes)))
    text = view.get("tutorials.hours" if minutes % 60 else "tutorials.whole_hours")
    return polish(view.language)(
        view.fill(text, hours=str(minutes // 60), minutes=f"{minutes % 60:02d}")
    )


def spines(view: View, tutorials: list[Tutorial]) -> str:
    """The box set: a spine for each tutorial, as thick as it is long."""
    out = []
    for tutorial, shade in zip(tutorials, SHADES, strict=False):
        address = view.to(view.site.find(f"tutorial:{tutorial.slug}", view.language))
        letters = len(tutorial.title)
        size = " longer" if letters > LONGER else " long" if letters > LONG else ""
        out.append(
            f'<li class="{shade} t{tutorial.minutes}{size}"><a href="{address}">'
            f'<b aria-hidden="true">{tutorial.number}</b><span>{view.md(tutorial.title)}</span>'
            f"<i>{duration(view, tutorial.minutes)}</i></a></li>"
        )
    return f'<ol class="box">{"".join(out)}</ol>'


def render_all(view: View, tutorials: list[Tutorial]) -> Content:
    """The page of the box set."""
    count = view.get("tutorials.count_words")[len(tutorials)]
    total = duration(view, sum(tutorial.minutes for tutorial in tutorials))
    first, *others = tutorials
    address = view.to(view.site.find(f"tutorial:{first.slug}", view.language))
    side = view.get("tutorials.side")
    rows = []
    for tutorial in others:
        link = view.to(view.site.find(f"tutorial:{tutorial.slug}", view.language))
        rows.append(
            f'<li><a class="episode" href="{link}">{view.img(tutorial.cover, "")}'
            f'<span class="episode-text"><strong><b>{tutorial.number}</b>{view.md(tutorial.title)}</strong>'
            f"<span>{view.md(tutorial.summary)}</span></span>"
            f"<i>{duration(view, tutorial.minutes)}</i></a></li>"
        )
    guide = view.to(view.site.find("docs", view.language))
    channel = (
        f'<p class="channel"><a class="btn white" href="{CHANNEL}" rel="noopener">'
        f"{view.icon('youtube', 24)}<span>{view.t('tutorials.channel')}</span></a></p>"
    )
    body = f"""<section class="tutorials-top"><div class="in">
<div class="tutorials-head"><h1>{view.t("tutorials.heading")}</h1>
<div><p class="lead">{view.t("tutorials.lead", count=count)}</p><p>{view.t("tutorials.text")}</p>{channel}</div></div>
<div class="boxed"><div class="box-side"><b>{view.t_text(side[0], count=count)}</b><b>{view.t_text(side[1], hours=total)}</b><p>{view.md(side[2])}</p>{view.img("disc-data", "")}</div>
{spines(view, tutorials)}</div>
</div></section>
<section class="first"><div class="in">
<a class="first-picture" href="{address}" tabindex="-1" aria-hidden="true">{view.img(first.cover, "")}</a>
<div><b class="num" aria-hidden="true">1</b><h2><a href="{address}">{view.md(first.title)}</a></h2>
<p>{view.t("tutorials.start")} {view.md(first.summary)}</p>
<p class="duration">{view.icon("clock", 22)}<span>{duration(view, first.minutes)}</span></p>
<a class="btn blue" href="{address}">{view.t("tutorials.open")}</a></div>
</div></section>
<section class="episodes"><div class="in"><h2>{view.t("tutorials.others")}</h2><ol start="2">{"".join(rows)}</ol></div></section>
<section class="to-guide"><div class="in"><h2>{view.t("tutorials.guide_title")}</h2><p>{view.t("tutorials.guide_text")}</p>
<a class="btn ink" href="{guide}">{view.icon("documentation", 24)}<span>{view.t("tutorials.guide_button")}</span></a></div></section>"""
    return Content(
        title=view.words(view.get("tutorials.title")),
        description=view.words(view.get("tutorials.description")),
        body=body,
        kind="tutorials",
    )


def render_one(view: View, tutorial: Tutorial, tutorials: list[Tutorial]) -> Content:
    """The page of one tutorial."""
    document = convert(view, tutorial)
    if document.headings and document.headings[0].level != 2:
        raise MarkdownError(f"{tutorial.source}: the steps are headings of level 2 (##)")
    steps: list[tuple[str, str, str]] = []

    def step(match: re.Match[str]) -> str:
        steps.append((match[1], match[2], match[3]))
        size = " two" if len(match[2]) > 1 else ""
        return (
            f'<h2 id="{match[1]}" class="step"><b class="num{size}">{match[2]}</b>'
            f"<span>{match[3]}</span></h2>"
        )

    text = _STEP.sub(step, document.html)
    if [int(number) for _, number, _ in steps] != list(range(1, len(steps) + 1)):
        raise MarkdownError(f"{tutorial.source}: the numbers of the steps do not follow each other")
    # Each step and the text under it, in a section of its own.
    pieces = re.split(r'(?=<h2 id=")', text)
    text = pieces[0] + "".join(f'<section class="part">{piece}</section>' for piece in pieces[1:])
    contents = "".join(
        f'<li><a href="#{anchor}"><span>{title}</span></a></li>' for anchor, _, title in steps
    )
    needs = "".join(f"<li>{view.md(need)}</li>" for need in tutorial.needs)
    everything = view.to(view.site.find("tutorials", view.language))
    turns = []
    for other, name, icon in (
        (tutorial.number - 2, "previous", "arrow_left"),
        (tutorial.number, "next", "arrow_right"),
    ):
        if 0 <= other < len(tutorials):
            target = tutorials[other]
            address = view.to(view.site.find(f"tutorial:{target.slug}", view.language))
            turns.append(
                f'<a class="turn turn-{name}" rel="{name[:4]}" href="{address}">{view.icon(icon, 26)}'
                f"<span><i>{view.t(f'tutorials.{name}')}</i><b>{view.md(target.title)}</b></span></a>"
            )
    if tutorial.number == len(tutorials):
        turns.append(
            f'<a class="turn turn-next" href="{everything}">{view.icon("arrow_right", 26)}'
            f"<span><i>{view.t('tutorials.back')}</i><b>{view.t('home.tutorials.button')}</b></span></a>"
        )
    video = ""
    if tutorial.video:
        video = (
            f'<a class="btn white" href="{html.escape(tutorial.video)}" rel="noopener">'
            f"{view.icon('play_solid', 22)}<span>{view.t('tutorials.video')}</span></a>"
        )
    number = view.t("tutorials.number", number=str(tutorial.number), count=str(len(tutorials)))
    shown = view.words(tutorial.cover_alt) if tutorial.cover_alt else view.tw("tutorials.cover_alt")
    cover = view.img(tutorial.cover, shown, cls="tutorial-cover", eager=True)
    body = f"""<article>
<header class="tutorial-top"><div class="in">
<div><p class="trail"><a href="{everything}">{view.t("tutorials.back")}</a> <span>{number}</span></p>
<h1>{view.md(tutorial.title)}</h1>
<p class="lead">{view.md(tutorial.goal)}</p>
<div class="tutorial-facts"><div><h2>{view.t("tutorials.time")}</h2><p class="tutorial-time">{duration(view, tutorial.minutes)}</p></div>
<div><h2>{view.t("tutorials.needs")}</h2><ul>{needs}</ul></div></div>{video}</div>
{cover}
</div></header>
<div class="tutorial-sheet"><nav class="tutorial-contents" aria-labelledby="inside"><h2 id="inside">{view.t("tutorials.inside")}</h2><ol>{contents}</ol></nav>
<div class="prose tutorial-text">{text}</div></div>
<nav class="turns" aria-label="{view.tw("nav.tutorials")}">{"".join(turns)}</nav>
<p class="follows">{view.t("tutorials.follows")}</p>
</article>"""
    data = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": 1,
                "name": view.get("nav.tutorials"),
                "item": ADDRESS + view.site.find("tutorials", view.language).folder,
            },
            {
                "@type": "ListItem",
                "position": 2,
                "name": tutorial.title,
                "item": ADDRESS + view.page.folder,
            },
        ],
    }
    title = view.words(tutorial.title)
    search = [("", title, plain(view.md(tutorial.goal)))]
    search += [(section.anchor, section.title, section.text) for section in document.sections]
    return Content(
        title=f"{title} | {view.words(view.get('nav.tutorials'))} | BDStyler",
        description=view.words(tutorial.summary),
        body=body,
        kind="tutorial",
        head=structured(data),
        search=[(anchor, heading, words) for anchor, heading, words in search if words or heading],
    )
