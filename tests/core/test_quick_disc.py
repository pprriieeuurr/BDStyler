"""A disc made from a template and videos without the editor (``bdstyler.core.quick_disc``), as
the Android application and ``bdstyler-cli new`` make it: the template that is named, the pictures,
texts and musics put in place of its own, and the videos in its slots.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import media_import, quick_disc, user_templates
from bdstyler.core.media_import import Analysis
from bdstyler.core.quick_disc import Changes, QuickDiscError
from bdstyler.core.slots import empty_slots, natural_order
from bdstyler.core.standard_popup import standard_titles
from bdstyler.core.templates import BLANK, build_template, get_template, templates
from bdstyler.core.user_templates import TemplateStore, UserTemplate
from bdstyler.encoders.ffprobe import MenuVideo, ProbeError
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Action,
    ActionKind,
    AudioStreamInfo,
    BackgroundKind,
    Button,
    FrameRate,
    ImageElement,
    MediaInfo,
    MenuMusic,
    TextElement,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendUnavailableError

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x08" + b"\x00" * 8 + b"\xff\xfb\x90\x64" + b"\x00" * 60


def analysis(path: Path, frame_rate: FrameRate = FPS_25) -> Analysis:
    video = VideoStreamInfo(index=0, codec="h264", width=1920, height=1080, frame_rate=frame_rate)
    info = MediaInfo(path=path, container="matroska,webm", duration_ms=1_500_000, video=video)
    return Analysis(path, info=info)


@pytest.fixture(autouse=True)
def no_ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    """The sounds of these tests are not real ones: a double analyses them."""

    def analysed(path: Path) -> MediaInfo:
        return MediaInfo(path=path, duration_ms=42_000, audio=[AudioStreamInfo(index=0)])

    monkeypatch.setattr(user_templates, "probe_sound", analysed)
    monkeypatch.setattr(media_import, "probe_sound", analysed)


@pytest.fixture
def files(tmp_path: Path) -> dict[str, Path]:
    folder = tmp_path / "art"
    folder.mkdir()
    made = {
        "thumb": folder / "Vignette.png",
        "back": folder / "back.png",
        "other": folder / "other.png",
        "song": folder / "song.mp3",
    }
    for name, path in made.items():
        path.write_bytes(MP3 if name == "song" else PNG + name.encode())
    return made


@pytest.fixture
def store(tmp_path: Path) -> TemplateStore:
    return TemplateStore(tmp_path / "config")


def saved(store: TemplateStore, files: dict[str, Path], name: str = "Ma série") -> UserTemplate:
    """A template of the user made from "series", with a picture kept as a link."""
    project = build_template("series")
    project.menus[0].elements.append(ImageElement(path=files["thumb"], name="Logo"))
    return store.add(project, name, links={files["thumb"]: files["thumb"]})


class TestTemplate:
    def test_one_of_bdstyler_by_its_key(self, store: TemplateStore) -> None:
        assert quick_disc.find_template(store, "series") == get_template("series")

    def test_one_of_the_user_by_key_name_and_path(
        self, store: TemplateStore, files: dict[str, Path]
    ) -> None:
        template = saved(store, files)
        for reference in (template.key, "ma SÉRIE", str(template.path)):
            found = quick_disc.find_template(store, reference)
            assert isinstance(found, UserTemplate)
            assert (found.key, found.path) == (template.key, template.path), reference
            assert store.links_of(found) is not None, reference

    def test_a_file_outside_the_store_keeps_no_links(
        self, store: TemplateStore, files: dict[str, Path], tmp_path: Path
    ) -> None:
        template = saved(store, files)
        copy = tmp_path / template.path.name
        shutil.copyfile(template.path, copy)
        found = quick_disc.find_template(store, str(copy))
        assert isinstance(found, UserTemplate)
        assert found.key == str(copy)
        assert store.links_of(found) is None
        assert store.linked_files(found) == {}
        project = found.build()
        picture = next(e for e in project.menus[0].elements if isinstance(e, ImageElement))
        assert picture.path is not None
        assert store.is_copy(picture.path)

    @pytest.mark.parametrize("reference", ["nope", "user:nope", "Ma serie"])
    def test_an_unknown_one(self, reference: str, store: TemplateStore) -> None:
        with pytest.raises(QuickDiscError, match="introuvable"):
            quick_disc.find_template(store, reference)

    def test_a_missing_file(self, store: TemplateStore, tmp_path: Path) -> None:
        with pytest.raises(QuickDiscError, match="Fichier introuvable"):
            quick_disc.find_template(store, str(tmp_path / "none.bdtemplate"))

    def test_a_name_that_two_have(self, store: TemplateStore, files: dict[str, Path]) -> None:
        template = saved(store, files)
        shutil.copyfile(template.path, template.path.with_stem("copy"))
        with pytest.raises(QuickDiscError, match="user:copy"):
            quick_disc.find_template(store, "Ma série")


class TestMenuItems:
    def test_pictures_and_texts_are_numbered_over_the_menus(self) -> None:
        project = build_template("movie")
        texts = quick_disc.text_items(project)
        assert [item.number for item in texts] == list(range(1, len(texts) + 1))
        menus = [item.menu for item in texts]
        assert menus == sorted(menus, key=project.menus.index)
        assert quick_disc.picture_items(project) == []

    def test_a_number_names_one_and_a_text_every_one_that_has_it(self) -> None:
        project = build_template("movie")
        texts = quick_disc.text_items(project)
        backs = quick_disc.find_items(texts, "retour", lambda i: quick_disc.shown_text(i.element))
        assert len(backs) >= 1
        assert {quick_disc.shown_text(item.element) for item in backs} == {"Retour"}
        first = quick_disc.find_items(texts, "1", lambda i: "")
        assert first == texts[:1]
        assert quick_disc.find_items(texts, "99", lambda i: "") == []

    def test_what_is_listed_wins_over_the_names_of_the_elements(self) -> None:
        """A heading named after its text must not take the place of the button that shows it."""
        project = build_template("movie")
        texts = quick_disc.text_items(project)

        def shown(item: quick_disc.MenuItem) -> str:
            return quick_disc.shown_text(item.element)

        [button] = quick_disc.find_items(texts, "Chapitres", shown)
        [heading] = quick_disc.find_items(texts, "CHAPITRES", shown)
        assert isinstance(button.element, Button) and isinstance(heading.element, TextElement)
        assert heading.element.name == "CHAPITRES"
        assert quick_disc.find_items(texts, "  chapitres ", shown) == [button, heading]

    def test_the_name_of_an_element_when_nothing_shows_it(self) -> None:
        project = build_template("movie")
        project.menus[0].elements.append(TextElement(name="Hint", text="Press OK"))
        texts = quick_disc.text_items(project)
        [found] = quick_disc.find_items(texts, "hint", lambda i: quick_disc.shown_text(i.element))
        assert quick_disc.shown_text(found.element) == "Press OK"
        assert quick_disc.find_items(texts, "   ", lambda i: "") == []

    def test_digits_that_are_no_number_name_what_bears_them(self) -> None:
        project = build_template("movie")
        project.menus[0].elements.append(TextElement(name="Year", text="2025"))
        project.menus[1].name = "1999"
        texts = quick_disc.text_items(project)
        [year] = quick_disc.find_items(texts, "2025", lambda i: quick_disc.shown_text(i.element))
        assert quick_disc.shown_text(year.element) == "2025"
        assert quick_disc.find_menus(project, "1999") == [project.menus[1]]

    def test_a_superscript_is_not_a_number(self) -> None:
        project = build_template("movie")
        assert quick_disc.find_items(quick_disc.text_items(project), "²", lambda i: "") == []
        assert quick_disc.find_menus(project, "²") == []
        names = [Path("²1.mkv"), Path("10.mkv"), Path("2.mkv")]
        assert natural_order(names)[:2] == [Path("2.mkv"), Path("10.mkv")]

    def test_a_menu_by_number_or_name(self) -> None:
        project = build_template("movie")
        assert quick_disc.find_menus(project, "2") == [project.menus[1]]
        assert quick_disc.find_menus(project, project.menus[1].name.upper()) == [project.menus[1]]
        for reference in ("0", "9", "Nulle part"):
            assert quick_disc.find_menus(project, reference) == []


class TestChanges:
    def test_texts_pictures_backgrounds_and_music(self, files: dict[str, Path]) -> None:
        project = build_template("movie")
        project.menus[0].elements.append(ImageElement(path=files["thumb"], name="Logo"))
        labels = [b.label for m in project.menus for b in m.buttons()]
        quick_disc.apply_changes(
            project,
            Changes(
                texts=[("1", "Mon film"), ("Retour", "Back")],
                pictures=[("logo", files["other"])],
                backgrounds=[("2", files["other"]), ("", files["back"])],
                musics=[("1", files["song"])],
            ),
        )
        first = quick_disc.text_items(project)[0]
        assert quick_disc.shown_text(first.element) == "Mon film"
        new_labels = [b.label for m in project.menus for b in m.buttons()]
        assert new_labels == ["Back" if label == "Retour" else label for label in labels]
        picture = next(e for e in project.menus[0].elements if isinstance(e, ImageElement))
        assert picture.path == files["other"]
        backgrounds = [(m.background.kind, m.background.image_path) for m in project.menus]
        assert backgrounds[0] == (BackgroundKind.IMAGE, files["back"])
        assert backgrounds[1] == (BackgroundKind.IMAGE, files["other"])  # the menu named wins
        music = project.menus[0].music
        assert music is not None
        assert (music.path, music.duration_ms) == (files["song"], 42_000)
        assert project.menus[1].music is None

    def test_the_length_of_a_menu_that_moves_and_the_fades_of_its_music(
        self, files: dict[str, Path]
    ) -> None:
        project = build_template("movie")
        main, chapters = project.menus
        quick_disc.apply_changes(
            project,
            Changes(
                musics=[("1", files["song"])],  # what makes a menu move
                lengths=[("", 45_000)],  # every menu that moves
                fades_in=[("", 1_000)],  # every menu with music
                fades_out=[("1", 2_500), ("", 4_000)],  # the menu named wins
            ),
        )
        assert (main.clip_duration_ms, chapters.clip_duration_ms) == (45_000, None)
        assert main.music is not None
        assert (main.music.fade_in_ms, main.music.fade_out_ms) == (1_000, 2_500)
        assert chapters.music is None
        quick_disc.apply_changes(project, Changes(lengths=[(main.name, 0)]))  # automatic
        assert main.clip_duration_ms is None

    def test_a_music_replaced_keeps_the_fades_of_the_menu(
        self, files: dict[str, Path], tmp_path: Path
    ) -> None:
        other = tmp_path / "art" / "other.mp3"
        other.write_bytes(MP3)
        project = build_template("movie")
        main, chapters = project.menus
        main.music = MenuMusic(path=files["song"], fade_in_ms=1_500, fade_out_ms=2_000)
        quick_disc.apply_changes(project, Changes(musics=[("", other)]))  # every menu
        assert main.music is not None and chapters.music is not None
        assert (main.music.path, chapters.music.path) == (other, other)
        assert (main.music.fade_in_ms, main.music.fade_out_ms) == (1_500, 2_000)
        assert (chapters.music.fade_in_ms, chapters.music.fade_out_ms) == (0, 0)

    @pytest.mark.parametrize(
        ("musics", "changes", "message"),
        [
            ((), {"lengths": [("", 45_000)]}, "aucun menu ne s'anime"),
            ((), {"fades_in": [("", 1_000)]}, "aucun menu n'a de musique : --fade-in"),
            ((), {"fades_out": [("1", 1_000)]}, "« Menu principal » n'a pas de musique"),
            (("1",), {"lengths": [("2", 45_000)]}, "« Chapitres » ne s'anime pas"),
            (("1",), {"lengths": [("9", 45_000)]}, "aucun menu « 9 »"),
            (("1",), {"lengths": [("", 0), ("", 9_000)]}, "--menu-length est donné deux fois"),
            (
                ("1",),
                {"fades_in": [("1", 0), ("menu principal", 2_000)]},
                "--fade-in est donné deux fois pour le menu « Menu principal »",
            ),
        ],
    )
    def test_a_length_or_a_fade_that_cannot_be_given(
        self,
        musics: tuple[str, ...],
        changes: dict[str, list[tuple[str, int]]],
        message: str,
        files: dict[str, Path],
    ) -> None:
        given = [(menu, files["song"]) for menu in musics]
        with pytest.raises(QuickDiscError, match=message):
            quick_disc.apply_changes(build_template("movie"), Changes(musics=given, **changes))

    def test_videos_behind_the_menus(
        self, files: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        video = tmp_path / "art" / "loop.mp4"
        video.write_bytes(b"x")
        monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 7.5))
        project = build_template("movie")
        main, chapters = project.menus
        quick_disc.apply_changes(
            project,
            Changes(
                videos=[("", video)],
                backgrounds=[("2", files["other"])],  # the menu named wins
                lengths=[("1", 45_000)],  # a video makes a menu move
            ),
        )
        background = main.background
        assert (background.kind, background.video_path, background.video_duration_ms) == (
            BackgroundKind.VIDEO,
            video,
            7_500,
        )
        assert main.clip_duration_ms == 45_000
        assert (chapters.background.kind, chapters.background.image_path) == (
            BackgroundKind.IMAGE,
            files["other"],
        )

    @pytest.mark.parametrize(
        ("videos", "backgrounds", "message"),
        [
            (
                [""],
                [""],
                "une image et une vidéo sont données pour le fond de tous les menus",
            ),
            (["1"], ["1"], "pour le fond du menu « Menu principal »"),
            (["9"], [], "aucun menu « 9 »"),
        ],
    )
    def test_a_video_that_cannot_be_put_behind_a_menu(
        self,
        videos: list[str],
        backgrounds: list[str],
        message: str,
        files: dict[str, Path],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 7.5))
        changes = Changes(
            videos=[(menu, files["song"]) for menu in videos],
            backgrounds=[(menu, files["back"]) for menu in backgrounds],
        )
        with pytest.raises(QuickDiscError, match=message):
            quick_disc.apply_changes(build_template("movie"), changes)

    def test_an_unreadable_or_absent_video_is_refused(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        video = tmp_path / "notes.txt"
        with pytest.raises(QuickDiscError, match="Fichier introuvable"):
            quick_disc.apply_changes(build_template("movie"), Changes(videos=[("", video)]))
        video.write_text("x", encoding="utf-8")

        def refused(path: Path) -> MenuVideo:
            raise ProbeError("« notes.txt » ne contient aucune image vidéo.")

        monkeypatch.setattr(media_import, "probe_menu_video", refused)
        with pytest.raises(QuickDiscError, match="aucune image vidéo"):
            quick_disc.apply_changes(build_template("movie"), Changes(videos=[("", video)]))

    def test_a_picture_by_the_name_of_the_file_that_its_copy_stands_for(
        self, files: dict[str, Path], tmp_path: Path
    ) -> None:
        copy = tmp_path / "image1.png"
        project = build_template("movie")
        project.menus[0].elements.append(ImageElement(path=copy))
        quick_disc.apply_changes(
            project,
            Changes(pictures=[("vignette.png", files["other"])]),
            linked={copy: files["thumb"]},
        )
        picture = next(e for e in project.menus[0].elements if isinstance(e, ImageElement))
        assert picture.path == files["other"]

    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            (Changes(texts=[("Nulle part", "x")]), "ne désigne rien"),
            (Changes(texts=[("1", "x"), ("1", "y")]), "remplacé deux fois"),
            (Changes(pictures=[("1", Path("x.png"))]), "ne désigne rien"),
            (Changes(backgrounds=[("9", Path("x.png"))]), "aucun menu"),
            (Changes(backgrounds=[("", Path("missing.png"))]), "Fichier introuvable"),
            (Changes(musics=[("", Path("missing.mp3"))]), "Fichier introuvable"),
        ],
    )
    def test_what_cannot_be_done(self, changes: Changes, message: str) -> None:
        with pytest.raises(QuickDiscError, match=message):
            quick_disc.apply_changes(build_template("movie"), changes)

    def test_each_text_and_picture_changed_is_told(self, files: dict[str, Path]) -> None:
        project = build_template("movie")
        project.menus[0].elements.append(ImageElement(path=files["thumb"], name="Logo"))
        changed = quick_disc.apply_changes(
            project,
            Changes(texts=[("Retour", "Back")], pictures=[("Logo", files["other"])]),
        )
        assert [reference for reference, _ in changed] == ["Retour", "Logo"]
        elements = {e.id: e for menu in project.menus for e in menu.elements}
        assert [quick_disc.shown_text(elements[i]) for i in changed[0][1]] == ["Back"]
        assert [elements[i].name for i in changed[1][1]] == ["Logo"]

    @pytest.mark.parametrize("kind", ["backgrounds", "musics"])
    def test_a_menu_given_two_files(self, kind: str, files: dict[str, Path]) -> None:
        project = build_template("movie")
        main = project.menus[0].name
        first, second = files["back"], files["other"]
        if kind == "musics":
            first = second = files["song"]
        for changes, message in (
            ([("1", first), (main.upper(), second)], f"pour le menu « {main} »"),
            ([("", first), ("", second)], "pour tous les menus"),
        ):
            with pytest.raises(QuickDiscError, match=message):
                quick_disc.apply_changes(project, Changes(**{kind: changes}))

    @pytest.mark.parametrize("kind", ["backgrounds", "musics"])
    def test_a_template_without_menus_takes_no_file(
        self, kind: str, files: dict[str, Path]
    ) -> None:
        project = build_template("movie")
        project.menus.clear()
        changes = Changes(**{kind: [("", files["back" if kind == "backgrounds" else "song"])]})
        with pytest.raises(QuickDiscError, match="le modèle n'a aucun menu"):
            quick_disc.apply_changes(project, changes)

    def test_a_file_that_every_menu_replaces_is_checked_too(
        self, files: dict[str, Path], tmp_path: Path
    ) -> None:
        missing = tmp_path / "typo.png"
        changes = Changes(backgrounds=[("", missing), ("1", files["back"]), ("2", files["other"])])
        with pytest.raises(QuickDiscError, match=r"Fichier introuvable : .*typo\.png"):
            quick_disc.apply_changes(build_template("movie"), changes)

    def test_a_picture_that_cannot_be_read(self, files: dict[str, Path]) -> None:
        changes = Changes(backgrounds=[("", files["back"])])
        with pytest.raises(QuickDiscError, match="Image illisible"):
            quick_disc.apply_changes(build_template("movie"), changes, readable=lambda _: False)

    @pytest.mark.parametrize(
        ("error", "message"),
        [
            (ProbeError("« song.mp3 » ne contient aucune piste audio."), "aucune piste audio"),
            (None, "aucune piste audio"),
        ],
    )
    def test_a_music_without_sound(
        self,
        error: Exception | None,
        message: str,
        files: dict[str, Path],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def probe(path: Path) -> MediaInfo:
            if error is not None:
                raise error
            return MediaInfo(path=path)

        monkeypatch.setattr(media_import, "probe_sound", probe)
        with pytest.raises(QuickDiscError, match=message):
            quick_disc.apply_changes(build_template("movie"), Changes(musics=[("", files["song"])]))

    def test_without_ffprobe_a_music_is_taken(
        self, files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def probe(path: Path) -> MediaInfo:
            raise BackendUnavailableError("pas de ffprobe")

        monkeypatch.setattr(media_import, "probe_sound", probe)
        project = build_template("movie")
        quick_disc.apply_changes(project, Changes(musics=[("1", files["song"])]))
        music = project.menus[0].music
        assert music is not None
        assert (music.path, music.duration_ms) == (files["song"], None)


@pytest.mark.skipif(sys.platform == "win32", reason='Windows reads ".." as text')
def test_a_dot_dot_after_a_link_leads_where_the_system_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "there" / "sub").mkdir(parents=True)
    (tmp_path / "here").mkdir()
    (tmp_path / "here" / "link").symlink_to(tmp_path / "there" / "sub")
    monkeypatch.chdir(tmp_path / "here")
    assert quick_disc.absolute("link/../p.bdstyler") == tmp_path / "there" / "p.bdstyler"
    assert quick_disc.absolute("p.bdstyler") == tmp_path / "here" / "p.bdstyler"
    (tmp_path / "there" / "media").symlink_to(tmp_path / "disk")  # after the "..": kept
    made = quick_disc.absolute("link/../media/a.mkv")
    assert made == tmp_path / "there" / "media" / "a.mkv"


class TestVideos:
    def test_the_slots_are_filled_in_order_and_those_left_are_removed(self, tmp_path: Path) -> None:
        project = build_template("series")
        videos = [tmp_path / "a.mkv", tmp_path / "b.mkv"]
        titles = quick_disc.fill_slots(project, [analysis(v, FPS_23_976) for v in videos])
        assert [title.source_path for title in titles] == videos
        assert project.titles == titles
        assert empty_slots(project) == []
        labels = [b.label for m in project.menus for b in m.buttons()]
        assert labels == ["Tout lire", "Épisode 1", "Épisode 2"]
        assert project.disc.frame_rate == FPS_23_976

    def test_the_disc_takes_the_rate_of_its_format(self, tmp_path: Path) -> None:
        project = get_template("series").build(video_format=VideoFormat.HD_720)
        quick_disc.fill_slots(project, [analysis(tmp_path / "a.mkv", FPS_25)])
        assert project.disc.frame_rate.numerator == 50

    @pytest.mark.parametrize("count", [0, 7])
    def test_no_video_or_too_many(self, count: int, tmp_path: Path) -> None:
        analyses = [analysis(tmp_path / f"{n}.mkv") for n in range(count)]
        with pytest.raises(ValueError, match="6 videos at most"):
            quick_disc.fill_slots(build_template("series"), analyses)

    def test_subtitle_files(self, tmp_path: Path) -> None:
        project = build_template("movie")
        title = quick_disc.fill_slots(project, [analysis(tmp_path / "film.mkv")])[0]
        subtitles = tmp_path / "film.fr.srt"
        subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
        quick_disc.add_subtitles(title, [subtitles, subtitles])
        assert [(t.path, t.language) for t in title.subtitle_tracks] == [(subtitles, "fre")]

    @pytest.mark.parametrize(
        ("name", "content", "message"),
        [
            ("none.srt", None, "Fichier introuvable"),
            ("words.srt", "Bonjour", "aucun sous-titre SRT"),
            ("notes.txt", "Bonjour", "n'est pas un fichier de sous-titres"),
        ],
    )
    def test_a_file_that_holds_no_subtitle(
        self, name: str, content: str | None, message: str, tmp_path: Path
    ) -> None:
        project = build_template("movie")
        title = quick_disc.fill_slots(project, [analysis(tmp_path / "film.mkv")])[0]
        path = tmp_path / name
        if content is not None:
            path.write_text(content, encoding="utf-8")
        with pytest.raises(QuickDiscError, match=message):
            quick_disc.add_subtitles(title, [path])
        assert title.subtitle_tracks == []


def test_a_quick_disc_keeps_its_pop_ups_and_card_pictures_up_to_date(tmp_path: Path) -> None:
    project = build_template("movie")
    found = analysis(tmp_path / "film.mkv")
    assert found.info is not None
    found.info.audio = [
        AudioStreamInfo(index=1, codec="ac3", channels=6, language="fre"),
        AudioStreamInfo(index=2, codec="ac3", channels=2, language="eng"),
    ]
    [film] = quick_disc.fill_slots(project, [found])
    assert film.popup is not None and film.id in standard_titles(project)
    captions = [each.text for each in film.popup.elements if isinstance(each, TextElement)]
    assert captions == ["Son", "Chapitres"]  # the tracks and the chapters of the video
    times = [
        button.thumbnail_time_ms
        for menu in project.menus
        for button in menu.buttons()
        if button.thumbnail_title_id == film.id
    ]
    assert times and all(times)  # no card shows the black of the first picture


def test_removing_the_empty_slots_makes_the_pop_ups_again() -> None:
    project = build_template("series")
    first, second = project.titles[:2]
    for title in (first, second):
        title.source_path = Path(f"{title.name}.mkv")
    quick_disc.remove_empty_slots(project)
    assert first.popup is not None
    others = [
        button.label
        for button in first.popup.buttons()
        if button.actions and button.actions[0].title_id not in (None, first.id)
    ]
    assert others == [second.name]
    assert set(standard_titles(project)) == {first.id, second.id}


def test_removing_the_empty_slots_keeps_the_buttons_that_choose_a_track() -> None:
    project = build_template("double-feature")
    first = project.titles[0]
    first.source_path = Path("first.mkv")
    main, _chapters, other = project.menus
    track = Action(kind=ActionKind.SET_AUDIO, stream_number=1)
    page = Action(kind=ActionKind.JUMP_MENU, menu_id=other.id)
    button = next(b for b in main.buttons() if page in b.actions)
    button.actions = [track, page]
    quick_disc.remove_empty_slots(project)
    assert other not in project.menus
    assert button in main.buttons()
    assert button.actions == [track, Action(kind=ActionKind.JUMP_MENU)]


@pytest.mark.parametrize("key", [each.key for each in templates() if each.key != BLANK])
def test_any_number_of_videos_leaves_no_menu_without_one(key: str) -> None:
    """The pages and the chapter menus that would only lead elsewhere go, with the buttons that
    showed them; the disc is accepted."""
    for count in range(1, len(build_template(key).titles) + 1):
        project = build_template(key)
        quick_disc.fill_slots(project, [analysis(Path(f"v{n}.mkv")) for n in range(count)])
        main = project.main_menu()
        for menu in project.menus:
            if menu is not main and menu.buttons():
                assert any(
                    action.kind is not ActionKind.JUMP_MENU
                    for button in menu.buttons()
                    for action in button.actions
                ), (count, menu.name)
        shown = {menu.id for menu in project.menus}
        for menu in project.every_menu():
            for button in menu.buttons():
                for action in button.actions:
                    assert action.menu_id is None or action.menu_id in shown, (count, button.label)
        compile_project(project)


class TestTexts:
    def test_the_texts_of_the_menus_and_of_their_buttons(self) -> None:
        project = build_template("series")
        texts = quick_disc.menu_texts(project)
        assert {t["kind"] for t in texts} == {"text", "button"}
        quick_disc.set_texts(project, {texts[0]["id"]: "Saison 2", "unknown": "x"})
        element = quick_disc.text_items(project)[0].element
        assert isinstance(element, TextElement)
        assert element.text == "Saison 2"
