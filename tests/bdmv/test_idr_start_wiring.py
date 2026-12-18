"""A forced copy of a video whose first picture is an I picture that is not an IDR picture (a film
cut in an open GOP, issue #33): the writer makes that picture an IDR picture
(``bdmv/idr_start.py``) after the clip is made and before the correction of the arrival times,
examines the clip again and goes on as for any copy. With the simulated kit, and a module that is
stood in for by a recorder: what the writer asks of it, in which order, what it does with the
clips, the notes, the refusals and the bar. (The real ffmpeg, x264 and module are in
``tests/integration/test_video_copy_idr_start.py``.)
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import (
    _ENCODE_SHARE,
    BdmvkitWriter,
    _ClipsBar,
    _plan_idr_start,
)
from bdstyler.bdmv.idr_start import IdrStartRefused, IdrStartResult
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import VideoCopyError, scan_video
from bdstyler.tasks import BackendError, OperationCancelled

from .copy_support import GOP
from .open_gop_support import REPEATED_NOTE, forced, kinds, stream, with_chapters, write
from .writer_support import FakeDisc, Prepared, work_dirs

#: The pictures of a film cut in an open GOP: the first is an I picture that is not an IDR picture,
#: with the parameter sets in front of it, then the first pictures of open GOPs as a decoder can
#: start there, a second apart; and the same once the first picture is an IDR picture.
CUT = ("O" + GOP[1:]) * 4
MADE = "D" + GOP[1:] + ("O" + GOP[1:]) * 3
#: …and as x264 writes them into a Matroska or MP4 file: no parameter sets, which are in the header
#: of the file, in front of any picture (a film that is cut before its first IDR picture has none).
CUT_BARE = ("R" + GOP[1:]) * 4
CUT_REPEATED = CUT
REFUSAL = "image 3 : trou dans la numérotation des images"
DONE = IdrStartResult(dropped=2, renumbered=48, until=2.0, seconds=0.25)
NOTE = (
    "« Film » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en est "
    "devenue une, sans ré-encodage (2 images retirées, numéros des images refaits jusqu'à la "
    "prochaine image IDR, à 2.0 s) ; pas essayé sur une platine."
)
NOTE_WHOLE = (
    "« Film » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en est "
    "devenue une, sans ré-encodage (1 image retirée, numéros des images refaits sur toute la "
    "vidéo, qui n'a pas d'autre image IDR) ; pas essayé sur une platine."
)
NOT_IDR = "ne commence pas par une image IDR"
SECOND_FOR_THE_FIRST_PICTURE = (
    "« Film » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres (SPS, PPS) "
    "répétés à ses images clés, pour que sa première image puisse devenir une image IDR ; pas "
    "essayé sur une platine."
)
SECOND_FOR_BOTH = (
    "« Film » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres (SPS, PPS) "
    "répétés à ses images clés, pour que ses chapitres aient chacun la leur et que sa première "
    "image puisse devenir une image IDR ; pas essayé sur une platine."
)


class FakeIdr:
    """Stands in for the module (the probe and the work), as the writer imports them: records what
    it is asked, and "converts" the clip the way the simulated kit makes one, by putting the video
    ``converted`` behind the packets of the template.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch, fake_kit: SimpleNamespace) -> None:
        self.events: list[str] = []
        self.calls: list[dict[str, Any]] = []
        self.probed: list[Path] = []
        #: What the quick look says (a function of the clip, if it changes with it).
        self.refusal: IdrStartRefused | Callable[[], IdrStartRefused | None] | None = None
        self.error: BaseException | None = None  # what the work raises, if it does
        #: The video that the work leaves in the clip: the one it is given, or, one for each work.
        self.converted: bytes | list[bytes] = b""
        self.result = DONE
        self.seen: list[bytes] = []  # the clip, as the work found it
        self._kit = fake_kit
        monkeypatch.setattr(bdmvkit_writer, "first_picture_refusal", self.probe)
        monkeypatch.setattr(bdmvkit_writer, "make_first_picture_idr", self.make)
        ats = bdmvkit_writer.rewrite_ats

        def rewrite_ats(clip: Path, **kwargs: Any) -> Any:
            self.events.append("ats")
            return ats(clip, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "rewrite_ats", rewrite_ats)

    def probe(self, clip: Path) -> IdrStartRefused | None:
        self.events.append("probe")
        self.probed.append(clip)
        return self.refusal() if callable(self.refusal) else self.refusal

    def make(
        self,
        clip: Path,
        *,
        ffmpeg: str | None,
        progress: Callable[[float], None] | None = None,
        check: Callable[[], None] | None = None,
    ) -> IdrStartResult:
        self.events.append("make")
        self.calls.append({"clip": clip, "ffmpeg": ffmpeg, "progress": progress, "check": check})
        self.seen.append(clip.read_bytes())
        if progress is not None:
            progress(0.5)
        if check is not None:
            check()
        if self.error is not None:
            raise self.error
        if progress is not None:
            progress(1.0)
        video = self.converted if isinstance(self.converted, bytes) else self.converted.pop(0)
        clip.write_bytes(self._kit.template_bytes + video)
        return self.result


@pytest.fixture
def idr(
    monkeypatch: pytest.MonkeyPatch,
    fake_kit: SimpleNamespace,
    copying: DiscPlan,
    avc: SimpleNamespace,
    tmp_path: Path,
) -> FakeIdr:
    """The writer with a film cut in an open GOP to copy: its first picture lacks nothing."""
    fake_kit.template_bytes = FakeDisc.template.read_bytes()
    fake_kit.copied_video = stream(avc, tmp_path, CUT)
    fake = FakeIdr(monkeypatch, fake_kit)
    fake.converted = stream(avc, tmp_path, MADE)
    return fake


def write_scan_clip(fake_kit: SimpleNamespace, folder: Path) -> Path:
    """The clip that the copy of the simulated kit makes, to look at its examination."""
    clip = folder / "scan.m2ts"
    clip.write_bytes(fake_kit.copied_video)
    return clip


def chapters_of_the_disc() -> list[float]:
    return list(FakeDisc.instances[0].titles[0]["chapters"])


def disc_clip(prepared: Prepared) -> Path:
    return prepared.out / "BDMV" / "STREAM" / "00001.m2ts"


class TestAForcedCopyOfAFilmCutInAnOpenGop:
    def test_the_first_picture_is_made_an_idr_picture_with_the_tools_of_the_writer(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        write(forced(copying), prepared)
        (call,) = idr.calls
        assert call["clip"].name == "title01.m2ts"
        assert call["ffmpeg"] == "/fake/ffmpeg"  # always: without it nothing is checked
        assert callable(call["progress"]) and callable(call["check"])
        assert kinds(fake_kit) == ["copy", "x264"]  # nothing is made again for it

    def test_it_is_made_before_the_arrival_times_are_corrected_and_after_the_copy(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        write(forced(copying), prepared)
        assert idr.events[:3] == ["probe", "make", "ats"]
        assert set(idr.events[2:]) == {"ats"}  # once for each clip of the disc, the film first
        assert idr.seen[0].endswith(fake_kit.copied_video)  # on the clip that the copy made

    def test_the_chapters_and_the_clip_are_those_of_the_new_clip(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        write(forced(copying), prepared)
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert scan_video(disc_clip(prepared)).starts_with_idr  # the clip that went onto the disc

    def test_the_chapters_are_aligned_on_the_examination_made_after_the_work(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The key picture that the second chapter lands on is an I picture that is not an IDR
        picture in the clip as ffmpeg made it, and an IDR picture in the new clip: what the
        chapters are counted by (the notes) is the clip that stays.
        """
        fake_kit.copied_video = stream(avc, tmp_path, CUT)  # 2.002 s: an open GOP
        idr.converted = stream(avc, tmp_path, "D" + GOP[1:] + ("O" + GOP[1:]) + "D" + GOP[1:])
        result = write(forced(copying), prepared)
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert not any("GOP ouvert" in warning for warning in result.warnings)

    def test_the_user_is_told_what_was_done(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        result = write(forced(copying), prepared)
        assert result.warnings[0] == NOTE

    def test_it_says_when_the_whole_video_was_numbered_again(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        idr.result = IdrStartResult(dropped=1, renumbered=96, until=None, seconds=0.5)
        assert write(forced(copying), prepared).warnings[0] == NOTE_WHOLE

    def test_nothing_is_said_when_the_video_starts_on_an_idr_picture_and_the_module_is_not_asked(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = idr.converted  # starts on an IDR picture
        result = write(forced(copying), prepared)
        assert set(idr.events) == {"ats"} and idr.calls == []
        assert not any("commençait par une image I" in warning for warning in result.warnings)

    def test_a_copy_that_is_not_forced_never_calls_the_work(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        """It is refused as it always was, after a look to say whether forcing would keep it."""
        result = write(copying, prepared)
        assert idr.calls == [] and idr.probed
        assert kinds(fake_kit) == ["copy", "x264", "x264"]  # the video is encoded after all
        (refused, hint) = result.warnings
        assert NOT_IDR in refused and "ré-encodée" in refused
        assert "cochez « Forcer la copie (à vos risques) »" in hint  # and nothing was converted

    def test_a_copy_that_is_not_forced_is_told_that_forcing_it_would_not_keep_it(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        idr.refusal = IdrStartRefused(REFUSAL)
        (refused,) = write(copying, prepared).warnings  # no hint
        assert idr.calls == []
        assert "Forcer la copie" not in refused
        assert (
            f"ne commence pas par une image IDR, et sa première image ne peut pas en devenir une "
            f": {REFUSAL}"
        ) in refused

    def test_a_copy_that_would_stay_refused_by_the_checks_is_forceable_all_the_same(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """What a forced copy skips is skipped: only the first picture is made, nothing more."""
        fake_kit.copied_video = stream(avc, tmp_path, CUT, slices=1)  # a check that is skipped
        idr.converted = stream(avc, tmp_path, MADE, slices=1)
        result = write(forced(copying), prepared)
        assert result.warnings[0] == NOTE
        assert "96 images en moins de 4 tranches" in result.warnings[-1]
        assert idr.events[:3] == ["probe", "make", "ats"]


class TestWhatTheModuleRefuses:
    def test_a_refusal_of_the_work_stops_the_compilation_with_its_reason_and_removes_the_clip(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        idr.error = IdrStartRefused(REFUSAL)
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        assert str(stopped.value).startswith(
            "« Film » : la copie forcée de la vidéo est impossible (ne commence pas par une "
            f"image IDR, et sa première image ne peut pas en devenir une : {REFUSAL}). "
            "Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit ré-encodée"
        )
        assert idr.events == ["probe", "make"] and kinds(fake_kit) == ["copy"]
        assert work_dirs(prepared.out) == []  # and no encoding after the copy

    def test_the_clip_is_deleted_where_the_work_folder_is_kept(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        tmp_path: Path,
    ) -> None:
        idr.error = IdrStartRefused(REFUSAL)
        mine = tmp_path / "mon-travail"
        with pytest.raises(BackendError):
            write(forced(copying), prepared, options=WriteOptions(work_dir=mine))
        assert list(mine.iterdir()) == []

    def test_a_refusal_of_the_quick_look_stops_it_the_same_way_and_the_work_is_not_asked(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        idr.refusal = IdrStartRefused("la première image n'est pas entièrement codée en I")
        with pytest.raises(
            BackendError, match="ne peut pas en devenir une : la première image n'est"
        ):
            write(forced(copying), prepared)
        assert idr.calls == [] and work_dirs(prepared.out) == []

    def test_a_clip_that_has_no_i_picture_to_start_from_says_nothing_else_than_that(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        """The reason of the module is the one that is said, not 'does not start on an IDR picture'
        alone (that was all a forced copy told before issue #33).
        """
        idr.refusal = IdrStartRefused(
            "vidéo signalée entrelacée (trames, MBAFF ou images entières)"
        )
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        assert "MBAFF" in str(stopped.value)

    def test_a_copy_without_a_picture_is_told_so_and_nothing_else(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        """There is no first picture to make an IDR picture of: the clip is not looked at for it,
        and the refusal does not say that the picture 'cannot become one' on top of it (1.4.4:
        "aucune image vidéo lisible" alone).
        """
        fake_kit.copied_video = b""  # a clip with no picture at all
        idr.refusal = IdrStartRefused("aucune image vidéo")  # what the look would say of it
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        assert str(stopped.value).startswith(
            "« Film » : la copie forcée de la vidéo est impossible (aucune image vidéo lisible). "
        )
        assert NOT_IDR not in str(stopped.value)
        assert idr.probed == [] and idr.calls == [] and kinds(fake_kit) == ["copy"]
        assert work_dirs(prepared.out) == []

    def test_a_copy_without_a_picture_that_is_not_forced_is_encoded_with_that_reason_only(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        fake_kit.copied_video = b""
        result = write(copying, prepared)
        (refused,) = result.warnings  # no advice either: forcing would not keep it
        assert "(aucune image vidéo lisible)" in refused and "ré-encodée" in refused
        assert NOT_IDR not in refused
        assert idr.probed == [] and idr.calls == []

    def test_the_disk_failing_is_no_refusal_and_leaves_the_clip_as_it_was(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        tmp_path: Path,
    ) -> None:
        idr.error = PermissionError("le fichier est utilisé par un autre processus")
        mine = tmp_path / "mon-travail"
        with pytest.raises(PermissionError):
            write(forced(copying), prepared, options=WriteOptions(work_dir=mine))
        (clip,) = mine.iterdir()  # as the module leaves it: not the writer's to take away
        assert clip.name == "title01.m2ts" and clip.read_bytes() == idr.seen[0]
        assert not list(mine.glob("*.idr"))
        assert idr.events == ["probe", "make"]

    def test_the_disk_failing_in_the_quick_look_is_no_refusal_either(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
    ) -> None:
        def probe(clip: Path) -> IdrStartRefused | None:
            raise OSError("disque")

        monkeypatch.setattr(bdmvkit_writer, "first_picture_refusal", probe)
        with pytest.raises(OSError, match="disque"):
            write(forced(copying), prepared)
        assert idr.calls == []

    def test_a_cancellation_during_the_work_goes_on_and_removes_the_clip(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        tmp_path: Path,
    ) -> None:
        mine = tmp_path / "mon-travail"
        stop = {"asked": False}

        def cancel() -> bool:
            return stop["asked"]

        def progress(text: str, fraction: float) -> None:
            stop["asked"] = stop["asked"] or text.startswith("Début de la vidéo du film")

        with pytest.raises(OperationCancelled):
            write(
                forced(copying),
                prepared,
                options=WriteOptions(work_dir=mine),
                progress=progress,
                cancel=cancel,
            )
        assert idr.events == ["probe", "make"]  # the check that the writer gave stopped it
        assert list(mine.iterdir()) == []  # a canceled copy leaves no clip

    def test_the_check_that_the_module_is_given_is_the_one_of_the_task(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        asked: list[int] = []

        def cancel() -> bool:
            asked.append(1)
            return False

        write(forced(copying), prepared, cancel=cancel)
        before = len(asked)
        (call,) = idr.calls
        call["check"]()
        assert len(asked) == before + 1  # the cancel of the task, not a function that does nothing


def test_a_clip_that_cannot_be_read_after_the_work_is_a_refusal_and_goes_away(
    monkeypatch: pytest.MonkeyPatch,
    fake_kit: SimpleNamespace,
    prepared: Prepared,
    copying: DiscPlan,
    idr: FakeIdr,
    tmp_path: Path,
) -> None:
    """The module never leaves such a clip; if it did, the copy is refused with what the
    examination says, and the clip is not kept.
    """
    real = bdmvkit_writer.scan_video

    def scan(clip: Path, **kwargs: Any) -> Any:
        if idr.calls:  # after the work
            raise VideoCopyError("le flux vidéo n'est pas lisible")
        return real(clip, **kwargs)

    monkeypatch.setattr(bdmvkit_writer, "scan_video", scan)
    mine = tmp_path / "mon-travail"
    with pytest.raises(BackendError) as stopped:
        write(forced(copying), prepared, options=WriteOptions(work_dir=mine))
    assert "ne peut pas en devenir une : le flux vidéo n'est pas lisible" in str(stopped.value)
    assert len(idr.calls) == 1 and kinds(fake_kit) == ["copy"]
    assert list(mine.iterdir()) == []


def without_the_access_flag(video: bytes) -> bytes:
    """``video`` (packets of the video stream) with the random access flag of its first picture
    taken out of the adaptation field of the packet that starts it.
    """
    data = bytearray(video)
    for base in range(0, len(data), 192):
        packet = data[base + 4 : base + 192]
        if (packet[1] & 0x1F) << 8 | packet[2] == 0x1011 and packet[1] & 0x40 and packet[3] & 0x20:
            data[base + 9] &= 0xBF  # ``random_access_indicator``: 0x40 of the flags
            return bytes(data)
    raise AssertionError("no packet that starts a picture")


class TestAFirstPictureThatIsAnIdrPictureButNotARandomAccessPoint:
    """The first picture is an IDR picture, but the first transport packet does not say that a
    player may start there (``VideoScan.starts_with_idr`` is false for that alone): the copy is
    refused, forced or not, and the reason is not 'its first picture cannot become an IDR picture
    because it is one already'.
    """

    CLAUSE = (
        "sa première image est une image IDR, mais le premier paquet de transport ne dit pas "
        "qu'un lecteur peut y commencer (l'indicateur d'accès aléatoire manque)"
    )
    CONTRADICTION = "ne peut pas en devenir une"

    @pytest.fixture
    def flagless(
        self, fake_kit: SimpleNamespace, idr: FakeIdr, avc: SimpleNamespace, tmp_path: Path
    ) -> FakeIdr:
        """The copy that ffmpeg makes starts on an IDR picture whose packet says nothing, which
        is what the module finds (its refusal says that the picture is an IDR picture already).
        """
        fake_kit.copied_video = without_the_access_flag(stream(avc, tmp_path, MADE))
        fake_kit.repeated_video = None  # nothing to gain from a second copy
        clip = tmp_path / "flagless.m2ts"
        clip.write_bytes(fake_kit.copied_video)
        scan = scan_video(clip)
        assert scan.pictures and not scan.starts_with_idr  # the case that is meant
        idr.refusal = IdrStartRefused("la première image est déjà une image IDR", already_idr=True)
        return idr

    def test_a_forced_copy_is_refused_and_told_the_truth(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, flagless: FakeIdr
    ) -> None:
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        message = str(stopped.value)
        assert f"({self.CLAUSE})" in message
        assert self.CONTRADICTION not in message and "est déjà une image IDR" not in message
        assert flagless.calls == [] and kinds(fake_kit) == ["copy"]  # not converted, not encoded
        assert work_dirs(prepared.out) == []  # the clip is deleted

    def test_the_work_folder_that_the_user_keeps_is_left_empty(
        self, prepared: Prepared, copying: DiscPlan, flagless: FakeIdr, tmp_path: Path
    ) -> None:
        mine = tmp_path / "mon-travail"
        with pytest.raises(BackendError):
            write(forced(copying), prepared, options=WriteOptions(work_dir=mine))
        assert list(mine.iterdir()) == []

    def test_a_copy_that_is_not_forced_is_encoded_and_the_box_is_no_help(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, flagless: FakeIdr
    ) -> None:
        result = write(copying, prepared)
        (refused,) = result.warnings  # no advice to tick the box: forcing would not keep it
        assert f"({self.CLAUSE})" in refused and "ré-encodée" in refused
        assert self.CONTRADICTION not in refused and "Forcer la copie" not in refused
        assert kinds(fake_kit) == ["copy", "x264", "x264"]

    def test_the_other_refusals_of_the_module_keep_their_words(
        self, prepared: Prepared, copying: DiscPlan, flagless: FakeIdr
    ) -> None:
        flagless.refusal = IdrStartRefused(REFUSAL)
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        assert f"ne peut pas en devenir une : {REFUSAL})" in str(stopped.value)
        assert self.CLAUSE not in str(stopped.value)


class TestTheLookThatTellsWhetherForcingWouldKeepTheCopy:
    """A copy that is not forced is encoded as it always was: the look at its first picture is an
    advice and must not stop a compilation that never needed it."""

    def test_a_look_that_fails_is_no_reason_to_stop_a_copy_that_is_not_forced(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
    ) -> None:
        def probe(clip: Path) -> IdrStartRefused | None:
            raise RuntimeError("something nobody foresaw")

        monkeypatch.setattr(bdmvkit_writer, "first_picture_refusal", probe)
        result = write(copying, prepared)
        assert kinds(fake_kit) == ["copy", "x264", "x264"]  # the video is encoded, as it was
        assert idr.calls == []
        (refused,) = result.warnings  # and nothing is said of what forcing would do
        assert NOT_IDR in refused and "ré-encodée" in refused

    def test_the_advice_counts_the_chapters_of_the_clip_that_forcing_would_make(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """A picture is shown before the I picture that opens the film (0.08 s ahead of it): the
        second chapter, 0.3 s from the start, has a key picture of its own as the clip is, and
        shares the first with the first chapter once the leading pictures are left out. Forcing
        the copy would be refused for that: it is not advised, and the reason is told.
        """
        fake_kit.copied_video = stream(avc, tmp_path, CUT, offsets={0: 3600 + 3754})
        plan = with_chapters(copying, 0.0, 0.3)
        with pytest.raises(BackendError, match="tomberaient sur la même image clé"):
            write(forced(plan), prepared)  # what forcing does
        assert idr.calls == []  # (refused for that before the clip is converted)
        result = write(plan, prepared)  # what the advice has to agree with
        assert not any("cochez" in warning for warning in result.warnings)
        (refused,) = result.warnings
        assert NOT_IDR in refused and "tomberaient sur la même image clé" in refused

    def test_a_look_that_fails_stops_a_forced_copy_as_the_error_that_it_is(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
    ) -> None:
        def probe(clip: Path) -> IdrStartRefused | None:
            raise RuntimeError("something nobody foresaw")

        monkeypatch.setattr(bdmvkit_writer, "first_picture_refusal", probe)
        with pytest.raises(RuntimeError, match="nobody foresaw"):
            write(forced(copying), prepared)
        assert idr.calls == []

    def test_the_disk_failing_in_the_look_stops_a_copy_that_is_not_forced_too(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
    ) -> None:
        def probe(clip: Path) -> IdrStartRefused | None:
            raise OSError("disque")

        monkeypatch.setattr(bdmvkit_writer, "first_picture_refusal", probe)
        with pytest.raises(OSError, match="disque"):
            write(copying, prepared)


class TestChaptersThatWouldMeetAreRefusedBeforeTheConversion:
    """Two chapters that would fall on the same key picture refuse a forced copy whatever the
    conversion of its first picture does: the clip is not converted (the conversion rewrites the
    whole stretch that is numbered again, which is the whole film where it has no other IDR
    picture), and the refusal says what it would have said of the converted clip.
    """

    MEETING = "les chapitres à 00:00:00.000 et à 00:00:00.300 tomberaient sur la même image clé"

    def refused(self, prepared: Prepared, plan: DiscPlan) -> str:
        with pytest.raises(BackendError) as stopped:
            write(forced(plan), prepared)
        return str(stopped.value)

    def test_the_clip_is_not_converted_and_nothing_is_left(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        message = self.refused(prepared, with_chapters(copying, 0.0, 0.3))
        assert self.MEETING in message
        assert idr.calls == [] and idr.events == ["probe"]  # a look at the head, no more
        assert kinds(fake_kit) == ["copy"]  # no second copy, no encoding
        assert work_dirs(prepared.out) == []

    def test_the_work_folder_that_the_user_keeps_is_left_empty(
        self, prepared: Prepared, copying: DiscPlan, idr: FakeIdr, tmp_path: Path
    ) -> None:
        mine = tmp_path / "mon-travail"
        with pytest.raises(BackendError):
            write(
                forced(with_chapters(copying, 0.0, 0.3)),
                prepared,
                options=WriteOptions(work_dir=mine),
            )
        assert list(mine.iterdir()) == []

    def test_the_words_are_those_of_the_refusal_that_the_conversion_would_have_ended_with(
        self,
        monkeypatch: pytest.MonkeyPatch,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
    ) -> None:
        plan = with_chapters(copying, 0.0, 0.3)
        early = self.refused(prepared, plan)
        assert idr.calls == []
        monkeypatch.setattr(BdmvkitWriter, "_refuse_before_conversion", lambda *a, **k: None)
        late = self.refused(prepared, plan)
        assert idr.calls  # the conversion was made, this time
        assert early == late
        assert early.endswith(
            "Éloignez les chapitres cités l'un de l'autre (d'au moins l'écart entre deux "
            "images clés de la vidéo) ou supprimez-en un."
        )

    def test_the_counts_are_those_of_the_clip_that_the_conversion_would_make(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The first picture of the film is an I picture with no recovery point message and no
        parameter sets in front of it: it is no place for a chapter as it is, and it is one (and no
        longer one of the I pictures that lack a message) once it is the IDR picture that starts
        the clip.
        """
        fake_kit.copied_video = stream(avc, tmp_path, "I" + GOP[1:] + ("O" + GOP[1:]) * 3)
        scan = scan_video(write_scan_clip(fake_kit, tmp_path))
        assert len(scan.chapter_entries) == 3 and scan.entries_without_recovery == 1
        message = self.refused(prepared, with_chapters(copying, 0.0, 0.3))
        assert idr.calls == []
        assert message.startswith(
            f"« Film » : la copie forcée de la vidéo est impossible ({self.MEETING} ; "
            "la vidéo a 4 images clés où un chapitre puisse aller, avec au plus 1.001 s d'écart "
            "entre deux voisines). "
        )
        assert "n'a pas de message SEI" not in message and "n'ont pas de message SEI" not in message

    def test_the_chapters_of_a_copy_that_goes_through_are_not_touched(
        self, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        result = write(forced(with_chapters(copying, 0.0, 1.0, 2.1)), prepared)
        assert chapters_of_the_disc() == [0.0, 1.001, 2.002]
        assert result.warnings[0] == NOTE and len(idr.calls) == 1

    def test_a_copy_that_is_not_forced_is_not_looked_at_differently(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        result = write(with_chapters(copying, 0.0, 0.3), prepared)
        assert idr.calls == [] and kinds(fake_kit) == ["copy", "x264", "x264"]
        (refused,) = result.warnings
        assert self.MEETING in refused and "ré-encodée" in refused


class TestTheSecondCopyThatWritesTheParameterSets:
    """A video that comes from a Matroska or an MP4 file has its parameter sets in the header of
    the file: the first picture of a film cut before its first IDR picture has none in front of it,
    which the module needs. The copy made again with the sets written ahead of the key pictures
    (issue #31) gives them, and the clip that stays is the one that is converted.
    """

    def bare(
        self, fake_kit: SimpleNamespace, idr: FakeIdr, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        fake_kit.copied_video = stream(avc, tmp_path, CUT_BARE)
        fake_kit.repeated_video = stream(avc, tmp_path, CUT_REPEATED)
        lacking = IdrStartRefused(
            "la première image n'est pas précédée de ses jeux de paramètres", parameters=True
        )
        # the clip of the second copy has the sets: nothing is in the way any more
        idr.refusal = lambda: lacking if kinds(fake_kit) == ["copy"] else None

    def test_the_clip_is_copied_again_first_and_the_second_clip_is_the_one_converted(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        result = write(forced(copying), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        (call,) = idr.calls
        assert idr.seen[0].endswith(fake_kit.repeated_video)  # not the first clip
        assert idr.events[:4] == ["probe", "probe", "make", "ats"]
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert result.warnings[0] == NOTE
        assert any("copiée une seconde fois" in warning for warning in result.warnings)
        assert call["ffmpeg"] == "/fake/ffmpeg"
        assert scan_video(disc_clip(prepared)).starts_with_idr

    def test_the_note_of_the_second_copy_says_that_it_was_made_for_the_first_picture(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """No two chapters share a key picture here: the chapters are not the reason."""
        self.bare(fake_kit, idr, avc, tmp_path)
        (note,) = [w for w in write(forced(copying), prepared).warnings if "seconde fois" in w]
        assert note == SECOND_FOR_THE_FIRST_PICTURE
        assert "chapitres" not in note

    def test_it_says_both_when_the_chapters_needed_the_sets_too(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The key picture that the film starts on has none, and the one of 1 s is the only one
        that has them: chapters at 2 and 3 s would land on it together."""
        fake_kit.copied_video = stream(
            avc, tmp_path, "R" + GOP[1:] + "O" + GOP[1:] + "R" + GOP[1:] + "R" + GOP[1:]
        )
        fake_kit.repeated_video = stream(avc, tmp_path, CUT)
        lacking = IdrStartRefused(
            "la première image n'est pas précédée de ses jeux de paramètres", parameters=True
        )
        idr.refusal = lambda: lacking if kinds(fake_kit) == ["copy"] else None
        result = write(forced(with_chapters(copying, 0.0, 2.0, 3.0)), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        (note,) = [w for w in result.warnings if "seconde fois" in w]
        assert note == SECOND_FOR_BOTH

    def test_without_a_second_copy_that_gives_them_the_copy_is_refused_with_both_reasons(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        fake_kit.repeated_video = fake_kit.copied_video  # the filters did nothing
        with pytest.raises(BackendError) as stopped:
            write(forced(copying), prepared)
        message = str(stopped.value)
        assert "ne peut pas en devenir une : la première image n'est pas précédée de ses jeux" in (
            message
        )
        assert "ces jeux de paramètres n'ont pas pu y être répétés : 4 images I n'ont" in message
        assert idr.calls == [] and kinds(fake_kit) == ["copy", "repeat"]
        assert work_dirs(prepared.out) == []

    def test_a_copy_that_is_not_forced_is_forceable_when_the_second_copy_gives_the_sets(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The advice to tick the box is true only if forcing would keep the copy: it does."""
        self.bare(fake_kit, idr, avc, tmp_path)
        result = write(copying, prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        assert idr.calls == []
        assert "cochez « Forcer la copie (à vos risques) »" in result.warnings[-1]

    def test_a_copy_that_is_not_forced_is_not_forceable_when_nothing_gives_them(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        fake_kit.repeated_video = fake_kit.copied_video
        result = write(copying, prepared)
        assert not any("cochez" in warning for warning in result.warnings)

    def test_two_chapters_that_need_the_sets_after_the_conversion_have_the_second_copy_converted(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The first picture has its sets; the other key pictures of the clip do not, and two
        chapters would meet: the copy is made again, and what is converted last is what stays.
        """
        first = ("O" + GOP[1:]) + ("R" + GOP[1:]) * 3
        fake_kit.copied_video = stream(avc, tmp_path, first)
        fake_kit.repeated_video = stream(avc, tmp_path, CUT)
        idr.converted = [
            stream(avc, tmp_path, "D" + GOP[1:] + ("R" + GOP[1:]) * 3),
            stream(avc, tmp_path, MADE),
        ]
        result = write(forced(copying), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        assert len(idr.calls) == 2 and idr.seen[1].endswith(fake_kit.repeated_video)
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert result.warnings.count(NOTE) == 1  # said once, of the clip that stays
        assert REPEATED_NOTE in result.warnings  # the chapters are the reason of this one
        assert scan_video(disc_clip(prepared)).starts_with_idr

    def test_the_chapters_are_aligned_on_the_examination_of_the_second_clip_once_converted(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        first = ("O" + GOP[1:]) + ("R" + GOP[1:]) * 3
        fake_kit.copied_video = stream(avc, tmp_path, first)
        fake_kit.repeated_video = stream(avc, tmp_path, CUT)
        idr.converted = [
            stream(avc, tmp_path, "D" + GOP[1:] + ("R" + GOP[1:]) * 3),
            stream(avc, tmp_path, "D" + GOP[1:] + ("O" + GOP[1:]) + "D" + GOP[1:] + "O" + GOP[1:]),
        ]
        result = write(forced(copying), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"] and len(idr.calls) == 2
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert not any("GOP ouvert" in warning for warning in result.warnings)


class TestChaptersThatWouldMeetOnTheSecondCopyAreRefusedBeforeItIsConverted:
    """A film whose key pictures lack the parameter sets (x264 into a Matroska or MP4 file) is
    copied a second time with the sets written, which may part two chapters that meet. The look
    that refuses before the conversion (``_refuse_before_conversion``) steps aside for the first
    copy, and looks at the second one: when the chapters still meet, the clip is not converted,
    which would rewrite the whole film for a refusal; when they are parted, all is as it was.
    """

    MEETING = "les chapitres à 00:00:00.000 et à 00:00:00.300 tomberaient sur la même image clé"
    LACKING = "la première image n'est pas précédée de ses jeux de paramètres"

    def bare(
        self, fake_kit: SimpleNamespace, idr: FakeIdr, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The film as x264 writes it into a Matroska file (the sets are in the header only), and
        the second copy that has them ahead of every key picture."""
        fake_kit.copied_video = stream(avc, tmp_path, CUT_BARE)
        fake_kit.repeated_video = stream(avc, tmp_path, CUT_REPEATED)
        lacking = IdrStartRefused(self.LACKING, parameters=True)
        idr.refusal = lambda: lacking if "repeat" not in kinds(fake_kit) else None

    def refused(self, prepared: Prepared, plan: DiscPlan) -> str:
        with pytest.raises(BackendError) as stopped:
            write(forced(plan), prepared)
        return str(stopped.value)

    def test_the_second_clip_is_not_converted_and_nothing_is_left(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        message = self.refused(prepared, with_chapters(copying, 0.0, 0.3))
        assert self.MEETING in message
        assert idr.calls == [] and idr.events == ["probe", "probe"]  # the looks, no conversion
        assert kinds(fake_kit) == ["copy", "repeat"]  # the second copy is made, no encoding
        assert work_dirs(prepared.out) == []

    def test_the_work_folder_that_the_user_keeps_is_left_empty(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        mine = tmp_path / "mon-travail"
        with pytest.raises(BackendError):
            write(
                forced(with_chapters(copying, 0.0, 0.3)),
                prepared,
                options=WriteOptions(work_dir=mine),
            )
        assert list(mine.iterdir()) == []

    def test_the_words_are_those_of_the_refusal_that_the_conversion_would_have_ended_with(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        plan = with_chapters(copying, 0.0, 0.3)
        early = self.refused(prepared, plan)
        assert idr.calls == []
        monkeypatch.setattr(BdmvkitWriter, "_refuse_before_conversion", lambda *a, **k: None)
        fake_kit.encodes.clear()
        idr.events.clear()
        late = self.refused(prepared, plan)
        assert len(idr.calls) == 1 and idr.seen[0].endswith(fake_kit.repeated_video)  # converted
        assert kinds(fake_kit) == ["copy", "repeat"]
        assert early == late

    def test_the_counts_are_those_of_the_clip_that_the_conversion_would_make(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        message = self.refused(prepared, with_chapters(copying, 0.0, 0.3))
        assert message.startswith(
            f"« Film » : la copie forcée de la vidéo est impossible ({self.MEETING} ; "
            "la vidéo a 4 images clés où un chapitre puisse aller, avec au plus 1.001 s d'écart "
            "entre deux voisines). "
        )
        assert "jeux de paramètres" not in message  # the sets are there, in the second copy

    def test_a_second_copy_that_parts_the_chapters_is_converted_and_kept_as_it_was(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The chapters at 0 and 0.3 s meet on the first key picture of the clip as ffmpeg made it
        (the others lack the sets: none is a place for a chapter), not once the sets are there."""
        self.bare(fake_kit, idr, avc, tmp_path)
        result = write(forced(with_chapters(copying, 0.0, 2.1)), prepared)
        assert kinds(fake_kit) == ["copy", "repeat", "x264"]
        (call,) = idr.calls
        assert idr.seen[0].endswith(fake_kit.repeated_video) and call["ffmpeg"] == "/fake/ffmpeg"
        assert chapters_of_the_disc() == [0.0, 2.002]
        assert SECOND_FOR_THE_FIRST_PICTURE in result.warnings
        assert scan_video(disc_clip(prepared)).starts_with_idr

    def test_a_second_copy_that_still_lacks_the_sets_is_looked_at_the_usual_way(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The look steps aside, as it does for the first copy, whatever the chapters: the clip
        that would be refused is one that the writer never keeps (``repeat_problem``), but the
        look does not rely on that."""
        fake_kit.copied_video = stream(avc, tmp_path, CUT_BARE)
        bare = write_scan_clip(fake_kit, tmp_path)
        scan = scan_video(bare)
        assert scan.entries_without_parameters and not scan.starts_with_idr
        plan = forced(with_chapters(copying, 0.0, 0.3))
        job = SimpleNamespace(title=plan.titles[0])
        look = BdmvkitWriter._refuse_before_conversion(bare, plan, job, scan, 0)  # type: ignore[arg-type]
        assert look is None and bare.exists()

    def test_a_second_clip_whose_first_picture_is_refused_is_left_to_the_usual_way(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Whatever the module finds in the way of the first picture of the second clip, the
        refusal is the one that the conversion's own gives, with its reason, not the one for the
        chapters alone."""
        self.bare(fake_kit, idr, avc, tmp_path)
        idr.refusal = IdrStartRefused(self.LACKING, parameters=True)  # the second one too
        message = self.refused(prepared, with_chapters(copying, 0.0, 0.3))
        assert idr.calls == [] and kinds(fake_kit) == ["copy", "repeat"]
        assert f"ne peut pas en devenir une : {self.LACKING}" in message
        assert self.MEETING in message

    def test_a_copy_that_is_not_forced_is_not_touched(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        result = write(with_chapters(copying, 0.0, 0.3), prepared)
        assert idr.calls == [] and kinds(fake_kit) == ["copy", "repeat", "x264", "x264"]
        (refused,) = result.warnings
        assert self.MEETING in refused and "ré-encodée" in refused

    def test_the_bar_goes_on_to_the_second_pass_and_never_back(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        idr: FakeIdr,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        self.bare(fake_kit, idr, avc, tmp_path)
        seen: list[tuple[str, float]] = []
        with pytest.raises(BackendError):
            write(
                forced(with_chapters(copying, 0.0, 0.3)),
                prepared,
                progress=lambda text, fraction: seen.append((text, fraction)),
            )
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions)
        texts = [text for text, _ in seen]
        assert any("jeux de paramètres répétés" in text for text in texts)  # the second pass
        assert not any(text.startswith("Début de la vidéo") for text in texts)  # no conversion


class TestTheBar:
    def test_the_work_has_a_part_of_the_bar_that_never_goes_back(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
    ) -> None:
        seen: list[tuple[str, float]] = []
        write(
            forced(copying), prepared, progress=lambda text, fraction: seen.append((text, fraction))
        )
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        texts = [text for text, _ in seen]
        start = next(n for n, text in enumerate(texts) if text.startswith("Début de la vidéo"))
        assert any(text.startswith("Copie de la vidéo") for text in texts[:start])
        worked = [fraction for text, fraction in seen if text.startswith("Début de la vidéo")]
        before = fractions[start - 1]
        encoding = min(f for text, f in seen if text.startswith("Encodage"))
        # the work has a part of its own, after the copy, before the encoding of the bonus that
        # the plan of the bar held, and the bar was never taken back for it
        assert before <= min(worked) <= max(worked) <= encoding
        assert max(worked) > min(worked)

    def test_the_work_takes_its_own_cost_of_the_bar_from_where_the_bar_is(self) -> None:
        bar = _ClipsBar(0.0, 600.4)  # the copy of 4 s, and 600 s to encode
        bar.copied(4.0)
        before = bar.position
        start, end = _plan_idr_start(bar, [], 4.0)
        assert start == before < end == bar.position <= bar.end
        # nothing is left to make after it: it ends where the clips end
        assert end == pytest.approx(bar.end)

    def test_the_work_does_not_take_the_bar_back_and_leaves_the_rest_to_what_is_planned(
        self,
    ) -> None:
        bar = _ClipsBar(0.1, 100.0)
        bar.copied(10.0)  # 1 of the cost of 100
        position = bar.position
        start, end = _plan_idr_start(bar, [], 10.0)
        assert start == position and position < end <= bar.end <= 0.8

    def test_what_is_spent_moves_the_bar_in_proportion_of_the_cost(self) -> None:
        bar = _ClipsBar(0.0, 10.0)
        assert bar.spend(5.0) == pytest.approx(bar.position)
        assert bar.position == pytest.approx(_ENCODE_SHARE / 2)


def test_a_title_that_the_plan_does_not_copy_is_left_alone(
    fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
) -> None:
    """The work is the forced copy's: a title that is encoded has nothing to convert."""
    film, bonus = copying.titles
    plan = dataclasses.replace(
        copying, titles=(dataclasses.replace(film, copy_video=False, chapters=(0.0,)), bonus)
    )
    write(plan, prepared)
    assert kinds(fake_kit) == ["x264", "x264"] and set(idr.events) == {"ats"}


def test_the_chapters_are_those_of_the_user_where_the_clip_is_made_to_start_on_an_idr_picture(
    fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, idr: FakeIdr
) -> None:
    write(forced(with_chapters(copying, 0.0, 1.0, 2.1)), prepared)
    assert chapters_of_the_disc() == [0.0, 1.001, 2.002]
