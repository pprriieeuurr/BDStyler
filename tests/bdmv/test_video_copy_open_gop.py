"""A video copied as it is whose key pictures are not all IDR pictures (an open GOP, as x264 writes
one with ``open-gop``), with the simulated kit: the chapters go on the key pictures that a decoder
can start from, and a clip whose I pictures lack the parameter sets is made a second time with
them repeated (``bdmvkit_writer._REPEAT_HEADERS``) when two chapters need it.

The real ffmpeg is in ``tests/integration/test_video_copy_open_gop.py``; here, what the writer
asks of it, in which order, and what it does with the clips and the bar. (What a forced copy makes
of all that: ``test_video_copy_open_gop_forced.py``.)
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import _REPEAT_HEADERS
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.models import VideoQuality
from bdstyler.tasks import OperationCancelled

from .copy_support import GOP
from .open_gop_support import (
    BARE,
    MOVED,
    OPEN,
    REPEATED,
    REPEATED_NOTE,
    commands,
    kinds,
    stream,
    with_chapters,
    write,
)
from .writer_support import FakeDisc, Prepared, copied_video, media, option, work_dirs


class TestACopyThatNeedsItsParameterSetsRepeated:
    """x264 into a Matroska or MP4 file puts the SPS and the PPS with the IDR pictures only: the
    I pictures that open the other GOPs have none, and a decoder cannot start there."""

    def test_the_copy_is_made_a_second_time_and_the_chapters_go_where_they_could_not(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        result = write(copying, prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        film, _ = FakeDisc.instances[0].titles
        assert Path(film["clip"]).name == "title01.m2ts"
        assert film["chapters"] == [0.0, 2.002]  # the open GOP of the third second
        assert result.warnings == (MOVED, OPEN, REPEATED_NOTE)

    def test_the_second_copy_is_the_first_command_and_the_filters_that_repeat_the_sets(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        write(copying, prepared)
        first, second, _ = commands(fake_kit)
        assert "-bsf:v" not in first and option(second, "-bsf:v") == _REPEAT_HEADERS
        assert option(second, "-c:v") == "copy"
        at = second.index("-bsf:v")
        assert second[at : at + 2] == ["-bsf:v", _REPEAT_HEADERS]
        assert second[:at] + second[at + 2 :] == first  # nothing else is asked for
        assert Path(second[-1]).name == "title01.m2ts" == Path(first[-1]).name  # the same clip

    def test_the_filters_are_the_ones_that_were_tried(self) -> None:
        """h264_mp4toannexb puts the sets before the IDR pictures, after any SEI message that
        stands ahead of their slices, and an access unit delimiter in front of every picture; the
        delimiters and the sets (types 9, 7 and 8) are taken out so that dump_extra, which puts
        the sets of the stream in front of what it is given, writes them once, and not before a
        delimiter nor a second time before an SEI message. ``|`` separates the types: a comma
        would end the list of filters."""
        assert _REPEAT_HEADERS == (
            "h264_mp4toannexb,filter_units=remove_types=7|8|9,dump_extra=freq=keyframe"
        )

    def test_the_clip_that_goes_onto_the_disc_is_the_second(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        write(copying, prepared)
        scan = scan_video(prepared.out / "BDMV" / "STREAM" / "00001.m2ts")
        assert scan.entries_without_parameters == 0
        assert len(scan.chapter_entries) == 4  # a place for a chapter every second

    def test_the_rate_of_the_clip_is_the_one_of_the_clip_that_stays(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """What the other movies are fitted to: the room of the video as it is on the disc."""
        fitted: list[Sequence[int | None] | None] = []  # the rates of the copies of each fit
        real = bdmvkit_writer._fit_rates

        def spy(
            plan: DiscPlan, durations: Sequence[float], copies: Sequence[int | None] | None = None
        ) -> tuple[int, ...] | None:
            fitted.append(copies)
            return real(plan, durations, copies)

        monkeypatch.setattr(bdmvkit_writer, "_fit_rates", spy)
        plan = dataclasses.replace(copying, video_quality=VideoQuality.FIT)
        write(plan, prepared)
        clip = prepared.out / "BDMV" / "STREAM" / "00001.m2ts"
        measured = round(scan_video(clip).video_bytes * 8 / 4.0)
        bare = round(scan_video(_the_first_copy(fake_kit, prepared)).video_bytes * 8 / 4.0)
        assert bare < measured  # the sets take room
        assert fitted[-1] == [measured, None]
        expected = real(plan, [4.0, 600.0], [measured, None])
        assert expected is not None
        assert option(commands(fake_kit)[-1], "-b:v") == str(expected[1])

    def test_a_copy_that_does_not_need_it_is_made_once(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The sets are in the clip already (``repeat-headers``, a stream from a transport file):
        its chapters go on its key pictures, and there is nothing to say of any sets."""
        fake_kit.copied_video = copied_video(avc, tmp_path, open_gop=True, repeat_headers=True)
        result = write(copying, prepared)
        assert kinds(fake_kit) == ["copy", "x264"]
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.002]
        assert result.warnings == (MOVED, OPEN)

    def test_a_copy_whose_chapters_do_not_meet_is_made_once_whatever_it_lacks(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        """Two chapters on one picture are what asks for the sets: without that, a copy that lacks
        them is a copy all the same."""
        result = write(with_chapters(copying, 0.0), prepared)
        assert kinds(fake_kit) == ["copy", "x264"]
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0]
        assert result.warnings == ()

    def test_a_copy_whose_chapters_can_go_on_idr_pictures_is_made_once(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """An IDR picture a second and a half in, the open GOPs between it and the start lack the
        sets: the chapters are far enough apart not to need them."""
        fake_kit.copied_video = stream(avc, tmp_path, GOP + "R" + GOP[1:] + GOP + "R" + GOP[1:])
        result = write(copying, prepared)  # chapters 0 and 2.1: the IDR pictures at 0 and 2.002
        assert kinds(fake_kit) == ["copy", "x264"]
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.002]
        assert result.warnings == (MOVED,)  # no open GOP in it

    def test_a_copy_of_a_closed_gop_is_never_made_again(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path)  # an IDR picture each second
        result = write(copying, prepared)
        assert kinds(fake_kit) == ["copy", "x264"]
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.002]
        assert result.warnings == (MOVED,)

    def test_the_chapters_that_go_on_open_gop_pictures_are_counted(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, open_gop=True, repeat_headers=True)
        result = write(with_chapters(copying, 0.0, 1.0, 2.0, 3.0), prepared)
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 1.001, 2.002, 3.003]
        assert result.warnings[1:] == (
            "« Film » : 3 chapitres sont sur des images I qui ne sont pas des images IDR (GOP "
            "ouvert) ; pas essayé sur une platine.",
        )

    def test_a_chapter_goes_where_the_stream_can_be_started_from_and_nowhere_else(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The key pictures a second apart, the one at 2.002 s without the sets: 2.1 s, nearest to
        it, goes to the picture at 3.003 s that has them."""
        letters = GOP + "O" + GOP[1:] + "R" + GOP[1:] + "O" + GOP[1:]
        fake_kit.copied_video = stream(avc, tmp_path, letters)
        result = write(with_chapters(copying, 0.0, 2.1), prepared)
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 3.003]
        assert kinds(fake_kit) == ["copy", "x264"]  # the chapters do not meet: no second copy
        assert result.warnings == (
            "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de 0.903 s "
            "au plus, sur ses images clés.",
            OPEN,
        )


def _the_first_copy(fake_kit: SimpleNamespace, prepared: Prepared) -> Path:
    """The video of the first copy, as a clip (``fake_kit.copied_video`` is a whole clip)."""
    path = prepared.out.parent / "the-first-copy.m2ts"
    path.write_bytes(fake_kit.copied_video)
    return path


class TestACopyWhoseSecondCopyIsNotKept:
    """The second copy takes the clip's place only if nothing but the sets changed: otherwise the
    chapters stay refused, with the reason, and the movie is encoded."""

    def test_a_second_copy_that_still_lacks_the_sets_is_not_kept(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeated_video = fake_kit.copied_video  # the filters did nothing
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused == (
            "« Film » : copie de la vidéo refusée après examen (les chapitres à 00:00:00.000 et à "
            "00:00:02.100 tomberaient sur la même image clé ; la vidéo n'a qu'une image clé où un "
            "chapitre puisse aller ; 3 images I qui ne sont pas des images IDR n'ont pas de jeux "
            "de paramètres (SPS, PPS) : un chapitre ne peut pas y aller ; ces jeux de paramètres "
            "n'ont pas pu y être répétés : 3 images I n'ont toujours pas de jeux de paramètres) ; "
            "elle a été ré-encodée."
        )
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.1]  # as it is encoded
        assert work_dirs(prepared.out) == []

    def test_what_is_on_the_disc_then_is_the_encoding_of_the_movie(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeated_video = fake_kit.copied_video
        write(copying, prepared)
        clip = (prepared.out / "BDMV" / "STREAM" / "00001.m2ts").read_bytes()
        assert not clip.endswith(fake_kit.copied_video)  # neither of the copies

    def test_a_second_copy_that_is_not_the_same_film_is_not_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED[:-24])  # a second short
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : elle n'a pas les mêmes images "
            "(96 images avant, 72 après)) ; elle a été ré-encodée."
        )

    def test_a_second_copy_that_loses_its_delimiters_is_not_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, aud=False)
        (refused,) = write(copying, prepared).warnings
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : des images n'ont plus leur "
            "délimiteur d'unité d'accès en tête) ; elle a été ré-encodée."
        )

    def test_a_second_copy_that_is_not_the_same_otherwise_is_not_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The slices of its pictures, for the example: the pictures are the same and carry the
        sets, but the film is not the one that was examined."""
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=2)
        (refused,) = write(copying, prepared).warnings
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : elle diffère de la première "
            "par autre chose que les jeux de paramètres) ; elle a été ré-encodée."
        )

    def test_a_second_copy_that_writes_the_parameter_sets_twice_is_not_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Two filters that each put the sets ahead of a picture that has an SEI message in front
        of its slices: every key picture would carry them twice, and the clip would be one that
        no encoder writes."""
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, twice=True)
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : 4 images portent un jeu de "
            "paramètres écrit deux fois) ; elle a été ré-encodée."
        )

    def test_a_second_copy_that_loses_a_parameter_set_of_the_first_is_not_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The sets that the filters write are those that the stream announces (a transport
        stream: as ffmpeg read them at its start): one that the first copy had and the stream did
        not announce would be gone, and the pictures that name it could not be decoded."""
        other = avc.Sps(level_idc=40).nal()
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, sps=other)
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : 1 jeu de paramètres de la "
            "première copie n'est plus dans la seconde) ; elle a été ré-encodée."
        )

    def test_a_second_copy_that_ffmpeg_cannot_make_is_not_kept(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeat_error = "ffmpeg s'est arrêté en erreur (code 1) : filtre inconnu"
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : ffmpeg n'a pas pu refaire la "
            "copie : ffmpeg s'est arrêté en erreur (code 1) : filtre inconnu) ; elle a été "
            "ré-encodée."
        )

    def test_a_second_copy_that_is_no_bdav_stream_is_not_kept(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeated_video = b"\x47" * 100  # not a multiple of 192 bytes
        (refused,) = write(copying, prepared).warnings
        assert "ces jeux de paramètres n'ont pas pu y être répétés : " in refused
        assert "taille qui n'est pas un multiple de 192" in refused

    def test_a_film_whose_sequence_parameters_change_is_not_made_again(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The sets that are repeated are the first of the stream: they would be wrong after."""
        other = b"\x00\x00\x00\x01" + avc.Sps(level_idc=40).nal()
        fake_kit.copied_video = stream(avc, tmp_path, BARE, extra={60: other})
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "x264", "x264"]
        assert refused.endswith(
            "ces jeux de paramètres n'ont pas pu y être répétés : les paramètres de séquence "
            "changent en cours de film) ; elle a été ré-encodée."
        )

    def test_a_copy_that_something_else_refuses_is_not_made_again(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The disc declares its video: a stream of another size cannot go onto it, sets or not
        (what is refused whatever the box says is not worth a second pass)."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, sps=avc.Sps(width_mbs=80).nal())
        (refused,) = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "x264", "x264"]
        assert "image de 1280×1080" in refused
        assert "ces jeux de paramètres n'ont pas pu" not in refused  # it was not tried

    def test_a_copy_refused_for_what_forcing_would_keep_is_made_a_second_time_all_the_same(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The slices keep the copy from the disc: to say so, and not to say that the chapters are
        what stops it, is worth a second pass."""
        fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=1)
        refused, *_ = write(copying, prepared).warnings
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert refused == (
            "« Film » : copie de la vidéo refusée après examen (96 images en moins de 4 "
            "tranches) ; elle a été ré-encodée."
        )


class TestWhatIsToldWhenChaptersCannotGoAnywhere:
    """A copy whose chapters meet says how many places it has for them, and why the pictures that
    are none are none."""

    @staticmethod
    def refused(
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        plan: DiscPlan,
        video: bytes,
        repeated: bytes | None = None,
    ) -> str:
        fake_kit.copied_video = video
        fake_kit.repeated_video = repeated
        (refused,) = write(plan, prepared).warnings
        assert refused.startswith("« Film » : copie de la vidéo refusée après examen (")
        assert refused.endswith(") ; elle a été ré-encodée.")
        return str(refused)

    def test_a_video_with_one_key_picture_says_so(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        refused = self.refused(fake_kit, prepared, copying, stream(avc, tmp_path, "D" + "P" * 95))
        assert (
            "les chapitres à 00:00:00.000 et à 00:00:02.100 tomberaient sur la même image clé ; "
            "la vidéo n'a qu'une image clé où un chapitre puisse aller" in refused
        )

    def test_a_video_with_several_says_how_many_and_how_far_apart(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        plan = with_chapters(copying, 0.0, 1.9, 2.1)
        refused = self.refused(fake_kit, prepared, plan, copied_video(avc, tmp_path))
        assert refused == (
            "« Film » : copie de la vidéo refusée après examen (les chapitres à 00:00:01.900 et à "
            "00:00:02.100 tomberaient sur la même image clé ; la vidéo a 4 images clés où un "
            "chapitre puisse aller, avec au plus 1.001 s d'écart entre deux voisines) ; elle a "
            "été ré-encodée."
        )

    def test_the_distance_is_the_largest_one(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """IDR pictures at 0, 1.001 and 3.003 s: the gaps are 1.001 s and 2.002 s."""
        letters = GOP * 2 + "P" * 24 + GOP
        plan = with_chapters(copying, 0.0, 1.0, 1.1)
        refused = self.refused(fake_kit, prepared, plan, stream(avc, tmp_path, letters))
        assert (
            "les chapitres à 00:00:01.000 et à 00:00:01.100 tomberaient sur la même image clé ; "
            "la vidéo a 3 images clés où un chapitre puisse aller, avec au plus 2.002 s d'écart "
            "entre deux voisines" in refused
        )

    def test_the_places_that_are_counted_are_those_of_open_gops_too(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """An IDR picture and three I pictures that open a GOP, a second (1.001 s) apart: four
        places for a chapter, not one."""
        plan = with_chapters(copying, 0.0, 1.9, 2.1)
        refused = self.refused(fake_kit, prepared, plan, stream(avc, tmp_path, REPEATED))
        assert refused == (
            "« Film » : copie de la vidéo refusée après examen (les chapitres à 00:00:01.900 et à "
            "00:00:02.100 tomberaient sur la même image clé ; la vidéo a 4 images clés où un "
            "chapitre puisse aller, avec au plus 1.001 s d'écart entre deux voisines) ; elle a "
            "été ré-encodée."
        )

    @pytest.mark.parametrize(
        ("letters", "told"),
        [
            (
                GOP + "I" + GOP[1:] * 3,
                "1 image I qui n'est pas une image IDR n'a pas de message SEI de point de reprise "
                ": un chapitre ne peut pas y aller",
            ),
            (
                GOP + "I" + GOP[1:] + "H" + GOP[1:] + "I" + GOP[1:],
                "3 images I qui ne sont pas des images IDR n'ont pas de message SEI de point de "
                "reprise : un chapitre ne peut pas y aller",
            ),
        ],
        ids=["one", "several"],
    )
    def test_i_pictures_that_say_nothing_of_a_recovery_point_are_told(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        letters: str,
        told: str,
    ) -> None:
        refused = self.refused(fake_kit, prepared, copying, stream(avc, tmp_path, letters))
        assert told in refused
        assert kinds(fake_kit) == ["copy", "x264", "x264"]  # the sets are not what they lack

    def test_an_i_picture_without_the_sets_that_could_not_be_given_them_is_told(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        bare = stream(avc, tmp_path, GOP + "R" + GOP[1:] + GOP[1:] * 2)
        refused = self.refused(fake_kit, prepared, copying, bare, repeated=bare)
        assert (
            "la vidéo n'a qu'une image clé où un chapitre puisse aller ; 1 image I qui n'est pas "
            "une image IDR n'a pas de jeux de paramètres (SPS, PPS) : un chapitre ne peut pas y "
            "aller ; ces jeux de paramètres n'ont pas pu y être répétés : 1 image I n'a toujours "
            "pas de jeux de paramètres" in refused
        )

    def test_i_pictures_that_lack_the_sets_and_the_message_are_told_for_both(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        letters = GOP + "R" + GOP[1:] + "I" + GOP[1:] + GOP[1:]
        refused = self.refused(fake_kit, prepared, copying, stream(avc, tmp_path, letters))
        assert "1 image I qui n'est pas une image IDR n'a pas de message SEI" in refused
        assert "1 image I qui n'est pas une image IDR n'a pas de jeux de paramètres" in refused

    def test_p_pictures_that_are_random_access_points_are_no_places_either(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """What an intra refresh makes of the first picture of each wave: key pictures that no
        decoder can start from, whatever they say."""
        letters = GOP + "Q" + GOP[1:] + "Q" + GOP[1:] + "Q" + GOP[1:]
        refused = self.refused(fake_kit, prepared, copying, stream(avc, tmp_path, letters))
        assert "la vidéo n'a qu'une image clé où un chapitre puisse aller" in refused
        assert "3 images clés ne sont pas des images I" in refused  # as it was said
        assert kinds(fake_kit) == ["copy", "x264", "x264"]  # no sets to give them


class TestTheBarOfASecondCopy:
    """The second pass is work that the plan of the bar did not hold: it plans again from where it
    is, never goes back, and ends at 1."""

    @staticmethod
    def reports(message: str, seen: list[tuple[str, float]]) -> list[float]:
        return [fraction for text, fraction in seen if text == message]

    def test_the_second_pass_takes_the_part_of_a_copy_more(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        seen: list[tuple[str, float]] = []
        write(copying, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        # the copy of 4 s costs 0.4 and the encoding of the other movie 600, of the 80 % of the bar
        first = 0.8 * 0.4 / 600.4
        copy = self.reports("Copie de la vidéo du film 1/2 : Film", seen)
        assert copy == pytest.approx([0.0, first / 4, first / 2])
        # What is left of the bar is shared again between the second pass (0.4), the encoding
        # (600) and what comes after the clips, at the cost it had (a quarter of 600.4).
        scale = (1 - first) * 600.4 / (600.4 + 600.4 / 4)
        second = first + scale * 0.4 / 600.4
        again = "Copie de la vidéo du film 1/2 : Film, jeux de paramètres répétés aux images clés"
        middle = (first + second) / 2
        assert self.reports(again, seen) == pytest.approx([first, (first + middle) / 2, middle])
        end = first + scale
        assert end > bdmvkit_writer._ENCODE_SHARE  # the clips end later than they were planned to
        encoding = self.reports("Encodage du film 2/2 : Bonus", seen)
        assert encoding == pytest.approx([second, (second + end) / 2, end])
        writing = self.reports("Écriture du disque : listes de lecture, menus, index…", seen)
        assert writing == pytest.approx([end])  # what comes after begins where the clips end

    def test_the_messages_come_in_the_order_of_the_work(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        seen: list[str] = []
        write(copying, prepared, progress=lambda text, _: seen.append(text))
        messages = list(dict.fromkeys(seen))
        order = [
            "Copie de la vidéo du film 1/2 : Film",
            "Examen de la vidéo copiée : title01.m2ts",
            "Copie de la vidéo du film 1/2 : Film, jeux de paramètres répétés aux images clés",
            "Encodage du film 2/2 : Bonus",
        ]
        assert [messages.index(text) for text in order] == sorted(
            messages.index(text) for text in order
        )

    def test_a_copy_that_is_made_once_has_the_bar_it_always_had(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path)
        seen: list[tuple[str, float]] = []
        write(copying, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        share = 0.8 * 0.4 / 600.4
        assert max(f for t, f in seen if t.startswith(("Copie", "Examen"))) == pytest.approx(share)
        writing = self.reports("Écriture du disque : listes de lecture, menus, index…", seen)
        assert writing == [bdmvkit_writer._ENCODE_SHARE]  # exactly, as the folder always began

    def test_a_second_copy_that_is_not_kept_is_on_the_bar_as_well(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.repeated_video = fake_kit.copied_video
        seen: list[tuple[str, float]] = []
        write(copying, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        encodings = [text for text in dict.fromkeys(t for t, _ in seen) if "Encodage" in text]
        assert encodings == ["Encodage du film 1/2 : Film", "Encodage du film 2/2 : Bonus"]

    def test_a_copy_that_the_checks_refuse_has_its_encoding_in_the_plan_of_its_second_pass(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Both movies are copied (the copies take all of the clips' part of the bar) and refused
        for the slices, which a forced copy skips: the second copy is made all the same, to say
        whether forcing would keep the copy, and the movie is encoded after it. The bar plans that
        encoding from the second pass on, which has the part of a copy of it and not what the
        copies had left."""
        film, bonus = copying.titles
        bonus = dataclasses.replace(bonus, copy_video=True, chapters=film.chapters)
        both = dataclasses.replace(copying, titles=(film, bonus))
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=4.0)
        fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
        fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=1)
        seen: list[tuple[str, float]] = []
        write(both, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        assert kinds(fake_kit) == ["copy", "repeat", "copy", "repeat", "x264", "x264"]
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        # two copies of 4 s cost 0.8: the first takes half of the 0.8 of the clips
        first = 0.4
        # then 0.4 + 0.4 (the copies) and the 4 of the encoding of the first movie share what is
        # left, with what comes after the clips: a quarter of the 0.8
        work = 0.4 + 0.4 + 4.0
        scale = (1 - first) * work / (work + 0.8 / 4)
        second = first + scale * 0.4 / work
        again = "Copie de la vidéo du film 1/2 : Film, jeux de paramètres répétés aux images clés"
        middle = (first + second) / 2
        assert self.reports(again, seen) == pytest.approx([first, (first + middle) / 2, middle])
        # and the encoding of that movie has most of what is left of the clips' part
        encoding = self.reports("Encodage du film 1/2 : Film", seen)
        assert encoding[0] > second and encoding[-1] - encoding[0] > 0.2  # 0.146 if not planned

    @pytest.mark.parametrize("refused_anyway", [False, True], ids=["kept", "encoded-after"])
    def test_cancel_during_the_second_copy_removes_its_clip(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        refused_anyway: bool,
    ) -> None:
        if refused_anyway:  # the slices refuse the copy: the title is encoded after the pass
            fake_kit.copied_video = stream(avc, tmp_path, BARE, slices=1)
            fake_kit.repeated_video = stream(avc, tmp_path, REPEATED, slices=1)
        mine = tmp_path / "mon-travail"
        stop = {"asked": False}

        def progress(text: str, fraction: float) -> None:
            stop["asked"] = stop["asked"] or ("jeux de paramètres répétés" in text and fraction > 0)

        with pytest.raises(OperationCancelled):
            write(
                copying,
                prepared,
                options=WriteOptions(work_dir=mine),
                progress=progress,
                cancel=lambda: stop["asked"],
            )
        assert kinds(fake_kit) == ["copy", "repeat"] and not (mine / "title01.m2ts").exists()
