"""What all the pages share: the head, the top of the case (the header), the bottom of the back
cover (the footer), and the buttons that download BDStyler.
"""

from __future__ import annotations

import html
import json
from typing import Any

from .config import ADDRESS, DEFAULT, LANGUAGES, REPOSITORY
from .site import Content, Site, View

#: The styles and the scripts of every page, in ``static/``; ``build.py`` writes their addresses.
STYLES = "assets/css/site.css"
SCRIPT = "assets/js/site.js"
DETECT = "assets/js/detect.js"
LANGUAGE = "assets/js/language.js"
#: The stylesheet of the preview on a computer, which has not the files of the fonts.
WEB_FONTS = (
    "https://fonts.googleapis.com/css2?family=Sofia+Sans+Extra+Condensed:wght@400;500;600;700;800;900"
    "&family=Sofia+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400&display=block"
)
#: The fonts of the site, asked for before the styles are read.
PRELOAD = ("sofia-sans-latin-wght-normal", "sofia-sans-extra-condensed-latin-wght-normal")

NAVIGATION = ("templates", "tutorials", "docs", "faq")

#: The computers and phones that a button downloads BDStyler for: the file, the icon.
BUILDS = {
    "windows-x64": ("windows-x64-setup", "windows"),
    "windows-arm64": ("windows-arm64-setup", "windows"),
    "macos-arm64": ("macos-arm64", "macos"),
    "macos-x64": ("macos-x64", "macos"),
    "linux-x64": ("linux-x64-deb", "linux"),
    "linux-arm64": ("linux-arm64-deb", "linux"),
    "android": ("android", "android"),
}


def structured(data: dict[str, Any]) -> str:
    """A block of data for the search engines."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>'


def policy(site: Site) -> str:
    """What the pages may load: their own files, and nothing from elsewhere."""
    styles, fonts = "'self'", "'self'"
    if site.fonts == "web":
        styles += " https://fonts.googleapis.com"
        fonts += " https://fonts.gstatic.com"
    return (
        f"default-src 'none'; script-src 'self'; style-src {styles}; img-src 'self'; "
        f"font-src {fonts}; connect-src 'self'; base-uri 'none'; form-action 'self'"
    )


def head(view: View, content: Content, versions: dict[str, str]) -> str:
    site, page = view.site, view.page
    address = ADDRESS + page.folder
    title, description = content.title, content.description
    out = [
        '<meta charset="utf-8">',
        f'<meta http-equiv="Content-Security-Policy" content="{policy(site)}">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}</title>",
        f'<meta name="description" content="{description}">',
        '<meta name="theme-color" content="#1463e0">',
    ]
    if page.file:
        out.append('<meta name="robots" content="noindex">')
    else:
        out.append(f'<link rel="canonical" href="{address}">')
        translations = site.translations(page)
        if len(translations) > 1:
            for language, other in translations.items():
                out.append(
                    f'<link rel="alternate" hreflang="{language}" href="{ADDRESS + other.folder}">'
                )
            first = translations[DEFAULT]
            out.append(
                f'<link rel="alternate" hreflang="x-default" href="{ADDRESS + first.folder}">'
            )
    card, _ = view.picture_file("card")
    site.pictures.add(card)
    out += [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="BDStyler">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{description}">',
        f'<meta property="og:url" content="{address}">',
        f'<meta property="og:image" content="{ADDRESS + card}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{view.tw("common.card_alt")}">',
        f'<meta property="og:locale" content="{view.get("common.locale")}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<link rel="icon" type="image/png" href="{view.picture_url("icon")}">',
        f'<link rel="apple-touch-icon" href="{view.picture_url("icon-apple")}">',
    ]
    if site.fonts == "files":
        for name in PRELOAD:
            source = view.relative(f"assets/fonts/{name}.woff2")
            out.append(
                f'<link rel="preload" href="{source}" as="font" type="font/woff2" crossorigin>'
            )
    elif site.fonts == "web":
        out.append(f'<link rel="stylesheet" href="{html.escape(WEB_FONTS)}">')

    def versioned(path: str) -> str:
        return f"{view.relative(path)}?v={versions[path]}"

    out.append(f'<link rel="stylesheet" href="{versioned(STYLES)}">')
    if 'data-detect="yes"' in content.body:
        # Before the page is painted: the button is the right one from the first image.
        out.append(f'<script src="{versioned(DETECT)}"></script>')
    out.append(f'<script src="{versioned(SCRIPT)}" type="module"></script>')
    if content.head:
        out.append(content.head)
    return "\n".join(out)


def logo(view: View, size: int) -> str:
    home = view.to(view.site.find("home", view.language))
    mark = view.img("icon", "", cls="logo-mark", eager=True).replace(' fetchpriority="high"', "")
    return (
        f'<a class="logo logo-{size}" href="{home}" aria-label="{view.tw("nav.home")}">{mark}'
        "<span>BDStyler</span></a>"
    )


def language_links(view: View) -> str:
    """The links to the same page in the other languages (to their first page if it has none)."""
    site, page = view.site, view.page
    translations = site.translations(page)
    links = []
    for language, name in LANGUAGES.items():
        if (("home", language)) not in site.pages:
            continue
        other = translations.get(language) or site.find("home", language)
        here = ' aria-current="true"' if language == page.language else ""
        links.append(
            f'<a href="{view.to(other)}" hreflang="{language}" lang="{language}" '
            f'data-language="{language}"{here}><b>{language.upper()}</b><span>{name}</span></a>'
        )
    return "".join(links)


def header(view: View) -> str:
    page = view.page
    entries = []
    for key in NAVIGATION:
        target = view.site.find(key, view.language)
        here = ""
        if page.section == key:
            here = ' aria-current="page"' if page is target else ' aria-current="true"'
        entries.append(f'<a href="{view.to(target)}"{here}>{view.t(f"nav.{key}")}</a>')
    links = "".join(entries)
    download = view.site.find("download", view.language)
    here = ' aria-current="page"' if page is download else ""
    get = f'<a class="get" href="{view.to(download)}"{here}>{view.t("nav.download")}</a>'
    code = page.language.upper()
    languages = language_links(view)
    return f"""<header class="top">
<a class="skip" href="#content">{view.t("nav.skip")}</a>
<div class="in">
{logo(view, 40)}
<nav class="links" aria-label="{view.tw("nav.label")}">{links}</nav>
<div class="tools">
<details class="drop languages"><summary>{view.icon("globe", 20)}<span>{code}</span><span class="hidden">{view.t("nav.language")}</span>{view.icon("chevron_down", 16)}</summary><div class="drop-box">{languages}</div></details>
<a class="code" href="{REPOSITORY}" rel="noopener">{view.icon("github", 22)}<span>GitHub</span></a>
{get}
<details class="drop burger"><summary aria-label="{view.tw("nav.menu")}">{view.icon("burger", 30)}</summary><nav class="drop-box" aria-label="{view.tw("nav.label")}">{links}<a href="{REPOSITORY}" rel="noopener">GitHub</a>{get}</nav></details>
</div>
</div>
</header>"""


def credits(view: View) -> str:
    """The credits at the bottom of a film poster: true ones."""
    lines = []
    for line in view.get("footer.credits"):
        names = "".join(
            f"<span><i>{view.md(role)}</i> <b>{view.md(name)}</b></span> " for role, name in line
        )
        lines.append(f"<p>{names.strip()}</p>")
    return f'<div class="credits">{"".join(lines)}</div>'


def footer(view: View) -> str:
    columns = []
    for column in view.each("footer.columns"):
        links = []
        for text, target in column["links"]:
            address, more = view.link(target)
            links.append(f'<li><a href="{html.escape(address)}"{more}>{view.md(text)}</a></li>')
        columns.append(f"<div><h2>{view.md(column['title'])}</h2><ul>{''.join(links)}</ul></div>")
    return f"""<footer class="foot">
<div class="in">
{credits(view)}
<div class="foot-columns">
<div class="foot-mark">{logo(view, 48)}<nav class="foot-languages" aria-label="{view.tw("nav.language")}">{language_links(view)}</nav></div>
{"".join(columns)}
</div>
<p class="mention">{view.t("footer.mention")}</p>
</div>
<div class="lip"></div>
</footer>"""


def document(view: View, content: Content, versions: dict[str, str]) -> str:
    """The whole page."""
    kind = f' class="{content.kind}"' if content.kind else ""
    hint = ""
    translations = view.site.translations(view.page)
    others = [language for language in translations if language != view.language]
    if others:
        lines = []
        for language in others:
            texts = view.site.texts[language]["common"]
            address = view.to(translations[language])
            lines.append(
                f'<p lang="{language}" data-hint="{language}" hidden>'
                f"<span>{html.escape(texts['hint'])}</span> "
                f'<a href="{address}" data-language="{language}">'
                f"{html.escape(texts['hint_link'])}</a>"
                f'<button type="button" aria-label="{html.escape(texts["close"])}">'
                f"{view.icon('close', 20)}</button></p>"
            )
        hint = f'<aside class="hint" hidden>{"".join(lines)}</aside>\n'
    # Before the rest is drawn: a line shown later would push the page down.
    language = f"{view.relative(LANGUAGE)}?v={versions[LANGUAGE]}"
    return f"""<!DOCTYPE html>
<html lang="{view.language}">
<head>
{head(view, content, versions)}
</head>
<body>
{header(view)}
{hint}<script src="{language}"></script>
<main id="content"{kind} tabindex="-1">
{content.body}
</main>
{footer(view)}
</body>
</html>
"""


# --------------------------------------------------------------------------- the downloads
def file_note(view: View, build: str) -> str:
    """« Version 2.0.0, 39 MB installer »."""
    asset = view.release.files[BUILDS[build][0]]
    return view.t(f"builds.{build}.note", size=view.bytes(asset.megabytes))


def download_button(view: View, build: str) -> str:
    """The large yellow button that downloads the file of a system at once."""
    file, icon = BUILDS[build]
    asset = view.release.files[file]
    system = build.partition("-")[0]
    return (
        f'<a class="dl" href="{asset.url}" data-download="{system}" rel="noopener">'
        f"{view.icon(icon, 44)}<span><b>{view.t(f'builds.{build}.button')}</b>"
        f"<i>{file_note(view, build)}</i></span>{view.icon('download', 34)}</a>"
    )


def download_block(view: View, *, place: str) -> str:
    """The button of the first page: every system has its own in the page, and the styles show
    the one that ``detect.js`` recognised (a link to the downloads when it recognised none)."""
    downloads = view.to(view.site.find("download", view.language))
    other = f'<a href="{downloads}">{view.t("get.other")}</a>'
    blocks = [
        f'<div class="v v-any"><a class="dl" href="{downloads}">{view.icon("disc", 44)}'
        f"<span><b>{view.t('get.any')}</b><i>{view.t('get.any_note')}</i></span>"
        f'{view.icon("arrow_right", 34)}</a><p class="under">{view.t("get.systems")}</p></div>'
    ]
    for build in BUILDS:
        blocks.append(
            f'<div class="v v-{build}">{download_button(view, build)}'
            f'<p class="under"><span>{view.t(f"builds.{build}.for")}</span> {other}</p></div>'
        )
    apple = view.release.files["macos-arm64"], view.release.files["macos-x64"]
    blocks.append(
        '<div class="v v-macos"><div class="dl-two">'
        + "".join(
            f'<a class="dl" href="{asset.url}" data-download="macos" rel="noopener">'
            f"{view.icon('macos', 40)}<span><b>{view.t(f'get.{name}')}</b>"
            f"<i>{view.t(f'get.{name}_note', size=view.bytes(asset.megabytes))}</i></span></a>"
            for name, asset in zip(("apple_chip", "intel_chip"), apple, strict=True)
        )
        + f'</div><p class="under"><span>{view.t("get.which_mac")}</span> {other}</p></div>'
    )
    for system in ("ios", "chromeos", "old"):
        blocks.append(
            f'<div class="v v-{system}"><a class="dl" href="{downloads}">{view.icon("disc", 44)}'
            f"<span><b>{view.t('get.any')}</b><i>{view.t('get.any_note')}</i></span>"
            f'{view.icon("arrow_right", 34)}</a><p class="under">{view.t(f"get.{system}")}</p></div>'
        )
    return f'<div class="get-block" data-detect="yes" data-place="{place}">{"".join(blocks)}</div>'


def after_download(view: View) -> str:
    """What to do with the file, shown when a download starts."""
    parts = []
    for system in ("windows", "macos", "linux", "android"):
        steps = "".join(
            f"<li><h3>{view.md(step['title'])}</h3>{step_body(view, step)}</li>"
            for step in view.each(f"install.{system}.steps")
        )
        parts.append(f'<ol class="steps" data-system="{system}" hidden>{steps}</ol>')
    more = view.to(view.site.find("download", view.language), "install")
    return f"""<dialog class="after" aria-labelledby="after-title">
<form method="dialog"><button aria-label="{view.tw("common.close")}">{view.icon("close", 28)}</button></form>
<h2 id="after-title">{view.t("get.after_title")}</h2>
<p>{view.t("get.after_text")}</p>
{"".join(parts)}
<p class="after-more"><a href="{more}">{view.t("get.after_more")}</a></p>
</dialog>"""


def step_body(view: View, step: dict[str, str]) -> str:
    """What a step of the installation tells: its text, a command to copy, what comes after it."""
    parts = [f"<p>{view.md(step['text'])}</p>"]
    if "command" in step:
        parts.append(command(view, step["command"]))
    if "then" in step:
        parts.append(f"<p>{view.md(step['then'])}</p>")
    return "".join(parts)


def command(view: View, text: str) -> str:
    """A command to copy. The version of the release is put in its place."""
    words = html.escape(view.fill(text), quote=False)
    return (
        f'<div class="cmd"><code>{words}</code><button type="button" class="copy" hidden '
        f'aria-label="{view.tw("common.copy")}" data-done="{view.tw("common.copied")}">'
        f"{view.icon('copy', 22)}{view.icon('check', 22)}</button></div>"
    )
