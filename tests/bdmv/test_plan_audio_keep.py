"""The plan of a track marked ``KEEP`` (EXPERIMENTAL): DTS copied, lossless written as LPCM, what
cannot be kept converted with the reason; ``AUTO`` — the default — as it always was.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from bdstyler.bdmv.compliance import is_lossless
from bdstyler.bdmv.plan import (
    AudioPlan,
    audio_decision,
    audio_plan_for,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.tracks import with_audio_mode
from bdstyler.models import (
    AudioMode,
    AudioStreamInfo,
    Project,
    TrackSelection,
)

from .film_support import analyze_film

KEPT = "title.audio_kept"
NOT_KEPT = "title.audio_not_kept"
LOSSY = "title.audio_lossy"


def stream(codec: str, **fields: Any) -> AudioStreamInfo:
    base: dict[str, Any] = {"index": 1, "codec": codec, "channels": 6, "language": "eng"}
    return AudioStreamInfo(**{**base, **fields})


#: The sources of the tests, under the names the user knows them by.
SOURCES: dict[str, AudioStreamInfo] = {
    "ac3": stream("ac3", bit_rate=448_000),
    "ac3_640": stream("ac3", bit_rate=768_000),
    "dts": stream("dts", profile="DTS", bit_rate=1_509_000),
    "dts_hd_ma": stream("dts", profile="DTS-HD MA", channels=8, bit_rate=5_000_000),
    "dts_hd_ma_96k": stream("dts", profile="DTS-HD MA", sample_rate=96_000),
    "dts_express": stream("dts", profile="DTS Express"),
    "truehd": stream("truehd", bit_depth=24, channel_layout="5.1(side)"),
    "truehd_7_1": stream("truehd", channels=8, bit_depth=24, channel_layout="7.1"),
    "truehd_192k_7_1": stream(
        "truehd", channels=8, sample_rate=192_000, bit_depth=24, channel_layout="7.1"
    ),
    "flac_96k": stream("flac", sample_rate=96_000, bit_depth=24, channel_layout="5.1"),
    "flac_mono": stream("flac", channels=1, bit_depth=16, channel_layout="mono"),
    "flac_cd": stream(
        "flac", channels=2, sample_rate=44_100, bit_depth=16, channel_layout="stereo"
    ),
    "pcm": stream("pcm_s16le", channels=2, bit_depth=16, channel_layout="stereo"),
    "eac3": stream("eac3"),
    "aac": stream("aac", channels=2),
}


def plan_of(
    project: Project, audio: AudioStreamInfo, mode: AudioMode = AudioMode.KEEP
) -> tuple[AudioPlan, dict[str, str]]:
    """The only track of a film made from ``audio`` as the user marked it, and the messages of the
    plan's warnings, by code, about the film.
    """
    film = analyze_film(project, audio=[audio])
    film.audio_tracks = with_audio_mode(film.audio_tracks, audio.index, mode)
    plan = compile_project(project)
    (track,) = plan.titles[0].audio
    return track, {
        w.code: w.message
        for w in plan.warnings
        if w.title_id == film.id and w.code.startswith("title.audio")
    }


class TestDefaultsAreWhatTheyWereBefore:
    """No track is kept unless the user said so: the discs of every project are the same."""

    def test_a_track_is_automatic_by_default(self) -> None:
        assert TrackSelection(stream_index=1).audio_mode is AudioMode.AUTO
        assert [mode.value for mode in AudioMode] == ["auto", "keep"]

    @pytest.mark.parametrize(
        ("source", "channels", "copy", "lossy"),
        [
            ("ac3", 6, True, False),
            ("ac3_640", 6, False, False),
            ("dts", 6, False, False),  # a DTS core is lossy at the source
            ("dts_hd_ma", 6, False, True),  # converted to 5.1, with a loss
            ("truehd", 6, False, True),
            ("truehd_7_1", 6, False, True),
            ("flac_96k", 6, False, True),
            ("flac_mono", 2, False, True),
            ("pcm", 2, False, True),
            ("eac3", 6, False, False),
            ("aac", 2, False, False),
        ],
    )
    def test_a_source_is_copied_or_converted_to_ac3_as_it_always_was(
        self, sample_project: Project, source: str, channels: int, copy: bool, lossy: bool
    ) -> None:
        track, messages = plan_of(sample_project, SOURCES[source], AudioMode.AUTO)
        assert track == AudioPlan(
            codec="ac3", channels=channels, language="eng", stream_index=1, copy=copy
        )
        assert set(messages) == ({LOSSY} if lossy else set())

    def test_the_lossy_warning_is_worded_as_it_was(self, sample_project: Project) -> None:
        _, messages = plan_of(sample_project, SOURCES["truehd_7_1"], AudioMode.AUTO)
        assert "la piste audio 1 (TrueHD 7.1" in messages[LOSSY]
        assert messages[LOSSY].endswith("sera convertie en AC-3 6 canaux, avec perte.")

    def test_a_track_that_is_kept_in_the_project_but_not_asked_is_automatic(
        self, sample_project: Project
    ) -> None:
        track, messages = plan_of(sample_project, SOURCES["dts"], AudioMode.AUTO)
        assert (track.codec, track.copy) == ("ac3", False) and messages == {}

    def test_the_function_of_the_panel_decides_as_the_plan_does(self) -> None:
        for source in SOURCES.values():
            decision = audio_decision(source, "eng", 1)
            assert decision.reason is None
            assert decision.plan == audio_plan_for(source, "eng", 1)
            assert audio_plan_for(source, "eng", 1).codec == "ac3"


class TestKeepTheSoundThatCanBeKept:
    def test_a_dts_core_is_copied_and_declared_dts(self, sample_project: Project) -> None:
        track, messages = plan_of(sample_project, SOURCES["dts"])
        assert track == AudioPlan(
            codec="dts", channels=6, language="eng", stream_index=1, copy=True, source_bps=1_509_000
        )
        assert set(messages) == {KEPT}
        assert "copiée en DTS 5.1" in messages[KEPT] and "expérimental" in messages[KEPT]
        assert "pas complétée par du silence" in messages[KEPT]

    def test_dts_hd_master_audio_is_copied_with_its_rate(self, sample_project: Project) -> None:
        track, messages = plan_of(sample_project, SOURCES["dts_hd_ma_96k"])
        assert (track.codec, track.copy, track.sample_rate, track.channels) == (
            "dtshd_ma",
            True,
            96_000,
            6,
        )
        assert set(messages) == {KEPT} and "DTS-HD MA 5.1" in messages[KEPT]

    def test_truehd_is_copied_with_a_core(self, sample_project: Project) -> None:
        track, messages = plan_of(sample_project, SOURCES["truehd_7_1"])
        assert track == AudioPlan(
            codec="truehd", channels=8, language="eng", stream_index=1, copy=True
        )
        assert set(messages) == {KEPT} and LOSSY not in messages
        assert "copiée en TrueHD 7.1, avec un cœur AC-3 5.1 " in messages[KEPT]
        assert "expérimental" in messages[KEPT]
        assert "pas complétée par du silence" in messages[KEPT]

    def test_lpcm_is_written_from_a_lossless_file_without_a_loss_warning(
        self, sample_project: Project
    ) -> None:
        source = stream("flac", bit_depth=24, channel_layout="5.1(side)")
        track, messages = plan_of(sample_project, source)
        assert track == AudioPlan(
            codec="lpcm", channels=6, language="eng", stream_index=1, bit_depth=24
        )
        assert set(messages) == {KEPT} and LOSSY not in messages
        assert "gardée en LPCM 5.1 24 bits 48 kHz" in messages[KEPT]
        assert "pas complétée" not in messages[KEPT]  # a re-encoded sound is padded: it lasts

    def test_a_flac_at_96_khz_keeps_its_rate(self, sample_project: Project) -> None:
        track, _ = plan_of(sample_project, SOURCES["flac_96k"])
        assert (track.codec, track.sample_rate, track.bit_depth) == ("lpcm", 96_000, 24)

    def test_a_pcm_file_is_written_as_lpcm(self, sample_project: Project) -> None:
        track, messages = plan_of(sample_project, SOURCES["pcm"])
        assert (track.codec, track.channels, track.bit_depth) == ("lpcm", 2, 16)
        assert set(messages) == {KEPT}

    def test_an_ac3_the_disc_takes_stays_a_copy_and_says_nothing(
        self, sample_project: Project
    ) -> None:
        track, messages = plan_of(sample_project, SOURCES["ac3"])
        assert (track.codec, track.copy) == ("ac3", True) and messages == {}


class TestWhatCannotBeKept:
    """The sound is converted to AC-3 as without ``KEEP``; the user is told why."""

    @pytest.mark.parametrize(
        ("source", "channels", "fragment"),
        [
            ("truehd_192k_7_1", 6, "8 canaux à 192 kHz"),
            ("flac_mono", 2, "mono"),
            ("flac_cd", 2, "44.1 kHz"),
            ("dts_express", 6, "DTS Express"),
        ],
    )
    def test_the_reason_is_given_and_the_sound_is_converted(
        self, sample_project: Project, source: str, channels: int, fragment: str
    ) -> None:
        track, messages = plan_of(sample_project, SOURCES[source])
        assert (track.codec, track.copy, track.channels) == ("ac3", False, channels)
        assert fragment in messages[NOT_KEPT]
        assert f"elle sera convertie en AC-3 {channels} canaux" in messages[NOT_KEPT]
        assert KEPT not in messages

    def test_a_lossless_sound_that_is_converted_is_also_said_to_be_lossy(
        self, sample_project: Project
    ) -> None:
        _, messages = plan_of(sample_project, SOURCES["truehd_192k_7_1"])
        assert set(messages) == {NOT_KEPT, LOSSY}

    @pytest.mark.parametrize("source", ["dts_express", "eac3", "aac", "ac3_640"])
    def test_a_lossy_sound_that_is_converted_is_not_said_to_be_lossy(
        self, sample_project: Project, source: str
    ) -> None:
        _, messages = plan_of(sample_project, SOURCES[source])
        assert set(messages) == {NOT_KEPT}

    @pytest.mark.parametrize(
        ("source", "fragment"),
        [
            ("eac3", "E-AC-3"),
            ("aac", "AAC"),
            ("ac3_640", "768 kb/s"),
        ],
    )
    def test_a_codec_without_a_kept_form_says_what_the_analysis_says(
        self, sample_project: Project, source: str, fragment: str
    ) -> None:
        _, messages = plan_of(sample_project, SOURCES[source])
        assert fragment in messages[NOT_KEPT]

    def test_a_dts_that_ffprobe_gave_no_profile_asks_for_a_new_analysis(
        self, sample_project: Project
    ) -> None:
        _, messages = plan_of(sample_project, stream("dts", profile=None))
        assert "analysez de nouveau" in messages[NOT_KEPT]

    def test_a_depth_that_the_file_does_not_give_asks_for_a_new_analysis(
        self, sample_project: Project
    ) -> None:
        track, messages = plan_of(sample_project, stream("flac", channel_layout="5.1"))
        assert track.codec == "ac3" and "analysez de nouveau" in messages[NOT_KEPT]

    def test_the_decision_of_the_function_says_the_reason(self) -> None:
        decision = audio_decision(SOURCES["flac_mono"], "eng", 1, AudioMode.KEEP)
        assert decision.plan.codec == "ac3" and decision.reason is not None
        assert "mono" in decision.reason
        assert audio_decision(SOURCES["truehd"], "eng", 1, AudioMode.KEEP).reason is None

    def test_a_kept_track_is_encoded_at_the_rate_of_the_disc_when_it_falls_back(
        self, sample_project: Project
    ) -> None:
        decision = audio_decision(SOURCES["flac_mono"], "eng", 1, AudioMode.KEEP, 384_000)
        assert decision.plan.bit_rate == 384_000
        assert (
            audio_decision(SOURCES["flac_96k"], "eng", 1, AudioMode.KEEP, 384_000).plan.bit_rate
            is None
        )


class TestSeveralTracks:
    def test_each_track_follows_its_own_mode_and_numbers_its_own_warning(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(
            sample_project,
            audio=[
                stream("ac3", index=1, language="fre", bit_rate=448_000),
                stream("dts", index=2, profile="DTS"),
                stream("truehd", index=3, bit_depth=24, channel_layout="5.1(side)"),
                stream("flac", index=4, channels=1, bit_depth=16, channel_layout="mono"),
            ],
        )
        film.audio_tracks = with_audio_mode(film.audio_tracks, 2, AudioMode.KEEP)
        film.audio_tracks = with_audio_mode(film.audio_tracks, 4, AudioMode.KEEP)
        plan = compile_project(sample_project)
        assert [(a.codec, a.copy, a.channels) for a in plan.titles[0].audio] == [
            ("ac3", True, 6),
            ("dts", True, 6),
            ("ac3", False, 6),  # the TrueHD was not asked for: converted, as ever
            ("ac3", False, 2),  # a mono one cannot be kept
        ]
        by_code: dict[str, list[str]] = {}
        for warning in plan.warnings:
            by_code.setdefault(warning.code, []).append(warning.message)
        assert len(by_code[KEPT]) == 1 and "piste audio 2 " in by_code[KEPT][0]
        assert len(by_code[NOT_KEPT]) == 1 and "piste audio 4 " in by_code[NOT_KEPT][0]
        assert sorted("piste audio 3 " in m or "piste audio 4 " in m for m in by_code[LOSSY]) == [
            True,
            True,
        ]

    def test_an_unchecked_track_is_not_burned_whatever_its_mode(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(
            sample_project,
            audio=[stream("dts", index=1, profile="DTS"), stream("ac3", index=2)],
        )
        film.audio_tracks = with_audio_mode(film.audio_tracks, 1, AudioMode.KEEP)
        film.audio_tracks[0].enabled = False
        plan = compile_project(sample_project)
        assert [(a.stream_index, a.codec) for a in plan.titles[0].audio] == [(2, "ac3")]
        assert KEPT not in {w.code for w in plan.warnings}

    def test_when_nothing_is_checked_the_first_track_of_the_file_is_burned_as_automatic(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project, audio=[stream("dts", index=1, profile="DTS")])
        film.audio_tracks = with_audio_mode(film.audio_tracks, 1, AudioMode.KEEP)
        film.audio_tracks[0].enabled = False
        (track,) = compile_project(sample_project).titles[0].audio
        assert (track.codec, track.copy) == ("ac3", False)


class TestWithoutAnalysis:
    def test_a_title_that_was_never_analyzed_asks_nothing_of_a_sound_it_does_not_know(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.audio_tracks = [TrackSelection(stream_index=1, audio_mode=AudioMode.KEEP)]
        plan = compile_project(sample_project)
        assert plan.titles[0].audio == (
            AudioPlan(codec="ac3", channels=2, language="und", stream_index=1),
        )
        codes = {w.code for w in plan.warnings if w.title_id == film.id}
        assert codes == {"title.audio_not_analyzed"}


class TestPlanFile:
    def test_a_plan_with_kept_tracks_survives_the_json_roundtrip(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(
            sample_project,
            audio=[
                stream("dts", index=1, profile="DTS-HD MA", sample_rate=96_000, bit_rate=4_000_000),
                stream("truehd", index=2, bit_depth=24, channel_layout="5.1(side)"),
                stream("flac", index=3, bit_depth=24, channel_layout="5.1(side)"),
            ],
        )
        for number in (1, 2, 3):
            film.audio_tracks = with_audio_mode(film.audio_tracks, number, AudioMode.KEEP)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        dts, truehd, lpcm = plan.titles[0].audio
        assert (dts.source_bps, dts.sample_rate) == (4_000_000, 96_000)
        assert (truehd.codec, truehd.copy, truehd.sample_rate) == ("truehd", True, 48_000)
        assert (lpcm.bit_depth, lpcm.sample_rate) == (24, 48_000)

    def test_a_plan_that_predates_the_new_fields_loads_with_their_defaults(
        self, sample_project: Project
    ) -> None:
        analyze_film(sample_project)
        plan = compile_project(sample_project)
        document = json.loads(plan_to_json(plan))
        for title in document["titles"]:
            for audio in title["audio"]:
                for field in ("sample_rate", "bit_depth", "source_bps"):
                    del audio[field]
        assert plan_from_json(json.dumps(document)) == plan


class TestAudioPlanIsValidated:
    @pytest.mark.parametrize("codec", ["dts", "dtshd", "dtshd_ma"])
    def test_a_dts_that_is_not_copied_is_refused(self, codec: str) -> None:
        with pytest.raises(ValueError, match="un DTS et un TrueHD sont toujours copiés"):
            AudioPlan(codec=codec, channels=6, copy=False)
        assert AudioPlan(codec=codec, channels=6, copy=True).copy

    @pytest.mark.parametrize(
        "fields",
        [{"copy": True}, {"bit_depth": 20}, {"bit_depth": 32}, {"sample_rate": 44_100}],
    )
    def test_an_lpcm_that_is_copied_or_has_an_impossible_format_is_refused(
        self, fields: dict[str, Any]
    ) -> None:
        with pytest.raises(ValueError, match="un LPCM jamais"):
            AudioPlan(codec="lpcm", channels=6, **fields)

    def test_an_lpcm_at_the_formats_of_the_disc_is_accepted(self) -> None:
        for rate in (48_000, 96_000, 192_000):
            for depth in (16, 24):
                assert AudioPlan(codec="lpcm", channels=2, sample_rate=rate, bit_depth=depth)

    def test_an_unknown_codec_is_refused(self) -> None:
        with pytest.raises(ValueError, match="codec « flac » inconnu"):
            AudioPlan(codec="flac")

    def test_a_rate_is_for_an_encoded_ac3_only(self) -> None:
        for codec, copy in (("lpcm", False), ("dts", True)):
            with pytest.raises(ValueError, match="un débit n'existe que pour un AC-3"):
                AudioPlan(codec=codec, channels=6, copy=copy, bit_rate=384_000)


class TestWhatIsLossless:
    @pytest.mark.parametrize(
        ("profile", "lossless"),
        [
            ("DTS-HD MA", True),
            ("DTS-HD MA + DTS:X", True),
            ("DTS-HD MA + DTS:X IMAX", True),
            ("DTS-HD HRA", False),
            ("DTS-ES", False),
            ("DTS", False),
            ("DTS Express", False),
            (None, False),
        ],
    )
    def test_dts_is_lossless_for_every_master_audio_profile(
        self, profile: str | None, lossless: bool
    ) -> None:
        assert is_lossless(stream("dts", profile=profile)) is lossless

    @pytest.mark.parametrize("codec", ["truehd", "mlp", "flac", "alac"])
    def test_these_codecs_are_lossless(self, codec: str) -> None:
        assert is_lossless(stream(codec))
