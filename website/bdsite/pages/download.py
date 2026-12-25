"""The downloads: four cases of which one is open, the steps, the table of all the files."""

from __future__ import annotations

import html

from ..config import REPOSITORY
from ..layout import after_download, download_button, step_body
from ..site import Content, View

SYSTEMS = {
    "windows": ("windows-x64", "windows-arm64"),
    "macos": ("macos-arm64", "macos-x64"),
    "linux": ("linux-x64", "linux-arm64"),
    "android": ("android",),
}

#: The rows of the table: the files of each one, with the text that names it and its remark.
TABLE = (
    (
        ("windows-x64-setup", "installer", "recommended"),
        ("windows-x64-portable", "portable", "nothing"),
    ),
    (
        ("windows-arm64-setup", "installer", "recommended"),
        ("windows-arm64-portable", "portable", "nothing"),
    ),
    (("macos-arm64", "image", ""),),
    (("macos-x64", "image", ""),),
    (("linux-x64-deb", "package", "recommended"), ("linux-x64-archive", "archive", "others")),
    (("linux-arm64-deb", "package", "recommended"), ("linux-arm64-archive", "archive", "others")),
    (("android", "application", ""),),
)


def other_file(view: View, system: str, file: str, text: str) -> str:
    asset = view.release.files[file]
    return (
        f'<a class="other-file" href="{asset.url}"{after(system, file)} rel="noopener">'
        f"{view.icon('download', 22)}<span>{view.t(f'download.{text}')}</span>"
        f"<i>{view.bytes(asset.megabytes)}</i></a>"
    )


def after(system: str, file: str) -> str:
    """What shows the steps of the system once the file is on its way. They are not those of the
    archives, which one only has to unpack."""
    archive = file.endswith(("portable", "archive"))
    return "" if archive else f' data-download="{system}"'


def panel(view: View, system: str, build: str, *, first: bool) -> str:
    """What a case holds for one processor: the file, its name, the other files."""
    files = {
        "windows-x64": "windows-x64-setup",
        "windows-arm64": "windows-arm64-setup",
        "linux-x64": "linux-x64-deb",
        "linux-arm64": "linux-arm64-deb",
    }
    name = view.release.files[files.get(build, build)].name
    others = ""
    if system in ("windows", "linux"):
        kind, text = ("portable", "portable") if system == "windows" else ("archive", "archive")
        others += other_file(view, system, f"{build}-{kind}", text)
    for other in SYSTEMS[system]:
        if other != build:
            others += other_file(
                view, system, files.get(other, other), f"other_{other.replace('-', '_')}"
            )
    seen = view.t(f"builds.{build}.seen")
    needs = view.t(f"builds.{build}.for")
    # A defect of this version does not always concern the same systems on every processor.
    defect = view.get("download").get(f"defect_{system}", {}).get(build.rpartition("-")[2])
    warning = case_note(view, "warning", view.md(defect)) if defect else ""
    default = " is-default" if first else ""
    return (
        f'<div class="build b-{build}{default}"><p class="seen">{seen}</p><p class="needs">{needs}</p>'
        f'{download_button(view, build)}<p class="file-name">{html.escape(name)}</p>{others}{warning}</div>'
    )


def case_note(view: View, icon: str, text: str) -> str:
    return f'<p class="case-note of-{icon}">{view.icon(icon, 22)}<span>{text}</span></p>'


def accordion(view: View) -> str:
    cases = []
    for system, builds in SYSTEMS.items():
        name = view.get(f"install.{system}.name")
        kept = " keep" if name[0].islower() else ""
        panels = "".join(
            panel(view, system, build, first=not index) for index, build in enumerate(builds)
        )
        note = "warning" if system in ("windows", "macos") else "note"
        notes = [("info", view.t(f"download.{note}_{system}"))]
        if system == "macos":
            # Safari does not say which processor the Mac has.
            question, answer = view.get("download.help.mac")
            notes.insert(0, ("macos", f"{view.md(question)} {view.md(answer)}"))
        opened = " open" if system == "windows" else ""
        cases.append(
            f'<details class="case" name="system" data-system="{system}"{opened}>'
            f'<summary>{view.icon(system, 48)}<span class="case-name{kept}">{name}</span>'
            f"{view.icon('plus', 30, 'case-plus')}</summary>"
            f'<div class="case-open"><div class="case-text">{panels}'
            + "".join(case_note(view, icon, text) for icon, text in notes)
            + f"</div>{view.img('disc-data', '', cls='case-disc')}</div></details>"
        )
    return f'<div class="cases" data-detect="yes" role="group" aria-label="{view.tw("download.systems")}">{"".join(cases)}</div>'


def install(view: View) -> str:
    systems = []
    for system in SYSTEMS:
        texts = view.get(f"install.{system}")
        kept = " keep" if texts["name"][0].islower() else ""
        items = "".join(
            f'<li><b class="num" aria-hidden="true">{number}</b><div><h4>{view.md(step["title"])}</h4>'
            f"{step_body(view, step)}</div></li>"
            for number, step in enumerate(texts["steps"], 1)
        )
        opened = " open" if system == "windows" else ""
        systems.append(
            f'<details class="how" name="how" id="install-{system}" data-system="{system}"{opened}>'
            f'<summary><h3 class="{kept.strip()}">{texts["name"]}</h3>{view.icon("plus", 34, "plus")}</summary>'
            f'<div class="how-in"><ol class="how-steps">{items}</ol>'
            f'<div class="why"><h4>{view.md(texts["aside_title"])}</h4><p>{view.md(texts["aside"])}</p></div>'
            "</div></details>"
        )
    return f"""<section class="install" id="install"><div class="in">
<h2>{view.tt("download.steps")}</h2>
<div class="hows">{"".join(systems)}</div>
</div></section>"""


def table(view: View) -> str:
    """All the files, by system then by processor."""
    texts = view.get("download.table")
    groups: list[tuple[str, list[str]]] = []
    for row, files in zip(texts["rows"], TABLE, strict=True):
        links = []
        for file, kind, remark in files:
            asset = view.release.files[file]
            more = after(row["system"].lower(), file)
            # The file of the computer that was recognised stands out.
            mine = f" f-{file.removesuffix('-setup').removesuffix('-deb')}" if more else ""
            links.append(
                f'<a class="file{mine}" href="{asset.url}"{more} rel="noopener">'
                f"<b>{view.md(texts[kind])}</b><span>{html.escape(asset.name)}</span>"
                f"<i>{view.md(texts[remark]) if remark else ''}</i>"
                f"<em>{view.bytes(asset.megabytes)}</em>{view.icon('download', 22)}</a>"
            )
        cell = (
            f'<div class="chip"><div class="chip-for"><b>{view.md(row["processor"])}</b> '
            f"<span>{view.md(row['which'])}</span><i>{view.md(row['needs'])}</i></div>"
            f'<div class="chip-files">{"".join(links)}</div></div>'
        )
        if groups and groups[-1][0] == row["system"]:
            groups[-1][1].append(cell)
        else:
            groups.append((row["system"], [cell]))
    parts = []
    for system, cells in groups:
        kept = ' class="keep"' if system[0].islower() else ""
        parts.append(
            f'<div class="files-system"><h3{kept}>{view.icon(system.lower(), 38)}<span>{system}</span></h3>'
            f"<div>{''.join(cells)}</div></div>"
        )
    helps = []
    for name, icon in (("mac", "macos"), ("windows", "windows"), ("check", "shield")):
        title, text = view.get(f"download.help.{name}")
        if name == "check":
            text = text.replace("{sums}", view.release.files["sums"].url)
        helps.append(
            f"<div><h3>{view.icon(icon, 26)}<span>{view.md(title)}</span></h3><p>{view.md(text)}</p></div>"
        )
    return f"""<section class="files" id="files"><div class="in">
<h2>{view.t("download.files")}</h2>
<div class="files-table">{"".join(parts)}<div class="files-help">{"".join(helps)}</div></div>
</div></section>"""


def needs(view: View) -> str:
    items = "".join(
        f"<div><dt>{view.md(name)}</dt><dd>{view.md(text)}</dd></div>"
        for name, text in view.get("download.needs.list")
    )
    return f"""<section class="needs-band"><div class="in">
{view.img("disc-memories", view.tw("download.needs.disc_alt"), cls="needs-disc")}
<div class="needs-text"><h2>{view.tt("download.needs.title")}</h2><dl>{items}</dl><p class="needs-without">{view.t("download.needs.without")}</p></div>
</div></section>"""


def more(view: View) -> str:
    old, ios, previous = (view.get(f"download.more.{name}") for name in ("old", "ios", "previous"))
    return f"""<section class="small-print"><div class="in">
<div><h3>{view.md(old[0])}</h3><p>{view.md(old[1])}</p></div>
<div id="iphone"><h3>{view.md(ios[0])}</h3><p>{view.md(ios[1])}</p></div>
<div><h3>{view.md(previous[0])}</h3><p>{view.md(previous[1])}</p><a class="link" href="{REPOSITORY}/releases" rel="noopener">{view.md(previous[2])}</a></div>
</div></section>"""


def render(view: View) -> Content:
    published = "<br>".join(view.md(line) for line in view.get("download.published").split("\n"))
    without = "".join(
        f'<p class="v v-{system} without">{view.t(f"get.{system}")}</p>'
        for system in ("ios", "chromeos", "old")
    )
    body = f"""<section class="download-top"><div class="in">
<div class="top-head"><h1>{view.t("download.heading")}</h1><p>{published}</p></div>
{without}{accordion(view)}
</div></section>
{install(view)}
{table(view)}
{needs(view)}
{more(view)}
{after_download(view)}"""
    return Content(
        title=view.words(view.get("download.title")),
        description=view.words(view.get("download.description")),
        body=body,
        kind="downloads",
    )
