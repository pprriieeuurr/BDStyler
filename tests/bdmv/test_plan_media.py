"""Plan of an analyzed title: audio copied or converted, warnings drawn from compliance."""

from __future__ import annotations

import dataclasses
import json

import pytest

from bdstyler.bdmv.plan import (
    AudioPlan,
    audio_plan_for,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Ac3BitRate,
    AudioStreamInfo,
    EncodingMode,
    FrameRate,
    Project,
    ScanType,
)

from .film_support import analyze_film, film_warnings


class TestAudio:
    def test_conformant_ac3_is_copied_and_truehd_is_converted_with_a_warning(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        plan = compile_project(sample_project)
        ac3, truehd = plan.titles[0].audio
        assert ac3 == AudioPlan(codec="ac3", channels=6, language="fre", stream_index=1, copy=True)
        assert truehd == AudioPlan(codec="ac3", channels=6, language="eng", stream_index=2)
        lossy = [w for w in plan.warnings if w.code == "title.audio_lossy"]
        assert len(lossy) == 1 and lossy[0].title_id == film.id
        assert "piste audio 2 (TrueHD 7.1" in lossy[0].message

    def test_non_conformant_ac3_is_reencoded_without_a_lossy_warning(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(
            sample_project,
            audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, sample_rate=44_100)],
        )
        plan = compile_project(sample_project)
        assert plan.titles[0].audio[0].copy is False
        assert "title.audio_lossy" not in film_warnings(plan, film)  # already lossy at the source

    def test_copy_survives_the_json_roundtrip(self, sample_project: Project) -> None:
        analyze_film(sample_project)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan


class TestAc3BitRate:
    """The ``ac3_bit_rate`` of the disc: asked of the encoder for what is converted, only."""

    @staticmethod
    def rates(plan_audio: tuple[AudioPlan, ...]) -> list[int | None]:
        return [audio.bit_rate for audio in plan_audio]

    def test_a_default_project_asks_for_no_rate(self, sample_project: Project) -> None:
        analyze_film(sample_project)
        plan = compile_project(sample_project)
        assert self.rates(plan.titles[0].audio) == [None, None]

    @pytest.mark.parametrize("rate", [r for r in Ac3BitRate if r is not Ac3BitRate.AUTO])
    def test_what_is_converted_is_asked_at_the_rate_of_the_disc(
        self, sample_project: Project, rate: Ac3BitRate
    ) -> None:
        analyze_film(sample_project)  # a compliant AC-3 5.1 (copied), a TrueHD 7.1 (converted)
        sample_project.disc.ac3_bit_rate = rate
        ac3, truehd = compile_project(sample_project).titles[0].audio
        assert (ac3.copy, ac3.bit_rate) == (True, None)  # a copy keeps the rate it has
        assert (truehd.copy, truehd.codec, truehd.channels) == (False, "ac3", 6)
        assert truehd.bit_rate == int(rate.value) * 1000

    def test_a_stereo_track_and_a_5_1_track_are_asked_the_same_rate(
        self, sample_project: Project
    ) -> None:
        analyze_film(
            sample_project,
            audio=[
                AudioStreamInfo(index=1, codec="aac", channels=2, language="fre"),
                AudioStreamInfo(index=2, codec="dts", channels=6, language="eng"),
            ],
        )
        sample_project.disc.ac3_bit_rate = Ac3BitRate.K384
        stereo, surround = compile_project(sample_project).titles[0].audio
        assert (stereo.channels, stereo.bit_rate) == (2, 384_000)
        assert (surround.channels, surround.bit_rate) == (6, 384_000)

    def test_a_title_that_was_never_analyzed_is_encoded_at_the_rate_too(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.ac3_bit_rate = Ac3BitRate.K256
        assert self.rates(compile_project(sample_project).titles[0].audio) == [256_000]

    def test_the_conversion_of_a_lossless_track_is_still_warned_of(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        sample_project.disc.ac3_bit_rate = Ac3BitRate.K640
        assert "title.audio_lossy" in film_warnings(compile_project(sample_project), film)

    def test_nothing_else_changes_in_the_plan(self, sample_project: Project) -> None:
        analyze_film(sample_project)
        before = compile_project(sample_project)
        sample_project.disc.ac3_bit_rate = Ac3BitRate.K384
        after = compile_project(sample_project)
        assert after.warnings == before.warnings
        assert after.menus == before.menus
        assert [t.chapters for t in after.titles] == [t.chapters for t in before.titles]
        converted = [a for a in after.titles[0].audio if not a.copy]
        assert [a for a in after.titles[0].audio if a.copy] == [
            a for a in before.titles[0].audio if a.copy
        ]
        assert [dataclasses.replace(a, bit_rate=None) for a in converted] == [
            a for a in before.titles[0].audio if not a.copy
        ]

    def test_the_plan_function_gives_a_rate_to_what_is_encoded_only(self) -> None:
        ac3 = AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000)
        aac = AudioStreamInfo(index=2, codec="aac", channels=2)
        assert audio_plan_for(ac3, "eng", 1, 384_000).bit_rate is None  # copied: its own rate
        assert audio_plan_for(aac, "eng", 2, 384_000).bit_rate == 384_000
        assert audio_plan_for(None, "und", None, 384_000).bit_rate == 384_000  # unknown: AC-3
        assert audio_plan_for(aac, "eng", 2).bit_rate is None

    def test_the_rate_survives_the_json_roundtrip(self, sample_project: Project) -> None:
        analyze_film(sample_project)
        sample_project.disc.ac3_bit_rate = Ac3BitRate.K448
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        assert plan.titles[0].audio[1].bit_rate == 448_000

    def test_a_plan_that_predates_the_rate_loads_without_one(self, sample_project: Project) -> None:
        analyze_film(sample_project)
        plan = compile_project(sample_project)
        document = json.loads(plan_to_json(plan))
        for title in document["titles"]:
            for audio in title["audio"]:
                del audio["bit_rate"]
        assert plan_from_json(json.dumps(document)) == plan


class TestVideoWarnings:
    def test_conformant_video_is_reencoded_with_a_warning_in_auto_mode(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        assert "title.video_reencoded" in film_warnings(compile_project(sample_project), film)

    @pytest.mark.parametrize(
        ("mode", "expected", "absent"),
        [
            (EncodingMode.TRANSCODE, set(), {"title.video_reencoded", "title.video_copied"}),
            (EncodingMode.REMUX, {"title.video_copied"}, {"title.video_reencoded"}),
        ],
    )
    def test_explicit_modes(
        self, sample_project: Project, mode: EncodingMode, expected: set[str], absent: set[str]
    ) -> None:
        film = analyze_film(sample_project)
        film.encoding = mode
        found = film_warnings(compile_project(sample_project), film)
        assert expected <= found and not (absent & found)
        assert compile_project(sample_project).titles[0].copy_video is (mode is EncodingMode.REMUX)

    def test_the_copy_is_announced_as_experimental(self, sample_project: Project) -> None:
        film = analyze_film(sample_project)
        film.encoding = EncodingMode.REMUX
        assert film.media is not None and film.media.video is not None
        film.media.video.bit_rate = 25_000_000
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and plan.titles[0].copy_bps == 25_000_000
        message = next(w.message for w in plan.warnings if w.code == "title.video_copied")
        assert message.startswith(
            "« Film » : vidéo copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) — "
        )
        assert "à vérifier sur une platine" in message and "images clés les plus proches" in message
        assert "IDR" not in message  # a chapter goes on a key picture that is no IDR one as well
        assert "trames" not in message  # the fields are for the interlaced formats
        assert plan_from_json(plan_to_json(plan)) == plan

    @pytest.mark.parametrize(
        ("codec", "disc_rate", "analyzed", "reason"),
        [
            ("hevc", FPS_23_976, True, "codec HEVC non admis (H.264, MPEG-2 ou VC-1)"),
            (
                "h264",
                FPS_25,
                True,
                "cadence de 23.976 i/s, celle du disque est de 25 i/s ; il faut un disque 1080p "
                "à 23.976 i/s, à régler dans la fenêtre de compilation",
            ),
            ("h264", FPS_23_976, False, "titre non analysé"),
        ],
    )
    def test_a_copy_that_cannot_be_made_is_encoded(
        self,
        sample_project: Project,
        codec: str,
        disc_rate: FrameRate,
        analyzed: bool,
        reason: str,
    ) -> None:
        film = analyze_film(sample_project, codec=codec)
        if not analyzed:
            film.media = None
        film.encoding = EncodingMode.REMUX
        sample_project.disc.frame_rate = disc_rate
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].copy_bps is None
        message = next(w.message for w in plan.warnings if w.code == "title.copy_refused")
        assert message == (
            f"« Film » : copie de la vidéo impossible ({reason}), elle sera ré-encodée."
        )
        assert "title.video_copied" not in film_warnings(plan, film)

    @pytest.mark.parametrize(
        ("video_rate", "size", "expected"),
        [
            (25_000_000, 12_000_000_000, 25_000_000),  # the analysis's rate first
            (None, 9_000_000_000, 20_000_000 - 448_000),  # the file less its known sound
            (None, None, None),
        ],
    )
    def test_the_room_of_a_copy(
        self,
        sample_project: Project,
        video_rate: int | None,
        size: int | None,
        expected: int | None,
    ) -> None:
        film = analyze_film(sample_project)  # an hour, AC-3 at 448 kb/s and TrueHD of no rate
        film.encoding = EncodingMode.REMUX
        assert film.media is not None and film.media.video is not None
        film.media.video.bit_rate = video_rate
        film.media.size_bytes = size
        assert compile_project(sample_project).titles[0].copy_bps == expected

    def test_a_slot_is_not_copied(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.source_path = None
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project, slots=True)
        assert not plan.titles[0].copy_video
        assert not {"title.video_copied", "title.copy_refused"} & film_warnings(plan, film)

    def test_non_conformant_video_is_converted_silently(self, sample_project: Project) -> None:
        film = analyze_film(sample_project, codec="hevc")
        assert "title.video_reencoded" not in film_warnings(compile_project(sample_project), film)

    def test_frame_rate_conversion_is_reported(self, sample_project: Project) -> None:
        film = analyze_film(sample_project, frame_rate=FPS_25, scan=ScanType.INTERLACED)
        plan = compile_project(sample_project)
        found = film_warnings(plan, film)
        # the interlaced source is deinterlaced (AUTO): no warning of a comb, a note of the filter
        assert {"title.frame_rate_resampled", "title.deinterlaced"} <= found
        assert "title.interlaced_source" not in found
        (note,) = [w for w in plan.warnings if w.code == "title.frame_rate_resampled"]
        # the warning says what is done, with the numbers (the table is tested on its own)
        assert note.message == (
            "« Film » : 25 i/s convertis en 23.976 i/s pour le disque : images supprimées au "
            "rythme de 1 par seconde (une sur 24), léger à-coup à chaque fois."
        )

    def test_same_frame_rate_and_progressive_source_say_nothing(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        found = film_warnings(compile_project(sample_project), film)
        silent = {"title.frame_rate_resampled", "title.interlaced_source", "title.deinterlaced"}
        assert not silent & found
