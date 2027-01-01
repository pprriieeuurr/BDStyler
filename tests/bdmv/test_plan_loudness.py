"""What the plan does with the sound when the loudness of the disc is set: every sound that is
encoded is normalized, so an AC-3 that would be copied is encoded again (and the user is told),
and a sound that the user keeps is left alone (and the user is told that too). With the setting
off, nothing changes.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from bdstyler.bdmv import loudness
from bdstyler.bdmv.audio_chain import ac3_bps, audio_bps
from bdstyler.bdmv.audio_notes import audio_notes
from bdstyler.bdmv.plan import (
    AudioPlan,
    DiscPlan,
    audio_decision,
    audio_plan_for,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.tracks import with_audio_mode
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    Issue,
    Project,
    ScanType,
    Title,
    TrackSelection,
)

from .film_support import analyze_film, to_720
from .test_plan_audio_keep import SOURCES, stream

REENCODED = "title.audio_reencoded_loudness"
NOT_NORMALIZED = "title.audio_not_normalized"
NOT_KEPT = "title.audio_not_kept"
LOUDNESS_CODES = {REENCODED, NOT_NORMALIZED}

#: Every kind of source that the plan meets, by name: those of the tests of the kept sound, and
#: the AC-3 that the disc takes in every layout it takes, and the ones it does not.
MATRIX: dict[str, AudioStreamInfo] = {
    **SOURCES,
    "ac3_stereo": stream("ac3", channels=2, bit_rate=192_000),
    "ac3_5_1_384": stream("ac3", channels=6, bit_rate=384_000),
    "ac3_5_0": stream("ac3", channels=5, bit_rate=384_000),
    "ac3_quad": stream("ac3", channels=4, bit_rate=256_000),
    "ac3_3_0": stream("ac3", channels=3, bit_rate=256_000),
    "ac3_mono": stream("ac3", channels=1, bit_rate=96_000),
    "ac3_44k": stream("ac3", channels=2, sample_rate=44_100),
    "ac3_7_1": stream("ac3", channels=8, bit_rate=640_000),
    "flac_24bit": stream("flac", bit_depth=24, channel_layout="5.1(side)"),
}
#: The AC-3 sources that a disc takes as they are: the ones the setting encodes again.
TAKEN = {"ac3", "ac3_stereo", "ac3_5_1_384", "ac3_5_0", "ac3_quad", "ac3_3_0", "ac3_mono"}


def channels_of(source: AudioStreamInfo) -> int:
    """What the encoder writes of ``source``: 5.1 from six channels, stereo below."""
    return 6 if source.channels >= 6 else 2


class TestTheDecision:
    @pytest.mark.parametrize("mode", list(AudioMode))
    @pytest.mark.parametrize("name", list(MATRIX))
    def test_without_the_setting_nothing_is_decided_differently(
        self, name: str, mode: AudioMode
    ) -> None:
        source = MATRIX[name]
        decision = audio_decision(source, "eng", 1, mode, 384_000)
        assert decision == audio_decision(source, "eng", 1, mode, 384_000, False)
        assert decision == audio_decision(source, "eng", 1, mode, 384_000, normalize=False)
        assert not decision.reencoded

    @pytest.mark.parametrize("name", sorted(TAKEN))
    def test_an_ac3_the_disc_takes_is_encoded_again_when_the_sound_is_normalized(
        self, name: str
    ) -> None:
        source = MATRIX[name]
        decision = audio_decision(source, "fre", 3, AudioMode.AUTO, None, True)
        assert decision.plan == AudioPlan(
            codec="ac3", channels=channels_of(source), language="fre", stream_index=3, copy=False
        )
        assert decision.reencoded and decision.reason is None
        # and it was a copy
        assert audio_decision(source, "fre", 3).plan.copy

    @pytest.mark.parametrize("name", sorted(TAKEN))
    def test_the_rate_of_the_disc_is_the_rate_of_the_track_that_replaces_the_copy(
        self, name: str
    ) -> None:
        source = MATRIX[name]
        plan = audio_decision(source, "eng", 1, AudioMode.AUTO, 320_000, True).plan
        assert plan.bit_rate == 320_000 and audio_bps(plan) == 320_000
        automatic = audio_decision(source, "eng", 1, AudioMode.AUTO, None, True).plan
        assert audio_bps(automatic) == ac3_bps(channels_of(source))  # 192 or 448 kbit/s
        assert audio_bps(audio_decision(source, "eng", 1).plan) == 640_000  # a copy counts for 640

    @pytest.mark.parametrize("name", sorted(set(MATRIX) - TAKEN))
    def test_what_is_encoded_anyway_is_decided_as_it_was(self, name: str) -> None:
        """A sound that is not copied today is encoded, and the setting normalizes it as it is: a
        DTS or a lossless sound that is not asked to be kept becomes AC-3 as ever, and says
        nothing of being encoded again (it never was a copy).
        """
        source = MATRIX[name]
        before = audio_decision(source, "eng", 1, AudioMode.AUTO, 384_000)
        after = audio_decision(source, "eng", 1, AudioMode.AUTO, 384_000, True)
        assert after == before and not after.reencoded
        assert after.plan.codec == "ac3" and not after.plan.copy

    @pytest.mark.parametrize("name", list(MATRIX))
    def test_a_track_that_is_kept_is_never_touched_by_the_setting(self, name: str) -> None:
        """``KEEP`` asks for the original sound: a DTS copy, an LPCM track, an AC-3 copy are
        what they were with the setting off, and a sound that cannot be kept is converted as it
        was (and then normalized as any sound that is encoded).
        """
        source = MATRIX[name]
        before = audio_decision(source, "eng", 1, AudioMode.KEEP, 384_000)
        after = audio_decision(source, "eng", 1, AudioMode.KEEP, 384_000, True)
        assert after == before and not after.reencoded

    def test_every_sound_that_is_not_kept_is_an_ac3_that_is_encoded(self) -> None:
        for source in MATRIX.values():
            plan = audio_decision(source, "eng", 1, AudioMode.AUTO, None, True).plan
            assert (plan.codec, plan.copy) == ("ac3", False), source

    def test_the_kept_ones_are_exactly_a_copy_or_an_lpcm_track(self) -> None:
        kept = {
            name
            for name, source in MATRIX.items()
            for plan in [audio_decision(source, "eng", 1, AudioMode.KEEP, None, True).plan]
            if plan.copy or plan.codec == "lpcm"
        }
        assert kept == TAKEN | {
            "dts",
            "dts_hd_ma",
            "dts_hd_ma_96k",
            "truehd",
            "truehd_7_1",
            "flac_96k",
            "flac_24bit",
            "pcm",
        }

    def test_without_a_stream_it_is_a_stereo_encode_and_never_a_re_encode(self) -> None:
        decision = audio_decision(None, "und", None, AudioMode.AUTO, None, True)
        assert decision.plan == AudioPlan(channels=2, language="und")
        assert not decision.reencoded

    def test_the_function_of_the_panel_decides_as_the_plan_does(self) -> None:
        for source in MATRIX.values():
            for mode in AudioMode:
                for normalize in (False, True):
                    assert (
                        audio_plan_for(source, "eng", 1, 384_000, mode, normalize)
                        == audio_decision(source, "eng", 1, mode, 384_000, normalize).plan
                    )
        assert audio_plan_for(MATRIX["ac3"], "eng", 1, normalize=True).copy is False
        assert audio_plan_for(MATRIX["ac3"], "eng", 1).copy is True


def film_with(
    project: Project, sources: list[AudioStreamInfo], modes: dict[int, AudioMode] | None = None
) -> Title:
    """The film of ``project`` analyzed with these sounds (the streams are numbered from 1),
    each of them checked, in the mode that ``modes`` gives by number.
    """
    film = analyze_film(project, audio=sources)
    for number, mode in (modes or {}).items():
        film.audio_tracks = with_audio_mode(film.audio_tracks, number, mode)
    return film


def plan_with(project: Project, normalize: bool) -> DiscPlan:
    project.disc.normalize_loudness = normalize
    return compile_project(project)


def loudness_notes(plan: DiscPlan, film: Title) -> list[Issue]:
    return [w for w in plan.warnings if w.title_id == film.id and w.code in LOUDNESS_CODES]


class TestThePlanOfADisc:
    def test_the_plan_says_whether_the_sound_is_normalized(self, sample_project: Project) -> None:
        film_with(sample_project, [stream("ac3")])
        assert compile_project(sample_project).normalize_loudness is False  # the default disc
        assert plan_with(sample_project, True).normalize_loudness is True
        assert plan_with(sample_project, False).normalize_loudness is False

    def test_a_plan_that_predates_the_setting_loads_as_a_disc_that_is_not_normalized(
        self, sample_project: Project
    ) -> None:
        film_with(sample_project, [stream("ac3")])
        plan = plan_with(sample_project, False)
        document = json.loads(plan_to_json(plan))
        assert document["normalize_loudness"] is False
        del document["normalize_loudness"]
        assert plan_from_json(json.dumps(document)) == plan

    def test_the_plan_of_a_normalized_disc_travels_as_json(self, sample_project: Project) -> None:
        film_with(sample_project, [stream("ac3"), stream("dts", index=2, profile="DTS")])
        plan = plan_with(sample_project, True)
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_the_setting_off_changes_nothing_in_the_plan(self, sample_project: Project) -> None:
        film_with(
            sample_project,
            [
                stream("ac3"),
                stream("dts", index=2, profile="DTS"),
                stream("truehd", index=3, bit_depth=24, channel_layout="5.1(side)"),
                stream("aac", index=4, channels=2),
            ],
            {2: AudioMode.KEEP, 3: AudioMode.KEEP},
        )
        plan = plan_with(sample_project, False)
        assert [(a.codec, a.copy) for a in plan.titles[0].audio] == [
            ("ac3", True),
            ("dts", True),
            ("truehd", True),
            ("ac3", False),
        ]
        assert not any(w.code in LOUDNESS_CODES for w in plan.warnings)

    def test_each_track_says_what_becomes_of_it_once(self, sample_project: Project) -> None:
        film = film_with(
            sample_project,
            [
                stream("ac3", index=1, language="fre"),  # copied today: encoded again
                stream("dts", index=2, profile="DTS"),  # kept
                stream("truehd", index=3, bit_depth=24, channel_layout="5.1(side)"),  # kept
                stream("aac", index=4, channels=2),  # encoded anyway
                stream("ac3", index=5, language="eng"),  # an AC-3 that the user keeps
                stream("flac", index=6, channels=1, bit_depth=16, channel_layout="mono"),
            ],
            {2: AudioMode.KEEP, 3: AudioMode.KEEP, 5: AudioMode.KEEP, 6: AudioMode.KEEP},
        )
        plan = plan_with(sample_project, True)
        assert [(a.codec, a.copy) for a in plan.titles[0].audio] == [
            ("ac3", False),
            ("dts", True),
            ("truehd", True),
            ("ac3", False),
            ("ac3", True),
            ("ac3", False),  # a mono FLAC cannot be kept: converted, and so normalized
        ]
        by_track: dict[int, list[str]] = {}
        for note in loudness_notes(plan, film):
            number = int(note.message.split("piste audio ")[1].split(" ")[0])
            by_track.setdefault(number, []).append(note.code)
        assert by_track == {
            1: [REENCODED],
            2: [NOT_NORMALIZED],
            3: [NOT_NORMALIZED],
            5: [NOT_NORMALIZED],
        }

    def test_the_warnings_name_the_title_and_the_track(self, sample_project: Project) -> None:
        film = film_with(
            sample_project,
            [stream("dts", index=1, profile="DTS"), stream("ac3", index=2, bit_rate=384_000)],
            {1: AudioMode.KEEP},
        )
        plan = plan_with(sample_project, True)
        notes = {w.code: w for w in loudness_notes(plan, film)}
        assert set(notes) == LOUDNESS_CODES
        assert notes[NOT_NORMALIZED].message.startswith("« Film » : le volume de la piste audio 1 ")
        assert "(DTS 5.1)" in notes[NOT_NORMALIZED].message
        assert notes[REENCODED].message.startswith("« Film » : la piste audio 2 (AC-3 5.1")
        assert all(w.severity.name == "WARNING" for w in notes.values())

    def test_a_kept_sound_says_the_disc_will_not_be_uniform_for_it(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [stream("ac3")], {1: AudioMode.KEEP})
        (note,) = loudness_notes(plan_with(sample_project, True), film)
        assert note.code == NOT_NORMALIZED
        assert "jamais touché" in note.message and "pas uniforme" in note.message
        assert "(AC-3 5.1)" in note.message

    def test_the_notes_say_nothing_of_the_loudness_when_the_setting_is_off(self) -> None:
        """A flag left over by a caller does not make a warning: the setting decides."""
        source = stream("ac3", channels=2, bit_rate=192_000)
        encoded = AudioPlan(channels=2, language="eng", stream_index=1, bit_rate=None)
        kept = AudioPlan(codec="ac3", channels=2, language="eng", stream_index=1, copy=True)
        for plan in (encoded, kept):
            notes = audio_notes(
                "t1", "Film", 1, source, plan, None, normalize=False, reencoded=True
            )
            assert [note for note in notes if note.code in LOUDNESS_CODES] == []
        on = audio_notes("t1", "Film", 1, source, encoded, None, normalize=True, reencoded=True)
        assert [note.code for note in on] == [REENCODED]

    def test_a_track_that_is_not_checked_is_not_on_the_disc_and_says_nothing(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [stream("ac3", index=1), stream("ac3", index=2)])
        film.audio_tracks[0].enabled = False
        plan = plan_with(sample_project, True)
        (note,) = loudness_notes(plan, film)
        assert "piste audio 1 " in note.message  # the number is that of the disc: the first
        assert [a.stream_index for a in plan.titles[0].audio] == [2]

    def test_a_title_without_a_checked_track_burns_the_first_of_the_file(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [stream("ac3", index=1), stream("ac3", index=2)])
        film.audio_tracks = []
        plan = plan_with(sample_project, True)
        (track,) = plan.titles[0].audio
        assert (track.stream_index, track.copy) == (1, False)
        assert [w.code for w in loudness_notes(plan, film)] == [REENCODED]
        assert plan_with(sample_project, False).titles[0].audio[0].copy is True

    def test_a_title_that_was_never_analyzed_is_encoded_in_stereo_and_says_nothing_more(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.audio_tracks = [TrackSelection(stream_index=1)]
        plan = plan_with(sample_project, True)
        assert plan.titles[0].audio == (
            AudioPlan(codec="ac3", channels=2, language="und", stream_index=1),
        )
        codes = {w.code for w in plan.warnings if w.title_id == film.id}
        assert codes == {"title.audio_not_analyzed"}

    def test_a_file_without_sound_gets_silence_and_says_nothing(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [])
        film.audio_tracks = []
        plan = plan_with(sample_project, True)
        assert plan.titles[0].audio == (AudioPlan(channels=2),)
        assert loudness_notes(plan, film) == []


class TestTheTextsAreTrue:
    def test_a_copy_that_becomes_a_stereo_track_says_its_rate_and_its_loss(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [stream("ac3", channels=2, bit_rate=384_000)])
        (note,) = loudness_notes(plan_with(sample_project, True), film)
        assert note.message == (
            "« Film » : la piste audio 1 (AC-3 stéréo · 384 kb/s · 48 kHz · eng) serait copiée "
            "telle quelle ; pour en régler le volume à -23 LUFS, elle est encodée de nouveau en "
            "AC-3 stéréo à 192 kb/s, avec une petite perte."
        )

    def test_an_automatic_rate_is_448_for_5_1_and_192_for_stereo(
        self, sample_project: Project
    ) -> None:
        for source, rate in (
            (stream("ac3", channels=6), "448"),
            (stream("ac3", channels=2), "192"),
        ):
            film = film_with(sample_project, [source])
            (note,) = loudness_notes(plan_with(sample_project, True), film)
            assert f"à {rate} kb/s, avec une petite perte." in note.message

    @pytest.mark.parametrize(
        ("rate", "text"),
        [(Ac3BitRate.K256, "256"), (Ac3BitRate.K384, "384"), (Ac3BitRate.K640, "640")],
    )
    def test_the_rate_that_the_user_chose_is_the_rate_that_is_said(
        self, sample_project: Project, rate: Ac3BitRate, text: str
    ) -> None:
        sample_project.disc.ac3_bit_rate = rate
        film = film_with(sample_project, [stream("ac3", channels=6, bit_rate=448_000)])
        plan = plan_with(sample_project, True)
        (note,) = loudness_notes(plan, film)
        assert f"à {text} kb/s, avec une petite perte." in note.message
        assert plan.titles[0].audio[0].bit_rate == rate.bits_per_second

    @pytest.mark.parametrize(
        ("channels", "source", "result"),
        [
            (5, "5 canaux", "stéréo"),
            (4, "4 canaux", "stéréo"),
            (3, "3 canaux", "stéréo"),
            (1, "mono", "stéréo"),
        ],
    )
    def test_a_layout_that_changes_is_named_with_what_it_becomes(
        self, sample_project: Project, channels: int, source: str, result: str
    ) -> None:
        film = film_with(sample_project, [stream("ac3", channels=channels, bit_rate=256_000)])
        plan = plan_with(sample_project, True)
        (note,) = loudness_notes(plan, film)
        assert plan.titles[0].audio[0].channels == 2
        assert f"la disposition de ses canaux passe de {source} à {result}" in note.message

    @pytest.mark.parametrize("channels", [2, 6])
    def test_a_layout_that_stays_is_not_mentioned(
        self, sample_project: Project, channels: int
    ) -> None:
        film = film_with(sample_project, [stream("ac3", channels=channels)])
        (note,) = loudness_notes(plan_with(sample_project, True), film)
        assert "disposition" not in note.message

    def test_the_levels_in_the_texts_are_those_of_the_constants(
        self, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(loudness, "TARGET_I", -16.0)
        film = film_with(sample_project, [stream("ac3")])
        (note,) = loudness_notes(plan_with(sample_project, True), film)
        assert "volume à -16 LUFS" in note.message and "-23" not in note.message

    def test_the_notice_of_a_sound_that_cannot_be_kept_is_the_one_it_always_was(
        self, sample_project: Project
    ) -> None:
        """Asked to keep an AAC track and refused: converted, and said so as without the
        setting; then normalized as any encode, which is not a re-encode of a copy.
        """
        film = film_with(sample_project, [stream("aac", channels=2)], {1: AudioMode.KEEP})
        with_setting = plan_with(sample_project, True)
        without = plan_with(sample_project, False)
        assert [w for w in with_setting.warnings if w.title_id == film.id] == [
            w for w in without.warnings if w.title_id == film.id
        ]
        assert with_setting.titles[0].audio == without.titles[0].audio
        assert NOT_KEPT in {w.code for w in with_setting.warnings}

    def test_an_ac3_that_cannot_be_kept_is_encoded_and_normalized_like_any_other(
        self, sample_project: Project
    ) -> None:
        film = film_with(sample_project, [stream("ac3", sample_rate=44_100)], {1: AudioMode.KEEP})
        plan = plan_with(sample_project, True)
        (track,) = plan.titles[0].audio
        assert (track.codec, track.copy) == ("ac3", False)
        codes = {w.code for w in plan.warnings if w.title_id == film.id}
        assert NOT_KEPT in codes and not codes & LOUDNESS_CODES


@pytest.mark.parametrize(
    ("format_720", "rate"),
    [
        (False, FPS_23_976),
        (False, FPS_25),
        (False, FPS_29_97),
        (True, FPS_23_976),
        (True, FPS_50),
        (True, FPS_59_94),
    ],
)
class TestOnEveryDisc:
    """The sound does not depend on the picture: the same decisions on every format and rate."""

    def prepared(
        self, project: Project, format_720: bool, rate: FrameRate, setup: Callable[[Title], None]
    ) -> Title:
        film = film_with(
            project,
            [stream("ac3", index=1), stream("dts", index=2, profile="DTS"), stream("aac", index=3)],
            {2: AudioMode.KEEP},
        )
        project.disc.frame_rate = rate
        if format_720:
            to_720(project, rate)
        setup(film)
        return film

    def check(self, project: Project, film: Title) -> None:
        plan = plan_with(project, True)
        assert [(a.codec, a.copy) for a in plan.titles[0].audio] == [
            ("ac3", False),
            ("dts", True),
            ("ac3", False),
        ]
        assert sorted(w.code for w in loudness_notes(plan, film)) == sorted(
            [REENCODED, NOT_NORMALIZED]
        )
        assert plan.normalize_loudness
        before = plan_with(project, False)
        assert [(a.codec, a.copy) for a in before.titles[0].audio] == [
            ("ac3", True),
            ("dts", True),
            ("ac3", False),
        ]

    def test_a_title_that_is_encoded(
        self, sample_project: Project, format_720: bool, rate: FrameRate
    ) -> None:
        film = self.prepared(sample_project, format_720, rate, lambda film: None)
        self.check(sample_project, film)

    def test_a_title_whose_video_is_copied(
        self, sample_project: Project, format_720: bool, rate: FrameRate
    ) -> None:
        def remux(film: Title) -> None:
            film.encoding = EncodingMode.REMUX

        film = self.prepared(sample_project, format_720, rate, remux)
        self.check(sample_project, film)

    def test_a_title_whose_fields_are_kept(
        self, sample_project: Project, format_720: bool, rate: FrameRate
    ) -> None:
        def interlaced(film: Title) -> None:
            assert film.media is not None and film.media.video is not None
            film.media.video.scan_type = ScanType.INTERLACED
            film.media.video.field_order = FieldOrder.TFF
            film.deinterlace = Deinterlace.FIELDS

        film = self.prepared(sample_project, format_720, rate, interlaced)
        self.check(sample_project, film)
