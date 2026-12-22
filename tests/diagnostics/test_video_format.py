"""The judges and the video format of the disc (EXPERIMENTAL for 720): what a plan asks them to
find in the files, and what they say of a disc whose files declare another format.

The disc is the dictionary that ``bdparse.read_disc`` returns, as far as the video format is
concerned: the application info of the index, the program streams of the clips, the streams of
the items of the PlayLists and the frame rate code of the menus.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import compile_project
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.diagnostics.video_format import (
    FRAME_RATES_720,
    VIDEO_FORMAT_720,
    check_video_format,
    expected_video,
)
from bdstyler.models import (
    FPS_50,
    FPS_59_94,
    Button,
    FrameRate,
    Menu,
    Project,
    Rect,
    VideoFormat,
)

RATES_720 = {(24000, 1001): 1, (50, 1): 6, (60000, 1001): 7}


def attr(video_format: int, rate: int) -> str:
    """The first bytes of the attributes of a video stream: format and rate in one byte, then
    what the other bytes say (the aspect ratio and the like, not judged).
    """
    return f"{video_format << 4 | rate:02x}30"


def disc(video_format: int = 5, rate: int = 6) -> dict[str, Any]:
    """A disc of a movie (clip and PlayList 00001) and a menu (00002) that declares the format."""

    def program(coding: str = "0x1B") -> dict[str, Any]:
        video = {"pid": "0x1011", "coding": coding, "attr": attr(video_format, rate)}
        sound = {"pid": "0x1100", "coding": "0x81", "attr": "5630"}  # not a video: not read
        return {"streams": [video, sound]}

    def item() -> dict[str, Any]:
        video = {"kind": "video", "coding": "0x1B", "attr": attr(video_format, rate) + "0000"}
        return {"streams": [video, {"kind": "audio", "attr": "5630"}]}

    return {
        "index": {"app_info": {"video_format": video_format, "frame_rate": rate}},
        "clips": {"00001": {"programs": [program()]}, "00002": {"programs": [program()]}},
        "playlists": {"00001": {"items": [item()]}, "00002": {"items": [item(), item()]}},
        "streams": {
            "00001": {},
            "00002": {"ig": {"ics": {"width": 1280, "height": 720, "frame_rate_code": rate}}},
        },
    }


def with_popup(disc_: dict[str, Any], *, rate: int = 6, application: int = 5) -> dict[str, Any]:
    """``disc_`` whose movie also has a pop-up menu: the clip 00003, which has no video."""
    menu = {"pid": "0x1400", "coding": "0x91", "attr": "756e6400"}
    information = {"application_type": application, "source_packets": 320}
    disc_["clips"]["00003"] = {"clip_info": information, "programs": [{"streams": [menu]}]}
    composition = {"width": 1280, "height": 720, "frame_rate_code": rate}
    disc_["streams"]["00003"] = {"ig": {"ics": composition}}
    named = {"kind": "ig", "entry_type": 2, "pid": 0x1400, "coding": "0x91", "attr": "756e6400"}
    disc_["playlists"]["00001"]["items"][0]["streams"].append(named)
    return disc_


def failed(disc_: dict[str, Any], rate: int = 6) -> list[str]:
    return [text for ok, text in check_video_format((5, rate), disc_) if not ok]


class TestWhatAPlanAsks:
    @pytest.mark.parametrize(("rate", "code"), sorted(RATES_720.items()))
    def test_a_720_disc_asks_for_its_format_and_the_code_of_its_rate(
        self, rate: tuple[int, int], code: int
    ) -> None:
        assert expected_video((1280, 720), rate) == (5, code)
        assert VIDEO_FORMAT_720 == 5

    @pytest.mark.parametrize("rate", [(25, 1), (30000, 1001), (24, 1), (60, 1), (48000, 1001)])
    def test_a_rate_that_the_format_has_not_has_no_code(self, rate: tuple[int, int]) -> None:
        # 24 is a rate of the format in the standard (code 2): the writer does not make it
        assert expected_video((1280, 720), rate) == (5, None)

    @pytest.mark.parametrize("frame", [(1920, 1080), (1440, 1080), (720, 480), (1280, 1080)])
    @pytest.mark.parametrize("rate", [(24000, 1001), (25, 1), (50, 1)])
    def test_another_frame_is_not_judged(
        self, frame: tuple[int, int], rate: tuple[int, int]
    ) -> None:
        assert expected_video(frame, rate) is None

    def test_the_table_is_the_one_of_the_library_that_writes_the_disc(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        assert dict(FRAME_RATES_720) == {
            rate: code for rate, (_, code) in formats.FORMATS_720.items()
        }
        assert {video for video, _ in formats.FORMATS_720.values()} == {VIDEO_FORMAT_720}
        assert FRAME_RATES_720 == RATES_720

    @pytest.mark.parametrize("rate", [FPS_50, FPS_59_94], ids=str)
    def test_a_plan_of_a_720_disc_expects_its_codes(
        self, sample_project: Project, sample_media: Path, rate: FrameRate
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.disc.frame_rate = rate
        plan = compile_project(sample_project)
        expected = expectations_from_plan(plan)
        assert expected.video == (5, RATES_720[(rate.numerator, rate.denominator)])
        main = expected.menus[0]
        assert (main.width, main.height) == (1280, 720)
        # what the writer is asked is what the judge looks for
        formats = pytest.importorskip("bdmvkit.formats")
        assert formats.video_codes((rate.numerator, rate.denominator), "720") == expected.video

    def test_the_popup_of_a_720_disc_has_its_size(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        button = Button(label="Fermer", rect=Rect(150, 900, 300, 60))
        sample_project.titles[0].popup = Menu(name="Pop-up", elements=[button])
        apply_video_format(sample_project, VideoFormat.HD_720)
        popup = expectations_from_plan(compile_project(sample_project)).titles[0].popup
        assert popup is not None and (popup.width, popup.height) == (1280, 720)
        (found,) = popup.buttons
        assert (found.x, found.y, found.width, found.height) == (100, 600, 200, 40)

    def test_a_plan_at_23_976_expects_the_first_code(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        assert expectations_from_plan(compile_project(sample_project)).video == (5, 1)

    def test_a_plan_of_a_1080_disc_expects_nothing_of_the_format(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        for rate in (FrameRate(24000, 1001), FrameRate(25), FrameRate(30000, 1001)):
            sample_project.disc.frame_rate = rate
            assert expectations_from_plan(compile_project(sample_project)).video is None

    def test_a_720_plan_at_a_rate_with_no_code_expects_a_format_alone(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        # a disc that nothing can write: the plan of it is made all the same, and the judge says no
        apply_video_format(sample_project, VideoFormat.HD_720)
        plan = replace(compile_project(sample_project), frame_rate=FrameRate(25))
        assert expectations_from_plan(plan).video == (5, None)


class TestADiscThatSaysItsFormat:
    @pytest.mark.parametrize("rate", [1, 6, 7])
    def test_every_place_that_declares_it_passes(self, rate: int) -> None:
        checks = check_video_format((5, rate), disc(5, rate))
        assert [text for ok, text in checks if not ok] == []
        texts = [text for _, text in checks]
        # the index, each clip, each PlayList, each menu: one check each, and each one is named
        assert texts == [
            f"index.bdmv: video format 5 rate {rate} (expected format 5 rate {rate})",
            f"clip 00001: video attributes format 5 rate {rate} (expected format 5 rate {rate})",
            f"clip 00002: video attributes format 5 rate {rate} (expected format 5 rate {rate})",
            f"00001.mpls: video attributes format 5 rate {rate} (expected format 5 rate {rate})",
            f"00002.mpls: video attributes format 5 rate {rate} (expected format 5 rate {rate})",
            f"clip 00002: menu frame rate code {rate} (expected {rate})",
        ]

    def test_a_disc_of_clips_alone_is_judged_for_what_it_has(self) -> None:
        found = disc()
        found["playlists"], found["streams"] = {}, {"00001": {}, "00002": {}}
        assert [text for ok, text in check_video_format((5, 6), found) if not ok] == []
        assert len(check_video_format((5, 6), found)) == 3  # the index and the two clips

    def test_the_popup_of_a_movie_has_a_rate_and_no_video(self) -> None:
        before = check_video_format((5, 6), disc())
        checks = check_video_format((5, 6), with_popup(disc()))
        assert [text for ok, text in checks if not ok] == []
        # its clip has no video to declare, and its menu is shown at the rate of the others
        assert [check for check in checks if check not in before] == [
            (True, "clip 00003: menu frame rate code 6 (expected 6)")
        ]

    def test_a_popup_at_another_rate_is_named(self) -> None:
        assert failed(with_popup(disc(), rate=1)) == [
            "clip 00003: menu frame rate code 1 (expected 6)"
        ]

    @pytest.mark.parametrize("application", [0, 1, 2, 3, 4, 6, 7, None])
    def test_a_clip_of_another_kind_without_a_video_is_named(self, application: int | None) -> None:
        """Only the clip of a pop-up menu may have none: that of a movie, of a slide show or of
        text subtitles is not one.
        """
        found = with_popup(disc(), application=application or 0)
        if application is None:
            del found["clips"]["00003"]["clip_info"]
        assert failed(found) == [
            "clip 00003: video attributes no attribute (expected format 5 rate 6)"
        ]

    def test_a_menu_that_is_not_there_is_not_judged_for_its_frame_rate(self) -> None:
        found = disc()
        found["streams"]["00002"] = {"ig": None}
        assert len(check_video_format((5, 6), found)) == 5

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            pytest.param(
                lambda d: d["index"]["app_info"].update(video_format=6),
                "index.bdmv: video format 6 rate 6 (expected format 5 rate 6)",
                id="index format",
            ),
            pytest.param(
                lambda d: d["index"]["app_info"].update(frame_rate=7),
                "index.bdmv: video format 5 rate 7 (expected format 5 rate 6)",
                id="index rate",
            ),
            pytest.param(
                lambda d: d["index"].update(app_info=None),
                "index.bdmv: video format None rate None (expected format 5 rate 6)",
                id="no application info",
            ),
            pytest.param(
                lambda d: d["clips"]["00001"]["programs"][0]["streams"][0].update(attr=attr(4, 6)),
                "clip 00001: video attributes format 4 rate 6 (expected format 5 rate 6)",
                id="clip format",
            ),
            pytest.param(
                lambda d: d["clips"]["00002"]["programs"][0]["streams"][0].update(attr=attr(5, 1)),
                "clip 00002: video attributes format 5 rate 1 (expected format 5 rate 6)",
                id="clip rate",
            ),
            pytest.param(
                lambda d: d["clips"]["00001"]["programs"].append(
                    {"streams": [{"pid": "0x1011", "coding": "0x1B", "attr": attr(6, 1)}]}
                ),
                "clip 00001: video attributes format 5 rate 6, format 6 rate 1 "
                "(expected format 5 rate 6)",
                id="clip with two programs that disagree",
            ),
            pytest.param(
                lambda d: d["clips"]["00001"].update(programs=[]),
                "clip 00001: video attributes no attribute (expected format 5 rate 6)",
                id="clip without a program",
            ),
            pytest.param(
                lambda d: d["clips"]["00001"]["programs"][0]["streams"][0].update(attr=""),
                "clip 00001: video attributes no attribute (expected format 5 rate 6)",
                id="clip with an empty attribute",
            ),
            pytest.param(
                lambda d: d["playlists"]["00001"]["items"][0]["streams"][0].update(attr=attr(6, 6)),
                "00001.mpls: video attributes format 6 rate 6 (expected format 5 rate 6)",
                id="playlist format",
            ),
            pytest.param(
                lambda d: d["playlists"]["00002"]["items"][1]["streams"][0].update(attr=attr(5, 7)),
                "00002.mpls: video attributes format 5 rate 6, format 5 rate 7 "
                "(expected format 5 rate 6)",
                id="the second item of a playlist",
            ),
            pytest.param(
                lambda d: d["playlists"]["00001"]["items"][0]["streams"][0].pop("attr"),
                "00001.mpls: video attributes no attribute (expected format 5 rate 6)",
                id="playlist stream without an attribute",
            ),
            pytest.param(
                lambda d: d["clips"]["00002"]["programs"][0]["streams"][0].pop("attr"),
                "clip 00002: video attributes no attribute (expected format 5 rate 6)",
                id="clip stream without an attribute",
            ),
            pytest.param(
                lambda d: d["streams"]["00002"]["ig"]["ics"].pop("frame_rate_code"),
                "clip 00002: menu frame rate code None (expected 6)",
                id="menu without a rate",
            ),
            pytest.param(
                lambda d: d["playlists"]["00001"]["items"][0].update(streams=[]),
                "00001.mpls: video attributes no attribute (expected format 5 rate 6)",
                id="playlist without a video",
            ),
            pytest.param(
                lambda d: d["streams"]["00002"]["ig"]["ics"].update(frame_rate_code=1),
                "clip 00002: menu frame rate code 1 (expected 6)",
                id="menu rate",
            ),
        ],
    )
    def test_each_place_is_named_when_it_says_another_format(
        self, spoil: Any, failure: str
    ) -> None:
        found = copy.deepcopy(disc())
        spoil(found)
        assert failed(found) == [failure]

    def test_a_1080_disc_does_not_pass_as_a_720_one(self) -> None:
        # the files of a 1080p disc at 23.976 (format 6, rate 1): every place that says the
        # format says the wrong one, and the menus, which say only the rate, say the right one
        found = disc(6, 1)
        assert failed(found, 1) == [
            "index.bdmv: video format 6 rate 1 (expected format 5 rate 1)",
            "clip 00001: video attributes format 6 rate 1 (expected format 5 rate 1)",
            "clip 00002: video attributes format 6 rate 1 (expected format 5 rate 1)",
            "00001.mpls: video attributes format 6 rate 1 (expected format 5 rate 1)",
            "00002.mpls: video attributes format 6 rate 1 (expected format 5 rate 1)",
        ]

    @pytest.mark.parametrize("coding", ["0x02", "0x1B", "0xEA", "0x20"])
    def test_every_video_coding_is_read(self, coding: str) -> None:
        found = disc()
        found["clips"]["00001"]["programs"][0]["streams"][0].update(coding=coding, attr=attr(6, 1))
        assert failed(found) == [
            "clip 00001: video attributes format 6 rate 1 (expected format 5 rate 6)"
        ]

    @pytest.mark.parametrize("coding", ["0x81", "0x90", "0x91"])
    def test_a_stream_that_is_not_a_video_is_not_read_as_one(self, coding: str) -> None:
        found = disc()
        found["clips"]["00001"]["programs"][0]["streams"][1].update(coding=coding, attr=attr(6, 1))
        assert failed(found) == []

    def test_a_rate_that_the_format_has_not_fails_once_and_says_so(self) -> None:
        checks = check_video_format((5, None), disc())
        assert checks == [
            (False, "video format: the frame rate of the project is not one of the 720 format's")
        ]
