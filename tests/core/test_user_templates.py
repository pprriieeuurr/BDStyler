"""The templates of the user: made from a project, read back, shared, and refused when they are
not what they claim to be.
"""

from __future__ import annotations

import copy
import dataclasses
import inspect
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any, get_type_hints

import pytest

import bdstyler.models as models
from bdstyler.core import user_templates
from bdstyler.core.locations import project_paths
from bdstyler.core.slots import set_moments
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import (
    FILE_EXTENSION,
    KEY_PREFIX,
    TemplateError,
    TemplateStore,
    extract_template,
    name_key,
    read_template,
    suggested_file_name,
    template_project,
    write_template,
)
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Ac3BitRate,
    Action,
    ActionKind,
    AudioMode,
    Background,
    BackgroundKind,
    Button,
    Chapter,
    EncodingMode,
    ImageElement,
    MediaInfo,
    Menu,
    MenuMusic,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    Title,
    TrackSelection,
    VideoFormat,
    VideoQuality,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPG = b"\xff\xd8\xff\xe0" + b"\x01" * 40
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x08" + b"\x00" * 8 + b"\xff\xfb\x90\x64" + b"\x00" * 60
FLAC = b"fLaC" + b"\x00" * 60


@pytest.fixture
def files(tmp_path: Path) -> dict[str, Path]:
    folder = tmp_path / "pictures of Alice"
    folder.mkdir()
    made = {}
    for name, content in (("beach.png", PNG), ("us.jpeg", JPG), ("song.mp3", MP3)):
        made[name] = folder / name
        made[name].write_bytes(content)
    return made


def holiday(files: dict[str, Path]) -> Project:
    """A project with every kind of file that a menu can use, and titles with their videos."""
    project = get_template("movie").build("gold")
    main, chapters = project.menus
    main.background = Background(kind=BackgroundKind.IMAGE, image_path=files["beach.png"])
    main.music = MenuMusic(path=files["song.mp3"], duration_ms=12_000)
    main.elements.append(ImageElement(path=files["us.jpeg"]))
    chapters.elements.append(ImageElement(path=files["beach.png"]))  # the same picture again
    chapters.background = Background(
        kind=BackgroundKind.VIDEO,
        video_path=Path("videos/loop.mp4"),
        image_path=files["us.jpeg"],
        video_duration_ms=4_000,
    )
    film = project.titles[0]
    film.name = "Notre été"
    film.source_path = Path("videos/summer.mkv")
    film.chapters = [Chapter(time_ms=0, name="Plage")]
    film.audio_tracks = [TrackSelection(stream_index=1)]
    film.subtitle_tracks = [SubtitleTrack(path=Path("videos/summer.srt"))]
    film.encoding = EncodingMode.REMUX
    project.name = "Vacances d'Alice"
    project.disc.volume_label = "ALICE2025"
    project.disc.video_quality = VideoQuality.FIT
    project.disc.subtitle_size = SubtitleSize.LARGE
    project.disc.subtitle_outline = SubtitleOutline.THICK
    project.disc.subtitle_margin = SubtitleMargin.HIGH
    project.disc.subtitle_box = True
    project.disc.subtitle_font = "Garamond Premier Pro"
    return project


def contents(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def rewritten(path: Path, **replaced: Any) -> Path:
    """The template ``path`` with some keys of its JSON replaced."""
    entries = contents(path)
    data = json.loads(entries["template.json"])
    data.update(replaced)
    entries["template.json"] = json.dumps(data).encode()
    return zipped(path.with_name("changed.bdtemplate"), entries)


def zipped(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return path


# --------------------------------------------------------------------------- #
# What a template keeps
# --------------------------------------------------------------------------- #
def test_a_template_takes_again_from_the_next_videos_the_moments_made_for_these() -> None:
    project = get_template("gallery").build()
    title = project.titles[0]
    title.source_path = Path("videos/one.mkv")
    title.media = MediaInfo(path=title.source_path, duration_ms=600_000)
    cards = [b for m in project.menus for b in m.buttons() if b.thumbnail_title_id == title.id]
    set_moments(project, [(project.menus[0].id, cards[0].id, 60_000)])
    project.titles[1].source_path = Path("videos/two.mkv")
    project.titles[1].media = MediaInfo(path=project.titles[1].source_path, duration_ms=600_000)
    second = next(
        b
        for m in project.menus
        for b in m.buttons()
        if b.thumbnail_title_id == project.titles[1].id
    )
    second.thumbnail_time_ms = 5_000  # chosen by hand
    kept = template_project(project)
    moments = {b.id: b.thumbnail_time_ms for m in kept.menus for b in m.buttons()}
    assert moments[cards[0].id] == 0 and moments[second.id] == 5_000
    assert project.menus[0].get_button(cards[0].id).thumbnail_time_ms == 60_000  # type: ignore[union-attr]


def test_a_template_keeps_the_menus_and_empty_slots(files: dict[str, Path]) -> None:
    project = holiday(files)
    kept = template_project(project)
    assert kept.menus[0] == project.menus[0]
    [film] = kept.titles
    assert (film.id, film.name, film.end_action) == (
        project.titles[0].id,
        "Notre été",
        project.titles[0].end_action,
    )
    assert film == Title(id=film.id, name=film.name, end_action=film.end_action)
    assert kept.first_play == project.first_play and kept.coloring == project.coloring
    assert kept.name == ""
    assert kept.disc.volume_label == "BDSTYLER"
    assert kept.disc.video_quality is VideoQuality.STANDARD
    assert kept.disc.subtitle_size is SubtitleSize.LARGE
    assert kept.disc.subtitle_outline is SubtitleOutline.THICK  # the look, outline and margin too
    assert kept.disc.subtitle_margin is SubtitleMargin.HIGH
    assert kept.disc.subtitle_box is True  # and the box behind the text
    background = kept.menus[1].background
    assert background.kind is BackgroundKind.COLOR
    assert background.video_path is None and background.image_path is None
    assert background.video_duration_ms is None  # the length went with the video
    # the project itself is left alone
    assert project.titles[0].source_path is not None
    assert project.menus[1].background.kind is BackgroundKind.VIDEO


class TestTheLookOfTheSubtitles:
    """A template keeps the look of the subtitles with the format of its disc (release 1.5):
    the outline, the margin, the box behind the text and the font, as it keeps their size and their
    color. One written before has none of them, and gives the look that every disc had. A font that
    the machine lacks is kept all the same: a template is shared between computers, and the dialog
    says that the font is not there.
    """

    def test_it_is_written_and_read_back(self, files: dict[str, Path], tmp_path: Path) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, holiday(files), "Vacances")
        saved = json.loads(contents(path)["template.json"])["project"]["disc"]
        assert (saved["subtitle_outline"], saved["subtitle_margin"]) == ("thick", "high")
        assert saved["subtitle_box"] is True
        assert saved["subtitle_font"] == "Garamond Premier Pro"
        made = extract_template(path, tmp_path / "copies")
        assert made.disc.subtitle_outline is SubtitleOutline.THICK
        assert made.disc.subtitle_margin is SubtitleMargin.HIGH
        assert made.disc.subtitle_box is True
        assert made.disc.subtitle_font == "Garamond Premier Pro"
        assert made.disc.subtitle_size is SubtitleSize.LARGE

    def test_a_template_without_the_keys_has_the_usual_look(
        self, files: dict[str, Path], tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, holiday(files), "Vacances")
        entries = contents(path)
        data = json.loads(entries["template.json"])
        for key in ("subtitle_outline", "subtitle_margin", "subtitle_box", "subtitle_font"):
            del data["project"]["disc"][key]
        entries["template.json"] = json.dumps(data).encode()
        made = extract_template(zipped(tmp_path / "old.bdtemplate", entries), tmp_path / "copies")
        assert made.disc.subtitle_outline is SubtitleOutline.NORMAL
        assert made.disc.subtitle_margin is SubtitleMargin.NORMAL
        assert made.disc.subtitle_box is False
        assert made.disc.subtitle_font == ""

    def test_a_new_project_made_from_the_template_has_the_look_of_its_disc(
        self, files: dict[str, Path]
    ) -> None:
        kept = template_project(holiday(files))
        assert (kept.disc.subtitle_outline, kept.disc.subtitle_margin) == (
            SubtitleOutline.THICK,
            SubtitleMargin.HIGH,
        )
        assert kept.disc.subtitle_box is True
        assert kept.disc.subtitle_font == "Garamond Premier Pro"

    def test_the_look_of_a_track_is_not_kept_but_that_of_the_disc_is(
        self, files: dict[str, Path], tmp_path: Path
    ) -> None:
        """A template keeps its titles as empty slots: no track, so no look of a track (it belongs
        to a track of a video), while the look of the disc, which every slot follows, stays.
        """
        project = holiday(files)
        film = project.titles[0]
        film.subtitle_tracks = [
            SubtitleTrack(
                path=Path("videos/summer.srt"),
                color=SubtitleColor.YELLOW,
                size=SubtitleSize.SMALL,
            )
        ]
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Vacances")
        for kept in (template_project(project), extract_template(path, tmp_path / "copies")):
            assert [title.subtitle_tracks for title in kept.titles] == [[]] * len(kept.titles)
            assert kept.disc.subtitle_size is SubtitleSize.LARGE
            assert kept.disc.subtitle_outline is SubtitleOutline.THICK
        assert film.subtitle_tracks[0].color is SubtitleColor.YELLOW  # the project is not touched


class TestTheVideoFormat:
    """A template keeps the format of its disc: the size of its menus. One written before there
    was a choice has none, and is a 1080 one.
    """

    def test_a_720_project_gives_a_720_template(self) -> None:
        project = get_template("movie").build("gold", VideoFormat.HD_720)
        kept = template_project(project)
        assert kept.disc.video_format is VideoFormat.HD_720
        assert [menu.size for menu in kept.menus] == [(1280, 720)] * 2
        assert kept.menus == project.menus  # the menus are not touched
        assert template_project(get_template("movie").build()).disc.video_format is (
            VideoFormat.HD_1080
        )

    def test_it_is_written_and_read_back(self, tmp_path: Path) -> None:
        project = get_template("series").build(None, VideoFormat.HD_720)
        path = tmp_path / "t.bdtemplate"
        write_template(path, project, "Série")
        saved = json.loads(contents(path)["template.json"])["project"]
        assert saved["disc"]["video_format"] == "720"
        made = extract_template(path, tmp_path / "copies")
        assert made.disc.video_format is VideoFormat.HD_720
        assert [menu.size for menu in made.menus] == [(1280, 720)] * len(made.menus)
        assert made.menus == project.menus

    def test_a_template_without_the_key_is_a_1080_one(self, tmp_path: Path) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, get_template("movie").build(), "Film")
        data = json.loads(contents(path)["template.json"])["project"]
        del data["disc"]["video_format"]
        data["disc"]["menu_resolution"] = "1280x720"  # what an earlier version wrote: ignored
        made = extract_template(rewritten(path, project=data), tmp_path / "copies")
        assert made.disc.video_format is VideoFormat.HD_1080
        assert [menu.size for menu in made.menus] == [(1920, 1080)] * 2

    def test_the_templates_of_the_user_build_projects_of_their_own_format(
        self, store: TemplateStore
    ) -> None:
        small = store.add(get_template("movie").build(None, VideoFormat.HD_720), "Petit")
        usual = store.add(get_template("movie").build(), "Grand")
        assert small.build().disc.video_format is VideoFormat.HD_720
        assert [menu.size for menu in small.build().menus] == [(1280, 720)] * 2
        assert usual.build().disc.video_format is VideoFormat.HD_1080

    def test_or_of_the_one_that_is_asked_for(self, store: TemplateStore) -> None:
        small = store.add(get_template("movie").build(None, VideoFormat.HD_720), "Petit")
        converted = small.build(video_format=VideoFormat.HD_1080)
        assert converted.disc.video_format is VideoFormat.HD_1080
        assert [menu.size for menu in converted.menus] == [(1920, 1080)] * 2
        assert small.build().disc.video_format is VideoFormat.HD_720  # the template is as it was
        same = small.build(video_format=VideoFormat.HD_720)
        assert same == small.build()


def test_every_file_of_the_model_is_handled() -> None:
    """A new path field must be taught to the templates (or left out of them)."""
    found = set()
    for name, cls in inspect.getmembers(models, inspect.isclass):
        if dataclasses.is_dataclass(cls):
            hints = get_type_hints(cls)
            for field in dataclasses.fields(cls):
                if "Path" in str(hints[field.name]):
                    found.add((name, field.name))
    assert found == {
        ("Background", "image_path"),  # kept
        ("ButtonStyle", "image_path"),  # kept
        ("ImageElement", "path"),  # kept
        ("MenuMusic", "path"),  # kept
        ("StateStyle", "image_path"),  # kept
        ("Background", "video_path"),  # left out
        ("MediaInfo", "path"),  # left out with the video of a title
        ("Slide", "path"),  # left out with the slideshow of a title
        ("Slideshow", "music"),  # left out with it
        ("SubtitleTrack", "path"),  # left out
        ("Title", "source_path"),  # left out
    }


def test_the_files_of_the_menus_go_into_the_template(
    files: dict[str, Path], tmp_path: Path
) -> None:
    path = tmp_path / "été.bdtemplate"
    write_template(path, holiday(files), "  Vacances   à la mer ", "Pour nos voyages.")
    entries = contents(path)
    assert sorted(entries) == [
        "assets/image1.png",
        "assets/image2.jpg",
        "assets/music1.mp3",
        "template.json",
    ]
    assert entries["assets/image1.png"] == PNG and entries["assets/music1.mp3"] == MP3
    text = entries["template.json"].decode()
    assert "Alice" not in text and tmp_path.name not in text  # no path of one's own
    content = read_template(path)
    assert (content.name, content.description) == ("Vacances à la mer", "Pour nos voyages.")
    assert sorted(content.files) == sorted(entries)[:3]


def test_a_project_made_from_it_has_its_own_copies(files: dict[str, Path], tmp_path: Path) -> None:
    project = holiday(files)
    path = tmp_path / "t.bdtemplate"
    write_template(path, project, "Vacances")
    shutil.rmtree(files["beach.png"].parent)  # the originals are gone
    made = extract_template(path, tmp_path / "copies")
    assert made.name == "Nouveau projet"
    assert all(file.is_relative_to(tmp_path / "copies") for file in project_paths(made))
    assert all(file.is_file() for file in project_paths(made))
    main = made.menus[0]
    assert main.background.image_path is not None
    assert main.background.image_path.read_bytes() == PNG
    assert made.menus[1].elements[-1] == dataclasses.replace(
        project.menus[1].elements[-1], path=main.background.image_path
    )
    assert main.music == MenuMusic(path=main.music.path, duration_ms=12_000)
    # again: the same files, nothing copied twice
    again = extract_template(path, tmp_path / "copies")
    assert project_paths(again) == project_paths(made)
    assert len(list((tmp_path / "copies").rglob("*.*"))) == 3


def test_what_a_template_holds_beyond_that_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "t.bdtemplate"
    write_template(path, get_template("movie").build(), "Film")
    data = json.loads(contents(path)["template.json"])
    data["project"]["titles"][0]["source_path"] = "C:/secret/video.mkv"
    data["project"]["disc"]["volume_label"] = "OTHER"
    made = extract_template(rewritten(path, project=data["project"]), tmp_path / "copies")
    assert made.titles[0].source_path is None and made.disc.volume_label == "BDSTYLER"


def test_the_rate_of_the_disc_is_not_a_part_of_a_template(
    files: dict[str, Path], tmp_path: Path
) -> None:
    """A template is a look, not a disc: the rate depends on the films that a project gets, so
    it is neither written in a template nor read from one.
    """
    project = holiday(files)
    project.disc.frame_rate = FPS_25
    assert template_project(project).disc.frame_rate == FPS_23_976
    path = tmp_path / "t.bdtemplate"
    write_template(path, project, "Vacances")
    saved = json.loads(contents(path)["template.json"])["project"]["disc"]
    assert saved["frame_rate"] == {"numerator": 24000, "denominator": 1001}
    # a file that claims another rate does not change that of the project made from it
    data = json.loads(contents(path)["template.json"])["project"]
    data["disc"]["frame_rate"] = {"numerator": 30000, "denominator": 1001}
    made = extract_template(rewritten(path, project=data), tmp_path / "copies")
    assert made.disc.frame_rate == FPS_23_976


def test_the_sound_of_the_disc_is_not_a_part_of_a_template(
    files: dict[str, Path], tmp_path: Path
) -> None:
    """The bit rate of the AC-3 sound, the loudness of the disc and the sound that a track keeps
    depend on the films that a project gets: none is written in a template, nor read from one.
    """
    project = holiday(files)
    project.disc.ac3_bit_rate = Ac3BitRate.K384
    project.disc.normalize_loudness = True
    project.titles[0].audio_tracks = [TrackSelection(stream_index=1, audio_mode=AudioMode.KEEP)]
    kept = template_project(project)
    assert kept.disc.ac3_bit_rate is Ac3BitRate.AUTO
    assert kept.disc.normalize_loudness is False
    assert kept.titles[0].audio_tracks == []  # a slot has no track, so no sound to keep
    path = tmp_path / "t.bdtemplate"
    write_template(path, project, "Vacances")
    saved = json.loads(contents(path)["template.json"])["project"]
    assert saved["disc"]["ac3_bit_rate"] == "auto"
    assert saved["disc"].get("normalize_loudness", False) is False
    assert all(title["audio_tracks"] == [] for title in saved["titles"])
    # a file that claims another rate does not change that of the project made from it
    data = json.loads(contents(path)["template.json"])["project"]
    data["disc"]["ac3_bit_rate"] = "640"
    data["disc"]["normalize_loudness"] = True
    made = extract_template(rewritten(path, project=data), tmp_path / "copies")
    assert made.disc.ac3_bit_rate is Ac3BitRate.AUTO
    assert made.disc.normalize_loudness is False


def test_missing_files_are_named(files: dict[str, Path], tmp_path: Path) -> None:
    project = holiday(files)
    files["song.mp3"].unlink()
    with pytest.raises(TemplateError, match=r"song\.mp3"):
        write_template(tmp_path / "t.bdtemplate", project, "Vacances")
    assert not (tmp_path / "t.bdtemplate").exists()


def test_the_files_of_a_popup_are_neither_looked_for_nor_kept(
    files: dict[str, Path], tmp_path: Path
) -> None:
    """The pop-up menus stay with their movies: a picture of one that is lost prevents nothing,
    and the template does not carry a picture that no menu of its own shows.
    """
    project = holiday(files)
    own = files["beach.png"].with_name("over the movie.png")
    own.write_bytes(PNG + b"another")
    project.titles[0].popup = Menu(
        elements=[
            Button(label="Fermer"),
            ImageElement(path=own),
            ImageElement(path=own.with_name("lost.png")),
        ]
    )
    before = copy.deepcopy(project)
    path = tmp_path / "t.bdtemplate"
    write_template(path, project, "Vacances")
    assert project == before
    assert [title.popup for title in read_template(path).project.titles] == [None]
    entries = contents(path)
    assert sorted(entries)[:3] == [
        "assets/image1.png",
        "assets/image2.jpg",
        "assets/music1.mp3",
    ]
    assert len(entries) == 4 and b"another" not in b"".join(entries.values())


def test_a_template_needs_a_name(tmp_path: Path) -> None:
    with pytest.raises(TemplateError, match="nom"):
        write_template(tmp_path / "t.bdtemplate", Project.new(), "   ")


# --------------------------------------------------------------------------- #
# Pictures and sounds
# --------------------------------------------------------------------------- #
def menu_with(kind: str, file: Path) -> Project:
    menu = Menu(name="Menu")
    if kind == "image":
        menu.elements.append(ImageElement(path=file))
    else:
        menu.music = MenuMusic(path=file)
    return Project(menus=[menu])


@pytest.mark.parametrize(
    ("kind", "content", "extension"),
    [
        ("image", PNG, "png"),
        ("image", JPG, "jpg"),
        ("image", b"GIF89a" + b"\x00" * 20, "gif"),
        ("image", b"BM" + b"\x00" * 20, "bmp"),
        ("image", b"RIFF\x10\x00\x00\x00WEBPVP8 ", "webp"),
        ("image", b"II*\x00" + b"\x00" * 20, "tif"),
        ("music", MP3, "mp3"),
        ("music", b"\xff\xfb\x90\x64" + b"\x00" * 20, "mp3"),
        ("music", b"\xff\xf1\x50\x80" + b"\x00" * 20, "aac"),
        ("music", FLAC, "flac"),
        ("music", b"OggS" + b"\x00" * 20, "ogg"),
        ("music", b"RIFF\x10\x00\x00\x00WAVEfmt ", "wav"),
        ("music", b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 20, "m4a"),
        ("music", b"\x1a\x45\xdf\xa3" + b"\x00" * 20, "mka"),
        ("music", b"\x0b\x77" + b"\x00" * 20, "ac3"),
    ],
)
def test_the_format_is_read_in_the_file_not_in_its_name(
    kind: str, content: bytes, extension: str, tmp_path: Path
) -> None:
    file = tmp_path / "file.unknown"
    file.write_bytes(content)
    path = tmp_path / "t.bdtemplate"
    write_template(path, menu_with(kind, file), "t")
    assert f"assets/{kind}1.{extension}" in contents(path)
    read_template(path)


@pytest.mark.parametrize(
    "content",
    [
        b"#EXTM3U\n#EXTINF:1,\nfile:///etc/passwd\n",
        b"ffconcat version 1.0\nfile '/etc/passwd'\n",
        b"ID3\x04\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00#EXTM3U\n",  # behind a tag
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        # a manifest of DASH that starts like a sound: ffmpeg reads the manifest
        b"<!--ftypjp2 -->\n<MPD xmlns='urn:mpeg:dash:schema:mpd:2011'/>",
        b"ID3\x03\x00\x10\x00\x00\x00\x00<!--123456fLaC -->\n<MPD/>",
    ],
)
def test_a_playlist_or_a_drawing_with_links_is_refused(content: bytes, tmp_path: Path) -> None:
    file = tmp_path / "song.mp3"
    file.write_bytes(content)
    with pytest.raises(TemplateError, match="accepte"):
        write_template(tmp_path / "t.bdtemplate", menu_with("music", file), "t")

    # and when it comes from someone else, whatever its name says
    good = tmp_path / "good.mp3"
    good.write_bytes(MP3)
    path = tmp_path / "t.bdtemplate"
    write_template(path, menu_with("music", good), "t")
    entries = contents(path) | {"assets/music1.mp3": content}
    with pytest.raises(TemplateError, match="accepte"):
        read_template(zipped(path, entries))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
@pytest.mark.parametrize("extension", ["mp3", "m4a", "aac", "flac", "ogg", "opus", "wav", "ac3"])
def test_the_sounds_that_ffmpeg_writes_are_accepted(extension: str, tmp_path: Path) -> None:
    file = tmp_path / f"tone.{extension}"
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=0.2", str(file)],
        capture_output=True,
        check=False,
    )
    if done.returncode != 0:
        pytest.skip(f"this ffmpeg writes no {extension}")
    write_template(tmp_path / "t.bdtemplate", menu_with("music", file), "t")


# --------------------------------------------------------------------------- #
# Templates received from others
# --------------------------------------------------------------------------- #
@pytest.fixture
def received(files: dict[str, Path], tmp_path: Path) -> Path:
    path = tmp_path / "received.bdtemplate"
    write_template(path, holiday(files), "Reçu")
    return path


def test_what_is_not_a_template_is_refused(tmp_path: Path) -> None:
    text = tmp_path / "t.bdtemplate"
    text.write_text("{}", encoding="utf-8")
    for path in (
        text,
        zipped(tmp_path / "empty.bdtemplate", {}),
        zipped(tmp_path / "other.bdtemplate", {"template.json": b'{"format": "x"}'}),
        tmp_path / "absent.bdtemplate",
    ):
        with pytest.raises(TemplateError):
            read_template(path)


@pytest.mark.parametrize(
    "replaced", [{"format_version": 2}, {"schema_version": Project.SCHEMA_VERSION + 1}]
)
def test_a_template_of_a_later_version_says_so(received: Path, replaced: dict[str, int]) -> None:
    with pytest.raises(TemplateError, match="plus récente"):
        read_template(rewritten(received, **replaced))


def test_a_relative_settings_folder_gives_absolute_copies(
    tmp_path: Path, files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    template = TemplateStore(Path("config")).add(holiday(files), "Relative")
    assert all(path.is_absolute() for path in project_paths(template.build()))


@pytest.mark.parametrize("where", ["titles", "menus", "elements"])
def test_an_identifier_used_twice_is_refused(received: Path, where: str) -> None:
    project = json.loads(contents(received)["template.json"])["project"]
    if where == "titles":
        project["titles"].append(dict(project["titles"][0]))
    elif where == "menus":
        project["menus"][1]["id"] = project["menus"][0]["id"]
    else:
        elements = project["menus"][0]["elements"]
        elements[1]["id"] = elements[0]["id"]
    with pytest.raises(TemplateError, match="Identifiant en double"):
        read_template(rewritten(received, project=project))


@pytest.mark.parametrize("key", ["name", "description", "project"])
def test_characters_that_nothing_can_write_are_refused(received: Path, key: str) -> None:
    data = json.loads(contents(received)["template.json"])
    if key == "project":
        data["project"]["menus"][0]["name"] = "a\ud800"
    else:
        data[key] = "a\ud800"
    with pytest.raises(TemplateError, match="surrogates not allowed"):
        read_template(rewritten(received, **{key: data[key]}))


@pytest.mark.parametrize("project", [None, [], {"menus": "none"}, {"menus": [{"elements": 3}]}])
def test_a_damaged_project_is_refused(received: Path, project: object) -> None:
    with pytest.raises(TemplateError, match="invalide"):
        read_template(rewritten(received, project=project))


@pytest.mark.parametrize("schema", range(1, Project.SCHEMA_VERSION))
@pytest.mark.parametrize(
    "project",
    [
        None,
        [],
        {"disc": 3},
        {"menus": "none"},
        {"menus": [3]},
        {"menus": [{"elements": 3}]},
        {"menus": [{"elements": ["star"]}]},
        {"menus": [{"elements": [{"kind": "shape", "shape": "star", "rotation": 90, "rect": 3}]}]},
        {"menus": [{"elements": [{"kind": "shape", "rotation": 90, "rect": {"x": "left"}}]}]},
    ],
)
def test_a_damaged_project_of_an_earlier_schema_is_refused(
    received: Path, schema: int, project: object
) -> None:
    """The migrations read it before anything has checked it: none of them fails on it, and the
    template is refused as any other damaged one.
    """
    with pytest.raises(TemplateError, match="invalide"):
        read_template(rewritten(received, schema_version=schema, project=project))


def test_a_text_nested_without_end_is_refused(received: Path) -> None:
    entries = contents(received) | {"template.json": b"[" * 100_000}
    with pytest.raises(TemplateError, match="illisible"):
        read_template(zipped(received, entries))


@pytest.mark.parametrize(
    "name",
    [
        "../outside.png",
        "assets/../../outside.png",
        "assets/Image9.png",
        "/etc/passwd",
        "assets/CON.png",
        "assets/image1.exe.lnk",
        "script.py",
    ],
)
def test_an_unexpected_file_is_refused(received: Path, name: str) -> None:
    entries = contents(received) | {name: PNG}
    with pytest.raises(TemplateError, match="inattendu"):
        read_template(zipped(received, entries))


@pytest.mark.parametrize(
    "target", ["C:/Users/someone/secret.png", "/etc/passwd", "../secret.png", "assets/music1.mp3"]
)
def test_the_project_names_only_the_files_of_the_template(received: Path, target: str) -> None:
    data = json.loads(contents(received)["template.json"])
    data["project"]["menus"][0]["background"]["image_path"] = target
    with pytest.raises(TemplateError, match="inattendu"):
        read_template(rewritten(received, project=data["project"]))


def test_an_incomplete_template_is_refused(received: Path) -> None:
    entries = contents(received)
    del entries["assets/music1.mp3"]
    with pytest.raises(TemplateError, match="manque"):
        read_template(zipped(received, entries))


@pytest.mark.parametrize(("limit", "value"), [("MAX_FILE", 8), ("MAX_TOTAL", 8), ("MAX_JSON", 8)])
def test_a_template_too_large_is_refused(
    received: Path, monkeypatch: pytest.MonkeyPatch, limit: str, value: int
) -> None:
    monkeypatch.setattr(user_templates, limit, value)
    with pytest.raises(TemplateError, match="volumineux"):
        read_template(received)


def test_too_many_files_are_refused(received: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(user_templates, "MAX_ENTRIES", 2)
    with pytest.raises(TemplateError, match="volumineux"):
        read_template(received)


@pytest.mark.parametrize("method", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA])
def test_only_the_compressions_that_bdstyler_writes_are_read(received: Path, method: int) -> None:
    entries = contents(received)
    with zipfile.ZipFile(received, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content, method)
    with pytest.raises(TemplateError, match="inattendu"):
        read_template(received)


# --------------------------------------------------------------------------- #
# The templates of the user
# --------------------------------------------------------------------------- #
@pytest.fixture
def store(tmp_path: Path) -> TemplateStore:
    return TemplateStore(tmp_path / "config")


def test_saved_templates_are_listed_by_name(store: TemplateStore) -> None:
    assert store.templates() == []
    zoo = store.add(get_template("movie").build(), "Zoo")
    alps = store.add(get_template("series").build(), "alpes", "Nos randonnées")
    assert [template.name for template in store.templates()] == ["alpes", "Zoo"]
    assert zoo.key == f"{KEY_PREFIX}Zoo" and alps.description == "Nos randonnées"
    assert store.get(zoo.key) == zoo
    assert store.named("ZOO") == zoo and store.named("nothing") is None
    with pytest.raises(KeyError):
        store.get("user:nothing")


def test_a_template_builds_new_projects(store: TemplateStore) -> None:
    template = store.add(get_template("movie").build("midnight"), "Bleu")
    first, second = template.build(), template.build()
    assert first == second and first is not second
    first.menus.clear()
    assert template.build().menus
    assert template.variants == []
    with pytest.raises(KeyError):
        template.build("midnight")


@pytest.mark.parametrize(
    ("name", "stem"),
    [
        ("Film: l'été / 2025?", "Film_ l_été _ 2025"),
        ("CON", "_CON"),
        ("...", "template"),
        ("x" * 200, "x" * 60),
    ],
)
def test_file_names_are_valid_everywhere(store: TemplateStore, name: str, stem: str) -> None:
    template = store.add(Project.new(), name)
    assert template.path.name == f"{stem}{FILE_EXTENSION}"


def test_a_second_template_of_the_same_name_has_its_own_file(store: TemplateStore) -> None:
    first = store.add(Project.new(), "Film")
    second = store.add(Project.new(), "Film")
    assert second.path != first.path and second.path.name == f"Film (2){FILE_EXTENSION}"
    replaced = store.add(get_template("movie").build(), "Film", replacing=first)
    assert replaced.key == first.key and len(replaced.build().menus) == 2
    assert len(store.templates()) == 2


def test_a_project_of_too_many_files_leaves_the_template_it_would_replace(
    store: TemplateStore, files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    first = store.add(get_template("movie").build(), "Album", "Deux menus")
    before = first.path.read_bytes()
    monkeypatch.setattr(user_templates, "MAX_ENTRIES", 3)  # the JSON and two files: it has three
    with pytest.raises(TemplateError, match="plus de 2 images et musiques"):
        store.add(holiday(files), "Album", replacing=first)
    assert sorted(path.name for path in first.path.parent.iterdir()) == [first.path.name]
    assert first.path.read_bytes() == before
    assert read_template(first.path).description == "Deux menus"
    assert [template.name for template in store.templates()] == ["Album"]
    with pytest.raises(TemplateError, match="plus de 2 images et musiques"):
        store.add(holiday(files), "Autre")  # and a new one is not written at all
    assert sorted(path.name for path in first.path.parent.iterdir()) == [first.path.name]


@pytest.mark.parametrize(("limit", "value"), [("MAX_JSON", 200), ("MAX_TOTAL", 200)])
def test_a_template_that_would_not_be_read_back_never_takes_the_place_of_another(
    store: TemplateStore,
    files: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    limit: str,
    value: int,
) -> None:
    """What only the reading counts: the size of the JSON, alone and with that of the files."""
    first = store.add(get_template("movie").build(), "Album", "Deux menus")
    before = first.path.read_bytes()
    assert sum(path.stat().st_size for path in files.values()) < value
    with monkeypatch.context() as patch:
        patch.setattr(user_templates, limit, value)
        with pytest.raises(TemplateError, match="volumineux"):
            store.add(holiday(files), "Album", replacing=first)
    assert sorted(path.name for path in first.path.parent.iterdir()) == [first.path.name]
    assert first.path.read_bytes() == before
    assert store.named("album") == first


def test_a_template_saved_leaves_no_other_file_in_the_folder(
    store: TemplateStore, files: dict[str, Path]
) -> None:
    first = store.add(holiday(files), "Album")
    second = store.add(holiday(files), "Album 2")
    replaced = store.add(get_template("series").build(), "Album", replacing=first)
    assert {path.name for path in first.path.parent.iterdir()} == {
        first.path.name,
        second.path.name,
    }
    assert replaced.path == first.path and replaced.build().menus[0].music is None
    assert second.build().menus[0].music is not None


def test_a_template_is_renamed_and_deleted(
    store: TemplateStore, files: dict[str, Path], tmp_path: Path
) -> None:
    template = store.add(holiday(files), "Avant")
    made = template.build()
    renamed = store.rename(template, "Après", "Une description")
    assert (renamed.key, renamed.name, renamed.description) == (
        template.key,
        "Après",
        "Une description",
    )
    assert renamed.build() == made
    store.delete(renamed)
    assert store.templates() == []
    assert all(file.is_file() for file in project_paths(made))  # the project keeps its files


def test_a_template_shared_is_the_same_one(
    store: TemplateStore, files: dict[str, Path], tmp_path: Path
) -> None:
    template = store.add(holiday(files), "Vacances", "À partager")
    shared = tmp_path / "Vacances.bdtemplate"
    store.export(template, shared)
    other = TemplateStore(tmp_path / "other computer")
    received = other.import_file(shared)
    assert (received.name, received.description) == ("Vacances", "À partager")
    painted = received.build()
    assert painted.menus[0].elements[:-1] == template.build().menus[0].elements[:-1]
    assert all(file.is_relative_to(tmp_path / "other computer") for file in project_paths(painted))
    assert other.import_file(shared) == received  # already there
    assert len(other.templates()) == 1


def test_another_template_of_the_same_name_gets_a_number(
    store: TemplateStore, tmp_path: Path
) -> None:
    store.add(Project.new(), "Film")
    shared = tmp_path / "Film.bdtemplate"
    write_template(shared, get_template("movie").build(), "Film")
    assert store.import_file(shared).name == "Film (2)"
    assert store.import_file(shared).name == "Film (2)"  # already there, under that name
    assert sorted(t.name for t in store.templates()) == ["Film", "Film (2)"]


def test_a_file_that_cannot_be_read_is_left_aside(store: TemplateStore) -> None:
    good = store.add(Project.new(), "Bon")
    good.path.with_name("broken.bdtemplate").write_bytes(b"not a zip")
    good.path.with_name("notes.txt").write_text("hello", encoding="utf-8")
    assert store.templates() == [good]
    with pytest.raises(TemplateError):
        store.import_file(good.path.with_name("broken.bdtemplate"))


def test_without_a_folder_there_is_no_template() -> None:
    store = TemplateStore(None)
    assert not store.available and store.templates() == [] and store.signature() == ()
    with pytest.raises(TemplateError):
        store.add(Project.new(), "x")


def test_the_signature_follows_the_files(store: TemplateStore) -> None:
    assert store.signature() == ()
    template = store.add(Project.new(), "Film")
    first = store.signature()
    assert [name for name, _size, _time in first] == [f"Film{FILE_EXTENSION}"]
    assert store.signature() == first
    store.rename(template, "Un film au nom bien plus long", "")
    assert store.signature() != first
    store.delete(template)
    assert store.signature() == ()


def test_names_that_cannot_be_told_apart(store: TemplateStore) -> None:
    assert name_key("  Nos   Vacances ") == name_key("nos vacances") != name_key("nosvacances")
    assert name_key("x" * 200) == "x" * 100
    store.add(Project.new(), "Nos vacances")
    assert store.named(" nos  VACANCES ") is not None
    assert suggested_file_name("Nos vacances : l'été") == "Nos vacances _ l_été.bdtemplate"


def test_the_end_of_a_title_stays(store: TemplateStore) -> None:
    project = get_template("series").build()
    first, second = project.titles[0], project.titles[1]
    first.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
    assert any(title.end_action.kind is ActionKind.JUMP_TITLE for title in project.titles)
    made = store.add(project, "Série").build()
    assert [t.end_action for t in made.titles] == [t.end_action for t in project.titles]
    assert Action(kind=ActionKind.JUMP_MENU) in [t.end_action for t in made.titles]
    [play_all] = [
        button
        for button in made.menus[0].buttons()
        if button.actions[0].kind is ActionKind.PLAY_TITLES
    ]
    assert play_all.actions[0].title_ids == [title.id for title in made.titles]
