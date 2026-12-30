"""``bdstyler-cli templates`` and ``new``: the templates and what they can change, and a project
made from one of them and videos.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QColor, QImage

from bdstyler import cli
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import chapter_files, media_import, user_templates
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.project_io import load_project
from bdstyler.core.slots import empty_slots
from bdstyler.core.standard_popup import standard_titles
from bdstyler.core.templates import build_template, templates
from bdstyler.core.user_templates import TemplateStore, UserTemplate
from bdstyler.encoders.ffprobe import MenuVideo, PictureDelay, ProbeError
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Action,
    ActionKind,
    AudioStreamInfo,
    BackgroundKind,
    Button,
    Chapter,
    DiscType,
    ImageElement,
    MediaInfo,
    Menu,
    MenuMusic,
    Project,
    Rect,
    SourceChapter,
    SubtitleColor,
    SubtitleSize,
    TextElement,
    Title,
    VideoFormat,
    VideoQuality,
    VideoStreamInfo,
    pages_of,
)

Run = Callable[..., int]

#: What a template takes for an MP3, and ffprobe (a double here) for a sound.
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x08" + b"\x00" * 8 + b"\xff\xfb\x90\x64" + b"\x00" * 60

#: The templates of BDStyler that have slots, with their numbers of slots.
BUILT_IN = [(t.key, len(empty_slots(t.build()))) for t in templates() if empty_slots(t.build())]


@pytest.fixture(autouse=True)
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The folder of the settings and of the templates of the user."""
    folder = tmp_path / "config"
    monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(folder))
    return folder


@pytest.fixture(autouse=True)
def tools_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """``new`` and ``validate`` say when ffmpeg is missing: not every machine that runs the tests
    has it, and these tests are about the project that is made."""
    monkeypatch.setattr(BdmvkitWriter, "missing_requirements", lambda writer: [])


@pytest.fixture(autouse=True)
def fake_media(monkeypatch: pytest.MonkeyPatch) -> None:
    """Files that are not real videos or sounds, analyzed by doubles: a picture is what a real
    ffprobe says of one, "broken" cannot be read, a sound has no video.
    """

    def video(path: Path) -> MediaInfo:
        if path.stem.startswith("broken"):
            raise ProbeError(f"« {path.name} » : illisible")
        if path.stem == "piped":  # a Matroska written to a pipe: no duration either
            picture = VideoStreamInfo(
                index=0, codec="h264", width=320, height=180, frame_rate=FPS_23_976
            )
            return MediaInfo(path=path, container="matroska,webm", video=picture)
        if path.suffix == ".h264":  # a video stream alone: ffprobe tells no duration for it
            picture = VideoStreamInfo(
                index=0, codec="h264", width=320, height=180, frame_rate=FPS_23_976
            )
            return MediaInfo(path=path, container="h264", video=picture)
        if path.suffix in (".gif", ".avif"):  # a picture of one frame, or that lasts no time
            container = "gif" if path.suffix == ".gif" else "mov,mp4,m4a,3gp,3g2,mj2"
            picture = VideoStreamInfo(
                index=0, codec="av1", width=64, height=36, frame_rate=FPS_23_976
            )
            return MediaInfo(
                path=path,
                container=container,
                duration_ms=100 if path.suffix == ".gif" else 0,
                video=picture,
            )
        if path.suffix == ".png":
            return MediaInfo(
                path=path,
                container="png_pipe",
                video=VideoStreamInfo(
                    index=0, codec="png", width=64, height=36, frame_rate=FPS_23_976
                ),
            )
        picture = VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, frame_rate=FPS_23_976
        )
        return MediaInfo(
            path=path,
            container="matroska,webm",
            duration_ms=1_500_000,
            chapters=[SourceChapter(time_ms=0), SourceChapter(time_ms=600_000)]
            if path.stem == "chaptered"
            else [],
            video=None if path.suffix == ".mp3" else picture,
            audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, language="fre")],
        )

    def sound(path: Path) -> MediaInfo:
        return MediaInfo(path=path, duration_ms=42_000, audio=[AudioStreamInfo(index=0)])

    monkeypatch.setattr(media_import, "probe_media", video)
    monkeypatch.setattr(media_import, "probe_sound", sound)
    monkeypatch.setattr(user_templates, "probe_sound", sound)
    # where the picture starts, which ``--chapters`` asks again: with the file
    monkeypatch.setattr(chapter_files, "probe_delay", lambda video: PictureDelay())


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current folder, with videos, pictures, a music and subtitles."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    for name in ("Episode 10.mkv", "Episode 2.mkv", "Episode 1.mkv"):
        (work / name).write_bytes(b"x")
    (work / "song.mp3").write_bytes(MP3)
    for name, color in (("thumb.png", "#ff0000"), ("back.png", "#00ff00")):
        picture = QImage(64, 36, QImage.Format.Format_RGB32)
        picture.fill(QColor(color))
        assert picture.save(str(work / name))
    (work / "sub.fr.srt").write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8"
    )
    return work


@pytest.fixture
def store(config: Path) -> TemplateStore:
    return TemplateStore(config)


@pytest.fixture
def linked(store: TemplateStore, folder: Path) -> UserTemplate:
    """A template of the user: "series" with a picture and a music kept as links."""
    project = build_template("series")
    project.menus[0].elements.append(ImageElement(path=folder / "thumb.png", name="Vignette"))
    project.menus[0].music = MenuMusic(path=folder / "song.mp3", duration_ms=10_000)
    links = {folder / name: folder / name for name in ("thumb.png", "song.mp3")}
    return store.add(project, "Ma série", "Mes épisodes", links=links)


def output(capsys: pytest.CaptureFixture[str]) -> Any:
    return json.loads(capsys.readouterr().out)


def new(run_cli: Run, *args: str | Path, language: str = "fr") -> int:
    return run_cli("new", *args, language=language)


def project_at(folder: Path, name: str = "disc.bdstyler") -> Project:
    return load_project(folder / name)


def videos_of(project: Project) -> list[str]:
    return [title.source_path.name for title in project.titles if title.source_path]


class TestTemplates:
    def test_those_that_take_videos_are_listed(
        self, run_cli: Run, linked: UserTemplate, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("templates") == cli.SUCCESS
        out = capsys.readouterr().out
        assert "series  « Série » : 6 vidéos" in out
        assert "Variantes : teal, amber, violet" in out
        assert "user:Ma série  « Ma série » : 6 vidéos" in out
        assert "Fichiers liés : 2" in out
        assert "blank" not in out

    def test_as_json(
        self, run_cli: Run, linked: UserTemplate, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("templates", "--json") == cli.SUCCESS
        listed = {entry["key"]: entry for entry in output(capsys)}
        assert set(listed) == {key for key, _ in BUILT_IN} | {linked.key}
        assert listed["series"] == {
            "key": "series",
            "name": "Série",
            "description": listed["series"]["description"],
            "user": False,
            "slots": 6,
            "video_format": "1080",
            "variants": ["teal", "amber", "violet"],
            "links": 0,
        }
        assert (listed[linked.key]["user"], listed[linked.key]["links"]) == (True, 2)

    def test_the_menus_of_one(
        self,
        run_cli: Run,
        linked: UserTemplate,
        folder: Path,
        config: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("templates", "Ma série") == cli.SUCCESS
        out = capsys.readouterr().out.splitlines()
        assert out[0] == "user:Ma série  « Ma série » : 6 vidéos"
        assert out[1:3] == ["Format vidéo : 1080 (1920 × 1080)", "Menu 1 « Menu principal »"]
        assert f"    musique : song.mp3 (lié à {folder / 'song.mp3'})" in out
        assert f"    image 1 « Vignette » : thumb.png (lié à {folder / 'thumb.png'})" in out
        assert "    texte 1 : « Saison 1 »" in out
        assert "    texte 4 (bouton) : « Épisode 1 »" in out
        assert not (config / "template-files").exists()  # nothing is copied to look at it

    def test_the_menus_of_one_as_json(
        self, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("templates", "movie", "--json") == cli.SUCCESS
        described = output(capsys)
        assert [menu["number"] for menu in described["menus"]] == [1, 2]
        texts = [text for menu in described["menus"] for text in menu["texts"]]
        assert [text["number"] for text in texts] == list(range(1, len(texts) + 1))
        assert described["menus"][0]["music"] is None

    def test_links_out_of_date_are_said(
        self,
        run_cli: Run,
        linked: UserTemplate,
        config: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        sidecar = config / "template-links" / f"{linked.path.stem}.json"
        data = json.loads(sidecar.read_text(encoding="utf-8"))
        data["template_sha256"] = "0" * 64
        sidecar.write_text(json.dumps(data), encoding="utf-8")
        assert run_cli("templates", linked.key) == cli.SUCCESS
        # "new" stops on such links: the line says what it takes to take the copies
        assert (
            "Les liens du modèle ne sont plus à jour : « new » ne prend ses copies qu'avec "
            "--use-copies." in capsys.readouterr().out
        )

    def test_an_unknown_template(self, run_cli: Run, capsys: pytest.CaptureFixture[str]) -> None:
        assert run_cli("templates", "nope") == cli.UNUSABLE
        assert capsys.readouterr().err == (
            "bdstyler-cli: modèle « nope » introuvable : la commande templates les nomme\n"
        )

    def test_in_another_language(self, run_cli: Run, capsys: pytest.CaptureFixture[str]) -> None:
        assert run_cli("templates", "series", "--language", "en") == cli.SUCCESS
        out = capsys.readouterr().out
        assert "“Series”" in out
        assert "“Episode 1”" in out

    def test_an_unknown_language(self, run_cli: Run, capsys: pytest.CaptureFixture[str]) -> None:
        assert run_cli("templates", "--language", "nl") == cli.UNUSABLE
        assert "langue « nl » inconnue : de, en, es, fr, it" in capsys.readouterr().err


class TestNew:
    @pytest.mark.parametrize(("key", "slots"), BUILT_IN)
    @pytest.mark.parametrize("full", [False, True], ids=["one video", "full"])
    def test_every_template_of_bdstyler_makes_a_project_that_can_be_compiled(
        self,
        run_cli: Run,
        folder: Path,
        key: str,
        slots: int,
        full: bool,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        videos = [f"v{number}.mkv" for number in range(slots if full else 1)]
        for video in videos:
            (folder / video).write_bytes(b"x")
        assert new(run_cli, "disc.bdstyler", *videos, "--template", key) == cli.SUCCESS
        project = project_at(folder)
        assert videos_of(project) == videos
        assert empty_slots(project) == []
        capsys.readouterr()
        assert run_cli("validate", "disc.bdstyler") == cli.SUCCESS, capsys.readouterr().out

    def test_the_videos_take_the_names_of_a_list(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "noms.txt").write_text("Le pilote\nLa suite\n", encoding="utf-8")
        videos = ["Episode 2.mkv", "Episode 1.mkv"]  # placed in the order of their names
        assert (
            new(run_cli, "disc.bdstyler", *videos, "--template", "series", "--names", "noms.txt")
            == cli.SUCCESS
        )
        project = project_at(folder)
        assert [title.name for title in project.titles] == ["Le pilote", "La suite"]
        assert videos_of(project) == ["Episode 1.mkv", "Episode 2.mkv"]
        labels = [button.label for button in project.menus[0].buttons()]
        assert "Le pilote" in labels and "La suite" in labels

    def test_a_text_typed_is_kept_whatever_the_list_says(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "noms.txt").write_text("Le pilote\n", encoding="utf-8")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        args += ["--text", "Épisode 1=Épisode 1", "--names", "noms.txt"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder)
        assert project.titles[0].name == "Le pilote"
        labels = [button.label for button in project.menus[0].buttons()]
        assert "Épisode 1" in labels and "Le pilote" not in labels

    def test_more_names_than_the_template_has_videos(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "noms.txt").write_text("Un\nDeux\n", encoding="utf-8")
        assert (
            new(
                run_cli,
                "disc.bdstyler",
                "Episode 1.mkv",
                "--template",
                "movie",
                "--names",
                "noms.txt",
            )
            == cli.SUCCESS
        )
        assert project_at(folder).titles[0].name == "Un"
        assert "plus de noms" in capsys.readouterr().out

    def test_a_list_of_names_that_cannot_be_read(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert (
            new(
                run_cli,
                "disc.bdstyler",
                "Episode 1.mkv",
                "--template",
                "movie",
                "--names",
                "non.txt",
            )
            == cli.UNUSABLE
        )
        assert "non.txt" in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    def test_the_videos_go_in_the_order_of_their_names(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        videos = ["Episode 10.mkv", "Episode 2.mkv", "Episode 1.mkv"]
        assert new(run_cli, "disc.bdstyler", *videos, "--template", "series") == cli.SUCCESS
        ordered = ["Episode 1.mkv", "Episode 2.mkv", "Episode 10.mkv"]
        assert videos_of(project_at(folder)) == ordered
        out = capsys.readouterr().out
        assert "« Épisode 3 » : Episode 10.mkv\n" in out
        assert "Les vidéos sont placées dans l'ordre de leurs noms" in out
        assert "3 emplacements non remplis retirés, avec les boutons qui y menaient." in out
        assert "Cadence du disque : 23.976" in out
        assert f"Projet enregistré : {folder / 'disc.bdstyler'}" in out

    def test_or_in_that_of_the_command_line(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        videos = ["Episode 10.mkv", "Episode 2.mkv"]
        args = ["disc.bdstyler", *videos, "--template", "series", "--keep-order"]
        assert new(run_cli, *args) == cli.SUCCESS
        assert videos_of(project_at(folder)) == videos
        assert "dans l'ordre de leurs noms" not in capsys.readouterr().out

    def test_the_result_as_json(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 2.mkv", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args, "--json", "--name", "Saison 2") == cli.SUCCESS
        read = capsys.readouterr()
        assert "Analyse de Episode 1.mkv" in read.err
        assert json.loads(read.out) == {
            "project": str(folder / "disc.bdstyler"),
            "template": {"key": "series", "name": "Série"},
            "name": "Saison 2",
            "titles": [
                {"name": "Épisode 1", "video": str(folder / "Episode 1.mkv")},
                {"name": "Épisode 2", "video": str(folder / "Episode 2.mkv")},
            ],
            "removed_slots": 4,
            "removed_chapter_buttons": 0,
            "frame_rate": "23.976",
            "warnings": [],
            "errors": [],
        }

    def test_the_settings_of_the_disc(self, run_cli: Run, folder: Path) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series", "--variant", "2"]
        args += ["--name", "Été à la mer !", "--disc", "bd50", "--quality", "fit"]
        args += ["--video-format", "720p", "--frame-rate", "50"]
        args += ["--subtitle-size", "large", "--subtitle-color", "yellow"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder)
        assert (project.name, project.disc.volume_label) == ("Été à la mer !", "ETE_A_LA_MER")
        disc = project.disc
        assert (disc.disc_type, disc.video_quality) == (DiscType.BD50, VideoQuality.FIT)
        assert (disc.video_format, disc.frame_rate.label) == (VideoFormat.HD_720, "50")
        assert (disc.subtitle_size, disc.subtitle_color) == (
            SubtitleSize.LARGE,
            SubtitleColor.YELLOW,
        )
        amber = build_template("series", "amber", VideoFormat.HD_720)
        assert project.menus[0].background.color == amber.menus[0].background.color

    def test_without_a_name_that_of_the_file(self, run_cli: Run, folder: Path) -> None:
        args = ["Mon disque.bdstyler", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder, "Mon disque.bdstyler")
        assert (project.name, project.disc.volume_label) == ("Mon disque", "MON_DISQUE")

    def test_texts_pictures_music_and_subtitles(self, run_cli: Run, folder: Path) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "Episode 2.mkv", "--template", "series"]
        args += ["--text", "Saison 1=Saison 2", "--text", "2=E=mc²", "--text", "tout lire=Tout"]
        args += ["--background", "back.png", "--music", "Menu principal=song.mp3"]
        args += ["--subtitles", "Episode 2.mkv=sub.fr.srt"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder)
        menu = project.menus[0]
        texts = [e.text for e in menu.elements if isinstance(e, TextElement)]
        assert texts == ["Saison 2", "E=mc²"]
        assert [b.label for b in menu.buttons()] == ["Tout", "Épisode 1", "Épisode 2"]
        assert menu.background.kind is BackgroundKind.IMAGE
        assert menu.background.image_path == folder / "back.png"
        assert menu.music is not None
        assert (menu.music.path, menu.music.duration_ms) == (folder / "song.mp3", 42_000)
        assert [len(title.subtitle_tracks) for title in project.titles] == [0, 1]
        assert project.titles[1].subtitle_tracks[0].path == folder / "sub.fr.srt"

    def test_the_length_and_the_fades_of_a_menu_with_music(
        self, run_cli: Run, folder: Path
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "movie", "--music", "1=song.mp3"]
        args += ["--menu-length", "90", "--fade-in", "1,5", "--fade-out", "Menu principal=3"]
        assert new(run_cli, *args) == cli.SUCCESS
        main, chapters = project_at(folder).menus
        assert (main.clip_duration_ms, chapters.clip_duration_ms) == (90_000, None)
        assert main.music is not None
        assert (main.music.fade_in_ms, main.music.fade_out_ms) == (1_500, 3_000)

    def test_a_video_behind_a_menu(
        self, run_cli: Run, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (folder / "loop.mp4").write_bytes(b"x")
        monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 7.5))
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "movie"]
        args += ["--video-background", "1=loop.mp4", "--background", "2=back.png"]
        args += ["--menu-length", "1=45"]
        assert new(run_cli, *args) == cli.SUCCESS
        main, chapters = project_at(folder).menus
        background = main.background
        assert (background.kind, background.video_path, background.video_duration_ms) == (
            BackgroundKind.VIDEO,
            folder / "loop.mp4",
            7_500,
        )
        assert main.clip_duration_ms == 45_000
        assert chapters.background.image_path == folder / "back.png"

    @pytest.mark.parametrize(
        ("options", "message"),
        [
            (
                ["--video-background", "loop.mp4", "--background", "back.png"],
                "une image et une vidéo sont données pour le fond de tous les menus",
            ),
            (["--video-background", "missing.mp4"], "Fichier introuvable"),
            (["--video-background", "Nulle part=loop.mp4"], "aucun menu « Nulle part »"),
        ],
    )
    def test_a_video_that_cannot_be_put_behind_a_menu_writes_nothing(
        self,
        run_cli: Run,
        folder: Path,
        options: list[str],
        message: str,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (folder / "loop.mp4").write_bytes(b"x")
        monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 7.5))
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "movie", *options]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert message in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    def test_the_pop_up_menu_offers_the_subtitle_file(self, run_cli: Run, folder: Path) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        args += ["--subtitles", "Episode 1.mkv=sub.fr.srt"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder)
        (title,) = project.titles
        assert title.popup is not None and title.id in standard_titles(project)
        captions = [each.text for each in title.popup.elements if isinstance(each, TextElement)]
        assert "Sous-titres" in captions

    def test_subtitles_of_videos_of_the_same_name(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "other").mkdir()
        shutil.copyfile(folder / "Episode 1.mkv", folder / "other" / "Episode 1.mkv")
        videos = ["Episode 1.mkv", "other/Episode 1.mkv"]
        args = ["disc.bdstyler", *videos, "--template", "series", "--subtitles"]
        assert new(run_cli, *args, "Episode 1.mkv=sub.fr.srt") == cli.SUCCESS
        assert [len(t.subtitle_tracks) for t in project_at(folder).titles] == [1, 0]
        args = ["two.bdstyler", *videos, "--template", "series", "--subtitles"]
        assert new(run_cli, *args, "./other/Episode 1.mkv=sub.fr.srt") == cli.SUCCESS
        assert [len(t.subtitle_tracks) for t in project_at(folder, "two.bdstyler").titles] == [
            0,
            1,
        ]
        capsys.readouterr()
        args = ["three.bdstyler", "Episode 1.mkv", "other/Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args, "--subtitles", "Episode 2.mkv=sub.fr.srt") == cli.UNUSABLE
        assert "--subtitles attend" in capsys.readouterr().err

    def test_the_chapters_of_a_file_take_the_place_of_those_of_the_video(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "frames.txt").write_text("0\n240 Suite\n999999\n", encoding="utf-8")
        args = ["disc.bdstyler", "Episode 1.mkv", "Episode 2.mkv", "--template", "series"]
        assert new(run_cli, *args, "--chapters", "Episode 2.mkv=frames.txt") == cli.SUCCESS
        chapters = [[(c.time_ms, c.name) for c in t.chapters] for t in project_at(folder).titles]
        assert chapters == [[], [(0, "Chapitre 1"), (10_010, "Suite")]]
        out = capsys.readouterr().out
        assert "Episode 2.mkv : 2 chapitres importés du fichier" in out
        assert "laissé de côté" in out

    def test_what_a_file_of_chapters_leaves_out_is_said_in_the_language_asked(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "frames.txt").write_text("0\n999999\n", encoding="utf-8")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series", "--language", "en"]
        assert new(run_cli, *args, "--chapters", "Episode 1.mkv=frames.txt") == cli.SUCCESS
        # no space before the colon, as the French has one
        assert "Episode 1.mkv: 1 chapter imported from the file" in capsys.readouterr().out

    @pytest.mark.parametrize(
        ("content", "values", "message"),
        [
            ("0\n00:05:00.000\n", ["Episode 1.mkv=bad.txt"], "ligne 2"),
            ("0:00\n", ["Episode 3.mkv=bad.txt"], "--chapters attend"),
            ("0:00\n", ["Episode 1.mkv=bad.txt"] * 2, "un seul fichier par vidéo"),
            ("9:00:00\n", ["Episode 1.mkv=bad.txt"], "avant la fin de la vidéo"),
        ],
    )
    def test_a_file_of_chapters_that_cannot_be_used_writes_nothing(
        self,
        run_cli: Run,
        folder: Path,
        capsys: pytest.CaptureFixture[str],
        content: str,
        values: list[str],
        message: str,
    ) -> None:
        (folder / "bad.txt").write_text(content, encoding="utf-8")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        for value in values:
            args += ["--chapters", value]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert message in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    @pytest.mark.parametrize(
        ("options", "message"),
        [
            (["--menu-length", "90"], "aucun menu ne s'anime"),
            (["--fade-in", "2"], "aucun menu n'a de musique : --fade-in ne peut rien changer"),
            (["--music", "1=song.mp3", "--menu-length", "2=90"], "« Chapitres » ne s'anime pas"),
            (
                ["--music", "1=song.mp3", "--fade-out", "Chapitres=2"],
                "le menu « Chapitres » n'a pas de musique : --fade-out ne peut pas s'y appliquer",
            ),
            (
                ["--music", "1=song.mp3", "--menu-length", "0.5"],
                "--menu-length attend de 1 à 3600 secondes, ou 0 (automatique), pas « 0.5 »",
            ),
            (["--music", "1=song.mp3", "--menu-length", "3601"], "pas « 3601 »"),
            (
                ["--music", "1=song.mp3", "--fade-in", "61"],
                "--fade-in attend de 0 à 60 secondes, pas « 61 »",
            ),
            (["--music", "1=song.mp3", "--fade-out", "vite"], "--fade-out attend de 0 à 60"),
            (["--music", "1=song.mp3", "--fade-in", "nan"], "pas « nan »"),
            (["--menu-length", "Nulle part=30"], "aucun menu « Nulle part »"),
        ],
    )
    def test_a_length_or_a_fade_that_cannot_be_given_writes_nothing(
        self,
        run_cli: Run,
        folder: Path,
        options: list[str],
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "movie", *options]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert message in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    @pytest.mark.parametrize(
        ("options", "message"),
        [
            (["--variant", "pink"], "variante « pink » inconnue : teal, amber, violet"),
            (["--variant", "4"], "variante « 4 » inconnue"),
            (["--frame-rate", "30"], "cadence « 30 » impossible pour ce disque"),
            (["--frame-rate", "vite"], "cadence « vite » incomprise"),
            (["--video-format", "4k"], "format vidéo « 4k » incompris"),
            (["--text", "Saison"], "--text attend « nom=valeur », pas « Saison »"),
            (["--text", "Nulle part=x"], "« Nulle part » ne désigne rien dans les menus"),
            (["--picture", "1=back.png"], "« 1 » ne désigne rien dans les menus"),
            (["--background", "Nulle part=back.png"], "aucun menu « Nulle part »"),
            (["--background", "missing.png"], "Fichier introuvable"),
            (["--background", "sub.fr.srt"], "Image illisible"),
            (["--subtitles", "Episode 1.mkv=song.mp3"], "n'est pas un fichier de sous-titres"),
            (["--template", "nope"], "modèle « nope » introuvable"),
            (["--template", "blank"], "le modèle « Projet vide » prend 0 vidéo, pas 1"),
        ],
    )
    def test_what_cannot_be_done_writes_nothing(
        self,
        run_cli: Run,
        folder: Path,
        options: list[str],
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series", *options]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert message in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    @pytest.mark.parametrize(
        ("video", "message"),
        [
            ("missing.mkv", "la vidéo « {path} » est introuvable"),
            ("broken.mkv", "broken.mkv : « broken.mkv » : illisible"),
            ("thumb.png", "thumb.png : ce n'est pas une vidéo"),
            ("anim.gif", "anim.gif : ce n'est pas une vidéo"),
            ("still.avif", "still.avif : ce n'est pas une vidéo"),
            ("raw.h264", "raw.h264 : durée inconnue"),
            ("piped.mkv", "piped.mkv : durée inconnue"),
            ("song.mp3", "song.mp3 : ce n'est pas une vidéo"),
        ],
    )
    def test_a_video_that_cannot_be_taken(
        self,
        run_cli: Run,
        folder: Path,
        video: str,
        message: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (folder / "broken.mkv").write_bytes(b"x")
        (folder / "anim.gif").write_bytes(b"x")
        (folder / "still.avif").write_bytes(b"x")
        (folder / "raw.h264").write_bytes(b"x")
        (folder / "piped.mkv").write_bytes(b"x")
        args = ["disc.bdstyler", "Episode 1.mkv", video, "--template", "series"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert message.format(path=folder / video) in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    def test_a_project_that_cannot_be_written(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["song.mp3/disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "impossible d'écrire" in capsys.readouterr().err

    def test_a_project_that_is_also_a_video(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args) == cli.SUCCESS
        before = (folder / "disc.bdstyler").read_bytes()
        args = ["disc.bdstyler", "disc.bdstyler", "--template", "series", "--overwrite"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "est aussi une des vidéos" in capsys.readouterr().err
        assert (folder / "disc.bdstyler").read_bytes() == before

    def test_a_variant_of_a_template_that_has_none(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        store.add(build_template("series"), "Plain")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "Plain", "--variant", "1"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "le modèle « Plain » n'a pas de variantes" in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    def test_a_template_file_that_cannot_be_read(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "broken.bdtemplate").write_bytes(b"not an archive")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "broken.bdtemplate"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "n'est pas un modèle BDStyler" in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    def test_more_videos_than_slots(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "Episode 2.mkv", "--template", "movie"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "le modèle « Film » prend 1 vidéo, pas 2" in capsys.readouterr().err

    def test_a_project_already_there(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args, "--name", "Un") == cli.SUCCESS
        capsys.readouterr()
        assert new(run_cli, *args, "--name", "Deux") == cli.UNUSABLE
        assert "existe déjà (--overwrite le remplace)" in capsys.readouterr().err
        assert project_at(folder).name == "Un"
        assert new(run_cli, *args, "--name", "Deux", "--overwrite") == cli.SUCCESS
        assert project_at(folder).name == "Deux"

    def test_only_a_project_is_replaced(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "notes.bdstyler").write_text("notes", encoding="utf-8")
        args = ["notes.bdstyler", "Episode 1.mkv", "--template", "series", "--overwrite"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "n'est pas un projet BDStyler" in capsys.readouterr().err
        assert (folder / "notes.bdstyler").read_text(encoding="utf-8") == "notes"
        args = ["notes.txt", "Episode 1.mkv", "--template", "series"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "n'est pas un nom de projet (.bdstyler)" in capsys.readouterr().err
        assert not (folder / "notes.txt").exists()

    def test_in_another_language(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series", "--language", "en"]
        assert new(run_cli, *args) == cli.SUCCESS
        project = project_at(folder)
        labels = [b.label for m in project.menus for b in m.buttons()]
        assert labels == ["Play all", "Episode 1"]
        assert "Project saved:" in capsys.readouterr().out


class TestLinks:
    def test_the_linked_files_are_used(
        self, run_cli: Run, folder: Path, linked: UserTemplate
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "Ma série"]
        assert new(run_cli, *args) == cli.SUCCESS
        menu = project_at(folder).menus[0]
        picture = next(e for e in menu.elements if isinstance(e, ImageElement))
        assert picture.path == folder / "thumb.png"
        assert menu.music is not None
        assert (menu.music.path, menu.music.duration_ms) == (folder / "song.mp3", 42_000)

    def test_a_link_that_cannot_be_read_stops_the_command(
        self,
        run_cli: Run,
        folder: Path,
        linked: UserTemplate,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (folder / "thumb.png").unlink()
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", linked.key]
        assert new(run_cli, *args) == cli.UNUSABLE
        err = capsys.readouterr().err
        assert "(--use-copies prend à leur place les copies du modèle)" in err
        assert f"Fichier introuvable : {folder / 'thumb.png'}" in err
        assert not (folder / "disc.bdstyler").exists()
        assert new(run_cli, *args, "--use-copies") == cli.SUCCESS
        assert "Avertissement : " in capsys.readouterr().out
        picture = next(
            e for e in project_at(folder).menus[0].elements if isinstance(e, ImageElement)
        )
        assert picture.path is not None
        assert store.is_copy(picture.path)

    def test_a_link_replaced_on_the_command_line_is_not_needed(
        self, run_cli: Run, folder: Path, linked: UserTemplate
    ) -> None:
        (folder / "thumb.png").unlink()
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", linked.key]
        assert new(run_cli, *args, "--picture", "Vignette=back.png") == cli.SUCCESS
        menu = project_at(folder).menus[0]
        picture = next(e for e in menu.elements if isinstance(e, ImageElement))
        assert picture.path == folder / "back.png"

    def test_a_template_file_keeps_no_links(
        self, run_cli: Run, folder: Path, linked: UserTemplate
    ) -> None:
        shutil.copyfile(linked.path, folder / "shared.bdtemplate")
        (folder / "thumb.png").unlink()
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "shared.bdtemplate"]
        assert new(run_cli, *args) == cli.SUCCESS
        labels = [b.label for b in project_at(folder).menus[0].buttons()]
        assert labels == ["Tout lire", "Épisode 1"]


class TestWhatIsSaid:
    def test_the_chapters_that_a_video_does_not_have(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (folder / "chaptered.mkv").write_bytes(b"x")
        args = ["disc.bdstyler", "chaptered.mkv", "--template", "movie", "--text", "8=Final"]
        assert new(run_cli, *args) == cli.SUCCESS
        out = capsys.readouterr().out
        assert "4 boutons de chapitre retirés : leurs chapitres n'existent pas." in out
        assert "« 8 » : ce qu'il désigne a été retiré du disque" in out
        args = ["two.bdstyler", "chaptered.mkv", "--template", "movie", "--json"]
        assert new(run_cli, *args, "--text", "6=First") == cli.SUCCESS
        read = output(capsys)
        assert (read["removed_chapter_buttons"], read["warnings"]) == (4, [])

    def test_what_was_replaced_on_a_page_that_went(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """One video in the double feature: the chapters of the second film go, page and all."""
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "double-feature", "--json"]
        replaced = ["--text", "14=Suite", "--background", "3=back.png", "--background"]
        replaced += ["2=back.png", "--music", "Chapitres du film 2=song.mp3"]
        assert new(run_cli, *args, *replaced) == cli.SUCCESS
        told = [warning.partition(" : ")[0] for warning in output(capsys)["warnings"]]
        assert told == ["« 14 »", "« 3 »", "« Chapitres du film 2 »"]

    def test_a_menu_whose_only_button_led_to_the_chapter_pages_of_a_slot(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The pages of an empty slot that are part of a series go whatever happens: a menu of the
        user's with nothing but a button to one of them goes with them, and the disc compiles.
        """
        project = Project.new("Films")
        films = [
            Title(
                name=name,
                source_path=folder / "Episode 1.mkv",
                chapters=[Chapter(time_ms=number * 1000) for number in range(3)],
            )
            for name in "ABC"
        ]
        for title in films:
            project.add_title(title)
        alone = ChapterMenuOptions(standalone=True)
        for title in films:
            apply_generation(project, plan_generation(project, title.id, alone))
        [last] = pages_of(project, films[2].id)
        to_last = Action(kind=ActionKind.JUMP_MENU, menu_id=last.id)
        button = Button(label="Chapitres de C", rect=Rect(760, 650, 400, 96), actions=[to_last])
        bonus = Menu(name="Bonus", elements=[button])
        project.add_menu(bonus)
        [first] = pages_of(project, films[0].id)
        to_bonus = Action(kind=ActionKind.JUMP_MENU, menu_id=bonus.id)
        first.elements.append(
            Button(label="Bonus", rect=Rect(760, 40, 400, 96), actions=[to_bonus])
        )
        for title in films:
            title.source_path = None
        store.add(project, "Trois films")
        videos = ["Episode 1.mkv", "Episode 2.mkv"]
        args = ["disc.bdstyler", *videos, "--template", "Trois films"]
        assert new(run_cli, *args) == cli.SUCCESS
        assert "ne peut pas encore être compilé" not in capsys.readouterr().out
        assert "Bonus" not in [menu.name for menu in project_at(folder).menus]

    def test_a_project_that_cannot_be_compiled_yet(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        project = build_template("movie-bonuses")
        extras = project.menus[2]
        extras.elements = [e for e in extras.elements if not isinstance(e, Button)]
        extras.default_button_id = None
        store.add(project, "Sans bouton")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "Sans bouton"]
        assert new(run_cli, *args) == cli.SUCCESS
        out = capsys.readouterr().out
        assert "Avertissement : le projet ne peut pas encore être compilé : " in out
        assert f"« {extras.name} » n'a aucun bouton visible" in out
        assert new(run_cli, "two.bdstyler", *args[1:], "--json") == cli.SUCCESS
        assert len(output(capsys)["errors"]) == 1

    def test_the_video_format_of_a_template(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        store.add(build_template("series", video_format=VideoFormat.HD_720), "En 720")
        assert run_cli("templates", "En 720") == cli.SUCCESS
        assert "Format vidéo : 720p (1280 × 720), expérimental" in capsys.readouterr().out
        assert run_cli("templates") == cli.SUCCESS
        assert "    Format vidéo : 720p" in capsys.readouterr().out
        assert run_cli("templates", "--json") == cli.SUCCESS
        listed = {entry["name"]: entry["video_format"] for entry in output(capsys)}
        assert (listed["En 720"], listed["Série"]) == ("720", "1080")
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "En 720"]
        assert new(run_cli, *args) == cli.SUCCESS
        assert project_at(folder).disc.video_format is VideoFormat.HD_720

    def test_a_template_cannot_give_orders_to_the_terminal(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        project = build_template("series")
        project.menus[0].name = "\x1b]0;owned\x07Menu\u202e"
        text = next(e for e in project.menus[0].elements if isinstance(e, TextElement))
        text.text = "\x1b[2KHello\nWorld"
        store.add(project, "Bad \x1b[31mname", "One\n\x1b]52;c;eA==\x07two")
        for arguments in (["templates"], ["templates", "Bad \x1b[31mname"]):
            assert run_cli(*arguments) == cli.SUCCESS
            out = capsys.readouterr().out
            assert not any(c in out for c in "\x1b\x07\u202e"), out
        assert "Hello World" in out
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "Bad \x1b[31mname"]
        assert new(run_cli, *args) == cli.SUCCESS
        assert "\x1b" not in capsys.readouterr().out
        assert new(run_cli, *args) == cli.UNUSABLE  # it exists
        args = ["two.bdstyler", "Episode 1.mkv", "--template", "\x1b[31m"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "\x1b" not in capsys.readouterr().err

    def test_nor_in_json(
        self,
        run_cli: Run,
        folder: Path,
        store: TemplateStore,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        name = "Bad\u202e\x9b31m"
        project = build_template("series")
        project.menus[0].name = "Menu\x7f\u2028"
        store.add(project, name)
        for arguments, found in (
            (["templates"], lambda read: read[-1]["name"] == name),
            (["templates", name], lambda read: read["menus"][0]["name"] == "Menu\x7f\u2028"),
        ):
            assert run_cli(*arguments, "--json") == cli.SUCCESS
            out = capsys.readouterr().out
            assert not any(c in out for c in "\x7f\x9b\u2028\u202e"), out
            assert found(json.loads(out))
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", name, "--json"]
        assert new(run_cli, *args) == cli.SUCCESS
        out = capsys.readouterr().out
        assert "\u202e" not in out and json.loads(out)["template"]["name"] == name

    def test_a_text_that_is_not_utf8(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        args = ["disc.bdstyler", "Episode 1.mkv", "--template", "series", "--name", "a\udce9"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "n'est pas en UTF-8" in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()

    @pytest.mark.skipif(sys.platform != "linux", reason="other systems refuse such a file name")
    def test_a_video_whose_name_is_not_utf8(
        self, run_cli: Run, folder: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        video = os.fsdecode(b"caf\xe9.mkv")
        (folder / video).write_bytes(b"x")
        assert new(run_cli, "disc.bdstyler", video, "--template", "movie") == cli.UNUSABLE
        assert "caf\\udce9.mkv » n'est pas en UTF-8" in capsys.readouterr().err
        assert not (folder / "disc.bdstyler").exists()


@pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
def test_what_is_not_text_is_written_escaped(errors: str) -> None:
    """A lone surrogate of a links file, a name of file that is not UTF-8 (the C locale of Linux
    reads it with "surrogateescape").
    """
    written = io.BytesIO()
    stream = io.TextIOWrapper(written, encoding="utf-8", errors=errors)
    cli._write_utf8(stream)
    stream.write("x\ud800\udce9")
    stream.flush()
    assert written.getvalue() == b"x\\ud800\\udce9"


class TestRealVideos:
    @pytest.fixture
    def fake_media(self) -> None:
        """Here, ffprobe analyzes the videos."""

    def test_a_project_from_a_real_video(
        self,
        run_cli: Run,
        folder: Path,
        numbered_clip: Callable[..., Path],
        real_tools: None,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        shutil.copy(numbered_clip("mkv", seconds=2), folder / "Film.mkv")
        args = ["disc.bdstyler", "Film.mkv", "--template", "movie"]
        assert new(run_cli, *args) == cli.SUCCESS, capsys.readouterr().err
        project = project_at(folder)
        assert videos_of(project) == ["Film.mkv"]
        assert project.disc.frame_rate == FPS_25
        # the same, written to a pipe: ffmpeg cannot go back to write its duration
        copy = ["ffmpeg", "-v", "error", "-i", "Film.mkv", "-map_metadata", "-1", "-c", "copy"]
        copy += ["-f", "matroska", "pipe:1"]
        with (folder / "live.mkv").open("wb") as piped:
            subprocess.run(copy, stdout=piped, check=True, timeout=60)
        args = ["live.bdstyler", "live.mkv", "--template", "movie"]
        assert new(run_cli, *args) == cli.UNUSABLE
        assert "live.mkv : durée inconnue" in capsys.readouterr().err
