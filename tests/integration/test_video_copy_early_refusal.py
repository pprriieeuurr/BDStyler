"""A forced copy whose film does not start on an IDR picture and whose chapters would meet on one
key picture is refused before the clip is converted (``BdmvkitWriter._refuse_before_conversion``):
real x264 films cut in an open GOP, the real examination, the real module, and the writer's own
``_copy_clip``.

A film whose key pictures lack the parameter sets (x264 into a Matroska or an MP4 file) is looked
at after its second copy, the one with the sets, which may part the chapters, and before that one
is converted: the whole film is rewritten where it has no other IDR picture.

What is proven, row by row of a matrix of films and chapter layouts: wherever the clip is not
converted, the compilation would have been refused for those chapters had it been (the same
``_Refused``, word for word: the counts of the key pictures and the gap are those of the converted
clip), and everywhere else the outcome is the one of the writer without that early look, a copy
that is kept included (marks, notes, second copy). The converted clip is the reference: the
unfixed behaviour is the writer with the early look left out.
"""

from __future__ import annotations

import dataclasses
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _Copy, _Refused
from bdstyler.bdmv.idr_start import make_first_picture_idr
from bdstyler.bdmv.video_copy import align_chapters, scan_after_idr_start, scan_video
from bdstyler.models import FPS_50
from bdstyler.tasks import TaskContext

from .copy_support import (
    FFMPEG,
    cut_at_non_idr,
    has_libx264,
    open_gop_source,
    planned,
    remux,
)
from .open_gop_support import (
    HD_720,
    chapters_at,
    open_gop_film,
    open_gop_transport_stream,
    option,
    run_ffmpeg,
)

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

MEETING = "tomberaient sur la même image clé"
#: Chapter layouts that are tried on every film: some meet on a key picture, some do not.
LAYOUTS = [
    (0.0, 0.5),
    (0.0, 0.1),
    (0.0, 0.9, 1.0),
    (0.0, 1.0, 1.1),
    (0.0, 1.0, 2.0),
    (0.0, 1.5, 2.0),
    (0.0, 2.0, 2.2),
]
#: A few layouts for the film of an MP4 file (the sets are in its header, as in a Matroska file's):
#: chapters that meet on one key picture although the sets are written (refused), and chapters that
#: the second copy parts (kept).
MP4_LAYOUTS = [(0.0, 0.5), (0.0, 1.0, 1.1), (0.0, 1.0, 2.0), (0.0, 2.0, 2.2)]


def as_mp4(film: Path, out: Path) -> Path:
    """The video of ``film`` copied into an MP4 file: its parameter sets are in the header only."""
    run_ffmpeg("-i", str(film), "-map", "0:v", "-c", "copy", str(out))
    return out


@pytest.fixture(scope="module")
def films(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Films cut at their second key picture (an I picture that is no IDR picture), nothing coded
    again: the way bdmvkit codes a disc (HRD, four slices: the sets stand ahead of the key
    pictures, and the first picture has its own), the way x264 codes a film of its own into a
    Matroska file (no sets but in its header) or an MP4 file (the same), and into a transport
    stream (sets ahead of every key picture).
    """
    folder = tmp_path_factory.mktemp("films")
    disc = open_gop_source(
        folder / "disc-source.mkv", size=(1280, 720), rate=(50, 1), frames=190, idr_at=150
    )
    return {
        "disc": cut_at_non_idr(disc, folder / "disc.mkv"),
        "matroska": cut_at_non_idr(
            open_gop_film(folder / "plain-source.mkv"), folder / "plain.mkv"
        ),
        "transport": cut_at_non_idr(
            open_gop_transport_stream(folder / "ts-source.ts"), folder / "ts.mkv"
        ),
        "mp4": as_mp4(
            cut_at_non_idr(
                open_gop_film(folder / "mp4-source.mp4", container="mp4"), folder / "mp4-cut.mkv"
            ),
            folder / "mp4.mp4",
        ),
        # an IDR picture every two seconds, and between them I pictures that are no IDR pictures
        # (with no sets in front of them): two chapters meet on an IDR picture until the sets are
        # written
        "idr-every-2-s": cut_at_non_idr(
            open_gop_film(folder / "idr2-source.mkv", idr_every_2_s=True), folder / "idr2.mkv"
        ),
    }


@dataclass
class Spy:
    conversions: int = 0  # the clip rewritten
    probes: int = 0
    copies: int = 0  # runs of ffmpeg that copy the video


@contextmanager
def spying() -> Iterator[Spy]:
    spy = Spy()
    real_ffmpeg = bdmvkit_writer.run_ffmpeg
    real_make = bdmvkit_writer.make_first_picture_idr
    real_probe = bdmvkit_writer.first_picture_refusal

    def run(command: list[str], **kwargs: object) -> None:
        spy.copies += option(command, "-c:v") == "copy"
        real_ffmpeg(command, **kwargs)  # type: ignore[arg-type]

    def make(clip: Path, **kwargs: object) -> object:
        spy.conversions += 1
        return real_make(clip, **kwargs)  # type: ignore[arg-type]

    def probe(clip: Path, **kwargs: object) -> object:
        spy.probes += 1
        return real_probe(clip, **kwargs)  # type: ignore[arg-type]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bdmvkit_writer, "run_ffmpeg", run)
        patch.setattr(bdmvkit_writer, "make_first_picture_idr", make)
        patch.setattr(bdmvkit_writer, "first_picture_refusal", probe)
        yield spy


def copy_clip(
    film: Path, layout: tuple[float, ...], work: Path, *, force: bool, early: bool = True
) -> tuple[_Copy | _Refused, Spy, Path]:
    """What ``_copy_clip`` makes of the film with the chapters of ``layout``, the forced copy or
    not; ``early``: with the look that refuses before the conversion, or without it (the writer
    as it was). The clip that it leaves, if any, is the third element.
    """
    plan = planned(film, FPS_50, HD_720, configure=chapters_at(*layout, force=force))
    writer = BdmvkitWriter()
    _, encode, formats = bdmvkit_writer._import_kit()
    (job,) = writer._clip_jobs(plan, work / "assets", TaskContext())
    shutil.rmtree(work / "clips", ignore_errors=True)
    (work / "clips").mkdir(parents=True)
    clip = work / "clips" / "title01.m2ts"
    with pytest.MonkeyPatch.context() as patch, spying() as spy:
        if not early:
            patch.setattr(BdmvkitWriter, "_refuse_before_conversion", lambda *a, **k: None)
        outcome = writer._copy_clip(
            encode,
            formats,
            FFMPEG,
            plan,
            job,
            clip,
            TaskContext(),
            0.0,
            0.1,
            lambda encoded: (0.1, 0.2),
            lambda: (0.2, 0.3),
        )
    return outcome, spy, clip


def comparable(outcome: _Copy | _Refused) -> object:
    """The outcome without the seconds that the conversion took."""
    if isinstance(outcome, _Copy) and outcome.idr is not None:
        return dataclasses.replace(outcome, idr=dataclasses.replace(outcome.idr, seconds=0.0))
    return outcome


@pytest.fixture(scope="module")
def rows(
    films: dict[str, Path], tmp_path_factory: pytest.TempPathFactory
) -> list[dict[str, object]]:
    work = tmp_path_factory.mktemp("matrix")
    rows: list[dict[str, object]] = []
    for name, film in films.items():
        for layout in MP4_LAYOUTS if name == "mp4" else LAYOUTS:
            new, spy, clip = copy_clip(film, layout, work, force=True)
            old, before, _ = copy_clip(film, layout, work, force=True, early=False)
            rows.append(
                {
                    "film": name,
                    "layout": layout,
                    "new": new,
                    "spy": spy,
                    "old": old,
                    "before": before,
                    "clip": clip,
                }
            )
            assert not clip.exists() or isinstance(new, _Copy)  # a refusal leaves no clip
    return rows


class TestTheMatrix:
    def test_it_is_not_vacuous(self, rows: list[dict[str, object]]) -> None:
        early = [row for row in rows if self.fired(row)]
        kept = [row for row in rows if isinstance(row["old"], _Copy)]
        assert len(early) >= 6 and len(kept) >= 6

    @staticmethod
    def fired(row: dict[str, object]) -> bool:
        """The clip was not converted although the writer without the look converted it."""
        spy, before = row["spy"], row["before"]
        assert isinstance(spy, Spy) and isinstance(before, Spy)
        return spy.conversions == 0 and before.conversions > 0

    def test_where_the_clip_is_not_converted_the_refusal_is_the_late_one_word_for_word(
        self, rows: list[dict[str, object]]
    ) -> None:
        for row in rows:
            if not self.fired(row):
                continue
            new, old, spy = row["new"], row["old"], row["spy"]
            assert isinstance(new, _Refused) and isinstance(old, _Refused), row
            assert old.chapters and MEETING in old.problems[0], row  # refused for those chapters
            assert new == old, row  # the problems, the counts, forceable and chapters
            before = row["before"]
            assert isinstance(spy, Spy) and isinstance(before, Spy)
            # the copies are the ones that the writer without the look made: one, or two for a
            # film whose key pictures lack the sets (the second is what the look is given)
            assert spy.copies == before.copies and spy.copies in (1, 2), row

    def test_it_fires_for_the_second_copy_of_a_film_whose_key_pictures_lack_the_sets(
        self, rows: list[dict[str, object]]
    ) -> None:
        """The film of x264's own settings, in a Matroska or an MP4 file: it is made a second time
        and the refusal is given before that clip is converted, not after (the stage that the
        conversion is, with the check by decoding, took longer than the copy)."""
        for film in ("matroska", "mp4"):
            fired = [row for row in rows if row["film"] == film and self.fired(row)]
            assert len(fired) >= 3, film
            for row in fired:
                spy = row["spy"]
                assert isinstance(spy, Spy) and spy.copies == 2, row
        # a film that has the sets does not make a second copy: the first look is the one
        assert any(
            self.fired(row) and isinstance(row["spy"], Spy) and row["spy"].copies == 1
            for row in rows
            if row["film"] in ("disc", "transport")
        )

    def test_everywhere_else_the_outcome_is_the_one_of_the_writer_without_the_look(
        self, rows: list[dict[str, object]]
    ) -> None:
        for row in rows:
            if not self.fired(row):
                assert comparable(row["new"]) == comparable(row["old"]), row  # type included

    def test_a_forced_copy_that_was_kept_is_kept_with_the_same_marks_and_notes(
        self, rows: list[dict[str, object]]
    ) -> None:
        kept = [row for row in rows if isinstance(row["old"], _Copy)]
        assert kept
        for row in kept:
            new, old = row["new"], row["old"]
            assert isinstance(new, _Copy) and isinstance(old, _Copy), row
            assert new.chapters == old.chapters and new.overridden == old.overridden
            assert (new.open_gop, new.repeated, new.repeated_for_chapters) == (
                old.open_gop,
                old.repeated,
                old.repeated_for_chapters,
            )

    def test_a_second_copy_that_parts_the_chapters_is_still_made_and_kept(
        self, rows: list[dict[str, object]]
    ) -> None:
        """Key pictures that lack the parameter sets leave two chapters on one picture until the
        copy is made again with the sets: the film of x264's own settings has such pictures."""
        saved = [
            row
            for row in rows
            if isinstance(row["old"], _Copy) and row["old"].repeated_for_chapters  # type: ignore[union-attr]
        ]
        assert saved, "no row where the second copy parts the chapters"
        for row in saved:
            assert isinstance(row["new"], _Copy) and row["new"].repeated_for_chapters  # type: ignore[union-attr]

    def test_a_film_without_the_sets_whose_second_copy_parts_the_chapters_is_converted_and_kept(
        self, rows: list[dict[str, object]]
    ) -> None:
        for film in ("matroska", "mp4"):
            kept = [row for row in rows if row["film"] == film and isinstance(row["old"], _Copy)]
            assert len(kept) >= 1, film
            for row in kept:
                new, spy = row["new"], row["spy"]
                assert isinstance(new, _Copy) and isinstance(spy, Spy), row
                assert new.repeated and new.idr is not None, row  # copied again, then converted
                assert (spy.copies, spy.conversions) == (2, 1), row

    def test_the_prediction_is_the_alignment_of_the_clip_that_the_conversion_makes(
        self, films: dict[str, Path], tmp_path: Path
    ) -> None:
        """What the look rests on: the scan of the clip as it would be, and the chapters it gives
        (``rebased``, the prediction that decides what a copy that is not forced is advised),
        against the examination of the clip that the module made."""
        for name, film in films.items():
            # the sets written ahead of every key picture, as the second copy of the writer has them
            clip = remux(film, tmp_path / f"{name}.m2ts", bsf=bdmvkit_writer._REPEAT_HEADERS)
            scan = scan_video(clip)
            if scan.starts_with_idr:
                continue
            predicted = scan_after_idr_start(scan)
            converted_clip = tmp_path / f"{name}-converted.m2ts"
            shutil.copy(clip, converted_clip)
            make_first_picture_idr(converted_clip, ffmpeg=FFMPEG)
            real = scan_video(converted_clip)
            assert predicted.starts_with_idr and real.starts_with_idr
            assert predicted.first_pts == real.first_pts
            assert sorted(predicted.chapter_entries) == sorted(real.chapter_entries)
            assert predicted.entries_without_recovery == real.entries_without_recovery
            assert predicted.entries_without_parameters == real.entries_without_parameters
            for layout in LAYOUTS:
                chapters = list(layout)
                assert align_chapters(chapters, predicted) == align_chapters(chapters, real)
                rebased = align_chapters(chapters, scan, rebased=True)
                assert rebased.merged == align_chapters(chapters, real).merged
                assert rebased.times == align_chapters(chapters, real).times


class TestAFilmThatIsNotForced:
    def test_it_is_looked_at_as_it_always_was(self, films: dict[str, Path], tmp_path: Path) -> None:
        for name in ("disc", "matroska"):
            new, spy, _ = copy_clip(films[name], (0.0, 0.5), tmp_path, force=False)
            old, _, _ = copy_clip(films[name], (0.0, 0.5), tmp_path, force=False, early=False)
            assert isinstance(new, _Refused) and new == old
            assert spy.conversions == 0


def test_the_refusal_names_the_chapters_and_the_gap_of_the_converted_clip(
    films: dict[str, Path], tmp_path: Path
) -> None:
    outcome, spy, clip = copy_clip(films["disc"], (0.0, 0.1), tmp_path, force=True)
    assert isinstance(outcome, _Refused) and spy.conversions == 0 and not clip.exists()
    first, counts = outcome.problems[:2]
    assert first == (
        "les chapitres à 00:00:00.000 et à 00:00:00.100 tomberaient sur la même image clé"
    )
    assert counts.startswith("la vidéo a ") and "images clés où un chapitre puisse aller" in counts
    assert outcome.chapters and not outcome.forceable
