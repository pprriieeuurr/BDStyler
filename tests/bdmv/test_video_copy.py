"""The video of a clip judged for a copy onto the disc, and its chapters moved onto its IDR
pictures — on clips written picture by picture (``avc``, tests/bdmv/conftest.py).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.video_copy import (
    ChapterAlignment,
    VideoCopyError,
    VideoScan,
    align_chapters,
    copy_problems,
    scan_video,
)
from bdstyler.models import FPS_23_976, FPS_25
from bdstyler.tasks import OperationCancelled, TaskContext

START = 126_000  # PTS of the first picture, as ffmpeg starts a clip (1.4 s)
#: One second of a Blu-ray stream from x264 (keyint 24): an IDR picture, then B and P pictures.
GOP = "D" + "BBP" * 7 + "BP"


def pts(number: int) -> int:
    """PTS of picture ``number`` at 23.976 fps."""
    return START + round(number * 90_000 * 1001 / 24_000)


def write_clip(
    avc: SimpleNamespace,
    path: Path,
    letters: str,
    *,
    slices: int = 4,
    aud: bool = True,
    sps: bytes | None = None,
    extra: dict[int, bytes] | None = None,
) -> Path:
    """A clip of pictures in decode order: D an IDR picture (with the SPS), I another key picture,
    P and B the others, timed one after the other; ``extra``: bytes added to a picture.
    """
    parameters = sps if sps is not None else avc.Sps().nal()
    units = []
    for number, letter in enumerate(letters):
        if letter == "D":
            unit = avc.access_unit("I", idr=True, slices=slices, aud=aud, sps=parameters)
        else:
            unit = avc.access_unit("I" if letter == "I" else letter, slices=slices, aud=aud)
        units.append((unit + (extra or {}).get(number, b""), pts(number), letter in "DI"))
    return avc.clip(path, units, audio_every=5)


def scan_of(
    avc: SimpleNamespace, tmp_path: Path, letters: str = GOP * 3, **options: object
) -> VideoScan:
    return scan_video(write_clip(avc, tmp_path / "clip.m2ts", letters, **options))  # type: ignore[arg-type]


class TestScan:
    def test_a_bluray_stream_is_read_whole(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        scan = scan_of(avc, tmp_path)
        assert scan.pictures == 72
        assert scan.sps is not None and (scan.sps.width, scan.sps.height) == (1920, 1080)
        assert (scan.sps_error, scan.sps_changes) == (None, 0)
        assert (scan.first_pts, scan.last_pts) == (pts(0), pts(71))
        assert scan.starts_with_idr
        assert scan.idr_entries == (pts(0), pts(24), pts(48))
        assert (scan.longest_gop, scan.last_gop) == (pts(24) - pts(0), pts(71) - pts(48))
        assert scan.slices == ((4, 72),)
        assert scan.longest_b_run == 2
        assert (scan.entries_not_intra, scan.missing_delimiters, scan.odd_packets) == (0, 0, 0)
        assert (scan.other_layers, scan.unreadable) == (0, 0)

    def test_it_has_no_problem(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path), FPS_23_976) == []

    def test_open_gop_key_pictures_are_entries_but_no_chapter_goes_there(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, GOP + "I" + GOP[1:] + GOP)
        assert scan.idr_entries == (pts(0), pts(48))
        assert scan.longest_gop == pts(24) - pts(0)
        assert copy_problems(scan, FPS_23_976) == []

    def test_the_stream_is_read_through_its_packets_only(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        assert scan_video(clip, pid=0x1012).pictures == 0

    def test_progress_by_bytes_read_and_cancellation(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        seen: list[tuple[str, float]] = []
        scan_video(
            clip, context=TaskContext(progress=lambda text, value: seen.append((text, value)))
        )
        assert seen[-1] == ("Examen de la vidéo copiée : clip.m2ts", 1.0)
        with pytest.raises(OperationCancelled):
            scan_video(clip, context=TaskContext(cancel=lambda: True))

    def test_a_file_that_is_no_bdav_stream(self, tmp_path: Path) -> None:
        odd = tmp_path / "odd.m2ts"
        odd.write_bytes(bytes(191))
        with pytest.raises(VideoCopyError, match="multiple de 192"):
            scan_video(odd)
        lost = tmp_path / "lost.m2ts"
        lost.write_bytes(bytes(192))
        with pytest.raises(VideoCopyError, match="paquet 0 non synchronisé"):
            scan_video(lost)


class TestRoom:
    def test_the_bytes_of_the_stream_are_counted(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        units = [avc.access_unit("I", idr=True, sps=avc.Sps().nal())]
        units += [avc.access_unit(letter) for letter in GOP[1:]]
        assert scan_video(clip).video_bytes == sum(len(unit) for unit in units)


class TestProblems:
    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"profile_idc": 110, "bit_depth": 10}, "profil High 10 non admis"),
            ({"level_idc": 42}, "niveau 4.2 (4.1 au plus)"),
            ({"chroma_format_idc": 2, "crop": (0, 0, 0, 8)}, "échantillonnage 4:2:2 en 8 bits"),
            ({"width_mbs": 80, "height_map_units": 45, "crop": None}, "image de 1280×720"),
            ({"sar_idc": 14}, "pixels de rapport 4:3 (carrés attendus)"),
            (
                {"frame_mbs_only": False, "height_map_units": 34, "crop": (0, 0, 0, 2)},
                "codage entrelacé",
            ),
            ({"max_num_ref_frames": 5}, "5 images de référence (4 au plus)"),
            ({"timing": (1, 50, True)}, "cadence de 25 i/s annoncée par le flux (23.976 attendus)"),
            ({"nal_hrd": None}, "aucun débit de crête ni tampon annoncé (HRD)"),
            ({"nal_hrd": ((48_000_000, 30_000_000, False),)}, "débit de crête de 48.0 Mbit/s"),
            ({"nal_hrd": ((40_000_000, 40_000_000, False),)}, "tampon de 40.0 Mbit"),
        ],
    )
    def test_what_the_sps_says(
        self, avc: SimpleNamespace, tmp_path: Path, changes: dict[str, object], expected: str
    ) -> None:
        problems = copy_problems(scan_of(avc, tmp_path, sps=avc.Sps(**changes).nal()), FPS_23_976)
        assert any(expected in problem for problem in problems), problems

    def test_the_peak_rate_is_held_to_40_mbit_unless_a_kept_sound_takes_room(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A peak of 38 Mbit/s is within the 40 of a default disc and not within the 36.6 that is
        left beside a kept 27.648 Mbit/s LPCM track; the text says which limit it is held to.
        """
        scan = scan_of(avc, tmp_path, sps=avc.Sps(nal_hrd=((38_000_000, 30_000_000, False),)).nal())
        assert copy_problems(scan, FPS_23_976) == []
        assert copy_problems(scan, FPS_23_976, 40_000_000) == []
        assert copy_problems(scan, FPS_23_976, 36_600_000) == [
            "débit de crête de 38.0 Mbit/s annoncé (36.6 au plus avec le son gardé tel quel)"
        ]

    def test_a_peak_above_40_mbit_keeps_its_own_words_whatever_the_limit_says(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps(nal_hrd=((48_000_000, 30_000_000, False),)).nal())
        assert copy_problems(scan, FPS_23_976) == [
            "débit de crête de 48.0 Mbit/s annoncé (40 au plus)"
        ]
        assert copy_problems(scan, FPS_23_976, 40_000_000) == copy_problems(scan, FPS_23_976)

    def test_the_frame_rate_of_the_disc_is_the_one_expected(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        assert copy_problems(scan_of(avc, tmp_path), FPS_25) == [
            "cadence de 23.976 i/s annoncée par le flux (25 attendus)",
            "1.001 s entre deux images clés (1 s au plus)",
        ]

    def test_a_stream_without_timing_is_taken_at_the_rate_of_the_disc(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps(timing=None).nal())
        assert copy_problems(scan, FPS_23_976) == []

    def test_too_few_slices(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path, slices=1), FPS_23_976) == [
            "72 images en moins de 4 tranches"
        ]

    def test_four_b_pictures_in_a_row(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        letters = "D" + "BBBBP" + "BBP" * 6
        assert copy_problems(scan_of(avc, tmp_path, letters), FPS_23_976) == [
            "4 images B à la suite (3 au plus)"
        ]

    @pytest.mark.parametrize(
        ("letters", "seconds"),
        [
            ("D" + "P" * 29 + GOP, "1.251"),
            (GOP + "D" + "P" * 29, "1.251"),
            ("D" + "P" * 47, "2.002"),
        ],
    )
    def test_key_pictures_more_than_a_second_apart(
        self, avc: SimpleNamespace, tmp_path: Path, letters: str, seconds: str
    ) -> None:
        assert copy_problems(scan_of(avc, tmp_path, letters), FPS_23_976) == [
            f"{seconds} s entre deux images clés (1 s au plus)"
        ]

    def test_a_stream_that_does_not_start_with_an_idr_picture(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        problems = copy_problems(scan_of(avc, tmp_path, "I" + GOP[1:] + GOP), FPS_23_976)
        assert problems == ["ne commence pas par une image IDR"]

    def test_a_key_picture_that_is_no_i_picture(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), n == 12) for n in range(1, 24)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "1 image clé n'est pas une image I"
        ]

    def test_pictures_without_their_delimiter(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path, GOP, aud=False), FPS_23_976) == [
            "24 images sans délimiteur d'unité d'accès"
        ]

    def test_an_sei_may_come_before_the_delimiter(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        # the first picture of a libx264 stream that ffmpeg put in a Matroska file
        sei = b"\x00\x00\x00\x01" + avc.nal(6, b"\x05\x01\x2a", ref_idc=0)
        clip = tmp_path / "clip.m2ts"
        units = [(sei + avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == []

    def test_a_sequence_that_changes(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        other = avc.Sps(level_idc=40).nal()
        extra = {24: b"\x00\x00\x00\x01" + other}
        problems = copy_problems(scan_of(avc, tmp_path, extra=extra), FPS_23_976)
        assert problems == ["paramètres de séquence qui changent en cours de film"]

    def test_a_second_view_for_3d(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        extra = {0: b"\x00\x00\x00\x01" + avc.nal(20, b"\x80\x00\x10")}
        problems = copy_problems(scan_of(avc, tmp_path, extra=extra), FPS_23_976)
        assert problems == ["couches SVC ou vue MVC (3D) présentes"]

    def test_two_pictures_in_one_packet(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        extra = {5: avc.access_unit("B")}
        scan = scan_of(avc, tmp_path, extra=extra)
        assert scan.pictures == 73
        assert copy_problems(scan, FPS_23_976) == ["1 paquet PES sans image ou avec plusieurs"]

    def test_an_unreadable_slice(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        broken = avc.nal(1, b"\x80")  # opens a picture, then nothing: no slice type
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(b"\x00\x00\x00\x01\x09\xf0\x00\x00\x00\x01" + broken, pts(1), False)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "1 image en moins de 4 tranches",
            "1 tranche illisible",
        ]

    def test_an_unreadable_sps(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps().nal()[:9])
        assert copy_problems(scan, FPS_23_976) == [
            "jeu de paramètres de séquence illisible : unité NAL tronquée"
        ]

    def test_no_sps_or_no_picture(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("P"), pts(n), n == 0) for n in range(3)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "aucun jeu de paramètres de séquence (SPS)"
        ]
        assert copy_problems(VideoScan(), FPS_23_976) == ["aucune image vidéo lisible"]


class TestChapters:
    @pytest.fixture
    def scan(self, avc: SimpleNamespace, tmp_path: Path) -> VideoScan:
        """IDR pictures at 0, 1.001 and 2.002 s; an open-GOP key picture at 3.003 s."""
        return scan_of(avc, tmp_path, GOP * 3 + "I" + GOP[1:])

    @staticmethod
    def seconds(number: int) -> float:
        return (pts(number) - START) / 90_000

    def test_each_chapter_goes_to_the_nearest_idr_picture(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 1.0, 1.6], scan)
        assert aligned.times == (0.0, self.seconds(24), self.seconds(48))
        assert aligned.largest_shift == pytest.approx(self.seconds(48) - 1.6)
        assert aligned.merged is None

    def test_an_open_gop_key_picture_takes_no_chapter(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 3.0], scan)
        assert aligned.times == (0.0, self.seconds(48))

    def test_two_chapters_on_the_same_picture(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 0.9, 1.1, 2.0], scan)
        assert aligned.merged == (0.9, 1.1)

    def test_halfway_goes_to_the_earlier_picture(self, scan: VideoScan) -> None:
        halfway = (self.seconds(24) + self.seconds(48)) / 2
        assert align_chapters([0.0, halfway], scan).times == (0.0, self.seconds(24))

    def test_without_an_idr_picture_nothing_moves(self) -> None:
        chapters: Sequence[float] = (0.0, 12.5)
        assert align_chapters(chapters, VideoScan()) == ChapterAlignment((0.0, 12.5))
