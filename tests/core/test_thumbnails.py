"""The pictures of the videos that buttons show, got before the disc is compiled (issue 1, since
2.2.0): which buttons ask for one, what is said before, the batch that gets them, how a stop is
heard, and what is said when one cannot be had.

ffmpeg is a fake camera here (``Camera``): the real one is in ``test_thumbnails_ffmpeg.py``. What
is said of the end of the video, the log line and what the renderer is given are in
``test_thumbnails_report.py``.
"""

from __future__ import annotations

import dataclasses
import re
import threading
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core import frames as frames_module
from bdstyler.core import thumbnails as thumbnails_module
from bdstyler.core.frames import FrameKey, frame_source, snap, unavailable_text
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.core.thumbnails import (
    ThumbnailBatch,
    extract_thumbnails,
    thumbnail_request,
    thumbnail_warnings,
    wanted_thumbnails,
)
from bdstyler.encoders.ffmpeg import FfmpegError, FrameFit, NoFrameError
from bdstyler.encoders.runner import ProcessTimeout
from bdstyler.models import Menu, Project, Rect, Title
from bdstyler.tasks import BackendUnavailableError, OperationCancelled, TaskContext, ToolError

from .thumbnails_support import (
    EXPERIMENTAL,
    EXTRAS,
    PLAY,
    SCENES,
    Camera,
    same_size,
    show,
    twin,
)


# --------------------------------------------------------------------------- #
class TestWhichButtonsAsk:
    def test_a_button_that_shows_an_analysed_video_asks_for_the_picture_of_its_box(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        button = show(sample_project, PLAY, film, 5_000)
        (request,) = wanted_thumbnails(sample_project)
        layout = layout_of(button)
        assert layout is not None and layout.box is not None and layout.size is not None
        source = frame_source(film)
        assert not isinstance(source, frames_module.Unavailable)
        assert (request.menu_id, request.button_id) == (sample_project.menus[0].id, PLAY)
        assert request.name == "Lire le film"
        assert request.key == FrameKey(
            path=source.path,
            stamp=source.stamp,
            stream=source.stream,
            time_ms=snap(source, 5_000),
            width=layout.size[0],
            deinterlace=False,
            height=layout.size[1],
            fit=FrameFit.COVER,
        )
        assert request.requested_ms == 5_000 and not request.past_the_end

    def test_the_instant_is_that_of_a_picture_of_the_video(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        show(sample_project, PLAY, video(), 1_000)
        (request,) = wanted_thumbnails(sample_project)
        assert request.requested_ms == 1_000
        assert request.key.time_ms == 1_001  # 24000/1001 pictures a second: picture 24

    def test_the_buttons_come_menu_after_menu_in_the_order_of_the_buttons(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        second = twin(sample_project)
        show(sample_project, EXTRAS, film, 3_000)
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, SCENES, film, 2_000, menu=second)
        asked = [(r.menu_id, r.button_id) for r in wanted_thumbnails(sample_project)]
        assert asked == [
            (sample_project.menus[0].id, PLAY),
            (sample_project.menus[0].id, EXTRAS),
            (second.id, SCENES),
        ]

    def test_one_menu_asks_for_its_own_buttons_only(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        """What the editor asks, a menu at a time (``menu``): the others are not looked at, so
        no file is read for them.
        """
        film = video()
        second = twin(sample_project)
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, SCENES, film, 2_000, menu=second)
        first = sample_project.menus[0]
        assert [r.button_id for r in wanted_thumbnails(sample_project, first)] == [PLAY]
        assert [r.button_id for r in wanted_thumbnails(sample_project, second)] == [SCENES]
        assert [r.menu_id for r in wanted_thumbnails(sample_project)] == [first.id, second.id]
        stranger = Menu(name="Pas du projet")  # a menu that the project does not have
        assert wanted_thumbnails(sample_project, stranger) == []

    @pytest.mark.parametrize("what", ["hidden", "no_video", "deleted", "slot"])
    def test_a_button_that_cannot_have_a_picture_asks_for_none(
        self, sample_project: Project, video: Callable[..., Title], what: str
    ) -> None:
        film = video()
        button = show(sample_project, PLAY, film)
        match what:
            case "hidden":
                button.visible = False
            case "no_video":
                button.thumbnail_title_id = None
            case "deleted":
                sample_project.titles.remove(film)
            case "slot":
                film.source_path = None
                film.media = None
        assert wanted_thumbnails(sample_project) == []
        assert thumbnail_request(sample_project, sample_project.menus[0], button) is None
        assert thumbnail_warnings(sample_project) == ()  # nothing to say: nothing is burned

    @pytest.mark.parametrize("what", ["not_analysed", "no_video", "missing"])
    def test_a_title_whose_video_is_not_there_asks_for_none_and_says_why(
        self, sample_project: Project, video: Callable[..., Title], what: str
    ) -> None:
        film = video()
        show(sample_project, PLAY, film)
        match what:
            case "not_analysed":
                film.media = None
                reason = frames_module.Unavailable.NOT_ANALYSED
            case "no_video":
                assert film.media is not None
                film.media = dataclasses.replace(film.media, video=None)
                reason = frames_module.Unavailable.NO_VIDEO
            case _:
                assert film.source_path is not None
                film.source_path.unlink()
                reason = frames_module.Unavailable.MISSING
        assert wanted_thumbnails(sample_project) == []
        words = unavailable_text(reason).rstrip(".")
        assert thumbnail_warnings(sample_project) == (
            f"La vignette de « Lire le film » ne peut pas être extraite : {words} ; le signe de "
            "lecture sera gravé à sa place.",
        )

    def test_a_button_too_small_for_a_picture_asks_for_none_and_says_so(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        button = show(sample_project, PLAY, video())
        button.rect = Rect(160, 400, 5, 3)
        layout = layout_of(button)
        assert layout is not None and layout.box is None
        assert wanted_thumbnails(sample_project) == []
        assert thumbnail_warnings(sample_project) == (
            "La vignette de « Lire le film » ne peut pas être extraite : Le bouton est trop "
            "petit pour contenir une image ; le signe de lecture sera gravé à sa place.",
        )

    @pytest.mark.parametrize(
        ("size", "asks"),
        [
            ((1920, 1080), True),  # as large as the menu: in the frame, as large as it can be
            ((1921, 1080), False),
            ((1920, 1081), False),
            ((20_000, 12_000), False),
            ((1_000_000, 1_000_000), False),
        ],
    )
    def test_a_button_larger_than_its_menu_asks_for_none_whatever_it_is_asked_to_show(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        camera: Camera,
        size: tuple[int, int],
        asks: bool,
    ) -> None:
        """A button is refused by the check of the project (``element.outside``) when it does not
        fit in the frame, so a picture of its size, 8 MB and more, is not worth extracting: the
        batch of a hand-edited project costs what a menu is large, never more.
        """
        button = show(sample_project, PLAY, video(), 1_000)
        assert sample_project.menus[0].size == (1920, 1080)
        button.rect = Rect(0, 0, *size)
        wanted = wanted_thumbnails(sample_project)
        assert [request.button_id for request in wanted] == ([PLAY] if asks else [])
        found = thumbnail_request(sample_project, sample_project.menus[0], button)
        assert (found is not None) is asks
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == (1 if asks else 0)
        assert batch.extracted == (1 if asks else 0)
        # the refusal is the one of the check of the project, which says it; nothing more is said
        assert thumbnail_warnings(sample_project) == ((EXPERIMENTAL,) if asks else ())

    def test_a_button_in_the_menu_that_lies_outside_its_frame_is_still_asked_for(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        """Where a button is changes no picture: one that is dragged over the edge of the frame
        in the editor keeps its picture, and its size is what bounds the cost.
        """
        button = show(sample_project, PLAY, video(), 1_000)
        button.rect = Rect(1800, 1000, 480, 90)
        assert [request.button_id for request in wanted_thumbnails(sample_project)] == [PLAY]

    def test_a_button_is_called_by_its_text_its_name_or_its_number_among_the_visible_ones(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        play = show(sample_project, PLAY, film)
        scenes = show(sample_project, SCENES, film)
        extras = show(sample_project, EXTRAS, film)
        play.visible = True
        scenes.label, scenes.name = "", "Scènes"
        extras.label, extras.name = "", ""
        assert [r.name for r in wanted_thumbnails(sample_project)] == [
            "Lire le film",
            "Scènes",
            "n° 3",
        ]
        play.visible = False  # a hidden button is not counted: the third is now the second
        assert [r.name for r in wanted_thumbnails(sample_project)] == ["Scènes", "n° 2"]

    def test_a_request_finds_its_button_by_identity_not_by_id(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        show(sample_project, PLAY, film, 1_000)
        second = twin(sample_project)
        other = show(sample_project, PLAY, film, 2_000, menu=second)
        request = thumbnail_request(sample_project, second, other)
        assert request is not None
        assert (request.menu_id, request.button_id, request.requested_ms) == (
            second.id,
            PLAY,
            2_000,
        )

    def test_a_request_does_not_run_anything(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def refused(*args: object, **kwargs: object) -> None:
            raise AssertionError("a process was started")

        monkeypatch.setattr(frames_module, "extract_frame", refused)
        monkeypatch.setattr("subprocess.Popen", refused)
        show(sample_project, PLAY, video())
        assert len(wanted_thumbnails(sample_project)) == 1
        assert len(thumbnail_warnings(sample_project)) == 1  # the experimental sentence


# --------------------------------------------------------------------------- #
class TestWhatIsSaidBeforehand:
    def test_nothing_is_said_of_a_project_that_shows_no_video(
        self, sample_project: Project
    ) -> None:
        assert thumbnail_warnings(sample_project) == ()

    def test_a_picture_to_burn_is_said_experimental_once_whatever_their_number(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        for button in (PLAY, SCENES, EXTRAS):
            show(sample_project, button, film)
        twin(sample_project)
        assert thumbnail_warnings(sample_project) == (EXPERIMENTAL,)

    def test_what_cannot_be_had_is_said_first_and_the_experimental_note_last(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film, bonus = video(), video(1)
        show(sample_project, PLAY, film)
        show(sample_project, SCENES, bonus)
        show(sample_project, EXTRAS, film)
        assert bonus.media is not None
        bonus.media = None  # not analysed
        words = unavailable_text(frames_module.Unavailable.NOT_ANALYSED).rstrip(".")
        assert thumbnail_warnings(sample_project) == (
            f"La vignette de « Chapitres » ne peut pas être extraite : {words} ; le signe de "
            "lecture sera gravé à sa place.",
            EXPERIMENTAL,
        )

    def test_nothing_to_burn_means_no_experimental_note(
        self, sample_project: Project, video: Callable[..., Title]
    ) -> None:
        film = video()
        show(sample_project, PLAY, film)
        film.media = None
        (sentence,) = thumbnail_warnings(sample_project)
        assert "ne peut pas être extraite" in sentence and sentence != EXPERIMENTAL

    def test_a_video_is_looked_at_once_for_each_button(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        film = video()
        for button in (PLAY, SCENES):
            show(sample_project, button, film)
        asked: list[Title] = []
        real = thumbnails_module.frame_source

        def counting(title: Title) -> Any:
            asked.append(title)
            return real(title)

        monkeypatch.setattr(thumbnails_module, "frame_source", counting)
        thumbnail_warnings(sample_project)
        assert asked == [film, film]  # one stat each: no more

    def test_it_is_said_in_the_language_of_the_interface(
        self, sample_project: Project, video: Callable[..., Title], language: None
    ) -> None:
        show(sample_project, PLAY, video())
        i18n.install("en")
        (sentence,) = thumbnail_warnings(sample_project)
        assert sentence.startswith("Video thumbnails: experimental, never tried on a player")
        assert not re.search(r"[éèàç]|vignette|platine", sentence)


# --------------------------------------------------------------------------- #
class TestTheBatch:
    def test_each_wanted_picture_is_extracted_and_kept_for_its_button(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, EXTRAS, film, 9_000)
        batch = extract_thumbnails(sample_project, extract=camera)
        menu = sample_project.menus[0].id
        assert list(batch.frames) == [(menu, PLAY), (menu, EXTRAS)]
        assert batch.extracted == 2 and batch.kept == 0 and batch.warnings == ()
        for (_, button_id), frame in batch.frames.items():
            button = sample_project.menus[0].get_button(button_id)
            assert button is not None
            layout = layout_of(button)
            assert layout is not None and (frame.width, frame.height) == layout.size
        assert camera.times == [1_001, snap(frame_source(film), 9_000)]  # type: ignore[arg-type]

    def test_a_project_that_shows_no_video_extracts_nothing_and_reports_nothing(
        self, sample_project: Project, camera: Camera
    ) -> None:
        reports: list[tuple[str, float]] = []
        context = TaskContext(
            progress=lambda message, fraction: reports.append((message, fraction))
        )
        batch = extract_thumbnails(sample_project, extract=camera, context=context)
        assert batch == ThumbnailBatch() and camera.calls == [] and reports == []

    def test_the_same_picture_is_extracted_once_for_all_the_buttons_that_show_it(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for button in (PLAY, SCENES):  # the same size, the same video, the same instant
            same_size(sample_project, button)
            show(sample_project, button, film, 4_000)
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 1
        assert batch.extracted == 2
        first, second = batch.frames.values()
        assert first is second  # the same object: the picture is held once

    @pytest.mark.parametrize("difference", ["instant", "size", "video"])
    def test_pictures_that_differ_are_extracted_each(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        camera: Camera,
        difference: str,
    ) -> None:
        film = video()
        play = show(sample_project, PLAY, film, 4_000)
        other = show(sample_project, SCENES, film, 4_000)
        play.rect = other.rect = Rect(160, 400, 480, 90)
        match difference:
            case "instant":
                other.thumbnail_time_ms = 8_000
            case "size":
                other.rect = Rect(160, 400, 300, 90)
            case "video":
                other.thumbnail_title_id = video(1).id
        extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 2

    def test_a_snapped_instant_is_what_makes_two_instants_one_picture(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for button, time in ((PLAY, 1_000), (SCENES, 1_001)):  # both give picture 24 (1001 ms)
            same_size(sample_project, button)
            show(sample_project, button, film, time)
        batch = extract_thumbnails(sample_project, extract=camera)
        assert camera.times == [1_001] and batch.extracted == 2

    def test_the_ids_of_the_buttons_of_two_menus_do_not_mix_their_pictures(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        second = twin(sample_project)
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, PLAY, film, 20_000, menu=second)  # same button id, another instant
        batch = extract_thumbnails(sample_project, extract=camera)
        first_menu = sample_project.menus[0].id
        assert set(batch.frames) == {(first_menu, PLAY), (second.id, PLAY)}
        assert batch.frames[(first_menu, PLAY)].rgba[0] == 1_001 % 256
        assert batch.frames[(second.id, PLAY)].rgba[0] == snap(frame_source(film), 20_000) % 256  # type: ignore[arg-type]

    def test_a_hidden_button_that_shows_a_video_costs_no_extraction(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, SCENES, film, 2_000).visible = False
        batch = extract_thumbnails(sample_project, extract=camera)
        assert camera.times == [1_001] and batch.kept == 0

    def test_the_pictures_are_got_one_after_the_other_in_the_thread_that_calls(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for number, button in enumerate((PLAY, SCENES, EXTRAS)):
            show(sample_project, button, film, 1_000 * (number + 1))
        running = []

        def one_at_a_time(key: FrameKey) -> None:
            running.append(len(running))
            assert len(running) == len(camera.calls)  # the one before ended: no overlap

        camera.on_call = one_at_a_time
        extract_thumbnails(sample_project, extract=camera)
        assert set(camera.threads) == {threading.get_ident()}

    def test_a_button_whose_video_is_not_there_keeps_its_sign_and_is_counted(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film, bonus = video(), video(1)
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, SCENES, bonus, 2_000)
        bonus.media = None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert batch.extracted == 1 and batch.kept == 1
        assert batch.warnings == ()  # said beforehand (assess), not again here


# --------------------------------------------------------------------------- #
class TestStopping:
    def test_a_stop_asked_before_the_first_picture_ends_the_batch_without_extracting(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        show(sample_project, PLAY, video())
        with pytest.raises(OperationCancelled):
            extract_thumbnails(
                sample_project, extract=camera, context=TaskContext(cancel=lambda: True)
            )
        assert camera.calls == []

    def test_a_stop_asked_between_two_pictures_is_heard_before_the_next(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for number, button in enumerate((PLAY, SCENES, EXTRAS)):
            show(sample_project, button, film, 1_000 * (number + 1))
        stop = threading.Event()
        camera.on_call = lambda key: stop.set() if len(camera.calls) == 1 else None
        with pytest.raises(OperationCancelled):
            extract_thumbnails(
                sample_project, extract=camera, context=TaskContext(cancel=stop.is_set)
            )
        assert len(camera.calls) == 1

    def test_the_stop_reaches_the_extraction_that_is_running(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        show(sample_project, PLAY, video())
        stop = threading.Event()
        extract_thumbnails(sample_project, extract=camera, context=TaskContext(cancel=stop.is_set))
        (cancel,) = camera.cancels
        assert cancel() is False
        stop.set()
        assert cancel() is True

    def test_without_a_context_nothing_is_asked_to_stop(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        show(sample_project, PLAY, video())
        extract_thumbnails(sample_project, extract=camera)
        assert camera.cancels[0]() is False

    def test_an_extraction_that_is_stopped_ends_the_batch_it_is_never_a_failure_of_a_button(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        show(sample_project, PLAY, film, 1_000)
        show(sample_project, SCENES, film, 2_000)
        camera.fails = lambda key: OperationCancelled()
        with pytest.raises(OperationCancelled):
            extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 1

    def test_the_progress_is_told_before_each_picture_then_complete(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for number, button in enumerate((PLAY, SCENES, EXTRAS)):
            show(sample_project, button, film, 1_000 * (number + 1))
        reports: list[tuple[str, float]] = []
        context = TaskContext(
            progress=lambda message, fraction: reports.append((message, fraction))
        )
        extract_thumbnails(sample_project, extract=camera, context=context)
        assert reports == [("Extraction des vignettes…", n / 3) for n in range(3)] + [
            ("Extraction des vignettes…", 1.0)
        ]

    def test_the_progress_counts_the_pictures_not_the_buttons(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        film = video()
        for button in (PLAY, SCENES):
            same_size(sample_project, button)
            show(sample_project, button, film, 4_000)
        fractions: list[float] = []
        context = TaskContext(progress=lambda message, fraction: fractions.append(fraction))
        extract_thumbnails(sample_project, extract=camera, context=context)
        assert fractions == [0.0, 1.0]


# --------------------------------------------------------------------------- #
class TestWhatCannotBeHad:
    @pytest.fixture
    def three(self, sample_project: Project, video: Callable[..., Title]) -> Title:
        """Three buttons that show three instants of one video (1, 2 and 3 s)."""
        film = video()
        for number, button in enumerate((PLAY, SCENES, EXTRAS)):
            same_size(sample_project, button)
            show(sample_project, button, film, 1_000 * (number + 1))
        return film

    @pytest.mark.parametrize(
        "error",
        [
            FfmpegError("ffmpeg s'est arrêté en erreur (code 1) : Invalid data"),
            NoFrameError("ffmpeg n'a écrit aucune image"),
            ToolError("autre outil"),
            OSError("Permission denied"),
        ],
        ids=lambda error: type(error).__name__,
    )
    def test_a_picture_that_fails_leaves_its_sign_and_the_others_go_on(
        self, sample_project: Project, three: Title, camera: Camera, error: Exception
    ) -> None:
        camera.fails = lambda key: error if key.time_ms == 2_002 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        menu = sample_project.menus[0].id
        assert list(batch.frames) == [(menu, PLAY), (menu, EXTRAS)]
        assert batch.kept == 1 and len(camera.calls) == 3
        assert batch.warnings == (
            "La vignette de « Chapitres » ne peut pas être extraite : "
            f"{str(error).rstrip('.')} ; le signe de lecture sera gravé à sa place.",
        )

    def test_one_sentence_names_every_button_that_shows_the_picture_that_failed(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        sample_project.menus[0].get_button(EXTRAS).thumbnail_time_ms = 2_000  # as the second  # type: ignore[union-attr]
        camera.fails = lambda key: FfmpegError("ffmpeg s'est arrêté en erreur (code 1)")
        batch = extract_thumbnails(sample_project, extract=camera)
        assert batch.extracted == 0 and batch.kept == 3
        assert [w.split("«")[1].split("»")[0].strip() for w in batch.warnings] == [
            "Lire le film",
            "Chapitres",
            "Bonus",
        ]

    def test_ffmpeg_that_cannot_be_run_stops_the_batch_with_one_sentence(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        camera.fails = lambda key: (
            BackendUnavailableError("« ffmpeg » est introuvable : installez-le.")
            if key.time_ms > 1_500
            else None
        )
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 2  # the third is never tried
        assert batch.extracted == 1 and batch.kept == 2
        assert batch.warnings == (
            "Les vignettes ne peuvent pas être extraites : « ffmpeg » est introuvable : "
            "installez-le ; le signe de lecture sera gravé à leur place.",
        )

    def test_a_file_that_does_not_answer_is_not_asked_again(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        seconds = ProcessTimeout("« ffmpeg » n'a pas terminé en 30 s : il a été arrêté.")
        camera.fails = lambda key: seconds if key.time_ms > 1_500 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 2  # the third picture of the same file is not tried
        assert batch.extracted == 1 and batch.kept == 2
        assert batch.warnings == (
            "La vignette de « Chapitres » ne peut pas être extraite : « ffmpeg » n'a pas "
            "terminé en 30 s : il a été arrêté ; le signe de lecture sera gravé à sa place.",
            "Les autres vignettes de « video1.mkv » ne sont pas essayées : le signe de lecture "
            "sera gravé à leur place.",
        )

    def test_a_file_that_does_not_answer_is_said_once_however_many_pictures_it_skips(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        camera.fails = lambda key: ProcessTimeout("trop long") if key.time_ms < 1_500 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 1  # the two others are passed over, not tried
        assert batch.extracted == 0 and batch.kept == 3
        skipped = [w for w in batch.warnings if "ne sont pas essayées" in w]
        assert len(skipped) == 1 and len(batch.warnings) == 2

    def test_every_button_of_the_picture_that_did_not_answer_has_its_sentence(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        sample_project.menus[0].get_button(EXTRAS).thumbnail_time_ms = 2_000  # as the second  # type: ignore[union-attr]
        camera.fails = lambda key: ProcessTimeout("trop long") if key.time_ms == 2_002 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 2 and batch.extracted == 1 and batch.kept == 2
        assert [w.split("«")[1].split("»")[0].strip() for w in batch.warnings] == [
            "Chapitres",
            "Bonus",
        ]

    def test_the_other_files_are_still_tried_after_a_file_that_does_not_answer(
        self, sample_project: Project, video: Callable[..., Title], camera: Camera
    ) -> None:
        stalled, fine = video(), video(1)
        for button, title, time in (
            (PLAY, stalled, 1_000),
            (SCENES, stalled, 2_000),
            (EXTRAS, fine, 3_000),
        ):
            same_size(sample_project, button)
            show(sample_project, button, title, time)
        camera.fails = lambda key: (
            ProcessTimeout("trop long") if key.path == stalled.source_path else None
        )
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 2  # the first of the stalled one, then the other file
        assert list(batch.frames) == [(sample_project.menus[0].id, EXTRAS)]
        assert batch.kept == 2

    def test_the_last_picture_of_a_file_that_does_not_answer_has_no_one_to_skip(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        camera.fails = lambda key: ProcessTimeout("trop long") if key.time_ms > 2_500 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 3
        assert len(batch.warnings) == 1 and "ne sont pas essayées" not in batch.warnings[0]

    def test_a_picture_that_fails_otherwise_does_not_stop_its_file(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        camera.fails = lambda key: FfmpegError("erreur") if key.time_ms < 1_500 else None
        batch = extract_thumbnails(sample_project, extract=camera)
        assert len(camera.calls) == 3 and batch.extracted == 2

    def test_a_defect_of_the_program_is_not_taken_for_a_picture_that_failed(
        self, sample_project: Project, three: Title, camera: Camera
    ) -> None:
        camera.fails = lambda key: RuntimeError("défaut")
        with pytest.raises(RuntimeError):
            extract_thumbnails(sample_project, extract=camera)

    def test_every_sentence_is_translated(
        self,
        sample_project: Project,
        video: Callable[..., Title],
        camera: Camera,
        language: None,
    ) -> None:
        slow, other = video(), video(1)
        for button, title, time in (
            (PLAY, slow, 1_000),
            (SCENES, slow, 2_000),
            (EXTRAS, other, 3_000),
        ):
            same_size(sample_project, button)
            show(sample_project, button, title, time)
        late, absent = ProcessTimeout("long"), BackendUnavailableError("indisponible")
        camera.fails = lambda key: late if key.path == slow.source_path else absent
        french = extract_thumbnails(sample_project, extract=camera).warnings
        camera.calls.clear()
        i18n.install("de")
        german = extract_thumbnails(sample_project, extract=camera).warnings
        assert len(french) == len(german) == 3  # a button, the rest of its file, ffmpeg
        for text in german:
            assert not re.search(r"vignette|signe de lecture|essayées", text)
            assert re.findall(r"\{[^}]*\}", text) == []
