"""Schema 6 of the project file: the look of the subtitles, and what became of schema 5.

Version 1.4 and the ones before it read a project with the fields they know and write only those:
a disc set to a thick outline, or a subtitle track that has a color of its own, would come back
without the choice when such a version saved the file again. Hence the new schema, so that they
refuse a file of release 1.5 instead (the one bump of the release: the fields that its other
issues add are optional with a default and reuse it).

Release 2.0 keeps all of it and writes schema 7, which adds the effects of the menus and the
shapes turned by any angle (``test_schema_effects.py``): a file of release 1.5 or 1.6 is schema 6,
and what a save writes now is ``Project.SCHEMA_VERSION``.

Here, the outline and the margin of the subtitles of the disc (``disc.subtitle_outline``,
``disc.subtitle_margin``), the box behind them (``disc.subtitle_box``) and the family of their font
(``disc.subtitle_font``), and the color and the size that a subtitle track may have of its own
(``color`` and ``size`` of ``titles[].subtitle_tracks[]``): optional, the look that every disc had
until then without them; and the time offset of a subtitle track (``offset_ms`` of the same
tracks), optional too: 0, which shows a track as the file or the video says.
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
    DiscSettings,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    to_jsonable,
)

NEW_KEYS = ("subtitle_outline", "subtitle_margin")
#: Every field that schema 6 adds to the settings of the disc: the two lists, the box and the font.
ALL_KEYS = (*NEW_KEYS, "subtitle_box", "subtitle_font")


def as_schema_5(project: Project) -> dict[str, Any]:
    """The envelope that release 1.4 wrote for ``project``: schema 5, none of the keys of 1.5."""
    data = project_to_dict(project)
    data["schema_version"] = 5
    for key in ALL_KEYS:
        del data["project"]["disc"][key]
    for title in data["project"]["titles"]:
        for track in title["subtitle_tracks"]:
            del track["color"], track["size"], track["offset_ms"], track["forced"]
            del track["keep_styles"]
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestVersion:
    def test_every_older_schema_migrates(self) -> None:
        """A bump without its migration would make every file of schema 5 unreadable."""
        assert Project.SCHEMA_VERSION >= 6
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))

    def test_the_migration_from_5_changes_nothing(self, sample_project: Project) -> None:
        payload = to_jsonable(sample_project)
        assert project_io._MIGRATIONS[5](copy.deepcopy(payload)) == payload

    def test_a_saved_file_says_the_current_schema(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == (
            Project.SCHEMA_VERSION
        )

    def test_a_project_that_uses_none_of_the_new_fields_still_says_the_current_schema(
        self, tmp_path: Path
    ) -> None:
        """The version is that of the release, not of what a project uses: the saved file of a
        default disc is refused by 1.4 as well, and that is the safe direction.
        """
        path = tmp_path / "p.bdstyler"
        save_project(Project.new("Démo"), path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["schema_version"] == Project.SCHEMA_VERSION


class TestSchema5Files:
    def test_a_schema_5_file_loads_with_the_look_that_every_disc_had(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_5(sample_project), tmp_path / "v1_4.bdstyler")
        loaded = load_project(path)
        assert loaded.disc.subtitle_outline is SubtitleOutline.NORMAL
        assert loaded.disc.subtitle_margin is SubtitleMargin.NORMAL
        assert loaded.disc.subtitle_box is False
        assert loaded.disc.subtitle_font == ""
        assert project_from_dict(as_schema_5(sample_project)) == sample_project  # nothing else

    def test_a_schema_5_file_is_saved_again_as_the_current_schema_with_every_key(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_5(sample_project), tmp_path / "v1_4.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["subtitle_outline"] == "normal"
        assert data["project"]["disc"]["subtitle_margin"] == "normal"
        assert data["project"]["disc"]["subtitle_box"] is False
        assert data["project"]["disc"]["subtitle_font"] == ""

    def test_a_schema_5_file_that_has_the_keys_anyway_keeps_them(
        self, sample_project: Project
    ) -> None:
        """What a hand edit may do: the migration does not wipe a field that is there."""
        sample_project.disc.subtitle_outline = SubtitleOutline.THICK
        sample_project.disc.subtitle_box = True
        data = project_to_dict(sample_project)
        data["schema_version"] = 5
        loaded = project_from_dict(data)
        assert loaded.disc.subtitle_outline is SubtitleOutline.THICK
        assert loaded.disc.subtitle_box is True

    def test_a_file_without_the_keys_is_the_usual_look(self, sample_project: Project) -> None:
        """The fields are optional: a file written by hand, or by a tool, without them."""
        data = project_to_dict(sample_project)
        for key in ALL_KEYS:
            del data["project"]["disc"][key]
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert project_from_dict(data) == sample_project

    def test_a_schema_4_file_goes_through_every_migration(self, sample_project: Project) -> None:
        data = as_schema_5(sample_project)
        data["schema_version"] = 4
        for title in data["project"]["titles"]:
            del title["deinterlace"]
        assert project_from_dict(data) == sample_project

    def test_a_new_project_has_the_usual_look(self) -> None:
        for disc in (DiscSettings(), Project.new().disc):
            assert disc.subtitle_outline is SubtitleOutline.NORMAL
            assert disc.subtitle_margin is SubtitleMargin.NORMAL
            assert disc.subtitle_box is False
            assert disc.subtitle_font == ""


class TestTheChoiceIsKept:
    @pytest.mark.parametrize(
        ("outline", "margin"),
        [
            (SubtitleOutline.THICK, SubtitleMargin.HIGH),
            (SubtitleOutline.THIN, SubtitleMargin.LOW),
            (SubtitleOutline.THICK, SubtitleMargin.NORMAL),
            (SubtitleOutline.NORMAL, SubtitleMargin.LOW),
        ],
    )
    def test_each_choice_survives_a_save_and_a_load(
        self,
        sample_project: Project,
        tmp_path: Path,
        outline: SubtitleOutline,
        margin: SubtitleMargin,
    ) -> None:
        sample_project.disc.subtitle_outline = outline
        sample_project.disc.subtitle_margin = margin
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["subtitle_outline"] == outline.value
        assert data["project"]["disc"]["subtitle_margin"] == margin.value
        loaded = load_project(path)
        assert (loaded.disc.subtitle_outline, loaded.disc.subtitle_margin) == (outline, margin)
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_the_other_settings_of_the_disc_are_not_touched_by_them(
        self, sample_project: Project
    ) -> None:
        before = project_to_dict(sample_project)["project"]["disc"]
        sample_project.disc.subtitle_outline = SubtitleOutline.THICK
        sample_project.disc.subtitle_margin = SubtitleMargin.HIGH
        after = project_to_dict(sample_project)["project"]["disc"]
        changed = {key for key in after if after[key] != before[key]}
        assert changed == set(NEW_KEYS)

    @pytest.mark.parametrize("key", NEW_KEYS)
    @pytest.mark.parametrize("value", ["huge", "", None, 1, True, ["thin"], "Thick"])
    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path, key: str, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"][key] = value
        with pytest.raises(ProjectFormatError, match=re.escape(f"disc.{key}")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestTheBox:
    """The box behind the subtitles (EXPERIMENTAL): a boolean, off without it."""

    @pytest.mark.parametrize("value", [False, True])
    def test_the_choice_survives_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, value: bool
    ) -> None:
        sample_project.disc.subtitle_box = value
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["subtitle_box"] is value  # a JSON boolean, not a word
        loaded = load_project(path)
        assert loaded.disc.subtitle_box is value
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_the_other_settings_of_the_disc_are_not_touched_by_it(
        self, sample_project: Project
    ) -> None:
        before = project_to_dict(sample_project)["project"]["disc"]
        sample_project.disc.subtitle_box = True
        after = project_to_dict(sample_project)["project"]["disc"]
        assert {key for key in after if after[key] != before[key]} == {"subtitle_box"}

    @pytest.mark.parametrize("value", ["yes", "", None, 1, 0, "true", "on", ["x"], 1.0])
    def test_a_value_that_is_not_a_boolean_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["subtitle_box"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("disc.subtitle_box")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    def test_release_1_4_refuses_a_file_that_holds_a_box(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What 1.4 would drop in silence when it saved the file again, it refuses to open."""
        sample_project.disc.subtitle_box = True
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 5)
        with pytest.raises(ProjectFormatError, match="plus récente"):
            load_project(path)


class TestTheFont:
    """The family of the font of the subtitles: a text, empty for the usual font of the machine."""

    @pytest.mark.parametrize("family", ["", "Arial", "Noto Sans CJK JP", "Zapfino ✓", "  spaced  "])
    def test_the_choice_survives_a_save_and_a_load_as_it_is(
        self, sample_project: Project, tmp_path: Path, family: str
    ) -> None:
        sample_project.disc.subtitle_font = family
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["subtitle_font"] == family  # kept, not tidied
        loaded = load_project(path)
        assert loaded.disc.subtitle_font == family
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_family_that_no_machine_here_has_is_kept_all_the_same(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """A project moved to another computer keeps the choice that the first one made."""
        sample_project.disc.subtitle_font = "Garamond Premier Pro"
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert load_project(path).disc.subtitle_font == "Garamond Premier Pro"

    def test_the_other_settings_of_the_disc_are_not_touched_by_it(
        self, sample_project: Project
    ) -> None:
        before = project_to_dict(sample_project)["project"]["disc"]
        sample_project.disc.subtitle_font = "Arial"
        after = project_to_dict(sample_project)["project"]["disc"]
        assert {key for key in after if after[key] != before[key]} == {"subtitle_font"}

    @pytest.mark.parametrize("value", [None, 1, 0, True, ["Arial"], {"a": 1}, 1.5])
    def test_a_value_that_is_not_a_text_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["subtitle_font"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("disc.subtitle_font")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    def test_release_1_4_refuses_a_file_that_holds_a_font(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What 1.4 would drop in silence when it saved the file again, it refuses to open."""
        sample_project.disc.subtitle_font = "Arial"
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 5)
        with pytest.raises(ProjectFormatError, match="plus récente"):
            load_project(path)


class TestTheLookOfATrack:
    """``SubtitleTrack.color`` and ``size``: the look of one track in place of the disc's."""

    @pytest.fixture
    def project(self, sample_project: Project) -> Project:
        """The sample, its first title with three subtitle tracks, the second one has a look."""
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="fre"),
            SubtitleTrack(path=Path("film.en.srt"), language="eng"),
            SubtitleTrack(path=Path("film.de.srt"), language="ger"),
        ]
        return sample_project

    def tracks(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        return list(data["project"]["titles"][0]["subtitle_tracks"])

    def test_a_track_has_the_look_of_the_disc_by_default_and_the_file_says_null(
        self, project: Project
    ) -> None:
        assert [(t.color, t.size) for t in project.titles[0].subtitle_tracks] == [(None, None)] * 3
        assert [(t["color"], t["size"]) for t in self.tracks(project_to_dict(project))] == [
            (None, None)
        ] * 3

    def test_a_look_survives_a_save_and_a_load(self, project: Project, tmp_path: Path) -> None:
        project.titles[0].subtitle_tracks[1].color = SubtitleColor.YELLOW
        project.titles[0].subtitle_tracks[1].size = SubtitleSize.LARGE
        project.titles[0].subtitle_tracks[2].size = SubtitleSize.SMALL
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert [(t["color"], t["size"]) for t in self.tracks(saved)] == [
            (None, None),
            ("yellow", "large"),
            (None, "small"),
        ]
        loaded = load_project(path)
        assert [(t.color, t.size) for t in loaded.titles[0].subtitle_tracks] == [
            (None, None),
            (SubtitleColor.YELLOW, SubtitleSize.LARGE),
            (None, SubtitleSize.SMALL),
        ]
        save_project(loaded, path)  # the second save writes what the first wrote
        assert json.loads(path.read_text(encoding="utf-8")) == saved

    def test_the_other_fields_of_the_track_are_not_touched_by_the_look(
        self, project: Project
    ) -> None:
        before = project_to_dict(project)
        project.titles[0].subtitle_tracks[0].color = SubtitleColor.WHITE
        after = project_to_dict(project)
        track = self.tracks(after)[0]
        assert {k for k in track if track[k] != self.tracks(before)[0][k]} == {"color"}
        assert self.tracks(after)[1:] == self.tracks(before)[1:]

    def test_a_schema_5_file_loads_with_no_look_of_its_own(self, project: Project) -> None:
        data = as_schema_5(project)
        assert all("color" not in t and "size" not in t for t in self.tracks(data))
        loaded = project_from_dict(data)
        assert [(t.color, t.size) for t in loaded.titles[0].subtitle_tracks] == [(None, None)] * 3
        assert loaded == project

    def test_a_schema_5_file_is_saved_again_with_the_keys(self, project: Project) -> None:
        saved = project_to_dict(project_from_dict(as_schema_5(project)))
        assert saved["schema_version"] == Project.SCHEMA_VERSION
        assert all(t["color"] is None and t["size"] is None for t in self.tracks(saved))

    @pytest.mark.parametrize(("key", "value"), [("color", "red"), ("size", "huge")])
    def test_a_value_that_does_not_exist_is_reported_with_its_place(
        self, project: Project, tmp_path: Path, key: str, value: str
    ) -> None:
        data = project_to_dict(project)
        data["project"]["titles"][0]["subtitle_tracks"][1][key] = value
        with pytest.raises(ProjectFormatError, match=re.escape(f"subtitle_tracks[1].{key}")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    @pytest.mark.parametrize("value", [1, True, ["white"], {"a": 1}, 1.5])
    def test_a_value_that_is_not_a_text_is_reported_with_its_place(
        self, project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(project)
        data["project"]["titles"][0]["subtitle_tracks"][2]["color"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("subtitle_tracks[2].color")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    def test_release_1_4_refuses_a_file_that_holds_a_look_of_a_track(
        self, project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What 1.4 would drop in silence when it saved the file again, it refuses to open."""
        project.titles[0].subtitle_tracks[1].color = SubtitleColor.YELLOW
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 5)
        with pytest.raises(ProjectFormatError, match="plus récente"):
            load_project(path)


class TestTheOffset:
    """``SubtitleTrack.offset_ms``: the time shift of one track, in whole milliseconds."""

    @pytest.fixture
    def project(self, sample_project: Project) -> Project:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="fre"),
            SubtitleTrack(path=Path("film.en.srt"), language="eng"),
            SubtitleTrack(path=Path("film.de.srt"), language="ger"),
        ]
        return sample_project

    def tracks(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        return list(data["project"]["titles"][0]["subtitle_tracks"])

    def test_a_track_is_not_shifted_by_default_and_the_file_says_zero(
        self, project: Project
    ) -> None:
        assert [t.offset_ms for t in project.titles[0].subtitle_tracks] == [0, 0, 0]
        assert [t["offset_ms"] for t in self.tracks(project_to_dict(project))] == [0, 0, 0]

    def test_a_file_saved_before_the_offset_existed_loads_with_none(
        self, project: Project, tmp_path: Path
    ) -> None:
        """Schema 6 was already the one of the file when #9 added the field: no migration."""
        data = project_to_dict(project)
        for track in self.tracks(data):
            del track["offset_ms"]
        loaded = load_project(written(data, tmp_path / "before.bdstyler"))
        assert [t.offset_ms for t in loaded.titles[0].subtitle_tracks] == [0, 0, 0]
        assert project_from_dict(data) == project

    def test_an_offset_survives_a_save_and_a_load(self, project: Project, tmp_path: Path) -> None:
        project.titles[0].subtitle_tracks[0].offset_ms = -1500
        project.titles[0].subtitle_tracks[2].offset_ms = 2500
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["schema_version"] == Project.SCHEMA_VERSION
        assert [t["offset_ms"] for t in self.tracks(saved)] == [-1500, 0, 2500]
        loaded = load_project(path)
        assert [t.offset_ms for t in loaded.titles[0].subtitle_tracks] == [-1500, 0, 2500]
        save_project(loaded, path)  # the second save writes what the first wrote
        assert json.loads(path.read_text(encoding="utf-8")) == saved

    def test_the_other_fields_of_the_track_are_not_touched_by_the_offset(
        self, project: Project
    ) -> None:
        before = project_to_dict(project)
        project.titles[0].subtitle_tracks[1].offset_ms = 40
        after = project_to_dict(project)
        track = self.tracks(after)[1]
        assert {k for k in track if track[k] != self.tracks(before)[1][k]} == {"offset_ms"}
        assert self.tracks(after)[0] == self.tracks(before)[0]
        assert self.tracks(after)[2] == self.tracks(before)[2]

    def test_a_schema_5_file_loads_with_no_offset(self, project: Project) -> None:
        data = as_schema_5(project)
        assert all("offset_ms" not in t for t in self.tracks(data))
        assert [t.offset_ms for t in project_from_dict(data).titles[0].subtitle_tracks] == [0] * 3

    @pytest.mark.parametrize("value", [-3_600_000, 3_600_000, 0, 1])
    def test_the_bounds_are_an_hour_either_way(
        self, project: Project, tmp_path: Path, value: int
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[1]["offset_ms"] = value
        loaded = load_project(written(data, tmp_path / "x.bdstyler"))
        assert loaded.titles[0].subtitle_tracks[1].offset_ms == value

    def test_a_decimal_that_is_a_whole_number_is_read_as_one(
        self, project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[1]["offset_ms"] = 3.0
        loaded = load_project(written(data, tmp_path / "x.bdstyler"))
        offset = loaded.titles[0].subtitle_tracks[1].offset_ms
        assert offset == 3
        assert isinstance(offset, int)
        assert not isinstance(offset, bool)

    @pytest.mark.parametrize("value", ["1500", None, True, False, 1.5, [1], {"a": 1}])
    def test_a_value_that_is_not_a_whole_number_is_reported_with_its_place(
        self, project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[1]["offset_ms"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("subtitle_tracks[1].offset_ms")):
            load_project(written(data, tmp_path / "x.bdstyler"))

    @pytest.mark.parametrize("value", [3_600_001, -3_600_001, 10**9])
    def test_a_number_out_of_range_is_reported_with_the_track_and_the_field(
        self, project: Project, tmp_path: Path, value: int
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[2]["offset_ms"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("subtitle_tracks[2]")) as refused:
            load_project(written(data, tmp_path / "x.bdstyler"))
        assert "offset_ms" in str(refused.value)
        assert "3600000" in str(refused.value)

    def test_a_track_cannot_be_made_with_a_wrong_offset(self) -> None:
        for value in (3_600_001, -3_600_001, True, 1.5, "1"):
            with pytest.raises(ValueError, match="offset_ms"):
                SubtitleTrack(path=Path("a.srt"), offset_ms=value)  # type: ignore[arg-type]


class TestTheForcedFlag:
    """``SubtitleTrack.forced``: the track is written flagged as forced (EXPERIMENTAL)."""

    @pytest.fixture
    def project(self, sample_project: Project) -> Project:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="fre"),
            SubtitleTrack(path=Path("film.forced.en.srt"), language="eng", forced=True),
            SubtitleTrack(path=Path("film.de.srt"), language="ger"),
        ]
        return sample_project

    def tracks(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        return list(data["project"]["titles"][0]["subtitle_tracks"])

    def test_a_track_is_not_forced_by_default_and_the_file_says_so(self) -> None:
        assert SubtitleTrack(path=Path("a.srt")).forced is False

    def test_a_file_saved_before_the_flag_existed_loads_with_none(
        self, project: Project, tmp_path: Path
    ) -> None:
        """Schema 6 was already the one of the file when #9 added the field: no migration."""
        data = project_to_dict(project)
        assert data["schema_version"] == Project.SCHEMA_VERSION
        for track in self.tracks(data):
            del track["forced"]
        loaded = load_project(written(data, tmp_path / "before.bdstyler"))
        assert [t.forced for t in loaded.titles[0].subtitle_tracks] == [False] * 3
        assert project_from_dict(data).titles[0].subtitle_tracks[1] == SubtitleTrack(
            path=Path("film.forced.en.srt"), language="eng"
        )

    def test_a_flag_survives_a_save_and_a_load(self, project: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["schema_version"] == Project.SCHEMA_VERSION
        assert [t["forced"] for t in self.tracks(saved)] == [False, True, False]
        loaded = load_project(path)
        assert [t.forced for t in loaded.titles[0].subtitle_tracks] == [False, True, False]
        save_project(loaded, path)  # the second save writes what the first wrote
        assert json.loads(path.read_text(encoding="utf-8")) == saved

    def test_the_other_fields_of_the_track_are_not_touched_by_the_flag(
        self, project: Project
    ) -> None:
        before = project_to_dict(project)
        project.titles[0].subtitle_tracks[2].forced = True
        after = project_to_dict(project)
        track = self.tracks(after)[2]
        assert {k for k in track if track[k] != self.tracks(before)[2][k]} == {"forced"}

    def test_a_schema_5_file_loads_without_it(self, project: Project) -> None:
        data = as_schema_5(project)
        assert all("forced" not in t for t in self.tracks(data))
        assert [t.forced for t in project_from_dict(data).titles[0].subtitle_tracks] == [False] * 3

    @pytest.mark.parametrize("value", ["yes", "true", 1, 0, None, 1.0, [True], {"a": 1}])
    def test_a_value_that_is_not_a_boolean_is_reported_with_its_place(
        self, project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[1]["forced"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("subtitle_tracks[1].forced")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestKeepStyles:
    """``SubtitleTrack.keep_styles``: an ASS or SSA track keeps the colors and the places of its
    file or stream (EXPERIMENTAL)."""

    @pytest.fixture
    def project(self, sample_project: Project) -> Project:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="fre"),
            SubtitleTrack(path=Path("film.styled.ass"), language="eng", keep_styles=True),
            SubtitleTrack(path=Path("film.de.srt"), language="ger"),
        ]
        return sample_project

    def tracks(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        return list(data["project"]["titles"][0]["subtitle_tracks"])

    def test_a_track_does_not_keep_its_styles_by_default(self) -> None:
        assert SubtitleTrack(path=Path("a.ass")).keep_styles is False

    def test_a_file_saved_before_the_choice_existed_loads_with_none(
        self, project: Project, tmp_path: Path
    ) -> None:
        """Schema 6 was already the one of the file when #9 added the field: no migration."""
        data = project_to_dict(project)
        assert data["schema_version"] == Project.SCHEMA_VERSION
        for track in self.tracks(data):
            del track["keep_styles"]
        loaded = load_project(written(data, tmp_path / "before.bdstyler"))
        assert [t.keep_styles for t in loaded.titles[0].subtitle_tracks] == [False] * 3
        assert project_from_dict(data).titles[0].subtitle_tracks[1] == SubtitleTrack(
            path=Path("film.styled.ass"), language="eng"
        )

    def test_the_choice_survives_a_save_and_a_load(self, project: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["schema_version"] == Project.SCHEMA_VERSION
        assert [t["keep_styles"] for t in self.tracks(saved)] == [False, True, False]
        loaded = load_project(path)
        assert [t.keep_styles for t in loaded.titles[0].subtitle_tracks] == [False, True, False]
        save_project(loaded, path)  # the second save writes what the first wrote
        assert json.loads(path.read_text(encoding="utf-8")) == saved

    def test_the_other_fields_of_the_track_are_not_touched_by_the_choice(
        self, project: Project
    ) -> None:
        before = project_to_dict(project)
        project.titles[0].subtitle_tracks[2].keep_styles = True
        after = project_to_dict(project)
        track = self.tracks(after)[2]
        assert {k for k in track if track[k] != self.tracks(before)[2][k]} == {"keep_styles"}

    def test_a_schema_5_file_loads_without_it(self, project: Project) -> None:
        data = as_schema_5(project)
        assert all("keep_styles" not in t for t in self.tracks(data))
        loaded = project_from_dict(data).titles[0].subtitle_tracks
        assert [t.keep_styles for t in loaded] == [False] * 3

    @pytest.mark.parametrize("value", ["yes", "true", 1, 0, None, 1.0, [True], {"a": 1}])
    def test_a_value_that_is_not_a_boolean_is_reported_with_its_place(
        self, project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(project)
        self.tracks(data)[1]["keep_styles"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("subtitle_tracks[1].keep_styles")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestNewerFiles:
    def test_the_next_schema_is_refused(self, sample_project: Project) -> None:
        data = project_to_dict(sample_project)
        data["schema_version"] = Project.SCHEMA_VERSION + 1
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"schéma {Project.SCHEMA_VERSION + 1}" in str(refused.value)
        assert f"jusqu'au schéma {Project.SCHEMA_VERSION}" in str(refused.value)

    @pytest.mark.parametrize("known", [5, 6])
    def test_an_earlier_release_refuses_what_this_one_saves(
        self, sample_project: Project, monkeypatch: pytest.MonkeyPatch, known: int
    ) -> None:
        """Release 1.4 knows schema 5 at most, releases 1.5 and 1.6 schema 6: none must open a file
        that holds a look or an effect that it would drop when it saved the project again.
        """
        sample_project.disc.subtitle_outline = SubtitleOutline.THICK
        data = project_to_dict(sample_project)
        saved = Project.SCHEMA_VERSION
        assert data["schema_version"] == saved
        monkeypatch.setattr(Project, "SCHEMA_VERSION", known)  # what that release says
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"schéma {saved}" in str(refused.value)
        assert f"jusqu'au schéma {known}" in str(refused.value)


@pytest.fixture
def movie() -> Project:
    """A project made from a template (no file of its own)."""
    return get_template("movie").build("gold")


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


class TestTemplates:
    def test_a_template_is_written_at_the_current_schema_and_the_next_one_is_refused(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            written_at = json.loads(archive.read("template.json"))["schema_version"]
        assert written_at == Project.SCHEMA_VERSION
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(rewritten(path, schema_version=Project.SCHEMA_VERSION + 1))

    def test_release_1_4_refuses_a_template_of_release_1_5(
        self, movie: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 5)
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(path)
