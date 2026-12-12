"""A kept sound, written for real (real ffmpeg, x264 and ``bdmvkit``, the draft preset): LPCM as
``pcm_bluray`` writes it, a DTS copied and declared by the three files of the disc.

The first tests pin what the decision of ``audio_chain.lpcm_decision`` relies on — the channels of
a source land in the slots that the header of the packet announces — with a reader of the
packets that shares nothing with ffmpeg's decoder. They compare ffmpeg with itself, never with a
player: a kept sound is EXPERIMENTAL and has not been tried on one.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.audio_chain import LpcmChoice, Refusal, lpcm_decision, lpcm_slots
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import unbounded_pes
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.tracks import with_audio_mode
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import AudioMode, AudioStreamInfo, Project, Title, TrackSelection

from .audio_keep_support import (
    DEPTH_FLAG,
    PLACEMENT,
    RATE_NIBBLE,
    decoded,
    distinct_channels,
    ffmpeg_with,
    header_of,
    level_source,
    lpcm_clip,
    packets,
    placed,
    unplaced,
)
from .interlace_support import disc_of

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


@pytest.fixture(scope="module")
def ffmpeg() -> str:
    return ffmpeg_with("pcm_bluray", "dca")


def test_a_missing_encoder_skips_here_and_fails_where_the_tools_are_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The tests of a kept sound make their sources with encoders that a minimal ffmpeg lacks:
    where ``BDSTYLER_REQUIRE_INTEGRATION`` is set (the CI job with ffmpeg) they must fail then.
    """

    def outcome() -> str:
        try:
            ffmpeg_with("no_such_encoder")
        except pytest.skip.Exception:
            return "skipped"
        except pytest.fail.Exception:
            return "failed"
        return "went on"

    monkeypatch.delenv("BDSTYLER_REQUIRE_INTEGRATION", raising=False)
    assert outcome() == "skipped"
    monkeypatch.setenv("BDSTYLER_REQUIRE_INTEGRATION", "1")
    assert outcome() == "failed"


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("audio-keep")


def source_stream(layout: str, channels: int, rate: int, depth: int) -> AudioStreamInfo:
    """The analysis of a lossless file of ``layout``, as the plan reads it."""
    return AudioStreamInfo(
        index=1,
        codec="flac",
        channels=channels,
        sample_rate=rate,
        bit_depth=depth,
        channel_layout=layout,
    )


CASES = [
    (layout, channels, rate, depth)
    for layout, (channels, _, _) in PLACEMENT.items()
    for rate in (48_000, 96_000)
    for depth in (16, 24)
    if (channels, depth) != (8, 24)
]


class TestPcmBlurayWritesWhatTheRulesKeep:
    """Each layout that the plan keeps goes through the arguments of the writer, and the packets
    carry the header, the slots and the levels that the rules count on.
    """

    @pytest.mark.parametrize(
        ("layout", "channels", "rate", "depth"),
        CASES,
        ids=[f"{layout}-{rate // 1000}k-{depth}" for layout, _, rate, depth in CASES],
    )
    def test_the_header_and_the_slots_of_the_packets(
        self, ffmpeg: str, folder: Path, layout: str, channels: int, rate: int, depth: int
    ) -> None:
        assert lpcm_decision(source_stream(layout, channels, rate, depth)) == LpcmChoice(
            channels, rate, depth
        )
        clip = lpcm_clip(
            ffmpeg, level_source(ffmpeg, folder, layout, channels, rate), folder, rate, depth
        )
        _, assignment, order = PLACEMENT[layout]
        found = packets(clip)
        assert found, "the clip has no sound"
        for payload in found:
            size, got, rate_code, depth_flag = header_of(payload)
            assert (got, rate_code, depth_flag) == (
                assignment,
                RATE_NIBBLE[rate],
                DEPTH_FLAG[depth],
            )
            assert size == len(payload) - 4
            assert size % (lpcm_slots(channels) * depth // 8) == 0  # whole instants
        assert placed(found[0], lpcm_slots(channels), depth) == order

    @pytest.mark.parametrize("layout", ["stereo", "3.0", "4.0", "5.0(side)", "5.1", "5.1(side)"])
    @pytest.mark.parametrize("depth", [16, 24])
    def test_at_192_khz_with_up_to_six_slots(
        self, ffmpeg: str, folder: Path, layout: str, depth: int
    ) -> None:
        channels, assignment, order = PLACEMENT[layout]
        assert lpcm_decision(source_stream(layout, channels, 192_000, depth)) == LpcmChoice(
            channels, 192_000, depth
        )
        clip = lpcm_clip(
            ffmpeg, level_source(ffmpeg, folder, layout, channels, 192_000), folder, 192_000, depth
        )
        first = packets(clip)[0]
        assert header_of(first)[1:] == (assignment, RATE_NIBBLE[192_000], DEPTH_FLAG[depth])
        assert placed(first, lpcm_slots(channels), depth) == order

    def test_seven_one_at_16_bits_is_written_as_the_rules_say(
        self, ffmpeg: str, folder: Path
    ) -> None:
        clip = lpcm_clip(ffmpeg, level_source(ffmpeg, folder, "7.1", 8, 48_000), folder, 48_000, 16)
        assert placed(packets(clip)[0], 8, 16) == PLACEMENT["7.1"][2]

    def test_seven_one_at_24_bits_is_refused_while_ffmpeg_writes_it_wrong(
        self, ffmpeg: str, folder: Path
    ) -> None:
        """The header is right, the samples are not: the rule that refuses it stands as long as
        this holds. A ffmpeg that writes it right makes this test skip, and the rule can go.
        """
        clip = lpcm_clip(ffmpeg, level_source(ffmpeg, folder, "7.1", 8, 48_000), folder, 48_000, 24)
        found = placed(packets(clip)[0], 8, 24)
        if found == PLACEMENT["7.1"][2]:
            pytest.skip("this ffmpeg writes 7.1 at 24 bits right: the refusal of the plan can go")
        assert header_of(packets(clip)[0])[1] == PLACEMENT["7.1"][1]
        refusal = lpcm_decision(source_stream("7.1", 8, 48_000, 24))
        assert isinstance(refusal, Refusal) and "7.1 en 24 bits" in refusal.reason


def ffprobe_streams(clip: Path) -> list[dict[str, object]]:
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    done = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-print_format", "json",
         "-show_streams", str(clip)],
        capture_output=True, text=True, check=True, timeout=60,
    )  # fmt: skip
    streams: list[dict[str, object]] = json.loads(done.stdout)["streams"]
    return streams


@pytest.fixture(scope="module")
def film(ffmpeg: str, folder: Path) -> Path:
    """A 3 s movie with three sound tracks: an AC-3 5.1 that the disc copies, a DTS 5.1 and a FLAC
    5.1 at 96 kHz and 24 bits, the last two with a tone of their own in each channel.
    """
    path = folder / "film.mkv"
    five_one = "pan=5.1|c0=c0|c1=c0|c2=c0|c3=c0|c4=c0|c5=c0"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=24000/1001:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3",
        *distinct_channels(3), *distinct_channels(3),
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-filter:a:0", five_one, "-c:a:0", "ac3", "-b:a:0", "448k",
        "-c:a:1", "dca", "-strict", "-2",
        "-filter:a:2", "aresample=96000", "-c:a:2", "flac", "-sample_fmt:a:2", "s32",
        "-bits_per_raw_sample:a:2", "24",
        "-metadata:s:a:0", "language=fre", "-metadata:s:a:1", "language=eng",
        "-metadata:s:a:2", "language=ger", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=180)
    return path


def disc_with_kept_sound(root: Path, film: Path) -> tuple[DiscPlan, Path]:
    """The disc of ``film`` whose DTS and FLAC tracks are kept, then a second movie of the same
    file with its DTS track only (kept too).
    """
    project = Project.new("Son gardé")
    media = probe_media(film)
    dts, lossless = media.audio[1].index, media.audio[2].index
    tracks = [TrackSelection(stream_index=a.index, language=a.language) for a in media.audio]
    for index in (dts, lossless):
        tracks = with_audio_mode(tracks, index, AudioMode.KEEP)
    project.add_title(Title(name="Film", source_path=film, media=media, audio_tracks=tracks))
    only_dts = [
        TrackSelection(stream_index=a.index, language=a.language, enabled=a.index == dts)
        for a in media.audio
    ]
    only_dts = with_audio_mode(only_dts, dts, AudioMode.KEEP)
    project.add_title(Title(name="Film 2", source_path=film, media=media, audio_tracks=only_dts))
    plan = disc_of(project)
    disc = root / "disc"
    BdmvkitWriter().write(plan, root / "images", disc, options=WriteOptions(draft=True))
    return plan, disc


@pytest.fixture(scope="module")
def disc(folder: Path, film: Path) -> tuple[DiscPlan, Path]:
    return disc_with_kept_sound(folder, film)


class TestTheDiscDeclaresWhatItCarries:
    def test_the_plan_copies_the_dts_and_writes_the_flac_as_lpcm(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        plan, _ = disc
        assert [(a.codec, a.copy, a.channels, a.sample_rate) for a in plan.titles[0].audio] == [
            ("ac3", True, 6, 48_000),
            ("dts", True, 6, 48_000),
            ("lpcm", False, 6, 96_000),
        ]
        assert plan.titles[0].audio[2].bit_depth == 24

    def test_the_clip_carries_what_the_plan_says(self, disc: tuple[DiscPlan, Path]) -> None:
        _, root = disc
        streams = ffprobe_streams(root / "BDMV" / "STREAM" / "00001.m2ts")
        assert [
            (s["codec_name"], int(str(s["channels"])), int(str(s["sample_rate"]))) for s in streams
        ] == [
            ("ac3", 6, 48_000),
            ("dts", 6, 48_000),
            ("pcm_bluray", 6, 96_000),
        ]

    def test_the_lpcm_track_says_24_bits_and_the_second_movie_has_its_dts_alone(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        _, root = disc
        streams = ffprobe_streams(root / "BDMV" / "STREAM" / "00001.m2ts")
        assert streams[2]["bits_per_raw_sample"] == "24"
        second = ffprobe_streams(root / "BDMV" / "STREAM" / "00002.m2ts")
        assert [(s["codec_name"], s["channels"], s["id"]) for s in second] == [("dts", 6, "0x1100")]

    def test_the_pmt_the_clip_information_and_the_playlist_declare_it(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        """AC-3 0x81, DTS 0x82, LPCM 0x80; the attribute is the format (6: multichannel) and the
        sampling frequency (1: 48 kHz, 4: 96 kHz) of each.
        """
        _, root = disc
        found = bdparse.read_disc(root)
        pmt = [
            s["type"] for s in found["streams"]["00001"]["pmt"]["streams"] if s["pid"] != "0x1011"
        ]
        clip = [
            (s["coding"], s["attr"][:2])
            for s in found["clips"]["00001"]["programs"][0]["streams"]
            if s["pid"] != "0x1011"
        ]
        playlist = [
            (s["coding"], s["attr"][:2])
            for s in found["playlists"]["00001"]["items"][0]["streams"]
            if s["kind"] == "audio"
        ]
        assert pmt == ["0x81", "0x82", "0x80"]
        assert clip == playlist == [("0x81", "61"), ("0x82", "61"), ("0x80", "64")]

    def test_the_lpcm_packets_carry_the_header_of_the_track(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        _, root = disc
        first = packets(root / "BDMV" / "STREAM" / "00001.m2ts", pid=0x1102)[0]
        assert header_of(first)[1:] == (9, RATE_NIBBLE[96_000], DEPTH_FLAG[24])

    def test_no_packet_of_the_clip_has_an_unbounded_length(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        _, root = disc
        assert unbounded_pes(root / "BDMV" / "STREAM" / "00001.m2ts") == []

    def test_the_size_that_was_announced_holds_the_disc_that_was_written(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        plan, root = disc
        real = sum(f.stat().st_size for f in root.rglob("*") if f.is_file())
        bound = BdmvkitWriter().size_bound(plan)
        assert bound is not None and bound >= real


@pytest.fixture(scope="module")
def core(ffmpeg: str, folder: Path) -> Path:
    """0.5 s of a DTS core 5.1 on the PID of the first sound track, as ffmpeg marks it."""
    clip = folder / "core.m2ts"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=0.5",
        "-ac", "6", "-c:a", "dca", "-strict", "-2", "-streamid", "0:4352",
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", "-mpegts_pmt_start_pid", "256", str(clip),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=60)
    return clip


class TestADtsCoreIsRetypedToWhatTheDiscDeclares:
    """ffmpeg marks every DTS by its channels (0x82 up to 6, 0x85 above): ``bdmvkit`` writes the
    type that the disc declares into the PMT — and refuses a sound of another kind. The plan
    declares a DTS-HD track from the profile of the source, and relies on both.
    """

    @staticmethod
    def title(clip: Path, coding: int) -> SimpleNamespace:
        return SimpleNamespace(id="film", clip=str(clip), audio=[SimpleNamespace(coding=coding)])

    def test_the_clip_says_dts(self, core: Path) -> None:
        m2ts = pytest.importorskip("bdmvkit.m2ts")
        assert m2ts.stream_pids(str(core)) == {0x1100: 0x82}

    @pytest.mark.parametrize(("declared", "retyped"), [(0x85, 0x85), (0x86, 0x86)])
    def test_a_dts_hd_declaration_retypes_the_pmt(
        self, core: Path, declared: int, retyped: int, tmp_path: Path
    ) -> None:
        nav = pytest.importorskip("bdmvkit.nav")
        m2ts = pytest.importorskip("bdmvkit.m2ts")
        copy = tmp_path / "core.m2ts"
        shutil.copy(core, copy)
        types = nav.audio_stream_types(self.title(copy, declared))
        assert types == {0x1100: retyped}
        m2ts.set_stream_types(str(copy), types)
        assert m2ts.stream_pids(str(copy)) == {0x1100: retyped}

    def test_a_dts_declared_as_dts_needs_no_change(self, core: Path) -> None:
        nav = pytest.importorskip("bdmvkit.nav")
        assert nav.audio_stream_types(self.title(core, 0x82)) == {}

    @pytest.mark.parametrize("declared", [0x80, 0x81])
    def test_a_dts_declared_as_another_kind_is_refused(self, core: Path, declared: int) -> None:
        kit = pytest.importorskip("bdmvkit")
        nav = pytest.importorskip("bdmvkit.nav")
        with pytest.raises(kit.BdmvError, match="stream type"):
            nav.audio_stream_types(self.title(core, declared))


# --------------------------------------------------------------------------- #
# What readers that share nothing with the writer make of the disc
# --------------------------------------------------------------------------- #
FIRST_MOVIE = "0x1100 0x81 0x61, 0x1101 0x82 0x61, 0x1102 0x80 0x64"  # AC-3 5.1, DTS 5.1, LPCM 96k
SECOND_MOVIE = "0x1100 0x82 0x61"  # the DTS track alone
ATTRIBUTES = "(PID, coding type, attributes)"


def sounds_judged(root: Path, plan: DiscPlan) -> list[semantics.Check]:
    """The checks of the judge on the sound tracks of the movies of the disc in ``root``."""
    judged = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(root))
    return [check for check in judged if ": sound tracks (" in check.text]


def the_check(movie: int, place: str, found: str, expected: str) -> str:
    types = place.endswith("PMT")
    what = "(PID, stream type)" if types else ATTRIBUTES
    return f"title {movie}: {place}: sound tracks {what} {found} (expected {expected})"


def only_types(text: str) -> str:
    """``text`` without the attributes (``0x1100 0x81 0x61`` becomes ``0x1100 0x81``)."""
    return re.sub(r"(0x[0-9a-f]{4} 0x[0-9a-f]{2}) 0x[0-9a-f]{2}", r"\1", text)


class TestTheJudgeOfTheCodingTypes:
    def test_it_finds_each_sound_where_the_plan_puts_it_for_both_movies(
        self, disc: tuple[DiscPlan, Path]
    ) -> None:
        plan, root = disc
        found = sounds_judged(root, plan)
        assert all(check.ok for check in found), [c.text for c in found if not c.ok]
        assert [check.text for check in found] == [
            the_check(1, "MPLS", FIRST_MOVIE, FIRST_MOVIE),
            the_check(1, "clip 00001 CLPI", FIRST_MOVIE, FIRST_MOVIE),
            the_check(1, "clip 00001 PMT", only_types(FIRST_MOVIE), only_types(FIRST_MOVIE)),
            the_check(2, "MPLS", SECOND_MOVIE, SECOND_MOVIE),
            the_check(2, "clip 00002 CLPI", SECOND_MOVIE, SECOND_MOVIE),
            the_check(2, "clip 00002 PMT", only_types(SECOND_MOVIE), only_types(SECOND_MOVIE)),
        ]

    def test_the_other_checks_of_the_judge_pass_too(self, disc: tuple[DiscPlan, Path]) -> None:
        """The disc has no menu (``disc_of``): its Top Menu key plays the first movie, which the
        judge no longer faults (release 1.2.1), so nothing differs."""
        plan, root = disc
        judged = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(root))
        assert semantics.failures(judged) == []


def copy_of(root: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "spoiled"
    shutil.copytree(root, copy)
    return copy


def patch(disc: Path, names: tuple[str, ...], old: str, new: str) -> None:
    """Changes ``old`` into ``new`` (hexadecimal text of bytes), once, in each of the files."""
    for name in names:
        data = (disc / name).read_bytes()
        assert data.count(bytes.fromhex(old)) == 1, (name, old)
        (disc / name).write_bytes(data.replace(bytes.fromhex(old), bytes.fromhex(new)))


class TestACopyWithOneByteChangedInEachPlace:
    """The disc is copied and one thing is changed in one place (the PMT of the clip, its clip
    information, the PlayList; the backup of the last two too, so that they still agree with one
    another): the judge says it, in that place, and in no other place.
    """

    @pytest.mark.parametrize(
        ("place", "found"),
        [
            ("clip 00001 PMT", "0x1100 0x81, 0x1101 0x81, 0x1102 0x80"),  # the DTS typed AC-3
            ("clip 00001 CLPI", "0x1100 0x81 0x61, 0x1101 0x81 0x61, 0x1102 0x80 0x64"),
            ("MPLS", "0x1100 0x81 0x61, 0x1101 0x82 0x31, 0x1102 0x80 0x64"),  # the DTS in stereo
        ],
    )
    def test_the_judge_names_the_place_and_only_that_place(
        self, disc: tuple[DiscPlan, Path], tmp_path: Path, place: str, found: str
    ) -> None:
        plan, root = disc
        copy = copy_of(root, tmp_path)
        if place.endswith("PMT"):
            m2ts = pytest.importorskip("bdmvkit.m2ts")
            m2ts.set_stream_types(str(copy / "BDMV" / "STREAM" / "00001.m2ts"), {0x1101: 0x81})
        elif place.endswith("CLPI"):
            names = ("BDMV/CLIPINF/00001.clpi", "BDMV/BACKUP/CLIPINF/00001.clpi")
            patch(copy, names, "11011582", "11011581")  # PID 0x1101, 21 bytes, coding type
        else:
            names = ("BDMV/PLAYLIST/00001.mpls", "BDMV/BACKUP/PLAYLIST/00001.mpls")
            patch(copy, names, "058261", "058231")  # 5 bytes, DTS, stereo at 48 kHz
        wanted = FIRST_MOVIE if not place.endswith("PMT") else only_types(FIRST_MOVIE)
        failed = [c.text for c in sounds_judged(copy, plan) if not c.ok]
        assert failed == [the_check(1, place, found, wanted)]

    def test_the_second_movie_is_judged_under_its_own_number(
        self, disc: tuple[DiscPlan, Path], tmp_path: Path
    ) -> None:
        plan, root = disc
        copy = copy_of(root, tmp_path)
        m2ts = pytest.importorskip("bdmvkit.m2ts")
        m2ts.set_stream_types(str(copy / "BDMV" / "STREAM" / "00002.m2ts"), {0x1100: 0x81})
        failed = [c.text for c in sounds_judged(copy, plan) if not c.ok]
        assert failed == [the_check(2, "clip 00002 PMT", "0x1100 0x81", "0x1100 0x82")]


class TestTheLpcmCarriesTheSoundOfTheSource:
    def test_each_channel_of_the_packets_is_the_channel_of_the_source_sample_for_sample(
        self, ffmpeg: str, film: Path, disc: tuple[DiscPlan, Path]
    ) -> None:
        """The packets are read by the code of the support (the format of the BDAV packet, the
        slots of ``pcm_bluray``), the source is decoded by ffmpeg (a 24-bit FLAC): a channel that
        moved, a sample that was dropped or rounded, would not match.
        """
        _, root = disc
        instants = 24_000  # a quarter of a second at 96 kHz
        found = unplaced(
            packets(root / "BDMV" / "STREAM" / "00001.m2ts", pid=0x1102),
            PLACEMENT["5.1(side)"][2],
            24,
            instants,
        )
        source = decoded(ffmpeg, film, 2, 0.5)
        assert len(found) == len(source) == 6
        assert len({tuple(channel[:500]) for channel in source}) == 6  # six different sounds
        for number, (heard, wanted) in enumerate(zip(found, source, strict=True), 1):
            assert heard == wanted[:instants], f"channel {number}"


@pytest.fixture(scope="module")
def long_disc(ffmpeg: str, folder: Path) -> Path:
    """A disc of one movie of 3 min 05 s (libbluray ignores the titles that are shorter) with an
    AC-3 5.1 track that it copies, a DTS 5.1 and a lossless 5.1 at 48 kHz and 16 bits, the two
    last ones kept; the picture does not change, so that it encodes fast.
    """
    film = folder / "long.mkv"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x303030:size=1920x1080:rate=24000/1001:duration=185",
        *distinct_channels(185), *distinct_channels(185), *distinct_channels(185),
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a:0", "ac3", "-b:a:0", "448k",
        "-c:a:1", "dca", "-strict", "-2", "-c:a:2", "flac", "-sample_fmt:a:2", "s16", str(film),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=600)
    media = probe_media(film)
    project = Project.new("Long")
    tracks = [TrackSelection(stream_index=a.index, language=a.language) for a in media.audio]
    for stream in media.audio[1:]:
        tracks = with_audio_mode(tracks, stream.index, AudioMode.KEEP)
    project.add_title(Title(name="Film", source_path=film, media=media, audio_tracks=tracks))
    plan = disc_of(project)
    root = folder / "long-disc"
    BdmvkitWriter().write(plan, folder / "long-images", root, options=WriteOptions(draft=True))
    shutil.rmtree(folder / "long-images", ignore_errors=True)
    film.unlink()
    return root


@pytest.mark.slow
class TestLibbluray:
    """libbluray, the reference implementation for reading, lists the DTS and the LPCM track of
    the movie next to the AC-3 one (it ignores a title that lasts less than 180 s).
    """

    def test_it_lists_the_three_sound_tracks_of_the_movie(self, long_disc: Path) -> None:
        ffprobe = shutil.which("ffprobe")
        assert ffprobe is not None
        done = subprocess.run(
            [ffprobe, "-v", "error", "-playlist", "1", "-show_entries",
             "stream=id,codec_name,channels,sample_rate", "-of", "json", f"bluray:{long_disc}"],
            capture_output=True, text=True, timeout=300, check=False,
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        found = [s for s in json.loads(done.stdout)["streams"] if s["id"] != "0x1fff"]
        sounds = [(s["id"], s["codec_name"], s["channels"]) for s in found if "channels" in s]
        assert sounds == [
            ("0x1100", "ac3", 6), ("0x1101", "dts", 6), ("0x1102", "pcm_bluray", 6),
        ]  # fmt: skip
