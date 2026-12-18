"""A forced copy (``Title.copy_unchecked``, since 1.4.0) of a video whose key pictures are not all
IDR pictures, and the hint that tells where to force a copy, with the simulated kit: the second
copy with the parameter sets repeated is made for it as for any, and what stops the compilation
says how many places the chapters have. (The rest is in ``test_video_copy_open_gop.py``.)
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.tasks import BackendError

from .copy_support import GOP
from .open_gop_support import (
    BARE,
    MOVED,
    OPEN,
    REPEATED,
    REPEATED_NOTE,
    forced,
    kinds,
    stream,
    with_chapters,
    write,
)
from .writer_support import FakeDisc, Prepared, copied_video, work_dirs


class TestAForcedCopy:
    def test_it_is_made_a_second_time_too(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """What the box lets through (too few slices) is not what keeps the sets from the copy."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=1)
        result = write(forced(copying), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.002]
        assert result.warnings == (
            MOVED,
            OPEN,
            REPEATED_NOTE,
            "« Film » : copie forcée de la vidéo, malgré ce que l'examen d'une copie lui "
            "reproche (96 images en moins de 4 tranches).",
        )

    def test_it_is_made_once_when_it_has_the_sets(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, open_gop=True, repeat_headers=True)
        result = write(forced(copying), prepared)
        assert kinds(fake_kit) == ["copy", "x264"]
        assert result.warnings == (MOVED, OPEN)

    def test_it_is_not_made_again_when_the_disc_cannot_take_it_anyway(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The disc declares its video: a stream that is not what it declares cannot go onto it."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, sps=avc.Sps(width_mbs=80).nal())
        with pytest.raises(BackendError, match=r"image de 1280×1080") as refused:
            write(forced(copying), prepared)
        assert "la copie forcée de la vidéo est impossible" in str(refused.value)
        assert kinds(fake_kit) == ["copy"]

    def test_it_stops_the_compilation_when_the_second_copy_is_not_kept(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeated_video = fake_kit.copied_video  # the filters did nothing
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        message = str(stopped.value)
        assert message.startswith(
            "« Film » : la copie forcée de la vidéo est impossible (les chapitres à 00:00:00.000 "
            "et à 00:00:02.100 tomberaient sur la même image clé ; la vidéo n'a qu'une image clé "
            "où un chapitre puisse aller ; 3 images I qui ne sont pas des images IDR n'ont pas "
            "de jeux de paramètres (SPS, PPS) : un chapitre ne peut pas y aller ; ces jeux de "
            "paramètres n'ont pas pu y être répétés : 3 images I n'ont toujours pas de jeux de "
            "paramètres). Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit "
            "ré-encodée, ou corrigez ce qui l'en empêche."
        )
        assert message.endswith(
            "Éloignez les chapitres cités l'un de l'autre (d'au moins l'écart entre deux images "
            "clés de la vidéo) ou supprimez-en un."
        )
        assert kinds(fake_kit) == ["copy", "repeat"]  # and no encoding after them
        assert work_dirs(prepared.out) == []

    def test_it_says_how_far_apart_the_chapters_must_be(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = stream(avc, tmp_path, GOP * 2 + "P" * 24 + GOP)
        plan = forced(with_chapters(copying, 0.0, 1.0, 1.1))
        with pytest.raises(BackendError) as stopped:
            write(plan, prepared)
        assert (
            "la vidéo a 3 images clés où un chapitre puisse aller, avec au plus 2.002 s d'écart "
            "entre deux voisines" in str(stopped.value)
        )


class TestTheHintToForceACopy:
    """The refusal of a copy that forcing would keep says where the box is — after the second
    copy, which may lift what stood in the way of the chapters."""

    def test_a_copy_that_is_refused_for_something_else_once_it_has_the_sets_says_how_to_keep_it(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Two copies made, and refused for the slices: forcing would keep it, the chapters are no
        reason any more."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=1)
        refused, advice = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused == (
            "« Film » : copie de la vidéo refusée après examen (96 images en moins de 4 "
            "tranches) ; elle a été ré-encodée."
        )
        assert advice == (
            "« Film » : pour garder la copie malgré tout, cochez « Forcer la copie (à vos "
            "risques) » dans le panneau du titre."
        )

    def test_a_copy_whose_second_copy_is_not_kept_does_not_say_it(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Forcing it would stop the compilation, not keep the copy: no advice to tick the box."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
        fake_kit.repeated_video = fake_kit.copied_video
        (refused,) = write(copying, prepared).warnings
        assert "Forcer la copie" not in refused and "ces jeux de paramètres" in refused

    def test_a_copy_whose_chapters_meet_for_want_of_places_does_not_say_it_either(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path)  # an IDR picture each second
        (refused,) = write(with_chapters(copying, 0.0, 1.9, 2.1), prepared).warnings
        assert "tomberaient sur la même image clé" in refused and "Forcer la copie" not in refused
