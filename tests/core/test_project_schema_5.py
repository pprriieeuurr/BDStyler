"""Schema 5 of the project file: the deinterlacing of a title, and what became of schema 4.

Version 1.1 reads a title with the fields it knows and writes only those: a file that holds
``"deinterlace": "off"`` would come back without it. Hence the new schema, so that 1.1 refuses
such a file instead (the one bump of release 1.3: the fields its other issues add reuse it).
The video format of the disc (``disc.video_format``) is one of them: optional, 1080 without it. So
is the bit rate of the AC-3 sound (``disc.ac3_bit_rate``): optional, automatic without it; and
the sound of a track (``audio_mode`` of its selection), with the depth and the layout of the sound
that the analysis reads (``bit_depth``, ``channel_layout``): optional, as they were without them.
The loudness of the disc (``disc.normalize_loudness``) is the last: a switch, off without it.

Schema 6 came after it, with the look of the subtitles (``test_project_schema_6.py``), and schema 7
with the effects of the menu elements (``test_schema_effects.py``): a file of schema 5 goes
through their migrations as well, and the files are written at the current schema.
"""

from __future__ import annotations

import copy
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import project_io
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import TemplateError, read_template, write_template
from bdstyler.models import (
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    Deinterlace,
    DiscSettings,
    MediaInfo,
    MenuResolution,
    Project,
    Title,
    TrackSelection,
    VideoFormat,
    to_jsonable,
)

from .test_schema_effects import as_schema_4


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestVersion:
    def test_schema_5_is_still_known_and_every_older_one_migrates(self) -> None:
        """A bump without its migration would make every file of schema 4 unreadable. (Release 1.5
        went on to schema 6, and release 2.0 to schema 7: test_project_schema_6.py and
        test_schema_effects.py.)
        """
        assert Project.SCHEMA_VERSION >= 5
        assert {1, 2, 3, 4} <= set(project_io._MIGRATIONS)

    def test_the_migration_from_4_changes_nothing(self, sample_project: Project) -> None:
        payload = to_jsonable(sample_project)
        assert project_io._MIGRATIONS[4](copy.deepcopy(payload)) == payload

    def test_a_saved_file_says_the_current_schema(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))["schema_version"]
        assert saved == Project.SCHEMA_VERSION >= 5


class TestSchema4Files:
    def test_a_schema_4_file_loads_with_every_title_automatic(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_4(sample_project), tmp_path / "v1_1.bdstyler")
        loaded = load_project(path)
        assert [title.deinterlace for title in loaded.titles] == [Deinterlace.AUTO] * 2
        assert project_from_dict(as_schema_4(sample_project)) == sample_project  # nothing else

    def test_a_schema_4_file_is_saved_again_in_the_current_schema_with_the_choice(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_4(sample_project), tmp_path / "v1_1.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert [title["deinterlace"] for title in data["project"]["titles"]] == ["auto", "auto"]

    def test_a_schema_4_file_that_has_the_key_anyway_keeps_it(
        self, sample_project: Project
    ) -> None:
        """What a hand edit may do: the migration does not wipe a field that is there."""
        sample_project.titles[1].deinterlace = Deinterlace.OFF
        data = project_to_dict(sample_project)
        data["schema_version"] = 4
        assert project_from_dict(data).titles[1].deinterlace is Deinterlace.OFF

    def test_a_schema_3_file_goes_through_every_migration(self, sample_project: Project) -> None:
        data = as_schema_4(sample_project)
        data["schema_version"] = 3
        for menu in data["project"]["menus"]:
            del menu["guides"]
            for element in menu["elements"]:
                del element["group_id"]
        loaded = project_from_dict(data)
        assert loaded == sample_project
        assert all(title.deinterlace is Deinterlace.AUTO for title in loaded.titles)


class TestTheChoiceIsKept:
    @pytest.mark.parametrize("mode", [Deinterlace.OFF, Deinterlace.ON])
    def test_off_and_on_survive_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, mode: Deinterlace
    ) -> None:
        sample_project.titles[0].deinterlace = mode
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert [title["deinterlace"] for title in data["project"]["titles"]] == [
            mode.value,
            "auto",
        ]
        loaded = load_project(path)
        assert [title.deinterlace for title in loaded.titles] == [mode, Deinterlace.AUTO]
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["titles"][1]["deinterlace"] = "yadif"
        with pytest.raises(ProjectFormatError, match=re.escape("titles[1].deinterlace")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestNewerFiles:
    def test_a_file_of_a_newer_schema_is_refused(self, sample_project: Project) -> None:
        newer = Project.SCHEMA_VERSION + 1
        data = project_to_dict(sample_project)
        data["schema_version"] = newer
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"schéma {newer}" in str(refused.value)
        assert f"jusqu'au schéma {Project.SCHEMA_VERSION}" in str(refused.value)


def as_schema_4_with_the_old_key(project: Project) -> dict[str, Any]:
    """What version 1.1 wrote of the disc: its menu size, and no video format."""
    data = as_schema_4(project)
    disc = data["project"]["disc"]
    disc["menu_resolution"] = project.disc.menu_resolution.value
    disc.pop("video_format", None)
    return data


class TestTheVideoFormat:
    """``disc.video_format``: part of schema 5, optional, 1080 when absent (no bump)."""

    def test_no_schema_of_its_own(self) -> None:
        """It came with schema 5 and no bump of its own (schemas 6 and 7 came after it)."""
        assert Project.SCHEMA_VERSION >= 5
        assert {1, 2, 3, 4} <= set(project_io._MIGRATIONS)

    def test_a_schema_4_file_is_a_1080_disc(self, sample_project: Project, tmp_path: Path) -> None:
        data = as_schema_4_with_the_old_key(sample_project)
        assert "video_format" not in data["project"]["disc"]
        loaded = load_project(written(data, tmp_path / "v1_1.bdstyler"))
        assert loaded.disc.video_format is VideoFormat.HD_1080
        assert loaded.disc.menu_resolution is MenuResolution.HD_1080
        assert loaded.disc == sample_project.disc  # (the paths of the titles follow the file)
        assert [menu.resolution for menu in loaded.menus] == [MenuResolution.HD_1080] * len(
            sample_project.menus
        )

    @pytest.mark.parametrize("schema", [5, 6, Project.SCHEMA_VERSION])
    def test_a_file_without_the_key_is_a_1080_disc(
        self, sample_project: Project, schema: int
    ) -> None:
        """A file of 1.2 written before the format existed, or by hand."""
        data = project_to_dict(sample_project)
        del data["project"]["disc"]["video_format"]
        data["schema_version"] = schema
        assert project_from_dict(data) == sample_project

    def test_a_schema_4_file_is_saved_again_with_the_format_and_without_the_old_key(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_4_with_the_old_key(sample_project), tmp_path / "v1_1.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["video_format"] == "1080"
        assert "menu_resolution" not in data["project"]["disc"]

    def test_a_720_disc_is_saved_with_its_format_and_read_back(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.disc.video_format = VideoFormat.HD_720
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["video_format"] == "720"
        assert load_project(path).disc.video_format is VideoFormat.HD_720
        save_project(load_project(path), path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_1080_disc_says_it_too(self, sample_project: Project) -> None:
        # written, so that a file says what its disc is without a reader having to know the default
        assert project_to_dict(sample_project)["project"]["disc"]["video_format"] == "1080"

    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["video_format"] = "1080p"
        with pytest.raises(ProjectFormatError, match=re.escape("disc.video_format")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    def test_the_only_change_to_the_envelope_of_a_1080_project_is_the_key(
        self, sample_project: Project
    ) -> None:
        """What 1.1 wrote of a 1080 disc is what 1.2 writes, but for the format and the size."""
        old = as_schema_4_with_the_old_key(sample_project)["project"]["disc"]
        new = project_to_dict(sample_project)["project"]["disc"]
        assert {key: value for key, value in old.items() if key != "menu_resolution"} == {
            key: value for key, value in new.items() if key != "video_format"
        }
        assert old["menu_resolution"] == "1920x1080" and new["video_format"] == "1080"


class TestTheAc3BitRate:
    """``disc.ac3_bit_rate``: part of schema 5 like the video format, optional, automatic when
    absent, so that a file written before it compiles to the disc it always made (no bump).
    """

    def test_no_schema_of_its_own(self) -> None:
        """It came with schema 5 and no bump of its own (schemas 6 and 7 came after it)."""
        assert Project.SCHEMA_VERSION >= 5
        assert {1, 2, 3, 4} <= set(project_io._MIGRATIONS)

    def test_a_new_project_is_automatic(self) -> None:
        assert Project.new().disc.ac3_bit_rate is Ac3BitRate.AUTO

    def test_a_file_without_the_key_is_automatic(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """What 1.1 wrote (schema 4), what 1.2 wrote, and a schema 5 file made by hand."""
        for schema in (4, 5):
            data = project_to_dict(sample_project)
            data["schema_version"] = schema
            del data["project"]["disc"]["ac3_bit_rate"]
            if schema == 4:
                for title in data["project"]["titles"]:
                    del title["deinterlace"]
            loaded = load_project(written(data, tmp_path / f"v{schema}.bdstyler"))
            assert loaded.disc.ac3_bit_rate is Ac3BitRate.AUTO
            assert project_from_dict(data) == sample_project  # and nothing else is changed

    @pytest.mark.parametrize("rate", list(Ac3BitRate))
    def test_each_choice_survives_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, rate: Ac3BitRate
    ) -> None:
        sample_project.disc.ac3_bit_rate = rate
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["ac3_bit_rate"] == rate.value
        assert load_project(path).disc.ac3_bit_rate is rate
        save_project(load_project(path), path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_automatic_says_so_in_the_file(self, sample_project: Project) -> None:
        assert project_to_dict(sample_project)["project"]["disc"]["ac3_bit_rate"] == "auto"

    @pytest.mark.parametrize("value", ["999", "768", "0", 384, None, "384k", "AUTO"])
    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["ac3_bit_rate"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("disc.ac3_bit_rate")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestTheSoundOfATrack:
    """``audio_mode`` of a track and what the analysis reads of its sound: part of schema 5 like
    the other fields of 1.3, optional, so that a file written before them is the disc it was.
    """

    @pytest.fixture
    def analyzed(self, sample_project: Project) -> Project:
        film = sample_project.titles[0]
        film.media = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=60_000,
            audio=[
                AudioStreamInfo(
                    index=1,
                    codec="flac",
                    channels=6,
                    bit_depth=24,
                    channel_layout="5.1(side)",
                    sample_rate=96_000,
                )
            ],
        )
        film.audio_tracks = [TrackSelection(stream_index=1, audio_mode=AudioMode.KEEP)]
        return sample_project

    def test_no_schema_of_its_own(self) -> None:
        """It came with schema 5 and no bump of its own (schemas 6 and 7 came after it)."""
        assert Project.SCHEMA_VERSION >= 5
        assert {1, 2, 3, 4} <= set(project_io._MIGRATIONS)

    def test_a_new_track_is_automatic(self) -> None:
        assert TrackSelection(stream_index=1).audio_mode is AudioMode.AUTO

    def test_the_choice_and_the_analysis_survive_a_save_and_a_load(
        self, analyzed: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(analyzed, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        film = data["project"]["titles"][0]
        assert film["audio_tracks"][0]["audio_mode"] == "keep"
        assert (
            film["media"]["audio"][0]["bit_depth"],
            film["media"]["audio"][0]["channel_layout"],
        ) == (
            24,
            "5.1(side)",
        )
        loaded = load_project(path)
        assert loaded.titles[0].audio_tracks == analyzed.titles[0].audio_tracks
        assert loaded.titles[0].audio_tracks[0].audio_mode is AudioMode.KEEP
        assert loaded.titles[0].media is not None and analyzed.titles[0].media is not None
        assert loaded.titles[0].media.audio == analyzed.titles[0].media.audio
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_file_without_the_keys_is_automatic_and_without_depth(
        self, analyzed: Project, tmp_path: Path
    ) -> None:
        """What 1.1 and 1.2 wrote: a track that is converted, a sound with no depth to read."""
        data = project_to_dict(analyzed)
        film = data["project"]["titles"][0]
        del film["audio_tracks"][0]["audio_mode"]
        del film["media"]["audio"][0]["bit_depth"]
        del film["media"]["audio"][0]["channel_layout"]
        loaded = load_project(written(data, tmp_path / "old.bdstyler"))
        track = loaded.titles[0].audio_tracks[0]
        assert track.audio_mode is AudioMode.AUTO
        stream = loaded.titles[0].media.audio[0]  # type: ignore[union-attr]
        assert (stream.bit_depth, stream.channel_layout) == (None, None)
        assert stream.sample_rate == 96_000  # nothing else is changed

    def test_an_automatic_track_says_so_in_the_file(self, sample_project: Project) -> None:
        sample_project.titles[0].audio_tracks = [TrackSelection(stream_index=1)]
        film = project_to_dict(sample_project)["project"]["titles"][0]
        assert film["audio_tracks"][0]["audio_mode"] == "auto"

    @pytest.mark.parametrize("value", ["lossless", "KEEP", "", 1, None, True])
    def test_a_wrong_value_is_reported_with_its_place(
        self, analyzed: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(analyzed)
        data["project"]["titles"][0]["audio_tracks"][0]["audio_mode"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("audio_mode")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    @pytest.mark.parametrize(
        ("key", "value"), [("bit_depth", "24"), ("bit_depth", 24.5), ("channel_layout", 51)]
    )
    def test_a_wrong_analysis_is_reported_with_its_place(
        self, analyzed: Project, tmp_path: Path, key: str, value: object
    ) -> None:
        data = project_to_dict(analyzed)
        data["project"]["titles"][0]["media"]["audio"][0][key] = value
        with pytest.raises(ProjectFormatError, match=re.escape(key)):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestTheLoudness:
    """``disc.normalize_loudness``: part of schema 5 like the other fields of 1.3, optional, off
    when absent, so that a file written before it compiles to the disc it always made (no bump).
    """

    def test_no_schema_of_its_own(self) -> None:
        """It came with schema 5 and no bump of its own (schemas 6 and 7 came after it)."""
        assert Project.SCHEMA_VERSION >= 5
        assert {1, 2, 3, 4} <= set(project_io._MIGRATIONS)

    def test_a_new_project_is_not_normalized(self) -> None:
        assert DiscSettings().normalize_loudness is False
        assert Project.new().disc.normalize_loudness is False

    def test_a_file_without_the_key_is_not_normalized(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """What 1.1 wrote (schema 4), what 1.2 wrote, and a schema 5 file made by hand."""
        for schema in (4, 5):
            data = project_to_dict(sample_project)
            data["schema_version"] = schema
            del data["project"]["disc"]["normalize_loudness"]
            if schema == 4:
                for title in data["project"]["titles"]:
                    del title["deinterlace"]
            loaded = load_project(written(data, tmp_path / f"v{schema}.bdstyler"))
            assert loaded.disc.normalize_loudness is False
            assert project_from_dict(data) == sample_project  # and nothing else is changed

    @pytest.mark.parametrize("value", [True, False])
    def test_each_choice_survives_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, value: bool
    ) -> None:
        sample_project.disc.normalize_loudness = value
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["normalize_loudness"] is value
        assert load_project(path).disc.normalize_loudness is value
        save_project(load_project(path), path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_disc_that_is_not_normalized_says_so_in_the_file(
        self, sample_project: Project
    ) -> None:
        disc = project_to_dict(sample_project)["project"]["disc"]
        assert disc["normalize_loudness"] is False

    @pytest.mark.parametrize("value", [1, 0, "true", "yes", "on", "", None, 1.0, [True]])
    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["normalize_loudness"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("disc.normalize_loudness")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    def test_the_other_settings_of_the_disc_are_not_touched_by_it(
        self, sample_project: Project
    ) -> None:
        before = project_to_dict(sample_project)["project"]["disc"]
        sample_project.disc.normalize_loudness = True
        after = project_to_dict(sample_project)["project"]["disc"]
        assert {key: value for key, value in after.items() if key != "normalize_loudness"} == {
            key: value for key, value in before.items() if key != "normalize_loudness"
        }


def rewritten(path: Path, **replaced: Any) -> Path:
    """The template ``path`` with some keys of its ``template.json`` replaced (a copy)."""
    target = path.with_name("changed.bdtemplate")
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as copy_:
        for name in source.namelist():
            content = source.read(name)
            if name == "template.json":
                content = json.dumps({**json.loads(content), **replaced}).encode()
            copy_.writestr(name, content)
    return target


@pytest.fixture
def movie() -> Project:
    """A project made from a template (no file of its own) with a title that is not deinterlaced."""
    project = get_template("movie").build("gold")
    project.titles = [Title(name="Film", deinterlace=Deinterlace.OFF)]
    return project


class TestTemplates:
    def test_a_template_is_written_at_the_current_schema_and_a_newer_one_is_refused(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            written_schema = json.loads(archive.read("template.json"))["schema_version"]
        assert written_schema == Project.SCHEMA_VERSION
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(rewritten(path, schema_version=Project.SCHEMA_VERSION + 1))

    def test_a_template_keeps_its_titles_empty_so_the_choice_is_not_carried(
        self, movie: Project, tmp_path: Path
    ) -> None:
        """Like the encoding: a template holds slots, the way a title is encoded is the user's."""
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        kept = read_template(path).project
        assert [title.name for title in kept.titles] == ["Film"]
        assert [title.deinterlace for title in kept.titles] == [Deinterlace.AUTO]

    def test_a_template_keeps_the_format_of_its_disc(self, movie: Project, tmp_path: Path) -> None:
        movie.disc.video_format = VideoFormat.HD_720
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            written_disc = json.loads(archive.read("template.json"))["project"]["disc"]
        assert written_disc["video_format"] == "720"
        assert read_template(path).project.disc.video_format is VideoFormat.HD_720

    def test_a_template_does_not_carry_the_ac3_bit_rate(
        self, movie: Project, tmp_path: Path
    ) -> None:
        """Like the frame rate and the quality: the sound of a disc is the user's, not a look."""
        movie.disc.ac3_bit_rate = Ac3BitRate.K384
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        assert read_template(path).project.disc.ac3_bit_rate is Ac3BitRate.AUTO

    def test_a_template_does_not_carry_the_loudness(self, movie: Project, tmp_path: Path) -> None:
        """Like the bit rate: whether the sound is brought to one level is the user's choice of
        a disc, not a look, and a template read with it set (by hand) is read without.
        """
        movie.disc.normalize_loudness = True
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        assert read_template(path).project.disc.normalize_loudness is False
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read("template.json"))
        assert data["project"]["disc"]["normalize_loudness"] is False
        data["project"]["disc"]["normalize_loudness"] = True
        assert (
            read_template(rewritten(path, project=data["project"])).project.disc.normalize_loudness
            is False
        )
