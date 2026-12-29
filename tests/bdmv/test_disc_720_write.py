"""``bdstyler.bdmv.disc_720.write_720`` and the dispatcher: a disc written below the façade of
``bdmvkit`` — what is called, in what order, inside which hooks —, once with a simulated library
(``TestWrite``) and once with the real navigation, the real IG stream and the real hooks
(``TestWithTheRealLibrary``). The library and the commands are compared with the pinned
``bdmvkit`` in ``test_disc_720.py``; a real disc written by ffmpeg is in
``tests/integration/test_disc_720.py``.
"""

from __future__ import annotations

import dataclasses
import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import WriteOptions, bdmvkit_writer, disc_720
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.kept_selection import kept_selection
from bdstyler.bdmv.stream_memory import remembered_streams
from bdstyler.models import FPS_23_976, FPS_50, FPS_59_94, FrameRate, VideoFormat
from bdstyler.tasks import BackendError, OperationCancelled, TaskContext, UnsupportedPlanError

from . import disc_720_support
from .disc_720_support import Fake720Disc, interactive_composition
from .writer_support import FakeDisc, Prepared, disc_720_of, media, work_dirs

RATES = {"23.976": (24000, 1001), "50": (50, 1), "59.94": (60000, 1001)}
CODES = {"23.976": 1, "50": 6, "59.94": 7}


# --------------------------------------------------------------------------- #
@pytest.fixture
def fake_720(fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """The simulated ``bdmvkit`` of the writer, with the layers under its façade."""
    return disc_720_support.install(monkeypatch)


def write(
    prepared: Prepared,
    rate: FrameRate = FPS_50,
    *,
    draft: bool = False,
    progress: Any = None,
    cancel: Any = None,
) -> Any:
    plan = disc_720_of(prepared.plan, frame_rate=rate)
    return BdmvkitWriter().write(
        plan,
        prepared.assets,
        prepared.out,
        options=WriteOptions(draft=draft),
        progress=progress,
        cancel=cancel,
    )


class TestWrite:
    def test_the_facade_is_filled_at_its_own_rate_and_the_disc_is_written_below_it(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_50)
        (disc,) = FakeDisc.instances
        assert disc.write_call is None  # Disc.write is a 1080 one: it is not called
        assert {item["fps"] for item in (*disc.titles, *disc.menus)} == {disc_720.FACADE_RATE}
        program = fake_720.written
        assert program.video == "720" and program.fps == (50, 1)
        assert disc.programs[0][2].checked and disc.programs[0][2] is not program  # as Disc.write
        assert [item.fps for item in (*program.titles, *program.menus)] == [(50, 1)] * 4
        assert [probe for _, probe, _ in disc.programs] == [False, True]
        assert all(not play_all for play_all, _, _ in disc.programs)
        assert fake_720.write_call == {"out_dir": str(prepared.out), "move": True}

    @pytest.mark.parametrize("rate", RATES)
    def test_the_clips_of_the_movies_are_made_at_the_rate_of_the_disc(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared, rate: str
    ) -> None:
        write(prepared, FrameRate(*RATES[rate]))
        fps = f"{RATES[rate][0]}/{RATES[rate][1]}"
        assert len(fake_kit.encodes) == 2
        for call in fake_kit.encodes:
            command = call["command"]
            assert command[command.index("-r") + 1] == fps
            assert "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:" in " ".join(
                command
            )
            assert "1920" not in " ".join(command)

    def test_the_menus_are_encoded_here_after_the_navigation_and_before_the_folder(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_50)
        log = fake_720.log
        assert log[0] == "Navigation" and log.count("Navigation") == 1
        assert log.count("write_program") == 1 and log[-1] == "write_program"
        assert log.count("encode") == 2 == log.count("patch_ig_stream_type")
        last_clip = max(k for k, step in enumerate(log) if step == "patch_ig_stream_type")
        assert last_clip < log.index("write_program")
        # one clip at a time: its picture, then the type of its IG stream
        encodes = [k for k, step in enumerate(log) if step == "encode"]
        assert log[encodes[0] + 1] == "patch_ig_stream_type"

    def test_the_hooks_that_complete_the_navigation_are_on_for_all_of_it(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_50)
        steps = {step for step, *_ in fake_720.flags}
        assert {"Navigation", "button", "follows_selection", "write_program"} <= steps
        for step, *on in fake_720.flags:
            assert all(on), f"{step} ran outside the hooks"
        # and they end with the writing
        assert not (FakeDisc.keeping or FakeDisc.remembering or FakeDisc.chaptering)

    def test_the_hooks_are_off_again_when_the_writing_fails(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_720.write_error = "un flux est introuvable"
        with pytest.raises(BackendError, match="bdmvkit : un flux est introuvable"):
            write(prepared, FPS_50)
        assert not FakeDisc.keeping and not FakeDisc.remembering
        assert work_dirs(prepared.out) == []

    @pytest.mark.parametrize("rate", RATES)
    def test_the_ig_stream_is_made_for_the_frame_and_the_rate_of_the_disc(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared, rate: str
    ) -> None:
        write(prepared, FrameRate(*RATES[rate]))
        assert len(fake_720.igs) == len(prepared.plan.menus) == 2
        for call in fake_720.igs:
            assert call["size"] == (1280, 720)
            assert call["frame_rate"] == CODES[rate]
        # with the commands of the navigation, and the selection the navigation follows
        buttons = fake_720.igs[0]["buttons"]
        assert buttons and all(button.commands for button in buttons if button.id != "-")
        assert [call["follow_selection"] for call in fake_720.igs] == [True, False]
        assert fake_720.igs[0]["default"] == prepared.plan.menus[0].default_button

    def test_the_command_of_a_menu_is_the_one_of_bdmvkit_at_the_frame_of_the_disc(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_59_94)
        first, second = (call["command"] for call in fake_720.commands)
        assert Path(first[-1]) == prepared.out / "BDMV" / "STREAM" / "00003.m2ts"
        assert Path(second[-1]) == prepared.out / "BDMV" / "STREAM" / "00004.m2ts"
        sup = first[first.index("sup") + 2]
        assert Path(sup).name == "menu03.sup" and Path(sup).parent.name.startswith(".bdstyler-work")
        assert first[first.index("-framerate") + 1] == "60000/1001"
        assert "scale=1280:720" in " ".join(first) and "fps=60000/1001" in " ".join(first)
        params = first[first.index("-x264-params") + 1]
        assert "keyint=60:" in params and "fake-interlaced" not in params
        assert first[first.index("-level") + 1] == "4.1"
        assert first[0] == "/fake/ffmpeg" and first[first.index("-t") + 1] == "1.000"

    def test_a_menu_with_music_is_as_long_as_its_music_and_has_its_sound(
        self,
        fake_kit: SimpleNamespace,
        fake_720: SimpleNamespace,
        prepared: Prepared,
        tmp_path: Path,
    ) -> None:
        music = tmp_path / "theme.mp3"
        music.write_bytes(b"mp3")
        fake_kit.media["theme.mp3"] = media(music, seconds=95.0, audio=(0,), video=None)
        work = tmp_path / "work"
        looped = work / "menu01-music.flac"  # four times 95 s: what the writer hands the library
        fake_720.seconds[str(looped)] = 380.0
        plan = disc_720_of(prepared.plan)
        main, *others = plan.menus
        plan = dataclasses.replace(plan, menus=(dataclasses.replace(main, music=music), *others))
        BdmvkitWriter().write(
            plan, prepared.assets, prepared.out, options=WriteOptions(work_dir=work)
        )
        with_music, silent = (call["command"] for call in fake_720.commands)
        assert str(looped) in with_music and "apad" in " ".join(with_music)
        assert with_music[with_music.index("-t") + 1] == "380.000"
        assert fake_720.commands[0]["duration_s"] == 380.0
        assert with_music[with_music.index("-c:a:0") + 1] == "ac3"
        assert "apad" not in " ".join(silent) and silent[silent.index("-t") + 1] == "1.000"

    def test_the_numbers_of_the_clips_follow_the_movies(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_50)
        names = sorted(clip.name for clip in (prepared.out / "BDMV" / "STREAM").glob("*.m2ts"))
        assert names == ["00001.m2ts", "00002.m2ts", "00003.m2ts", "00004.m2ts"]
        assert [Path(p).name for p in fake_720.patched] == ["00003.m2ts", "00004.m2ts"]

    def test_the_arrival_times_of_every_clip_are_corrected_as_for_any_disc(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        result = write(prepared, FPS_50)
        assert [clip.name for clip in result.clips] == [
            "00001.m2ts", "00002.m2ts", "00003.m2ts", "00004.m2ts",
        ]  # fmt: skip
        for clip in result.clips:
            assert ats_regressions(clip) == 0, clip.name

    def test_the_work_folder_and_the_menu_streams_are_gone_when_it_is_done(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        write(prepared, FPS_50)
        assert work_dirs(prepared.out) == []
        assert not list(prepared.out.rglob("*.sup"))

    def test_the_progress_is_the_one_of_a_1080_disc_and_the_menus_have_theirs(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        seen: list[tuple[str, float]] = []
        write(prepared, FPS_50, progress=lambda message, fraction: seen.append((message, fraction)))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        writing = "Écriture du disque : listes de lecture, menus, index…"
        steps = [fraction for message, fraction in seen if message == writing]
        assert steps[0] == bdmvkit_writer._ENCODE_SHARE
        # each of the two menus advances in its half of what lies between the encoding and ATS
        low, high = bdmvkit_writer._ENCODE_SHARE, bdmvkit_writer._DISC_SHARE
        middle = (low + high) / 2
        assert any(low < fraction < middle for fraction in steps)
        assert any(middle < fraction <= high for fraction in steps)
        assert max(steps) <= high

    def test_a_cancellation_during_a_menu_stops_the_writing_and_leaves_nothing(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        with pytest.raises(OperationCancelled):
            write(prepared, FPS_50, cancel=lambda: "encode" in fake_720.log)
        assert fake_720.written is None  # the folder was never written
        assert not list((prepared.out / "BDMV" / "STREAM").glob("*.m2ts"))
        assert work_dirs(prepared.out) == []

    def test_a_menu_that_ffmpeg_cannot_encode_says_which_and_leaves_no_partial_clip(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_720.menu_error = "Impossible de lire l'image"
        name = prepared.plan.menus[0].name
        with pytest.raises(BackendError, match=rf"« {re.escape(name)} ».*Impossible de lire"):
            write(prepared, FPS_50)
        assert not list((prepared.out / "BDMV" / "STREAM").glob("*.m2ts"))
        assert work_dirs(prepared.out) == []

    def test_a_button_outside_the_frame_of_the_disc_is_refused(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_720.picture_size = (1300, 60)  # fits 1920×1080, not 1280×720
        with pytest.raises(BackendError, match="n'est pas dans le cadre de 1280×720"):
            write(prepared, FPS_50)
        assert fake_720.written is None

    def test_a_popup_menu_is_not_written(
        self,
        fake_kit: SimpleNamespace,
        fake_720: SimpleNamespace,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(Fake720Disc, "initial_popups", {1: ([], None)})
        with pytest.raises(BackendError, match="menu pop-up de bdmvkit"):
            write(prepared, FPS_50)
        assert fake_720.written is None and fake_720.commands == []

    def test_a_video_background_is_not_written(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_720.videos = True
        name = prepared.plan.menus[0].name
        with pytest.raises(BackendError, match=rf"« {re.escape(name)} » : un fond animé"):
            write(prepared, FPS_50)
        assert fake_720.written is None and fake_720.commands == []

    def test_a_clip_that_lacks_a_sound_track_is_refused(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_720.pids = {0x1011}
        with pytest.raises(BackendError, match="film 1 : la piste de son 1 manque"):
            write(prepared, FPS_50)

    def test_a_library_that_cannot_write_a_720_disc_says_what_it_lacks(
        self,
        fake_kit: SimpleNamespace,
        monkeypatch: pytest.MonkeyPatch,
        prepared: Prepared,
    ) -> None:
        state = disc_720_support.install(monkeypatch, size_parameter=False)
        with pytest.raises(BackendError, match=r"ne sait pas écrire un disque 720p.*\(size=\)"):
            write(prepared, FPS_50)
        assert state.written is None and state.commands == []

    def test_a_720_disc_is_refused_before_the_library_is_asked_for_anything_it_lacks(
        self, fake_kit: SimpleNamespace, fake_720: SimpleNamespace, prepared: Prepared
    ) -> None:

        with pytest.raises(UnsupportedPlanError):
            write(prepared, FrameRate(25))
        assert FakeDisc.instances == [] and fake_720.log == []


class TestAThousandEightyDiscDoesNotGoThroughIt:
    def test_the_layers_below_the_facade_are_never_imported(
        self,
        fake_kit: SimpleNamespace,
        monkeypatch: pytest.MonkeyPatch,
        prepared: Prepared,
    ) -> None:
        for module in ("nav", "igs", "m2ts", "program"):
            monkeypatch.setitem(sys.modules, f"bdmvkit.{module}", None)  # an import raises

        def forbidden() -> None:
            raise AssertionError("a 1080 disc does not ask for the 720 library")

        monkeypatch.setattr(disc_720, "_library", forbidden)
        monkeypatch.setattr(disc_720, "write_720", forbidden)
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        (disc,) = FakeDisc.instances
        assert disc.write_call == {
            "out_dir": str(prepared.out), "move": True, "play_all": False, "fast": False,
        }  # fmt: skip
        # inside the hooks
        assert disc.written_keeping and disc.written_remembering and disc.written_chaptering

    def test_the_dispatcher_calls_disc_write_with_these_arguments_and_no_other(
        self, tmp_path: Path, prepared: Prepared
    ) -> None:
        calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

        class Spy:
            def write(self, *args: Any, **kwargs: Any) -> None:
                calls.append((args, kwargs))

        for draft in (False, True):
            disc_720.write_disc(
                Spy(), prepared.plan, tmp_path, draft=draft, work_dir=tmp_path,
                context=TaskContext(), message="m",
            )  # fmt: skip
        assert calls == [
            ((str(tmp_path),), {"move": True, "play_all": False, "fast": False}),
            ((str(tmp_path),), {"move": True, "play_all": False, "fast": True}),
        ]


# --------------------------------------------------------------------------- #
class TestWithTheRealLibrary:
    """The real ``Disc``, ``Navigation``, ``igs.ig_stream`` and the real hooks; only what reads a
    file or runs a program (ffmpeg, ffprobe) is replaced.
    """

    @pytest.fixture
    def prepared_disc(
        self,
        monkeypatch: pytest.MonkeyPatch,
        prepared: Prepared,
        build_m2ts: Any,
    ) -> SimpleNamespace:
        kit = pytest.importorskip("bdmvkit")
        library = disc_720._library()
        state = SimpleNamespace(sups=[], commands=[], seen=None, program=None)
        monkeypatch.setattr(
            library.encode,
            "picture",
            lambda path, size=None: (200, 40, bytes([255, 0, 0, 255]) * (200 * 40)),
        )
        monkeypatch.setattr(library.encode, "is_video", lambda path: False)
        monkeypatch.setattr(library.m2ts, "stream_pids", lambda path, pmt_pid=256: {0x1011, 0x1100})
        monkeypatch.setattr(disc_720, "find_ffmpeg", lambda: "ffmpeg")
        template = build_m2ts("template.m2ts", packets=60)

        def run_ffmpeg(
            command: list[str], *, duration_s: float, on_fraction: Any = None, cancel: Any = None
        ) -> None:
            state.commands.append(command)
            state.sups.append(Path(command[command.index("sup") + 2]).read_bytes())
            Path(command[-1]).write_bytes(template.read_bytes())

        monkeypatch.setattr(disc_720, "run_ffmpeg", run_ffmpeg)
        original = {
            "entry": library.nav.Navigation._entry,
            "follows": library.nav.Navigation.follows_selection,
        }

        def write_program(program: Any, out_dir: str, move: bool = True) -> dict[str, int]:
            state.seen = {
                "entry_hooked": library.nav.Navigation._entry is not original["entry"],
                "follows_hooked": library.nav.Navigation.follows_selection
                is not original["follows"],
                "move": move,
                "out_dir": out_dir,
            }
            state.program = program
            return {"playlists": 0, "chapters": 0}

        monkeypatch.setattr(library.nav, "write_program", write_program)
        disc = kit.Disc()
        clip = build_m2ts("film.m2ts", packets=60)
        disc.add_title(
            str(clip), fps=disc_720.FACADE_RATE, chapters=[0.0], audio=[("ac3", 2, "eng")]
        )
        for menu in prepared.plan.menus:
            disc.add_menu(
                menu.slug, "background.png",
                [kit.MenuButton("play", 100, 100, "button.png", action="title:1")],
                fps=disc_720.FACADE_RATE,
            )  # fmt: skip
        state.disc, state.library, state.original = disc, library, original
        return state

    @pytest.mark.parametrize("rate", ["50", "59.94", "23.976"])
    def test_a_disc_is_written_inside_the_real_hooks_with_a_1280x720_ig_stream(
        self, prepared_disc: SimpleNamespace, prepared: Prepared, tmp_path: Path, rate: str
    ) -> None:
        state = prepared_disc
        plan = disc_720_of(prepared.plan, frame_rate=FrameRate(*RATES[rate]))
        out = tmp_path / "out"
        work = tmp_path / "work"
        work.mkdir()
        navigation = state.library.nav.Navigation
        with kept_selection(), remembered_streams(out):
            disc_720.write_720(
                state.disc, plan, out, draft=True, work_dir=work, context=TaskContext(), message="m"
            )
        assert state.seen == {
            "entry_hooked": True, "follows_hooked": True, "move": True, "out_dir": str(out),
        }  # fmt: skip
        assert navigation._entry is state.original["entry"]  # and they are off again
        assert navigation.follows_selection is state.original["follows"]
        program = state.program
        assert program.video == "720" and program.fps == RATES[rate]
        assert [item.fps for item in (*program.titles, *program.menus)] == [RATES[rate]] * 3
        assert [Path(menu.clip).name for menu in program.menus] == ["00002.m2ts", "00003.m2ts"]
        assert len(state.sups) == 2
        for sup in state.sups:
            ics = interactive_composition(sup)
            assert (ics["width"], ics["height"]) == (1280, 720)
            assert ics["frame_rate_code"] == CODES[rate]
            assert ics["data_length_consistent"] and ics["fully_consumed"]
            (button,) = ics["pages"][0]["bogs"][0]["buttons"]
            assert (button["x"], button["y"]) == (100, 100) and button["commands"]

    def test_the_real_navigation_is_not_completed_outside_the_hooks(
        self, prepared_disc: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        # the contrary of the test above, to show that it can fail: without the hooks the
        # navigation is the one of bdmvkit, which is what the hooks exist to complete
        state = prepared_disc
        work = tmp_path / "work"
        work.mkdir()
        disc_720.write_720(
            state.disc, disc_720_of(prepared.plan), tmp_path / "out", draft=True, work_dir=work,
            context=TaskContext(), message="m",
        )  # fmt: skip
        assert state.seen["entry_hooked"] is False and state.seen["follows_hooked"] is False


class TestTheCommandOfAMenuIsRunByBdstyler:
    def test_ffmpeg_is_run_through_bdstyler_so_that_a_cancellation_stops_it(self) -> None:
        # what makes a menu cancelable, unlike the encoding of bdmvkit's own façade
        assert disc_720.run_ffmpeg.__module__ == "bdstyler.encoders.ffmpeg"
        assert "cancel" in inspect.signature(disc_720.run_ffmpeg).parameters

    def test_the_rates_of_the_module_are_those_that_the_application_offers_for_720(self) -> None:
        from bdstyler.core.video_format import rates_of

        assert {FPS_23_976, FPS_50, FPS_59_94} == set(rates_of(VideoFormat.HD_720))
        assert {FrameRate(num, den) for num, den in disc_720.SUPPORTED_RATES} == set(
            rates_of(VideoFormat.HD_720)
        )
