"""The video format of a disc (1080 or 720): the enumeration, the field of the disc settings, how
the project file keeps it, and what an older file that has the old ``menu_resolution`` key does.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.models import (
    DiscSettings,
    MenuResolution,
    Project,
    VideoFormat,
    from_jsonable,
    to_jsonable,
)


class TestEnumeration:
    def test_values_are_what_the_project_file_and_the_command_line_say(self) -> None:
        assert [fmt.value for fmt in VideoFormat] == ["1080", "720"]

    def test_sizes(self) -> None:
        assert VideoFormat.HD_1080.size == (1920, 1080)
        assert VideoFormat.HD_720.size == (1280, 720)

    def test_the_menus_of_a_format_have_its_size(self) -> None:
        for fmt in VideoFormat:
            assert fmt.menu_resolution.size == fmt.size
        assert VideoFormat.HD_1080.menu_resolution is MenuResolution.HD_1080
        assert VideoFormat.HD_720.menu_resolution is MenuResolution.HD_720

    def test_a_menu_resolution_gives_back_its_format(self) -> None:
        assert MenuResolution.HD_1080.video_format is VideoFormat.HD_1080
        assert MenuResolution.HD_720.video_format is VideoFormat.HD_720
        for resolution in MenuResolution:
            assert resolution.video_format.menu_resolution is resolution

    def test_no_resolution_is_flagged_as_not_burnable_any_more(self) -> None:
        assert not hasattr(MenuResolution.HD_720, "burnable")


class TestDiscSettings:
    def test_a_disc_is_1080_by_default(self) -> None:
        disc = DiscSettings()
        assert disc.video_format is VideoFormat.HD_1080
        assert disc.menu_resolution is MenuResolution.HD_1080

    def test_the_resolution_of_the_menus_follows_the_format(self) -> None:
        disc = DiscSettings(video_format=VideoFormat.HD_720)
        assert disc.menu_resolution is MenuResolution.HD_720
        disc.video_format = VideoFormat.HD_1080
        assert disc.menu_resolution is MenuResolution.HD_1080

    def test_the_resolution_is_read_only(self) -> None:
        with pytest.raises((AttributeError, TypeError)):
            DiscSettings(menu_resolution=MenuResolution.HD_720)  # type: ignore[call-arg]
        disc = DiscSettings()
        with pytest.raises(AttributeError):
            disc.menu_resolution = MenuResolution.HD_720  # type: ignore[misc]


class TestProjectFile:
    def test_it_is_written_with_the_other_settings_and_no_resolution(self) -> None:
        disc = to_jsonable(Project.new().disc)
        assert disc["video_format"] == "1080"
        assert "menu_resolution" not in disc

    def test_a_720_project_survives_a_round_trip(self, tmp_path: Path) -> None:
        project = Project.new("Démo 720")
        project.disc.video_format = VideoFormat.HD_720
        project.menus[0].resolution = MenuResolution.HD_720
        path = tmp_path / "p.bdstyler"
        save_project(project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == 6  # none of its own: 5 for 1.3, 6 for the effects
        assert data["project"]["disc"]["video_format"] == "720"
        assert data["project"]["menus"][0]["resolution"] == "1280x720"
        loaded = load_project(path)
        assert loaded == project
        assert loaded.disc.video_format is VideoFormat.HD_720

    def test_a_file_without_the_key_is_a_1080_disc_and_is_saved_with_it(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        del data["project"]["disc"]["video_format"]
        path = tmp_path / "old.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(path)
        assert loaded.disc.video_format is VideoFormat.HD_1080
        assert loaded.disc == sample_project.disc
        save_project(loaded, path)
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["project"]["disc"]["video_format"] == "1080"

    def test_the_old_resolution_key_is_ignored_and_not_written_back(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """A project of version 1.1 holds ``menu_resolution``; whatever it said, the disc is 1080
        (a 720 one could never be burned) and the key is gone at the next save.
        """
        data = project_to_dict(sample_project)
        del data["project"]["disc"]["video_format"]
        data["project"]["disc"]["menu_resolution"] = "1280x720"
        path = tmp_path / "old.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(path)
        assert loaded.disc.video_format is VideoFormat.HD_1080
        save_project(loaded, path)
        saved = json.loads(path.read_text(encoding="utf-8"))["project"]["disc"]
        assert "menu_resolution" not in saved and saved["video_format"] == "1080"

    @pytest.mark.parametrize("value", ["480", "1080p", "", 720, None, ["720"]])
    def test_a_value_that_is_not_a_format_is_refused_with_its_place(
        self, sample_project: Project, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["video_format"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("disc.video_format")) as refused:
            project_from_dict(data)
        if isinstance(value, str):
            assert "'1080', '720'" in str(refused.value)  # what is accepted

    def test_the_serializer_names_the_field_without_the_project_prefix(self) -> None:
        with pytest.raises(ValueError, match=re.escape("disc.video_format")):
            from_jsonable(Project, {"disc": {"video_format": "480"}})
