"""The judge of the sound tracks (EXPERIMENTAL: a DTS or TrueHD kept and LPCM, not tried on a
player): what a plan asks the files of the disc to declare, and what the judge says of a disc that
declares something else.

The disc is the dictionary that ``bdparse.read_disc`` returns, as far as the sound is concerned:
the table of the streams of the item of a PlayList, the program streams of a clip information
file, and the PMT of the transport stream of that clip.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.bdmv.plan import AudioPlan
from bdstyler.bdmv.truehd import truehd_tracks
from bdstyler.diagnostics.audio_types import (
    CODINGS,
    CORE_RATE_CODES,
    RATE_CODES,
    ExpectedSound,
    check_sounds,
    expected_sounds,
)

from .audio_types_support import DECLARED, disc

AC3_STEREO = AudioPlan(codec="ac3", channels=2)
AC3_COPIED = AudioPlan(codec="ac3", channels=6, copy=True)
DTS = AudioPlan(codec="dts", channels=6, copy=True)
LPCM_48 = AudioPlan(codec="lpcm", channels=6, bit_depth=24)
LPCM_96 = AudioPlan(codec="lpcm", channels=6, sample_rate=96_000, bit_depth=24)
LPCM_STEREO_192 = AudioPlan(codec="lpcm", channels=2, sample_rate=192_000, bit_depth=16)
DTS_HD = AudioPlan(codec="dtshd", channels=6, copy=True, sample_rate=48_000)
DTS_HD_MA_96 = AudioPlan(codec="dtshd_ma", channels=8, copy=True, sample_rate=96_000)
DTS_HD_MA_192 = AudioPlan(codec="dtshd_ma", channels=6, copy=True, sample_rate=192_000)
TRUEHD_48 = AudioPlan(codec="truehd", channels=6, copy=True)
TRUEHD_96 = AudioPlan(codec="truehd", channels=8, copy=True, sample_rate=96_000)
TRUEHD_192 = AudioPlan(codec="truehd", channels=2, copy=True, sample_rate=192_000)

#: The movie of the disc below: a stereo AC-3, a DTS 5.1, an LPCM 5.1 at 96 kHz.
MOVIE = (AC3_STEREO, DTS, LPCM_96)


class TestWhatAPlanAsks:
    def test_a_movie_without_dts_or_lpcm_is_not_judged(self) -> None:
        assert expected_sounds(()) == ()
        assert expected_sounds((AC3_STEREO,)) == ()
        assert (
            expected_sounds((AC3_STEREO, AC3_COPIED, AudioPlan(codec="ac3", bit_rate=384_000)))
            == ()
        )

    @pytest.mark.parametrize("kept", [DTS, LPCM_48, DTS_HD, DTS_HD_MA_96, TRUEHD_48])
    def test_one_track_that_is_kept_makes_every_track_of_the_movie_judged(
        self, kept: AudioPlan
    ) -> None:
        found = expected_sounds((AC3_STEREO, kept, AC3_COPIED))
        assert [sound.coding for sound in found] == [0x81, CODINGS[kept.codec], 0x81]
        assert found[0] == ExpectedSound(coding=0x81, audio_format=3, rate_code=1)
        assert found[2] == ExpectedSound(coding=0x81, audio_format=6, rate_code=1)

    @pytest.mark.parametrize(
        ("track", "coding", "attributes"),
        [
            (AC3_STEREO, 0x81, 0x31),
            (AC3_COPIED, 0x81, 0x61),
            (DTS, 0x82, 0x61),
            (LPCM_48, 0x80, 0x61),
            (LPCM_96, 0x80, 0x64),
            (LPCM_STEREO_192, 0x80, 0x35),
            (DTS_HD, 0x85, 0x61),
            # above 48 kHz a DTS-HD track declares the rate code of its 48 kHz core
            (DTS_HD_MA_96, 0x86, 0x6E),
            (DTS_HD_MA_192, 0x86, 0x6C),
            (AudioPlan(codec="dtshd_ma", channels=6, copy=True), 0x86, 0x61),
            # TrueHD: declared as it is, above 48 kHz with the code of its 48 kHz core
            (TRUEHD_48, 0x83, 0x61),
            (TRUEHD_96, 0x83, 0x6E),
            (TRUEHD_192, 0x83, 0x3C),
            (AudioPlan(codec="lpcm", channels=1, bit_depth=16), 0x80, 0x31),
        ],
    )
    def test_the_coding_type_and_the_attributes_of_each_kind_of_track(
        self, track: AudioPlan, coding: int, attributes: int
    ) -> None:
        found = expected_sounds((track, DTS))[0]  # a DTS next to it: the movie is judged
        assert (found.coding, found.attributes) == (coding, attributes)

    @pytest.mark.parametrize("codec", ["ac3", "dts"])
    def test_an_ac3_or_a_plain_dts_track_is_declared_at_48_khz_whatever_the_plan_says(
        self, codec: str
    ) -> None:
        """Only LPCM and DTS-HD go above 48 kHz on a disc: the writer refuses the others there."""
        track = AudioPlan(codec=codec, channels=6, copy=True, sample_rate=96_000)
        assert expected_sounds((track, LPCM_48))[0].rate_code == RATE_CODES[48_000]

    def test_a_sampling_frequency_without_a_code_is_refused(self) -> None:
        odd = AudioPlan(codec="dtshd", channels=6, copy=True, sample_rate=44_100)
        with pytest.raises(ValueError, match="44100 Hz"):
            expected_sounds((odd,))

    def test_the_tables_are_those_of_the_library_of_the_writer(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        playlist = pytest.importorskip("bdmvkit.playlist")
        with truehd_tracks():  # bdmvkit knows TrueHD only as the writer teaches it
            assert CODINGS == formats.CODECS
            assert RATE_CODES == formats.RATE_CODES
            assert CORE_RATE_CODES == formats.CORE_RATE_CODES
            for track in (
                AC3_STEREO,
                DTS,
                LPCM_48,
                LPCM_96,
                DTS_HD,
                DTS_HD_MA_96,
                DTS_HD_MA_192,
                TRUEHD_48,
                TRUEHD_96,
                TRUEHD_192,
            ):
                sound = expected_sounds((track, DTS))[0]
                rate = [] if track.sample_rate == 48_000 else [track.sample_rate]
                written = playlist._audio_attr((CODINGS[track.codec], track.channels, "eng", *rate))
                assert (written[0], written[1]) == (sound.coding, sound.attributes)


def judged(found: dict[str, Any], audio: tuple[AudioPlan, ...] = MOVIE) -> list[tuple[bool, str]]:
    playlist = found["playlists"]["00001"]
    return check_sounds(1, expected_sounds(audio), found, playlist)


def failed(found: dict[str, Any], audio: tuple[AudioPlan, ...] = MOVIE) -> list[str]:
    return [text for ok, text in judged(found, audio) if not ok]


class TestADiscThatDeclaresWhatTheMovieHas:
    def test_it_passes_in_the_three_places(self) -> None:
        checks = judged(disc())
        assert [ok for ok, _ in checks] == [True, True, True]
        assert [text.split(": sound tracks")[0] for _, text in checks] == [
            "title 1: MPLS",
            "title 1: clip 00001 CLPI",
            "title 1: clip 00001 PMT",
        ]

    def test_the_text_says_what_was_found_and_what_was_expected(self) -> None:
        mpls, clpi, pmt = (text for _, text in judged(disc()))
        expected = "0x1100 0x81 0x31, 0x1101 0x82 0x61, 0x1102 0x80 0x64"
        assert mpls == (
            f"title 1: MPLS: sound tracks (PID, coding type, attributes) {expected} "
            f"(expected {expected})"
        )
        assert clpi.startswith("title 1: clip 00001 CLPI: sound tracks (PID, coding type, attr")
        assert pmt == (
            "title 1: clip 00001 PMT: sound tracks (PID, stream type) "
            "0x1100 0x81, 0x1101 0x82, 0x1102 0x80 (expected 0x1100 0x81, 0x1101 0x82, 0x1102 0x80)"
        )

    @pytest.mark.parametrize(
        "audio",
        [
            (DTS,),
            (LPCM_48,),
            (AC3_STEREO, LPCM_STEREO_192),
            (AC3_COPIED, DTS_HD, DTS_HD_MA_96, DTS_HD_MA_192),
        ],
    )
    def test_every_kind_of_track_is_judged_where_the_plan_declares_it(
        self, audio: tuple[AudioPlan, ...]
    ) -> None:
        wanted = expected_sounds(audio)
        tracks = [(sound.coding, sound.attributes) for sound in wanted]
        assert failed(disc(tracks), audio) == []

    def test_a_movie_with_a_single_item_less_playlist_fails_every_place(self) -> None:
        found = disc()
        found["playlists"]["00001"]["items"] = []
        assert len(failed(found)) == 3


#: A change of the streams of a place: the list that holds them, and where its sound tracks are.
Change = Callable[[list[Any], list[int]], None]


def sounds_of(streams: list[Any], is_sound: Callable[[Any], bool], change: Change) -> None:
    change(streams, [position for position, stream in enumerate(streams) if is_sound(stream)])


def spoil_mpls(found: dict[str, Any], change: Change) -> None:
    streams = found["playlists"]["00001"]["items"][0]["streams"]
    sounds_of(streams, lambda stream: stream["kind"] == "audio", change)


def spoil_clpi(found: dict[str, Any], change: Change) -> None:
    streams = found["clips"]["00001"]["programs"][0]["streams"]
    sounds_of(streams, lambda stream: stream["pid"].startswith("0x11"), change)


def spoil_pmt(found: dict[str, Any], change: Change) -> None:
    streams = found["streams"]["00001"]["pmt"]["streams"]
    sounds_of(streams, lambda stream: stream["pid"].startswith("0x11"), change)


def set_key(track: int, key: str, value: Any) -> Change:
    def change(streams: list[Any], sounds: list[int]) -> None:
        streams[sounds[track]][key] = value

    return change


def drop_track(streams: list[Any], sounds: list[int]) -> None:
    del streams[sounds[-1]]


@pytest.mark.parametrize(
    ("place", "spoil", "key", "value"),
    [
        ("MPLS", spoil_mpls, "coding", "0x86"),
        ("MPLS", spoil_mpls, "attr", "31656e67"),  # the format of a stereo track on a 5.1 one
        ("MPLS", spoil_mpls, "attr", "64656e67"),  # the rate code of 96 kHz on a 48 kHz track
        ("MPLS", spoil_mpls, "pid", 0x1105),
        ("CLPI", spoil_clpi, "coding", "0x81"),
        ("CLPI", spoil_clpi, "attr", "31656e67"),
        ("CLPI", spoil_clpi, "attr", "64656e67"),
        ("CLPI", spoil_clpi, "pid", "0x1105"),
        ("PMT", spoil_pmt, "type", "0x85"),
        ("PMT", spoil_pmt, "type", "0x81"),
        ("PMT", spoil_pmt, "pid", "0x1105"),
    ],
)
def test_each_place_that_declares_another_sound_is_named_alone(
    place: str, spoil: Callable[..., None], key: str, value: Any
) -> None:
    found = disc()
    spoil(found, set_key(1, key, value))  # the DTS track, whose coding type is 0x82
    assert [text.split(": sound tracks")[0] for text in failed(found)] == [
        f"title 1: {place}" if place == "MPLS" else f"title 1: clip 00001 {place}"
    ]


def found_and_wanted(text: str) -> tuple[str, str]:
    """What a failed check says was found, and what it says was expected."""
    found, wanted = text.split("(expected")
    return found.split("sound tracks")[1], wanted


@pytest.mark.parametrize(
    ("place", "spoil"), [("MPLS", spoil_mpls), ("CLPI", spoil_clpi), ("PMT", spoil_pmt)]
)
class TestATrackThatIsMissingOrDeclaredTwice:
    def test_a_missing_track_is_named_in_the_place_that_lacks_it(
        self, place: str, spoil: Callable[..., None]
    ) -> None:
        found = disc()
        spoil(found, drop_track)
        [text] = failed(found)
        seen, wanted = found_and_wanted(text)
        assert place in text and "0x1102" not in seen and "0x1102 0x80" in wanted

    def test_an_extra_track_is_named_in_every_place_that_lists_it(
        self, place: str, spoil: Callable[..., None]
    ) -> None:
        found = disc([*DECLARED, (0x81, 0x61)])  # the three places list a fourth track
        assert len(failed(found)) == 3
        text = next(text for text in failed(found) if place in text.split("sound tracks")[0])
        seen, wanted = found_and_wanted(text)
        assert "0x1103" in seen and "0x1103" not in wanted


def test_a_clip_that_has_no_information_or_no_pmt_fails_in_that_place_only() -> None:
    no_clpi = disc()
    del no_clpi["clips"]["00001"]
    assert [text.split(": sound")[0] for text in failed(no_clpi)] == ["title 1: clip 00001 CLPI"]
    no_pmt = disc()
    no_pmt["streams"]["00001"] = {}
    assert [text.split(": sound")[0] for text in failed(no_pmt)] == ["title 1: clip 00001 PMT"]
    assert "none (expected" in failed(no_pmt)[0]


def test_what_is_not_a_sound_is_not_read() -> None:
    """The video, the subtitles and the menu streams that a PMT lists are not sound tracks."""
    found = disc()
    pmt = found["streams"]["00001"]["pmt"]["streams"]
    pmt.append({"type": "0x91", "pid": "0x1400", "descriptors": ""})
    pmt.append({"type": "0x81", "pid": "0x1A00", "descriptors": ""})  # a secondary sound
    assert failed(found) == []


def test_the_clip_judged_is_the_one_of_the_playlist() -> None:
    found = disc()
    found["playlists"]["00001"]["items"][0]["clip"] = "00007"
    found["clips"]["00007"] = copy.deepcopy(found["clips"]["00001"])
    found["streams"]["00007"] = copy.deepcopy(found["streams"]["00001"])
    found["clips"]["00001"]["programs"][0]["streams"].clear()  # the clip of another movie
    assert failed(found) == []
    assert [text.split(":")[1].strip() for _, text in judged(found)] == [
        "MPLS",
        "clip 00007 CLPI",
        "clip 00007 PMT",
    ]
