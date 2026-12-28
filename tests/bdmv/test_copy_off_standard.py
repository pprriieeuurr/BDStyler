"""The forced copy of a video beyond the Blu-ray standard: 1080p at 50 or 59.94 pictures a second
(EXPERIMENTAL, ``copy_rules.OFF_STANDARD_RULES``), declared as such in the files of its title only.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.compliance import check_copy, skipped_by_forcing
from bdstyler.bdmv.copy_rules import (
    COPY_RULES,
    OFF_STANDARD_RULES,
    describe_copy,
    off_standard_rule,
)
from bdstyler.bdmv.off_standard import declare_in_index, declared_rates
from bdstyler.bdmv.plan import (
    DiscPlan,
    PlanError,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.bdmv.video_copy import copy_problems
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    EncodingMode,
    FrameRate,
    Project,
    ScanType,
    Title,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendError

from .copy_support import gop, scan_of, write_clip
from .film_support import analyze_film, film_warnings
from .writer_support import FakeDisc, Prepared, media, option

HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
#: A 1080p50 video at level 4.2, as a camera records it.
VIDEO = VideoStreamInfo(
    index=0,
    codec="h264",
    profile="High",
    level="4.2",
    width=1920,
    height=1080,
    pixel_format="yuv420p",
    frame_rate=FPS_50,
    average_frame_rate=FPS_50,
)


class TestTheRows:
    def test_they_are_1080p_at_50_and_59_94_up_to_level_4_2(self) -> None:
        assert [
            (rule.video_format, rule.size, rule.rate, rule.scan, rule.sar, rule.max_level_idc)
            for rule in OFF_STANDARD_RULES
        ] == [
            (HD_1080, (1920, 1080), FPS_50, ScanType.PROGRESSIVE, (1, 1), 42),
            (HD_1080, (1920, 1080), FPS_59_94, ScanType.PROGRESSIVE, (1, 1), 42),
        ]
        # they are not formats of a disc: nothing lists them among those of the table
        assert not {(rule.size, rule.rate) for rule in OFF_STANDARD_RULES} & {
            (rule.size, rule.rate) for rule in COPY_RULES
        }

    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94])
    def test_such_a_video_has_one_on_a_1080_disc(self, rate: FrameRate) -> None:
        video = dataclasses.replace(VIDEO, frame_rate=rate)
        rule = off_standard_rule(video, HD_1080)
        assert rule is not None and rule.rate == rate

    @pytest.mark.parametrize(
        "changes",
        [
            {"frame_rate": FrameRate(60, 1)},  # exactly 60: no code for it
            {"frame_rate": FPS_25},
            {"frame_rate": FPS_29_97},
            {"frame_rate": None},
            {"width": 1440},
            {"height": 800},
            {"scan_type": ScanType.INTERLACED},
            {"codec": "hevc"},
        ],
    )
    def test_no_other_video_has_one(self, changes: dict[str, Any]) -> None:
        assert off_standard_rule(dataclasses.replace(VIDEO, **changes), HD_1080) is None

    def test_none_on_a_720_disc(self) -> None:
        assert off_standard_rule(VIDEO, HD_720) is None

    def test_the_copy_is_said_to_be_beyond_the_standard(self) -> None:
        assert describe_copy(VIDEO, HD_1080) == "1920×1080 progressif à 50 i/s, hors norme"
        video = dataclasses.replace(VIDEO, frame_rate=FPS_59_94)
        assert describe_copy(video, HD_1080) == "1920×1080 progressif à 59.94 i/s, hors norme"


class TestTheAnalysis:
    @pytest.mark.parametrize("disc_rate", [FPS_23_976, FPS_25, FPS_29_97])
    def test_only_a_forced_copy_takes_it_whatever_the_rate_of_the_disc(
        self, disc_rate: FrameRate
    ) -> None:
        assert check_copy(VIDEO, disc_rate, HD_1080, True) == ()
        refused = check_copy(VIDEO, disc_rate, HD_1080)
        assert "niveau 4.2 (4.1 au plus)" in refused  # not forced: the standard speaks

    @pytest.mark.parametrize(
        ("changes", "reason"),
        [
            ({"level": "5.0"}, "niveau 5.0 (4.2 au plus)"),
            ({"level": None}, "niveau inconnu (4.2 au plus)"),
            ({"profile": "High 10"}, "profil High 10 non admis"),
            ({"profile": None}, "profil inconnu non admis"),
            (
                {"pixel_format": "yuv422p"},
                "échantillonnage yuv422p (yuv420p 8 bits attendu)",
            ),
            (  # a phone's variable rate: 50 announced, 47 on average
                {"average_frame_rate": FrameRate(47, 1)},
                "cadence variable : 47.000 i/s en moyenne, 50 annoncées",
            ),
            ({"bit_rate": 50_000_000}, "débit 50.0 Mb/s (40 Mb/s au plus)"),  # XAVC S
        ],
    )
    def test_the_forced_copy_beyond_the_standard_keeps_these_checks(
        self, changes: dict[str, Any], reason: str
    ) -> None:
        video = dataclasses.replace(VIDEO, **changes)
        assert check_copy(video, FPS_23_976, HD_1080, True) == (reason,)

    def test_the_most_a_disc_takes_is_taken(self) -> None:
        video = dataclasses.replace(VIDEO, bit_rate=40_000_000)
        assert check_copy(video, FPS_23_976, HD_1080, True) == ()

    def test_a_720_disc_and_the_rate_of_60_refuse_it_forced_or_not(self) -> None:
        assert check_copy(VIDEO, FPS_50, HD_720, True)
        video = dataclasses.replace(VIDEO, frame_rate=FrameRate(60, 1))
        assert check_copy(video, FPS_23_976, HD_1080, True)

    def test_what_it_goes_without_is_what_the_analysis_finds(self) -> None:
        assert "niveau 4.2 (4.1 au plus)" in skipped_by_forcing(VIDEO)
        four_thirds = dataclasses.replace(VIDEO, display_aspect_ratio="4:3")
        assert "image au format 4:3 (16:9 attendu)" in skipped_by_forcing(four_thirds)


class TestTheExaminationOfTheClip:
    """A forced copy beyond the standard is examined for what its files say of it."""

    @staticmethod
    def problems(
        avc: SimpleNamespace,
        tmp_path: Path,
        *,
        rate: FrameRate = FPS_50,
        timed: FrameRate | None = None,
        forced: bool = True,
        slices: int = 4,
        **sps: Any,
    ) -> list[str]:
        spec = {"level_idc": 42, "timing": (rate.denominator, 2 * rate.numerator, True), **sps}
        scan = scan_of(
            avc,
            tmp_path,
            gop(round(rate.value)) * 2,
            rate=timed or rate,
            slices=slices,
            sps=avc.Sps(**spec).nal(),
        )
        return copy_problems(scan, rate, unchecked=forced, off_standard=True)

    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94])
    def test_a_camera_clip_passes(
        self, avc: SimpleNamespace, tmp_path: Path, rate: FrameRate
    ) -> None:
        assert self.problems(avc, tmp_path, rate=rate) == []

    @pytest.mark.parametrize(
        ("sps", "expected"),
        [
            ({"level_idc": 50}, "niveau 5.0 (4.2 au plus)"),
            ({"profile_idc": 110, "bit_depth": 10}, "profil High 10 non admis"),
            ({"frame_mbs_only": False}, "codage entrelacé (images progressives attendues)"),
        ],
    )
    def test_what_the_stream_says_of_itself_is_kept_for_it(
        self, avc: SimpleNamespace, tmp_path: Path, sps: dict[str, Any], expected: str
    ) -> None:
        assert expected in self.problems(avc, tmp_path, **sps)

    def test_a_picture_of_another_size_is_refused(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        (problem,) = self.problems(avc, tmp_path, width_mbs=80)
        assert problem.startswith("image de 1280×1080")

    def test_pictures_that_do_not_come_at_the_declared_rate_are_refused(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        (problem,) = self.problems(avc, tmp_path, timed=FrameRate(40, 1))
        assert problem == "cadence variable : 40.00 i/s en moyenne dans la copie, 50 annoncées"

    def test_a_video_too_heavy_for_a_disc_is_refused(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Whatever the analysis said of it (a transport stream says no bit rate): the clip made
        is measured. The limit is what the stream of a disc leaves the picture.
        """
        sps = avc.Sps(level_idc=42, timing=(1, 100, True)).nal()
        scan = scan_of(avc, tmp_path, gop(50) * 2, rate=FPS_50, sps=sps)  # 2 s of pictures

        def problems(mbps: float, *, limit: int = 40_000_000) -> list[str]:
            heavy = dataclasses.replace(scan, video_bytes=round(mbps * 1_000_000 * 2 / 8))
            return copy_problems(heavy, FPS_50, peak_limit=limit, unchecked=True, off_standard=True)

        assert problems(39.9) == []
        assert problems(50) == ["débit de 50.0 Mbit/s en moyenne dans la copie (40.0 au plus)"]
        # a heavy sound that is kept leaves less: the limit that the writer gives for the title
        assert problems(35, limit=30_000_000) == [
            "débit de 35.0 Mbit/s en moyenne dans la copie (30.0 au plus)"
        ]
        # a forced copy of a format of the standard goes without this check, as before
        standard = scan_of(avc, tmp_path, gop(24) * 2)
        heavy = dataclasses.replace(standard, video_bytes=25_000_000)
        assert copy_problems(heavy, FPS_23_976, unchecked=True) == []

    def test_the_examination_of_a_standard_copy_tells_what_it_went_without(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The writer compares the two for the warning of a forced copy, this one included."""
        assert self.problems(avc, tmp_path, slices=2) == []
        (problem,) = self.problems(avc, tmp_path, forced=False, slices=2)
        assert problem.endswith("images en moins de 4 tranches")

    def test_a_title_that_is_not_beyond_the_standard_has_no_such_row(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A 1080 disc has no format at 50, a 720 disc keeps its own."""
        scan = scan_of(
            avc,
            tmp_path,
            gop(50) * 2,
            rate=FPS_50,
            sps=avc.Sps(level_idc=42, timing=(1, 100, True)).nal(),
        )
        (problem,) = copy_problems(scan, FPS_50, unchecked=True)
        assert problem.startswith("aucun format copiable à 50 i/s sur ce disque")
        problems = copy_problems(scan, FPS_50, video_format=HD_720, unchecked=True)
        assert problems and problems[0].startswith("image de 1920×1080")
        assert copy_problems(scan, FPS_50, video_format=HD_720, off_standard=True)[0].startswith(
            "aucun format copiable à 50 i/s sur ce disque"
        )


def forced_film(project: Project, *, level: str = "4.2", **video: Any) -> Title:
    """The film of ``project`` as a 1080p50 video whose copy the user forces."""
    film = analyze_film(project, **{"frame_rate": FPS_50, **video})
    assert film.media is not None and film.media.video is not None
    film.media.video.level = level
    film.media.video.bit_rate = 25_000_000
    film.encoding, film.copy_unchecked = EncodingMode.REMUX, True
    return film


def message(plan: DiscPlan, code: str) -> str:
    (found,) = [warning.message for warning in plan.warnings if warning.code == code]
    return found


class TestThePlan:
    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94])
    def test_the_title_has_a_rate_of_its_own_and_says_it(
        self, sample_project: Project, rate: FrameRate
    ) -> None:
        film = forced_film(sample_project, frame_rate=rate)
        plan = compile_project(sample_project)
        title, bonus = plan.titles
        assert title.copy_video and title.copy_unchecked and title.video_rate == rate
        assert plan.rate_of(title) == rate and plan.frame_rate == FPS_23_976
        assert bonus.video_rate is None and plan.rate_of(bonus) == FPS_23_976
        forced = message(plan, "title.video_copied")
        assert forced.startswith(
            "« Film » : copie forcée de la vidéo, sans ré-encodage (1920×1080 progressif à "
            f"{rate.label} i/s, hors norme) — expérimental, à vos risques : les contrôles des "
            "images de référence, du HRD, des tranches et des images clés sont ignorés"
        )  # the level is checked: the message does not say otherwise
        assert "Contrôles de l'analyse ignorés : niveau 4.2 (4.1 au plus)" in forced
        assert message(plan, "title.video_off_standard") == (
            f"« Film » : hors de la norme Blu-ray, qui n'a pas de 1080p à {rate.label} i/s. Les "
            "fichiers de ce titre le déclarent quand même ; les menus et les autres titres "
            "gardent le format et la cadence du disque. Des platines peuvent refuser de le "
            "lire : expérimental, jamais essayé sur une platine."
        )
        assert "title.video_reencoded" not in film_warnings(plan, film)
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_copy_that_is_not_forced_is_encoded_and_told_of_the_box(
        self, sample_project: Project
    ) -> None:
        film = forced_film(sample_project)
        film.copy_unchecked = False
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert not title.copy_video and title.video_rate is None
        assert {"title.copy_refused", "title.copy_forceable"} <= film_warnings(plan, film)
        assert "title.video_off_standard" not in film_warnings(plan, film)

    def test_a_title_that_is_encoded_is_not_declared_beyond_the_standard(
        self, sample_project: Project
    ) -> None:
        film = forced_film(sample_project)
        film.encoding = EncodingMode.AUTO  # the box has no meaning then
        plan = compile_project(sample_project)
        assert plan.titles[0].video_rate is None
        assert "title.video_off_standard" not in film_warnings(plan, film)

    @pytest.mark.parametrize(
        ("changes", "reason"),
        [
            ({"level": "5.0"}, "niveau 5.0 (4.2 au plus)"),
            ({"frame_rate": FrameRate(60, 1)}, "60.000 images par seconde"),
            ({"average_frame_rate": FrameRate(47, 1)}, "cadence variable"),
        ],
    )
    def test_what_cannot_be_forced_stops_the_compilation(
        self, sample_project: Project, changes: dict[str, Any], reason: str
    ) -> None:
        forced_film(sample_project, **changes)
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        (issue,) = stopped.value.issues
        assert issue.code == "title.copy_forced_refused" and reason in issue.message

    @pytest.mark.parametrize(("level", "advised"), [("4.2", True), ("5.0", False)])
    def test_a_720_disc_does_not_take_it_and_says_which_disc_does(
        self, sample_project: Project, level: str, advised: bool
    ) -> None:
        apply_video_format(sample_project, HD_720)
        sample_project.disc.frame_rate = FPS_50
        forced_film(sample_project, level=level)
        with pytest.raises(PlanError) as stopped:
            compile_project(sample_project)
        (issue,) = stopped.value.issues
        hint = "il faut un disque 1080p, à régler dans la fenêtre de compilation"
        assert (hint in issue.message) is advised


class TestTheDeclarationsOfBdmvkit:
    def test_the_two_rates_are_declared_for_as_long_as_a_disc_is_written(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        before = dict(formats.FORMATS)
        assert (50, 1) not in before and (60000, 1001) not in before
        assert (50, 2) not in before and (60000, 2002) not in before
        with declared_rates():
            with declared_rates():
                assert formats.FORMATS[(50, 1)] == (6, 6)
                assert formats.FORMATS[(60000, 1001)] == (6, 7)
                assert formats.FORMATS[(50, 2)] == (6, 3)  # progressive pictures at 25
                assert formats.FORMATS[(60000, 2002)] == (6, 4)  # and at 29.97
            assert (50, 1) in formats.FORMATS  # the outer writing still uses them
        assert before == formats.FORMATS
        with pytest.raises(RuntimeError), declared_rates():
            raise RuntimeError("a disc that fails")
        assert before == formats.FORMATS

    def test_the_index_is_given_the_codes_of_the_disc(self, tmp_path: Path) -> None:
        hdmv = pytest.importorskip("bdmvkit.hdmv")
        for folder in (tmp_path / "BDMV", tmp_path / "BDMV" / "BACKUP"):
            folder.mkdir(parents=True, exist_ok=True)
            # an index whose first title is 1080p50, as bdmvkit writes it
            (folder / "index.bdmv").write_bytes(hdmv.index_bdmv([0, 1], 2, 3, 6, 6))
        declare_in_index(tmp_path, (6, 1))
        expected = hdmv.index_bdmv([0, 1], 2, 3, 6, 1)  # 1080p23.976, nothing else changed
        assert (tmp_path / "BDMV" / "index.bdmv").read_bytes() == expected
        assert (tmp_path / "BDMV" / "BACKUP" / "index.bdmv").read_bytes() == expected


def camera_clip(avc: SimpleNamespace, folder: Path, *, level_idc: int = 42) -> bytes:
    """The video that a copy of a 4 s 1080p50 film carries: one IDR picture each second."""
    sps = avc.Sps(level_idc=level_idc, timing=(1, 100, True)).nal()
    path = folder / "camera.m2ts"
    return write_clip(avc, path, gop(50) * 4, rate=FPS_50, sps=sps).read_bytes()


class TestTheWriter:
    @pytest.fixture
    def plan(
        self, fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
    ) -> DiscPlan:
        """The plan of the sample project, its film (4 s) a forced copy of a 1080p50 video."""
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0)
        fake_kit.copied_video = camera_clip(avc, tmp_path)
        film, bonus = prepared.plan.titles
        film = dataclasses.replace(
            film, copy_video=True, copy_unchecked=True, video_rate=FPS_50, chapters=(0.0,)
        )
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    @staticmethod
    def write(plan: DiscPlan, prepared: Prepared) -> Any:
        return BdmvkitWriter().write(plan, prepared.assets, prepared.out)

    @pytest.fixture
    def table(
        self, fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> dict[tuple[int, int], tuple[int, int]]:
        """The formats of the simulated bdmvkit, which the writing completes while it lasts."""
        formats = sys.modules["bdmvkit.formats"]
        table = {(24000, 1001): (6, 1)}
        monkeypatch.setattr(formats, "FORMATS", table, raising=False)
        monkeypatch.setattr(formats, "video_codes", table.get, raising=False)
        return table

    @pytest.fixture
    def indexed(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
        """The codes that the index of the disc is given (the simulated one has none)."""
        codes: list[tuple[int, int]] = []
        monkeypatch.setattr(
            bdmvkit_writer, "declare_in_index", lambda out, given: codes.append(given)
        )
        return codes

    def test_the_title_is_added_at_its_own_rate_and_the_index_keeps_the_disc_s(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        indexed: list[tuple[int, int]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        declared: list[bool] = []
        add_title: Callable[..., int] = FakeDisc.add_title

        def watched(disc: FakeDisc, clip: str, **options: Any) -> int:
            declared.append((50, 1) in table)
            return add_title(disc, clip, **options)

        monkeypatch.setattr(FakeDisc, "add_title", watched)
        self.write(plan, prepared)
        film, bonus = FakeDisc.instances[0].titles
        assert film["fps"] == (50, 1) and bonus["fps"] == (24000, 1001)
        assert {menu["fps"] for menu in FakeDisc.instances[0].menus} == {(24000, 1001)}
        assert declared == [True, True] and (50, 1) not in table  # only while it is written
        assert indexed == [(6, 1)]
        assert option(fake_kit.encodes[0]["command"], "-c:v") == "copy"

    def test_a_disc_without_such_a_title_is_written_as_it_always_was(
        self,
        prepared: Prepared,
        plan: DiscPlan,
        indexed: list[tuple[int, int]],
    ) -> None:
        film, bonus = plan.titles
        film = dataclasses.replace(film, copy_video=False, copy_unchecked=False, video_rate=None)
        self.write(dataclasses.replace(plan, titles=(film, bonus)), prepared)
        assert not indexed
        assert {title["fps"] for title in FakeDisc.instances[0].titles} == {(24000, 1001)}

    def test_a_clip_that_the_stream_does_not_allow_stops_the_compilation(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = camera_clip(avc, tmp_path, level_idc=50)
        with pytest.raises(BackendError, match=r"niveau 5\.0 \(4\.2 au plus\)"):
            self.write(plan, prepared)
        assert (50, 1) not in table  # left as it was by a writing that stopped

    def test_a_clip_too_heavy_for_a_disc_stops_the_compilation(
        self,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The writer measures the clip it makes: 25 MB of picture in 4 s are 50 Mbit/s."""
        examine = bdmvkit_writer.scan_video

        def heavy(clip: Path, **options: Any) -> Any:
            return dataclasses.replace(examine(clip, **options), video_bytes=25_000_000)

        monkeypatch.setattr(bdmvkit_writer, "scan_video", heavy)
        with pytest.raises(BackendError, match=r"débit de 50\.0 Mbit/s en moyenne"):
            self.write(plan, prepared)

    @pytest.mark.parametrize("degrees", [90, -90, -180])
    def test_a_video_to_be_turned_is_not_copied(
        self, fake_kit: SimpleNamespace, prepared: Prepared, plan: DiscPlan, degrees: int
    ) -> None:
        """A phone held upright: encoded, its pictures are turned; a copy would show them lying
        on their side. Nothing is converted nor written when the copy is refused.
        """
        fake_kit.rotations["film.mkv"] = degrees
        match = f"vidéo tournée de {abs(degrees)}°, qu'une copie ne redresse pas"
        with pytest.raises(BackendError, match=match):
            self.write(plan, prepared)
        assert not fake_kit.encodes and not FakeDisc.instances

    def test_only_a_copy_beyond_the_standard_looks_at_the_rotation(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        indexed: list[tuple[int, int]],
    ) -> None:
        fake_kit.rotations["bonus.mkv"] = 90  # encoded: FFmpeg turns it
        self.write(plan, prepared)
        assert [title["fps"] for title in FakeDisc.instances[0].titles] == [(50, 1), (24000, 1001)]

    def test_a_rate_of_its_own_is_only_for_a_forced_copy_on_a_1080_disc(
        self, fake_kit: SimpleNamespace, plan: DiscPlan
    ) -> None:
        film, bonus = plan.titles
        writer = BdmvkitWriter()
        assert writer.unsupported(plan) == []
        for changed in (
            dataclasses.replace(film, copy_unchecked=False),
            dataclasses.replace(film, copy_video=False, copy_unchecked=False),
            dataclasses.replace(film, video_rate=FrameRate(60, 1)),
        ):
            problems = writer.unsupported(dataclasses.replace(plan, titles=(changed, bonus)))
            assert problems == [
                f"« Film » : une vidéo à {changed.video_rate.label} i/s n'est écrite que par "
                "une copie forcée, sur un disque 1080"
            ]


class TestTheWriterOfProgressivePicturesAt25:
    """A forced copy of 1920×1080 progressive pictures onto a 1080 disc at 25: its title is
    declared 1080p at the disc's rate, the rest of the disc staying 1080i.
    """

    @pytest.fixture
    def plan(
        self, fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
    ) -> DiscPlan:
        """The plan of the sample project at 25, its film (4 s) a forced copy of 1080p25."""
        found = media(Path("film.mkv"), seconds=4.0)
        found.video = VideoStreamInfo(
            index=0,
            codec="h264",
            width=1920,
            height=1080,
            frame_rate=FPS_25,
            scan_type=ScanType.PROGRESSIVE,
        )
        fake_kit.media["film.mkv"] = found
        sps = avc.Sps(timing=(1, 50, True)).nal()
        clip = write_clip(avc, tmp_path / "camera.m2ts", gop(25) * 4, rate=FPS_25, sps=sps)
        fake_kit.copied_video = clip.read_bytes()
        film, bonus = prepared.plan.titles
        film = dataclasses.replace(
            film, copy_video=True, copy_unchecked=True, declared_progressive=True, chapters=(0.0,)
        )
        return dataclasses.replace(prepared.plan, frame_rate=FPS_25, titles=(film, bonus))

    @pytest.fixture
    def table(
        self, fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> dict[tuple[int, int], tuple[int, int]]:
        """The formats of the simulated bdmvkit: that of a 25 disc."""
        formats = sys.modules["bdmvkit.formats"]
        table = {(25, 1): (4, 3)}
        monkeypatch.setattr(formats, "FORMATS", table, raising=False)
        monkeypatch.setattr(formats, "video_codes", table.get, raising=False)
        return table

    @pytest.fixture
    def indexed(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
        """The codes that the index of the disc is given (the simulated one has none)."""
        codes: list[tuple[int, int]] = []
        monkeypatch.setattr(
            bdmvkit_writer, "declare_in_index", lambda out, given: codes.append(given)
        )
        return codes

    def test_its_title_is_declared_1080p_and_the_note_says_what_is_skipped(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        indexed: list[tuple[int, int]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        declared: list[tuple[int, int] | None] = []
        add_title: Callable[..., int] = FakeDisc.add_title

        def watched(disc: FakeDisc, clip: str, **options: Any) -> int:
            declared.append(table.get(options["fps"]))
            return add_title(disc, clip, **options)

        monkeypatch.setattr(FakeDisc, "add_title", watched)
        result = TestTheWriter.write(plan, prepared)
        film, bonus = FakeDisc.instances[0].titles
        assert film["fps"] == (50, 2) and bonus["fps"] == (25, 1)
        assert declared == [(6, 3), (4, 3)]  # 1080p for the copy, 1080i for the rest
        assert table == {(25, 1): (4, 3)}  # left as it was once the disc is written
        assert {menu["fps"] for menu in FakeDisc.instances[0].menus} == {(25, 1)}
        assert indexed == [(4, 3)]
        assert option(fake_kit.encodes[0]["command"], "-c:v") == "copy"
        notes = " ".join(result.warnings)
        assert "codage progressif (images entrelacées attendues)" in notes

    @pytest.mark.parametrize("read", [True, None], ids=["header read", "header unread"])
    def test_a_clip_that_says_it_is_psf_is_declared_as_the_disc_is(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        table: dict[tuple[int, int], tuple[int, int]],
        indexed: list[tuple[int, int]],
        avc: SimpleNamespace,
        tmp_path: Path,
        read: bool | None,
    ) -> None:
        """A plan made from an analysis that did not read the header: the clip that is copied
        says how its pictures are coded, whether or not the writer's own analysis read it.
        """
        fake_kit.media["film.mkv"].video.interlaced_coding = read
        sps = avc.Sps(
            timing=(1, 50, True), frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2)
        ).nal()
        clip = write_clip(
            avc, tmp_path / "export.m2ts", gop(25) * 4, rate=FPS_25, sps=sps, field_pic=False
        )
        fake_kit.copied_video = clip.read_bytes()
        TestTheWriter.write(plan, prepared)
        assert FakeDisc.instances[0].titles[0]["fps"] == (25, 1)

    @pytest.mark.parametrize("degrees", [90, -180])
    def test_a_video_to_be_turned_is_not_copied(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        degrees: int,
    ) -> None:
        fake_kit.rotations["film.mkv"] = degrees
        match = f"vidéo tournée de {abs(degrees)}°, qu'une copie ne redresse pas"
        with pytest.raises(BackendError, match=match):
            TestTheWriter.write(plan, prepared)
        assert not fake_kit.encodes and not FakeDisc.instances

    def psf(self, fake_kit: SimpleNamespace, plan: DiscPlan, *, forced: bool) -> DiscPlan:
        """``plan`` with a PsF film to be turned, its copy ``forced`` or not."""
        fake_kit.media["film.mkv"].video.interlaced_coding = True
        fake_kit.rotations["film.mkv"] = 90
        film, bonus = plan.titles
        film = dataclasses.replace(film, copy_unchecked=forced, declared_progressive=False)
        return dataclasses.replace(plan, titles=(film, bonus))

    def test_a_psf_video_to_be_turned_is_encoded_which_turns_it(
        self, fake_kit: SimpleNamespace, prepared: Prepared, plan: DiscPlan
    ) -> None:
        result = TestTheWriter.write(self.psf(fake_kit, plan, forced=False), prepared)
        commands = [made["command"] for made in fake_kit.encodes]
        assert [option(command, "-c:v") for command in commands] == ["x264", "x264"]
        assert (
            "« Film » : copie de la vidéo refusée après examen (vidéo tournée de 90°, qu'une "
            "copie ne redresse pas) ; elle a été ré-encodée." in result.warnings
        )

    def test_a_forced_copy_of_a_psf_video_to_be_turned_stops_the_compilation(
        self, fake_kit: SimpleNamespace, prepared: Prepared, plan: DiscPlan
    ) -> None:
        with pytest.raises(BackendError, match="la copie forcée de la vidéo est impossible"):
            TestTheWriter.write(self.psf(fake_kit, plan, forced=True), prepared)
        assert not fake_kit.encodes

    def test_it_is_only_for_a_forced_copy_on_a_1080_disc_at_25_or_29_97(
        self, fake_kit: SimpleNamespace, plan: DiscPlan
    ) -> None:
        film, bonus = plan.titles
        writer = BdmvkitWriter()
        assert writer.unsupported(plan) == []
        refused = [
            dataclasses.replace(plan, frame_rate=FPS_23_976),
            dataclasses.replace(
                plan, titles=(dataclasses.replace(film, copy_unchecked=False), bonus)
            ),
        ]
        for changed in refused:
            assert writer.unsupported(changed) == [
                f"« Film » : une vidéo à {changed.frame_rate.label} i/s n'est écrite que par "
                "une copie forcée, sur un disque 1080"
            ]
