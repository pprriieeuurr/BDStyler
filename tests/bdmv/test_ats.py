"""Réécriture des ATS : calcul, flux, erreurs, annulation, idempotence."""

from __future__ import annotations

import itertools
import struct
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv import ats
from bdstyler.bdmv.ats import (
    ATS_MODULO,
    PACKET_SIZE,
    AtsError,
    PcrPoint,
    ats_regressions,
    ats_values,
    rewrite_ats,
    scan_pcr,
)
from bdstyler.tasks import OperationCancelled, TaskContext

BuildClip = Callable[..., Path]


def read_ats(path: Path) -> list[int]:
    data = path.read_bytes()
    return [
        struct.unpack_from(">I", data, offset)[0] & (ATS_MODULO - 1)
        for offset in range(0, len(data), PACKET_SIZE)
    ]


def read_copy_bits(path: Path) -> list[int]:
    data = path.read_bytes()
    return [data[offset] >> 6 for offset in range(0, len(data), PACKET_SIZE)]


class TestComputation:
    def test_values_by_hand(self) -> None:
        # PCR aux paquets 2 (1000) et 6 (1400) : 100 ticks par paquet, de part et d'autre.
        points = [PcrPoint(2, 1000), PcrPoint(6, 1400)]
        assert list(ats_values(points, 10)) == [
            800,
            900,
            1000,
            1100,
            1200,
            1300,
            1400,
            1500,
            1600,
            1700,
        ]

    def test_division_is_floored_and_pcr_packets_are_exact(self) -> None:
        points = [PcrPoint(0, 0), PcrPoint(3, 10), PcrPoint(6, 21)]
        values = list(ats_values(points, 8))
        assert values[0] == 0 and values[3] == 10 and values[6] == 21  # sur chaque PCR : exact
        assert values[1:3] == [3, 6]  # 10/3 et 20/3 arrondis vers le bas
        assert values == sorted(values)

    def test_values_are_masked_to_30_bits(self) -> None:
        points = [PcrPoint(0, ATS_MODULO - 50), PcrPoint(10, ATS_MODULO + 50)]
        values = list(ats_values(points, 10))
        assert all(0 <= value < ATS_MODULO for value in values)
        assert values[0] == ATS_MODULO - 50 and values[5] == 0  # ... puis repart de zéro

    def test_needs_two_increasing_pcr(self) -> None:
        with pytest.raises(AtsError, match="au moins deux PCR"):
            list(ats_values([PcrPoint(0, 5)], 10))
        with pytest.raises(AtsError, match="strictement croissants"):
            list(ats_values([PcrPoint(0, 5), PcrPoint(4, 5)], 10))


class TestScan:
    def test_finds_every_pcr_with_its_value(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=100, first_pcr_packet=3, pcr_every=25, start_pcr=27_000_000)
        total, points = scan_pcr(clip)
        assert total == 100
        assert [p.packet for p in points] == [3, 28, 53, 78]
        assert [p.pcr for p in points] == [27_000_000 + k * 2_252_400 for k in range(4)]

    def test_pcr_extension_is_read(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=30, start_pcr=27_000_123, pcr_every=10)  # extension 123 (mod 300)
        _, points = scan_pcr(clip)
        assert points[0].pcr == 27_000_123

    @pytest.mark.parametrize("size", [0, 191, 193, 3 * PACKET_SIZE + 1])
    def test_rejects_sizes_that_are_not_whole_packets(self, tmp_path: Path, size: int) -> None:
        bad = tmp_path / "bad.m2ts"
        bad.write_bytes(b"\x47" * size)
        with pytest.raises(AtsError, match="pas un flux BDAV"):
            scan_pcr(bad)

    def test_reports_the_packet_where_sync_is_lost(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=40)
        data = bytearray(clip.read_bytes())
        data[10 * PACKET_SIZE + 4] = 0x00
        clip.write_bytes(data)
        with pytest.raises(AtsError, match="paquet 10"):
            scan_pcr(clip)


class TestRewrite:
    def test_fixes_ffmpeg_style_ats(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        assert ats_regressions(clip) > 250  # un « recul » à presque chaque paquet
        report = rewrite_ats(clip)
        assert ats_regressions(clip) == 0
        assert report.packets == 300 and report.pcr_points == 12
        values = read_ats(clip)
        assert (report.first_ats, report.last_ats) == (values[0], values[-1])
        # 25 paquets entre deux PCR distants de 2 252 400 ticks : 90 096 ticks par paquet, partout
        assert {b - a for a, b in pairwise(values)} == {90_096}

    def test_ats_equals_pcr_on_pcr_packets(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        _, points = scan_pcr(clip)
        rewrite_ats(clip)
        values = read_ats(clip)
        assert all(values[p.packet] == p.pcr % ATS_MODULO for p in points)

    def test_ats_wraps_modulo_2_30_without_regression(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300, start_pcr=ATS_MODULO - 3_000_000)  # franchit 2³⁰
        rewrite_ats(clip)
        values = read_ats(clip)
        assert all(0 <= value < ATS_MODULO for value in values)
        assert ats_regressions(clip) == 0
        assert {(b - a) % ATS_MODULO for a, b in pairwise(values)} == {90_096}
        assert any(b < a for a, b in pairwise(values))  # le compteur a bien rebouclé

    def test_keeps_copy_permission_bits(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=120)
        before = read_copy_bits(clip)
        assert set(before) == {0, 1, 2, 3}
        rewrite_ats(clip)
        assert read_copy_bits(clip) == before

    def test_only_the_four_header_bytes_change(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=120)
        before = clip.read_bytes()
        rewrite_ats(clip)
        after = clip.read_bytes()
        assert len(after) == len(before)
        for offset in range(0, len(before), PACKET_SIZE):
            assert (
                after[offset + 4 : offset + PACKET_SIZE]
                == before[offset + 4 : offset + PACKET_SIZE]
            )

    def test_is_idempotent(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        rewrite_ats(clip)
        once = clip.read_bytes()
        rewrite_ats(clip)
        assert clip.read_bytes() == once

    def test_other_destination_leaves_the_source_untouched(
        self, build_m2ts: BuildClip, tmp_path: Path
    ) -> None:
        clip = build_m2ts(packets=300)
        original = clip.read_bytes()
        target = tmp_path / "fixed.m2ts"
        rewrite_ats(clip, target)
        assert clip.read_bytes() == original
        assert ats_regressions(target) == 0

    def test_same_destination_means_in_place(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        rewrite_ats(clip, clip)
        assert ats_regressions(clip) == 0

    def test_chunk_boundaries_do_not_matter(
        self, build_m2ts: BuildClip, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        reference = build_m2ts("reference.m2ts", packets=300)
        rewrite_ats(reference)
        small_chunks = build_m2ts("small.m2ts", packets=300)
        monkeypatch.setattr(ats, "_CHUNK_PACKETS", 7)  # 300 paquets = 43 blocs, dernier incomplet
        rewrite_ats(small_chunks)
        assert small_chunks.read_bytes() == reference.read_bytes()

    def test_refuses_a_clip_with_a_single_pcr(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=60, pcr_every=1000)
        before = clip.read_bytes()
        with pytest.raises(AtsError, match="au moins deux PCR"):
            rewrite_ats(clip)
        assert clip.read_bytes() == before  # rien n'a été écrit

    def test_refuses_pcr_that_do_not_increase(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=100, pcr_step=0)
        with pytest.raises(AtsError, match="strictement croissants"):
            rewrite_ats(clip)


class TestTaskIntegration:
    def test_progress_is_monotonic_and_ends_at_one(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        seen: list[tuple[str, float]] = []
        rewrite_ats(clip, context=TaskContext(progress=lambda m, f: seen.append((m, f))))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == pytest.approx(1.0)
        assert all(clip.name in message for message, _ in seen)

    def test_cancel_before_anything_is_written(self, build_m2ts: BuildClip) -> None:
        clip = build_m2ts(packets=300)
        before = clip.read_bytes()
        with pytest.raises(OperationCancelled):
            rewrite_ats(clip, context=TaskContext(cancel=lambda: True))
        assert clip.read_bytes() == before

    def test_interrupted_rewrite_is_repaired_by_running_again(
        self, build_m2ts: BuildClip, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clean = build_m2ts("clean.m2ts", packets=300)
        rewrite_ats(clean)
        interrupted = build_m2ts("interrupted.m2ts", packets=300)
        monkeypatch.setattr(ats, "_CHUNK_PACKETS", 7)
        calls = itertools.count()
        with pytest.raises(OperationCancelled):  # on coupe en pleine réécriture (2ᵉ passe)
            rewrite_ats(interrupted, context=TaskContext(cancel=lambda: next(calls) >= 60))
        assert interrupted.read_bytes() != clean.read_bytes()  # fichier à moitié réécrit
        rewrite_ats(interrupted)
        assert interrupted.read_bytes() == clean.read_bytes()


def test_regressions_of_a_clean_stream_is_zero(build_m2ts: BuildClip) -> None:
    clip = build_m2ts(packets=100, bad_ats=False)  # ATS tous nuls : aucun recul
    assert ats_regressions(clip) == 0
