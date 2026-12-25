"""What the application and the documentation send their reader to exists in the repository:
the forms of the page that "Report a problem…" opens, the address of the project, the version
that the package and the documents name, the lines that still receive fixes, the files and
headings that the Markdown documents link to, and the screenshots of the guide in each language.

No YAML reader is installed with the tests: the forms are read line by line, as much as it
takes to catch what makes GitHub refuse one (a missing key, an unknown kind of field, the same
identifier twice).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import bdstyler
from bdstyler.gui import links
from bdstyler.models import Project

ROOT = Path(__file__).resolve().parents[1]
FORMS = ROOT / ".github" / "ISSUE_TEMPLATE"
#: The kinds of fields of an issue form of GitHub.
FIELD_KINDS = {"markdown", "textarea", "input", "dropdown", "checkboxes"}
#: The documents written for a reader of the repository, the guides and the reference included (the
#: spikes keep their own notes).
DOCUMENTS = sorted([*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")])

LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)
FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)


def forms() -> list[Path]:
    return sorted(path for path in FORMS.glob("*.yml") if path.name != "config.yml")


def test_report_a_problem_leads_to_the_forms_of_the_repository() -> None:
    assert f"{links.PROJECT_URL}/issues/new/choose" == links.ISSUES_URL
    assert (FORMS / "config.yml").is_file()
    assert [path.stem for path in forms()] == ["bug_report", "feature_request", "player_report"]


@pytest.mark.parametrize("form", forms(), ids=lambda path: path.stem)
def test_a_form_is_one_that_github_accepts(form: Path) -> None:
    text = form.read_text(encoding="utf-8")
    assert "\t" not in text  # YAML indents with spaces
    keys = re.findall(r"^([a-z_]+):", text, re.MULTILINE)
    assert keys[:2] == ["name", "description"] and keys[-1] == "body", keys
    assert set(keys) <= {"name", "description", "title", "labels", "body"}, keys
    fields = re.split(r"^  - type: ", text.split("\nbody:\n", 1)[1], flags=re.MULTILINE)[1:]
    assert fields, "a form without a field"
    identifiers = []
    for field in fields:
        kind = field.splitlines()[0].strip()
        assert kind in FIELD_KINDS, kind
        assert "\n    attributes:\n" in field, field
        if kind == "markdown":
            assert "\n      value: |\n" in field
            continue
        found = re.findall(r"^    id: ([a-z][a-z-]*)$", field, re.MULTILINE)
        assert len(found) == 1, field
        identifiers += found
        assert re.search(r'^      label: ".+"$', field, re.MULTILINE), field
        if kind in ("dropdown", "checkboxes"):
            assert "\n      options:\n" in field, field
    assert len(set(identifiers)) == len(identifiers), identifiers
    assert "required: true" in text  # an empty report cannot be sent


def test_the_address_of_the_project_is_the_same_everywhere() -> None:
    # The Help menu, the "about" texts of the packages and the documents: one repository.
    for tool in ("build_app.py", "package_app.py", "android_licences.py"):
        source = (ROOT / "tools" / tool).read_text(encoding="utf-8")
        assert f'PROJECT_URL = "{links.PROJECT_URL}"' in source, tool
    owner = links.PROJECT_URL.rsplit("/", 1)[0]
    written = [*DOCUMENTS, *FORMS.glob("*.yml")]
    for path in written:
        for found in re.findall(rf"{re.escape(owner)}/([\w.-]+)", path.read_text(encoding="utf-8")):
            assert f"{owner}/{found.removesuffix('.git')}" == links.PROJECT_URL, (path.name, found)


def test_a_release_is_named_the_same_everywhere() -> None:
    # The steps of a release are done by hand: the package, the documents that name its version
    # and the changelog, which says what it changed, go together.
    version = re.escape(bdstyler.__version__)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(rf"^> \*\*Version {version}[,.]", readme, re.MULTILINE)
    architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert re.search(rf"^> Status: \*\*[\w -]+ \({version}\)\*\*", architecture, re.MULTILINE)
    one = r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?"
    earlier = rf"(?:{one}, )*{one}"  # 0.1.0, …, 1.0.0rc2, …, 2.0.0
    assert re.search(rf"releases {earlier} and {version},", architecture)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## {version} — \d{{4}}-\d\d-\d\d$", changelog, re.MULTILINE)
    example = (ROOT / "src" / "bdstyler" / "core" / "project_io.py").read_text(encoding="utf-8")
    assert re.search(rf'"app_version": "{version}"', example)


def test_the_lines_that_receive_fixes_are_the_ones_of_the_releases() -> None:
    # Since 1.0 each minor version receives the fixes of the later ones for a week (a month until
    # 2026-12-18) after the version that follows it (SECURITY.md). The table is filled by hand at
    # each release: the line of this version leads it with this version, and each earlier line has
    # the date its fixes end.
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    rows = re.findall(
        r"^\| (\d+\.\d+) \| (\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?) \| (.+?) \|$", security, re.MULTILINE
    )
    major, minor, _ = bdstyler.__version__.split(".", 2)
    assert rows[0][:2] == (f"{major}.{minor}", bdstyler.__version__)
    assert not re.match(r"\d{4}-\d\d-\d\d", rows[0][2])  # the latest line has no end yet
    lines = [tuple(map(int, line.split("."))) for line, _, _ in rows]
    assert lines == sorted(lines, reverse=True) and len(set(lines)) == len(lines)
    assert lines[-1] == (1, 0)  # the promise starts with 1.0
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    for line, latest, _ in rows:
        assert latest.startswith(f"{line}.")
        assert re.search(rf"^## {re.escape(latest)} — ", changelog, re.MULTILINE), latest
    # An alpha, a beta or a release candidate is not the latest version yet: the line before it
    # has no end either.
    without_end = 2 if re.search(r"(?:a|b|rc)\d+$", bdstyler.__version__) else 1
    for _, _, until in rows[without_end:]:
        assert re.match(r"\d{4}-\d\d-\d\d ", until), until
    # The fixes of a line are tested like those of main: the CI runs on the pushes to its branch.
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert re.search(r'^    branches: \[main, "\[0-9\]\+\.\[0-9\]\+\.x"\]$', workflow, re.MULTILINE)


def test_the_examples_of_a_saved_file_are_ones_that_this_version_writes() -> None:
    # The project and the template that the guides and the reference show: the version they name is
    # this one (a release candidate may already name its release), with the schema that it writes.
    # Two works that both moved these numbers are merged without a conflict, and may leave a pair
    # that no version writes.
    release = re.sub(r"(?:a|b|rc)\d+$", "", bdstyler.__version__)
    shown = []
    for path in DOCUMENTS:
        for example in FENCE.findall(path.read_text(encoding="utf-8")):
            version = re.search(r'"app_version": "([^"]+)"', example)
            schema = re.search(r'"schema_version": (\d+)', example)
            if version and schema:
                shown.append((path.relative_to(ROOT).as_posix(), version[1], int(schema[1])))
    assert len(shown) >= 3, shown  # the two guides and the reference
    known = {(release, Project.SCHEMA_VERSION), (bdstyler.__version__, Project.SCHEMA_VERSION)}
    assert [example for example in shown if example[1:] not in known] == []


def test_the_pages_that_open_the_documentation_follow_the_same_version() -> None:
    guides = [f"user-guide/{code}/README.md" for code in ("de", "en", "es", "fr", "it")]
    named = {}
    for page in ("README.md", "reference/README.md", *guides):
        text = (ROOT / "docs" / page).read_text(encoding="utf-8")
        named[page] = re.findall(r"BDStyler (\d+\.\d+)\b", text)[0]
    assert len(set(named.values())) == 1, named


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation gone, spaces as hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    return {slug(heading) for heading in HEADING.findall(text)}


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda path: path.relative_to(ROOT).as_posix())
def test_the_links_of_a_document_lead_somewhere(document: Path) -> None:
    text = FENCE.sub("", document.read_text(encoding="utf-8"))
    broken = []
    for target in LINK.findall(text):
        if re.match(r"[a-z][a-z0-9+.-]*:", target):  # https:, mailto:: not ours to check
            continue
        name, _, anchor = target.partition("#")
        file = document if not name else (document.parent / name).resolve()
        missing = not file.exists()
        if missing or (anchor and file.suffix == ".md" and anchor not in anchors(file)):
            broken.append(target)
    assert not broken, broken


@pytest.mark.parametrize("language", ["fr", "de", "es", "it"])
def test_a_guide_shows_the_screenshots_of_its_language(language: str) -> None:
    """Those of ``docs/images/`` are in English; each language has the same ones in its folder
    (``tools/make_screenshots.py --language``)."""
    images = ROOT / "docs" / "images"
    english = {path.stem for path in images.glob("*.png")}
    assert {path.stem for path in (images / language).glob("*.webp")} == english
    shown = [
        target
        for chapter in (ROOT / "docs" / "user-guide" / language).glob("*.md")
        for target in LINK.findall(chapter.read_text(encoding="utf-8"))
        if "/images/" in target
    ]
    assert {target.rpartition("/")[0] for target in shown} == {f"../../images/{language}"}
