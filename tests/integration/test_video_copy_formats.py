"""The copy of a video in each format of the table (``bdmv/copy_rules.py``), EXPERIMENTAL, with the
real x264, ffmpeg and ``bdmvkit``: a stream of every row, the analysis and the examination of the
clip that read it, the disc that the writer makes of it, and every way to miss the table.

A row is proven when the written clip holds the very pictures of the source (the md5 of each
decoded picture: a copy, not an encoding), when the index, the clip information and the playlists
declare the format and the rate of the disc as the BD-ROM codes them, and when the judges of
``bdstyler.diagnostics`` (which share no code with the writer) find nothing to say. A stream that
misses the table is refused with its reason and the writer encodes it as the disc asks. None of
this was tried on a player: only 1080p at 23.976 ever was, and the other rows are experimental.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import pytest

from bdstyler.bdmv.compliance import Verdict, check_copy, check_video
from bdstyler.bdmv.copy_rules import COPY_RULES, CopyRule, admitted_formats, describe
from bdstyler.bdmv.video_copy import copy_problems, scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FieldOrder,
    FrameRate,
    ScanType,
    VideoFormat,
)

from .copy_support import (
    DECLARED,
    Copied,
    bluray_source,
    framemd5,
    has_libx264,
    label,
    planned,
    remux,
    source_of,
    write_copy,
)
from .disc720_support import declared, stream_values
from .interlace_support import field_count, field_order_of

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
PROGRESSIVE, INTERLACED = ScanType.PROGRESSIVE, ScanType.INTERLACED
#: The text that the plan gives to a copy that the analysis refuses, before the reasons.
COPY_REFUSED = "title.copy_refused"
COPY_ANNOUNCED = "title.video_copied"


class Row(NamedTuple):
    """A row of the table, a real stream that holds to it (Matroska) and the clip made of it."""

    rule: CopyRule
    source: Path
    clip: Path


@pytest.fixture(scope="module", params=COPY_RULES, ids=label)
def row(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Row:
    rule: CopyRule = request.param
    root = tmp_path_factory.mktemp(f"row-{label(rule)}")
    source = source_of(rule, root / "film.mkv")
    return Row(rule, source, remux(source, root / "film.m2ts"))


@pytest.fixture(scope="module")
def copied(row: Row, tmp_path_factory: pytest.TempPathFactory) -> Copied:
    """The disc of the row's own format and rate, the video of the source asked to be copied."""
    root = tmp_path_factory.mktemp(f"disc-{label(row.rule)}")
    return write_copy(root, row.source, row.rule.rate, row.rule.video_format)


def has_row_of(rule: CopyRule, other: CopyRule) -> bool:
    """A disc of ``other``'s format and rate is the disc of ``rule`` (the rows of one format and
    one rate share their disc: 1920×1080 and 1440×1080 at 23.976).
    """
    return (rule.video_format, rule.rate) == (other.video_format, other.rate)


class TestTheStreamOfEachFormat:
    def test_ffprobe_reads_the_row_and_the_analysis_admits_it(self, row: Row) -> None:
        rule = row.rule
        video = probe_media(row.source).video
        assert video is not None
        assert (video.codec, (video.width, video.height)) == ("h264", rule.size)
        assert (video.scan_type, video.frame_rate) == (rule.scan, rule.rate)
        assert video.display_aspect_ratio == "16:9"
        assert check_video(video).verdict is Verdict.KEEP
        assert check_copy(video, rule.rate, rule.video_format) == ()

    def test_the_stream_says_what_the_row_asks(self, row: Row) -> None:
        rule = row.rule
        sps = scan_video(row.clip).sps
        assert sps is not None
        assert (sps.width, sps.height) == rule.size and sps.sar == rule.sar
        assert sps.frame_mbs_only is (rule.scan is PROGRESSIVE)
        assert sps.pic_struct_present is rule.pic_struct_required
        assert sps.frame_rate == pytest.approx(rule.rate.value)
        assert (sps.profile, sps.level) == ("High", "4.1")
        assert sps.max_num_ref_frames <= rule.max_refs

    def test_the_examination_has_nothing_against_it(self, row: Row) -> None:
        rule = row.rule
        scan = scan_video(row.clip)
        assert scan.pictures == 4 * rule.key_pictures
        assert len(scan.idr_entries) == 4  # a key picture every second
        assert scan.field_pictures == 0
        assert copy_problems(scan, rule.rate, video_format=rule.video_format) == []

    def test_no_other_disc_takes_it(self, row: Row) -> None:
        """Every disc of the table but its own refuses the stream, at the examination of the clip
        and, before it, at the analysis of the source."""
        video = probe_media(row.source).video
        assert video is not None
        scan = scan_video(row.clip)
        for other in COPY_RULES:
            its_own = has_row_of(row.rule, other)
            problems = copy_problems(scan, other.rate, video_format=other.video_format)
            assert (problems == []) is its_own, (label(row.rule), label(other), problems)
            reasons = check_copy(video, other.rate, other.video_format)
            assert (reasons == ()) is its_own, (label(row.rule), label(other), reasons)


class TestAStreamThatMissesTheRow:
    """The real x264 writes the defect that the examination of a copy names."""

    def test_one_slice_a_picture(self, row: Row, tmp_path: Path) -> None:
        rule = row.rule
        source = source_of(rule, tmp_path / "slices.mkv", slices=1)
        scan = scan_video(remux(source, tmp_path / "slices.m2ts"))
        problems = copy_problems(scan, rule.rate, video_format=rule.video_format)
        assert problems == [f"{scan.pictures} images en moins de 4 tranches"]

    def test_the_other_shape_of_the_pixels(self, row: Row, tmp_path: Path) -> None:
        """A 1440×1080 picture is anamorphic or it is not 16:9; the others are square."""
        rule = row.rule
        flipped = (1, 1) if rule.sar == (4, 3) else (4, 3)
        source = source_of(rule, tmp_path / "pixels.mkv", sar=flipped)
        scan = scan_video(remux(source, tmp_path / "pixels.m2ts"))
        expected = (
            "pixels de rapport 1:1 (4:3 attendu)"
            if rule.sar == (4, 3)
            else "pixels de rapport 4:3 (carrés attendus)"
        )
        assert copy_problems(scan, rule.rate, video_format=rule.video_format) == [expected]


class TestADiscOfEachFormat:
    def test_the_plan_copies_the_video_and_says_in_what_format(
        self, row: Row, copied: Copied
    ) -> None:
        (title,) = copied.plan.titles
        assert title.copy_video and not title.fields_built and title.field_coding is None
        # the deinterlacing is what would replace the copy if the clip were refused: no note of it
        assert title.deinterlace is (row.rule.scan is INTERLACED)
        assert not {COPY_REFUSED, "title.deinterlaced", "title.interlaced_source"} & set(
            copied.codes()
        )
        (note,) = copied.notes(COPY_ANNOUNCED)
        assert f"({describe(row.rule)})" in note and "expérimental" in note

    def test_the_writer_copies_it_without_a_word_against_it(self, copied: Copied) -> None:
        assert "Copie de la vidéo du film 1/1 : Film" in copied.messages
        assert not copied.encoded()
        assert not any("refusée" in warning for warning in copied.result.warnings)
        assert not any("ré-encodée" in warning for warning in copied.result.warnings)

    def test_the_clip_holds_the_very_pictures_of_the_source(self, row: Row, copied: Copied) -> None:
        """The md5 of every decoded picture is the source's: nothing was encoded again."""
        pictures = framemd5(row.source)
        assert len(pictures) == 4 * row.rule.key_pictures
        assert framemd5(copied.clip(1)) == pictures

    def test_the_stream_of_the_clip_is_the_stream_of_the_source(
        self, row: Row, copied: Copied
    ) -> None:
        written = scan_video(copied.clip(1))
        assert written.sps == scan_video(row.clip).sps
        assert written.pictures == scan_video(row.clip).pictures
        assert copy_problems(written, row.rule.rate, video_format=row.rule.video_format) == []

    def test_every_file_declares_the_format_and_the_rate_of_the_disc(
        self, row: Row, copied: Copied
    ) -> None:
        """The index, the clip and the playlist: the BD-ROM's own codes (6, 4 and 5 for 1080p,
        1080i and 720p; 1, 3, 4, 6 and 7 for the rates)."""
        code = DECLARED[(row.rule.video_format, row.rule.rate)]
        found = declared(copied.disc)
        assert found["index"] == code
        assert found["clips"] == {"00001": {code}}
        assert found["playlists"] and all(codes == {code} for codes in found["playlists"].values())
        assert copied.declared(1) == f"{code[0]:x}{code[1]:x}"

    def test_the_ffprobe_of_the_clip_agrees(self, row: Row, copied: Copied) -> None:
        width, height = row.rule.size
        values = stream_values(copied.clip(1), "width", "height", "r_frame_rate", "field_order")
        assert (values["width"], values["height"]) == (str(width), str(height))
        rate = row.rule.rate
        assert values["r_frame_rate"] == f"{rate.numerator}/{rate.denominator}"

    def test_the_judges_of_the_disc_find_nothing_to_say(self, copied: Copied) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(copied.plan), bdparse.read_disc(copied.disc)
        )
        clips = [check for check in checks if check.text.startswith("clip ")]
        assert len(clips) >= 5 and all(check.ok for check in clips), semantics.failures(checks)
        # the disc has no menu: its Top Menu key plays the first movie, which is not a fault
        assert semantics.failures(checks) == []


# --------------------------------------------------------------------------- #
# What is refused, and written as the disc asks instead
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Missed:
    """A stream that misses the table of a disc: how it is made, the disc, what the analysis says
    of it (``None``: it admits it, the examination of the clip is the one to refuse it), what
    the examination of the clip says and, for a stream that is the format of another disc than the
    one it is put on, the disc that takes it as the plan names it (its last reason).
    """

    id: str
    stream: dict[str, object]
    rate: FrameRate
    video_format: VideoFormat
    analysis: str | None
    examination: str
    disc: str | None = None


def must_be(disc: str) -> str:
    """What the plan says of the disc that takes a video that is the format of another."""
    return f"il faut un disque {disc}, à régler dans la fenêtre de compilation"


def not_listed(video_format: VideoFormat) -> str:
    """What the analysis says of a video that is of no format of the disc: the list of them."""
    return f"copie limitée pour l'instant au H.264 en {admitted_formats(video_format)}"


MISSED = [
    Missed(
        "1440x1080 with square pixels",
        {"size": (1440, 1080)},
        FPS_23_976,
        HD_1080,
        "image au format 4:3 (16:9 attendu)",
        "pixels de rapport 1:1 (4:3 attendu)",
    ),
    Missed(
        "1920x1080 with anamorphic pixels",
        {"sar": (4, 3)},
        FPS_23_976,
        HD_1080,
        "image au format 64:27 (16:9 attendu)",
        "pixels de rapport 4:3 (carrés attendus)",
    ),
    Missed(
        "1080i25 onto the 23.976 disc",
        {"rate": (25, 1), "scan": INTERLACED, "frames": 100},
        FPS_23_976,
        HD_1080,
        "cadence de 25 i/s, celle du disque est de 23.976 i/s",
        "codage entrelacé (images progressives attendues) ; "
        "cadence de 25 i/s annoncée par le flux (23.976 attendus)",
        must_be("1080i à 25 i/s"),
    ),
    Missed(
        "1080p23.976 onto the 25 disc",
        {},
        FPS_25,
        HD_1080,
        "cadence de 23.976 i/s, celle du disque est de 25 i/s",
        "codage progressif (images entrelacées attendues) ; "
        "cadence de 23.976 i/s annoncée par le flux (25 attendus)",
        must_be("1080p à 23.976 i/s"),
    ),
    Missed(
        "1080p25 onto the 25 disc",
        {"rate": (25, 1), "frames": 100},
        FPS_25,
        HD_1080,
        "cadence 25 progressive non admise en 1920×1080",
        "codage progressif (images entrelacées attendues)",
    ),
    Missed(
        "720p50 onto the 59.94 disc",
        {"size": (1280, 720), "rate": (50, 1), "frames": 200},
        FPS_59_94,
        HD_720,
        "cadence de 50 i/s, celle du disque est de 59.94 i/s",
        "cadence de 50 i/s annoncée par le flux (59.94 attendus)",
        must_be("720p à 50 i/s"),
    ),
    Missed(
        "1920x1080 onto a 720 disc",
        {},
        FPS_23_976,
        HD_720,
        not_listed(HD_720),
        "image de 1920×1080 (1280×720 attendu)",
        must_be("1080p à 23.976 i/s"),
    ),
    Missed(
        "1280x720 onto a 1080 disc",
        {"size": (1280, 720)},
        FPS_23_976,
        HD_1080,
        not_listed(HD_1080),
        "image de 1280×720 (1920×1080 ou 1440×1080 attendu)",
        must_be("720p à 23.976 i/s"),
    ),
    Missed(
        "ordinary interlaced x264 onto the 25 disc",
        {"rate": (25, 1), "scan": INTERLACED, "frames": 100, "plain": True},
        FPS_25,
        HD_1080,
        None,
        "aucun débit de crête ni tampon annoncé (HRD) ; 100 images en moins de 4 tranches ; "
        "4.000 s entre deux images clés (1 s au plus)",
    ),
    Missed(
        "ordinary 720p50 x264 onto the 720p50 disc",
        {"size": (1280, 720), "rate": (50, 1), "frames": 200, "plain": True},
        FPS_50,
        HD_720,
        None,
        "aucun débit de crête ni tampon annoncé (HRD) ; 200 images en moins de 4 tranches ; "
        "4.000 s entre deux images clés (1 s au plus)",
    ),
    Missed(
        "1080i29.97 with one slice a picture",
        {"rate": (30000, 1001), "scan": INTERLACED, "frames": 120, "slices": 1},
        FPS_29_97,
        HD_1080,
        None,
        "120 images en moins de 4 tranches",
    ),
]


@pytest.fixture(scope="module", params=MISSED, ids=lambda case: case.id)
def missed(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Missed:
    return request.param


@pytest.fixture(scope="module")
def stream_of(missed: Missed, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return bluray_source(tmp_path_factory.mktemp("missed") / "film.mkv", **missed.stream)  # type: ignore[arg-type]


@pytest.fixture(scope="module")
def fallback(missed: Missed, stream_of: Path, tmp_path_factory: pytest.TempPathFactory) -> Copied:
    """The disc of ``missed``, the copy forced: what refuses it is the examination of the clip."""
    return write_copy(
        tmp_path_factory.mktemp("fallback"), stream_of, missed.rate, missed.video_format, force=True
    )


class TestTheAnalysisOfAStreamThatMissesTheTable:
    def test_the_plan_refuses_the_copy_and_says_why_or_leaves_it_to_the_examination(
        self, missed: Missed, stream_of: Path
    ) -> None:
        plan = planned(stream_of, missed.rate, missed.video_format)
        (title,) = plan.titles
        notes = [w.message for w in plan.warnings if w.code == COPY_REFUSED]
        if missed.analysis is None:
            assert title.copy_video and not notes
            return
        assert not title.copy_video and not [w for w in plan.warnings if w.code == COPY_ANNOUNCED]
        (note,) = notes
        reasons = missed.analysis if missed.disc is None else f"{missed.analysis} ; {missed.disc}"
        assert f"copie de la vidéo impossible ({reasons})" in note
        assert note.endswith("elle sera ré-encodée.")


class TestTheCopyThatTheExaminationRefuses:
    def test_the_clip_is_deleted_and_encoded_again_with_the_reason(
        self, missed: Missed, fallback: Copied
    ) -> None:
        assert fallback.encoded()
        assert "Copie de la vidéo du film 1/1 : Film" in fallback.messages
        assert (
            f"« Film » : copie de la vidéo refusée après examen ({missed.examination}) ; "
            "elle a été ré-encodée."
        ) in fallback.result.warnings

    def test_the_new_clip_is_the_encoding_of_the_disc(
        self, missed: Missed, fallback: Copied, stream_of: Path
    ) -> None:
        """The size and the rate of the disc, High at level 4.1, the stream that the table of the
        disc admits, the codes of the disc: not the source's pictures."""
        width, height = missed.video_format.size
        clip = fallback.clip(1)
        values = stream_values(clip, "width", "height", "r_frame_rate")
        rate = missed.rate
        assert (values["width"], values["height"]) == (str(width), str(height))
        assert values["r_frame_rate"] == f"{rate.numerator}/{rate.denominator}"
        scan = scan_video(clip)
        assert scan.sps is not None and (scan.sps.profile, scan.sps.level) == ("High", "4.1")
        assert copy_problems(scan, rate, video_format=missed.video_format) == []
        assert fallback.declared(1) == "{:x}{:x}".format(*DECLARED[(missed.video_format, rate)])
        assert framemd5(clip) != framemd5(stream_of)

    def test_the_judges_of_the_disc_find_nothing_to_say(self, fallback: Copied) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(fallback.plan), bdparse.read_disc(fallback.disc)
        )
        assert semantics.failures(checks) == []


@pytest.fixture(scope="module")
def one_slice(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """1080i at 25, one slice a picture: the analysis admits it, the examination does not."""
    return bluray_source(
        tmp_path_factory.mktemp("replaced") / "film.mkv",
        rate=(25, 1),
        scan=INTERLACED,
        frames=100,
        slices=1,
    )


class TestTheEncodingThatReplacesAnInterlacedCopy:
    """A copied 1080i title that the examination refuses is encoded as its deinterlacing asks."""

    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.FIELDS])
    def test_each_choice_of_the_title(
        self, one_slice: Path, tmp_path: Path, mode: Deinterlace
    ) -> None:
        written = write_copy(tmp_path, one_slice, FPS_25, deinterlace=mode)
        (title,) = written.plan.titles
        assert title.copy_video and written.encoded()
        reason = "refusée après examen (100 images en moins de 4 tranches)"
        assert any(reason in warning for warning in written.result.warnings)
        found = field_count(written.clip(1))
        if mode is Deinterlace.AUTO:  # bwdif: whole pictures
            assert title.deinterlace and found.mostly_progressive()
            assert field_order_of(written.clip(1)) == "progressive"
        elif mode is Deinterlace.OFF:  # nothing is done to the pictures: the comb stays
            assert not title.deinterlace and found.mostly_combed("tff")
        else:  # the fields of the source, kept: coded as fields, top first
            assert title.field_coding is FieldOrder.TFF and not title.deinterlace
            assert found.mostly_combed("tff") and field_order_of(written.clip(1)) == "tt"
            sps = scan_video(written.clip(1)).sps
            assert sps is not None and sps.mb_adaptive_frame_field


@pytest.fixture(scope="module")
def written_at_25(tmp_path_factory: pytest.TempPathFactory) -> Copied:
    """A disc at 25 of a 23.976 source: the writer encodes it, as it does any movie."""
    root = tmp_path_factory.mktemp("limit")
    return write_copy(root, source_of(COPY_RULES[0], root / "film.mkv"), FPS_25)


class TestAClipThatBdstylerWrites:
    def test_at_25_it_is_taken_as_the_interlaced_video_that_it_is(
        self, written_at_25: Copied
    ) -> None:
        """Its pictures are whole ones flagged interlaced (PsF): ffprobe calls them progressive,
        and the analysis reads the SPS to take them as the 1080i that the disc declares, so that
        the clip can be copied onto another disc at 25."""
        clip = written_at_25.clip(1)
        video = probe_media(clip).video
        assert video is not None and video.scan_type is PROGRESSIVE
        assert video.interlaced_coding is True
        sps = scan_video(clip).sps
        assert sps is not None and not sps.frame_mbs_only  # what the stream says
        assert check_copy(video, FPS_25) == ()


class TestAFilmIsNotRoundedByItsContainer:
    """Matroska stamps its pictures in whole milliseconds: at 29.97 a second of 30 pictures is
    1001 ms, and the key pictures of a full second must not be taken for 1.001 s apart."""

    def test_a_1080i_disc_at_29_97_from_a_matroska_file_is_copied(self, tmp_path: Path) -> None:
        rule = COPY_RULES[3]
        assert (rule.scan, rule.rate) == (INTERLACED, FPS_29_97)
        source = source_of(rule, tmp_path / "film.mkv", frames=150)
        assert source.suffix == ".mkv"
        written = write_copy(tmp_path, source, FPS_29_97)
        assert not written.encoded() and written.plan.titles[0].copy_video
        assert not any("refusée" in warning for warning in written.result.warnings)
        assert framemd5(written.clip(1)) == framemd5(source)
        assert len(scan_video(written.clip(1)).idr_entries) == 5


def test_every_row_of_the_table_has_the_codes_that_its_disc_declares() -> None:
    """A row that is added to the table is judged against the codes of its disc: its format and
    its rate must be in ``DECLARED`` (and this module's tests run for it, row by row)."""
    assert {(rule.video_format, rule.rate) for rule in COPY_RULES} == set(DECLARED)
