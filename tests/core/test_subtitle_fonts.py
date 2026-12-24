"""The font of the subtitles drawn from a text (release 1.5): the family the project names reaches
the style, a family that the machine lacks is announced before the compilation, and only then.

The machine is a fake list of families, never the fonts of the computer that runs the tests: the CI
has DejaVu Sans only.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Collection
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core import pipeline
from bdstyler.core.disc_choices import field_heading
from bdstyler.core.pipeline import CompileSettings, assess, prepare
from bdstyler.core.subtitle_look import font_note, installed, subtitle_style
from bdstyler.models import (
    DiscSettings,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    VideoStreamInfo,
)
from bdstyler.subtitles import SubtitleStyle

from .test_pipeline_subtitles import Writer, menus

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

MACHINE = ("Arial", "DejaVu Sans", "Helvetica [Adobe]", "Liberation Sans")
#: A family that is not on the machine of the tests.
MISSING = "Garamond Premier Pro"


class Machine:
    """A machine whose fonts are these: remembers how often it was asked."""

    def __init__(self, *families: str) -> None:
        self.families = families or MACHINE
        self.asked = 0

    def __call__(self) -> Collection[str]:
        self.asked += 1
        return self.families


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


@pytest.fixture
def drawn(sample_project: Project, srt: Path) -> Project:
    """The sample project, with a subtitle track drawn from a text."""
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    return sample_project


def video_with(*subtitles: SubtitleStreamInfo) -> MediaInfo:
    return MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, duration_ms=3_599_000
        ),
        subtitles=list(subtitles),
    )


def about_the_font(warnings: tuple[str, ...]) -> list[str]:
    return [each for each in warnings if MISSING in each]


class TestInstalled:
    @pytest.mark.parametrize("font", ["Arial", "arial", "ARIAL", "  Arial  ", "dejavu sans"])
    def test_a_family_is_found_whatever_the_case_of_its_letters(self, font: str) -> None:
        assert installed(font, MACHINE)

    @pytest.mark.parametrize(
        "font", ["Helvetica", "helvetica", "Helvetica [Adobe]", "Helvetica [Other]"]
    )
    def test_the_foundry_that_qt_appends_does_not_matter(self, font: str) -> None:
        assert installed(font, MACHINE)  # the machine says "Helvetica [Adobe]"

    def test_the_foundry_of_the_project_does_not_matter_either(self) -> None:
        assert installed("Arial [Monotype]", MACHINE)

    @pytest.mark.parametrize("font", [MISSING, "Arial Black", "Aria", "DejaVu", "Liberation"])
    def test_another_family_is_not_found_even_if_it_starts_alike(self, font: str) -> None:
        assert not installed(font, MACHINE)

    def test_spaces_inside_the_name_are_tidied(self) -> None:
        assert installed("DejaVu   Sans", MACHINE)

    def test_an_empty_machine_has_nothing(self) -> None:
        assert not installed("Arial", ())


class TestTheNote:
    def test_a_family_that_the_machine_has_is_not_announced(self) -> None:
        assert font_note("Arial", True, Machine()) is None

    def test_a_family_that_it_lacks_is_announced_with_its_name(self) -> None:
        note = font_note(MISSING, True, Machine())
        assert note is not None
        assert MISSING in note and "n'est pas installée" in note and "police habituelle" in note

    def test_the_note_is_translated(self, language: None) -> None:
        notes = {}
        for name in ("fr", "en", "de", "es", "it", "pl"):
            i18n.install(name)
            note = font_note(MISSING, True, Machine())
            assert note is not None and MISSING in note and "{" not in note
            notes[name] = note
        assert len(set(notes.values())) == 6
        assert "not installed" in notes["en"]

    def test_the_family_is_judged_as_the_style_will_use_it(self) -> None:
        assert font_note("  arial ", True, Machine()) is None
        note = font_note(f"  {MISSING} ", True, Machine())
        assert note is not None and f"« {MISSING} »" in note

    @pytest.mark.parametrize("font", ["", "   "])
    def test_no_font_is_nothing_to_announce_and_nothing_is_asked(self, font: str) -> None:
        machine = Machine()
        assert font_note(font, True, machine) is None
        assert machine.asked == 0

    def test_a_disc_with_nothing_drawn_from_a_text_asks_nothing(self) -> None:
        machine = Machine()
        assert font_note(MISSING, False, machine) is None
        assert machine.asked == 0

    def test_a_machine_that_cannot_say_announces_nothing(self) -> None:
        assert font_note(MISSING, True, None) is None

    def test_the_machine_is_asked_once(self) -> None:
        machine = Machine()
        font_note(MISSING, True, machine)
        assert machine.asked == 1


class TestTheStyle:
    def test_no_font_is_the_style_of_every_earlier_disc(self) -> None:
        assert subtitle_style(DiscSettings()).font_family == ""
        assert subtitle_style(DiscSettings()) == SubtitleStyle()

    def test_the_family_of_the_project_is_the_family_of_the_style(self) -> None:
        assert subtitle_style(DiscSettings(subtitle_font="Arial")).font_family == "Arial"

    def test_spaces_around_it_are_not_part_of_it(self) -> None:
        assert subtitle_style(DiscSettings(subtitle_font="  Arial \n")).font_family == "Arial"

    def test_the_font_changes_nothing_else_of_the_style(self) -> None:
        plain = subtitle_style(DiscSettings())
        named = subtitle_style(DiscSettings(subtitle_font="Arial"))
        assert named == dataclasses.replace(plain, font_family="Arial")


class TestTheHeading:
    @pytest.mark.parametrize(
        ("name", "heading"),
        [("fr", "Police des sous-titres"), ("en", "Subtitle font"), ("de", "Untertitelschrift")],
    )
    def test_the_font_has_the_title_of_its_undo_step(
        self, language: None, name: str, heading: str
    ) -> None:
        i18n.install(name)
        assert field_heading("subtitle_font") == heading

    def test_a_field_that_is_not_chosen_there_still_has_none(self) -> None:
        with pytest.raises(KeyError):
            field_heading("volume_label")


class TestTheAssessment:
    def test_a_missing_font_is_one_of_the_warnings(self, drawn: Project) -> None:
        drawn.disc.subtitle_font = MISSING
        machine = Machine()
        assessment = assess(drawn, writer=Writer(), fonts=machine)
        note = font_note(MISSING, True, Machine())
        assert note is not None
        assert assessment.warnings.count(note) == 1
        assert note in assessment.all_warnings(draft=True)  # a draft is drawn with the font too
        assert machine.asked == 1

    def test_the_disc_is_told_once_however_many_tracks_there_are(
        self, drawn: Project, srt: Path
    ) -> None:
        drawn.titles[0].subtitle_tracks.append(SubtitleTrack(path=srt, language="eng"))
        drawn.titles[1].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        drawn.disc.subtitle_font = MISSING
        machine = Machine()
        warnings = assess(drawn, writer=Writer(), fonts=machine).warnings
        assert len(about_the_font(warnings)) == 1  # the disc, not each track
        assert machine.asked == 1

    def test_a_font_that_the_machine_has_gives_no_warning(self, drawn: Project) -> None:
        drawn.disc.subtitle_font = "Liberation Sans"
        warnings = assess(drawn, writer=Writer(), fonts=Machine()).warnings
        assert [each for each in warnings if "Liberation Sans" in each] == []

    def test_a_project_without_a_font_never_asks_the_machine(self, drawn: Project) -> None:
        machine = Machine()
        assess(drawn, writer=Writer(), fonts=machine)
        assert machine.asked == 0

    def test_a_caller_that_cannot_say_announces_nothing(self, drawn: Project) -> None:
        drawn.disc.subtitle_font = MISSING
        assert about_the_font(assess(drawn, writer=Writer()).warnings) == []  # no ``fonts``

    def test_a_disc_whose_subtitles_are_not_drawn_does_not_ask(
        self, sample_project: Project
    ) -> None:
        """No subtitle track, or only a PGS track of a video, which is copied as it is."""
        sample_project.disc.subtitle_font = MISSING
        machine = Machine()
        assert about_the_font(assess(sample_project, writer=Writer(), fonts=machine).warnings) == []
        film = sample_project.titles[0]
        film.media = video_with(
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="fre")
        )
        film.subtitle_tracks = [SubtitleTrack(stream_index=4, language="fre")]
        assert about_the_font(assess(sample_project, writer=Writer(), fonts=machine).warnings) == []
        assert machine.asked == 0

    def test_the_pictures_of_a_dvd_or_a_dvb_recording_are_not_drawn_either(
        self, sample_project: Project
    ) -> None:
        """They are converted, with their own colors and letters: a disc that has nothing else
        has no use for the font of the disc, and is not told that it is missing."""
        film = sample_project.titles[0]
        film.media = video_with(
            SubtitleStreamInfo(index=3, codec="dvd_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="dvb_subtitle", language="eng"),
        )
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3, language="fre"),
            SubtitleTrack(stream_index=4, language="eng"),
        ]
        sample_project.disc.subtitle_font = MISSING
        machine = Machine()
        assert about_the_font(assess(sample_project, writer=Writer(), fonts=machine).warnings) == []
        assert machine.asked == 0

    def test_a_text_track_of_a_video_counts_as_drawn(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.media = video_with(SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="eng")]
        sample_project.disc.subtitle_font = MISSING
        warnings = assess(sample_project, writer=Writer(), fonts=Machine()).warnings
        assert len(about_the_font(warnings)) == 1

    def test_a_track_that_is_not_ticked_is_not_drawn(self, drawn: Project) -> None:
        drawn.titles[0].subtitle_tracks[0].enabled = False
        drawn.disc.subtitle_font = MISSING
        machine = Machine()
        assert about_the_font(assess(drawn, writer=Writer(), fonts=machine).warnings) == []
        assert machine.asked == 0

    def test_the_job_keeps_the_warning_and_the_family(self, drawn: Project, tmp_path: Path) -> None:
        drawn.disc.subtitle_font = MISSING
        job = prepare(
            drawn,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=Writer(),
            render_subtitles=lambda blocks, style: None,
            fonts=Machine(),
        )
        try:
            assert len(about_the_font(job.warnings)) == 1
            # the job draws with the font that the project names, whatever the machine has
            assert pipeline.subtitle_style(job.subtitle_disc).font_family == MISSING
        finally:
            job.discard()

    def test_a_job_made_without_a_machine_says_nothing_of_the_font(
        self, drawn: Project, tmp_path: Path
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        job = prepare(
            drawn,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=Writer(),
            render_subtitles=lambda blocks, style: None,
        )
        try:
            assert about_the_font(job.warnings) == []
        finally:
            job.discard()
