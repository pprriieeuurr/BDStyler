"""The pictures and musics that a template of the user keeps as links to files of this computer:
written beside the templates, never in them, applied to the projects made from them, and replaced
by the copy that the template holds when they cannot take its place.
"""

from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

from bdstyler.core import template_links, user_templates
from bdstyler.core.locations import project_paths
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import TemplateStore, UserTemplate
from bdstyler.models import (
    AudioStreamInfo,
    Background,
    BackgroundKind,
    ImageElement,
    MediaInfo,
    MenuMusic,
    Project,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
OTHER_PNG = b"\x89PNG\r\n\x1a\n" + b"\x07" * 80
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x08" + b"\x00" * 8 + b"\xff\xfb\x90\x64" + b"\x00" * 60


@pytest.fixture
def media(tmp_path: Path) -> dict[str, Path]:
    folder = tmp_path / "Videos of Alice"
    folder.mkdir()
    made = {"thumb": folder / "thumb.png", "logo": folder / "logo.png", "song": folder / "a.mp3"}
    made["thumb"].write_bytes(PNG)
    made["logo"].write_bytes(PNG + b"logo")
    made["song"].write_bytes(MP3)
    return made


@pytest.fixture(autouse=True)
def no_ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    """The musics of these tests are not real sounds: they are analysed by a double."""

    def analysed(path: Path) -> MediaInfo:
        return MediaInfo(path=path, duration_ms=42_000, audio=[AudioStreamInfo(index=0)])

    monkeypatch.setattr(user_templates, "probe_sound", analysed)


@pytest.fixture
def store(tmp_path: Path) -> TemplateStore:
    return TemplateStore(tmp_path / "config")


def project_of(media: dict[str, Path]) -> Project:
    project = get_template("movie").build()
    menu = project.menus[0]
    menu.background = Background(kind=BackgroundKind.IMAGE, image_path=media["thumb"])
    menu.music = MenuMusic(path=media["song"], duration_ms=12_000)
    menu.elements.append(ImageElement(path=media["logo"]))
    return project


def save(store: TemplateStore, media: dict[str, Path], *linked: str) -> UserTemplate:
    links = {media[name]: media[name] for name in linked}
    return store.add(project_of(media), "Series", links=links)


def sidecar(store: TemplateStore, template: UserTemplate) -> Path:
    assert store.base is not None
    return store.base / "template-links" / f"{template.path.stem}.json"


def background_of(project: Project) -> Path:
    path = project.menus[0].background.image_path
    assert path is not None
    return path


def test_the_links_are_written_beside_the_template_and_not_in_it(
    store: TemplateStore, media: dict[str, Path], tmp_path: Path
) -> None:
    linked = save(store, media, "thumb", "song")
    data = json.loads(sidecar(store, linked).read_text(encoding="utf-8"))
    assert data["format"] == "bdstyler-template-links" and data["version"] == 1
    assert sorted(data["links"].values()) == sorted([str(media["thumb"]), str(media["song"])])
    shared = tmp_path / "shared.bdtemplate"
    store.export(linked, shared)
    with zipfile.ZipFile(shared) as archive:
        content = b"".join(archive.read(name) for name in archive.namelist())
    assert b"Videos of Alice" not in content and b"Videos of Alice" not in shared.read_bytes()
    received = TemplateStore(tmp_path / "other computer").import_file(shared)
    assert TemplateStore(tmp_path / "other computer").links_of(received) is None
    assert not (tmp_path / "other computer" / "template-links").exists()


def test_without_links_nothing_is_written_beside_the_template(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media)
    assert store.links_of(template) is None
    assert not sidecar(store, template).exists()
    assert store.apply_links(template, template.build()) == []


def test_a_linked_file_is_read_as_it_is_when_the_template_is_used(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb", "song")
    media["thumb"].write_bytes(OTHER_PNG)  # the thumbnail of the next disc
    project = template.build()
    assert background_of(project) != media["thumb"]
    assert store.apply_links(template, project) == []
    assert background_of(project) == media["thumb"]
    music = project.menus[0].music
    assert music is not None
    assert (music.path, music.duration_ms) == (media["song"], 42_000)
    [logo] = [e for e in project.menus[0].elements if isinstance(e, ImageElement)]
    assert store.is_copy(logo.path) and logo.path.read_bytes() == media["logo"].read_bytes()


def test_the_built_project_itself_is_left_alone(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Listing and building a template never look at what it links to: the gallery builds all."""
    save(store, media, "thumb", "song")
    monkeypatch.setattr(user_templates, "check_menu_file", lambda *a: pytest.fail("looked at"))
    [listed] = store.templates()
    store.signature()
    assert store.is_copy(background_of(listed.build()))
    assert store.is_copy(background_of(listed.build()))


def test_a_missing_linked_file_gives_the_copy_of_the_template(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb", "logo")
    media["thumb"].unlink()
    project = template.build()
    [problem] = store.apply_links(template, project)
    assert problem == f"Fichier introuvable : {media['thumb']}"
    assert store.is_copy(background_of(project))
    assert background_of(project).read_bytes() == PNG
    [logo] = [e for e in project.menus[0].elements if isinstance(e, ImageElement)]
    assert logo.path == media["logo"]


def test_a_file_that_the_project_no_longer_uses_is_not_looked_at(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    template = save(store, media, "logo")
    media["logo"].unlink()
    project = template.build()
    menu = project.menus[0]
    menu.elements = [e for e in menu.elements if not isinstance(e, ImageElement)]
    monkeypatch.setattr(user_templates, "check_menu_file", lambda *a: pytest.fail("looked at"))
    assert store.apply_links(template, project) == []


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        (b"<?xml version='1.0'?><svg/>", "Image illisible : "),
        (b"not a picture", "Image illisible : "),
        (b"", "Image illisible : "),
    ],
)
def test_a_linked_file_that_is_no_picture_is_left_aside(
    store: TemplateStore, media: dict[str, Path], content: bytes, problem: str
) -> None:
    template = save(store, media, "thumb")
    media["thumb"].write_bytes(content)
    project = template.build()
    assert store.apply_links(template, project) == [f"{problem}{media['thumb']}"]
    assert store.is_copy(background_of(project))


def test_a_picture_that_cannot_be_read_is_left_aside(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb")
    seen: list[Path] = []

    def readable(path: Path) -> bool:
        seen.append(path)
        return False

    [problem] = store.apply_links(template, template.build(), readable=readable)
    assert seen == [media["thumb"]] and problem.startswith("Image illisible : ")


def test_a_linked_folder_or_huge_file_is_left_aside(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    template = save(store, media, "thumb")
    media["thumb"].unlink()
    media["thumb"].mkdir()
    [problem] = store.apply_links(template, template.build())
    assert problem == f"Fichier introuvable : {media['thumb']}"
    media["thumb"].rmdir()
    media["thumb"].write_bytes(PNG + b"\x00" * 10_000)
    project = template.build()
    monkeypatch.setattr(user_templates, "MAX_FILE", 5_000)  # more than any file of the template
    [problem] = store.apply_links(template, project)
    assert problem == f"Fichier trop volumineux : {media['thumb']}"


def test_a_music_without_sound_is_left_aside(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    template = save(store, media, "song")
    monkeypatch.setattr(user_templates, "probe_sound", lambda path: MediaInfo(path=path))
    project = template.build()
    assert store.apply_links(template, project) == ["« a.mp3 » ne contient aucune piste audio."]
    music = project.menus[0].music
    assert music is not None and store.is_copy(music.path) and music.duration_ms == 12_000
    media["song"].write_bytes(b"<MPD/>")  # no sound at all: not even analysed
    monkeypatch.setattr(user_templates, "probe_sound", lambda path: pytest.fail("analysed"))
    [problem] = store.apply_links(template, template.build())
    assert problem == f"« {media['song']} » n'est pas une image ou un son qu'un modèle accepte."


@pytest.mark.parametrize("target", ["relative.png", "\\\\.\\pipe\\x", "\\\\?\\C:\\x.png"])
def test_a_link_that_is_not_the_path_of_a_file_is_left_aside(
    store: TemplateStore, media: dict[str, Path], target: str
) -> None:
    template = save(store, media, "thumb")
    path = sidecar(store, template)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["links"] = dict.fromkeys(data["links"], target)
    path.write_text(json.dumps(data), encoding="utf-8")
    project = template.build()
    [problem] = store.apply_links(template, project)
    assert problem.startswith("Fichier introuvable : ")
    assert store.is_copy(background_of(project))


@pytest.mark.parametrize(
    "spoil",
    [
        lambda path: path.write_text("{", encoding="utf-8"),
        lambda path: path.write_text('{"format": "other"}', encoding="utf-8"),
        lambda path: path.write_text(
            path.read_text(encoding="utf-8").replace('"version": 1', '"version": 2'),
            encoding="utf-8",
        ),
        lambda path: path.write_bytes(b" " * (template_links.MAX_SIZE + 1)),
    ],
    ids=["not JSON", "another format", "a later version", "too large"],
)
def test_links_that_cannot_be_read_are_said_to_be_out_of_date(
    store: TemplateStore, media: dict[str, Path], spoil: object
) -> None:
    template = save(store, media, "thumb")
    spoil(sidecar(store, template))  # type: ignore[operator]
    project = template.build()
    [problem] = store.apply_links(template, project)
    assert problem.startswith("Les liens du modèle « Series » ne sont plus à jour")
    assert store.is_copy(background_of(project))


def test_the_links_of_a_template_file_replaced_otherwise_are_not_applied(
    store: TemplateStore, media: dict[str, Path], tmp_path: Path
) -> None:
    template = save(store, media, "thumb")
    other = TemplateStore(tmp_path / "elsewhere").add(get_template("series").build(), "Series")
    shutil.copyfile(other.path, template.path)
    changed = store.get(template.key)
    [problem] = store.apply_links(changed, changed.build())
    assert problem.startswith("Les liens du modèle")


def test_renaming_keeps_the_links_and_deleting_removes_them(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb")
    renamed = store.rename(template, "Another name", "")
    project = renamed.build()
    assert store.apply_links(renamed, project) == []
    assert background_of(project) == media["thumb"]
    store.delete(renamed)
    assert not sidecar(store, renamed).exists()


def test_a_template_that_takes_the_place_of_another_keeps_only_its_own_links(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    first = save(store, media, "thumb", "song")
    again = store.add(project_of(media), "Series", replacing=first)
    assert store.links_of(again) is None
    again = store.add(
        project_of(media), "Series", replacing=again, links={media["logo"]: media["logo"]}
    )
    links = store.links_of(again)
    assert links is not None and list(links.targets.values()) == [media["logo"]]


def test_a_new_template_does_not_take_the_links_of_one_whose_file_was_removed(
    store: TemplateStore, media: dict[str, Path], tmp_path: Path
) -> None:
    template = save(store, media, "thumb")
    template.path.unlink()  # removed with the file manager
    assert store.add(project_of(media), "Series").path == template.path
    assert not sidecar(store, template).exists()
    save(store, media, "thumb")
    for each in store.templates():
        store.delete(each)
    shared = tmp_path / "Series.bdtemplate"
    TemplateStore(tmp_path / "elsewhere").export(
        TemplateStore(tmp_path / "elsewhere").add(project_of(media), "Series"), shared
    )
    sidecar(store, template).parent.mkdir(exist_ok=True)
    sidecar(store, template).write_text("{}", encoding="utf-8")  # left there
    imported = store.import_file(shared)
    assert imported.path == template.path and store.links_of(imported) is None


def test_what_stands_for_a_link_in_a_project_made_from_the_template(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb")
    copy = background_of(template.build())
    assert store.linked_files(template) == {media["thumb"]: media["thumb"], copy: media["thumb"]}
    assert store.linked_files(save(store, media)) == {}
    stale = save(store, media, "thumb")
    stale.path.write_bytes(stale.path.read_bytes() + b"\x00")  # changed by other means
    assert store.linked_files(stale) == {}


def test_a_link_keeps_the_path_that_was_given(
    store: TemplateStore, media: dict[str, Path], tmp_path: Path
) -> None:
    """A link to a symbolic link follows it: it is what the user points it at."""
    if sys.platform == "win32":
        pytest.skip("a symbolic link needs a right that Windows does not give by default")
    latest = tmp_path / "latest.png"
    latest.symlink_to(media["thumb"])
    project = project_of(media)
    project.menus[0].background.image_path = latest
    template = store.add(project, "Series", links={latest: latest})
    latest.unlink()
    latest.symlink_to(media["logo"])
    made = template.build()
    assert store.apply_links(template, made) == []
    assert background_of(made) == latest
    assert latest in project_paths(made)


def held(store: TemplateStore, template: UserTemplate, media: dict[str, Path]) -> Project:
    """A project made from ``template`` while the thumbnail is away: it holds the copy."""
    media["thumb"].rename(media["thumb"].with_suffix(".away"))
    project = template.build()
    assert store.apply_links(template, project)
    media["thumb"].with_suffix(".away").rename(media["thumb"])
    assert store.is_copy(background_of(project))
    return project


def save_again(store: TemplateStore, project: Project, replacing: UserTemplate) -> UserTemplate:
    """What the window does: each file that the replaced template linked is kept linked."""
    previous = store.linked_files(replacing, stale=True)
    files = [item.path for item in user_templates.template_files(project)]
    links = {file: previous[file] for file in files if file in previous}
    return store.add(project, "Series", replacing=replacing, links=links)


def test_a_project_that_holds_an_earlier_copy_keeps_the_link(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    logo_first = project_of(media)
    logo_first.menus[0].background = Background(kind=BackgroundKind.IMAGE, image_path=media["logo"])
    logo_first.menus[0].elements.append(ImageElement(path=media["thumb"]))
    template = store.add(logo_first, "Series", links={media["thumb"]: media["thumb"]})
    project = held(store, template, media)  # the thumbnail as image2.png
    old_copy = [e for e in project.menus[0].elements if isinstance(e, ImageElement)][-1].path
    assert old_copy is not None and old_copy.name == "image2.png"
    project.menus[0].background = Background()  # the logo goes: the thumbnail becomes image1
    project.menus[0].elements = [
        e
        for e in project.menus[0].elements
        if not isinstance(e, ImageElement) or e.path == old_copy
    ]
    for _ in range(2):  # saved again, then once more from the same project
        template = save_again(store, project, template)
        links = store.links_of(template)
        assert links is not None and list(links.targets.values()) == [media["thumb"]]
        assert store.linked_files(template)[old_copy] == media["thumb"]


def test_renaming_keeps_the_history_of_the_links(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb")
    first = background_of(template.build())
    media["thumb"].write_bytes(PNG + b"new")
    template = store.add(
        project_of(media), "Series", replacing=template, links={media["thumb"]: media["thumb"]}
    )
    renamed = store.rename(template, "Another", "")
    linked = store.linked_files(renamed)
    assert linked[first] == media["thumb"] and linked[background_of(renamed.build())] != first


def test_the_history_of_a_link_stays_short_and_only_names_copies(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(template_links, "MAX_COPIES", 3)
    template = save(store, media, "thumb")
    for number in range(5):
        media["thumb"].write_bytes(PNG + bytes([number]))
        template = store.add(
            project_of(media), "Series", replacing=template, links={media["thumb"]: media["thumb"]}
        )
    links = store.links_of(template)
    assert links is not None
    [history] = links.copies.values()
    assert len(history) == 3 and len(set(history)) == 3
    path = sidecar(store, template)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["copies"] = {inside: ["../../x.png", "a/b"] for inside in data["links"]}
    path.write_text(json.dumps(data), encoding="utf-8")
    links = store.links_of(template)
    assert links is not None and list(links.copies.values()) == [[]]


def test_out_of_date_links_still_say_what_was_linked(
    store: TemplateStore, media: dict[str, Path]
) -> None:
    template = save(store, media, "thumb")
    copy = background_of(template.build())
    template.path.write_bytes(template.path.read_bytes() + b"\x00")  # changed by other means
    assert store.linked_files(template) == {}
    assert store.linked_files(template, stale=True) == {
        media["thumb"]: media["thumb"],
        copy: media["thumb"],
    }


@pytest.mark.parametrize("operation", ["save", "replace", "rename"])
def test_links_that_cannot_be_written_are_said_apart(
    operation: str,
    store: TemplateStore,
    media: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    template = save(store, media, "thumb") if operation != "save" else None

    def refused(*args: object) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(template_links, "write_links", refused)
    with pytest.raises(user_templates.LinksError, match="locked"):
        if operation == "rename":
            assert template is not None
            store.rename(template, "Another name", "")
        else:
            links = {media["thumb"]: media["thumb"]}
            store.add(project_of(media), "Series", replacing=template, links=links)
    [written] = store.templates()  # the template itself is saved
    assert written.name == ("Another name" if operation == "rename" else "Series")


def test_links_that_cannot_be_removed_do_not_fail(
    store: TemplateStore, media: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    template = save(store, media, "thumb")

    def refused(*args: object) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(template_links, "write_links", refused)
    store.delete(template)
    assert store.templates() == []


@pytest.mark.parametrize("target", ["/tmp/x\x00.png", "/tmp/x\ud800.png"])
def test_a_link_to_no_possible_file_is_left_aside(
    store: TemplateStore, media: dict[str, Path], target: str
) -> None:
    template = save(store, media, "thumb")
    path = sidecar(store, template)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["links"] = dict.fromkeys(data["links"], target)
    path.write_text(json.dumps(data), encoding="utf-8")
    project = template.build()
    [problem] = store.apply_links(template, project)
    assert problem.startswith("Fichier introuvable : ")
    assert store.is_copy(background_of(project))
