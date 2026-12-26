"""The templates: fifteen of them, whose three color schemes are chosen like the discs of a bin."""

from __future__ import annotations

from ..config import DEFAULT
from ..layout import after_download, download_block
from ..site import Content, View

#: The colour schemes of each template: their name in the files and their swatch.
SCHEMES = {
    "movie": (("red", "#C8262F"), ("gold", "#D4A72C"), ("midnight", "#2F6FED")),
    "movie-bonuses": (("navy", "#13264A"), ("burgundy", "#5A1420"), ("emerald", "#12503A")),
    "direct-play": (("black", "#0A0A0A"), ("white", "#FFFFFF"), ("slate", "#1E293B")),
    "series": (("teal", "#14B8A6"), ("amber", "#F59E0B"), ("violet", "#8B5CF6")),
    "wedding": (("ivory", "#EFE6D2"), ("blush", "#F2CDD3"), ("sage", "#C5D3C0")),
    "birthday": (("confetti", "#FF5C8A"), ("blue", "#2F6FED"), ("night", "#2A1446")),
    "travel": (("sand", "#E8D3A6"), ("ocean", "#0B3350"), ("forest", "#1D4A2B")),
    "memories": (("coral", "#E2785E"), ("ocean", "#1E7FA6"), ("summer-night", "#23264A")),
    "concert": (("neon", "#FF2BD6"), ("electric", "#F5D90A"), ("embers", "#F97316")),
    "show": (("red-curtain", "#A81A2A"), ("blue-stage", "#2A3C9E"), ("black-gold", "#D9A92E")),
    "sport": (("pitch", "#1B6B3A"), ("red", "#A3141C"), ("blue", "#1B3A8C")),
    "double-feature": (
        ("velvet", "#5A101A"),
        ("blue-night", "#1B2A5E"),
        ("black-white", "#141414"),
    ),
    "gallery": (("graphite", "#22242C"), ("ocean", "#0C3342"), ("paper", "#F5F2EA")),
    "christmas": (("fir", "#1F5C36"), ("snow", "#A9DBFF"), ("red-gold", "#7A1018")),
    "baby": (("cloud", "#A9C9F5"), ("rose", "#F4A9BD"), ("mint", "#9ED9BE")),
}
#: The bins, and how each template is laid out in them.
BINS = (
    (
        "films",
        (
            ("movie", "trio"),
            ("movie-bonuses", "trio"),
            ("direct-play", "trio"),
            ("series", "trio"),
            ("double-feature", "trio"),
            ("gallery", "trio"),
        ),
    ),
    (
        "family",
        (
            ("wedding", "large"),
            ("birthday", "trio"),
            ("travel", "trio"),
            ("christmas", "trio"),
            ("baby", "trio"),
            ("memories", "band"),
        ),
    ),
    ("stage", (("concert", "band"), ("show", "trio"), ("sport", "trio"))),
)
#: The spines at the top of the page; the one that sticks out is the fourth.
SPINES = (
    "wedding",
    "travel",
    "concert",
    "memories",
    "series",
    "birthday",
    "sport",
    "movie",
    "show",
)


def template(view: View, key: str, shape: str) -> str:
    """A template: its three pictures, one of them large unless they stand in a row, and what it
    holds. A click on a small picture, or on the name of its color scheme, makes it the large one:
    buttons of a form, without a script.
    """
    texts = view.get(f"templates.list.{key}")
    name = view.words(texts["name"])
    buttons, pictures, swatches = [], [], []
    wide = "640px" if shape == "large" else "424px"
    for index, ((scheme, colour), title) in enumerate(
        zip(SCHEMES[key], texts["schemes"], strict=True), 1
    ):
        alt = view.tw("templates.picture_alt", template=texts["name"], scheme=title)
        picture = view.img(
            f"template-{key}-{scheme}",
            alt,
            small=f"template-{key}-{scheme}-small|(min-width: 1000px) {wide}, 92vw",
        )
        if shape == "band":
            pictures.append(picture)
        else:
            chosen = " checked" if index == 1 else ""
            buttons.append(
                f'<input type="radio" name="{key}" id="{key}-{scheme}" class="s{index}" '
                f'aria-label="{view.words(title)}"{chosen}>'
            )
            pictures.append(f'<label for="{key}-{scheme}" class="l{index}">{picture}</label>')
        swatch = (
            f'<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><rect x=".5" y=".5" '
            f'width="17" height="17" fill="{colour}" stroke="#061b44" stroke-opacity=".3"/></svg>'
            f"{view.md(title)}"
        )
        if buttons:  # its name chooses the scheme as well as its picture
            swatch = f'<label for="{key}-{scheme}">{swatch}</label>'
        swatches.append(f"<li>{swatch}</li>")
    group = f' role="radiogroup" aria-label="{name}"' if buttons else ""
    return (
        f'<article class="template {shape}" id="{key}">'
        f'<div class="template-pictures"{group}>{"".join(buttons)}{"".join(pictures)}</div>'
        f'<div class="template-text"><h3>{view.md(texts["name"])}</h3><div><p>{view.md(texts["text"])}</p>'
        f'<ul class="swatches">{"".join(swatches)}</ul></div></div></article>'
    )


def bins(view: View) -> str:
    out = []
    for name, templates in BINS:
        title, text = view.get(f"templates.{name}")
        shown = []
        pair: list[str] = []
        for key, shape in templates:
            if shape == "trio":
                pair.append(template(view, key, shape))
                continue
            if pair:
                shown.append(f'<div class="pairs">{"".join(pair)}</div>')
                pair = []
            shown.append(template(view, key, shape))
        if pair:
            shown.append(f'<div class="pairs">{"".join(pair)}</div>')
        out.append(
            f'<section class="bin bin-{name}"><div class="in"><div class="bin-head"><h2>{view.md(title)}</h2>'
            f"<p>{view.md(text)}</p></div>{''.join(shown)}</div></section>"
        )
    return "\n".join(out)


def render(view: View) -> Content:
    spines = "".join(f"<li>{view.img(f'spine-{name}', '')}</li>" for name in SPINES)
    empty, share = view.get("templates.empty"), view.get("templates.share")
    body = f"""<section class="templates-top"><div class="in">
<h1>{view.tt("templates.heading")}</h1>
<div class="templates-intro"><p>{view.t("templates.text")}</p><p>{view.t("templates.choose")}</p></div>
<ul class="spines" aria-hidden="true">{spines}</ul>
</div></section>
{bins(view)}
<section class="blank"><div class="in">
<div class="blank-case" aria-hidden="true"><div class="blank-top"></div><div class="blank-face">{view.icon("plus", 72)}<b>{view.t("templates.empty_box")}</b></div></div>
<div><h2>{view.title(empty[0])}</h2><p>{view.md(empty[1])}</p></div>
<div><h2>{view.title(share[0])}</h2><p>{view.md(share[1])}</p><p class="extension">.bdtemplate</p></div>
</div></section>
<section class="templates-end"><div class="in"><h2>{view.tt("templates.end")}</h2>{download_block(view, place="templates")}</div></section>
{after_download(view)}"""
    names = view.site.texts[DEFAULT]["templates"]["list"]
    assert list(names) == [key for _, templates in BINS for key, _ in templates]
    return Content(
        title=view.words(view.get("templates.title")),
        description=view.words(view.get("templates.description")),
        body=body,
        kind="templates",
    )
