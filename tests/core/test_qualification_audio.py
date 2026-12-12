"""Qualification disc whose movie keeps two sounds (``--keep-audio``): the project, the plan, the
checklist M of ``docs/QUALIFICATION.md`` and the pure parts of the tool's module.

The movie of that disc has two sound tracks more, a DTS 5.1 and a lossless 5.1, that the disc keeps
as they are (the DTS copied, the other written as LPCM) instead of converting them to AC-3. What a
player makes of them is only said as a sentence ("Not tried on a player yet"): nothing of it was
tried. The measures that need ffmpeg are in ``tests/integration/test_qualification_audio.py``.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
from array import array
from collections.abc import Iterator
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core.project_io import project_to_dict
from bdstyler.diagnostics import semantics
from bdstyler.diagnostics.audio_types import ExpectedSound, check_sounds
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    AudioMode,
    AudioStreamInfo,
    MediaInfo,
    MenuMusic,
    Project,
    VideoFormat,
)

from .qualification_support import (
    FRAME_1080,
    analysis,
    key_paths,
    load_tool,
    make_sources,
    media,
    normalized,
)

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"


@pytest.fixture
def audio(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_audio.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_audio.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
def four_tracks(sources: q.QualificationSources) -> dict[str, Any]:
    """The analyses that the media of the tool give: a movie with four sound tracks (AC-3 2.0, AAC
    5.1, DTS 5.1, FLAC 5.1 at 24 bits and 48 kHz), the other media as usual.
    """
    infos = media(sources, FPS_23_976)
    film = infos["film_info"]
    film.audio += [
        AudioStreamInfo(
            index=3, codec="dts", channels=6, bit_rate=1_411_200, language="fre", profile="DTS",
            channel_layout="5.1(side)",
        ),
        AudioStreamInfo(
            index=4, codec="flac", channels=6, language="eng", bit_depth=24,
            channel_layout="5.1(side)",
        ),
    ]  # fmt: skip
    for position, stream in enumerate(film.subtitles):
        stream.index = 5 + position
    return infos


def keeping(sources: q.QualificationSources, **options: Any) -> Project:
    """Project of the disc that the tool makes with ``--keep-audio``."""
    return q.build_project(sources, **four_tracks(sources), keep_audio=True, **options)


@pytest.fixture
def plan(sources: q.QualificationSources) -> DiscPlan:
    return compile_project(keeping(sources))


class TestDisc:
    def test_the_dts_and_the_lossless_track_are_kept(self, sources: q.QualificationSources) -> None:
        film = keeping(sources).titles[0]
        assert [track.audio_mode for track in film.audio_tracks] == [
            AudioMode.AUTO, AudioMode.AUTO, AudioMode.KEEP, AudioMode.KEEP,
        ]  # fmt: skip
        assert [track.stream_index for track in film.audio_tracks] == [1, 2, 3, 4]
        bonus = keeping(sources).titles[1]
        assert {track.audio_mode for track in bonus.audio_tracks} == {AudioMode.AUTO}

    def test_the_plan_copies_the_dts_and_writes_the_lossless_track_as_lpcm(
        self, plan: DiscPlan
    ) -> None:
        film, bonus = plan.titles
        assert [(a.codec, a.copy, a.channels, a.sample_rate) for a in film.audio] == [
            ("ac3", True, 2, 48_000),  # the 440 Hz tone, copied
            ("ac3", False, 6, 48_000),  # the 880 Hz with beeps, converted
            ("dts", True, 6, 48_000),
            ("lpcm", False, 6, 48_000),
        ]
        assert film.audio[3].bit_depth == 24
        assert [a.language for a in film.audio] == ["fre", "eng", "fre", "eng"]
        assert [a.codec for a in bonus.audio] == ["ac3"]

    def test_the_plan_says_that_it_is_experimental_and_not_tried_on_a_player(
        self, plan: DiscPlan
    ) -> None:
        kept = [w for w in plan.warnings if w.code == "title.audio_kept"]
        assert len(kept) == 2
        assert all("jamais essayé sur une platine" in w.message for w in kept)
        assert not [w for w in plan.warnings if w.code in ("title.audio_not_kept",)]

    def test_the_titles_chapters_menus_and_subtitles_are_those_of_the_usual_disc(
        self, sources: q.QualificationSources
    ) -> None:
        plain = compile_project(q.build_project(sources, **media(sources, FPS_23_976)))
        kept = compile_project(keeping(sources))
        assert [(t.name, t.chapters, len(t.subtitles)) for t in kept.titles] == [
            (t.name, t.chapters, len(t.subtitles)) for t in plain.titles
        ]
        assert [(m.name, [b.label for b in m.buttons]) for m in kept.menus] == [
            (m.name, [b.label for b in m.buttons]) for m in plain.menus
        ]

    def test_the_tones_and_the_slots_are_what_the_checklist_says(self) -> None:
        assert q.KEEP_AUDIO_TONES == (400, 500, 600, 60, 700, 800)
        assert len(set(q.KEEP_AUDIO_TONES)) == 6
        assert not set(q.KEEP_AUDIO_TONES) & {q.FILM_FRENCH_TONE, q.FILM_ENGLISH_TONE}
        assert q.KEEP_AUDIO_SLOT_S * len(q.KEEP_AUDIO_TONES) <= q.QUICK.film_seconds
        assert q.KEPT_AUDIO == (2, 3)
        assert {"KEEP_AUDIO_TONES", "KEEP_AUDIO_SLOT_S"} <= set(q.__all__)


class TestOtherDiscsStayWhatTheyWere:
    def test_the_option_is_off_by_default(self) -> None:
        assert q.build_project.__kwdefaults__["keep_audio"] is False

    def test_the_option_left_out_changes_nothing_in_any_variant(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        variants: list[dict[str, Any]] = [{}, {"music": music}, {"stamp": "fabriqué le 03/12"}]
        for options in variants:
            infos = media(sources, FPS_23_976)
            explicit = q.build_project(sources, **infos, **options, keep_audio=False)
            default = q.build_project(sources, **infos, **options)
            assert normalized(explicit) == normalized(default), options
            assert {t.audio_mode for title in explicit.titles for t in title.audio_tracks} == {
                AudioMode.AUTO
            }

    def test_a_movie_with_four_tracks_is_not_kept_without_the_option(
        self, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, **four_tracks(sources))
        assert {t.audio_mode for t in project.titles[0].audio_tracks} == {AudioMode.AUTO}

    def test_the_project_keeps_its_schema_and_its_shape(
        self, sources: q.QualificationSources
    ) -> None:
        asked = project_to_dict(keeping(sources))
        plain = project_to_dict(q.build_project(sources, **four_tracks(sources)))
        assert asked["schema_version"] == plain["schema_version"] == Project.SCHEMA_VERSION == 5
        assert key_paths(asked["project"]) == key_paths(plain["project"])
        modes = [t["audio_mode"] for t in asked["project"]["titles"][0]["audio_tracks"]]
        assert modes == ["auto", "auto", "keep", "keep"]


class TestRefusals:
    @pytest.mark.parametrize("option", ["music", "interlaced", "copy", "cadence", "720"])
    def test_what_it_does_not_go_with(self, tmp_path: Path, option: str) -> None:
        made, options = replace(make_sources(tmp_path), cadence=None), {}
        infos = four_tracks(made)
        if option == "music":
            song = tmp_path / "musique.flac"
            song.write_bytes(b"fLaC")
            options["music"] = MenuMusic(path=song, duration_ms=1000)
        elif option == "interlaced":
            made = replace(made, interlaced=tmp_path / "entrelace.mkv")
        elif option == "copy":
            options["copy_bonus"] = True
        elif option == "cadence":
            made = make_sources(tmp_path)
            options["cadence_rate"] = FPS_25
            options["cadence_info"] = analysis(made.cadence, 185, FPS_50, FRAME_1080)  # type: ignore[arg-type]
        else:
            options["video_format"] = VideoFormat.HD_720
        with pytest.raises(ValueError, match="a disc with its sound kept does not go with music"):
            q.build_project(made, **infos, keep_audio=True, **options)

    def test_it_needs_the_analysis_of_a_movie(self, sources: q.QualificationSources) -> None:
        infos = four_tracks(sources)
        infos["film_info"] = None
        with pytest.raises(ValueError, match="needs the analysis of a movie"):
            q.build_project(sources, **infos, keep_audio=True)

    @pytest.mark.parametrize(
        ("codecs", "found"),
        [
            (["ac3", "aac"], "ac3, aac"),  # the usual movie
            (["ac3", "aac", "flac", "dts"], "ac3, aac, flac, dts"),  # the two kept, swapped
            (["ac3", "aac", "dts", "flac", "eac3"], "ac3, aac, dts, flac, eac3"),  # one too many
            ([], "none"),
        ],
    )
    def test_it_needs_a_dts_and_a_flac_as_tracks_3_and_4(
        self, sources: q.QualificationSources, codecs: list[str], found: str
    ) -> None:
        infos = four_tracks(sources)
        film: MediaInfo = infos["film_info"]
        film.audio = [AudioStreamInfo(index=k + 1, codec=codec) for k, codec in enumerate(codecs)]
        with pytest.raises(
            ValueError, match=rf"tracks 3 and 4 are a DTS and a FLAC \(found: {found}"
        ):
            q.build_project(sources, **infos, keep_audio=True)


# --------------------------------------------------------------------------- #
# The checklist M
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- keep-audio -->") : text.index("<!-- /keep-audio -->")]


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- keep-audio -->"), text.index("<!-- /keep-audio -->")
        assert text.index("<!-- /720p -->") < start < end < text.index("## 4. After the trials")
        assert text.count("<!-- keep-audio -->") == text.count("<!-- /keep-audio -->") == 1
        assert "### M. " in text[start:end]

    def test_the_seven_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| M\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"M{k}" for k in range(1, 8)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
        assert "not tried on a player yet" in block()

    def test_the_checklist_says_what_the_disc_is(self) -> None:
        text = " ".join(block().split())
        names = ("front left", "front right", "center", "LFE", "rear left", "rear right")
        for hertz, name in zip(q.KEEP_AUDIO_TONES, names, strict=True):
            assert f"{hertz} Hz {name}" in text, (hertz, name)
        for wanted in (
            f"{q.KEEP_AUDIO_SLOT_S} s each", f"every {q.KEEP_AUDIO_SLOT_S * 6} s", "**DTS**",
            "**LPCM**", "24 bits and 48 kHz", "6.9 Mbit/s", "experimental", "four** sound tracks",
        ):  # fmt: skip
            assert wanted in text, wanted
        assert f"{q.FILM_FRENCH_TONE} Hz" in text and f"{q.FILM_ENGLISH_TONE} Hz" in text

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        intro = " ".join(GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0].split())
        for wanted in (
            "`--keep-audio`", "not tried on a player yet", "6.9 Mbit/s", "DTS encoder (`dca`)",
            "without `--draft`", "Son d'origine (expérimental)", "checklist M",
        ):  # fmt: skip
            assert wanted in intro, wanted
        after = intro.split("`--keep-audio` does not go with")[1][:200]
        for other in ("`--copy`", "`--music`", "`--interlaced`", "`--fields`", "`--cadence`"):
            assert other in after, other
        assert "`--video-format 720`" in after

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert "G to N" in before and "**M** the one of a disc whose movie keeps" in before
        landmarks = text.split("### A. Recognition")[0]
        assert "`--keep-audio`" in landmarks and "(section M)" in landmarks
        (c7,) = (line for line in text.splitlines() if line.startswith("| C7 |"))
        assert "`--keep-audio`" in c7 and "3 (DTS) and 4 (LPCM)" in c7

    def test_the_grid_names_every_button_of_the_disc(self, plan: DiscPlan) -> None:
        text = GRID.read_text(encoding="utf-8")
        names = [b.label for menu in plan.menus for b in menu.buttons]
        assert [x for x in names if x not in text and "Chapitre " not in x] == []

    def test_the_architecture_names_the_files_of_the_judge_and_of_the_disc(self) -> None:
        text = " ".join((ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").split())
        for wanted in ("tools/qualification_audio.py", "audio_types.py"):
            assert wanted in text, wanted


# --------------------------------------------------------------------------- #
# The pure parts of the tool
# --------------------------------------------------------------------------- #
class TestConstants:
    def test_the_tones_and_the_slots_are_those_of_the_project(self, audio: ModuleType) -> None:
        assert audio.TONES == q.KEEP_AUDIO_TONES and audio.SLOT == q.KEEP_AUDIO_SLOT_S
        assert audio.CYCLE == 12 and (audio.DTS, audio.LPCM) == q.KEPT_AUDIO
        assert len(audio.CHANNELS) == len(audio.TONES)

    def test_the_clip_has_the_tracks_that_the_plan_has(
        self, audio: ModuleType, plan: DiscPlan
    ) -> None:
        names = {"ac3": "ac3", "dts": "dts", "lpcm": "pcm_bluray"}
        wanted = [
            (names[a.codec], a.channels, f"0x{0x1100 + k:04x}")
            for k, a in enumerate(plan.titles[0].audio)
        ]
        assert wanted == list(audio.SOUNDS)

    def test_the_playlist_declares_the_languages_that_the_plan_has(
        self, audio: ModuleType, plan: DiscPlan
    ) -> None:
        film = plan.titles[0]
        assert [*(a.language for a in film.audio), *(s.language for s in film.subtitles)] == (
            audio.FILM_LANGUAGES
        )

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, audio: ModuleType) -> None:
        assert (audio.START, audio.END) == ("<!-- keep-audio -->", "<!-- /keep-audio -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(audio.START) == text.count(audio.END) == 1

    def test_the_banner_of_the_sheet(self, audio: ModuleType) -> None:
        text = " ".join(audio.banner())
        for wanted in (
            "`--keep-audio`",
            "experimental",
            "not tried on a player yet",
            "checklist M",
        ):
            assert wanted in text, wanted

    def test_the_module_is_short_enough_to_read(self) -> None:
        assert (
            len((TOOLS / "qualification_audio.py").read_text(encoding="utf-8").splitlines()) < 400
        )


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(audio: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options of the tool that ``--keep-audio`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in ("copy", "music", "interlaced", "fields"):
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    audio.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, audio: ModuleType) -> None:
        args = parsed(audio)
        assert not audio.selected(args) and audio.refusal(args) is None

    def test_the_option_is_selected(self, audio: ModuleType) -> None:
        assert audio.selected(parsed(audio, "--keep-audio"))

    def test_the_option_alone_is_not_refused(self, audio: ModuleType) -> None:
        assert audio.refusal(parsed(audio, "--keep-audio", "--video-format", "1080")) is None

    def test_nothing_is_refused_without_the_option(self, audio: ModuleType) -> None:
        args = parsed(audio, "--copy", "--music", "--cadence", "25", "--video-format", "720")
        assert audio.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
            (["--copy"], "--copy"), (["--music"], "--music"),
            (["--interlaced"], "--interlaced"), (["--fields"], "--fields"),
            (["--cadence", "25"], "--cadence"), (["--cadence", "29.97"], "--cadence"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )  # fmt: skip
    def test_each_option_it_does_not_go_with_is_named(
        self, audio: ModuleType, other: list[str], named: str
    ) -> None:
        why = audio.refusal(parsed(audio, "--keep-audio", *other))
        assert why is not None and f"--keep-audio does not go with {named}:" in why
        assert "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, audio: ModuleType) -> None:
        why = audio.refusal(parsed(audio, "--keep-audio", "--music", "--copy"))
        assert why is not None and "does not go with --copy:" in why

    def test_the_help_names_what_it_does_not_go_with(self, audio: ModuleType) -> None:
        parser = argparse.ArgumentParser()
        audio.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for option in ("--copy", "--music", "--interlaced", "--fields", "--cadence"):
            assert option in text
        assert "--video-format 720" in text and "not tried on a player" in text


# --------------------------------------------------------------------------- #
# The ffmpeg command of the movie
# --------------------------------------------------------------------------- #
class TestTheMovie:
    def test_the_sound_is_six_gated_sines_in_a_5_1_layout(self, audio: ModuleType) -> None:
        graph = audio.six_tones(40)
        assert graph.startswith("aevalsrc='") and graph.endswith("':s=48000:d=40:c=5.1(side)")
        gated = graph.split("'")[1].split("|")
        assert len(gated) == 6
        for k, (hertz, expression) in enumerate(zip(q.KEEP_AUDIO_TONES, gated, strict=True)):
            assert f"sin(2*PI*{hertz}*t)" in expression
            assert f"gte(mod(t,12),{2 * k})" in expression and f"lt(mod(t,12),{2 * k + 2})" in (
                expression
            )

    def test_both_tracks_are_made_from_one_input_after_the_other_inputs(
        self, audio: ModuleType
    ) -> None:
        inputs, maps, options = audio.film_arguments(40, first_input=5)
        assert inputs[:3] == ["-f", "lavfi", "-i"] and inputs[3] == audio.six_tones(40)
        assert maps == ["-map", "5:a", "-map", "5:a"]
        assert audio.film_arguments(40, first_input=7)[1] == ["-map", "7:a", "-map", "7:a"]
        pairs = list(pairwise(options))
        assert ("-c:a:2", "dca") in pairs and ("-strict", "-2") in pairs
        assert ("-c:a:3", "flac") in pairs and ("-sample_fmt:a:3", "s32") in pairs
        assert ("-bits_per_raw_sample:a:3", "24") in pairs
        assert ("-metadata:s:a:2", "language=fre") in pairs
        assert ("-metadata:s:a:3", "language=eng") in pairs
        assert ("-metadata:s:a:2", f"title={audio.TITLES[0]}") in pairs
        assert ("-metadata:s:a:3", f"title={audio.TITLES[1]}") in pairs

    def test_the_titles_of_the_tracks_are_those_of_the_checklist(self, audio: ModuleType) -> None:
        text = block()
        assert f'"{audio.TITLES[0]}"' in text and f'"{audio.TITLES[1]}"' in text


# --------------------------------------------------------------------------- #
# Listening
# --------------------------------------------------------------------------- #
LOW_RATE = 8_000  # the tones of the checklist are all below its half


def sound(
    *, shift: float = 0.0, swap: tuple[int, int] | None = None, mute: int | None = None,
    wrong: dict[int, float] | None = None, leak: float = 0.0, quiet: dict[int, float] | None = None,
    seconds: float = 14.0, bleed: float = 0.0,
) -> array[float]:  # fmt: skip
    """Six channels of the six tones one after the other, as the clip of the tool holds them, at
    ``LOW_RATE`` (a test of the judge, not of ffmpeg): ``shift`` seconds of silence first,
    ``swap`` two slots between their channels, ``mute`` a channel, ``wrong`` a tone in the
    channel of a slot, ``leak`` a share of every tone in the five other channels, ``quiet`` a
    level (of full scale) in the channel of a slot, ``bleed`` seconds that each tone goes on
    after its slot and starts before it (the edges of a slot, where a decoder rings).
    """
    tones = [float(hertz) for hertz in q.KEEP_AUDIO_TONES]
    for slot, hertz in (wrong or {}).items():
        tones[slot] = hertz
    samples = array("f")
    for n in range(round(seconds * LOW_RATE)):
        t = n / LOW_RATE - shift
        slots = []
        if t >= 0:
            slot = int(t // q.KEEP_AUDIO_SLOT_S) % 6
            slots = [slot]
            if t % q.KEEP_AUDIO_SLOT_S < bleed:
                slots.append((slot - 1) % 6)
            if q.KEEP_AUDIO_SLOT_S - t % q.KEEP_AUDIO_SLOT_S < bleed:
                slots.append((slot + 1) % 6)
        values = [0.0] * 6
        for slot in slots:
            heard = slot
            if swap and slot in swap:
                heard = swap[1] if slot == swap[0] else swap[0]
            level = (quiet or {}).get(slot, 0.5)
            tone = math.sin(2 * math.pi * tones[slot] * t) * level
            for channel in range(6):
                if channel == heard and channel != mute:
                    values[channel] += tone
                elif channel != heard:
                    values[channel] += tone * leak
        samples.extend(values)
    return samples


@pytest.fixture
def lowrate(audio: ModuleType, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.setattr(audio, "RATE", LOW_RATE)
    return audio


def judged(audio: ModuleType, **options: Any) -> tuple[bool, str]:
    return audio.judge_slots(audio.measure(sound(**options)))


class TestListening:
    def test_each_tone_in_its_own_channel_passes(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate)
        assert ok, detail
        assert detail == (
            "front left 400 Hz, front right 500 Hz, center 600 Hz, LFE 60 Hz, rear left 700 Hz,"
            " rear right 800 Hz"
        )

    def test_a_delay_before_the_sound_does_not_matter(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, shift=0.7, seconds=14.7)
        assert ok, detail

    def test_the_edges_of_a_slot_are_not_listened_to(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, bleed=0.2)  # the tone before and after rings into the slot
        assert ok, detail
        ok, detail = judged(lowrate, bleed=0.6)  # more than the margin: heard
        assert not ok and "slot 1" in detail

    def test_the_lfe_of_a_dts_track_may_come_out_weaker(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, quiet={3: 0.22})  # 0.15 RMS, as ffmpeg decodes one
        assert ok, detail

    def test_two_channels_that_swap_their_tones_are_found(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, swap=(0, 1))
        assert not ok
        assert "slot 1 (front left, 400 Hz)" in detail and "slot 2 (front right, 500 Hz)" in detail
        assert "slot 3" not in detail

    def test_a_missing_channel_is_found(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, mute=2)
        assert not ok and detail.startswith("slot 3 (center, 600 Hz): 0.00 at ")
        assert "slot 1" not in detail

    def test_a_tone_at_another_frequency_is_found(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, wrong={4: 730.0})
        assert not ok and "slot 5 (rear left, 700 Hz)" in detail and "at 730 Hz" in detail

    def test_a_tone_that_leaks_into_the_other_channels_is_found(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, leak=0.3)  # a mix of the channels, as a stereo downmix does
        assert not ok and detail.count("slot ") == 6 and "other channels up to 0.11" in detail

    def test_a_weak_tone_is_found(self, lowrate: ModuleType) -> None:
        ok, detail = judged(lowrate, quiet={1: 0.05})
        assert not ok and detail.startswith("slot 2 (front right, 500 Hz): 0.04 ")

    def test_a_silence_is_found(self, lowrate: ModuleType) -> None:
        assert lowrate.measure(array("f", [0.0] * (6 * LOW_RATE * 14))) == []
        ok, detail = lowrate.judge_slots([])
        assert not ok and detail == "no sound heard, or less than six slots of it"

    def test_less_than_a_whole_cycle_is_found(self, lowrate: ModuleType) -> None:
        assert lowrate.measure(sound(seconds=9.0)) == []

    def test_the_levels_and_the_frequencies_are_those_of_the_signal(
        self, lowrate: ModuleType
    ) -> None:
        slots = lowrate.measure(sound())
        assert len(slots) == 6 and all(len(slot) == 6 for slot in slots)
        for k, slot in enumerate(slots):
            level, hertz = slot[k]
            assert level == pytest.approx(0.5 / math.sqrt(2), abs=0.01)
            assert hertz == pytest.approx(q.KEEP_AUDIO_TONES[k], abs=1.0)
            assert max(other for c, (other, _) in enumerate(slot) if c != k) == 0.0


# --------------------------------------------------------------------------- #
# The checks that need no clip
# --------------------------------------------------------------------------- #
GOOD = [
    {"id": "0x1100", "codec_name": "ac3", "channels": 2},
    {"id": "0x1101", "codec_name": "ac3", "channels": 6},
    {"id": "0x1102", "codec_name": "dts", "channels": 6, "profile": "DTS", "sample_rate": "48000"},
    {
        "id": "0x1103", "codec_name": "pcm_bluray", "channels": 6, "sample_rate": "48000",
        "bits_per_raw_sample": "24",
    },
]  # fmt: skip


class TestTracks:
    def with_tracks(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, found: list[dict[str, Any]]
    ) -> list[Any]:
        monkeypatch.setattr(audio, "sound_tracks", lambda clip: found)
        return audio.check_tracks(Path("00001.m2ts"))  # type: ignore[no-any-return]

    def test_the_clip_of_the_disc_passes(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        checks = self.with_tracks(audio, monkeypatch, GOOD)
        assert [c.ok for c in checks] == [True, True], [c.detail for c in checks]
        assert checks[0].detail == "ac3 2 0x1100, ac3 6 0x1101, dts 6 0x1102, pcm_bluray 6 0x1103"

    @pytest.mark.parametrize(
        "spoil",
        [
            lambda tracks: tracks[:3],  # no LPCM
            lambda tracks: [*tracks[:2], tracks[3], tracks[2]],  # LPCM before the DTS
            lambda tracks: [*tracks[:2], {**tracks[2], "channels": 2}, tracks[3]],
            lambda tracks: [*tracks[:3], {**tracks[3], "id": "0x1104"}],
            lambda tracks: [*tracks, {"id": "0x1104", "codec_name": "ac3", "channels": 6}],
            lambda tracks: [],
        ],
        ids=["no-lpcm", "swapped", "dts-stereo", "other-pid", "one-more", "none"],
    )
    def test_the_first_check_refuses_other_tracks(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, spoil: Any
    ) -> None:
        checks = self.with_tracks(audio, monkeypatch, spoil(GOOD))
        assert not checks[0].ok

    @pytest.mark.parametrize(
        ("track", "key", "value"),
        [
            (2, "profile", "DTS-HD MA"), (2, "sample_rate", "96000"),
            (3, "sample_rate", "96000"), (3, "bits_per_raw_sample", "16"),
        ],
    )  # fmt: skip
    def test_the_second_check_refuses_another_rate_or_depth(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, track: int, key: str, value: str
    ) -> None:
        spoiled = [dict(t) for t in GOOD]
        spoiled[track][key] = value
        checks = self.with_tracks(audio, monkeypatch, spoiled)
        assert [c.ok for c in checks] == [True, False]
        assert value in checks[1].detail

    def test_a_depth_that_ffprobe_gives_by_the_format_of_the_samples_is_read(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sixteen = [dict(t) for t in GOOD]
        sixteen[3].pop("bits_per_raw_sample")
        sixteen[3]["sample_fmt"] = "s16"
        checks = self.with_tracks(audio, monkeypatch, sixteen)
        assert [c.ok for c in checks] == [True, False] and "LPCM: 48000 Hz, 16 bits" in checks[
            1
        ].detail
        assert audio.depth_of({"bits_per_raw_sample": "N/A", "sample_fmt": "s32"}) == "32"
        assert audio.depth_of({"bits_per_raw_sample": "24", "sample_fmt": "s32"}) == "24"
        assert audio.depth_of({}) is None

    def test_a_clip_with_fewer_tracks_fails_without_raising(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        checks = self.with_tracks(audio, monkeypatch, GOOD[:1])
        assert [c.ok for c in checks] == [False, False]


class TestJudged:
    SOUND = "title 1: MPLS: sound tracks (PID, coding type, attributes) 0x1100 0x81 0x31"

    def test_the_checks_on_the_sound_tracks_are_summed_up(self, audio: ModuleType) -> None:
        judged = [
            semantics.Check(True, "title 1: chapters"),
            semantics.Check(False, "title 1: something else that fails"),
            semantics.Check(True, self.SOUND),
            semantics.Check(True, self.SOUND.replace("MPLS", "clip 00001 CLPI")),
        ]
        check = audio.check_judged(judged)
        assert check.ok and check.detail == "2 checks out of 2"

    def test_a_check_that_fails_is_named(self, audio: ModuleType) -> None:
        bad = self.SOUND.replace("MPLS", "clip 00001 PMT")
        check = audio.check_judged([semantics.Check(True, self.SOUND), semantics.Check(False, bad)])
        assert not check.ok and check.detail == f"1 checks out of 2; {bad}"

    def test_a_judge_that_found_no_sound_check_is_not_a_pass(self, audio: ModuleType) -> None:
        check = audio.check_judged([semantics.Check(True, "title 1: chapters")])
        assert not check.ok and check.detail.startswith("0 checks out of 0")

    def test_the_text_that_it_looks_for_is_the_one_of_the_judge(self, audio: ModuleType) -> None:
        wanted = (ExpectedSound(0x81, 3, 1),)
        found = check_sounds(1, wanted, {"clips": {}, "streams": {}}, {"items": []})
        texts = [text for _, text in found]
        assert texts and all(audio.SOUND_CHECKS in text for text in texts)


class TestEncoders:
    LISTING = (
        " A....D ac3                  ATSC A/52A (AC-3)\n"
        " A....D dca                  DCA (DTS Coherent Acoustics) (codec dts)\n"
        " A..X.. flac                 FLAC (Free Lossless Audio Codec)\n"
        " A....D pcm_bluray           PCM signed 16|24-bit big-endian for Blu-ray media\n"
    )

    def with_listing(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, listing: str
    ) -> None:
        monkeypatch.setattr(audio, "tool", lambda name: name)
        monkeypatch.setattr(audio, "run", lambda command: listing)
        audio.require_encoders()

    def test_a_build_that_has_them_is_enough(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.with_listing(audio, monkeypatch, self.LISTING)

    @pytest.mark.parametrize("name", ["dca", "pcm_bluray", "flac"])
    def test_a_build_that_lacks_one_is_refused_with_its_name(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        listing = "".join(line for line in self.LISTING.splitlines(True) if f" {name} " not in line)
        with pytest.raises(audio.QualificationError, match=rf"must have the {name} encoder"):
            self.with_listing(audio, monkeypatch, listing)

    def test_a_decoder_is_not_an_encoder(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        listing = self.LISTING.replace(" A....D dca ", " ...... dca ")
        with pytest.raises(audio.QualificationError, match="dca encoder"):
            self.with_listing(audio, monkeypatch, listing)


class TestLibbluray:
    """What libbluray lists of the movie (``ffprobe bluray:``), read from the answer of ffprobe."""

    def listing(
        self,
        audio: ModuleType,
        monkeypatch: pytest.MonkeyPatch,
        streams: list[dict[str, str]],
        code: int = 0,
    ) -> Any:
        answer = subprocess.CompletedProcess([], code, json.dumps({"streams": streams}), "")
        monkeypatch.setattr(audio, "tool", lambda name: name)  # also without ffprobe on the PATH
        monkeypatch.setattr(audio.subprocess, "run", lambda *args, **kwargs: answer)
        return audio.check_libbluray(Path("BDSTYLER_ESSAI"))

    def test_a_listing_with_the_dts_and_the_lpcm_track_passes(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        names = ["h264", "ac3", "ac3", "dts", "pcm_bluray", "hdmv_pgs_subtitle"]
        streams = [
            {"id": f"0x{0x1011 + k:04x}", "codec_name": name} for k, name in enumerate(names)
        ]
        streams.append({"id": "0x1fff", "codec_name": "dts"})  # the phantom stream, ignored
        check = self.listing(audio, monkeypatch, streams)
        assert check.ok and check.detail == ", ".join(names)
        assert check.name == "libbluray (BDSTYLER_ESSAI): the DTS and the LPCM track of the movie"

    @pytest.mark.parametrize("missing", ["dts", "pcm_bluray"])
    def test_a_listing_without_one_of_them_fails(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch, missing: str
    ) -> None:
        names = [name for name in ("ac3", "dts", "pcm_bluray") if name != missing]
        check = self.listing(audio, monkeypatch, [{"codec_name": name} for name in names])
        assert not check.ok and missing not in check.detail

    def test_a_track_listed_twice_fails(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        names = ["dts", "dts", "pcm_bluray"]
        assert not self.listing(audio, monkeypatch, [{"codec_name": n} for n in names]).ok

    def test_an_ffprobe_that_fails_gives_a_check_that_fails(
        self, audio: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        check = self.listing(audio, monkeypatch, [{"codec_name": "dts"}], code=1)
        assert not check.ok and check.detail == "none"
