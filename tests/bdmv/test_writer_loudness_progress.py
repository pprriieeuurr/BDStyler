"""The share of the progress that the loudness takes (since 1.3.0): the measures come first, each in
its part of the bar under its own message, the encodings share what is left, a disc without the
setting has the bar it always had, and the bar never goes back.

The meter and ffmpeg are simulated, as in ``test_writer_loudness.py`` (whose helpers these tests
share).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.plan import AudioPlan, DiscPlan, SubtitlePlan, SubtitleSource
from bdstyler.bdmv.writer_loudness import MEASURE_COST, measure_share

from .test_writer_audio_keep import DTS_MA, SOURCES
from .test_writer_loudness import FILM, calls, levelled, reports
from .writer_support import FakeLoudness, Prepared, media, with_sound


class TestTheShareOfTheProgress:
    HEAD = [
        ("Analyse des sources", 0.0),
        ("Encodage du film 1/2 : Film", 0.0),
        ("Encodage du film 1/2 : Film", 0.3),
        ("Encodage du film 1/2 : Film", 0.6),
        ("Encodage du film 2/2 : Bonus", 0.6),
        ("Encodage du film 2/2 : Bonus", 0.7),
        ("Encodage du film 2/2 : Bonus", 0.8),
        ("Écriture du disque : listes de lecture, menus, index…", 0.8),
    ]

    def test_a_disc_without_the_setting_has_the_bar_it_always_had(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        seen = reports(prepared.plan, prepared)
        assert [m for m, _ in seen[: len(self.HEAD)]] == [m for m, _ in self.HEAD]
        assert [f for _, f in seen[: len(self.HEAD)]] == pytest.approx([f for _, f in self.HEAD])

    def test_with_nothing_to_measure_the_bar_is_the_same(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_kit.media[FILM] = media(Path(FILM), seconds=1800.0, audio=SOURCES)
        copied = AudioPlan(codec="ac3", copy=True, stream_index=1)
        plan = dataclasses.replace(
            with_sound(prepared, copied, DTS_MA),
            titles=(
                dataclasses.replace(prepared.plan.titles[0], audio=(copied, DTS_MA)),
                dataclasses.replace(prepared.plan.titles[1], audio=(copied,)),
            ),
        )
        seen = reports(levelled(plan), prepared)
        assert fake_loudness.calls == []
        assert [m for m, _ in seen[: len(self.HEAD)]] == [m for m, _ in self.HEAD]
        assert [f for _, f in seen[: len(self.HEAD)]] == [f for _, f in self.HEAD]

    def test_the_measures_come_first_each_in_its_part_of_the_share(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        seen = reports(levelled(prepared.plan), prepared)
        lead = measure_share(0.8, 2400.0, 2400.0)
        assert lead == pytest.approx(0.0380952, abs=1e-6)  # 0.8 * 120 / (2400 + 120)
        assert seen[0] == ("Analyse des sources", 0.0)
        measures = seen[1:7]
        assert [m for m, _ in measures] == [
            "Mesure du volume sonore du film 1/2 : Film",
            "Mesure du volume sonore du film 1/2 : Film",
            "Mesure du volume sonore du film 1/2 : Film",
            "Mesure du volume sonore du film 2/2 : Bonus",
            "Mesure du volume sonore du film 2/2 : Bonus",
            "Mesure du volume sonore du film 2/2 : Bonus",
        ]
        # 1800 s then 600 s: the film's three quarters of the share, then the bonus's quarter
        assert [f for _, f in measures] == pytest.approx(
            [0.0, lead * 0.375, lead * 0.75, lead * 0.75, lead * 0.875, lead]
        )

    def test_the_encodings_share_what_is_left_of_their_own_share(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        seen = reports(levelled(prepared.plan), prepared)
        lead = measure_share(0.8, 2400.0, 2400.0)
        encoding = [f for m, f in seen if m.startswith("Encodage")]
        # 30 then 10 minutes over what lies between the measure and 80 %
        film_end = lead + (0.8 - lead) * 0.75
        assert encoding == pytest.approx(
            [lead, (lead + film_end) / 2, film_end, film_end, (film_end + 0.8) / 2, 0.8]
        )
        assert seen[-1] == ("Dossier BDMV terminé", 1.0)
        writing = [f for m, f in seen if m.startswith("Écriture du disque")]
        assert writing == [0.8]
        fractions = [f for _, f in seen]
        assert fractions == sorted(fractions)

    def with_pgs(self, fake_kit: SimpleNamespace, prepared: Prepared) -> DiscPlan:
        """``prepared`` whose film keeps a PGS subtitle track of its source."""
        fake_kit.media[FILM] = media(Path(FILM), pgs=(5,))
        film, bonus = prepared.plan.titles
        pgs = SubtitlePlan(source=SubtitleSource.PGS, language="eng", stream_index=5)
        film = dataclasses.replace(film, subtitles=(pgs,), default_subtitle=1)
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    def test_the_pgs_of_a_source_are_prepared_after_the_measure_not_before_it(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        """The preparation of a subtitle track of the source reported 0 %: the bar went back from
        the end of the measure (the command line prints it as it is)."""
        seen = reports(levelled(self.with_pgs(fake_kit, prepared)), prepared)
        (prepare,) = [f for m, f in seen if m.startswith("Préparation des sous-titres PGS")]
        assert prepare == pytest.approx(measure_share(0.8, 2400.0, 2400.0))
        fractions = [f for _, f in seen]
        assert fractions == sorted(fractions)

    def test_without_the_setting_the_pgs_are_prepared_at_the_start_of_the_bar(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        seen = reports(self.with_pgs(fake_kit, prepared), prepared)
        (prepare,) = [f for m, f in seen if m.startswith("Préparation des sous-titres PGS")]
        assert prepare == 0.0
        assert [f for _, f in seen] == sorted(f for _, f in seen)

    def test_a_music_is_measured_after_the_movies_and_has_its_own_message(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        music = prepared.out.parent / "media" / "theme.flac"
        music.write_bytes(b"x")
        fake_kit.media["theme.flac"] = media(music, seconds=95.0, audio=(0,), video=None)
        menu, other = prepared.plan.menus
        plan = dataclasses.replace(
            prepared.plan, menus=(dataclasses.replace(menu, music=music), other)
        )
        seen = reports(levelled(plan), prepared)
        messages = list(dict.fromkeys(m for m, _ in seen))
        assert messages[:4] == [
            "Analyse des sources",
            "Mesure du volume sonore du film 1/2 : Film",
            "Mesure du volume sonore du film 2/2 : Bonus",
            "Mesure du volume sonore de la musique du menu « Menu principal »",
        ]
        assert calls(fake_loudness)[-1] == ("theme.flac", None, 2, 95.0)

    @pytest.mark.parametrize(
        ("share", "cost", "seconds", "expected"),
        [
            (0.8, 2400.0, 2400.0, 0.8 * 120.0 / 2520.0),
            (0.8, 100.0, 0.0, 0.0),
            (0.8, 0.0, 0.0, 0.0),
            (0.8, 0.0, 10.0, 0.8),  # nothing to encode: the measure is all there is
            (0.5, 600.0, 3600.0, 0.5 * 180.0 / 780.0),
        ],
    )
    def test_the_share_follows_the_estimated_cost(
        self, share: float, cost: float, seconds: float, expected: float
    ) -> None:
        assert measure_share(share, cost, seconds) == pytest.approx(expected)

    def test_the_share_is_all_the_larger_when_the_video_is_only_copied(self) -> None:
        encoded = measure_share(0.8, 3600.0, 3600.0)
        copied = measure_share(0.8, 360.0, 3600.0)  # the same hour, its video copied
        assert 0.03 < encoded < 0.05 and 0.2 < copied < 0.6
        assert MEASURE_COST == 0.05

    def test_the_share_never_takes_the_whole_of_the_bar(self) -> None:
        assert measure_share(0.8, 1.0, 1e9) < 0.8
