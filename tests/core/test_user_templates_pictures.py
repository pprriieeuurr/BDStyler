"""The pictures of the buttons in the templates of the user (release 2.1.0).

A template walks its files by hand (``user_templates._map_files``): a picture on a button is one
of them, the one that its states share and the one of each state, with the same names under
``assets/``, the same limits and the same checks as the pictures of the menus.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from bdstyler.core import user_templates
from bdstyler.core.locations import project_paths
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import (
    TemplateError,
    TemplateStore,
    extract_template,
    read_template,
    template_project,
    write_template,
)
from bdstyler.models import (
    Background,
    BackgroundKind,
    Button,
    ButtonState,
    FitMode,
    ImageElement,
    Menu,
    Project,
)

from .test_user_templates import JPG, MP3, PNG, contents, rewritten, zipped

GIF = b"GIF89a" + b"\x00" * 20
STATES = list(ButtonState)


def picture(folder: Path, name: str, content: bytes = PNG) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / name
    file.write_bytes(content)
    return file


def project_of(*buttons: Button, background: Path | None = None) -> Project:
    """A project of one menu holding ``buttons`` (and an image background if one is given)."""
    menu = Menu(name="Menu")
    menu.elements.extend(buttons)
    if background is not None:
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=background)
    return Project(menus=[menu])


def button_with(shared: Path | None, *own: Path | None) -> Button:
    """A button that shows ``shared``, and in each state the picture of ``own``."""
    button = Button(label="Lire")
    button.style.image_path = shared
    for state, path in zip(STATES, own, strict=True):
        button.style.for_state(state).image_path = path
    return button


def buttons_of(project: Project) -> list[Button]:
    return [e for menu in project.menus for e in menu.elements if isinstance(e, Button)]


@pytest.fixture
def four(tmp_path: Path) -> list[Path]:
    """Four different pictures, in a folder with a name that is not plain."""
    folder = tmp_path / "pictures d'Alice"
    return [
        picture(folder, "partagée.png", PNG),
        picture(folder, "repos é.jpg", JPG + b"1"),
        picture(folder, "survol.gif", GIF),
        picture(folder, "appui.png", PNG + b"4"),
    ]


class TestWritten:
    def test_the_four_pictures_of_a_button_go_into_the_template(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        shared, normal, selected, activated = four
        project = project_of(button_with(shared, normal, selected, activated))
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Boutons")
        entries = contents(path)
        assert sorted(entries) == [
            "assets/image1.png",
            "assets/image2.jpg",
            "assets/image3.gif",
            "assets/image4.png",
            "template.json",
        ]
        # numbered in the order of the walk: the shared picture, then the states
        assert entries["assets/image1.png"] == PNG
        assert entries["assets/image2.jpg"] == JPG + b"1"
        assert entries["assets/image3.gif"] == GIF
        assert entries["assets/image4.png"] == PNG + b"4"

    def test_the_template_names_its_copies_and_none_of_the_files_of_the_user(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        project = project_of(button_with(four[0], four[1], four[2], four[3]))
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Boutons")
        text = contents(path)["template.json"].decode()
        assert "Alice" not in text and tmp_path.name not in text and "partagée" not in text
        [saved] = json.loads(text)["project"]["menus"][0]["elements"]
        style = saved["style"]
        assert style["image_path"] == "assets/image1.png"
        assert [style[state.value]["image_path"] for state in STATES] == [
            "assets/image2.jpg",
            "assets/image3.gif",
            "assets/image4.png",
        ]
        assert style["image_fit"] == "cover"

    def test_the_project_itself_is_left_alone(self, four: list[Path], tmp_path: Path) -> None:
        project = project_of(button_with(four[0], four[1], None, None))
        write_template(tmp_path / "t.bdtemplate", project, "Boutons")
        [button] = buttons_of(project)
        assert button.style.image_path == four[0]
        assert button.style.normal.image_path == four[1]

    def test_a_template_keeps_the_pictures_of_the_buttons(self, four: list[Path]) -> None:
        project = project_of(button_with(four[0], four[1], None, None))
        kept = template_project(project)
        assert kept.menus == project.menus
        assert project_paths(kept) == project_paths(project)

    def test_one_file_used_several_times_is_one_asset(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        """The same file as the shared picture and as the picture of two states, on two buttons,
        and as a background and an image of the menu: written once.
        """
        shared = four[0]
        first = button_with(shared, shared, None, shared)
        second = button_with(None, shared, shared, None)
        project = project_of(first, second, background=shared)
        project.menus[0].elements.append(ImageElement(path=shared))
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Une seule")
        assert sorted(contents(path)) == ["assets/image1.png", "template.json"]
        restored = read_template(path).project
        assert {file.as_posix() for file in project_paths(restored)} == {"assets/image1.png"}

    def test_two_files_of_the_same_name_in_two_folders_are_two_assets(self, tmp_path: Path) -> None:
        first = picture(tmp_path / "a", "image1.png", PNG)
        second = picture(tmp_path / "b", "image1.png", PNG + b"2")
        project = project_of(button_with(first, second, None, None))
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Homonymes")
        entries = contents(path)
        assert entries["assets/image1.png"] == PNG
        assert entries["assets/image2.png"] == PNG + b"2"

    @pytest.mark.parametrize(
        "name",
        ["assets/image1.png", "../../x.png", "Ünïcödé ✓ 画像.png", "a b.PNG", "x" * 120],
    )
    def test_the_name_of_a_picture_never_decides_where_it_is_stored(
        self, tmp_path: Path, name: str
    ) -> None:
        """Only the names that BDStyler makes (``assets/imageN.ext``) go into the archive."""
        file = tmp_path / "pictures" / Path(name).name
        picture(file.parent, file.name)
        project = project_of(button_with(None, file, None, None))
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Noms")
        assert sorted(contents(path)) == ["assets/image1.png", "template.json"]
        [button] = buttons_of(read_template(path).project)
        assert button.style.normal.image_path == Path("assets/image1.png")

    def test_the_format_is_read_in_the_file_not_in_its_name(self, tmp_path: Path) -> None:
        """A JPEG named ``.png`` is stored as the JPEG it is, as for the other pictures."""
        file = picture(tmp_path, "faux.png", JPG)
        path = tmp_path / "t.bdtemplate"
        write_template(path, project_of(button_with(file, None, None, None)), "t")
        assert "assets/image1.jpg" in contents(path)

    def test_the_fit_is_kept(self, four: list[Path], tmp_path: Path) -> None:
        button = button_with(four[0], None, None, None)
        button.style.image_fit = FitMode.STRETCH
        path = tmp_path / "t.bdtemplate"
        write_template(path, project_of(button), "Étiré")
        assert (
            json.loads(contents(path)["template.json"])["project"]["menus"][0]["elements"][0][
                "style"
            ]["image_fit"]
            == "stretch"
        )
        [read] = buttons_of(read_template(path).project)
        assert read.style.image_fit is FitMode.STRETCH

    def test_a_template_without_a_picture_on_a_button_has_no_more_entries_than_before(
        self, tmp_path: Path
    ) -> None:
        """The templates of the program have buttons and no picture: ``template.json`` is alone."""
        project = get_template("movie").build("gold")
        assert buttons_of(project)
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Film")
        assert list(contents(path)) == ["template.json"]
        assert read_template(path).files == ()


class TestRefused:
    def test_a_missing_picture_is_named_as_that_of_an_image_is(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        """The same refusal, with the name of the file, for a button, a state and an image."""
        gone = four[2]
        gone.unlink()
        for project in (
            project_of(button_with(gone, None, None, None)),
            project_of(button_with(None, None, gone, None)),
            project_of(button_with(four[0], None, None, None), background=gone),
        ):
            with pytest.raises(TemplateError, match="Fichiers introuvables") as refused:
                write_template(tmp_path / "t.bdtemplate", project, "Perdu")
            assert gone.name in str(refused.value)
        assert not (tmp_path / "t.bdtemplate").exists()

    def test_every_missing_picture_is_named_once(self, four: list[Path], tmp_path: Path) -> None:
        for file in four[1:]:
            file.unlink()
        project = project_of(button_with(four[0], four[1], four[1], four[3]))
        with pytest.raises(TemplateError) as refused:
            write_template(tmp_path / "t.bdtemplate", project, "Perdus")
        message = str(refused.value)
        assert message.count(four[1].name) == 1
        assert four[3].name in message and four[2].name not in message

    @pytest.mark.parametrize("carrier", range(4), ids=["shared", "normal", "selected", "activated"])
    def test_what_is_not_a_picture_is_refused_wherever_it_is(
        self, carrier: int, tmp_path: Path
    ) -> None:
        bad = picture(tmp_path, "not a picture.png", b"not a picture, just some text")
        button = button_with(None, None, None, None)
        button.style.image_carriers()[carrier].image_path = bad
        with pytest.raises(TemplateError, match="accepte") as refused:
            write_template(tmp_path / "t.bdtemplate", project_of(button), "Mauvais")
        assert "not a picture.png" in str(refused.value)
        assert not (tmp_path / "t.bdtemplate").exists()

    @pytest.mark.parametrize(
        "content",
        [
            b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n",
            b"<svg xmlns='http://www.w3.org/2000/svg'/>",
            b"",
            b"\x89PNG",  # the magic number of a PNG is eight bytes
        ],
    )
    def test_a_playlist_a_drawing_or_an_empty_file_named_like_a_picture_is_refused(
        self, content: bytes, tmp_path: Path
    ) -> None:
        file = picture(tmp_path, "tricky.png", content)
        with pytest.raises(TemplateError, match="accepte"):
            write_template(
                tmp_path / "t.bdtemplate", project_of(button_with(None, None, file, None)), "t"
            )

    def test_a_sound_is_not_a_picture(self, tmp_path: Path) -> None:
        """A button shows pictures: the sound that a menu plays is no picture of it."""
        sound = picture(tmp_path, "song.png", MP3)
        with pytest.raises(TemplateError, match="accepte"):
            write_template(
                tmp_path / "t.bdtemplate", project_of(button_with(sound, None, None, None)), "t"
            )


class TestLimits:
    def distinct(self, folder: Path, count: int) -> list[Path]:
        return [
            picture(folder, f"p{number}.png", PNG + str(number).encode()) for number in range(count)
        ]

    def grouped(self, files: list[Path]) -> Project:
        """``files`` spread over buttons, four pictures a button."""
        buttons = []
        for start in range(0, len(files), 4):
            group = files[start : start + 4]
            buttons.append(button_with(group[0], *[*group[1:], *[None] * (4 - len(group))][:3]))
        return project_of(*buttons)

    def test_199_pictures_and_the_json_make_a_template_of_200_entries(self, tmp_path: Path) -> None:
        files = self.distinct(tmp_path / "many", user_templates.MAX_ENTRIES - 1)
        path = tmp_path / "t.bdtemplate"
        write_template(path, self.grouped(files), "Plein")
        assert len(contents(path)) == user_templates.MAX_ENTRIES
        assert len(read_template(path).files) == user_templates.MAX_ENTRIES - 1

    def test_one_more_picture_is_refused(self, tmp_path: Path) -> None:
        files = self.distinct(tmp_path / "many", user_templates.MAX_ENTRIES)
        with pytest.raises(TemplateError, match=r"plus de 199 images et musiques"):
            write_template(tmp_path / "t.bdtemplate", self.grouped(files), "Trop")
        assert not (tmp_path / "t.bdtemplate").exists()

    def test_the_same_picture_a_hundred_times_is_one_entry(self, tmp_path: Path) -> None:
        file = picture(tmp_path, "one.png")
        project = project_of(*[button_with(file, file, file, file) for _ in range(100)])
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Même")
        assert sorted(contents(path)) == ["assets/image1.png", "template.json"]

    @pytest.mark.parametrize("limit", ["MAX_FILE", "MAX_TOTAL"])
    def test_a_picture_that_is_too_large_is_refused(
        self, limit: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        file = picture(tmp_path, "big.png")  # 48 bytes
        monkeypatch.setattr(user_templates, limit, len(PNG) - 1)
        with pytest.raises(TemplateError, match="volumineux"):
            write_template(
                tmp_path / "t.bdtemplate", project_of(button_with(None, None, None, file)), "t"
            )

    def test_the_total_counts_every_picture_once(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A template that holds the same picture four times weighs one picture; the one that
        holds two different pictures weighs more, and the limit that fits the first refuses it.
        """
        one, two = picture(tmp_path, "one.png"), picture(tmp_path, "two.png", PNG + b"2")
        same = project_of(button_with(one, one, one, one))
        write_template(tmp_path / "ok.bdtemplate", same, "Une")
        weight = sum(len(content) for content in contents(tmp_path / "ok.bdtemplate").values())
        monkeypatch.setattr(user_templates, "MAX_TOTAL", weight)
        write_template(tmp_path / "again.bdtemplate", same, "Une")
        with pytest.raises(TemplateError, match="volumineux"):
            write_template(
                tmp_path / "no.bdtemplate", project_of(button_with(one, two, None, None)), "Deux"
            )


@pytest.fixture
def received(four: list[Path], tmp_path: Path) -> Path:
    path = tmp_path / "received.bdtemplate"
    button = button_with(four[0], four[1], None, four[3])
    button.style.image_fit = FitMode.CONTAIN
    write_template(path, project_of(button), "Reçu")
    return path


def button_json(path: Path) -> dict[str, object]:
    data = json.loads(contents(path)["template.json"])
    return data["project"]  # type: ignore[no-any-return]


class TestReceived:
    """What someone else sends is read as untrusted: a button may name only the pictures that the
    template holds, in the names that BDStyler gives them."""

    def with_picture(self, received: Path, where: str, value: str) -> Path:
        project = button_json(received)
        style = project["menus"][0]["elements"][0]["style"]  # type: ignore[index]
        (style if where == "shared" else style[where])["image_path"] = value
        return rewritten(received, project=project)

    @pytest.mark.parametrize("where", ["shared", "normal", "selected", "activated"])
    @pytest.mark.parametrize(
        "target",
        [
            "C:/Users/someone/secret.png",
            "/etc/passwd",
            "../secret.png",
            "assets/../secret.png",
            "assets/music1.mp3",
            "assets/Image1.png",
            "image1.png",
            "",
        ],
    )
    def test_a_path_outside_the_template_is_refused(
        self, received: Path, where: str, target: str
    ) -> None:
        with pytest.raises(TemplateError, match=r"inattendu|invalide"):
            read_template(self.with_picture(received, where, target))

    @pytest.mark.parametrize("where", ["shared", "normal", "selected", "activated"])
    def test_a_picture_that_the_archive_lacks_is_refused(self, received: Path, where: str) -> None:
        with pytest.raises(TemplateError, match=r"manque assets/image9\.png"):
            read_template(self.with_picture(received, where, "assets/image9.png"))

    def test_an_asset_of_the_archive_that_no_button_names_is_still_accepted_as_before(
        self, received: Path
    ) -> None:
        """What a template holds beyond what its project names is left aside, as it always was."""
        entries = contents(received) | {"assets/image9.png": PNG}
        assert read_template(zipped(received, entries)).files == read_template(received).files

    def test_a_picture_of_a_button_that_is_not_one_is_refused_whatever_its_name(
        self, received: Path
    ) -> None:
        entries = contents(received) | {"assets/image1.png": b"<svg xmlns='x'/>"}
        with pytest.raises(TemplateError, match="accepte"):
            read_template(zipped(received, entries))

    def test_a_button_cannot_name_a_sound_of_the_template(self, received: Path) -> None:
        """A button names a picture: ``assets/music1.mp3`` is not one, whatever it holds."""
        entries = contents(received) | {"assets/music1.mp3": MP3}
        data = json.loads(entries["template.json"])
        data["project"]["menus"][0]["elements"][0]["style"]["selected"]["image_path"] = (
            "assets/music1.mp3"
        )
        entries["template.json"] = json.dumps(data).encode()
        with pytest.raises(TemplateError, match="inattendu"):
            read_template(zipped(received, entries))

    def test_what_is_read_is_what_was_written(self, received: Path) -> None:
        content = read_template(received)
        [button] = buttons_of(content.project)
        assert button.style.image_path == Path("assets/image1.png")
        assert button.style.normal.image_path == Path("assets/image2.jpg")
        assert button.style.selected.image_path is None
        assert button.style.activated.image_path == Path("assets/image3.png")
        assert button.style.image_fit is FitMode.CONTAIN
        assert content.files == ("assets/image1.png", "assets/image2.jpg", "assets/image3.png")

    def test_a_template_with_a_value_that_is_not_a_path_is_refused(self, received: Path) -> None:
        project = button_json(received)
        project["menus"][0]["elements"][0]["style"]["image_path"] = 3  # type: ignore[index]
        with pytest.raises(TemplateError, match="invalide"):
            read_template(rewritten(received, project=project))


class TestMadeIntoAProject:
    def test_the_project_has_its_own_copies_of_the_pictures(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        shared, normal, selected, activated = four
        button = button_with(shared, normal, selected, activated)
        button.style.image_fit = FitMode.STRETCH
        path = tmp_path / "t.bdtemplate"
        write_template(path, project_of(button), "Boutons")
        shutil.rmtree(shared.parent)  # the originals are gone
        copies = tmp_path / "copies"
        made = extract_template(path, copies)
        [out] = buttons_of(made)
        assert out.style.image_fit is FitMode.STRETCH
        assert out.style.image_path is not None
        assert out.style.image_path.read_bytes() == PNG
        assert out.style.normal.image_path is not None
        assert out.style.normal.image_path.read_bytes() == JPG + b"1"
        assert out.style.selected.image_path is not None
        assert out.style.selected.image_path.read_bytes() == GIF
        assert out.style.activated.image_path is not None
        assert out.style.activated.image_path.read_bytes() == PNG + b"4"
        assert all(file.is_relative_to(copies) for file in project_paths(made))
        assert all(file.is_file() for file in project_paths(made))

    def test_a_picture_shared_by_two_buttons_is_copied_once(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        project = project_of(
            button_with(four[0], None, None, None), button_with(None, four[0], four[0], None)
        )
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Deux")
        made = extract_template(path, tmp_path / "copies")
        assert len(project_paths(made)) == 1
        assert len(list((tmp_path / "copies").rglob("*.png"))) == 1
        first, second = buttons_of(made)
        assert first.style.image_path == second.style.normal.image_path

    def test_the_pictures_shown_by_each_state_are_those_that_the_button_had(
        self, four: list[Path], tmp_path: Path
    ) -> None:
        button = button_with(four[0], None, four[2], None)
        path = tmp_path / "t.bdtemplate"
        write_template(path, project_of(button), "Boutons")
        [out] = buttons_of(extract_template(path, tmp_path / "copies"))
        shown = [out.style.image_for(state) for state in STATES]
        assert shown[0] == shown[2] == out.style.image_path
        assert shown[1] is not None and shown[1].read_bytes() == GIF

    def test_the_templates_of_the_user_keep_them(self, four: list[Path], tmp_path: Path) -> None:
        store = TemplateStore(tmp_path / "config")
        saved = store.add(project_of(button_with(four[0], four[1], None, None)), "Mes boutons")
        shutil.rmtree(four[0].parent)
        [out] = buttons_of(saved.build())
        assert out.style.image_path is not None and out.style.image_path.read_bytes() == PNG
        assert out.style.normal.image_path is not None
        assert out.style.normal.image_path.read_bytes() == JPG + b"1"
        # a template sent to someone else arrives whole, and is not received twice
        sent = tmp_path / "sent.bdtemplate"
        store.export(saved, sent)
        other = TemplateStore(tmp_path / "other")
        received = other.import_file(sent)
        assert other.import_file(sent) == received
        [again] = buttons_of(received.build())
        assert again.style.image_path is not None and again.style.image_path.read_bytes() == PNG

    def test_a_template_renamed_keeps_its_pictures(self, four: list[Path], tmp_path: Path) -> None:
        store = TemplateStore(tmp_path / "config")
        saved = store.add(project_of(button_with(four[0], None, None, four[3])), "Avant")
        renamed = store.rename(saved, "Après", "Autre description")
        [out] = buttons_of(renamed.build())
        assert out.style.activated.image_path is not None
        assert out.style.activated.image_path.read_bytes() == PNG + b"4"
        assert read_template(renamed.path).files == read_template(saved.path).files
