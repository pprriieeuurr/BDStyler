"""Schema 15 of the project file: what release 2.11.0 adds (issues 12, 14, 15 and 21).

A button that plays several titles in a row or resumes a film, sound and subtitles chosen by their
language, and the slideshow of photos of a title. A release that reads no further than schema 14
would open such a project, ignore these and save it again without them. Hence the new schema, so
that it refuses the file instead. Each feature tests its own fields.
"""

from __future__ import annotations

import pytest

from bdstyler.core import project_io
from bdstyler.core.project_io import ProjectFormatError, project_from_dict, project_to_dict
from bdstyler.models import Project


def test_a_project_is_saved_at_schema_15(sample_project: Project) -> None:
    assert Project.SCHEMA_VERSION == 15
    assert project_to_dict(sample_project)["schema_version"] == 15


def test_a_file_of_schema_14_loads_as_it_was(sample_project: Project) -> None:
    data = project_to_dict(sample_project)
    data["schema_version"] = 14
    assert project_from_dict(data) == sample_project


def test_the_releases_before_refuse_the_file(
    sample_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = project_to_dict(sample_project)
    monkeypatch.setattr(Project, "SCHEMA_VERSION", 14)
    with pytest.raises(ProjectFormatError, match="plus récente") as refused:
        project_from_dict(data)
    assert "jusqu'au schéma 14" in str(refused.value)


def test_the_text_of_the_module_says_what_schema_15_holds() -> None:
    text = " ".join((project_io.__doc__ or "").split())
    assert "Schema 15 adds what release 2.11.0 brings" in text
    assert f'"schema_version": {Project.SCHEMA_VERSION}' in text
